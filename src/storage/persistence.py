"""
分析结果持久化桥接层
功能描述: 把工作流产出的分析结果(dict)转换为数据模型并落库，同时从分析结果
          中提取可检索的知识条目，写入 SQLite + 向量库。是连接「分析工具」与
          「存储层」的唯一桥梁。

设计要点:
- 优雅降级: chromadb / networkx 缺失时，向量检索与图分析自动跳过，SQLite 照常落库。
- 字段对齐: 严格按各 @tool 的真实返回字段取值（如 fossils 用 fossils_count、
  last_modified；git 用 total_commits/commits），不依赖 CLI 层的展示逻辑。
- 知识提取走规则化，不额外调用 LLM：从已算好的结果派生条目，确定性、可复现、零成本。
"""

from typing import Optional, Dict, Any, List
from datetime import datetime

from ..models import Project, CodeFile, Commit, TechDebt
from ..models.project import ProjectStats
from ..models.dependency import Dependency, DependencyType, DependencyGraph
from ..models.knowledge import KnowledgeEntry, KnowledgeSourceType
from .sqlite_store import SQLiteStore

try:
    from .vector_store import VectorStore
    _VECTOR_IMPORTABLE = True
except Exception:
    _VECTOR_IMPORTABLE = False

try:
    from .graph_store import GraphStore
    _GRAPH_IMPORTABLE = True
except Exception:
    _GRAPH_IMPORTABLE = False


