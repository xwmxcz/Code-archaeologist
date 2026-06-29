"""
LangGraph工作流实现
功能描述: 实现代码考古学家的多Agent工作流
"""

from typing import Optional, Dict, Any, List, Literal
from pathlib import Path
import os

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from .state import (
    ArchaeologistState,
    AnalysisPhase,
    QueryType,
    create_initial_state,
)
from ..tools import (
    analyze_git_history,
    get_file_blame,
    find_major_changes,
    get_contributor_stats,
    detect_code_fossils,
    get_file_history,
    calculate_complexity,
    detect_duplications,
    identify_code_smells,
    estimate_tech_debt,
    analyze_python_file,
    extract_dependencies,
    analyze_code_structure,
    find_function_callers,
    find_class_hierarchy,
    get_function_signature,
)
from ..utils.config import get_config
from ..tools import search_project_knowledge


# 系统提示词
COORDINATOR_SYSTEM_PROMPT = """你是一个代码考古学家AI助手，专门帮助开发者理解和分析遗留代码库。

你的职责是：
1. 分析代码库的历史演变
2. 理解代码结构和依赖关系
3. 识别技术债务和代码质量问题
4. 提供代码理解和重构建议
5. 回答关于代码库的各种问题

你可以使用以下工具来分析代码：
- Git历史分析工具：分析提交历史、贡献者、代码变更
- 代码结构分析工具：分析类、函数、模块结构
- 代码质量分析工具：计算复杂度、检测重复代码、识别代码异味
- 依赖分析工具：分析导入关系和模块依赖

当用户提问时，请：
1. 理解用户的意图
2. 选择合适的工具进行分析
3. 综合分析结果给出清晰的回答
4. 提供可操作的建议

请用中文回答用户的问题。"""

HISTORY_ANALYST_PROMPT = """你是代码历史分析专家，专门分析Git历史和代码演变。

你的任务是：
1. 分析提交历史，识别重要的变更
2. 追踪代码的作者和贡献者
3. 发现代码化石（长期未修改的代码）
4. 理解代码的演变过程

请基于分析结果提供洞察。"""

STRUCTURE_ANALYST_PROMPT = """你是代码结构分析专家，专门分析代码架构和依赖关系。

你的任务是：
1. 分析模块、类、函数的层次结构
2. 识别依赖关系和耦合度
3. 发现架构问题和设计模式
4. 提供结构优化建议

请基于分析结果提供洞察。"""

QUALITY_ANALYST_PROMPT = """你是代码质量分析专家，专门评估代码质量和技术债务。

你的任务是：
1. 计算代码复杂度指标
2. 检测重复代码和代码异味
3. 评估技术债务
4. 提供质量改进建议

请基于分析结果提供洞察。"""


def create_llm(model: Optional[str] = None, temperature: float = 0) -> ChatOpenAI:
    """
    功能描述: 创建LLM实例
    
    Args:
        model: 模型名称
        temperature: 温度参数
    
    Returns:
        ChatOpenAI: LLM实例
    """
    config = get_config()
    return ChatOpenAI(
        model=model or config.model_name,
        temperature=temperature,
        api_key=config.openai_api_key,
        base_url=config.openai_api_base,
    )


def classify_query(query: str) -> QueryType:
    """
    功能描述: 分类用户查询类型
    
    Args:
        query: 用户查询
    
    Returns:
        QueryType: 查询类型
    """
    query_lower = query.lower()
    
    # 历史相关
    if any(kw in query_lower for kw in ["历史", "提交", "commit", "变更", "修改", "作者", "贡献者", "blame"]):
        return QueryType.HISTORY
    
    # 结构相关
    if any(kw in query_lower for kw in ["结构", "架构", "模块", "依赖", "导入", "import"]):
        return QueryType.STRUCTURE
    
    # 质量相关
    if any(kw in query_lower for kw in ["质量", "复杂度", "重复", "异味", "smell", "技术债"]):
        return QueryType.QUALITY
    
    # 依赖相关
    if any(kw in query_lower for kw in ["依赖", "dependency", "包", "package", "库"]):
        return QueryType.DEPENDENCY
    
    # 贡献者相关
    if any(kw in query_lower for kw in ["贡献者", "contributor", "谁写", "谁改"]):
        return QueryType.CONTRIBUTOR
    
    # 技术债务相关
    if any(kw in query_lower for kw in ["技术债", "debt", "重构", "refactor"]):
        return QueryType.TECH_DEBT
    
    # 文件分析
    if any(kw in query_lower for kw in ["文件", "file", ".py", ".js", ".ts"]):
        return QueryType.FILE_ANALYSIS
    
    # 函数分析
    if any(kw in query_lower for kw in ["函数", "function", "方法", "method", "def "]):
        return QueryType.FUNCTION_ANALYSIS
    
    # 类分析
    if any(kw in query_lower for kw in ["类", "class", "继承", "inherit"]):
        return QueryType.CLASS_ANALYSIS
    
    return QueryType.GENERAL


