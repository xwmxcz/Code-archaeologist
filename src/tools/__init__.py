"""
工具模块
功能描述: 定义所有LangChain工具
"""

from .git_tools import (
    analyze_git_history,
    get_file_blame,
    find_major_changes,
    get_contributor_stats,
    detect_code_fossils,
    get_file_history,
)

from .quality_tools import (
    calculate_complexity,
    detect_duplications,
    identify_code_smells,
    estimate_tech_debt,
)

from .ast_tools import (
    analyze_python_file,
    extract_dependencies,
    analyze_code_structure,
    find_function_callers,
    find_class_hierarchy,
    get_function_signature,
)

from .search_tools import (
    search_project_knowledge,
)

__all__ = [
    # Git工具
    "analyze_git_history",
    "get_file_blame",
    "find_major_changes",
    "get_contributor_stats",
    "detect_code_fossils",
    "get_file_history",
    # 质量工具
    "calculate_complexity",
    "detect_duplications",
    "identify_code_smells",
    "estimate_tech_debt",
    # AST分析工具
    "analyze_python_file",
    "extract_dependencies",
    "analyze_code_structure",
    "find_function_callers",
    "find_class_hierarchy",
    "get_function_signature",
    # 语义搜索工具
    "search_project_knowledge",
]