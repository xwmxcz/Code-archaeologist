"""
Git提交模型
功能描述: 定义Git提交的数据结构
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, Any, List
from enum import Enum
import uuid


class ChangeType(str, Enum):
    """
    功能描述: 变更类型枚举
    """
    FEATURE = "feature"      # 新功能
    BUGFIX = "bugfix"        # Bug修复
    REFACTOR = "refactor"    # 重构
    DOCS = "docs"            # 文档
    STYLE = "style"          # 代码风格
    TEST = "test"            # 测试
    CHORE = "chore"          # 杂项
    PERF = "perf"            # 性能优化
    UNKNOWN = "unknown"      # 未知


@dataclass
class FileChange:
    """
    功能描述: 文件变更信息
    """
    path: str
    insertions: int = 0
    deletions: int = 0
    status: str = "modified"  # added/modified/deleted/renamed
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "insertions": self.insertions,
            "deletions": self.deletions,
            "status": self.status,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FileChange":
        return cls(
            path=data.get("path", ""),
            insertions=data.get("insertions", 0),
            deletions=data.get("deletions", 0),
            status=data.get("status", "modified"),
        )


@dataclass
class Commit:
    """
    功能描述: Git提交模型
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str = ""
    
    # Git信息
    hash: str = ""                           # 完整commit hash
    short_hash: str = ""                     # 短hash (7位)
    author: str = ""                         # 作者名
    author_email: str = ""                   # 作者邮箱
    date: Optional[datetime] = None          # 提交时间
    message: str = ""                        # 提交信息
    
    # 变更统计
    files_changed: int = 0                   # 变更文件数
    insertions: int = 0                      # 新增行数
    deletions: int = 0                       # 删除行数
    file_changes: List[FileChange] = field(default_factory=list)  # 文件变更详情
    
    # 分析结果
    is_major_change: bool = False            # 是否是重大变更
    change_type: ChangeType = ChangeType.UNKNOWN  # 变更类型
    affected_modules: List[str] = field(default_factory=list)  # 影响的模块
    
    # 关联信息
    parent_hashes: List[str] = field(default_factory=list)  # 父提交hash
    is_merge: bool = False                   # 是否是合并提交
    
    def to_dict(self) -> Dict[str, Any]:
        """
        功能描述: 转换为字典
        Returns:
            Dict: 提交信息字典
        """
        return {
            "id": self.id,
            "project_id": self.project_id,
            "hash": self.hash,
            "short_hash": self.short_hash,
            "author": self.author,
            "author_email": self.author_email,
            "date": self.date.isoformat() if self.date else None,
            "message": self.message,
            "files_changed": self.files_changed,
            "insertions": self.insertions,
            "deletions": self.deletions,
            "file_changes": [fc.to_dict() for fc in self.file_changes],
            "is_major_change": self.is_major_change,
            "change_type": self.change_type.value,
            "affected_modules": self.affected_modules,
            "parent_hashes": self.parent_hashes,
            "is_merge": self.is_merge,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Commit":
        """
        功能描述: 从字典创建实例
        Args:
            data: 提交信息字典
        Returns:
            Commit: 提交实例
        """
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            project_id=data.get("project_id", ""),
            hash=data.get("hash", ""),
            short_hash=data.get("short_hash", ""),
            author=data.get("author", ""),
            author_email=data.get("author_email", ""),
            date=datetime.fromisoformat(data["date"]) if data.get("date") else None,
            message=data.get("message", ""),
            files_changed=data.get("files_changed", 0),
            insertions=data.get("insertions", 0),
            deletions=data.get("deletions", 0),
            file_changes=[FileChange.from_dict(fc) for fc in data.get("file_changes", [])],
            is_major_change=data.get("is_major_change", False),
            change_type=ChangeType(data.get("change_type", "unknown")),
            affected_modules=data.get("affected_modules", []),
            parent_hashes=data.get("parent_hashes", []),
            is_merge=data.get("is_merge", False),
        )
    
    @property
    def total_changes(self) -> int:
        """
        功能描述: 获取总变更行数
        Returns:
            int: 总变更行数
        """
        return self.insertions + self.deletions
    
    @property
    def title(self) -> str:
        """
        功能描述: 获取提交标题（第一行）
        Returns:
            str: 提交标题
        """
        return self.message.split("\n")[0] if self.message else ""
    
    @classmethod
    def detect_change_type(cls, message: str) -> ChangeType:
        """
        功能描述: 从提交信息检测变更类型
        Args:
            message: 提交信息
        Returns:
            ChangeType: 变更类型
        """
        message_lower = message.lower()
        
        # 检测常见的提交前缀
        if message_lower.startswith(("feat:", "feat(", "feature:")):
            return ChangeType.FEATURE
        elif message_lower.startswith(("fix:", "fix(", "bugfix:", "bug:")):
            return ChangeType.BUGFIX
        elif message_lower.startswith(("refactor:", "refactor(")):
            return ChangeType.REFACTOR
        elif message_lower.startswith(("docs:", "doc:")):
            return ChangeType.DOCS
        elif message_lower.startswith(("style:", "format:")):
            return ChangeType.STYLE
        elif message_lower.startswith(("test:", "tests:")):
            return ChangeType.TEST
        elif message_lower.startswith(("chore:", "build:", "ci:")):
            return ChangeType.CHORE
        elif message_lower.startswith(("perf:", "performance:")):
            return ChangeType.PERF
        
        # 检测关键词
        if any(kw in message_lower for kw in ["add", "new", "implement", "feature"]):
            return ChangeType.FEATURE
        elif any(kw in message_lower for kw in ["fix", "bug", "issue", "error", "crash"]):
            return ChangeType.BUGFIX
        elif any(kw in message_lower for kw in ["refactor", "restructure", "reorganize"]):
            return ChangeType.REFACTOR
        elif any(kw in message_lower for kw in ["doc", "readme", "comment"]):
            return ChangeType.DOCS
        elif any(kw in message_lower for kw in ["test", "spec"]):
            return ChangeType.TEST
        
        return ChangeType.UNKNOWN
    
    def __str__(self) -> str:
        return f"Commit({self.short_hash}, {self.title[:50]})"
    
    def __repr__(self) -> str:
        return self.__str__()