# 定义工具集
ALL_TOOLS = [
    analyze_git_history,
    get_file_blame,
    find_major_changes,
    get_contributor_stats,
    detect_code_fossils,
    get_file_history,
    calculate_complexity,
    detect_duplications,
    identify_code_smells,
    estimate_tech_debt,
    analyze_python_file,
    extract_dependencies,
    analyze_code_structure,
    find_function_callers,
    find_class_hierarchy,
    get_function_signature,
]

HISTORY_TOOLS = [
    analyze_git_history,
    get_file_blame,
    find_major_changes,
    get_contributor_stats,
    detect_code_fossils,
    get_file_history,
]

STRUCTURE_TOOLS = [
    analyze_python_file,
    extract_dependencies,
    analyze_code_structure,
    find_function_callers,
    find_class_hierarchy,
    get_function_signature,
]

QUALITY_TOOLS = [
    calculate_complexity,
    detect_duplications,
    identify_code_smells,
    estimate_tech_debt,
]

# chat 工作流在全部分析工具之外，额外提供语义检索工具，实现 RAG（检索增强生成）
CHAT_TOOLS = ALL_TOOLS + [search_project_knowledge]


def create_coordinator_agent(tools: List = None):
    """
    功能描述: 创建协调者Agent
    
    Args:
        tools: 可用工具列表
    
    Returns:
        Agent: 协调者Agent
    """
    if tools is None:
        tools = CHAT_TOOLS
    
    llm = create_llm()
    llm_with_tools = llm.bind_tools(tools)
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", COORDINATOR_SYSTEM_PROMPT),
        MessagesPlaceholder(variable_name="messages"),
    ])
    
    return prompt | llm_with_tools


def create_history_agent():
    """
    功能描述: 创建历史分析Agent
    
    Returns:
        Agent: 历史分析Agent
    """
    llm = create_llm()
    llm_with_tools = llm.bind_tools(HISTORY_TOOLS)
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", HISTORY_ANALYST_PROMPT),
        MessagesPlaceholder(variable_name="messages"),
    ])
    
    return prompt | llm_with_tools


def create_structure_agent():
    """
    功能描述: 创建结构分析Agent
    
    Returns:
        Agent: 结构分析Agent
    """
    llm = create_llm()
    llm_with_tools = llm.bind_tools(STRUCTURE_TOOLS)
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", STRUCTURE_ANALYST_PROMPT),
        MessagesPlaceholder(variable_name="messages"),
    ])
    
    return prompt | llm_with_tools


def create_quality_agent():
    """
    功能描述: 创建质量分析Agent
    
    Returns:
        Agent: 质量分析Agent
    """
    llm = create_llm()
    llm_with_tools = llm.bind_tools(QUALITY_TOOLS)
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", QUALITY_ANALYST_PROMPT),
        MessagesPlaceholder(variable_name="messages"),
    ])
    
    return prompt | llm_with_tools


