# -*- coding: utf-8 -*-
"""
🎬 剪映草稿服务抽象层

基于 pyJianYingDraft 封装的草稿操作服务
提供统一的接口供 Agent 调用
"""

import os
import sys
from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum

# 添加 pyJianYingDraft 路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'pyJianYingDraft'))

import pyJianYingDraft as draft
from pyJianYingDraft import (
    DraftFolder, ScriptFile, TrackType,
    VideoMaterial, AudioMaterial, VideoSegment, AudioSegment, TextSegment,
    Timerange, trange, tim, SEC,
    ClipSettings, TextStyle, TextBorder, TextShadow, TextBackground,
    IntroType, OutroType, GroupAnimationType,
    TextIntro, TextOutro, TextLoopAnim,
    TransitionType, FilterType, MaskType,
    VideoSceneEffectType, AudioSceneEffectType,
    KeyframeProperty,
)


# ============================================================================
# 数据类定义
# ============================================================================

@dataclass
class TimeRange:
    """时间范围（微秒）"""
    start: int
    duration: int
    
    @property
    def end(self) -> int:
        return self.start + self.duration
    
    def to_timerange(self) -> Timerange:
        """转换为 pyJianYingDraft 的 Timerange"""
        return Timerange(self.start, self.duration)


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
    loop_animation: Optional[str] = None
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
    effect: Optional[str] = None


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
    loop_animation: Optional[str] = None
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
    property: str  # alpha, scale_x, scale_y, transform_x, transform_y, rotation
    time_offset: int
    value: float


# ============================================================================
# 动画/转场/特效映射
# ============================================================================

# 入场动画映射
INTRO_ANIMATION_MAP = {
    "渐显": IntroType.渐显,
    "向右滑动": IntroType.向右滑动,
    "向左滑动": IntroType.向左滑动,
    "向上滑动": IntroType.向上滑动,
    "向下滑动": IntroType.向下滑动,
    "斜切": IntroType.斜切,
    "放大": IntroType.放大,
    "缩小": IntroType.缩小,
}

# 出场动画映射
OUTRO_ANIMATION_MAP = {
    "渐隐": OutroType.渐隐,
    "向右滑出": OutroType.向右滑动,
    "向左滑出": OutroType.向左滑动,
    "向上滑出": OutroType.向上滑动,
    "向下滑出": OutroType.向下滑动,
}

# 组合动画映射
GROUP_ANIMATION_MAP = {
    "呼吸": GroupAnimationType.呼吸,
    "闪烁": GroupAnimationType.闪烁,
}

# 文本入场动画映射
TEXT_INTRO_MAP = {
    "渐显": TextIntro.渐显,
    "打字机": TextIntro.打字机,
    "复古打字机": TextIntro.复古打字机,
    "弹跳": TextIntro.弹跳,
}

# 文本出场动画映射
TEXT_OUTRO_MAP = {
    "渐隐": TextOutro.渐隐,
    "弹簧": TextOutro.弹簧,
    "故障闪动": TextOutro.故障闪动,
}

# 文本循环动画映射
TEXT_LOOP_MAP = {
    "色差故障": TextLoopAnim.色差故障,
    "抖动": TextLoopAnim.抖动,
}

# 转场映射
TRANSITION_MAP = {
    "叠化": TransitionType.叠化,
    "闪白": TransitionType.闪白,
    "闪黑": TransitionType.闪黑,
    "信号故障": TransitionType.信号故障,
    "运动模糊": TransitionType.运动模糊,
}

# 蒙版映射
MASK_MAP = {
    "圆形": MaskType.圆形,
    "矩形": MaskType.矩形,
    "爱心": MaskType.爱心,
    "星形": MaskType.星形,
    "线性": MaskType.线性,
    "镜面": MaskType.镜面,
}

