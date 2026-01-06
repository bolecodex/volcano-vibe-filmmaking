# -*- coding: utf-8 -*-
"""
📦 场景与分镜头数据模型定义

定义场景和分镜头提取结果的数据结构
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import Enum


# ============================================================================
#                              枚举类型定义
# ============================================================================

class TimeOfDay(Enum):
    """时间段"""
    DAWN = "dawn"           # 黎明
    MORNING = "morning"     # 上午
    NOON = "noon"           # 中午
    AFTERNOON = "afternoon" # 下午
    DUSK = "dusk"           # 黄昏
    NIGHT = "night"         # 夜晚


class ShotType(Enum):
    """镜头类型"""
    EXTREME_WIDE = "extreme_wide"     # 大远景
    WIDE = "wide"                     # 远景
    FULL = "full"                     # 全景
    MEDIUM = "medium"                 # 中景
    MEDIUM_CLOSE = "medium_close"     # 中近景
    CLOSE_UP = "close_up"             # 特写
    EXTREME_CLOSE = "extreme_close"   # 大特写
    INSERT = "insert"                 # 插入镜头
    POV = "pov"                       # 主观视角


class CameraAngle(Enum):
    """相机角度"""
    EYE_LEVEL = "eye_level"       # 平视
    HIGH_ANGLE = "high_angle"     # 俯视
    LOW_ANGLE = "low_angle"       # 仰视
    DUTCH_ANGLE = "dutch_angle"   # 倾斜
    BIRD_EYE = "bird_eye"         # 鸟瞰
    WORM_EYE = "worm_eye"         # 虫视


class CameraMovement(Enum):
    """相机运动"""
    STATIC = "static"         # 静止
    PAN = "pan"               # 摇镜
    TILT = "tilt"             # 俯仰
    ZOOM_IN = "zoom_in"       # 推镜
    ZOOM_OUT = "zoom_out"     # 拉镜
    DOLLY = "dolly"           # 推轨
    TRACKING = "tracking"     # 跟踪
    CRANE = "crane"           # 升降
    HANDHELD = "handheld"     # 手持


class DialogueType(Enum):
    """对话类型"""
    NARRATION = "narration"   # 旁白
    INNER = "inner"           # 内心独白
    DIALOGUE = "dialogue"     # 对话


class TransitionType(Enum):
    """场景转换类型"""
    SCENE_START = "scene_start"       # 场景开始
    TIME_JUMP = "time_jump"           # 时间跳跃
    LOCATION_CHANGE = "location_change"   # 地点变化
    POV_SWITCH = "pov_switch"         # 视角切换
    ATMOSPHERE_CHANGE = "atmosphere_change"  # 氛围突变


# ============================================================================
#                              输入数据结构
# ============================================================================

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
        )


@dataclass
class StyleAnchorInfo:
    """风格锚点信息（输入）"""
    base_style: str
    style_prompt: str
    style_description: Optional[str] = None  # 详细风格描述（用于场景prompt的"风格："字段）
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
    category: Optional[str] = None
    significance: str = "normal"
    description: Optional[str] = None
    prompt: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "significance": self.significance,
            "description": self.description,
            "prompt": self.prompt,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PropInfo":
        return cls(
            id=data.get("id", 0),
            name=data.get("name", ""),
            category=data.get("category"),
            significance=data.get("significance", "normal"),
            description=data.get("description"),
            prompt=data.get("prompt"),
        )


@dataclass
class ExtractionOptions:
    """提取配置选项"""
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


# ============================================================================
#                              输出数据结构
# ============================================================================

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
    duration_seconds: float = 3.0
    
    # 镜头设置
    shot_type: Optional[str] = None  # extreme_wide/wide/full/medium/medium_close/close_up/extreme_close/insert/pov
    camera_angle: Optional[str] = None  # eye_level/high_angle/low_angle/dutch_angle/bird_eye/worm_eye
    camera_movement: Optional[str] = None  # static/pan/tilt/zoom_in/zoom_out/dolly/tracking/crane/handheld
    composition: Optional[str] = None  # 构图描述
    
    # 专业镜头参数
    focal_length: Optional[str] = None  # 焦段（如：24–35mm广角）
    camera_position: Optional[str] = None  # 机位描述（如：房间左前角）
    depth_of_field: Optional[str] = None  # 景深（浅景深/中深景深）
    focus_point: Optional[str] = None  # 对焦点描述
    
    # 内容描述
    action_description: Optional[str] = None
    
    # 对话信息
    dialogue: Optional[str] = None
    dialogue_speaker: Optional[str] = None
    dialogue_speaker_id: Optional[int] = None
    dialogue_type: Optional[str] = None  # narration/inner/dialogue
    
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
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "shot_number": self.shot_number,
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
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExtractedShot":
        return cls(
            shot_number=data.get("shot_number", 0),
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
        )


@dataclass
class SceneCameraAngle:
    """场景多角度镜头信息"""
    # 基础信息
    angle_index: int  # 角度序号（0为主视角）
    angle_name: str  # 角度名称（如：正对对称建立镜头、左前角对角线镜头）
    
    # 镜头参数
    shot_type: str = "wide"  # 景别：extreme_wide/wide/full/medium/close_up/extreme_close
    camera_position: Optional[str] = None  # 机位方位（如：正对中轴线、房间左前角）
    camera_height: Optional[str] = None  # 机位高度（如：人眼高度、高机位俯拍）
    focal_length: Optional[str] = None  # 焦段（如：24–35mm广角）
    shooting_distance: Optional[str] = None  # 拍摄距离（如：远、中、近）
    depth_of_field: Optional[str] = None  # 景深（如：浅景深、中深景深）
    focus_point: Optional[str] = None  # 对焦点
    
    # 画面描述
    camera_angle_sentence: Optional[str] = None  # 完整的镜头角度句
    composition_description: Optional[str] = None  # 构图描述
    
    # 生成的提示词（四段式）
    prompt: Optional[str] = None
    
    # 生成的图像 URL
    image_url: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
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
    
    # 综合描述（非绘图用）
    description: Optional[str] = None
    
    # 生成内容（四段式：风格+场景+道具+画面描述）- 主视角
    prompt: Optional[str] = None
    
    # 多角度镜头列表（3-5个不同角度）
    camera_angles: List[SceneCameraAngle] = field(default_factory=list)
    
    # 关联信息（场景图中不应包含角色，但记录出场角色ID供分镜使用）
    appearing_character_ids: List[int] = field(default_factory=list)
    
    # 原文引用
    source_text: Optional[str] = None
    source_start_pos: Optional[int] = None
    source_end_pos: Optional[int] = None
    
    # 下级结构
    shots: List[ExtractedShot] = field(default_factory=list)
    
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
            "shots": [s.to_dict() for s in self.shots],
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
            shots=[ExtractedShot.from_dict(s) for s in data.get("shots", [])],
            db_scene_id=data.get("db_scene_id"),
            save_status=data.get("save_status", "pending"),
        )


@dataclass
class ExtractionMetadata:
    """提取元信息"""
    total_scenes: int = 0
    total_shots: int = 0
    total_duration_seconds: float = 0.0
    character_appearances: Dict[int, int] = field(default_factory=dict)
    prop_appearances: Dict[int, int] = field(default_factory=dict)
    coverage_ratio: float = 0.0
    processing_time_ms: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_scenes": self.total_scenes,
            "total_shots": self.total_shots,
            "total_duration_seconds": self.total_duration_seconds,
            "character_appearances": self.character_appearances,
            "prop_appearances": self.prop_appearances,
            "coverage_ratio": self.coverage_ratio,
            "processing_time_ms": self.processing_time_ms,
        }


@dataclass
class ExtractionState:
    """提取状态"""
    # 输入
    content: str = ""
    content_length: int = 0
    source_file: Optional[str] = None
    
    # 配置
    characters: List[CharacterInfo] = field(default_factory=list)
    style_anchor: Optional[StyleAnchorInfo] = None
    project_meta: Optional[ProjectMetaInfo] = None
    props: List[PropInfo] = field(default_factory=list)
    options: Optional[ExtractionOptions] = None
    
    # 中间结果
    segments: List[SceneSegment] = field(default_factory=list)
    
    # 最终结果
    scenes: List[ExtractedScene] = field(default_factory=list)
    
    # 状态标志
    is_loaded: bool = False
    is_split: bool = False
    is_analyzed: bool = False
    is_shots_generated: bool = False
    is_prompts_generated: bool = False
    
    # 错误
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    
    def reset(self):
        """重置状态"""
        self.content = ""
        self.content_length = 0
        self.source_file = None
        self.characters = []
        self.style_anchor = None
        self.project_meta = None
        self.props = []
        self.options = None
        self.segments = []
        self.scenes = []
        self.is_loaded = False
        self.is_split = False
        self.is_analyzed = False
        self.is_shots_generated = False
        self.is_prompts_generated = False
        self.errors = []
        self.warnings = []


@dataclass
class SceneExtractionResult:
    """场景提取结果"""
    success: bool = False
    scenes: List[ExtractedScene] = field(default_factory=list)
    metadata: Optional[ExtractionMetadata] = None
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    # 格式化输出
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

