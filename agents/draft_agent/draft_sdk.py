# -*- coding: utf-8 -*-
"""
🎬 剪映草稿 SDK (Python 版)

提供剪映草稿的数据结构和操作方法
这是 jy_draft npm 包的 Python 移植版本
"""

import uuid
import json
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from enum import Enum


# ============================================================================
# 枚举定义
# ============================================================================

class TrackTypes(str, Enum):
    """轨道类型"""
    VIDEO = "video"
    AUDIO = "audio"
    TEXT = "text"
    STICKER = "sticker"
    EFFECT = "effect"
    FILTER = "filter"


class MaterialType(str, Enum):
    """素材类型"""
    VIDEO = "video"
    PHOTO = "photo"
    AUDIO = "audio"


# ============================================================================
# 数据结构
# ============================================================================

@dataclass
class TimeRange:
    """时间范围"""
    start: int = 0
    duration: int = 0


@dataclass
class Transform:
    """变换信息"""
    x: float = 0.0
    y: float = 0.0


@dataclass
class Scale:
    """缩放信息"""
    x: float = 1.0
    y: float = 1.0


@dataclass
class Clip:
    """片段裁剪信息"""
    alpha: float = 1.0
    transform: Transform = field(default_factory=Transform)
    scale: Scale = field(default_factory=Scale)


@dataclass
class Segment:
    """轨道片段"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    material_id: str = ""
    target_timerange: TimeRange = field(default_factory=TimeRange)
    source_timerange: TimeRange = field(default_factory=TimeRange)
    extra_material_refs: List[str] = field(default_factory=list)
    clip: Clip = field(default_factory=Clip)
    speed: float = 1.0
    volume: float = 1.0
    keyframes: List[Dict[str, Any]] = field(default_factory=list)
    
    def add_keyframe(self, property_type: str, offset: int, value: float):
        """添加关键帧"""
        self.keyframes.append({
            "property": property_type,
            "offset": offset,
            "value": value,
        })
    
    def to_dict(self) -> dict:
        result = {
            "id": self.id,
            "material_id": self.material_id,
            "target_timerange": {"start": self.target_timerange.start, "duration": self.target_timerange.duration},
            "source_timerange": {"start": self.source_timerange.start, "duration": self.source_timerange.duration},
            "extra_material_refs": self.extra_material_refs,
            "clip": {
                "alpha": self.clip.alpha,
                "transform": {"x": self.clip.transform.x, "y": self.clip.transform.y},
                "scale": {"x": self.clip.scale.x, "y": self.clip.scale.y},
            },
            "speed": self.speed,
            "volume": self.volume,
        }
        if self.keyframes:
            result["keyframes"] = self.keyframes
        return result


@dataclass
class Track:
    """轨道"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = "video"
    segments: List[Segment] = field(default_factory=list)
    
    def add_segment(self, material_id: str, start: int, duration: int) -> Segment:
        """添加片段到轨道"""
        segment = Segment(
            material_id=material_id,
            target_timerange=TimeRange(start=start, duration=duration),
            source_timerange=TimeRange(start=0, duration=duration),
        )
        self.segments.append(segment)
        return segment
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type,
            "segments": [s.to_dict() for s in self.segments],
        }


# ============================================================================
# 素材类
# ============================================================================

@dataclass
class VideoMaterial:
    """视频/图片素材"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = "video"
    path: str = ""
    duration: int = 5000000
    width: int = 1920
    height: int = 1080
    material_type: str = "video"  # video / photo
    check_flag: int = 0
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type,
            "path": self.path,
            "duration": self.duration,
            "width": self.width,
            "height": self.height,
            "material_type": self.material_type,
            "check_flag": self.check_flag,
        }


@dataclass
class AudioMaterial:
    """音频素材"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = "audio"
    path: str = ""
    duration: int = 5000000
    check_flag: int = 0
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type,
            "path": self.path,
            "duration": self.duration,
            "check_flag": self.check_flag,
        }


