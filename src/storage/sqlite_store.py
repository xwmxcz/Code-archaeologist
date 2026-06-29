"""
SQLite存储模块
功能描述: 提供SQLite数据库的存储和查询功能
"""

import sqlite3
import json
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
from contextlib import contextmanager

from ..models import Project, CodeFile, Commit, TechDebt
from ..utils.config import get_config


class SQLiteStore:
    """
    功能描述: SQLite数据库存储类
    """
    
    def __init__(self, db_path: Optional[str] = None):
        """
        功能描述: 初始化SQLite存储
        Args:
            db_path: 数据库文件路径，如果为None则使用配置中的路径
        """
        if db_path is None:
            config = get_config()
            db_path = str(config.data_dir / "archaeologist.db")
        
        self.db_path = db_path
        self._ensure_db_exists()
        self._init_tables()
    
    def _ensure_db_exists(self) -> None:
        """
        功能描述: 确保数据库文件所在目录存在
        """
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
    
    @contextmanager
    def _get_connection(self):
        """
        功能描述: 获取数据库连接的上下文管理器
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def _init_tables(self) -> None:
        """
        功能描述: 初始化数据库表
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # 项目表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    path TEXT NOT NULL,
                    repo_url TEXT,
                    primary_language TEXT,
                    created_at TEXT,
                    last_analyzed TEXT,
                    stats TEXT,
                    description TEXT,
                    branch TEXT DEFAULT 'main'
                )
            """)
            
            # 代码文件表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS code_files (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    path TEXT NOT NULL,
                    language TEXT,
                    lines_of_code INTEGER DEFAULT 0,
                    lines_blank INTEGER DEFAULT 0,
                    lines_comment INTEGER DEFAULT 0,
                    complexity REAL DEFAULT 0,
                    cognitive_complexity REAL DEFAULT 0,
                    maintainability_index REAL DEFAULT 100,
                    last_modified TEXT,
                    last_author TEXT,
                    change_frequency INTEGER DEFAULT 0,
                    contributors TEXT,
                    is_fossil INTEGER DEFAULT 0,
                    fossil_days INTEGER,
                    tech_debt_score REAL DEFAULT 0,
                    tech_debt_items INTEGER DEFAULT 0,
                    functions_count INTEGER DEFAULT 0,
                    classes_count INTEGER DEFAULT 0,
                    imports_count INTEGER DEFAULT 0,
                    FOREIGN KEY (project_id) REFERENCES projects(id)
                )
            """)
            
            # 提交表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS commits (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    hash TEXT NOT NULL,
                    short_hash TEXT,
                    author TEXT,
                    author_email TEXT,
                    date TEXT,
                    message TEXT,
                    files_changed INTEGER DEFAULT 0,
                    insertions INTEGER DEFAULT 0,
                    deletions INTEGER DEFAULT 0,
                    file_changes TEXT,
                    is_major_change INTEGER DEFAULT 0,
                    change_type TEXT,
                    affected_modules TEXT,
                    parent_hashes TEXT,
                    is_merge INTEGER DEFAULT 0,
                    FOREIGN KEY (project_id) REFERENCES projects(id)
                )
            """)
            
            # 技术债务表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tech_debts (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    line_start INTEGER,
                    line_end INTEGER,
                    debt_type TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    title TEXT,
                    description TEXT,
                    suggestion TEXT,
                    estimated_effort TEXT,
                    estimated_hours REAL DEFAULT 0,
                    detected_at TEXT,
                    is_resolved INTEGER DEFAULT 0,
                    resolved_at TEXT,
                    related_commits TEXT,
                    related_files TEXT,
                    FOREIGN KEY (project_id) REFERENCES projects(id)
                )
            """)
            
            # 依赖关系表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS dependencies (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    source_file TEXT NOT NULL,
                    target_file TEXT NOT NULL,
                    dependency_type TEXT,
                    source_element TEXT,
                    target_element TEXT,
                    line_number INTEGER DEFAULT 0,
                    strength REAL DEFAULT 1.0,
                    is_circular INTEGER DEFAULT 0,
                    FOREIGN KEY (project_id) REFERENCES projects(id)
                )
            """)
            
            # 知识条目表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS knowledge_entries (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    title TEXT,
                    content TEXT,
                    summary TEXT,
                    source_type TEXT,
                    source_reference TEXT,
                    related_files TEXT,
                    related_commits TEXT,
                    related_entries TEXT,
                    tags TEXT,
                    category TEXT,
                    created_at TEXT,
                    updated_at TEXT,
                    importance_score REAL DEFAULT 0.5,
                    embedding_id TEXT,
                    FOREIGN KEY (project_id) REFERENCES projects(id)
                )
            """)
            
            # 分析历史表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS analysis_history (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    analysis_type TEXT NOT NULL,
                    started_at TEXT,
                    completed_at TEXT,
                    status TEXT,
                    result_summary TEXT,
                    FOREIGN KEY (project_id) REFERENCES projects(id)
                )
            """)
            
            # 创建索引
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_code_files_project ON code_files(project_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_commits_project ON commits(project_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_commits_date ON commits(date)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tech_debts_project ON tech_debts(project_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tech_debts_severity ON tech_debts(severity)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_dependencies_project ON dependencies(project_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_knowledge_project ON knowledge_entries(project_id)")
    
    # ==================== 项目操作 ====================
    
    def save_project(self, project: Project) -> None:
        """
        功能描述: 保存项目
        Args:
            project: 项目实例
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO projects 
                (id, name, path, repo_url, primary_language, created_at, last_analyzed, stats, description, branch)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                project.id,
                project.name,
                project.path,
                project.repo_url,
                project.primary_language,
                project.created_at.isoformat() if project.created_at else None,
                project.last_analyzed.isoformat() if project.last_analyzed else None,
                json.dumps(project.stats.to_dict()),
                project.description,
                project.branch,
            ))
    
    def get_project(self, project_id: str) -> Optional[Project]:
        """
        功能描述: 获取项目
        Args:
            project_id: 项目ID
        Returns:
            Project: 项目实例，如果不存在则返回None
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
            row = cursor.fetchone()
            
            if row is None:
                return None
            
            return self._row_to_project(row)
    
    def get_project_by_path(self, path: str) -> Optional[Project]:
        """
        功能描述: 根据路径获取项目
        Args:
            path: 项目路径
        Returns:
            Project: 项目实例
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM projects WHERE path = ?", (path,))
            row = cursor.fetchone()
            
            if row is None:
                return None
            
            return self._row_to_project(row)
    
    def list_projects(self) -> List[Project]:
        """
        功能描述: 列出所有项目
        Returns:
            List[Project]: 项目列表
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM projects ORDER BY last_analyzed DESC")
            rows = cursor.fetchall()
            
            return [self._row_to_project(row) for row in rows]
    
    def delete_project(self, project_id: str) -> None:
        """
        功能描述: 删除项目及其所有关联数据
        Args:
            project_id: 项目ID
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # 删除关联数据
            cursor.execute("DELETE FROM code_files WHERE project_id = ?", (project_id,))
            cursor.execute("DELETE FROM commits WHERE project_id = ?", (project_id,))
            cursor.execute("DELETE FROM tech_debts WHERE project_id = ?", (project_id,))
            cursor.execute("DELETE FROM dependencies WHERE project_id = ?", (project_id,))
            cursor.execute("DELETE FROM knowledge_entries WHERE project_id = ?", (project_id,))
            cursor.execute("DELETE FROM analysis_history WHERE project_id = ?", (project_id,))
            # 删除项目
            cursor.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    
    def _row_to_project(self, row: sqlite3.Row) -> Project:
        """
        功能描述: 将数据库行转换为Project对象
        """
        from ..models.project import ProjectStats
        
        stats_data = json.loads(row["stats"]) if row["stats"] else {}
        
        return Project(
            id=row["id"],
            name=row["name"],
            path=row["path"],
            repo_url=row["repo_url"],
            primary_language=row["primary_language"] or "",
            created_at=datetime.fromisoformat(row["created_at"]) if row["created_at"] else datetime.now(),
            last_analyzed=datetime.fromisoformat(row["last_analyzed"]) if row["last_analyzed"] else None,
            stats=ProjectStats.from_dict(stats_data),
            description=row["description"],
            branch=row["branch"] or "main",
        )
    
    # ==================== 代码文件操作 ====================
    
    def save_code_file(self, code_file: CodeFile) -> None:
        """
        功能描述: 保存代码文件
        Args:
            code_file: 代码文件实例
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO code_files 
                (id, project_id, path, language, lines_of_code, lines_blank, lines_comment,
                 complexity, cognitive_complexity, maintainability_index, last_modified,
                 last_author, change_frequency, contributors, is_fossil, fossil_days,
                 tech_debt_score, tech_debt_items, functions_count, classes_count, imports_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                code_file.id,
                code_file.project_id,
                code_file.path,
                code_file.language,
                code_file.lines_of_code,
                code_file.lines_blank,
                code_file.lines_comment,
                code_file.complexity,
                code_file.cognitive_complexity,
                code_file.maintainability_index,
                code_file.last_modified.isoformat() if code_file.last_modified else None,
                code_file.last_author,
                code_file.change_frequency,
                json.dumps(code_file.contributors),
                1 if code_file.is_fossil else 0,
                code_file.fossil_days,
                code_file.tech_debt_score,
                code_file.tech_debt_items,
                code_file.functions_count,
                code_file.classes_count,
                code_file.imports_count,
            ))
    
    def save_code_files(self, code_files: List[CodeFile]) -> None:
        """
        功能描述: 批量保存代码文件
        Args:
            code_files: 代码文件列表
        """
        for code_file in code_files:
            self.save_code_file(code_file)
    
    def get_code_files(self, project_id: str) -> List[CodeFile]:
        """
        功能描述: 获取项目的所有代码文件
        Args:
            project_id: 项目ID
        Returns:
            List[CodeFile]: 代码文件列表
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM code_files WHERE project_id = ?", (project_id,))
            rows = cursor.fetchall()
            
            return [self._row_to_code_file(row) for row in rows]
    
    def get_fossil_files(self, project_id: str) -> List[CodeFile]:
        """
        功能描述: 获取项目的代码化石文件
        Args:
            project_id: 项目ID
        Returns:
            List[CodeFile]: 代码化石文件列表
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM code_files WHERE project_id = ? AND is_fossil = 1 ORDER BY fossil_days DESC",
                (project_id,)
            )
            rows = cursor.fetchall()
            
            return [self._row_to_code_file(row) for row in rows]
    
    def get_complex_files(self, project_id: str, threshold: float = 10.0) -> List[CodeFile]:
        """
        功能描述: 获取高复杂度文件
        Args:
            project_id: 项目ID
            threshold: 复杂度阈值
        Returns:
            List[CodeFile]: 高复杂度文件列表
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM code_files WHERE project_id = ? AND complexity >= ? ORDER BY complexity DESC",
                (project_id, threshold)
            )
            rows = cursor.fetchall()
            
            return [self._row_to_code_file(row) for row in rows]
    
    def _row_to_code_file(self, row: sqlite3.Row) -> CodeFile:
        """
        功能描述: 将数据库行转换为CodeFile对象
        """
        return CodeFile(
            id=row["id"],
            project_id=row["project_id"],
            path=row["path"],
            language=row["language"] or "",
            lines_of_code=row["lines_of_code"] or 0,
            lines_blank=row["lines_blank"] or 0,
            lines_comment=row["lines_comment"] or 0,
            complexity=row["complexity"] or 0.0,
            cognitive_complexity=row["cognitive_complexity"] or 0.0,
            maintainability_index=row["maintainability_index"] or 100.0,
            last_modified=datetime.fromisoformat(row["last_modified"]) if row["last_modified"] else None,
            last_author=row["last_author"] or "",
            change_frequency=row["change_frequency"] or 0,
            contributors=json.loads(row["contributors"]) if row["contributors"] else [],
            is_fossil=bool(row["is_fossil"]),
            fossil_days=row["fossil_days"],
            tech_debt_score=row["tech_debt_score"] or 0.0,
            tech_debt_items=row["tech_debt_items"] or 0,
            functions_count=row["functions_count"] or 0,
            classes_count=row["classes_count"] or 0,
            imports_count=row["imports_count"] or 0,
        )
    
    # ==================== 提交操作 ====================
    
    def save_commit(self, commit: Commit) -> None:
        """
        功能描述: 保存提交
        Args:
            commit: 提交实例
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO commits 
                (id, project_id, hash, short_hash, author, author_email, date, message,
                 files_changed, insertions, deletions, file_changes, is_major_change,
                 change_type, affected_modules, parent_hashes, is_merge)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                commit.id,
                commit.project_id,
                commit.hash,
                commit.short_hash,
                commit.author,
                commit.author_email,
                commit.date.isoformat() if commit.date else None,
                commit.message,
                commit.files_changed,
                commit.insertions,
                commit.deletions,
                json.dumps([fc.to_dict() for fc in commit.file_changes]),
                1 if commit.is_major_change else 0,
                commit.change_type.value,
                json.dumps(commit.affected_modules),
                json.dumps(commit.parent_hashes),
                1 if commit.is_merge else 0,
            ))
    
    def save_commits(self, commits: List[Commit]) -> None:
        """
        功能描述: 批量保存提交
        Args:
            commits: 提交列表
        """
        for commit in commits:
            self.save_commit(commit)
    
    def get_commits(self, project_id: str, limit: int = 100) -> List[Commit]:
        """
        功能描述: 获取项目的提交历史
        Args:
            project_id: 项目ID
            limit: 返回数量限制
        Returns:
            List[Commit]: 提交列表
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM commits WHERE project_id = ? ORDER BY date DESC LIMIT ?",
                (project_id, limit)
            )
            rows = cursor.fetchall()
            
            return [self._row_to_commit(row) for row in rows]
    
    def get_major_changes(self, project_id: str) -> List[Commit]:
        """
        功能描述: 获取重大变更
        Args:
            project_id: 项目ID
        Returns:
            List[Commit]: 重大变更列表
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM commits WHERE project_id = ? AND is_major_change = 1 ORDER BY date DESC",
                (project_id,)
            )
            rows = cursor.fetchall()
            
            return [self._row_to_commit(row) for row in rows]
    
    def _row_to_commit(self, row: sqlite3.Row) -> Commit:
        """
        功能描述: 将数据库行转换为Commit对象
        """
        from ..models.commit import ChangeType, FileChange
        
        file_changes_data = json.loads(row["file_changes"]) if row["file_changes"] else []
        
        return Commit(
            id=row["id"],
            project_id=row["project_id"],
            hash=row["hash"],
            short_hash=row["short_hash"] or "",
            author=row["author"] or "",
            author_email=row["author_email"] or "",
            date=datetime.fromisoformat(row["date"]) if row["date"] else None,
            message=row["message"] or "",
            files_changed=row["files_changed"] or 0,
            insertions=row["insertions"] or 0,
            deletions=row["deletions"] or 0,
            file_changes=[FileChange.from_dict(fc) for fc in file_changes_data],
            is_major_change=bool(row["is_major_change"]),
            change_type=ChangeType(row["change_type"]) if row["change_type"] else ChangeType.UNKNOWN,
            affected_modules=json.loads(row["affected_modules"]) if row["affected_modules"] else [],
            parent_hashes=json.loads(row["parent_hashes"]) if row["parent_hashes"] else [],
            is_merge=bool(row["is_merge"]),
        )
    
    # ==================== 技术债务操作 ====================
    
    def save_tech_debt(self, debt: TechDebt) -> None:
        """
        功能描述: 保存技术债务
        Args:
            debt: 技术债务实例
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO tech_debts 
                (id, project_id, file_path, line_start, line_end, debt_type, severity,
                 title, description, suggestion, estimated_effort, estimated_hours,
                 detected_at, is_resolved, resolved_at, related_commits, related_files)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                debt.id,
                debt.project_id,
                debt.file_path,
                debt.line_start,
                debt.line_end,
                debt.debt_type.value,
                debt.severity.value,
                debt.title,
                debt.description,
                debt.suggestion,
                debt.estimated_effort,
                debt.estimated_hours,
                debt.detected_at.isoformat() if debt.detected_at else None,
                1 if debt.is_resolved else 0,
                debt.resolved_at.isoformat() if debt.resolved_at else None,
                json.dumps(debt.related_commits),
                json.dumps(debt.related_files),
            ))
    
    def get_tech_debts(self, project_id: str, include_resolved: bool = False) -> List[TechDebt]:
        """
        功能描述: 获取项目的技术债务
        Args:
            project_id: 项目ID
            include_resolved: 是否包含已解决的债务
        Returns:
            List[TechDebt]: 技术债务列表
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if include_resolved:
                cursor.execute(
                    "SELECT * FROM tech_debts WHERE project_id = ? ORDER BY severity DESC",
                    (project_id,)
                )
            else:
                cursor.execute(
                    "SELECT * FROM tech_debts WHERE project_id = ? AND is_resolved = 0 ORDER BY severity DESC",
                    (project_id,)
                )
            rows = cursor.fetchall()
            
            return [self._row_to_tech_debt(row) for row in rows]
    
    def _row_to_tech_debt(self, row: sqlite3.Row) -> TechDebt:
        """
        功能描述: 将数据库行转换为TechDebt对象
        """
        from ..models.tech_debt import DebtType, Severity
        
        return TechDebt(
            id=row["id"],
            project_id=row["project_id"],
            file_path=row["file_path"],
            line_start=row["line_start"],
            line_end=row["line_end"],
            debt_type=DebtType(row["debt_type"]),
            severity=Severity(row["severity"]),
            title=row["title"] or "",
            description=row["description"] or "",
            suggestion=row["suggestion"] or "",
            estimated_effort=row["estimated_effort"] or "",
            estimated_hours=row["estimated_hours"] or 0.0,
            detected_at=datetime.fromisoformat(row["detected_at"]) if row["detected_at"] else datetime.now(),
            is_resolved=bool(row["is_resolved"]),
            resolved_at=datetime.fromisoformat(row["resolved_at"]) if row["resolved_at"] else None,
            related_commits=json.loads(row["related_commits"]) if row["related_commits"] else [],
            related_files=json.loads(row["related_files"]) if row["related_files"] else [],
        )
    
    # ==================== 统计查询 ====================
    
    def get_project_stats(self, project_id: str) -> Dict[str, Any]:
        """
        功能描述: 获取项目统计信息
        Args:
            project_id: 项目ID
        Returns:
            Dict: 统计信息
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # 文件统计
            cursor.execute(
                "SELECT COUNT(*) as count, SUM(lines_of_code) as total_lines FROM code_files WHERE project_id = ?",
                (project_id,)
            )
            file_stats = cursor.fetchone()
            
            # 提交统计
            cursor.execute(
                "SELECT COUNT(*) as count FROM commits WHERE project_id = ?",
                (project_id,)
            )
            commit_stats = cursor.fetchone()
            
            # 贡献者统计
            cursor.execute(
                "SELECT COUNT(DISTINCT author) as count FROM commits WHERE project_id = ?",
                (project_id,)
            )
            contributor_stats = cursor.fetchone()
            
            # 技术债务统计
            cursor.execute(
                "SELECT COUNT(*) as count FROM tech_debts WHERE project_id = ? AND is_resolved = 0",
                (project_id,)
            )
            debt_stats = cursor.fetchone()
            
            # 代码化石统计
            cursor.execute(
                "SELECT COUNT(*) as count FROM code_files WHERE project_id = ? AND is_fossil = 1",
                (project_id,)
            )
            fossil_stats = cursor.fetchone()
            
            return {
                "total_files": file_stats["count"] or 0,
                "total_lines": file_stats["total_lines"] or 0,
                "total_commits": commit_stats["count"] or 0,
                "contributors_count": contributor_stats["count"] or 0,
                "tech_debt_count": debt_stats["count"] or 0,
                "fossil_count": fossil_stats["count"] or 0,
            }

    # ==================== 依赖关系操作 ====================

    def save_dependency(self, dep) -> None:
        """
        功能描述: 保存单条依赖关系
        Args:
            dep: Dependency 实例
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO dependencies
                (id, project_id, source_file, target_file, dependency_type,
                 source_element, target_element, line_number, strength, is_circular)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                dep.id,
                dep.project_id,
                dep.source_file,
                dep.target_file,
                dep.dependency_type.value,
                dep.source_element,
                dep.target_element,
                dep.line_number,
                dep.strength,
                1 if dep.is_circular else 0,
            ))

    def save_dependencies(self, deps) -> None:
        """
        功能描述: 批量保存依赖关系
        Args:
            deps: Dependency 列表
        """
        for dep in deps:
            self.save_dependency(dep)

    def get_dependencies(self, project_id: str):
        """
        功能描述: 获取项目的所有依赖关系
        Args:
            project_id: 项目ID
        Returns:
            List[Dependency]: 依赖关系列表
        """
        from ..models.dependency import Dependency, DependencyType

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM dependencies WHERE project_id = ?", (project_id,))
            rows = cursor.fetchall()

            return [
                Dependency(
                    id=row["id"],
                    project_id=row["project_id"],
                    source_file=row["source_file"],
                    target_file=row["target_file"],
                    dependency_type=DependencyType(row["dependency_type"]) if row["dependency_type"] else DependencyType.IMPORT,
                    source_element=row["source_element"] or "",
                    target_element=row["target_element"] or "",
                    line_number=row["line_number"] or 0,
                    strength=row["strength"] or 1.0,
                    is_circular=bool(row["is_circular"]),
                )
                for row in rows
            ]

    # ==================== 知识条目操作 ====================

    def save_knowledge_entry(self, entry) -> None:
        """
        功能描述: 保存单条知识条目（元数据落 SQLite，向量落 ChromaDB）
        Args:
            entry: KnowledgeEntry 实例
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO knowledge_entries
                (id, project_id, title, content, summary, source_type, source_reference,
                 related_files, related_commits, related_entries, tags, category,
                 created_at, updated_at, importance_score, embedding_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                entry.id,
                entry.project_id,
                entry.title,
                entry.content,
                entry.summary,
                entry.source_type.value,
                entry.source_reference,
                json.dumps(entry.related_files),
                json.dumps(entry.related_commits),
                json.dumps(entry.related_entries),
                json.dumps(entry.tags),
                entry.category,
                entry.created_at.isoformat() if entry.created_at else None,
                entry.updated_at.isoformat() if entry.updated_at else None,
                entry.importance_score,
                entry.embedding_id,
            ))

    def save_knowledge_entries(self, entries) -> None:
        """
        功能描述: 批量保存知识条目
        Args:
            entries: KnowledgeEntry 列表
        """
        for entry in entries:
            self.save_knowledge_entry(entry)

    def _row_to_knowledge_entry(self, row):
        """
        功能描述: 将数据库行转换为 KnowledgeEntry 对象
        """
        from ..models.knowledge import KnowledgeEntry, KnowledgeSourceType

        return KnowledgeEntry(
            id=row["id"],
            project_id=row["project_id"],
            title=row["title"] or "",
            content=row["content"] or "",
            summary=row["summary"],
            source_type=KnowledgeSourceType(row["source_type"]) if row["source_type"] else KnowledgeSourceType.CODE_ANALYSIS,
            source_reference=row["source_reference"] or "",
            related_files=json.loads(row["related_files"]) if row["related_files"] else [],
            related_commits=json.loads(row["related_commits"]) if row["related_commits"] else [],
            related_entries=json.loads(row["related_entries"]) if row["related_entries"] else [],
            tags=json.loads(row["tags"]) if row["tags"] else [],
            category=row["category"] or "",
            created_at=datetime.fromisoformat(row["created_at"]) if row["created_at"] else datetime.now(),
            updated_at=datetime.fromisoformat(row["updated_at"]) if row["updated_at"] else datetime.now(),
            importance_score=row["importance_score"] or 0.5,
            embedding_id=row["embedding_id"],
        )

    def get_knowledge_entries(self, project_id: str):
        """
        功能描述: 获取项目的所有知识条目
        Args:
            project_id: 项目ID
        Returns:
            List[KnowledgeEntry]: 知识条目列表
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM knowledge_entries WHERE project_id = ? ORDER BY importance_score DESC",
                (project_id,)
            )
            rows = cursor.fetchall()
            return [self._row_to_knowledge_entry(row) for row in rows]

    def search_knowledge_keyword(self, query: str, project_id=None, limit: int = 10):
        """
        功能描述: 基于关键词的知识条目检索（向量检索不可用时的降级方案）

        在 title / content / summary / tags 上做 LIKE 匹配，返回带朴素评分的结果，
        与 VectorStore.search_knowledge 的返回结构保持一致（含 score 字段）。

        Args:
            query: 检索词
            project_id: 项目ID过滤，可选
            limit: 返回数量

        Returns:
            List[Dict]: [{"id","document","metadata","score"}]
        """
        like = f"%{query}%"
        sql = (
            "SELECT * FROM knowledge_entries "
            "WHERE (title LIKE ? OR content LIKE ? OR summary LIKE ? OR tags LIKE ?)"
        )
        params = [like, like, like, like]
        if project_id:
            sql += " AND project_id = ?"
            params.append(project_id)
        sql += " ORDER BY importance_score DESC LIMIT ?"
        params.append(limit)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, tuple(params))
            rows = cursor.fetchall()

        results = []
        q_lower = query.lower()
        for row in rows:
            entry = self._row_to_knowledge_entry(row)
            text = entry.get_searchable_text().lower()
            # 朴素评分：命中次数 + 重要性加权，归一到 (0,1]
            hits = text.count(q_lower) if q_lower else 0
            score = min(1.0, 0.4 + 0.1 * hits + 0.3 * entry.importance_score)
            results.append({
                "id": entry.id,
                "document": entry.get_searchable_text(),
                "metadata": {
                    "title": entry.title,
                    "category": entry.category,
                    "source_type": entry.source_type.value,
                    "source_reference": entry.source_reference,
                    "importance_score": entry.importance_score,
                },
                "score": round(score, 3),
            })
        return results

    # ==================== 分析历史操作 ====================

    def save_analysis_record(
        self,
        project_id: str,
        analysis_type: str,
        status: str = "completed",
        result_summary: str = "",
        started_at=None,
        completed_at=None,
    ) -> str:
        """
        功能描述: 记录一次分析的元信息到 analysis_history
        Args:
            project_id: 项目ID
            analysis_type: 分析类型（如 full_analysis / chat）
            status: 状态
            result_summary: 结果摘要
            started_at: 开始时间(datetime)，默认now
            completed_at: 完成时间(datetime)，默认now
        Returns:
            str: 记录ID
        """
        import uuid

        record_id = str(uuid.uuid4())
        now = datetime.now()
        started = started_at or now
        completed = completed_at or now

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO analysis_history
                (id, project_id, analysis_type, started_at, completed_at, status, result_summary)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                record_id,
                project_id,
                analysis_type,
                started.isoformat(),
                completed.isoformat(),
                status,
                result_summary,
            ))
        return record_id
