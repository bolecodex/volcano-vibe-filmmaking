"""
📦 实体领域模型

定义小说中的主体（角色和场景）数据结构。
用于 EntityAgent 的输出格式。
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from enum import Enum
import uuid


class EntityType(str, Enum):
    """实体类型"""
    CHARACTER = "CHARACTER"
    SCENE = "SCENE"


class GenderType(str, Enum):
    """性别类型"""
    MALE = "male"
    FEMALE = "female"
    UNKNOWN = "unknown"


class AgeGroup(str, Enum):
    """年龄组"""
    CHILD = "child"
    TEENAGER = "teenager"
    YOUNG_ADULT = "young_adult"
    MIDDLE_AGED = "middle_aged"
    ELDERLY = "elderly"


class CharacterEntityType(str, Enum):
    """角色类型"""
    HUMAN = "human"
    CREATURE = "creature"
    ROBOT = "robot"
    OTHER = "other"


@dataclass
class CharacterImages:
    """角色图片"""
    frontPath: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {"frontPath": self.frontPath}
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CharacterImages":
        return cls(frontPath=data.get("frontPath", ""))


# 默认风格描述（使用风格库的 description 格式）
DEFAULT_STYLE = "写实风格（逼真纹理，自然光照，细节丰富，高清画质）"

@dataclass
class CharacterContext:
    """角色上下文信息"""
    name: str
    tone: str = ""  # 语调/声线描述
    style: str = DEFAULT_STYLE  # 画风（使用完整的风格描述）
    gender: str = "unknown"
    images: Optional[CharacterImages] = None
    prompt: str = ""  # 绘画提示词
    ageGroup: str = "young_adult"
    sourceId: int = 0
    sourceType: int = 0
    characterType: str = "human"
    imageSourceType: int = 0
    dramaCharacterId: int = 0
    dramaCharacterImageId: int = 0
    toneAudioUrl: str = ""
    toneId: int = 0
    planCharacterId: str = ""
    consistencyFlag: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "tone": self.tone,
            "style": self.style,
            "gender": self.gender,
            "images": self.images.to_dict() if self.images else {"frontPath": ""},
            "prompt": self.prompt,
            "ageGroup": self.ageGroup,
            "sourceId": self.sourceId,
            "sourceType": self.sourceType,
            "characterType": self.characterType,
            "imageSourceType": self.imageSourceType,
            "dramaCharacterId": self.dramaCharacterId,
            "dramaCharacterImageId": self.dramaCharacterImageId,
            "toneAudioUrl": self.toneAudioUrl,
            "toneId": self.toneId,
            "planCharacterId": self.planCharacterId,
            "consistencyFlag": self.consistencyFlag,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CharacterContext":
        images_data = data.get("images", {})
        images = CharacterImages.from_dict(images_data) if images_data else None
        return cls(
            name=data.get("name", ""),
            tone=data.get("tone", ""),
            style=data.get("style", DEFAULT_STYLE),
            gender=data.get("gender", "unknown"),
            images=images,
            prompt=data.get("prompt", ""),
            ageGroup=data.get("ageGroup", "young_adult"),
            sourceId=data.get("sourceId", 0),
            sourceType=data.get("sourceType", 0),
            characterType=data.get("characterType", "human"),
            imageSourceType=data.get("imageSourceType", 0),
            dramaCharacterId=data.get("dramaCharacterId", 0),
            dramaCharacterImageId=data.get("dramaCharacterImageId", 0),
            toneAudioUrl=data.get("toneAudioUrl", ""),
            toneId=data.get("toneId", 0),
            planCharacterId=data.get("planCharacterId", ""),
            consistencyFlag=data.get("consistencyFlag", False),
        )


@dataclass
class CharacterEntity:
    """角色实体"""
    elementId: str = ""
    elementType: str = "CHARACTER"
    transStatus: str = "PENDING"
    transId: str = ""
    elementUrl: str = ""  # 图片链接，先留空
    elementCtx: Optional[CharacterContext] = None
    
    def __post_init__(self):
        if not self.elementId:
            self.elementId = str(int(uuid.uuid4().int % (10**19)))
        if not self.transId:
            self.transId = str(int(uuid.uuid4().int % (10**19)))
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "elementId": self.elementId,
            "elementType": self.elementType,
            "transStatus": self.transStatus,
            "transId": self.transId,
            "elementUrl": self.elementUrl,
            "elementCtx": self.elementCtx.to_dict() if self.elementCtx else {},
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CharacterEntity":
        ctx_data = data.get("elementCtx", {})
        ctx = CharacterContext.from_dict(ctx_data) if ctx_data else None
        return cls(
            elementId=data.get("elementId", ""),
            elementType=data.get("elementType", "CHARACTER"),
            transStatus=data.get("transStatus", "PENDING"),
            transId=data.get("transId", ""),
            elementUrl=data.get("elementUrl", ""),
            elementCtx=ctx,
        )


@dataclass
class SceneContext:
    """场景上下文信息"""
    name: str
    image: str = ""  # 图片路径
    style: str = DEFAULT_STYLE  # 画风（使用完整的风格描述）
    prompt: str = ""  # 绘画提示词
    sourceId: int = 0
    sourceType: int = 0
    dramaSceneId: int = 0
    imageSourceType: int = 0
    dramaSceneImageId: int = 0
    planSceneId: str = ""
    consistencyFlag: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "image": self.image,
            "style": self.style,
            "prompt": self.prompt,
            "sourceId": self.sourceId,
            "sourceType": self.sourceType,
            "dramaSceneId": self.dramaSceneId,
            "imageSourceType": self.imageSourceType,
            "dramaSceneImageId": self.dramaSceneImageId,
            "planSceneId": self.planSceneId,
            "consistencyFlag": self.consistencyFlag,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SceneContext":
        return cls(
            name=data.get("name", ""),
            image=data.get("image", ""),
            style=data.get("style", DEFAULT_STYLE),
            prompt=data.get("prompt", ""),
            sourceId=data.get("sourceId", 0),
            sourceType=data.get("sourceType", 0),
            dramaSceneId=data.get("dramaSceneId", 0),
            imageSourceType=data.get("imageSourceType", 0),
            dramaSceneImageId=data.get("dramaSceneImageId", 0),
            planSceneId=data.get("planSceneId", ""),
            consistencyFlag=data.get("consistencyFlag", False),
        )


@dataclass
class SceneEntity:
    """场景实体"""
    elementId: str = ""
    elementType: str = "SCENE"
    transStatus: str = "PENDING"
    transId: str = ""
    elementUrl: str = ""  # 图片链接，先留空
    elementCtx: Optional[SceneContext] = None
    
    def __post_init__(self):
        if not self.elementId:
            self.elementId = str(int(uuid.uuid4().int % (10**19)))
        if not self.transId:
            self.transId = str(int(uuid.uuid4().int % (10**19)))
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "elementId": self.elementId,
            "elementType": self.elementType,
            "transStatus": self.transStatus,
            "transId": self.transId,
            "elementUrl": self.elementUrl,
            "elementCtx": self.elementCtx.to_dict() if self.elementCtx else {},
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SceneEntity":
        ctx_data = data.get("elementCtx", {})
        ctx = SceneContext.from_dict(ctx_data) if ctx_data else None
        return cls(
            elementId=data.get("elementId", ""),
            elementType=data.get("elementType", "SCENE"),
            transStatus=data.get("transStatus", "PENDING"),
            transId=data.get("transId", ""),
            elementUrl=data.get("elementUrl", ""),
            elementCtx=ctx,
        )


@dataclass
class EntityExtractionResult:
    """实体提取结果"""
    characters: List[CharacterEntity] = field(default_factory=list)
    scenes: List[SceneEntity] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "characters": {
                "code": 200,
                "msg": "操作成功",
                "data": [c.to_dict() for c in self.characters]
            },
            "scenes": {
                "code": 200,
                "msg": "操作成功",
                "data": [s.to_dict() for s in self.scenes]
            }
        }
    
    def get_characters_json(self) -> Dict[str, Any]:
        """获取角色 JSON 格式"""
        return {
            "code": 200,
            "msg": "操作成功",
            "data": [c.to_dict() for c in self.characters]
        }
    
    def get_scenes_json(self) -> Dict[str, Any]:
        """获取场景 JSON 格式"""
        return {
            "code": 200,
            "msg": "操作成功",
            "data": [s.to_dict() for s in self.scenes]
        }


@dataclass
class EntityState:
    """实体提取状态"""
    novel_content: str = ""
    word_count: int = 0
    style: str = DEFAULT_STYLE  # 默认画风（使用完整的风格描述）
    
    characters: List[CharacterEntity] = field(default_factory=list)
    scenes: List[SceneEntity] = field(default_factory=list)
    
    output_file: str = ""
    errors: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "word_count": self.word_count,
            "style": self.style,
            "character_count": len(self.characters),
            "scene_count": len(self.scenes),
            "output_file": self.output_file,
            "errors": self.errors,
        }
    
    def get_result(self) -> EntityExtractionResult:
        """获取提取结果"""
        return EntityExtractionResult(
            characters=self.characters,
            scenes=self.scenes,
        )