# 关键帧属性映射
KEYFRAME_PROPERTY_MAP = {
    "alpha": KeyframeProperty.alpha,
    "scale_x": KeyframeProperty.scale_x,
    "scale_y": KeyframeProperty.scale_y,
    "transform_x": KeyframeProperty.position_x,
    "transform_y": KeyframeProperty.position_y,
    "rotation": KeyframeProperty.rotation,
    "volume": KeyframeProperty.volume,
}


# ============================================================================
# 草稿服务抽象基类
# ============================================================================

class BaseDraftService(ABC):
    """草稿服务抽象基类"""
    
    @abstractmethod
    def create_draft(self, name: str, width: int, height: int, fps: int = 30) -> str:
        """创建新草稿，返回草稿ID"""
        pass
    
    @abstractmethod
    def load_draft(self, draft_id: str) -> bool:
        """加载现有草稿"""
        pass
    
    @abstractmethod
    def save_draft(self) -> str:
        """保存草稿，返回保存路径"""
        pass
    
    @abstractmethod
    def add_video(self, info: VideoInfo, track_name: Optional[str] = None) -> str:
        """添加视频，返回片段ID"""
        pass
    
    @abstractmethod
    def add_image(self, info: ImageInfo, track_name: Optional[str] = None) -> str:
        """添加图片，返回片段ID"""
        pass
    
    @abstractmethod
    def add_audio(self, info: AudioInfo, track_name: Optional[str] = None) -> str:
        """添加音频，返回片段ID"""
        pass
    
    @abstractmethod
    def add_text(self, info: TextInfo, track_name: Optional[str] = None) -> str:
        """添加文本，返回片段ID"""
        pass
    
    @abstractmethod
    def add_effect(self, info: EffectInfo, track_name: Optional[str] = None) -> bool:
        """添加特效"""
        pass
    
    @abstractmethod
    def add_filter(self, info: FilterInfo, track_name: Optional[str] = None) -> bool:
        """添加滤镜"""
        pass
    
    @abstractmethod
    def get_duration(self) -> int:
        """获取草稿总时长（微秒）"""
        pass
    
    @abstractmethod
    def list_tracks(self) -> List[Dict[str, Any]]:
        """列出所有轨道"""
        pass


# ============================================================================
# pyJianYingDraft 实现
# ============================================================================