# 节点函数
def init_node(state: ArchaeologistState) -> Dict[str, Any]:
    """
    功能描述: 初始化节点，验证项目路径并分类查询
    
    Args:
        state: 当前状态
    
    Returns:
        Dict: 状态更新
    """
    project_path = state.get("project_path", "")
    
    # 验证项目路径
    if not project_path or not os.path.exists(project_path):
        return {
            "phase": AnalysisPhase.ERROR,
            "error": f"项目路径不存在: {project_path}",
        }
    
    # 分类查询
    query = state.get("query", "")
    query_type = classify_query(query) if query else QueryType.GENERAL
    
    # 收集项目文件
    files_to_analyze = []
    for root, dirs, files in os.walk(project_path):
        # 跳过常见的非代码目录
        dirs[:] = [d for d in dirs if d not in {
            ".git", "node_modules", "__pycache__", ".venv", "venv",
            "dist", "build", ".idea", ".vscode", "vendor",
        }]
        
        for file in files:
            if file.endswith((".py", ".js", ".ts", ".java", ".go")):
                rel_path = os.path.relpath(os.path.join(root, file), project_path)
                files_to_analyze.append(rel_path)
    
    return {
        "phase": AnalysisPhase.SCANNING,
        "query_type": query_type,
        "files_to_analyze": files_to_analyze[:500],  # 限制文件数量
        "analysis_progress": 5,
    }


def coordinator_node(state: ArchaeologistState) -> Dict[str, Any]:
    """
    功能描述: 协调者节点，处理用户查询并调用工具
    
    Args:
        state: 当前状态
    
    Returns:
        Dict: 状态更新
    """
    agent = create_coordinator_agent()
    
    # 构建消息
    messages = state.get("messages", [])
    query = state.get("query", "")
    project_path = state.get("project_path", "")
    
    # 添加项目上下文
    context_message = f"""
当前分析的项目: {state.get('project_name', 'Unknown')}
项目路径: {project_path}
文件数量: {len(state.get('files_to_analyze', []))}

用户问题: {query}

提示: 如需项目的综合背景（架构、技术债务、代码化石、贡献者、循环依赖等），可调用 search_project_knowledge 工具检索已有分析知识库，其 project_path 参数请使用上面的"项目路径"。
"""
    
    if not messages:
        messages = [HumanMessage(content=context_message)]
    
    # 调用Agent
    response = agent.invoke({"messages": messages})
    
    return {
        "messages": [response],
        "phase": AnalysisPhase.COMPLETED if not response.tool_calls else state.get("phase"),
    }


def history_analysis_node(state: ArchaeologistState) -> Dict[str, Any]:
    """
    功能描述: 历史分析节点
    
    Args:
        state: 当前状态
    
    Returns:
        Dict: 状态更新
    """
    project_path = state.get("project_path", "")
    
    # 执行Git历史分析
    git_result = analyze_git_history.invoke({"repo_path": project_path})
    
    # 检测代码化石
    fossils_result = detect_code_fossils.invoke({
        "repo_path": project_path,
        "days_threshold": 365,
    })
    
    # 获取贡献者统计
    contributors_result = get_contributor_stats.invoke({"repo_path": project_path})
    
    return {
        "git_analysis": {
            "history": git_result,
            "fossils": fossils_result,
            "contributors": contributors_result,
        },
        "phase": AnalysisPhase.STRUCTURE_ANALYSIS,
        "analysis_progress": 30,
    }


def structure_analysis_node(state: ArchaeologistState) -> Dict[str, Any]:
    """
    功能描述: 结构分析节点
    
    Args:
        state: 当前状态
    
    Returns:
        Dict: 状态更新
    """
    project_path = state.get("project_path", "")
    
    # 分析代码结构
    structure_result = analyze_code_structure.invoke({
        "directory": project_path,
        "file_extensions": [".py"],
        "max_files": 100,
    })
    
    return {
        "structure_analysis": structure_result,
        "phase": AnalysisPhase.QUALITY_ANALYSIS,
        "analysis_progress": 60,
    }


def quality_analysis_node(state: ArchaeologistState) -> Dict[str, Any]:
    """
    功能描述: 质量分析节点
    
    Args:
        state: 当前状态
    
    Returns:
        Dict: 状态更新
    """
    project_path = state.get("project_path", "")
    
    # 估算技术债务
    tech_debt_result = estimate_tech_debt.invoke({
        "directory": project_path,
    })
    
    # 检测重复代码
    duplications_result = detect_duplications.invoke({
        "directory": project_path,
        "min_lines": 6,
    })
    
    return {
        "quality_analysis": {
            "tech_debt": tech_debt_result,
            "duplications": duplications_result,
        },
        "tech_debt_analysis": tech_debt_result,
        "phase": AnalysisPhase.REPORT_GENERATION,
        "analysis_progress": 80,
    }


