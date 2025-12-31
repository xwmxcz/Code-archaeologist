"""
配置管理模块
功能描述: 管理应用程序的所有配置项，支持从环境变量和.env文件加载
"""

import os
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field
from dotenv import load_dotenv


@dataclass
class Config:
    """
    功能描述: 应用程序配置类
    """
    # LLM 配置
    openai_api_key: str = ""
    openai_api_base: str = "https://api.openai.com/v1"
    model_name: str = "gpt-4"
    
    # 分析配置
    default_analysis_depth: str = "standard"  # quick/standard/deep
    fossil_days_threshold: int = 365
    complexity_threshold: int = 10
    duplication_min_lines: int = 6
    major_change_threshold: int = 100
    
    # 存储配置
    data_dir: Path = field(default_factory=lambda: Path("./data"))
    reports_dir: Path = field(default_factory=lambda: Path("./reports"))
    chroma_persist_dir: Path = field(default_factory=lambda: Path("./data/chroma"))
    
    # 向量化配置
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    
    # 日志配置
    log_level: str = "INFO"
    log_file: Optional[Path] = None
    
    def __post_init__(self):
        """
        功能描述: 初始化后处理，确保目录存在
        """
        # 确保数据目录存在
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.chroma_persist_dir.mkdir(parents=True, exist_ok=True)
        
        # 如果指定了日志文件，确保目录存在
        if self.log_file:
            self.log_file.parent.mkdir(parents=True, exist_ok=True)
    
    @classmethod
    def from_env(cls, env_file: Optional[str] = None) -> "Config":
        """
        功能描述: 从环境变量加载配置
        Args:
            env_file: .env文件路径，如果为None则使用默认路径
        Returns:
            Config: 配置实例
        """
        # 加载.env文件
        if env_file:
            load_dotenv(env_file)
        else:
            load_dotenv()
        
        # 从环境变量读取配置
        # 支持多种环境变量名称
        api_base = os.getenv("OPENAI_API_BASE") or os.getenv("BASE_URL") or "https://api.openai.com/v1"
        
        return cls(
            # LLM 配置
            openai_api_key=os.getenv("OPENAI_API_KEY", ""),
            openai_api_base=api_base,
            model_name=os.getenv("MODEL_NAME", "gpt-4"),
            
            # 分析配置
            default_analysis_depth=os.getenv("DEFAULT_ANALYSIS_DEPTH", "standard"),
            fossil_days_threshold=int(os.getenv("FOSSIL_DAYS_THRESHOLD", "365")),
            complexity_threshold=int(os.getenv("COMPLEXITY_THRESHOLD", "10")),
            duplication_min_lines=int(os.getenv("DUPLICATION_MIN_LINES", "6")),
            major_change_threshold=int(os.getenv("MAJOR_CHANGE_THRESHOLD", "100")),
            
            # 存储配置
            data_dir=Path(os.getenv("DATA_DIR", "./data")),
            reports_dir=Path(os.getenv("REPORTS_DIR", "./reports")),
            chroma_persist_dir=Path(os.getenv("CHROMA_PERSIST_DIR", "./data/chroma")),
            
            # 向量化配置
            embedding_model=os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
            
            # 日志配置
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            log_file=Path(os.getenv("LOG_FILE")) if os.getenv("LOG_FILE") else None,
        )
    
    def validate(self) -> bool:
        """
        功能描述: 验证配置是否有效
        Returns:
            bool: 配置是否有效
        """
        # 检查必要的API Key
        if not self.openai_api_key:
            return False
        
        # 检查分析深度是否有效
        if self.default_analysis_depth not in ["quick", "standard", "deep"]:
            return False
        
        return True
    
    def get_llm_config(self) -> dict:
        """
        功能描述: 获取LLM配置字典
        Returns:
            dict: LLM配置
        """
        return {
            "api_key": self.openai_api_key,
            "base_url": self.openai_api_base,
            "model": self.model_name,
        }


# 全局配置实例
_config: Optional[Config] = None


def get_config() -> Config:
    """
    功能描述: 获取全局配置实例（单例模式）
    Returns:
        Config: 配置实例
    """
    global _config
    if _config is None:
        _config = Config.from_env()
    return _config


def init_config(env_file: Optional[str] = None) -> Config:
    """
    功能描述: 初始化全局配置
    Args:
        env_file: .env文件路径
    Returns:
        Config: 配置实例
    """
    global _config
    _config = Config.from_env(env_file)
    return _config