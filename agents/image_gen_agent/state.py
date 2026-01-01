"""
🎨 ImageGenAgent 状态定义

图像生成会话状态数据结构：
- ImageGenState: 会话状态
- GenerationRecord: 生成记录
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
import uuid


class GenerationMode(str, Enum):
    """生成模式"""
    TEXT_TO_IMAGE = "text_to_image"      # 文生图
    IMAGE_TO_IMAGE = "image_to_image"    # 图生图


@dataclass
class GenerationRecord:
    """图片生成记录"""
    record_id: str                        # 记录唯一ID
    mode: GenerationMode                  # 生成模式
    prompt: str                           # 使用的提示词
    prompt_cn: str = ""                   # 中文提示词（用于记录）
    reference_images: List[str] = field(default_factory=list)  # 参考图片列表
    
    # 生成结果
    image_url: Optional[str] = None       # 生成的图片URL
    image_path: Optional[str] = None      # 本地保存路径
    
    # 生成参数
    size: str = "2K"
    aspect_ratio: str = "16:9"
    
    # 元数据
    created_at: datetime = field(default_factory=datetime.now)
    user_request: str = ""                # 用户原始请求
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id": self.record_id,
            "mode": self.mode.value,
            "prompt": self.prompt,
            "prompt_cn": self.prompt_cn,
            "reference_images": self.reference_images,
            "image_url": self.image_url,
            "image_path": self.image_path,
            "size": self.size,
            "aspect_ratio": self.aspect_ratio,
            "created_at": self.created_at.isoformat(),
            "user_request": self.user_request,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GenerationRecord":
        return cls(
            record_id=data.get("record_id", str(uuid.uuid4())),
            mode=GenerationMode(data.get("mode", "text_to_image")),
            prompt=data.get("prompt", ""),
            prompt_cn=data.get("prompt_cn", ""),
            reference_images=data.get("reference_images", []),
            image_url=data.get("image_url"),
            image_path=data.get("image_path"),
            size=data.get("size", "2K"),
            aspect_ratio=data.get("aspect_ratio", "16:9"),
            created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.now(),
            user_request=data.get("user_request", ""),
        )


@dataclass
class ConversationMessage:
    """对话消息"""
    role: str                             # "user" / "assistant" / "system"
    content: str                          # 消息内容
    timestamp: datetime = field(default_factory=datetime.now)
    
    # 工具调用信息（可选）
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    
    # 图片信息（可选，当消息包含生成的图片时）
    image_url: Optional[str] = None
    image_path: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "tool_calls": self.tool_calls,
            "image_url": self.image_url,
            "image_path": self.image_path,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConversationMessage":
        return cls(
            role=data.get("role", "user"),
            content=data.get("content", ""),
            timestamp=datetime.fromisoformat(data["timestamp"]) if "timestamp" in data else datetime.now(),
            tool_calls=data.get("tool_calls", []),
            image_url=data.get("image_url"),
            image_path=data.get("image_path"),
        )


@dataclass
class ImageGenState:
    """图像生成会话状态"""
    
    # ========== 会话标识 ==========
    session_id: str                       # 会话唯一ID
    analysis_id: str                      # 分析记录UUID
    analysis_db_id: int = 0               # 数据库中的分析记录ID
    scene_id: int = 0                     # 场景ID (storyboard_scene.id)
    shot_id: int = 0                      # 镜头ID (storyboard_shot.id)
    
    # ========== 分镜头上下文 ==========
    shot_data: Dict[str, Any] = field(default_factory=dict)      # 镜头完整数据
    scene_data: Dict[str, Any] = field(default_factory=dict)     # 场景数据
    
    # 角色信息
    characters_in_shot: List[str] = field(default_factory=list)  # 镜头中的角色名列表
    character_reference_images: Dict[str, str] = field(default_factory=dict)  # 角色名 -> 图片URL
    
    # 风格信息
    style_prompt: str = ""                # 风格提示词
    style_anchor: Dict[str, Any] = field(default_factory=dict)   # 风格锚点数据
    
    # ========== 当前图片状态 ==========
    current_image_url: Optional[str] = None       # 当前镜头图片URL
    current_image_path: Optional[str] = None      # 当前镜头图片本地路径
    has_image: bool = False                        # 是否已有图片
    
    # ========== 当前提示词 ==========
    current_prompt: Optional[str] = None          # 当前使用的英文提示词
    current_prompt_cn: Optional[str] = None       # 当前使用的中文提示词
    base_image_prompt: Optional[str] = None       # 镜头原始的 image_prompt
    
    # ========== 对话历史 ==========
    conversation_history: List[ConversationMessage] = field(default_factory=list)
    
    # ========== 生成历史 ==========
    generation_history: List[GenerationRecord] = field(default_factory=list)
    
    # ========== 会话元数据 ==========
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    is_active: bool = True
    
    # ========== 日志 ==========
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    def add_message(self, role: str, content: str, tool_calls: List[Dict] = None, 
                    image_url: str = None, image_path: str = None):
        """添加对话消息"""
        msg = ConversationMessage(
            role=role,
            content=content,
            tool_calls=tool_calls or [],
            image_url=image_url,
            image_path=image_path
        )
        self.conversation_history.append(msg)
        self.updated_at = datetime.now()
    
    def add_generation_record(self, record: GenerationRecord):
        """添加生成记录"""
        self.generation_history.append(record)
        self.updated_at = datetime.now()
    
    def update_current_image(self, image_url: str, image_path: str = None):
        """更新当前图片"""
        self.current_image_url = image_url
        self.current_image_path = image_path
        self.has_image = True
        self.updated_at = datetime.now()
    
    def get_conversation_for_llm(self) -> List[Dict[str, str]]:
        """获取用于 LLM 的对话历史格式"""
        return [
            {"role": msg.role, "content": msg.content}
            for msg in self.conversation_history
        ]
    
    def get_last_generation(self) -> Optional[GenerationRecord]:
        """获取最后一次生成记录"""
        if self.generation_history:
            return self.generation_history[-1]
        return None
    
    def get_summary(self) -> Dict[str, Any]:
        """获取会话摘要"""
        return {
            "session_id": self.session_id,
            "analysis_id": self.analysis_id,
            "scene_id": self.scene_id,
            "shot_id": self.shot_id,
            "has_image": self.has_image,
            "current_image_url": self.current_image_url,
            "conversation_count": len(self.conversation_history),
            "generation_count": len(self.generation_history),
            "characters": self.characters_in_shot,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }
    
    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典"""
        return {
            "session_id": self.session_id,
            "analysis_id": self.analysis_id,
            "analysis_db_id": self.analysis_db_id,
            "scene_id": self.scene_id,
            "shot_id": self.shot_id,
            "shot_data": self.shot_data,
            "scene_data": self.scene_data,
            "characters_in_shot": self.characters_in_shot,
            "character_reference_images": self.character_reference_images,
            "style_prompt": self.style_prompt,
            "style_anchor": self.style_anchor,
            "current_image_url": self.current_image_url,
            "current_image_path": self.current_image_path,
            "has_image": self.has_image,
            "current_prompt": self.current_prompt,
            "current_prompt_cn": self.current_prompt_cn,
            "base_image_prompt": self.base_image_prompt,
            "conversation_history": [msg.to_dict() for msg in self.conversation_history],
            "generation_history": [rec.to_dict() for rec in self.generation_history],
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "is_active": self.is_active,
            "messages": self.messages,
            "errors": self.errors,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ImageGenState":
        """从字典反序列化"""
        state = cls(
            session_id=data.get("session_id", str(uuid.uuid4())),
            analysis_id=data.get("analysis_id", ""),
            analysis_db_id=data.get("analysis_db_id", 0),
            scene_id=data.get("scene_id", 0),
            shot_id=data.get("shot_id", 0),
        )
        
        state.shot_data = data.get("shot_data", {})
        state.scene_data = data.get("scene_data", {})
        state.characters_in_shot = data.get("characters_in_shot", [])
        state.character_reference_images = data.get("character_reference_images", {})
        state.style_prompt = data.get("style_prompt", "")
        state.style_anchor = data.get("style_anchor", {})
        state.current_image_url = data.get("current_image_url")
        state.current_image_path = data.get("current_image_path")
        state.has_image = data.get("has_image", False)
        state.current_prompt = data.get("current_prompt")
        state.current_prompt_cn = data.get("current_prompt_cn")
        state.base_image_prompt = data.get("base_image_prompt")
        
        state.conversation_history = [
            ConversationMessage.from_dict(msg) 
            for msg in data.get("conversation_history", [])
        ]
        state.generation_history = [
            GenerationRecord.from_dict(rec) 
            for rec in data.get("generation_history", [])
        ]
        
        if "created_at" in data:
            state.created_at = datetime.fromisoformat(data["created_at"])
        if "updated_at" in data:
            state.updated_at = datetime.fromisoformat(data["updated_at"])
        
        state.is_active = data.get("is_active", True)
        state.messages = data.get("messages", [])
        state.errors = data.get("errors", [])
        
        return state

