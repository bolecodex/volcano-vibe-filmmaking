"""
🎬 StoryboardAgent 数据模型定义

定义分镜设计所需的数据结构：
- ShotType: 景别类型
- CameraMovement: 镜头运动
- CameraAngle: 机位角度
- StoryboardFrame: 分镜帧
- SceneStoryboard: 场景分镜
- StoryboardState: 处理状态
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime


class ShotType(Enum):
    """景别类型"""
    ECU = "大特写"      # Extreme Close-Up - 面部局部、物品细节
    CU = "特写"         # Close-Up - 头部、面部表情
    MCU = "中近景"      # Medium Close-Up - 胸部以上
    MS = "中景"         # Medium Shot - 腰部以上
    MLS = "中远景"      # Medium Long Shot - 膝盖以上
    LS = "远景"         # Long Shot - 全身 + 部分环境
    ELS = "大远景"      # Extreme Long Shot - 场景全貌


class CameraMovement(Enum):
    """镜头运动"""
    STATIC = "静止"     # 固定镜头
    PAN = "摇"          # 水平旋转
    TILT = "俯仰"       # 垂直旋转
    DOLLY = "推拉"      # 前进/后退
    TRACK = "跟"        # 跟随移动
    CRANE = "升降"      # 垂直移动
    ZOOM = "变焦"       # 焦距变化
    HANDHELD = "手持"   # 手持晃动
    ARC = "弧线"        # 绕角色移动


class CameraAngle(Enum):
    """机位角度"""
    EYE_LEVEL = "平视"          # 标准视角，客观呈现
    HIGH_ANGLE = "俯拍"         # 渺小、压迫感、全局观
    LOW_ANGLE = "仰拍"          # 威严、强大、英雄感
    BIRDS_EYE = "鸟瞰"          # 神视角、场景全貌
    WORMS_EYE = "蚁视"          # 极低角度、压迫感极强
    DUTCH_ANGLE = "荷兰角"      # 倾斜、不安、紧张
    POV = "主观视角"            # 角色视角
    OVER_SHOULDER = "越肩"      # 对话场景常用


class CameraPosition(Enum):
    """机位方向"""
    FRONT = "正面机位"          # 正对着拍摄对象
    SIDE = "侧面机位"           # 90度侧面
    BACK = "背面机位"           # 背对镜头
    THREE_QUARTER = "斜侧机位"  # 45度侧面


class VoiceType(Enum):
    """声音类型"""
    NARRATION = "旁白"          # 旁白解说
    CHARACTER = "角色"          # 角色对白
    INNER_MONOLOGUE = "内心独白" # 角色心声
    OFF_SCREEN = "画外音"       # 画面外声音



class FrameType(Enum):
    """帧类型（节拍类型）"""
    ESTABLISHING = "建立镜头"    # 场景开场
    DIALOGUE = "对话"            # 对话场景
    ACTION = "动作"              # 动作场景
    REACTION = "反应"            # 反应镜头
    DETAIL = "细节"              # 物品/细节展示
    TRANSITION = "过渡"          # 过渡镜头
    EMOTIONAL = "情绪"           # 情绪转折
    CLIMAX = "高潮"              # 高潮镜头


@dataclass
class SubFrame:
    """子帧 (时间轴分段)"""
    time_range: str             # 时间范围 (e.g. "0.0-1.5s")
    action: str                 # 分段动作描述
    camera: str = ""            # 对应的镜头配合
    audio: str = ""             # 对应的声音配合
    duration: float = 0.0       # 分段时长


@dataclass
class StoryboardFrame:
    """分镜帧"""
    # 基础信息
    frame_id: str                                   # 帧唯一ID，如 "S01-001"
    frame_number: int                               # 帧序号
    scene_number: int                               # 所属场景
    episode_number: int                             # 所属集数
    
    # 镜头设计
    shot_type: str                                  # 景别
    camera_movement: str                            # 镜头运动
    camera_movement: str                            # 镜头运动
    movement_direction: str = ""                    # 运动方向（如 "左→右"）
    movement_motivation: str = ""                   # [V2] 运镜动机
    camera_angle: str = "平视"                      # 机位角度
    camera_position: str = "正面机位"               # [V2] 机位方向
    composition: str = ""                           # [V2] 完整构图描述 (三合一)
    composition_notes: str = ""                     # 构图说明
    
    # 子帧信息
    sub_frames: List[SubFrame] = field(default_factory=list) # [V2] 时间轴分段
    
    # 画面内容
    visual_description: str = ""                    # 画面描述
    characters_in_frame: List[str] = field(default_factory=list)  # 出镜角色
    character_positions: Dict[str, str] = field(default_factory=dict)  # 角色位置
    action_description: str = ""                    # 动作描述
    background_description: str = ""                # 背景描述
    lighting: str = ""                              # 光影效果
    mood: str = ""                                  # 情绪氛围
    
    # 声音设计
    voice_type: str = "角色"                        # [V2] 声音类型 (旁白/角色/内心独白/画外音)
    dialogue: Optional[str] = None                  # 对白
    dialogue_character: Optional[str] = None        # 说话角色
    sound_effects: List[str] = field(default_factory=list)  # 音效
    music_note: Optional[str] = None                # 配乐提示
    
    # 时间控制
    duration: float = 2.0                           # 时长(秒)
    timing_note: str = ""                           # 节奏备注
    
    # 元数据
    frame_type: str = "对话"                        # 帧类型
    source_action: Optional[str] = None             # 来源动作
    source_dialogue_id: Optional[str] = None        # 来源对白ID
    notes: Optional[str] = None                     # 导演备注
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "frame_id": self.frame_id,
            "frame_number": self.frame_number,
            "scene_number": self.scene_number,
            "episode_number": self.episode_number,
            "shot_type": self.shot_type,
            "camera_movement": self.camera_movement,

            "movement_direction": self.movement_direction,
            "movement_motivation": self.movement_motivation,
            "camera_angle": self.camera_angle,
            "camera_position": self.camera_position,
            "composition": self.composition,
            "composition_notes": self.composition_notes,
            "sub_frames": [ {
                "time_range": sf.time_range,
                "action": sf.action,
                "camera": sf.camera,
                "audio": sf.audio,
                "duration": sf.duration
            } for sf in self.sub_frames ],
            "visual_description": self.visual_description,
            "characters_in_frame": self.characters_in_frame,
            "character_positions": self.character_positions,
            "action_description": self.action_description,
            "background_description": self.background_description,
            "lighting": self.lighting,
            "mood": self.mood,
            "voice_type": self.voice_type,
            "dialogue": self.dialogue,
            "dialogue_character": self.dialogue_character,
            "sound_effects": self.sound_effects,
            "music_note": self.music_note,
            "duration": self.duration,
            "timing_note": self.timing_note,
            "frame_type": self.frame_type,
            "source_action": self.source_action,
            "source_dialogue_id": self.source_dialogue_id,
            "notes": self.notes,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StoryboardFrame":
        return cls(
            frame_id=data.get("frame_id", ""),
            frame_number=data.get("frame_number", 0),
            scene_number=data.get("scene_number", 0),
            episode_number=data.get("episode_number", 0),
            shot_type=data.get("shot_type", "中景"),
            camera_movement=data.get("camera_movement", "静止"),
            movement_direction=data.get("movement_direction", ""),
            movement_motivation=data.get("movement_motivation", ""),
            camera_angle=data.get("camera_angle", "平视"),
            camera_position=data.get("camera_position", "正面机位"),
            composition=data.get("composition", ""),
            composition_notes=data.get("composition_notes", ""),
            sub_frames=[SubFrame(**sf) for sf in data.get("sub_frames", [])],
            visual_description=data.get("visual_description", ""),
            characters_in_frame=data.get("characters_in_frame", []),
            character_positions=data.get("character_positions", {}),
            action_description=data.get("action_description", ""),
            background_description=data.get("background_description", ""),
            lighting=data.get("lighting", ""),

            mood=data.get("mood", ""),
            voice_type=data.get("voice_type", "角色"),
            dialogue=data.get("dialogue"),
            dialogue_character=data.get("dialogue_character"),
            sound_effects=data.get("sound_effects", []),
            music_note=data.get("music_note"),
            duration=data.get("duration", 2.0),
            timing_note=data.get("timing_note", ""),
            frame_type=data.get("frame_type", "对话"),
            source_action=data.get("source_action"),
            source_dialogue_id=data.get("source_dialogue_id"),
            notes=data.get("notes"),
        )


@dataclass
class SceneStoryboard:
    """场景分镜"""
    scene_id: str                                   # 场景ID，如 "S01"
    scene_number: int                               # 场景编号
    episode_number: int                             # 集数
    
    # 场景信息
    scene_heading: str                              # 场景标题，如 "INT. 咖啡馆 - 日"
    scene_description: str = ""                     # 场景描述
    
    # 分镜帧
    frames: List[StoryboardFrame] = field(default_factory=list)
    total_frames: int = 0                           # 帧总数
    total_duration: float = 0.0                     # 总时长(秒)
    
    # 场景元数据
    characters: List[str] = field(default_factory=list)  # 出场角色
    key_emotions: List[str] = field(default_factory=list)  # 关键情绪
    transition_in: str = "CUT TO"                   # 入场转场
    transition_out: str = "CUT TO"                  # 出场转场
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_id": self.scene_id,
            "scene_number": self.scene_number,
            "episode_number": self.episode_number,
            "scene_heading": self.scene_heading,
            "scene_description": self.scene_description,
            "frames": [f.to_dict() for f in self.frames],
            "total_frames": self.total_frames or len(self.frames),
            "total_duration": self.total_duration or sum(f.duration for f in self.frames),
            "characters": self.characters,
            "key_emotions": self.key_emotions,
            "transition_in": self.transition_in,
            "transition_out": self.transition_out,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SceneStoryboard":
        frames = [StoryboardFrame.from_dict(f) for f in data.get("frames", [])]
        return cls(
            scene_id=data.get("scene_id", ""),
            scene_number=data.get("scene_number", 0),
            episode_number=data.get("episode_number", 0),
            scene_heading=data.get("scene_heading", ""),
            scene_description=data.get("scene_description", ""),
            frames=frames,
            total_frames=data.get("total_frames", len(frames)),
            total_duration=data.get("total_duration", sum(f.duration for f in frames)),
            characters=data.get("characters", []),
            key_emotions=data.get("key_emotions", []),
            transition_in=data.get("transition_in", "CUT TO"),
            transition_out=data.get("transition_out", "CUT TO"),
        )


@dataclass
class EpisodeStoryboard:
    """集分镜"""
    episode_number: int                             # 集数
    title: str = ""                                 # 集标题
    scenes: List[SceneStoryboard] = field(default_factory=list)
    total_frames: int = 0                           # 帧总数
    total_duration: float = 0.0                     # 总时长(秒)
    
    def to_dict(self) -> Dict[str, Any]:
        total_frames = sum(len(s.frames) for s in self.scenes)
        total_duration = sum(s.total_duration for s in self.scenes)
        return {
            "episode_number": self.episode_number,
            "title": self.title,
            "scenes": [s.to_dict() for s in self.scenes],
            "total_frames": total_frames,
            "total_duration": total_duration,
            "scene_count": len(self.scenes),
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EpisodeStoryboard":
        scenes = [SceneStoryboard.from_dict(s) for s in data.get("scenes", [])]
        return cls(
            episode_number=data.get("episode_number", 0),
            title=data.get("title", ""),
            scenes=scenes,
            total_frames=data.get("total_frames", sum(len(s.frames) for s in scenes)),
            total_duration=data.get("total_duration", sum(s.total_duration for s in scenes)),
        )


@dataclass
class StoryboardConfig:
    """分镜配置"""
    # 处理配置
    max_concurrent_episodes: int = 10               # 最大并发处理集数
    max_concurrent_scenes: int = 5                  # 单集内最大并发场景数
    retry_on_failure: int = 3                       # 失败重试次数
    timeout_per_scene: int = 60                     # 单场景处理超时(秒)
    
    # 分镜参数
    default_frame_duration: float = 2.0             # 默认帧时长(秒)
    dialogue_duration_per_char: float = 0.13        # 每字对白时长(秒)
    min_frame_duration: float = 0.5                 # 最小帧时长(秒)
    max_frame_duration: float = 6.0                 # 最大帧时长(秒)
    
    # 输出配置
    output_json: bool = True                        # 输出JSON
    output_markdown: bool = True                    # 输出Markdown
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "max_concurrent_episodes": self.max_concurrent_episodes,
            "max_concurrent_scenes": self.max_concurrent_scenes,
            "retry_on_failure": self.retry_on_failure,
            "timeout_per_scene": self.timeout_per_scene,
            "default_frame_duration": self.default_frame_duration,
            "dialogue_duration_per_char": self.dialogue_duration_per_char,
            "min_frame_duration": self.min_frame_duration,
            "max_frame_duration": self.max_frame_duration,
            "output_json": self.output_json,
            "output_markdown": self.output_markdown,
        }


@dataclass
class ValidationResult:
    """验证结果"""
    is_valid: bool = True
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "suggestions": self.suggestions,
        }


@dataclass
class StoryboardState:
    """分镜处理状态"""
    # 配置
    config: Optional[StoryboardConfig] = None
    
    # 输入文件路径
    screenplay_path: Optional[str] = None           # 剧本JSON
    characters_path: Optional[str] = None           # 角色文件
    style_anchor_path: Optional[str] = None         # 风格文件
    
    # 加载的数据
    screenplay_data: Optional[Dict] = None          # 剧本数据
    characters_data: Optional[Dict] = None          # 角色数据
    style_anchor_data: Optional[Dict] = None        # 风格数据
    episodes_data: List[Dict] = field(default_factory=list)  # 分集剧本数据
    
    # 处理结果
    episode_storyboards: List[EpisodeStoryboard] = field(default_factory=list)
    
    # 进度跟踪
    total_episodes: int = 0                         # 集总数
    processed_episodes: int = 0                     # 已处理集数
    current_episode: int = 0                        # 当前处理集
    total_scenes: int = 0                           # 场景总数
    processed_scenes: int = 0                       # 已处理场景
    total_frames: int = 0                           # 帧总数
    
    # 输出文件
    output_files: List[str] = field(default_factory=list)
    
    # 日志
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    
    def add_message(self, msg: str):
        """添加消息"""
        self.messages.append(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")
    
    def add_error(self, error: str):
        """添加错误"""
        self.errors.append(f"[{datetime.now().strftime('%H:%M:%S')}] {error}")
    
    def add_warning(self, warning: str):
        """添加警告"""
        self.warnings.append(f"[{datetime.now().strftime('%H:%M:%S')}] {warning}")
    
    def get_summary(self) -> Dict[str, Any]:
        """获取处理摘要"""
        return {
            "total_episodes": self.total_episodes,
            "processed_episodes": self.processed_episodes,
            "total_scenes": self.total_scenes,
            "processed_scenes": self.processed_scenes,
            "total_frames": self.total_frames,
            "output_files": self.output_files,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
        }
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "config": self.config.to_dict() if self.config else None,
            "screenplay_path": self.screenplay_path,
            "characters_path": self.characters_path,
            "style_anchor_path": self.style_anchor_path,
            "total_episodes": self.total_episodes,
            "processed_episodes": self.processed_episodes,
            "total_scenes": self.total_scenes,
            "processed_scenes": self.processed_scenes,
            "total_frames": self.total_frames,
            "output_files": self.output_files,
            "messages": self.messages[-20:],
            "errors": self.errors,
            "warnings": self.warnings,
        }
    
    def reset(self):
        """重置状态"""
        self.screenplay_data = None
        self.characters_data = None
        self.style_anchor_data = None
        self.episodes_data = []
        self.episode_storyboards = []
        self.total_episodes = 0
        self.processed_episodes = 0
        self.current_episode = 0
        self.total_scenes = 0
        self.processed_scenes = 0
        self.total_frames = 0
        self.output_files = []
        self.messages = []
        self.errors = []
        self.warnings = []

