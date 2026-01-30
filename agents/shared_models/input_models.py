# -*- coding: utf-8 -*-
"""
[DL] 输入数据结构

定义场景和分镜提取的输入数据模型
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class CharacterInfo:
    """角色信息（输入）"""
    id: int
    name: str
    name_aliases: List[str] = field(default_factory=list)
    gender: Optional[str] = None
    age: Optional[str] = None
    role_type: Optional[str] = None
    personality: Optional[str] = None
    appearance: Optional[str] = None
    prompt: Optional[str] = None
    image_url: Optional[str] = None  # 角色参考图 URL
    
    def get_all_names(self) -> List[str]:
        """获取所有可能的称呼"""
        return [self.name] + (self.name_aliases or [])
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "name_aliases": self.name_aliases,
            "gender": self.gender,
            "age": self.age,
            "role_type": self.role_type,
            "personality": self.personality,
            "appearance": self.appearance,
            "prompt": self.prompt,
            "image_url": self.image_url,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CharacterInfo":
        return cls(
            id=data.get("id", 0),
            name=data.get("name", ""),
            name_aliases=data.get("name_aliases", []),
            gender=data.get("gender"),
            age=data.get("age"),
            role_type=data.get("role_type"),
            personality=data.get("personality"),
            appearance=data.get("appearance"),
            prompt=data.get("prompt"),
            image_url=data.get("image_url"),
        )


@dataclass
class StyleAnchorInfo:
    """风格锚点信息（输入）"""
    base_style: str
    style_prompt: str
    style_description: Optional[str] = None  # 详细风格描述
    negative_prompt: Optional[str] = None
    lighting_style: Optional[str] = None
    color_palette: Optional[Dict] = None
    reference_images: Optional[List[str]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "base_style": self.base_style,
            "style_prompt": self.style_prompt,
            "style_description": self.style_description,
            "negative_prompt": self.negative_prompt,
            "lighting_style": self.lighting_style,
            "color_palette": self.color_palette,
            "reference_images": self.reference_images,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StyleAnchorInfo":
        return cls(
            base_style=data.get("base_style", ""),
            style_prompt=data.get("style_prompt", ""),
            style_description=data.get("style_description"),
            negative_prompt=data.get("negative_prompt"),
            lighting_style=data.get("lighting_style"),
            color_palette=data.get("color_palette"),
            reference_images=data.get("reference_images"),
        )


@dataclass
class ProjectMetaInfo:
    """项目元数据（输入）"""
    genre: Optional[str] = None
    era: Optional[str] = None
    tone: Optional[str] = None
    world_setting: Optional[str] = None
    synopsis: Optional[str] = None
    default_aspect_ratio: str = "16:9"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "genre": self.genre,
            "era": self.era,
            "tone": self.tone,
            "world_setting": self.world_setting,
            "synopsis": self.synopsis,
            "default_aspect_ratio": self.default_aspect_ratio,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ProjectMetaInfo":
        return cls(
            genre=data.get("genre"),
            era=data.get("era"),
            tone=data.get("tone"),
            world_setting=data.get("world_setting"),
            synopsis=data.get("synopsis"),
            default_aspect_ratio=data.get("default_aspect_ratio", "16:9"),
        )


@dataclass
class PropInfo:
    """道具信息（输入）"""
    id: int
    name: str
    name_aliases: List[str] = field(default_factory=list)  # 道具别名列表
    category: Optional[str] = None
    significance: str = "normal"
    description: Optional[str] = None
    prompt: Optional[str] = None
    image_url: Optional[str] = None  # 道具参考图 URL
    
    def get_all_names(self) -> List[str]:
        """获取所有可能的称呼（主名称 + 别名）"""
        return [self.name] + (self.name_aliases or [])
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "name_aliases": self.name_aliases,
            "category": self.category,
            "significance": self.significance,
            "description": self.description,
            "prompt": self.prompt,
            "image_url": self.image_url,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PropInfo":
        return cls(
            id=data.get("id", 0),
            name=data.get("name", ""),
            name_aliases=data.get("name_aliases", []),
            category=data.get("category"),
            significance=data.get("significance", "normal"),
            description=data.get("description"),
            prompt=data.get("prompt"),
            image_url=data.get("image_url"),
        )