@dataclass
class TextMaterial:
    """文字素材"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = "text"
    content: str = ""
    font: str = ""
    alignment: int = 1
    text_color: str = "#ffffff"
    font_size: int = 15
    global_alpha: float = 1.0
    letter_spacing: float = 0.0
    line_spacing: float = 0.0
    border_color: str = ""
    border_width: float = 0.0
    has_shadow: bool = False
    shadow_color: str = "#000000"
    shadow_alpha: float = 0.9
    shadow_distance: float = 5.0
    shadow_angle: float = -45.0
    shadow_diffuse: float = 0.025
    typesetting: int = 0
    check_flag: int = 0
    
    def to_dict(self) -> dict:
        result = {
            "id": self.id,
            "type": self.type,
            "content": self.content,
            "font": self.font,
            "alignment": self.alignment,
            "text_color": self.text_color,
            "font_size": self.font_size,
            "global_alpha": self.global_alpha,
            "letter_spacing": self.letter_spacing,
            "line_spacing": self.line_spacing,
            "typesetting": self.typesetting,
            "check_flag": self.check_flag,
        }
        if self.border_color:
            result["border_color"] = self.border_color
            result["border_width"] = self.border_width
        if self.has_shadow:
            result["has_shadow"] = self.has_shadow
            result["shadow_color"] = self.shadow_color
            result["shadow_alpha"] = self.shadow_alpha
            result["shadow_distance"] = self.shadow_distance
            result["shadow_angle"] = self.shadow_angle
            result["shadow_diffuse"] = self.shadow_diffuse
        return result


@dataclass 
class Animation:
    """动画"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = "in"  # in / out / group(loop)
    name: str = ""
    duration: int = 500000
    resource_id: str = ""
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type,
            "name": self.name,
            "duration": self.duration,
            "resource_id": self.resource_id,
        }


@dataclass
class AnimationMaterial:
    """动画素材"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = "video_animation"  # video_animation / text_animation
    animations: List[Animation] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type,
            "animations": [a.to_dict() for a in self.animations],
        }


@dataclass
class Transition:
    """转场"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = "transition"
    name: str = ""
    duration: int = 500000
    resource_id: str = ""
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type,
            "name": self.name,
            "duration": self.duration,
            "resource_id": self.resource_id,
        }


@dataclass
class AudioEffect:
    """音频特效"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = "audio_effect"
    name: str = ""
    resource_id: str = ""
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type,
            "name": self.name,
            "resource_id": self.resource_id,
        }


@dataclass
class VideoEffect:
    """视频特效"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = "video_effect"
    name: str = ""
    resource_id: str = ""
    effect_id: str = ""
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type,
            "name": self.name,
            "resource_id": self.resource_id,
            "effect_id": self.effect_id,
        }


@dataclass
class Mask:
    """遮罩"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = "mask"
    name: str = ""
    config: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type,
            "name": self.name,
            "config": self.config,
        }


@dataclass
class SpeedMaterial:
    """变速素材"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = "speed"
    mode: int = 0  # 0: 常规变速, 1: 曲线变速
    speed: float = 1.0
    curve_speed: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> dict:
        result = {
            "id": self.id,
            "type": self.type,
            "mode": self.mode,
            "speed": self.speed,
        }
        if self.curve_speed:
            result["curve_speed"] = self.curve_speed
        return result


# ============================================================================
# 草稿主类
# ============================================================================

