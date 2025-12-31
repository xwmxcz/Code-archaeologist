"""
LangGraph状态定义
功能描述: 定义Agent工作流的状态结构
"""

from typing import TypedDict, Optional, List, Dict, Any, Annotated
from enum import Enum
import operator


class AnalysisPhase(str, Enum):
    """
    功能描述: 分析阶段枚举
    """
    INIT = "init"  # 初始化
    SCANNING = "scanning"  # 扫描项目
    HISTORY_ANALYSIS = "history_analysis"  # 历史分析
    STRUCTURE_ANALYSIS = "structure_analysis"  # 结构分析
    QUALITY_ANALYSIS = "quality_analysis"  # 质量分析
    KNOWLEDGE_EXTRACTION = "knowledge_extraction"  # 知识提取
    REPORT_GENERATION = "report_generation"  # 报告生成
    COMPLETED = "completed"  # 完成
    ERROR = "error"  # 错误


class QueryType(str, Enum):
    """
    功能描述: 查询类型枚举
    """
    GENERAL = "general"  # 通用查询
    HISTORY = "history"  # 历史查询
    STRUCTURE = "structure"  # 结构查询
    QUALITY = "quality"  # 质量查询
    DEPENDENCY = "dependency"  # 依赖查询
    CONTRIBUTOR = "contributor"  # 贡献者查询
    TECH_DEBT = "tech_debt"  # 技术债务查询
    FILE_ANALYSIS = "file_analysis"  # 文件分析
    FUNCTION_ANALYSIS = "function_analysis"  # 函数分析
    CLASS_ANALYSIS = "class_analysis"  # 类分析


class ArchaeologistState(TypedDict, total=False):
    """
    功能描述: 代码考古学家Agent的状态定义
    
    Attributes:
        project_path: 项目路径
        project_name: 项目名称
        phase: 当前分析阶段
        query: 用户查询
        query_type: 查询类型
        messages: 对话消息历史
        
        # 分析结果
        git_analysis: Git历史分析结果
        structure_analysis: 代码结构分析结果
        quality_analysis: 代码质量分析结果
        dependency_analysis: 依赖分析结果
        tech_debt_analysis: 技术债务分析结果
        
        # 中间数据
        files_to_analyze: 待分析的文件列表
        current_file: 当前正在分析的文件
        analysis_progress: 分析进度 (0-100)
        
        # 知识库
        knowledge_entries: 提取的知识条目
        search_results: 搜索结果
        
        # 报告
        report: 生成的报告
        summary: 摘要
        recommendations: 建议列表
        
        # 错误处理
        error: 错误信息
        warnings: 警告列表
    """
    # 基本信息
    project_path: str
    project_name: str
    phase: AnalysisPhase
    query: str
    query_type: QueryType
    messages: Annotated[List[Dict[str, Any]], operator.add]
    
    # 分析结果
    git_analysis: Optional[Dict[str, Any]]
    structure_analysis: Optional[Dict[str, Any]]
    quality_analysis: Optional[Dict[str, Any]]
    dependency_analysis: Optional[Dict[str, Any]]
    tech_debt_analysis: Optional[Dict[str, Any]]
    
    # 中间数据
    files_to_analyze: List[str]
    current_file: Optional[str]
    analysis_progress: int
    
    # 知识库
    knowledge_entries: List[Dict[str, Any]]
    search_results: List[Dict[str, Any]]
    
    # 报告
    report: Optional[str]
    summary: Optional[str]
    recommendations: List[str]
    
    # 错误处理
    error: Optional[str]
    warnings: Annotated[List[str], operator.add]


def create_initial_state(
    project_path: str,
    project_name: Optional[str] = None,
    query: Optional[str] = None,
) -> ArchaeologistState:
    """
    功能描述: 创建初始状态
    
    Args:
        project_path: 项目路径
        project_name: 项目名称，默认从路径提取
        query: 用户查询
    
    Returns:
        ArchaeologistState: 初始状态
    """
    from pathlib import Path
    
    if project_name is None:
        project_name = Path(project_path).name
    
    return ArchaeologistState(
        project_path=project_path,
        project_name=project_name,
        phase=AnalysisPhase.INIT,
        query=query or "",
        query_type=QueryType.GENERAL,
        messages=[],
        git_analysis=None,
        structure_analysis=None,
        quality_analysis=None,
        dependency_analysis=None,
        tech_debt_analysis=None,
        files_to_analyze=[],
        current_file=None,
        analysis_progress=0,
        knowledge_entries=[],
        search_results=[],
        report=None,
        summary=None,
        recommendations=[],
        error=None,
        warnings=[],
    )


class ConversationState(TypedDict, total=False):
    """
    功能描述: 对话状态，用于交互式查询
    
    Attributes:
        messages: 对话消息
        context: 上下文信息
        current_analysis: 当前分析结果
        pending_action: 待执行的操作
    """
    messages: Annotated[List[Dict[str, Any]], operator.add]
    context: Dict[str, Any]
    current_analysis: Optional[Dict[str, Any]]
    pending_action: Optional[str]


def create_conversation_state(
    context: Optional[Dict[str, Any]] = None,
) -> ConversationState:
    """
    功能描述: 创建对话状态
    
    Args:
        context: 上下文信息
    
    Returns:
        ConversationState: 对话状态
    """
    return ConversationState(
        messages=[],
        context=context or {},
        current_analysis=None,
        pending_action=None,
    )