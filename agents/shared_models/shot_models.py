# -*- coding: utf-8 -*-
"""
🎞️ 分镜数据模型

定义分镜提取相关的数据结构
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from agents.shared_models.input_models import (
    CharacterInfo,
    StyleAnchorInfo,
    PropInfo,
)
from agents.shared_models.scene_models import ExtractedScene


@dataclass
class ShotCharacterInfo:
    """分镜中的角色信息"""
    character_id: int
    character_name: str
    position_hint: Optional[str] = None  # left/center/right/background
    action: Optional[str] = None
    expression: Optional[str] = None
    is_main_focus: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "character_id": self.character_id,
            "character_name": self.character_name,
            "position_hint": self.position_hint,
            "action": self.action,
            "expression": self.expression,
            "is_main_focus": self.is_main_focus,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ShotCharacterInfo":
        return cls(
            character_id=data.get("character_id", 0),
            character_name=data.get("character_name", ""),
            position_hint=data.get("position_hint"),
            action=data.get("action"),
            expression=data.get("expression"),
            is_main_focus=data.get("is_main_focus", False),
        )


@dataclass
class ShotPropInfo:
    """分镜中的道具信息"""
    prop_id: int
    prop_name: str
    position_hint: Optional[str] = None
    state: Optional[str] = None
    is_main_focus: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "prop_id": self.prop_id,
            "prop_name": self.prop_name,
            "position_hint": self.position_hint,
            "state": self.state,
            "is_main_focus": self.is_main_focus,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ShotPropInfo":
        return cls(
            prop_id=data.get("prop_id", 0),
            prop_name=data.get("prop_name", ""),
            position_hint=data.get("position_hint"),
            state=data.get("state"),
            is_main_focus=data.get("is_main_focus", False),
        )


@dataclass
class ExtractedShot:
    """提取的分镜信息"""
    # 基础信息
    shot_number: int
    scene_id: Optional[int] = None  # 关联的场景 ID
    duration_seconds: float = 3.0
    
    # 镜头设置
    shot_type: Optional[str] = None
    camera_angle: Optional[str] = None
    camera_movement: Optional[str] = None
    composition: Optional[str] = None
    
    # 专业镜头参数
    focal_length: Optional[str] = None
    camera_position: Optional[str] = None
    depth_of_field: Optional[str] = None
    focus_point: Optional[str] = None
    
    # 内容描述
    action_description: Optional[str] = None
    
    # 对话信息
    dialogue: Optional[str] = None
    dialogue_speaker: Optional[str] = None
    dialogue_speaker_id: Optional[int] = None
    dialogue_type: Optional[str] = None
    
    # 音频提示
    sound_effects: Optional[str] = None
    bgm_hint: Optional[str] = None
    
    # 生成内容
    image_prompt: Optional[str] = None
    video_prompt: Optional[str] = None
    
    # 角色关联
    appearing_characters: List[ShotCharacterInfo] = field(default_factory=list)
    
    # 道具关联
    appearing_props: List[ShotPropInfo] = field(default_factory=list)
    
    # 数据库相关
    db_shot_id: Optional[int] = None
    save_status: str = "pending"
    
    # 扩展数据（包含 reference_images, matched_scene_angle_id 等）
    extra_data: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        result = {
            "shot_number": self.shot_number,
            "scene_id": self.scene_id,
            "duration_seconds": self.duration_seconds,
            "shot_type": self.shot_type,
            "camera_angle": self.camera_angle,
            "camera_movement": self.camera_movement,
            "composition": self.composition,
            "focal_length": self.focal_length,
            "camera_position": self.camera_position,
            "depth_of_field": self.depth_of_field,
            "focus_point": self.focus_point,
            "action_description": self.action_description,
            "dialogue": self.dialogue,
            "dialogue_speaker": self.dialogue_speaker,
            "dialogue_speaker_id": self.dialogue_speaker_id,
            "dialogue_type": self.dialogue_type,
            "sound_effects": self.sound_effects,
            "bgm_hint": self.bgm_hint,
            "image_prompt": self.image_prompt,
            "video_prompt": self.video_prompt,
            "appearing_characters": [c.to_dict() for c in self.appearing_characters],
            "appearing_props": [p.to_dict() for p in self.appearing_props],
            "db_shot_id": self.db_shot_id,
            "save_status": self.save_status,
        }
        if self.extra_data:
            result["extra_data"] = self.extra_data
            # 同时展开 reference_images 到顶层方便访问
            if "reference_images" in self.extra_data:
                result["reference_images"] = self.extra_data["reference_images"]
            if "matched_scene_angle_id" in self.extra_data:
                result["matched_scene_angle_id"] = self.extra_data["matched_scene_angle_id"]
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExtractedShot":
        # 处理 extra_data - 可能是显式传入或从顶层字段构造
        extra_data = data.get("extra_data")
        if not extra_data:
            # 尝试从顶层字段构造
            reference_images = data.get("reference_images")
            matched_scene_angle_id = data.get("matched_scene_angle_id")
            if reference_images or matched_scene_angle_id:
                extra_data = {}
                if reference_images:
                    extra_data["reference_images"] = reference_images
                if matched_scene_angle_id:
                    extra_data["matched_scene_angle_id"] = matched_scene_angle_id
        
        return cls(
            shot_number=data.get("shot_number", 0),
            scene_id=data.get("scene_id"),
            duration_seconds=data.get("duration_seconds", 3.0),
            shot_type=data.get("shot_type"),
            camera_angle=data.get("camera_angle"),
            camera_movement=data.get("camera_movement"),
            composition=data.get("composition"),
            focal_length=data.get("focal_length"),
            camera_position=data.get("camera_position"),
            depth_of_field=data.get("depth_of_field"),
            focus_point=data.get("focus_point"),
            action_description=data.get("action_description"),
            dialogue=data.get("dialogue"),
            dialogue_speaker=data.get("dialogue_speaker"),
            dialogue_speaker_id=data.get("dialogue_speaker_id"),
            dialogue_type=data.get("dialogue_type"),
            sound_effects=data.get("sound_effects"),
            bgm_hint=data.get("bgm_hint"),
            image_prompt=data.get("image_prompt"),
            video_prompt=data.get("video_prompt"),
            appearing_characters=[
                ShotCharacterInfo.from_dict(c) 
                for c in data.get("appearing_characters", [])
            ],
            appearing_props=[
                ShotPropInfo.from_dict(p) 
                for p in data.get("appearing_props", [])
            ],
            db_shot_id=data.get("db_shot_id"),
            save_status=data.get("save_status", "pending"),
            extra_data=extra_data,
        )


@dataclass
class ShotExtractionOptions:
    """分镜提取配置选项"""
    # 分镜控制
    max_shots_per_scene: int = 30
    min_shot_duration: float = 1.5
    default_shot_duration: float = 3.0
    
    # 对话处理
    dialogue_shot_strategy: str = "shot_reverse"  # shot_reverse/two_shot/group
    
    # 生成开关
    generate_audio_hints: bool = True
    generate_prompts: bool = True
    generate_video_prompts: bool = False
    
    # 关联建立
    link_characters: bool = True
    link_props: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "max_shots_per_scene": self.max_shots_per_scene,
            "min_shot_duration": self.min_shot_duration,
            "default_shot_duration": self.default_shot_duration,
            "dialogue_shot_strategy": self.dialogue_shot_strategy,
            "generate_audio_hints": self.generate_audio_hints,
            "generate_prompts": self.generate_prompts,
            "generate_video_prompts": self.generate_video_prompts,
            "link_characters": self.link_characters,
            "link_props": self.link_props,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ShotExtractionOptions":
        return cls(
            max_shots_per_scene=data.get("max_shots_per_scene", 30),
            min_shot_duration=data.get("min_shot_duration", 1.5),
            default_shot_duration=data.get("default_shot_duration", 3.0),
            dialogue_shot_strategy=data.get("dialogue_shot_strategy", "shot_reverse"),
            generate_audio_hints=data.get("generate_audio_hints", True),
            generate_prompts=data.get("generate_prompts", True),
            generate_video_prompts=data.get("generate_video_prompts", False),
            link_characters=data.get("link_characters", True),
            link_props=data.get("link_props", True),
        )


@dataclass
class ShotExtractionMetadata:
    """分镜提取元信息"""
    total_scenes: int = 0
    total_shots: int = 0
    total_duration_seconds: float = 0.0
    character_appearances: Dict[int, int] = field(default_factory=dict)
    prop_appearances: Dict[int, int] = field(default_factory=dict)
    shots_per_scene: Dict[int, int] = field(default_factory=dict)
    processing_time_ms: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_scenes": self.total_scenes,
            "total_shots": self.total_shots,
            "total_duration_seconds": self.total_duration_seconds,
            "character_appearances": self.character_appearances,
            "prop_appearances": self.prop_appearances,
            "shots_per_scene": self.shots_per_scene,
            "processing_time_ms": self.processing_time_ms,
        }


@dataclass
class ShotExtractionResult:
    """分镜提取结果"""
    success: bool = False
    scenes_with_shots: List[Dict[str, Any]] = field(default_factory=list)  # 包含 shots 的场景
    all_shots: List[ExtractedShot] = field(default_factory=list)  # 所有分镜的平铺列表
    metadata: Optional[ShotExtractionMetadata] = None
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    formatted_output: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "scenes_with_shots": self.scenes_with_shots,
            "all_shots": [s.to_dict() for s in self.all_shots],
            "metadata": self.metadata.to_dict() if self.metadata else None,
            "warnings": self.warnings,
            "errors": self.errors,
            "formatted_output": self.formatted_output,
        }


@dataclass
class ShotExtractorState:
    """分镜提取器状态"""
    # 输入
    scenes: List[ExtractedScene] = field(default_factory=list)
    screenplay: str = ""  # 可选，用于对照
    
    # 配置
    characters: List[CharacterInfo] = field(default_factory=list)
    style_anchor: Optional[StyleAnchorInfo] = None
    props: List[PropInfo] = field(default_factory=list)
    options: Optional[ShotExtractionOptions] = None
    
    # 结果
    shots_by_scene: Dict[int, List[ExtractedShot]] = field(default_factory=dict)
    
    # 状态标志
    is_loaded: bool = False
    is_shots_generated: bool = False
    is_prompts_generated: bool = False
    
    # 错误
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    
    def reset(self):
        """重置状态"""
        self.scenes = []
        self.screenplay = ""
        self.characters = []
        self.style_anchor = None
        self.props = []
        self.options = None
        self.shots_by_scene = {}
        self.is_loaded = False
        self.is_shots_generated = False
        self.is_prompts_generated = False
        self.errors = []
        self.warnings = []

