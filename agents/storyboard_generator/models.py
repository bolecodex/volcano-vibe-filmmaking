"""
📦 StoryboardGenerator 数据模型

定义分镜生成所需的数据结构，兼容 storyboard.json 输出格式。
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from datetime import datetime
from enum import Enum


class TimeOfDay(str, Enum):
    """时间段"""
    DAWN = "清晨"
    MORNING = "上午"
    NOON = "正午"
    AFTERNOON = "下午"
    DUSK = "傍晚"
    EVENING = "夜晚"
    NIGHT = "深夜"


class ShotTypeEnum(str, Enum):
    """景别类型"""
    EXTREME_LONG = "大远景镜头"
    LONG = "远景镜头"
    MEDIUM_LONG = "中远景镜头"
    MEDIUM = "中景镜头"
    MEDIUM_CLOSE = "中近景镜头"
    CLOSE = "近景镜头"
    CLOSE_UP = "特写镜头"
    EXTREME_CLOSE = "大特写镜头"


class CameraAngleEnum(str, Enum):
    """视角"""
    EYE_LEVEL = "平视"
    HIGH = "俯拍"
    LOW = "仰拍"
    BIRDS_EYE = "鸟瞰视角"
    WORMS_EYE = "蚁视"
    DUTCH = "荷兰角"
    POV = "主观视角"
    OVER_SHOULDER = "越肩"


class CameraMovementEnum(str, Enum):
    """运镜"""
    STATIC = "静止镜头"
    PAN = "摇镜头"
    TILT = "俯仰镜头"
    PUSH = "推镜头"
    PULL = "拉镜头"
    TRACK = "跟镜头"
    CRANE = "升降镜头"
    ZOOM = "变焦镜头"
    HANDHELD = "手持镜头"
    ARC = "弧线镜头"


class DialogueTypeEnum(str, Enum):
    """对白类型"""
    NARRATION = "narration"      # 旁白
    DIALOGUE = "dialogue"        # 对话
    INNER = "inner"              # 内心独白
    OFF_SCREEN = "off_screen"    # 画外音


@dataclass
class StoryboardMeta:
    """分镜元信息"""
    generated_at: str = ""
    source: str = "小说分析"
    art_style: str = ""
    total_scenes: int = 0
    total_shots: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "source": self.source,
            "art_style": self.art_style,
            "total_scenes": self.total_scenes,
            "total_shots": self.total_shots,
        }


@dataclass
class CameraInfo:
    """镜头信息"""
    angle: str = "平视"
    movement: str = "静止镜头"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "angle": self.angle,
            "movement": self.movement,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CameraInfo":
        return cls(
            angle=data.get("angle", "平视"),
            movement=data.get("movement", "静止镜头"),
        )


@dataclass
class DialogueInfo:
    """对白信息"""
    type: str = "dialogue"       # narration/dialogue/inner/off_screen
    speaker: str = ""
    text: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type,
            "speaker": self.speaker,
            "text": self.text,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DialogueInfo":
        return cls(
            type=data.get("type", "dialogue"),
            speaker=data.get("speaker", ""),
            text=data.get("text", ""),
        )


@dataclass
class PromptInfo:
    """AI提示词"""
    image: str = ""              # 静态图像提示词
    video: str = ""              # 动态视频提示词
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "image": self.image,
            "video": self.video,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PromptInfo":
        return cls(
            image=data.get("image", ""),
            video=data.get("video", ""),
        )


@dataclass
class StoryboardShot:
    """分镜镜头"""
    shotNumber: int = 0
    shotType: str = "中景镜头"
    camera: CameraInfo = field(default_factory=CameraInfo)
    characters: List[str] = field(default_factory=list)
    composition: str = ""
    dialogues: List[DialogueInfo] = field(default_factory=list)
    prompts: PromptInfo = field(default_factory=PromptInfo)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "shotNumber": self.shotNumber,
            "shotType": self.shotType,
            "camera": self.camera.to_dict(),
            "characters": self.characters,
            "composition": self.composition,
            "dialogues": [d.to_dict() for d in self.dialogues],
            "prompts": self.prompts.to_dict(),
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StoryboardShot":
        return cls(
            shotNumber=data.get("shotNumber", 0),
            shotType=data.get("shotType", "中景镜头"),
            camera=CameraInfo.from_dict(data.get("camera", {})),
            characters=data.get("characters", []),
            composition=data.get("composition", ""),
            dialogues=[DialogueInfo.from_dict(d) for d in data.get("dialogues", [])],
            prompts=PromptInfo.from_dict(data.get("prompts", {})),
        )


@dataclass
class StoryboardScene:
    """分镜场景"""
    sceneId: int = 0
    sceneName: str = ""
    location: str = ""
    timeOfDay: str = "傍晚"
    description: str = ""
    atmosphere: str = ""
    shots: List[StoryboardShot] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "sceneId": self.sceneId,
            "sceneName": self.sceneName,
            "location": self.location,
            "timeOfDay": self.timeOfDay,
            "description": self.description,
            "atmosphere": self.atmosphere,
            "shots": [s.to_dict() for s in self.shots],
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StoryboardScene":
        return cls(
            sceneId=data.get("sceneId", 0),
            sceneName=data.get("sceneName", ""),
            location=data.get("location", ""),
            timeOfDay=data.get("timeOfDay", "傍晚"),
            description=data.get("description", ""),
            atmosphere=data.get("atmosphere", ""),
            shots=[StoryboardShot.from_dict(s) for s in data.get("shots", [])],
        )


@dataclass
class StoryboardData:
    """分镜数据（完整输出）"""
    meta: StoryboardMeta = field(default_factory=StoryboardMeta)
    scenes: List[StoryboardScene] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "storyboard": {
                "meta": self.meta.to_dict(),
                "scenes": [s.to_dict() for s in self.scenes],
            }
        }
    
    def to_output_dict(self) -> Dict[str, Any]:
        """输出为兼容 storyboard.json 的格式"""
        return {
            "storyboard": {
                "scenes": [s.to_dict() for s in self.scenes],
            }
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StoryboardData":
        storyboard = data.get("storyboard", data)
        meta_data = storyboard.get("meta", {})
        scenes_data = storyboard.get("scenes", [])
        
        return cls(
            meta=StoryboardMeta(
                generated_at=meta_data.get("generated_at", ""),
                source=meta_data.get("source", "小说分析"),
                art_style=meta_data.get("art_style", ""),
                total_scenes=meta_data.get("total_scenes", len(scenes_data)),
                total_shots=meta_data.get("total_shots", 0),
            ),
            scenes=[StoryboardScene.from_dict(s) for s in scenes_data],
        )


@dataclass
class SceneAnalysisResult:
    """场景分析结果（中间数据）"""
    sceneId: int = 0
    sceneName: str = ""
    location: str = ""
    timeOfDay: str = ""
    description: str = ""
    atmosphere: str = ""
    characters: List[str] = field(default_factory=list)
    dialogues: List[str] = field(default_factory=list)
    keyActions: List[str] = field(default_factory=list)
    content: str = ""            # 原文内容
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "sceneId": self.sceneId,
            "sceneName": self.sceneName,
            "location": self.location,
            "timeOfDay": self.timeOfDay,
            "description": self.description,
            "atmosphere": self.atmosphere,
            "characters": self.characters,
            "dialogues": self.dialogues,
            "keyActions": self.keyActions,
            "content": self.content,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SceneAnalysisResult":
        return cls(
            sceneId=data.get("sceneId", 0),
            sceneName=data.get("sceneName", ""),
            location=data.get("location", ""),
            timeOfDay=data.get("timeOfDay", ""),
            description=data.get("description", ""),
            atmosphere=data.get("atmosphere", ""),
            characters=data.get("characters", []),
            dialogues=data.get("dialogues", []),
            keyActions=data.get("keyActions", []),
            content=data.get("content", ""),
        )


@dataclass
class StoryboardGeneratorState:
    """分镜生成器状态"""
    
    # 输入
    content: str = ""
    content_length: int = 0
    
    # 上下文（可选）
    art_style: Optional[str] = None
    art_style_prompt: Optional[str] = None
    characters: List[Dict[str, Any]] = field(default_factory=list)
    
    # 中间结果
    scene_analyses: List[SceneAnalysisResult] = field(default_factory=list)
    
    # 最终结果
    storyboard_data: Optional[StoryboardData] = None
    
    # 进度
    total_scenes: int = 0
    processed_scenes: int = 0
    total_shots: int = 0
    
    # 日志
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    def add_message(self, msg: str):
        """添加消息"""
        self.messages.append(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")
    
    def add_error(self, error: str):
        """添加错误"""
        self.errors.append(f"[{datetime.now().strftime('%H:%M:%S')}] {error}")
    
    def reset(self):
        """重置状态"""
        self.content = ""
        self.content_length = 0
        self.art_style = None
        self.art_style_prompt = None
        self.characters = []
        self.scene_analyses = []
        self.storyboard_data = None
        self.total_scenes = 0
        self.processed_scenes = 0
        self.total_shots = 0
        self.messages = []
        self.errors = []
    
    def get_summary(self) -> Dict[str, Any]:
        """获取处理摘要"""
        return {
            "content_length": self.content_length,
            "total_scenes": self.total_scenes,
            "processed_scenes": self.processed_scenes,
            "total_shots": self.total_shots,
            "error_count": len(self.errors),
        }
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "content_length": self.content_length,
            "art_style": self.art_style,
            "total_scenes": self.total_scenes,
            "processed_scenes": self.processed_scenes,
            "total_shots": self.total_shots,
            "messages": self.messages[-20:],
            "errors": self.errors,
        }

