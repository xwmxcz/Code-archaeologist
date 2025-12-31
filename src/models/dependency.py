"""
依赖关系模型
功能描述: 定义模块依赖关系的数据结构
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List
from enum import Enum
import uuid


class DependencyType(str, Enum):
    """
    功能描述: 依赖类型枚举
    """
    IMPORT = "import"        # 导入依赖
    CALL = "call"            # 调用依赖
    INHERIT = "inherit"      # 继承依赖
    IMPLEMENT = "implement"  # 实现依赖
    COMPOSE = "compose"      # 组合依赖
    AGGREGATE = "aggregate"  # 聚合依赖


@dataclass
class Dependency:
    """
    功能描述: 模块依赖关系模型
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str = ""
    
    # 依赖关系
    source_file: str = ""                    # 源文件（依赖方）
    target_file: str = ""                    # 目标文件（被依赖方）
    dependency_type: DependencyType = DependencyType.IMPORT
    
    # 依赖详情
    source_element: str = ""                 # 源元素（函数/类名）
    target_element: str = ""                 # 目标元素（函数/类名）
    line_number: int = 0                     # 依赖发生的行号
    
    # 分析结果
    strength: float = 1.0                    # 依赖强度 (0-1)
    is_circular: bool = False                # 是否是循环依赖的一部分
    
    def to_dict(self) -> Dict[str, Any]:
        """
        功能描述: 转换为字典
        Returns:
            Dict: 依赖信息字典
        """
        return {
            "id": self.id,
            "project_id": self.project_id,
            "source_file": self.source_file,
            "target_file": self.target_file,
            "dependency_type": self.dependency_type.value,
            "source_element": self.source_element,
            "target_element": self.target_element,
            "line_number": self.line_number,
            "strength": self.strength,
            "is_circular": self.is_circular,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Dependency":
        """
        功能描述: 从字典创建实例
        Args:
            data: 依赖信息字典
        Returns:
            Dependency: 依赖实例
        """
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            project_id=data.get("project_id", ""),
            source_file=data.get("source_file", ""),
            target_file=data.get("target_file", ""),
            dependency_type=DependencyType(data.get("dependency_type", "import")),
            source_element=data.get("source_element", ""),
            target_element=data.get("target_element", ""),
            line_number=data.get("line_number", 0),
            strength=data.get("strength", 1.0),
            is_circular=data.get("is_circular", False),
        )
    
    def __str__(self) -> str:
        return f"Dependency({self.source_file} -> {self.target_file})"
    
    def __repr__(self) -> str:
        return self.__str__()


@dataclass
class DependencyGraph:
    """
    功能描述: 依赖图模型，用于存储和分析整个项目的依赖关系
    """
    project_id: str = ""
    dependencies: List[Dependency] = field(default_factory=list)
    
    # 分析结果
    circular_dependencies: List[List[str]] = field(default_factory=list)  # 循环依赖链
    hub_modules: List[str] = field(default_factory=list)  # 核心模块（被大量依赖）
    orphan_modules: List[str] = field(default_factory=list)  # 孤立模块（无依赖关系）
    
    def add_dependency(self, dep: Dependency) -> None:
        """
        功能描述: 添加依赖关系
        Args:
            dep: 依赖关系
        """
        self.dependencies.append(dep)
    
    def get_dependencies_for_file(self, file_path: str) -> List[Dependency]:
        """
        功能描述: 获取指定文件的所有依赖
        Args:
            file_path: 文件路径
        Returns:
            List[Dependency]: 依赖列表
        """
        return [d for d in self.dependencies if d.source_file == file_path]
    
    def get_dependents_for_file(self, file_path: str) -> List[Dependency]:
        """
        功能描述: 获取依赖指定文件的所有文件
        Args:
            file_path: 文件路径
        Returns:
            List[Dependency]: 依赖列表
        """
        return [d for d in self.dependencies if d.target_file == file_path]
    
    def get_all_files(self) -> List[str]:
        """
        功能描述: 获取所有涉及的文件
        Returns:
            List[str]: 文件列表
        """
        files = set()
        for dep in self.dependencies:
            files.add(dep.source_file)
            files.add(dep.target_file)
        return list(files)
    
    def calculate_coupling(self, file_path: str) -> Dict[str, float]:
        """
        功能描述: 计算指定文件的耦合度
        Args:
            file_path: 文件路径
        Returns:
            Dict: 包含传入耦合(Ca)、传出耦合(Ce)、不稳定性(I)
        """
        # 传入耦合：依赖此文件的文件数
        ca = len(set(d.source_file for d in self.get_dependents_for_file(file_path)))
        
        # 传出耦合：此文件依赖的文件数
        ce = len(set(d.target_file for d in self.get_dependencies_for_file(file_path)))
        
        # 不稳定性：Ce / (Ca + Ce)
        instability = ce / (ca + ce) if (ca + ce) > 0 else 0.0
        
        return {
            "afferent_coupling": ca,   # 传入耦合
            "efferent_coupling": ce,   # 传出耦合
            "instability": instability, # 不稳定性
        }
    
    def to_dict(self) -> Dict[str, Any]:
        """
        功能描述: 转换为字典
        Returns:
            Dict: 依赖图字典
        """
        return {
            "project_id": self.project_id,
            "dependencies": [d.to_dict() for d in self.dependencies],
            "circular_dependencies": self.circular_dependencies,
            "hub_modules": self.hub_modules,
            "orphan_modules": self.orphan_modules,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DependencyGraph":
        """
        功能描述: 从字典创建实例
        Args:
            data: 依赖图字典
        Returns:
            DependencyGraph: 依赖图实例
        """
        return cls(
            project_id=data.get("project_id", ""),
            dependencies=[Dependency.from_dict(d) for d in data.get("dependencies", [])],
            circular_dependencies=data.get("circular_dependencies", []),
            hub_modules=data.get("hub_modules", []),
            orphan_modules=data.get("orphan_modules", []),
        )