def report_generation_node(state: ArchaeologistState) -> Dict[str, Any]:
    """
    功能描述: 报告生成节点
    
    Args:
        state: 当前状态
    
    Returns:
        Dict: 状态更新
    """
    llm = create_llm()
    
    # 收集分析结果
    git_analysis = state.get("git_analysis", {})
    structure_analysis = state.get("structure_analysis", {})
    quality_analysis = state.get("quality_analysis", {})
    
    # 构建报告提示
    report_prompt = f"""
基于以下分析结果，生成一份代码库分析报告：

## 项目信息
- 项目名称: {state.get('project_name', 'Unknown')}
- 文件数量: {len(state.get('files_to_analyze', []))}

## Git历史分析
{_format_analysis(git_analysis)}

## 代码结构分析
{_format_analysis(structure_analysis)}

## 代码质量分析
{_format_analysis(quality_analysis)}

请生成一份包含以下内容的报告：
1. 项目概述
2. 代码健康度评估
3. 主要发现
4. 技术债务评估
5. 改进建议

请用中文撰写报告。
"""
    
    response = llm.invoke([HumanMessage(content=report_prompt)])
    
    # 生成建议
    recommendations = _generate_recommendations(state)
    
    return {
        "report": response.content,
        "recommendations": recommendations,
        "phase": AnalysisPhase.COMPLETED,
        "analysis_progress": 100,
    }


def _format_analysis(analysis: Dict[str, Any]) -> str:
    """
    功能描述: 格式化分析结果为字符串
    
    Args:
        analysis: 分析结果字典
    
    Returns:
        str: 格式化的字符串
    """
    if not analysis:
        return "无数据"
    
    lines = []
    for key, value in analysis.items():
        if isinstance(value, dict):
            lines.append(f"- {key}:")
            for k, v in list(value.items())[:10]:
                lines.append(f"  - {k}: {v}")
        else:
            lines.append(f"- {key}: {value}")
    
    return "\n".join(lines[:50])


def _generate_recommendations(state: ArchaeologistState) -> List[str]:
    """
    功能描述: 基于分析结果生成建议
    
    Args:
        state: 当前状态
    
    Returns:
        List[str]: 建议列表
    """
    recommendations = []
    
    # 基于技术债务
    tech_debt = state.get("tech_debt_analysis", {})
    if tech_debt:
        health_score = tech_debt.get("health_score", 100)
        if health_score < 50:
            recommendations.append("代码健康度较低，建议进行系统性重构")
        elif health_score < 70:
            recommendations.append("代码存在一定技术债务，建议逐步改进")
        
        if tech_debt.get("total_debt_hours", 0) > 40:
            recommendations.append(f"预计需要 {tech_debt.get('total_debt_hours', 0)} 小时来偿还技术债务")
    
    # 基于代码结构
    structure = state.get("structure_analysis", {})
    if structure:
        stats = structure.get("stats", {})
        if stats.get("total_classes", 0) > 100:
            recommendations.append("项目类数量较多，考虑模块化拆分")
        
        docstring_ratio = stats.get("functions_with_docstring", 0) / max(stats.get("total_functions", 1), 1)
        if docstring_ratio < 0.3:
            recommendations.append("函数文档覆盖率较低，建议添加文档字符串")
    
    # 基于Git历史
    git_analysis = state.get("git_analysis", {})
    if git_analysis:
        fossils = git_analysis.get("fossils", {})
        if fossils.get("fossils_count", 0) > 10:
            recommendations.append(f"发现 {fossils.get('fossils_count', 0)} 个代码化石，建议审查这些长期未修改的代码")
    
    return recommendations


