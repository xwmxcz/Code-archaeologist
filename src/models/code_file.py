"""
代码文件模型
功能描述: 定义代码文件的数据结构
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, Any, List
import uuid


@dataclass
class CodeFile:
    """
    功能描述: 代码文件模型，存储文件分析结果
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str = ""
    path: str = ""                           # 相对路径
    language: str = ""                       # 编程语言
    
    # 基本统计
    lines_of_code: int = 0                   # 代码行数
    lines_blank: int = 0                     # 空行数
    lines_comment: int = 0                   # 注释行数
    
    # 复杂度指标
    complexity: float = 0.0                  # 圈复杂度
    cognitive_complexity: float = 0.0        # 认知复杂度
    maintainability_index: float = 100.0     # 维护性指数 (0-100)
    
    # Git信息
    last_modified: Optional[datetime] = None # 最后修改时间
    last_author: str = ""                    # 最后修改者
    change_frequency: int = 0                # 变更次数
    contributors: List[str] = field(default_factory=list)  # 贡献者列表
    
    # 代码化石检测
    is_fossil: bool = False                  # 是否是代码化石
    fossil_days: Optional[int] = None        # 未修改天数
    
    # 技术债务
    tech_debt_score: float = 0.0             # 技术债务评分
    tech_debt_items: int = 0                 # 技术债务项数
    
    # 结构信息
    functions_count: int = 0                 # 函数数量
    classes_count: int = 0                   # 类数量
    imports_count: int = 0                   # 导入数量
    
    def to_dict(self) -> Dict[str, Any]:
        """
        功能描述: 转换为字典
        Returns:
            Dict: 文件信息字典
        """
        return {
            "id": self.id,
            "project_id": self.project_id,
            "path": self.path,
            "language": self.language,
            "lines_of_code": self.lines_of_code,
            "lines_blank": self.lines_blank,
            "lines_comment": self.lines_comment,
            "complexity": self.complexity,
            "cognitive_complexity": self.cognitive_complexity,
            "maintainability_index": self.maintainability_index,
            "last_modified": self.last_modified.isoformat() if self.last_modified else None,
            "last_author": self.last_author,
            "change_frequency": self.change_frequency,
            "contributors": self.contributors,
            "is_fossil": self.is_fossil,
            "fossil_days": self.fossil_days,
            "tech_debt_score": self.tech_debt_score,
            "tech_debt_items": self.tech_debt_items,
            "functions_count": self.functions_count,
            "classes_count": self.classes_count,
            "imports_count": self.imports_count,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CodeFile":
        """
        功能描述: 从字典创建实例
        Args:
            data: 文件信息字典
        Returns:
            CodeFile: 文件实例
        """
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            project_id=data.get("project_id", ""),
            path=data.get("path", ""),
            language=data.get("language", ""),
            lines_of_code=data.get("lines_of_code", 0),
            lines_blank=data.get("lines_blank", 0),
            lines_comment=data.get("lines_comment", 0),
            complexity=data.get("complexity", 0.0),
            cognitive_complexity=data.get("cognitive_complexity", 0.0),
            maintainability_index=data.get("maintainability_index", 100.0),
            last_modified=datetime.fromisoformat(data["last_modified"]) if data.get("last_modified") else None,
            last_author=data.get("last_author", ""),
            change_frequency=data.get("change_frequency", 0),
            contributors=data.get("contributors", []),
            is_fossil=data.get("is_fossil", False),
            fossil_days=data.get("fossil_days"),
            tech_debt_score=data.get("tech_debt_score", 0.0),
            tech_debt_items=data.get("tech_debt_items", 0),
            functions_count=data.get("functions_count", 0),
            classes_count=data.get("classes_count", 0),
            imports_count=data.get("imports_count", 0),
        )
    
    @property
    def total_lines(self) -> int:
        """
        功能描述: 获取总行数
        Returns:
            int: 总行数
        """
        return self.lines_of_code + self.lines_blank + self.lines_comment
    
    @property
    def comment_ratio(self) -> float:
        """
        功能描述: 获取注释比例
        Returns:
            float: 注释比例 (0-1)
        """
        total = self.lines_of_code + self.lines_comment
        if total == 0:
            return 0.0
        return self.lines_comment / total
    
    @property
    def complexity_level(self) -> str:
        """
        功能描述: 获取复杂度级别
        Returns:
            str: 复杂度级别 (low/medium/high/very_high)
        """
        if self.complexity <= 5:
            return "low"
        elif self.complexity <= 10:
            return "medium"
        elif self.complexity <= 20:
            return "high"
        else:
            return "very_high"
    
    def __str__(self) -> str:
        return f"CodeFile({self.path}, {self.language})"
    
    def __repr__(self) -> str:
        return self.__str__()