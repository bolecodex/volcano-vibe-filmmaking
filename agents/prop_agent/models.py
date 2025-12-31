"""
📦 道具数据模型

定义道具提取相关的数据结构
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any


@dataclass
class Prop:
    """道具信息"""
    name: str  # 道具名称
    description: str  # 道具描述（材质、形状、颜色、纹理、装饰等详细视觉特征，60-80字）
    details: str  # 细节描述（独特细节，30-40字）
    source_chapter: Optional[str] = None  # 来源章节
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "details": self.details,
            "source_chapter": self.source_chapter,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Prop":
        return cls(
            name=data.get("name", ""),
            description=data.get("description", ""),
            details=data.get("details", ""),
            source_chapter=data.get("source_chapter"),
        )


@dataclass
class PropExtractionResult:
    """道具提取结果"""
    props: List[Prop]
    style: str  # 用户指定的画风
    prompts: List[str]  # 生成的提示词列表
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "props": [p.to_dict() for p in self.props],
            "style": self.style,
            "prompts": self.prompts,
        }


@dataclass
class PropState:
    """道具提取状态"""
    chapters: List[Dict[str, Any]] = field(default_factory=list)
    raw_props: List[Prop] = field(default_factory=list)  # 原始提取的道具
    props: List[Prop] = field(default_factory=list)  # 去重后的道具
    style: str = ""  # 用户指定的画风
    prompts: List[str] = field(default_factory=list)  # 生成的提示词
    output_file: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "chapter_count": len(self.chapters),
            "raw_prop_count": len(self.raw_props),
            "prop_count": len(self.props),
            "style": self.style,
            "prompts": self.prompts,
            "output_file": self.output_file,
        }
    
    def get_summary(self) -> Dict[str, Any]:
        return {
            "total_props": len(self.props),
            "style": self.style,
            "prompt_count": len(self.prompts),
        }