def tool_node(state: ArchaeologistState) -> Dict[str, Any]:
    """
    功能描述: 工具执行节点
    
    Args:
        state: 当前状态
    
    Returns:
        Dict: 状态更新
    """
    tool_executor = ToolNode(CHAT_TOOLS)
    
    messages = state.get("messages", [])
    if not messages:
        return {}
    
    last_message = messages[-1]
    if not hasattr(last_message, "tool_calls") or not last_message.tool_calls:
        return {}
    
    # 执行工具调用
    result = tool_executor.invoke({"messages": messages})
    
    return {
        "messages": result.get("messages", []),
    }


def should_continue(state: ArchaeologistState) -> Literal["tools", "end"]:
    """
    功能描述: 决定是否继续执行工具
    
    Args:
        state: 当前状态
    
    Returns:
        str: 下一个节点名称
    """
    messages = state.get("messages", [])
    if not messages:
        return "end"
    
    last_message = messages[-1]
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "tools"
    
    return "end"


def route_by_phase(state: ArchaeologistState) -> str:
    """
    功能描述: 根据阶段路由到下一个节点
    
    Args:
        state: 当前状态
    
    Returns:
        str: 下一个节点名称
    """
    phase = state.get("phase", AnalysisPhase.INIT)
    
    if phase == AnalysisPhase.INIT:
        return "init"
    elif phase == AnalysisPhase.SCANNING:
        return "coordinator"
    elif phase == AnalysisPhase.HISTORY_ANALYSIS:
        return "history_analysis"
    elif phase == AnalysisPhase.STRUCTURE_ANALYSIS:
        return "structure_analysis"
    elif phase == AnalysisPhase.QUALITY_ANALYSIS:
        return "quality_analysis"
    elif phase == AnalysisPhase.REPORT_GENERATION:
        return "report_generation"
    elif phase == AnalysisPhase.COMPLETED:
        return END
    elif phase == AnalysisPhase.ERROR:
        return END
    else:
        return "coordinator"


def create_analysis_workflow() -> StateGraph:
    """
    功能描述: 创建完整分析工作流
    
    Returns:
        StateGraph: 编译后的工作流
    """
    workflow = StateGraph(ArchaeologistState)
    
    # 添加节点
    workflow.add_node("init", init_node)
    workflow.add_node("history_analysis", history_analysis_node)
    workflow.add_node("structure_analysis", structure_analysis_node)
    workflow.add_node("quality_analysis", quality_analysis_node)
    workflow.add_node("report_generation", report_generation_node)
    
    # 设置入口
    workflow.set_entry_point("init")
    
    # 添加边
    workflow.add_edge("init", "history_analysis")
    workflow.add_edge("history_analysis", "structure_analysis")
    workflow.add_edge("structure_analysis", "quality_analysis")
    workflow.add_edge("quality_analysis", "report_generation")
    workflow.add_edge("report_generation", END)
    
    return workflow.compile()


def create_chat_workflow() -> StateGraph:
    """
    功能描述: 创建交互式聊天工作流
    
    Returns:
        StateGraph: 编译后的工作流
    """
    workflow = StateGraph(ArchaeologistState)
    
    # 添加节点
    workflow.add_node("init", init_node)
    workflow.add_node("coordinator", coordinator_node)
    workflow.add_node("tools", tool_node)
    
    # 设置入口
    workflow.set_entry_point("init")
    
    # 添加边
    workflow.add_edge("init", "coordinator")
    workflow.add_conditional_edges(
        "coordinator",
        should_continue,
        {
            "tools": "tools",
            "end": END,
        }
    )
    workflow.add_edge("tools", "coordinator")
    
    return workflow.compile()


