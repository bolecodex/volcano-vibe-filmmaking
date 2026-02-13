# -*- coding: utf-8 -*-
"""
📦 数据模型定义

定义提取结果的数据结构
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import Enum


class EntityType(Enum):
    """实体类型"""
    CHARACTER = "character"
    ITEM = "item"


class RoleType(Enum):
    """角色类型"""
    PROTAGONIST = "protagonist"    # 主角
    SUPPORTING = "supporting"      # 配角
    MINOR = "minor"               # 次要角色
    EXTRA = "extra"               # 群演


class ItemCategory(Enum):
    """道具类型"""
    WEAPON = "weapon"             # 武器
    EQUIPMENT = "equipment"       # 装备
    ARTIFACT = "artifact"         # 神器/法宝
    TOOL = "tool"                 # 工具
    CONSUMABLE = "consumable"     # 消耗品
    VEHICLE = "vehicle"           # 载具
    OTHER = "other"               # 其他


class Significance(Enum):
    """重要程度"""
    KEY = "key"                   # 关键
    IMPORTANT = "important"       # 重要
    NORMAL = "normal"             # 普通


@dataclass
class ExtractedCharacter:
    """提取的角色信息"""
    # 基础信息
    name: str
    name_pinyin: str = ""  # 角色名拼音（小写无空格，如 chenyu）
    gender: str = "未知"
    age: str = ""
    role_type: str = "minor"
    
    # 详细描述
    personality: str = ""
    appearance: str = ""  # 综合外貌描述
    hairstyle: str = ""  # 发型描述（发色+发型+特点）
    facial_features: str = ""  # 五官样貌（眉眼、鼻梁、肤色、气质等）
    outfit: str = ""  # 服装描述（款式、颜色、配饰、细节）
    pose: str = "正面站立"  # 动作姿势
    background: str = ""
    abilities: str = ""
    
    # 角色文字描述（非绘图用，用于介绍角色）
    description: str = ""
    
    # 别名
    aliases: List[str] = field(default_factory=list)
    
    # 原文引用
    text_references: List[str] = field(default_factory=list)
    appearance_count: int = 0
    first_appearance: str = ""
    
    # 生成的提示词（三段式中文格式：风格+形象+视图）
    prompt: str = ""
    prompt_cn: str = ""  # 保留兼容
    negative_prompt: str = ""  # 保留兼容
    
    # 数据库相关
    db_character_id: Optional[int] = None
    save_status: str = "pending"  # pending/saved/updated/skipped/error
    save_message: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "name_pinyin": self.name_pinyin,
            "gender": self.gender,
            "age": self.age,
            "role_type": self.role_type,
            "personality": self.personality,
            "appearance": self.appearance,
            "hairstyle": self.hairstyle,
            "facial_features": self.facial_features,
            "outfit": self.outfit,
            "pose": self.pose,
            "background": self.background,
            "abilities": self.abilities,
            "description": self.description,
            "aliases": self.aliases,
            "text_references": self.text_references,
            "appearance_count": self.appearance_count,
            "first_appearance": self.first_appearance,
            "prompt": self.prompt,
            "prompt_cn": self.prompt_cn,
            "negative_prompt": self.negative_prompt,
            "db_character_id": self.db_character_id,
            "save_status": self.save_status,
            "save_message": self.save_message,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExtractedCharacter":
        return cls(
            name=data.get("name", ""),
            name_pinyin=data.get("name_pinyin", ""),
            gender=data.get("gender", "未知"),
            age=data.get("age", ""),
            role_type=data.get("role_type", "minor"),
            personality=data.get("personality", ""),
            appearance=data.get("appearance", ""),
            hairstyle=data.get("hairstyle", ""),
            facial_features=data.get("facial_features", ""),
            outfit=data.get("outfit", ""),
            pose=data.get("pose", "正面站立"),
            background=data.get("background", ""),
            abilities=data.get("abilities", ""),
            description=data.get("description", ""),
            aliases=data.get("aliases", []),
            text_references=data.get("text_references", []),
            appearance_count=data.get("appearance_count", 0),
            first_appearance=data.get("first_appearance", ""),
            prompt=data.get("prompt", ""),
            prompt_cn=data.get("prompt_cn", ""),
            negative_prompt=data.get("negative_prompt", ""),
            db_character_id=data.get("db_character_id"),
            save_status=data.get("save_status", "pending"),
            save_message=data.get("save_message", ""),
        )


@dataclass
class ExtractedItem:
    """提取的道具信息"""
    # 基础信息
    name: str
    name_pinyin: str = ""  # 道具名拼音（小写无空格，如 qingmingjian）
    category: str = "other"       # weapon/equipment/artifact/tool/consumable/vehicle/other
    significance: str = "normal"  # key/important/normal
    
    # 详细描述（用于绘图提示词）
    item_type: str = ""  # 类型描述（长剑/法杖/护甲/玉佩等）
    material: str = ""  # 材质描述
    main_color: str = ""  # 主色调
    craft_pattern: str = ""  # 工艺纹样（装饰花纹、雕刻、镶嵌等）
    item_state: str = "静置展示"  # 道具状态（发光/古旧/静置展示等）
    aura: str = ""  # 整体气质
    
    # 综合描述（非绘图用）
    description: str = ""
    abilities: str = ""           # 能力/功效
    origin: str = ""              # 来源/出处
    history: str = ""             # 历史/传说
    
    # 别名
    aliases: List[str] = field(default_factory=list)
    
    # 关联信息
    owner_name: Optional[str] = None       # 持有者名称
    owner_character_id: Optional[int] = None  # 持有者角色 ID
    
    # 原文引用
    text_references: List[str] = field(default_factory=list)
    appearance_count: int = 0
    first_appearance: str = ""
    
    # 生成的提示词（三段式中文格式：风格+道具+视图）
    prompt: str = ""
    prompt_cn: str = ""  # 保留兼容
    negative_prompt: str = ""  # 保留兼容
    
    # 数据库相关
    db_item_id: Optional[int] = None
    save_status: str = "pending"
    save_message: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "name_pinyin": self.name_pinyin,
            "category": self.category,
            "significance": self.significance,
            "item_type": self.item_type,
            "material": self.material,
            "main_color": self.main_color,
            "craft_pattern": self.craft_pattern,
            "item_state": self.item_state,
            "aura": self.aura,
            "description": self.description,
            "abilities": self.abilities,
            "origin": self.origin,
            "history": self.history,
            "aliases": self.aliases,
            "owner_name": self.owner_name,
            "owner_character_id": self.owner_character_id,
            "text_references": self.text_references,
            "appearance_count": self.appearance_count,
            "first_appearance": self.first_appearance,
            "prompt": self.prompt,
            "prompt_cn": self.prompt_cn,
            "negative_prompt": self.negative_prompt,
            "db_item_id": self.db_item_id,
            "save_status": self.save_status,
            "save_message": self.save_message,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExtractedItem":
        return cls(
            name=data.get("name", ""),
            name_pinyin=data.get("name_pinyin", ""),
            category=data.get("category", "other"),
            significance=data.get("significance", "normal"),
            item_type=data.get("item_type", ""),
            material=data.get("material", ""),
            main_color=data.get("main_color", ""),
            craft_pattern=data.get("craft_pattern", ""),
            item_state=data.get("item_state", "静置展示"),
            aura=data.get("aura", ""),
            description=data.get("description", ""),
            abilities=data.get("abilities", ""),
            origin=data.get("origin", ""),
            history=data.get("history", ""),
            aliases=data.get("aliases", []),
            owner_name=data.get("owner_name") or data.get("owner"),
            owner_character_id=data.get("owner_character_id"),
            text_references=data.get("text_references", []),
            appearance_count=data.get("appearance_count", 0),
            first_appearance=data.get("first_appearance", ""),
            prompt=data.get("prompt", ""),
            prompt_cn=data.get("prompt_cn", ""),
            negative_prompt=data.get("negative_prompt", ""),
            db_item_id=data.get("db_item_id"),
            save_status=data.get("save_status", "pending"),
            save_message=data.get("save_message", ""),
        )


@dataclass
class EntityRelationship:
    """实体间的关联关系"""
    source_type: str        # character/item
    source_name: str
    target_type: str        # character/item
    target_name: str
    
    source_id: Optional[int] = None
    target_id: Optional[int] = None
    relationship: str = ""  # OWNS/USES/BELONGS_TO
    description: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_type": self.source_type,
            "source_name": self.source_name,
            "source_id": self.source_id,
            "target_type": self.target_type,
            "target_name": self.target_name,
            "target_id": self.target_id,
            "relationship": self.relationship,
            "description": self.description,
        }


@dataclass
class ExtractionState:
    """提取状态"""
    content: str = ""
    content_length: int = 0
    source_file: Optional[str] = None
    
    # 风格设定
    style_prompt: str = ""
    negative_prompt: str = ""
    style_name: str = ""
    style_description: str = ""  # 详细风格描述，用于 prompt 的"风格"字段
    
    # 提取结果
    characters: List[ExtractedCharacter] = field(default_factory=list)
    items: List[ExtractedItem] = field(default_factory=list)
    relationships: List[EntityRelationship] = field(default_factory=list)
    
    # 状态
    is_loaded: bool = False
    is_extracted: bool = False
    is_saved: bool = False
    
    # 错误
    errors: List[str] = field(default_factory=list)
    
    def reset(self):
        """重置状态"""
        self.content = ""
        self.content_length = 0
        self.source_file = None
        self.style_prompt = ""
        self.negative_prompt = ""
        self.style_name = ""
        self.characters = []
        self.items = []
        self.relationships = []
        self.is_loaded = False
        self.is_extracted = False
        self.is_saved = False
        self.errors = []
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "content_length": self.content_length,
            "source_file": self.source_file,
            "style_prompt": self.style_prompt,
            "style_name": self.style_name,
            "characters_count": len(self.characters),
            "items_count": len(self.items),
            "relationships_count": len(self.relationships),
            "is_loaded": self.is_loaded,
            "is_extracted": self.is_extracted,
            "is_saved": self.is_saved,
            "errors": self.errors,
        }


@dataclass
class ExtractionResult:
    """提取结果"""
    success: bool = False
    characters: List[ExtractedCharacter] = field(default_factory=list)
    items: List[ExtractedItem] = field(default_factory=list)
    relationships: List[EntityRelationship] = field(default_factory=list)
    
    # 统计
    characters_count: int = 0
    items_count: int = 0
    saved_characters: int = 0
    saved_items: int = 0
    
    # 错误
    errors: List[str] = field(default_factory=list)
    
    # 格式化输出
    formatted_output: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "characters": [c.to_dict() for c in self.characters],
            "items": [i.to_dict() for i in self.items],
            "relationships": [r.to_dict() for r in self.relationships],
            # 顶层统计字段（编排器和 SSE 事件使用）
            "characters_count": self.characters_count,
            "items_count": self.items_count,
            "saved_characters": self.saved_characters,
            "saved_items": self.saved_items,
            # 保留 statistics 嵌套结构（向后兼容）
            "statistics": {
                "characters_count": self.characters_count,
                "items_count": self.items_count,
                "saved_characters": self.saved_characters,
                "saved_items": self.saved_items,
            },
            "errors": self.errors,
            "formatted_output": self.formatted_output,
        }

