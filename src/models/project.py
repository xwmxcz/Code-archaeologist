"""
项目模型
功能描述: 定义项目的数据结构
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, Any
import uuid


@dataclass
class ProjectStats:
    """
    功能描述: 项目统计信息
    """
    total_files: int = 0
    total_lines: int = 0
    total_commits: int = 0
    contributors_count: int = 0
    
    # 按语言统计
    lines_by_language: Dict[str, int] = field(default_factory=dict)
    files_by_language: Dict[str, int] = field(default_factory=dict)
    
    # 质量指标
    avg_complexity: float = 0.0
    max_complexity: float = 0.0
    tech_debt_score: float = 0.0
    fossil_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """
        功能描述: 转换为字典
        Returns:
            Dict: 统计信息字典
        """
        return {
            "total_files": self.total_files,
            "total_lines": self.total_lines,
            "total_commits": self.total_commits,
            "contributors_count": self.contributors_count,
            "lines_by_language": self.lines_by_language,
            "files_by_language": self.files_by_language,
            "avg_complexity": self.avg_complexity,
            "max_complexity": self.max_complexity,
            "tech_debt_score": self.tech_debt_score,
            "fossil_count": self.fossil_count,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ProjectStats":
        """
        功能描述: 从字典创建实例
        Args:
            data: 统计信息字典
        Returns:
            ProjectStats: 统计信息实例
        """
        return cls(
            total_files=data.get("total_files", 0),
            total_lines=data.get("total_lines", 0),
            total_commits=data.get("total_commits", 0),
            contributors_count=data.get("contributors_count", 0),
            lines_by_language=data.get("lines_by_language", {}),
            files_by_language=data.get("files_by_language", {}),
            avg_complexity=data.get("avg_complexity", 0.0),
            max_complexity=data.get("max_complexity", 0.0),
            tech_debt_score=data.get("tech_debt_score", 0.0),
            fossil_count=data.get("fossil_count", 0),
        )


@dataclass
class Project:
    """
    功能描述: 项目模型，存储项目基本信息
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    path: str = ""
    repo_url: Optional[str] = None
    primary_language: str = ""
    created_at: datetime = field(default_factory=datetime.now)
    last_analyzed: Optional[datetime] = None
    stats: ProjectStats = field(default_factory=ProjectStats)
    
    # 元数据
    description: Optional[str] = None
    branch: str = "main"
    
    def to_dict(self) -> Dict[str, Any]:
        """
        功能描述: 转换为字典（用于存储）
        Returns:
            Dict: 项目信息字典
        """
        return {
            "id": self.id,
            "name": self.name,
            "path": self.path,
            "repo_url": self.repo_url,
            "primary_language": self.primary_language,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_analyzed": self.last_analyzed.isoformat() if self.last_analyzed else None,
            "stats": self.stats.to_dict(),
            "description": self.description,
            "branch": self.branch,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Project":
        """
        功能描述: 从字典创建实例
        Args:
            data: 项目信息字典
        Returns:
            Project: 项目实例
        """
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            name=data.get("name", ""),
            path=data.get("path", ""),
            repo_url=data.get("repo_url"),
            primary_language=data.get("primary_language", ""),
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else datetime.now(),
            last_analyzed=datetime.fromisoformat(data["last_analyzed"]) if data.get("last_analyzed") else None,
            stats=ProjectStats.from_dict(data.get("stats", {})),
            description=data.get("description"),
            branch=data.get("branch", "main"),
        )
    
    @classmethod
    def from_path(cls, path: str) -> "Project":
        """
        功能描述: 从路径创建项目实例
        Args:
            path: 项目路径
        Returns:
            Project: 项目实例
        """
        from pathlib import Path
        p = Path(path)
        return cls(
            name=p.name,
            path=str(p.absolute()),
        )
    
    def update_stats(self, stats: ProjectStats) -> None:
        """
        功能描述: 更新项目统计信息
        Args:
            stats: 新的统计信息
        """
        self.stats = stats
        self.last_analyzed = datetime.now()
    
    def __str__(self) -> str:
        return f"Project({self.name}, {self.path})"
    
    def __repr__(self) -> str:
        return self.__str__()