class CodeArchaeologist:
    """
    功能描述: 代码考古学家主类，提供高级API
    """
    
    def __init__(self, project_path: str):
        """
        功能描述: 初始化代码考古学家
        
        Args:
            project_path: 项目路径
        """
        self.project_path = project_path
        self.project_name = Path(project_path).name
        self.analysis_workflow = create_analysis_workflow()
        self.chat_workflow = create_chat_workflow()
        self._state = None
    
    def analyze(self) -> Dict[str, Any]:
        """
        功能描述: 执行完整的项目分析
        
        Returns:
            Dict: 分析结果
        """
        initial_state = create_initial_state(
            project_path=self.project_path,
            project_name=self.project_name,
        )
        
        result = self.analysis_workflow.invoke(initial_state)
        self._state = result

        # 将分析结果持久化并提取知识条目（失败不影响报告返回）
        persist_summary = None
        try:
            from ..storage import AnalysisPersistence

            persistence = AnalysisPersistence(self.project_path, self.project_name)
            persist_summary = persistence.persist_all(result)
        except Exception:
            persist_summary = None

        return {
            "report": result.get("report"),
            "recommendations": result.get("recommendations", []),
            "git_analysis": result.get("git_analysis"),
            "structure_analysis": result.get("structure_analysis"),
            "quality_analysis": result.get("quality_analysis"),
            "tech_debt_analysis": result.get("tech_debt_analysis"),
            "persistence": persist_summary,
        }
    
    def chat(self, query: str) -> str:
        """
        功能描述: 交互式查询
        
        Args:
            query: 用户查询
        
        Returns:
            str: AI回答
        """
        initial_state = create_initial_state(
            project_path=self.project_path,
            project_name=self.project_name,
            query=query,
        )
        
        result = self.chat_workflow.invoke(initial_state)
        
        # 提取最后的AI消息
        messages = result.get("messages", [])
        for msg in reversed(messages):
            if isinstance(msg, AIMessage):
                return msg.content
        
        return "无法生成回答"
    
    def get_tech_debt_report(self) -> Dict[str, Any]:
        """
        功能描述: 获取技术债务报告
        
        Returns:
            Dict: 技术债务报告
        """
        result = estimate_tech_debt.invoke({
            "directory": self.project_path,
        })
        return result
    
    def get_code_structure(self) -> Dict[str, Any]:
        """
        功能描述: 获取代码结构
        
        Returns:
            Dict: 代码结构
        """
        result = analyze_code_structure.invoke({
            "directory": self.project_path,
            "file_extensions": [".py"],
        })
        return result
    
    def get_git_history(self, max_commits: int = 100) -> Dict[str, Any]:
        """
        功能描述: 获取Git历史
        
        Args:
            max_commits: 最大提交数
        
        Returns:
            Dict: Git历史
        """
        result = analyze_git_history.invoke({
            "repo_path": self.project_path,
            "max_commits": max_commits,
        })
        return result
    
    def find_code_fossils(self, days_threshold: int = 365) -> Dict[str, Any]:
        """
        功能描述: 查找代码化石
        
        Args:
            days_threshold: 天数阈值
        
        Returns:
            Dict: 代码化石列表
        """
        result = detect_code_fossils.invoke({
            "repo_path": self.project_path,
            "days_threshold": days_threshold,
        })
        return result
    
    def analyze_file(self, file_path: str) -> Dict[str, Any]:
        """
        功能描述: 分析单个文件
        
        Args:
            file_path: 文件路径
        
        Returns:
            Dict: 文件分析结果
        """
        full_path = os.path.join(self.project_path, file_path)
        
        # AST分析
        ast_result = analyze_python_file.invoke({"file_path": full_path})
        
        # 复杂度分析
        complexity_result = calculate_complexity.invoke({"file_path": full_path})
        
        # 代码异味
        smells_result = identify_code_smells.invoke({"file_path": full_path})
        
        return {
            "ast": ast_result,
            "complexity": complexity_result,
            "smells": smells_result,
        }

    def search(self, query: str, n_results: int = 5) -> Dict[str, Any]:
        """
        功能描述: 在已分析项目的知识库中进行语义检索（向量优先，降级关键词）

        Args:
            query: 检索问题
            n_results: 返回结果数量

        Returns:
            Dict: 检索结果 {"query","count","results","backend"}
        """
        from ..storage import AnalysisPersistence

        persistence = AnalysisPersistence(self.project_path, self.project_name)
        persistence._lookup_project_id()
        if not persistence.project_id:
            return {
                "query": query,
                "count": 0,
                "results": [],
                "hint": "该项目尚未分析，请先运行 analyze 生成知识库。",
            }
        results = persistence.search(query, n_results=n_results)
        return {
            "query": query,
            "count": len(results),
            "results": results,
            "backend": "vector" if persistence.vector_available else "sqlite_keyword",
        }