class AnalysisPersistence:
    """
    功能描述: 协调分析结果落库与知识提取的门面类
    """

    def __init__(self, project_path: str, project_name: Optional[str] = None):
        """
        功能描述: 初始化持久化桥接层

        Args:
            project_path: 被分析项目的路径
            project_name: 项目名称，默认从路径推导
        """
        from pathlib import Path

        self.project_path = str(Path(project_path).resolve())
        self.project_name = project_name or Path(self.project_path).name

        # SQLite 始终可用（标准库）
        self.sqlite = SQLiteStore()

        # 向量库: 依赖缺失或初始化失败则降级
        self.vector: Optional["VectorStore"] = None
        self.vector_available = False
        if _VECTOR_IMPORTABLE:
            try:
                self.vector = VectorStore()
                self.vector_available = True
            except Exception:
                self.vector = None
                self.vector_available = False

        # 图分析: 同样降级
        self.graph: Optional["GraphStore"] = None
        self.graph_available = False
        if _GRAPH_IMPORTABLE:
            try:
                self.graph = GraphStore()
                self.graph_available = True
            except Exception:
                self.graph = None
                self.graph_available = False

        self._project: Optional[Project] = None

    # ==================== 项目记录 ====================

    def ensure_project(self) -> Project:
        """
        功能描述: 确保项目记录存在并返回（解决后续落库所需的 project_id）

        按路径查找已有项目；不存在则新建。这是所有按 project_id 主键的落库操作的前提。

        Returns:
            Project: 项目实例（含稳定的 id）
        """
        existing = self.sqlite.get_project_by_path(self.project_path)
        if existing is not None:
            existing.last_analyzed = datetime.now()
            self.sqlite.save_project(existing)
            self._project = existing
            return existing

        project = Project.from_path(self.project_path)
        project.last_analyzed = datetime.now()
        self.sqlite.save_project(project)
        self._project = project
        return project

    @property
    def project_id(self) -> str:
        """功能描述: 当前项目ID（未 ensure 时为空串）"""
        return self._project.id if self._project else ""

    # ==================== 结构 + 化石 → CodeFile ====================

    def persist_structure(
        self,
        structure_analysis: Optional[Dict[str, Any]],
        git_analysis: Optional[Dict[str, Any]] = None,
    ) -> int:
        """
        功能描述: 将结构分析的模块转换为 CodeFile 落库，并合并代码化石元信息

        Args:
            structure_analysis: analyze_code_structure 的返回 dict
            git_analysis: 含 fossils 子结构的 dict（来自 history_analysis 节点），可选

        Returns:
            int: 落库的 CodeFile 数量
        """
        if not structure_analysis or "error" in structure_analysis:
            return 0

        pid = self.project_id

        # 先建立 化石文件 → 元信息 的索引（按相对路径）
        fossil_index: Dict[str, Dict[str, Any]] = {}
        if git_analysis:
            fossils_block = git_analysis.get("fossils", {}) or {}
            for fo in fossils_block.get("fossils", []):
                fpath = fo.get("file_path") or fo.get("file") or ""
                if fpath:
                    fossil_index[fpath.replace("\\", "/")] = fo

        code_files: List[CodeFile] = []
        for module in structure_analysis.get("modules", []):
            rel_path = (module.get("path") or "").replace("\\", "/")
            if not rel_path:
                continue

            cf = CodeFile(
                project_id=pid,
                path=rel_path,
                language="python",
                classes_count=len(module.get("classes", [])),
                functions_count=len(module.get("functions", [])),
                imports_count=module.get("import_count", 0),
            )

            fo = fossil_index.get(rel_path)
            if fo:
                cf.is_fossil = True
                cf.fossil_days = fo.get("days_since_modified")
                cf.lines_of_code = fo.get("lines", 0)
                cf.last_author = fo.get("last_author", "")
                cf.contributors = []
                lm = fo.get("last_modified")
                if lm:
                    try:
                        cf.last_modified = datetime.fromisoformat(lm)
                    except (ValueError, TypeError):
                        cf.last_modified = None

            code_files.append(cf)

        if code_files:
            self.sqlite.save_code_files(code_files)
        return len(code_files)

    # ==================== Git → Commit ====================

    def persist_git(self, git_analysis: Optional[Dict[str, Any]]) -> int:
        """
        功能描述: 将 Git 历史中的提交落库为 Commit

        Args:
            git_analysis: history_analysis 节点产出的 dict，含 history.commits

        Returns:
            int: 落库的 Commit 数量
        """
        if not git_analysis:
            return 0

        history = git_analysis.get("history", {}) or {}
        if "error" in history:
            return 0

        pid = self.project_id
        commits: List[Commit] = []
        for c in history.get("commits", []):
            data = dict(c)
            data["project_id"] = pid
            # 既有 major-change 阈值在工具层未标记，这里按变更量补判
            insertions = data.get("insertions", 0) or 0
            deletions = data.get("deletions", 0) or 0
            data["is_major_change"] = (insertions + deletions) >= 100
            try:
                commits.append(Commit.from_dict(data))
            except (ValueError, KeyError):
                # 单条脏数据不应中断整体落库
                continue

        if commits:
            self.sqlite.save_commits(commits)
        return len(commits)

    # ==================== 技术债务 → TechDebt ====================

    def persist_tech_debt(self, quality_analysis: Optional[Dict[str, Any]]) -> int:
        """
        功能描述: 将技术债务结果落库为 TechDebt

        quality_analysis.tech_debt.debts 中每项已是 TechDebt.to_dict() 的产物，
        这里用 from_dict 还原并补上 project_id。

        Args:
            quality_analysis: quality_analysis 节点产出的 dict

        Returns:
            int: 落库的 TechDebt 数量
        """
        if not quality_analysis:
            return 0

        tech_debt = quality_analysis.get("tech_debt", {}) or {}
        if "error" in tech_debt:
            return 0

        pid = self.project_id
        debts: List[TechDebt] = []
        for d in tech_debt.get("debts", []):
            data = dict(d)
            data["project_id"] = pid
            try:
                debts.append(TechDebt.from_dict(data))
            except (ValueError, KeyError):
                continue

        for debt in debts:
            self.sqlite.save_tech_debt(debt)
        return len(debts)

    # ==================== 模块依赖 → Dependency + 图分析 ====================

    def persist_dependencies(self, structure_analysis: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """
        功能描述: 将模块依赖落库为 Dependency，并用 GraphStore 检测循环依赖/核心模块

        Args:
            structure_analysis: 含 module_dependencies 的 dict

        Returns:
            Dict: {"count","circular","hubs"} —— 落库数、循环依赖链、核心模块
        """
        result = {"count": 0, "circular": [], "hubs": []}
        if not structure_analysis or "error" in structure_analysis:
            return result

        module_deps = structure_analysis.get("module_dependencies", {}) or {}
        if not module_deps:
            return result

        pid = self.project_id
        deps: List[Dependency] = []
        for source, targets in module_deps.items():
            for target in targets:
                deps.append(Dependency(
                    project_id=pid,
                    source_file=source,
                    target_file=target,
                    dependency_type=DependencyType.IMPORT,
                ))

        # 图分析（可用时）
        if self.graph_available and deps:
            dep_graph = DependencyGraph(project_id=pid, dependencies=deps)
            self.graph.build_from_dependency_graph(dep_graph)
            circular = self.graph.find_circular_dependencies()
            hubs = self.graph.find_hub_modules(threshold=3)
            result["circular"] = circular
            result["hubs"] = hubs
            # 标记循环依赖参与边
            circular_nodes = {n for cycle in circular for n in cycle}
            for dep in deps:
                if dep.source_file in circular_nodes and dep.target_file in circular_nodes:
                    dep.is_circular = True

        if deps:
            self.sqlite.save_dependencies(deps)
        result["count"] = len(deps)
        return result

    # ==================== 知识提取 → KnowledgeEntry（规则化） ====================

    def extract_and_store_knowledge(
        self,
        git_analysis: Optional[Dict[str, Any]],
        structure_analysis: Optional[Dict[str, Any]],
        quality_analysis: Optional[Dict[str, Any]],
        dep_result: Optional[Dict[str, Any]] = None,
        report: Optional[str] = None,
    ) -> int:
        """
        功能描述: 从各项分析结果中规则化提取知识条目，写入 SQLite + 向量库

        生成的条目类型: 项目概览 / 高债务文件 / 代码化石 / 循环依赖 / 核心模块 /
        主要贡献者 / LLM报告摘要(若有)。每条都可被语义检索。

        Args:
            git_analysis: history_analysis 产出
            structure_analysis: structure_analysis 产出
            quality_analysis: quality_analysis 产出
            dep_result: persist_dependencies 的返回（含 circular/hubs）
            report: report_generation 产出的 Markdown 报告（可选）

        Returns:
            int: 生成并落库的知识条目数量
        """
        pid = self.project_id
        entries: List[KnowledgeEntry] = []

        # 1) 项目概览
        overview = self._build_overview_entry(pid, git_analysis, structure_analysis, quality_analysis)
        if overview:
            entries.append(overview)

        # 2) 高债务文件（取 worst_files 前若干个有债务的）
        if quality_analysis:
            tech_debt = quality_analysis.get("tech_debt", {}) or {}
            for wf in tech_debt.get("worst_files", [])[:5]:
                if wf.get("debt_score", 0) <= 0:
                    continue
                entries.append(KnowledgeEntry(
                    project_id=pid,
                    title=f"高技术债务文件: {wf['file']}",
                    content=(
                        f"文件 {wf['file']} 的技术债务评分为 {wf['debt_score']}，"
                        f"代码行数 {wf.get('lines', 0)}。建议优先审查与重构。"
                    ),
                    source_type=KnowledgeSourceType.CODE_ANALYSIS,
                    source_reference=wf["file"],
                    related_files=[wf["file"]],
                    category="tech_debt",
                    tags=["技术债务", "重构", "热点文件"],
                    importance_score=0.8,
                ))

        # 3) 代码化石
        if git_analysis:
            fossils_block = git_analysis.get("fossils", {}) or {}
            for fo in fossils_block.get("fossils", [])[:5]:
                fpath = fo.get("file_path") or fo.get("file") or ""
                if not fpath:
                    continue
                entries.append(KnowledgeEntry(
                    project_id=pid,
                    title=f"代码化石: {fpath}",
                    content=(
                        f"文件 {fpath} 已 {fo.get('days_since_modified', '?')} 天未修改，"
                        f"共 {fo.get('lines', 0)} 行，最后修改者 {fo.get('last_author', '未知')}。"
                        f"可能是稳定的核心代码，也可能是被遗忘的死代码，建议人工确认。"
                    ),
                    source_type=KnowledgeSourceType.GIT_HISTORY,
                    source_reference=fpath,
                    related_files=[fpath],
                    category="fossil",
                    tags=["代码化石", "长期未修改"],
                    importance_score=0.6,
                ))

        # 4) 循环依赖
        if dep_result and dep_result.get("circular"):
            for cycle in dep_result["circular"][:5]:
                chain = " → ".join(cycle) + f" → {cycle[0]}" if cycle else ""
                entries.append(KnowledgeEntry(
                    project_id=pid,
                    title=f"循环依赖: {' ↔ '.join(cycle[:2])}",
                    content=f"检测到循环依赖链: {chain}。循环依赖会增加耦合、阻碍测试与重构，建议解耦。",
                    source_type=KnowledgeSourceType.CODE_ANALYSIS,
                    source_reference=", ".join(cycle),
                    related_files=list(cycle),
                    category="architecture",
                    tags=["循环依赖", "架构问题", "耦合"],
                    importance_score=0.85,
                ))

        # 5) 核心模块（hub）
        if dep_result and dep_result.get("hubs"):
            hub_lines = [f"{name}（被 {deg} 个模块依赖）" for name, deg in dep_result["hubs"][:8]]
            if hub_lines:
                entries.append(KnowledgeEntry(
                    project_id=pid,
                    title="核心模块（高被依赖）",
                    content="以下模块被大量依赖，是架构关键节点，改动需谨慎:\n" + "\n".join(hub_lines),
                    source_type=KnowledgeSourceType.CODE_ANALYSIS,
                    category="architecture",
                    tags=["核心模块", "架构", "依赖"],
                    importance_score=0.75,
                ))

        # 6) 主要贡献者
        if git_analysis:
            history = git_analysis.get("history", {}) or {}
            contributors = history.get("contributors", [])[:5]
            if contributors:
                lines = [
                    f"{c.get('name', '未知')}: {c.get('commits', 0)} 次提交"
                    for c in contributors
                ]
                entries.append(KnowledgeEntry(
                    project_id=pid,
                    title="主要贡献者",
                    content="项目主要贡献者（按提交数）:\n" + "\n".join(lines),
                    source_type=KnowledgeSourceType.GIT_HISTORY,
                    category="contributor",
                    tags=["贡献者", "代码所有权"],
                    importance_score=0.65,
                ))

        # 7) LLM 报告摘要（若分析流程已生成）
        if report:
            entries.append(KnowledgeEntry(
                project_id=pid,
                title="项目分析报告",
                content=report[:4000],
                source_type=KnowledgeSourceType.DOCUMENTATION,
                category="report",
                tags=["分析报告", "概览"],
                importance_score=0.7,
            ))

        if not entries:
            return 0

        # 落 SQLite（元数据）
        self.sqlite.save_knowledge_entries(entries)

        # 落向量库（语义检索）；不可用则跳过，关键词检索仍可用 SQLite 兜底
        if self.vector_available:
            try:
                for e in entries:
                    e.embedding_id = e.id
                self.vector.add_knowledge_entries(entries)
                # 回写 embedding_id
                self.sqlite.save_knowledge_entries(entries)
            except Exception:
                pass

        return len(entries)

    def _build_overview_entry(
        self,
        pid: str,
        git_analysis: Optional[Dict[str, Any]],
        structure_analysis: Optional[Dict[str, Any]],
        quality_analysis: Optional[Dict[str, Any]],
    ) -> Optional[KnowledgeEntry]:
        """
        功能描述: 构建项目概览知识条目
        """
        parts: List[str] = [f"项目 {self.project_name} 分析概览。"]

        if structure_analysis and "error" not in structure_analysis:
            s = structure_analysis.get("stats", {})
            parts.append(
                f"代码结构: {s.get('total_files', 0)} 个文件、{s.get('total_modules', 0)} 个模块、"
                f"{s.get('total_classes', 0)} 个类、{s.get('total_functions', 0)} 个函数；"
                f"有文档的函数 {s.get('functions_with_docstring', 0)} 个。"
            )

        if git_analysis:
            history = git_analysis.get("history", {}) or {}
            if "error" not in history:
                parts.append(
                    f"Git历史: 共 {history.get('total_commits', 0)} 次提交、"
                    f"{history.get('contributors_count', 0)} 位贡献者。"
                )

        if quality_analysis:
            tech_debt = quality_analysis.get("tech_debt", {}) or {}
            if "error" not in tech_debt:
                parts.append(
                    f"代码质量: 健康度 {tech_debt.get('health_score', 0)}/100，"
                    f"债务项 {tech_debt.get('total_debt_items', 0)} 个，"
                    f"预计修复 {tech_debt.get('total_debt_hours', 0)} 小时。"
                )

        if len(parts) <= 1:
            return None

        return KnowledgeEntry(
            project_id=pid,
            title=f"{self.project_name} 项目概览",
            content=" ".join(parts),
            source_type=KnowledgeSourceType.CODE_ANALYSIS,
            category="overview",
            tags=["概览", "项目信息", self.project_name],
            importance_score=0.9,
        )

    # ==================== 编排入口 ====================

    def persist_all(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        功能描述: 从工作流最终状态一次性完成全部落库 + 知识提取

        Args:
            state: analyze 工作流的终态（含 git_analysis/structure_analysis/
                   quality_analysis/report 等键）

        Returns:
            Dict: 各环节落库计数摘要
        """
        self.ensure_project()

        git_analysis = state.get("git_analysis")
        structure_analysis = state.get("structure_analysis")
        quality_analysis = state.get("quality_analysis")
        report = state.get("report")

        files_n = self.persist_structure(structure_analysis, git_analysis)
        commits_n = self.persist_git(git_analysis)
        debts_n = self.persist_tech_debt(quality_analysis)
        dep_result = self.persist_dependencies(structure_analysis)
        knowledge_n = self.extract_and_store_knowledge(
            git_analysis, structure_analysis, quality_analysis, dep_result, report
        )

        summary = {
            "project_id": self.project_id,
            "code_files": files_n,
            "commits": commits_n,
            "tech_debts": debts_n,
            "dependencies": dep_result.get("count", 0),
            "circular_dependencies": len(dep_result.get("circular", [])),
            "knowledge_entries": knowledge_n,
            "vector_available": self.vector_available,
            "graph_available": self.graph_available,
        }

        self.sqlite.save_analysis_record(
            project_id=self.project_id,
            analysis_type="full_analysis",
            status="completed",
            result_summary=(
                f"files={files_n}, commits={commits_n}, debts={debts_n}, "
                f"deps={dep_result.get('count', 0)}, knowledge={knowledge_n}"
            ),
        )
        return summary

    # ==================== 检索 ====================

    def search(self, query: str, n_results: int = 5) -> List[Dict[str, Any]]:
        """
        功能描述: 语义检索知识库（向量优先，降级 SQLite 关键词）

        Args:
            query: 检索词
            n_results: 返回数量

        Returns:
            List[Dict]: 检索结果（含 score）
        """
        pid = self.project_id or (
            self._project.id if self._project else self._lookup_project_id()
        )

        if self.vector_available:
            try:
                results = self.vector.search_knowledge(
                    query=query, project_id=pid or None, n_results=n_results
                )
                if results:
                    return results
            except Exception:
                pass

        # 降级: SQLite 关键词检索
        return self.sqlite.search_knowledge_keyword(query, project_id=pid or None, limit=n_results)

    def _lookup_project_id(self) -> str:
        """功能描述: 按路径回查 project_id（检索前未 ensure 时使用）"""
        proj = self.sqlite.get_project_by_path(self.project_path)
        if proj:
            self._project = proj
            return proj.id
        return ""
