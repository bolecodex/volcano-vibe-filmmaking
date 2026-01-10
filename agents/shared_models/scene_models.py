# -*- coding: utf-8 -*-
"""
🎬 场景数据模型

定义场景提取相关的数据结构
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from agents.shared_models.input_models import (
    CharacterInfo,
    StyleAnchorInfo,
    ProjectMetaInfo,
    PropInfo,
)


@dataclass
class SceneSegment:
    """场景片段（中间结果）"""
    segment_index: int
    start_position: int
    end_position: int
    text_content: str
    transition_type: str = "scene_start"
    transition_hint: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "segment_index": self.segment_index,
            "start_position": self.start_position,
            "end_position": self.end_position,
            "text_content": self.text_content,
            "transition_type": self.transition_type,
            "transition_hint": self.transition_hint,
        }


@dataclass
class SceneCameraAngle:
    """场景多角度镜头信息"""
    # 基础信息
    angle_index: int  # 角度序号（0为主视角）
    angle_name: str  # 角度名称（如：正对、左前、俯拍）
    
    # 数据库 ID（用于分镜匹配）
    id: Optional[int] = None  # 数据库主键
    
    # 镜头参数
    shot_type: str = "wide"  # 景别
    camera_position: Optional[str] = None  # 机位方位
    camera_height: Optional[str] = None  # 机位高度
    focal_length: Optional[str] = None  # 焦段
    shooting_distance: Optional[str] = None  # 拍摄距离
    depth_of_field: Optional[str] = None  # 景深
    focus_point: Optional[str] = None  # 对焦点
    
    # 画面描述
    camera_angle_sentence: Optional[str] = None  # 完整的镜头角度句
    composition_description: Optional[str] = None  # 构图描述
    
    # 生成的提示词
    prompt: Optional[str] = None
    
    # 生成的图像 URL
    image_url: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "angle_index": self.angle_index,
            "angle_name": self.angle_name,
            "shot_type": self.shot_type,
            "camera_position": self.camera_position,
            "camera_height": self.camera_height,
            "focal_length": self.focal_length,
            "shooting_distance": self.shooting_distance,
            "depth_of_field": self.depth_of_field,
            "focus_point": self.focus_point,
            "camera_angle_sentence": self.camera_angle_sentence,
            "composition_description": self.composition_description,
            "prompt": self.prompt,
            "image_url": self.image_url,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SceneCameraAngle":
        return cls(
            id=data.get("id"),
            angle_index=data.get("angle_index", 0),
            angle_name=data.get("angle_name", ""),
            shot_type=data.get("shot_type", "wide"),
            camera_position=data.get("camera_position"),
            camera_height=data.get("camera_height"),
            focal_length=data.get("focal_length"),
            shooting_distance=data.get("shooting_distance"),
            depth_of_field=data.get("depth_of_field"),
            focus_point=data.get("focus_point"),
            camera_angle_sentence=data.get("camera_angle_sentence"),
            composition_description=data.get("composition_description"),
            prompt=data.get("prompt"),
            image_url=data.get("image_url"),
        )


@dataclass
class ExtractedScene:
    """提取的场景信息"""
    # 基础信息
    scene_number: int
    name: str
    
    # 环境信息
    scene_type: Optional[str] = None  # 室内/室外
    location: Optional[str] = None
    time_period: Optional[str] = None
    time_of_day: Optional[str] = None
    weather: Optional[str] = None
    atmosphere: Optional[str] = None
    
    # 场景绘图详细信息
    environment_elements: Optional[str] = None  # 环境元素描述
    spatial_structure: Optional[str] = None  # 空间结构描述
    lighting_description: Optional[str] = None  # 光线描述
    texture_quality: Optional[str] = None  # 质感描述
    
    # 匹配的道具
    matched_props: List[str] = field(default_factory=list)
    
    # 综合描述
    description: Optional[str] = None
    
    # 生成内容（四段式 Prompt）
    prompt: Optional[str] = None
    
    # 多角度镜头列表
    camera_angles: List[SceneCameraAngle] = field(default_factory=list)
    
    # 关联信息
    appearing_character_ids: List[int] = field(default_factory=list)
    
    # 原文引用
    source_text: Optional[str] = None
    source_start_pos: Optional[int] = None
    source_end_pos: Optional[int] = None
    
    # 数据库相关
    db_scene_id: Optional[int] = None
    save_status: str = "pending"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_number": self.scene_number,
            "name": self.name,
            "scene_type": self.scene_type,
            "location": self.location,
            "time_period": self.time_period,
            "time_of_day": self.time_of_day,
            "weather": self.weather,
            "atmosphere": self.atmosphere,
            "environment_elements": self.environment_elements,
            "spatial_structure": self.spatial_structure,
            "lighting_description": self.lighting_description,
            "texture_quality": self.texture_quality,
            "matched_props": self.matched_props,
            "description": self.description,
            "prompt": self.prompt,
            "camera_angles": [a.to_dict() for a in self.camera_angles],
            "appearing_character_ids": self.appearing_character_ids,
            "source_text": self.source_text,
            "source_start_pos": self.source_start_pos,
            "source_end_pos": self.source_end_pos,
            "db_scene_id": self.db_scene_id,
            "save_status": self.save_status,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExtractedScene":
        return cls(
            scene_number=data.get("scene_number", 0),
            name=data.get("name", ""),
            scene_type=data.get("scene_type"),
            location=data.get("location"),
            time_period=data.get("time_period"),
            time_of_day=data.get("time_of_day"),
            weather=data.get("weather"),
            atmosphere=data.get("atmosphere"),
            environment_elements=data.get("environment_elements"),
            spatial_structure=data.get("spatial_structure"),
            lighting_description=data.get("lighting_description"),
            texture_quality=data.get("texture_quality"),
            matched_props=data.get("matched_props", []),
            description=data.get("description"),
            prompt=data.get("prompt"),
            camera_angles=[
                SceneCameraAngle.from_dict(a) 
                for a in data.get("camera_angles", [])
            ],
            appearing_character_ids=data.get("appearing_character_ids", []),
            source_text=data.get("source_text"),
            source_start_pos=data.get("source_start_pos"),
            source_end_pos=data.get("source_end_pos"),
            db_scene_id=data.get("db_scene_id"),
            save_status=data.get("save_status", "pending"),
        )


@dataclass
class SceneExtractionMetadata:
    """场景提取元信息"""
    total_scenes: int = 0
    total_camera_angles: int = 0
    character_appearances: Dict[int, int] = field(default_factory=dict)
    prop_matches: Dict[str, int] = field(default_factory=dict)
    coverage_ratio: float = 0.0
    processing_time_ms: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_scenes": self.total_scenes,
            "total_camera_angles": self.total_camera_angles,
            "character_appearances": self.character_appearances,
            "prop_matches": self.prop_matches,
            "coverage_ratio": self.coverage_ratio,
            "processing_time_ms": self.processing_time_ms,
        }


@dataclass
class SceneExtractionResult:
    """场景提取结果"""
    success: bool = False
    scenes: List[ExtractedScene] = field(default_factory=list)
    metadata: Optional[SceneExtractionMetadata] = None
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    formatted_output: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "scenes": [s.to_dict() for s in self.scenes],
            "metadata": self.metadata.to_dict() if self.metadata else None,
            "warnings": self.warnings,
            "errors": self.errors,
            "formatted_output": self.formatted_output,
        }


@dataclass
class SceneExtractorState:
    """场景提取器状态"""
    # 输入
    screenplay: str = ""
    screenplay_length: int = 0
    source_file: Optional[str] = None
    
    # 配置
    characters: List[CharacterInfo] = field(default_factory=list)
    style_anchor: Optional[StyleAnchorInfo] = None
    project_meta: Optional[ProjectMetaInfo] = None
    props: List[PropInfo] = field(default_factory=list)
    
    # 中间结果
    segments: List[SceneSegment] = field(default_factory=list)
    
    # 最终结果
    scenes: List[ExtractedScene] = field(default_factory=list)
    
    # 状态标志
    is_loaded: bool = False
    is_split: bool = False
    is_analyzed: bool = False
    is_prompts_generated: bool = False
    is_camera_angles_generated: bool = False
    
    # 错误
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    
    def reset(self):
        """重置状态"""
        self.screenplay = ""
        self.screenplay_length = 0
        self.source_file = None
        self.characters = []
        self.style_anchor = None
        self.project_meta = None
        self.props = []
        self.segments = []
        self.scenes = []
        self.is_loaded = False
        self.is_split = False
        self.is_analyzed = False
        self.is_prompts_generated = False
        self.is_camera_angles_generated = False
        self.errors = []
        self.warnings = []

