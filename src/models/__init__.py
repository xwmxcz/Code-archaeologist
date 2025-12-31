"""
数据模型模块
功能描述: 定义所有核心数据模型
"""

from .project import Project
from .code_file import CodeFile
from .commit import Commit
from .dependency import Dependency
from .tech_debt import TechDebt, DebtType, Severity
from .knowledge import KnowledgeEntry

__all__ = [
    "Project",
    "CodeFile", 
    "Commit",
    "Dependency",
    "TechDebt",
    "DebtType",
    "Severity",
    "KnowledgeEntry",
]