class PyJianYingDraftService(BaseDraftService):
    """基于 pyJianYingDraft 的草稿服务实现"""
    
    def __init__(self, draft_folder_path: str):
        """
        初始化服务
        
        Args:
            draft_folder_path: 剪映草稿文件夹路径
        """
        self.draft_folder_path = draft_folder_path
        self.draft_folder = DraftFolder(draft_folder_path)
        self.script: Optional[ScriptFile] = None
        self.current_draft_name: Optional[str] = None
        
        # 轨道计数器（用于自动命名）
        self._track_counters = {
            TrackType.video: 0,
            TrackType.audio: 0,
            TrackType.text: 0,
            TrackType.effect: 0,
            TrackType.filter: 0,
        }
        
        # 片段ID映射
        self._segment_map: Dict[str, Any] = {}
    
    def create_draft(self, name: str, width: int = 1920, height: int = 1080, fps: int = 30) -> str:
        """创建新草稿"""
        self.script = self.draft_folder.create_draft(
            name, width, height, fps, allow_replace=True
        )
        self.current_draft_name = name
        self._track_counters = {k: 0 for k in self._track_counters}
        self._segment_map = {}
        return name
    
    def load_draft(self, draft_name: str) -> bool:
        """加载现有草稿作为模板"""
        try:
            self.script = self.draft_folder.load_template(draft_name)
            self.current_draft_name = draft_name
            return True
        except FileNotFoundError:
            return False
    
    def save_draft(self) -> str:
        """保存草稿"""
        if self.script is None:
            raise ValueError("没有打开的草稿")
        self.script.save()
        return self.script.save_path or ""
    
    def _ensure_track(self, track_type: TrackType, track_name: Optional[str] = None) -> str:
        """确保轨道存在，返回轨道名"""
        if self.script is None:
            raise ValueError("没有打开的草稿")
        
        if track_name is None:
            # 自动生成轨道名
            self._track_counters[track_type] += 1
            track_name = f"{track_type.name}_{self._track_counters[track_type]}"
        
        # 检查轨道是否存在
        if track_name not in self.script.tracks:
            self.script.add_track(track_type, track_name)
        
        return track_name
    
    def add_video(self, info: VideoInfo, track_name: Optional[str] = None) -> str:
        """添加视频片段"""
        if self.script is None:
            raise ValueError("没有打开的草稿")
        
        track_name = self._ensure_track(TrackType.video, track_name)
        
        # 创建素材
        material = VideoMaterial(info.path)
        
        # 计算时间范围
        target_range = Timerange(info.start, info.duration)
        source_range = None
        if info.source_duration:
            source_range = Timerange(info.source_start, info.source_duration)
        
        # 创建片段
        clip_settings = ClipSettings()
        segment = VideoSegment(
            material, target_range,
            source_timerange=source_range,
            speed=info.speed if info.speed != 1.0 else None,
            volume=info.volume,
            clip_settings=clip_settings,
        )
        
        # 添加动画
        if info.in_animation and info.in_animation in INTRO_ANIMATION_MAP:
            segment.add_animation(INTRO_ANIMATION_MAP[info.in_animation])
        if info.out_animation and info.out_animation in OUTRO_ANIMATION_MAP:
            segment.add_animation(OUTRO_ANIMATION_MAP[info.out_animation])
        
        # 添加转场
        if info.transition and info.transition in TRANSITION_MAP:
            segment.add_transition(TRANSITION_MAP[info.transition], duration=info.transition_duration)
        
        # 添加蒙版
        if info.mask and info.mask in MASK_MAP:
            segment.add_mask(MASK_MAP[info.mask])
        
        # 添加到轨道
        self.script.add_segment(segment, track_name)
        
        # 记录片段
        segment_id = segment.segment_id
        self._segment_map[segment_id] = segment
        
        return segment_id
    
    def add_image(self, info: ImageInfo, track_name: Optional[str] = None) -> str:
        """添加图片片段（图片也是 VideoSegment）"""
        video_info = VideoInfo(
            path=info.path,
            start=info.start,
            duration=info.duration,
            width=info.width,
            height=info.height,
            in_animation=info.in_animation,
            out_animation=info.out_animation,
            transition=info.transition,
            transition_duration=info.transition_duration,
        )
        return self.add_video(video_info, track_name)
    
    def add_audio(self, info: AudioInfo, track_name: Optional[str] = None) -> str:
        """添加音频片段"""
        if self.script is None:
            raise ValueError("没有打开的草稿")
        
        track_name = self._ensure_track(TrackType.audio, track_name)
        
        # 创建素材
        material = AudioMaterial(info.path)
        
        # 创建片段
        target_range = Timerange(info.start, info.duration)
        segment = AudioSegment(
            material, target_range,
            speed=info.speed if info.speed != 1.0 else None,
            volume=info.volume,
        )
        
        # 添加淡入淡出
        if info.fade_in > 0 or info.fade_out > 0:
            segment.add_fade(info.fade_in, info.fade_out)
        
        # 添加到轨道
        self.script.add_segment(segment, track_name)
        
        segment_id = segment.segment_id
        self._segment_map[segment_id] = segment
        
        return segment_id
    
    def add_text(self, info: TextInfo, track_name: Optional[str] = None) -> str:
        """添加文本片段"""
        if self.script is None:
            raise ValueError("没有打开的草稿")
        
        track_name = self._ensure_track(TrackType.text, track_name)
        
        # 创建样式
        style = TextStyle(
            size=info.size,
            color=info.color,
            alpha=info.alpha,
            align=info.align,
        )
        
        # 创建位置设置
        clip_settings = ClipSettings(
            transform_x=info.position_x,
            transform_y=info.position_y,
        )
        
        # 创建描边
        border = None
        if info.border_color:
            border = TextBorder(color=info.border_color, width=info.border_width)
        
        # 创建阴影
        shadow = None
        if info.shadow:
            shadow = TextShadow(color=info.shadow_color)
        
        # 创建片段
        target_range = Timerange(info.start, info.duration)
        segment = TextSegment(
            info.text, target_range,
            style=style,
            clip_settings=clip_settings,
            border=border,
            shadow=shadow,
        )
        
        # 添加动画
        if info.in_animation and info.in_animation in TEXT_INTRO_MAP:
            segment.add_animation(TEXT_INTRO_MAP[info.in_animation])
        if info.out_animation and info.out_animation in TEXT_OUTRO_MAP:
            segment.add_animation(TEXT_OUTRO_MAP[info.out_animation])
        if info.loop_animation and info.loop_animation in TEXT_LOOP_MAP:
            segment.add_animation(TEXT_LOOP_MAP[info.loop_animation])
        
        # 添加到轨道
        self.script.add_segment(segment, track_name)
        
        segment_id = segment.segment_id
        self._segment_map[segment_id] = segment
        
        return segment_id
    
    def add_effect(self, info: EffectInfo, track_name: Optional[str] = None) -> bool:
        """添加特效到独立轨道"""
        if self.script is None:
            raise ValueError("没有打开的草稿")
        
        track_name = self._ensure_track(TrackType.effect, track_name)
        
        # 查找特效类型
        try:
            effect_type = VideoSceneEffectType.from_name(info.name)
        except (KeyError, ValueError):
            return False
        
        target_range = Timerange(info.start, info.duration)
        self.script.add_effect(effect_type, target_range, track_name, params=info.params)
        
        return True
    
    def add_filter(self, info: FilterInfo, track_name: Optional[str] = None) -> bool:
        """添加滤镜到独立轨道"""
        if self.script is None:
            raise ValueError("没有打开的草稿")
        
        track_name = self._ensure_track(TrackType.filter, track_name)
        
        # 查找滤镜类型
        try:
            filter_type = FilterType.from_name(info.name)
        except (KeyError, ValueError):
            return False
        
        target_range = Timerange(info.start, info.duration)
        self.script.add_filter(filter_type, target_range, track_name, intensity=info.intensity)
        
        return True
    
    def add_keyframe(self, segment_id: str, keyframe: KeyframeInfo) -> bool:
        """为片段添加关键帧"""
        if segment_id not in self._segment_map:
            return False
        
        segment = self._segment_map[segment_id]
        
        if keyframe.property not in KEYFRAME_PROPERTY_MAP:
            return False
        
        prop = KEYFRAME_PROPERTY_MAP[keyframe.property]
        segment.add_keyframe(prop, keyframe.time_offset, keyframe.value)
        
        return True
    
    def import_srt(self, srt_path: str, track_name: str, time_offset: int = 0) -> bool:
        """导入 SRT 字幕文件"""
        if self.script is None:
            raise ValueError("没有打开的草稿")
        
        self.script.import_srt(srt_path, track_name, time_offset=time_offset)
        return True
    
    def get_duration(self) -> int:
        """获取草稿总时长"""
        if self.script is None:
            return 0
        return self.script.duration
    
    def list_tracks(self) -> List[Dict[str, Any]]:
        """列出所有轨道"""
        if self.script is None:
            return []
        
        tracks = []
        for name, track in self.script.tracks.items():
            tracks.append({
                "name": name,
                "type": track.track_type.name,
                "segment_count": len(track.segments),
            })
        return tracks
    
    def list_drafts(self) -> List[str]:
        """列出所有草稿"""
        return self.draft_folder.list_drafts()
    
    def delete_draft(self, name: str) -> bool:
        """删除草稿"""
        try:
            self.draft_folder.remove(name)
            return True
        except:
            return False


# ============================================================================
# 工厂函数
# ============================================================================

def create_draft_service(draft_folder_path: str) -> PyJianYingDraftService:
    """创建草稿服务实例"""
    return PyJianYingDraftService(draft_folder_path)
