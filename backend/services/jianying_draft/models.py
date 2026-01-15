# -*- coding: utf-8 -*-
"""
🎬 剪映草稿数据模型

定义剪映草稿操作的数据结构
"""

from dataclasses import dataclass
from typing import Optional, List, Tuple

# 时间单位：微秒
SEC = 1_000_000


@dataclass
class MediaInfo:
    """媒体信息基类"""

    path: str
    start: int = 0
    duration: int = 3 * SEC

    @property
    def end(self) -> int:
        return self.start + self.duration


@dataclass
class ImageInfo(MediaInfo):
    """图片信息"""

    width: int = 1920
    height: int = 1080
    in_animation: Optional[str] = None
    out_animation: Optional[str] = None
    transition: Optional[str] = None
    transition_duration: int = 500000


@dataclass
class VideoInfo(MediaInfo):
    """视频信息"""

    width: int = 1920
    height: int = 1080
    volume: float = 1.0
    speed: float = 1.0
    source_start: int = 0
    source_duration: Optional[int] = None
    in_animation: Optional[str] = None
    out_animation: Optional[str] = None
    transition: Optional[str] = None
    transition_duration: int = 500000
    mask: Optional[str] = None


@dataclass
class AudioInfo(MediaInfo):
    """音频信息"""

    volume: float = 1.0
    speed: float = 1.0
    fade_in: int = 0
    fade_out: int = 0


@dataclass
class TextInfo:
    """文本/字幕信息"""

    text: str
    start: int = 0
    duration: int = 3 * SEC
    font: Optional[str] = None
    size: float = 8.0
    color: Tuple[float, float, float] = (1.0, 1.0, 1.0)
    alpha: float = 1.0
    align: int = 1  # 0左 1中 2右
    position_x: float = 0.0
    position_y: float = -0.8
    in_animation: Optional[str] = None
    out_animation: Optional[str] = None
    in_animation_duration: int = 500000  # 入场动画时长（微秒），默认0.5秒
    out_animation_duration: int = 500000  # 出场动画时长（微秒），默认0.5秒
    border_color: Optional[Tuple[float, float, float]] = None
    border_width: float = 40.0
    shadow: bool = False
    shadow_color: Tuple[float, float, float] = (0.0, 0.0, 0.0)


@dataclass
class EffectInfo:
    """特效信息"""

    name: str
    start: int = 0
    duration: int = 3 * SEC
    params: Optional[List[float]] = None


@dataclass
class FilterInfo:
    """滤镜信息"""

    name: str
    start: int = 0
    duration: int = 3 * SEC
    intensity: float = 100.0


@dataclass
class KeyframeInfo:
    """关键帧信息"""

    property: str
    time_offset: int
    value: float
