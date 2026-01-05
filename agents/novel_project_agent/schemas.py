# -*- coding: utf-8 -*-
"""
📊 数据模型定义

定义 NovelProjectAgent 使用的数据模型
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


# ============================================================================
# 枚举定义
# ============================================================================

class ImageStatus(str, Enum):
    """图片生成状态"""
    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


class StyleType(str, Enum):
    """风格类型"""
    GLOBAL = "global"       # 全局风格
    CHARACTER = "character" # 角色风格
    SCENE = "scene"         # 场景风格


class Gender(str, Enum):
    """性别"""
    MALE = "男性"
    FEMALE = "女性"
    UNKNOWN = "未知"


class AgeGroup(str, Enum):
    """年龄段"""
    CHILD = "儿童"
    TEEN = "青少年"
    YOUNG_ADULT = "青年"
    ADULT = "中年"
    ELDER = "老年"


# ============================================================================
# 项目上下文
# ============================================================================

@dataclass
class ProjectContext:
    """
    项目上下文
    
    封装当前操作的项目信息，所有工具都会使用此上下文
    """
    project_id: int
    project_path: Optional[str] = None
    db_path: Optional[str] = None
    
    # 缓存的项目信息
    project_name: Optional[str] = None
    source_file: Optional[str] = None
    
    def __post_init__(self):
        """初始化后处理"""
        import os
        if self.db_path is None:
            # 使用默认数据库路径
            self.db_path = os.path.join(
                os.path.dirname(__file__), "..", "..", "data", "novel_analysis.db"
            )
            self.db_path = os.path.abspath(self.db_path)


# ============================================================================
# 风格相关模型
# ============================================================================

@dataclass
class StyleInfo:
    """风格信息"""
    id: Optional[int] = None
    name: str = ""
    description: str = ""
    prompt: str = ""
    style_type: str = "global"
    is_default: bool = False
    project_id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "prompt": self.prompt,
            "style_type": self.style_type,
            "is_default": self.is_default,
            "project_id": self.project_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


# ============================================================================
# 角色相关模型
# ============================================================================

@dataclass
class CharacterInfo:
    """角色信息"""
    id: Optional[int] = None
    element_id: Optional[str] = None
    name: str = ""
    gender: str = "未知"
    age_group: str = "青年"
    character_type: str = "human"
    style: str = ""
    tone: str = ""
    prompt: str = ""
    description: str = ""
    
    # 图片相关
    image_status: str = "pending"
    front_image_url: Optional[str] = None
    full_body_image_url: Optional[str] = None
    
    # 关联
    analysis_id: Optional[int] = None
    
    # 时间戳
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "element_id": self.element_id,
            "name": self.name,
            "gender": self.gender,
            "age_group": self.age_group,
            "character_type": self.character_type,
            "style": self.style,
            "tone": self.tone,
            "prompt": self.prompt,
            "description": self.description,
            "image_status": self.image_status,
            "front_image_url": self.front_image_url,
            "full_body_image_url": self.full_body_image_url,
            "analysis_id": self.analysis_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


# ============================================================================
# 场景相关模型
# ============================================================================

@dataclass
class SceneInfo:
    """场景信息"""
    id: Optional[int] = None
    element_id: Optional[str] = None
    name: str = ""
    description: str = ""
    location: str = ""
    time_of_day: str = ""
    atmosphere: str = ""
    prompt: str = ""
    
    # 图片相关
    image_status: str = "pending"
    image_url: Optional[str] = None
    
    # 关联
    analysis_id: Optional[int] = None
    chapter_id: Optional[int] = None
    
    # 包含的角色
    character_ids: List[int] = field(default_factory=list)
    
    # 时间戳
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "element_id": self.element_id,
            "name": self.name,
            "description": self.description,
            "location": self.location,
            "time_of_day": self.time_of_day,
            "atmosphere": self.atmosphere,
            "prompt": self.prompt,
            "image_status": self.image_status,
            "image_url": self.image_url,
            "analysis_id": self.analysis_id,
            "chapter_id": self.chapter_id,
            "character_ids": self.character_ids,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


# ============================================================================
# 分镜相关模型
# ============================================================================

@dataclass
class ShotInfo:
    """分镜信息"""
    id: Optional[int] = None
    element_id: Optional[str] = None
    scene_id: Optional[int] = None
    shot_order: int = 0
    
    # 内容描述
    description: str = ""
    dialogue: str = ""
    action: str = ""
    prompt: str = ""
    
    # 镜头信息
    camera_angle: str = ""  # 远景/中景/近景/特写
    camera_movement: str = "" # 推/拉/摇/移/跟
    duration: float = 3.0   # 时长（秒）
    
    # 图片相关
    image_status: str = "pending"
    image_url: Optional[str] = None
    
    # 关联的角色
    character_ids: List[int] = field(default_factory=list)
    
    # 关联
    analysis_id: Optional[int] = None
    
    # 时间戳
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "element_id": self.element_id,
            "scene_id": self.scene_id,
            "shot_order": self.shot_order,
            "description": self.description,
            "dialogue": self.dialogue,
            "action": self.action,
            "prompt": self.prompt,
            "camera_angle": self.camera_angle,
            "camera_movement": self.camera_movement,
            "duration": self.duration,
            "image_status": self.image_status,
            "image_url": self.image_url,
            "character_ids": self.character_ids,
            "analysis_id": self.analysis_id,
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
    
    # 数量统计
    chapter_count: int = 0
    character_count: int = 0
    scene_count: int = 0
    shot_count: int = 0
    style_count: int = 0
    
    # 图片状态统计
    images_pending: int = 0
    images_completed: int = 0
    images_failed: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_id": self.project_id,
            "project_name": self.project_name,
            "chapter_count": self.chapter_count,
            "character_count": self.character_count,
            "scene_count": self.scene_count,
            "shot_count": self.shot_count,
            "style_count": self.style_count,
            "images_pending": self.images_pending,
            "images_completed": self.images_completed,
            "images_failed": self.images_failed,
        }

