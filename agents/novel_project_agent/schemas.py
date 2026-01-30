# -*- coding: utf-8 -*-
"""
[CHART] 数据模型定义

定义 NovelProjectAgent 使用的数据模型
使用 backend/models/project_db 中的 ORM 模型
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from enum import Enum


# ============================================================================
# 枚举定义
# ============================================================================

class AssetStatus(str, Enum):
    """素材状态"""
    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


class AssetType(str, Enum):
    """素材类型"""
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"


class RoleType(str, Enum):
    """角色类型"""
    PROTAGONIST = "protagonist"  # 主角
    SUPPORTING = "supporting"    # 配角
    MINOR = "minor"              # 次要角色
    EXTRA = "extra"              # 群演


class ShotType(str, Enum):
    """镜头类型"""
    EXTREME_WIDE = "extreme_wide"
    WIDE = "wide"
    FULL = "full"
    MEDIUM = "medium"
    MEDIUM_CLOSE = "medium_close"
    CLOSE_UP = "close_up"
    EXTREME_CLOSE = "extreme_close"
    INSERT = "insert"
    POV = "pov"


class CameraAngle(str, Enum):
    """相机角度"""
    EYE_LEVEL = "eye_level"
    HIGH_ANGLE = "high_angle"
    LOW_ANGLE = "low_angle"
    DUTCH_ANGLE = "dutch_angle"
    BIRD_EYE = "bird_eye"
    WORM_EYE = "worm_eye"


class CameraMovement(str, Enum):
    """相机运动"""
    STATIC = "static"
    PAN = "pan"
    TILT = "tilt"
    ZOOM_IN = "zoom_in"
    ZOOM_OUT = "zoom_out"
    DOLLY = "dolly"
    TRACKING = "tracking"
    CRANE = "crane"
    HANDHELD = "handheld"


class StyleCategory(str, Enum):
    """风格分类"""
    ANIME = "anime"
    REALISTIC = "realistic"
    COMIC = "comic"
    WATERCOLOR = "watercolor"
    THREE_D = "3d"
    PIXEL = "pixel"
    SKETCH = "sketch"


# ============================================================================
# Agent State 扩展
# ============================================================================

from typing import TypedDict, Annotated
from operator import add


class NovelProjectAgentState(TypedDict, total=False):
    """
    NovelProjectAgent 扩展状态
    
    用于 SkillMiddleware 动态技能加载
    """
    # 已加载的技能列表
    loaded_skills: Annotated[list[str], add]


# ============================================================================
# 项目上下文
# ============================================================================

@dataclass
class ProjectContext:
    """
    项目上下文
    
    封装当前操作的项目信息，所有工具都会使用此上下文
    """
    project_id: str           # UUID 字符串
    db_id: int                # 数据库主键 ID
    project_name: Optional[str] = None


# ============================================================================
# 简化的数据模型
# ============================================================================

@dataclass
class CharacterInfo:
    """角色信息简化模型"""
    id: Optional[int] = None
    name: str = ""
    gender: str = "未知"
    age: str = ""
    role_type: str = "minor"
    personality: str = ""
    appearance: str = ""
    background: str = ""
    abilities: str = ""
    prompt: str = ""
    project_id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "gender": self.gender,
            "age": self.age,
            "role_type": self.role_type,
            "personality": self.personality,
            "appearance": self.appearance,
            "background": self.background,
            "abilities": self.abilities,
            "prompt": self.prompt,
            "project_id": self.project_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class SceneInfo:
    """场景信息简化模型"""
    id: Optional[int] = None
    scene_number: int = 0
    name: str = ""
    location: str = ""
    time_period: str = ""
    time_of_day: str = ""
    weather: str = ""
    atmosphere: str = ""
    description: str = ""
    prompt: str = ""
    project_id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "scene_number": self.scene_number,
            "name": self.name,
            "location": self.location,
            "time_period": self.time_period,
            "time_of_day": self.time_of_day,
            "weather": self.weather,
            "atmosphere": self.atmosphere,
            "description": self.description,
            "prompt": self.prompt,
            "project_id": self.project_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class ShotInfo:
    """分镜信息简化模型"""
    id: Optional[int] = None
    scene_id: Optional[int] = None
    shot_number: int = 0
    shot_type: str = "medium"
    camera_angle: str = "eye_level"
    camera_movement: str = "static"
    duration_seconds: float = 3.0
    composition: str = ""
    action_description: str = ""
    dialogue: str = ""
    dialogue_speaker: str = ""
    dialogue_type: str = "dialogue"
    image_prompt: str = ""
    video_prompt: str = ""
    sound_effects: str = ""
    bgm_hint: str = ""
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "scene_id": self.scene_id,
            "shot_number": self.shot_number,
            "shot_type": self.shot_type,
            "camera_angle": self.camera_angle,
            "camera_movement": self.camera_movement,
            "duration_seconds": self.duration_seconds,
            "composition": self.composition,
            "action_description": self.action_description,
            "dialogue": self.dialogue,
            "dialogue_speaker": self.dialogue_speaker,
            "dialogue_type": self.dialogue_type,
            "image_prompt": self.image_prompt,
            "video_prompt": self.video_prompt,
            "sound_effects": self.sound_effects,
            "bgm_hint": self.bgm_hint,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class StyleInfo:
    """风格信息简化模型"""
    id: Optional[int] = None
    name: str = ""
    category: str = "anime"
    description: str = ""
    style_prompt: str = ""
    negative_prompt: str = ""
    lighting_style: str = ""
    color_palette: List[str] = field(default_factory=list)
    reference_images: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "description": self.description,
            "style_prompt": self.style_prompt,
            "negative_prompt": self.negative_prompt,
            "lighting_style": self.lighting_style,
            "color_palette": self.color_palette,
            "reference_images": self.reference_images,
            "tags": self.tags,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class PropInfo:
    """道具信息简化模型"""
    id: Optional[int] = None
    name: str = ""
    name_aliases: List[str] = field(default_factory=list)  # 道具别名列表
    category: str = ""
    description: str = ""
    significance: str = "normal"
    prompt: str = ""
    project_id: Optional[int] = None
    owner_character_id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    
    def get_all_names(self) -> List[str]:
        """获取所有可能的称呼（主名称 + 别名）"""
        names = [self.name] if self.name else []
        names.extend(self.name_aliases or [])
        return names
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "name_aliases": self.name_aliases,
            "category": self.category,
            "description": self.description,
            "significance": self.significance,
            "prompt": self.prompt,
            "project_id": self.project_id,
            "owner_character_id": self.owner_character_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class AssetInfo:
    """素材信息简化模型"""
    id: Optional[str] = None
    project_id: Optional[int] = None
    owner_type: str = ""
    owner_id: int = 0
    asset_type: str = "image"
    asset_category: str = ""
    file_path: str = ""
    file_url: str = ""
    file_format: str = ""
    prompt_used: str = ""
    negative_prompt: str = ""
    model_id: str = ""
    status: str = "pending"
    version: int = 1
    is_current: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "owner_type": self.owner_type,
            "owner_id": self.owner_id,
            "asset_type": self.asset_type,
            "asset_category": self.asset_category,
            "file_path": self.file_path,
            "file_url": self.file_url,
            "file_format": self.file_format,
            "prompt_used": self.prompt_used,
            "negative_prompt": self.negative_prompt,
            "model_id": self.model_id,
            "status": self.status,
            "version": self.version,
            "is_current": self.is_current,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


# ============================================================================
# 统计信息模型
# ============================================================================

@dataclass
class ProjectStats:
    """项目统计信息"""
    project_id: int
    project_name: str = ""
    character_count: int = 0
    prop_count: int = 0
    scene_count: int = 0
    shot_count: int = 0
    image_completed: int = 0
    image_pending: int = 0
    image_generating: int = 0
    image_failed: int = 0
    video_completed: int = 0
    audio_completed: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_id": self.project_id,
            "project_name": self.project_name,
            "character_count": self.character_count,
            "prop_count": self.prop_count,
            "scene_count": self.scene_count,
            "shot_count": self.shot_count,
            "image_completed": self.image_completed,
            "image_pending": self.image_pending,
            "image_generating": self.image_generating,
            "image_failed": self.image_failed,
            "video_completed": self.video_completed,
            "audio_completed": self.audio_completed,
        }


__all__ = [
    # 枚举
    'AssetStatus',
    'AssetType',
    'RoleType',
    'ShotType',
    'CameraAngle',
    'CameraMovement',
    'StyleCategory',
    # Agent State
    'NovelProjectAgentState',
    # 上下文
    'ProjectContext',
    # 数据模型
    'CharacterInfo',
    'SceneInfo',
    'ShotInfo',
    'StyleInfo',
    'PropInfo',
    'AssetInfo',
    'ProjectStats',
]