class Draft:
    """
    剪映草稿类
    
    用于创建和编辑剪映草稿
    """
    
    def __init__(self, width: int = 1080, height: int = 1920):
        """
        初始化草稿
        
        Args:
            width: 画布宽度
            height: 画布高度
        """
        self.id = str(uuid.uuid4())
        self.canvas_config = {
            "width": width,
            "height": height,
        }
        self.duration = 10000000  # 默认10秒
        
        # 轨道
        self.tracks: List[Track] = []
        
        # 素材
        self.materials = {
            "videos": [],
            "audios": [],
            "texts": [],
            "video_animations": [],
            "text_animations": [],
            "transitions": [],
            "audio_effects": [],
            "video_effects": [],
            "masks": [],
            "speeds": [],
            "effects": [],
        }
    
    def add_track(self, track_type: str) -> Track:
        """添加轨道"""
        track = Track(type=track_type)
        self.tracks.append(track)
        return track
    
    def get_segment_by_id(self, segment_id: str) -> Optional[Segment]:
        """根据 ID 获取片段"""
        for track in self.tracks:
            for segment in track.segments:
                if segment.id == segment_id:
                    return segment
        return None
    
    def create_video_material(
        self,
        path: str,
        duration: int,
        width: int,
        height: int,
        material_type: str = "video"
    ) -> VideoMaterial:
        """创建视频/图片素材"""
        material = VideoMaterial(
            path=path,
            duration=duration,
            width=width,
            height=height,
            material_type=material_type,
        )
        self.materials["videos"].append(material)
        return material
    
    def create_audio_material(self, path: str, duration: int) -> AudioMaterial:
        """创建音频素材"""
        material = AudioMaterial(path=path, duration=duration)
        self.materials["audios"].append(material)
        return material
    
    def create_text_material(self, content: str, font: str = "") -> TextMaterial:
        """创建文字素材"""
        material = TextMaterial(content=content, font=font)
        self.materials["texts"].append(material)
        return material
    
    def create_video_animation(
        self,
        in_animation: str = "",
        out_animation: str = "",
        loop_animation: str = ""
    ) -> AnimationMaterial:
        """创建视频/图片动画"""
        animations = []
        if in_animation:
            animations.append(Animation(type="in", name=in_animation))
        if out_animation:
            animations.append(Animation(type="out", name=out_animation))
        if loop_animation:
            animations.append(Animation(type="group", name=loop_animation))
        
        material = AnimationMaterial(type="video_animation", animations=animations)
        self.materials["video_animations"].append(material)
        return material
    
    def create_text_animation(
        self,
        in_animation: str = "",
        out_animation: str = "",
        loop_animation: str = ""
    ) -> AnimationMaterial:
        """创建文字动画"""
        animations = []
        if in_animation:
            animations.append(Animation(type="in", name=in_animation))
        if out_animation:
            animations.append(Animation(type="out", name=out_animation))
        if loop_animation:
            animations.append(Animation(type="loop", name=loop_animation))
        
        material = AnimationMaterial(type="text_animation", animations=animations)
        self.materials["text_animations"].append(material)
        return material
    
    def create_transition(self, name: str, duration: int = 500000) -> Transition:
        """创建转场"""
        transition = Transition(name=name, duration=duration)
        self.materials["transitions"].append(transition)
        return transition
    
    def create_audio_effect(self, name: str) -> AudioEffect:
        """创建音频特效"""
        effect = AudioEffect(name=name)
        self.materials["audio_effects"].append(effect)
        return effect
    
    def create_video_effect(self, name: str) -> VideoEffect:
        """创建视频特效"""
        effect = VideoEffect(name=name, effect_id=name)
        self.materials["video_effects"].append(effect)
        return effect
    
    def create_mask(self, name: str) -> Mask:
        """创建遮罩"""
        mask = Mask(name=name, config={"width": 1.0, "height": 1.0})
        self.materials["masks"].append(mask)
        return mask
    
    def create_speed(
        self,
        speed: float,
        curve_speed: Optional[Dict[str, Any]] = None
    ) -> SpeedMaterial:
        """创建变速素材"""
        mode = 1 if curve_speed else 0
        material = SpeedMaterial(mode=mode, speed=speed, curve_speed=curve_speed)
        self.materials["speeds"].append(material)
        return material
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "id": self.id,
            "canvas_config": self.canvas_config,
            "duration": self.duration,
            "tracks": [t.to_dict() for t in self.tracks],
            "materials": {
                "videos": [m.to_dict() for m in self.materials["videos"]],
                "audios": [m.to_dict() for m in self.materials["audios"]],
                "texts": [m.to_dict() for m in self.materials["texts"]],
                "video_animations": [m.to_dict() for m in self.materials["video_animations"]],
                "text_animations": [m.to_dict() for m in self.materials["text_animations"]],
                "transitions": [m.to_dict() for m in self.materials["transitions"]],
                "audio_effects": [m.to_dict() for m in self.materials["audio_effects"]],
                "video_effects": [m.to_dict() for m in self.materials["video_effects"]],
                "masks": [m.to_dict() for m in self.materials["masks"]],
                "speeds": [m.to_dict() for m in self.materials["speeds"]],
                "effects": self.materials["effects"],
            },
        }
    
    def to_json(self) -> str:
        """转换为 JSON 字符串"""
        return json.dumps(self.to_dict(), ensure_ascii=False)
    
    @classmethod
    def from_dict(cls, data: dict) -> "Draft":
        """从字典创建草稿"""
        canvas = data.get("canvas_config", {})
        draft = cls(
            width=canvas.get("width", 1080),
            height=canvas.get("height", 1920),
        )
        draft.id = data.get("id", draft.id)
        draft.duration = data.get("duration", draft.duration)
        
        # 恢复轨道
        for track_data in data.get("tracks", []):
            track = Track(
                id=track_data.get("id"),
                type=track_data.get("type", "video"),
            )
            for seg_data in track_data.get("segments", []):
                segment = Segment(
                    id=seg_data.get("id"),
                    material_id=seg_data.get("material_id", ""),
                )
                tr = seg_data.get("target_timerange", {})
                segment.target_timerange = TimeRange(
                    start=tr.get("start", 0),
                    duration=tr.get("duration", 0),
                )
                sr = seg_data.get("source_timerange", {})
                segment.source_timerange = TimeRange(
                    start=sr.get("start", 0),
                    duration=sr.get("duration", 0),
                )
                segment.extra_material_refs = seg_data.get("extra_material_refs", [])
                clip_data = seg_data.get("clip", {})
                segment.clip.alpha = clip_data.get("alpha", 1.0)
                transform = clip_data.get("transform", {})
                segment.clip.transform.x = transform.get("x", 0.0)
                segment.clip.transform.y = transform.get("y", 0.0)
                scale = clip_data.get("scale", {})
                segment.clip.scale.x = scale.get("x", 1.0)
                segment.clip.scale.y = scale.get("y", 1.0)
                segment.speed = seg_data.get("speed", 1.0)
                segment.volume = seg_data.get("volume", 1.0)
                segment.keyframes = seg_data.get("keyframes", [])
                track.segments.append(segment)
            draft.tracks.append(track)
        
        # 恢复素材（简化处理，保留原始数据）
        materials = data.get("materials", {})
        
        for video_data in materials.get("videos", []):
            material = VideoMaterial(
                id=video_data.get("id"),
                path=video_data.get("path", ""),
                duration=video_data.get("duration", 5000000),
                width=video_data.get("width", 1920),
                height=video_data.get("height", 1080),
                material_type=video_data.get("material_type", "video"),
            )
            draft.materials["videos"].append(material)
        
        for audio_data in materials.get("audios", []):
            material = AudioMaterial(
                id=audio_data.get("id"),
                path=audio_data.get("path", ""),
                duration=audio_data.get("duration", 5000000),
            )
            draft.materials["audios"].append(material)
        
        for text_data in materials.get("texts", []):
            material = TextMaterial(
                id=text_data.get("id"),
                content=text_data.get("content", ""),
                font=text_data.get("font", ""),
                alignment=text_data.get("alignment", 1),
                text_color=text_data.get("text_color", "#ffffff"),
            )
            draft.materials["texts"].append(material)
        
        # 其他素材保留原始数据
        draft.materials["video_animations"] = materials.get("video_animations", [])
        draft.materials["text_animations"] = materials.get("text_animations", [])
        draft.materials["transitions"] = materials.get("transitions", [])
        draft.materials["audio_effects"] = materials.get("audio_effects", [])
        draft.materials["video_effects"] = materials.get("video_effects", [])
        draft.materials["masks"] = materials.get("masks", [])
        draft.materials["speeds"] = materials.get("speeds", [])
        draft.materials["effects"] = materials.get("effects", [])
        
        return draft
    
    @classmethod
    def from_json(cls, json_str: str) -> "Draft":
        """从 JSON 字符串创建草稿"""
        data = json.loads(json_str)
        return cls.from_dict(data)
