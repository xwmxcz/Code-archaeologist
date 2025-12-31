"""
代码考古学家 (Code Archaeologist)
功能描述: 智能代码库分析助手，帮助开发者理解遗留代码
"""

from .graph import CodeArchaeologist
from .utils.config import Config, get_config

__version__ = "0.1.0"
__author__ = "Code Archaeologist Team"

__all__ = [
    "CodeArchaeologist",
    "Config",
    "get_config",
    "__version__",
]