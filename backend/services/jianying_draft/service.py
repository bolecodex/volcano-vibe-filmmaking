# -*- coding: utf-8 -*-
"""
🎬 剪映草稿服务

基于 pyJianYingDraft 封装的草稿操作服务
提供统一的接口供 Agent 和 API 调用

[WARN]️ 注意：pyJianYingDraft 主要用于生成新草稿，模板模式下支持的修改功能有限：
- replace_material_by_name: 根据素材名称替换素材
- replace_material_by_seg: 根据片段替换素材（可调整时间范围）
- replace_text: 替换文本内容（保留格式）
"""

import os
import shutil
import uuid
from typing import Optional, List, Dict, Any


# ============================================================================
# 常量定义
# ============================================================================

# 剪映草稿路径占位符（用于相对路径）
DRAFT_PATH_PLACEHOLDER = "##_draftpath_placeholder_0E685133-18CE-45ED-8CB8-2904A212EC80_##"

# 媒体子目录
MEDIA_DIR = "media"
IMAGE_DIR = "images"
VIDEO_DIR = "videos"
AUDIO_DIR = "audios"

# 从 backend.pyJianYingDraft 导入（本地源码）
from backend.pyJianYingDraft import (
    DraftFolder,
    ScriptFile,
    TrackType,
    VideoMaterial,
    AudioMaterial,
    VideoSegment,
    AudioSegment,
    TextSegment,
    Timerange,
    SEC,
    ClipSettings,
    TextStyle,
    TextBorder,
    TextShadow,
    IntroType,
    OutroType,
    TextIntro,
    TextOutro,
    TextLoopAnim,
    TransitionType,
    FilterType,
    MaskType,
    VideoSceneEffectType,
    KeyframeProperty,
    ShrinkMode,
    ExtendMode,
)

from .models import (
    ImageInfo,
    VideoInfo,
    AudioInfo,
    TextInfo,
    EffectInfo,
    FilterInfo,
    KeyframeInfo,
)


# ============================================================================
# 动画/转场/特效映射
# ============================================================================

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

OUTRO_ANIMATION_MAP = {
    "渐隐": OutroType.渐隐,
    "向右滑出": OutroType.向右滑动,
    "向左滑出": OutroType.向左滑动,
    "向上滑出": OutroType.向上滑动,
    "向下滑出": OutroType.向下滑动,
}

TEXT_INTRO_MAP = {
    "渐显": TextIntro.渐显,
    "打字机": TextIntro.打字机IV,
    "复古打字机": TextIntro.复古打字机,
    "弹跳": TextIntro.弹入,
}

TEXT_OUTRO_MAP = {
    "渐隐": TextOutro.渐隐,
    "弹簧": TextOutro.弹簧,
    "故障闪动": TextOutro.故障闪动,
    "弹出": TextOutro.弹出,
}

TEXT_LOOP_MAP = {
    "色差故障": TextLoopAnim.色差故障,
    "抖动": TextLoopAnim.悸动,
    "颤抖": TextLoopAnim.颤抖,
}

TRANSITION_MAP = {
    "叠化": TransitionType.叠化,
    "闪白": TransitionType.闪白,
    "闪黑": TransitionType.闪黑,
    "信号故障": TransitionType.信号故障,
    "模糊": TransitionType.模糊,
    "横移模糊": TransitionType.横移模糊,
}

MASK_MAP = {
    "圆形": MaskType.圆形,
    "矩形": MaskType.矩形,
    "爱心": MaskType.爱心,
    "星形": MaskType.星形,
    "线性": MaskType.线性,
    "镜面": MaskType.镜面,
}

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
# 草稿服务实现
# ============================================================================


class JianyingDraftService:
    """
    剪映草稿服务

    基于 pyJianYingDraft 实现，支持两种模式：
    1. 创建模式：create_draft() 后添加素材
    2. 模板模式：load_draft() 后替换素材/文本
    """

    def __init__(self, draft_folder_path: str):
        self.draft_folder_path = draft_folder_path
        self.draft_folder = DraftFolder(draft_folder_path)
        self.script: Optional[ScriptFile] = None
        self.current_draft_name: Optional[str] = None
        self._is_template_mode = False

        # 轨道计数器
        self._track_counters = {
            TrackType.video: 0,
            TrackType.audio: 0,
            TrackType.text: 0,
            TrackType.effect: 0,
            TrackType.filter: 0,
        }

        # 片段ID映射（仅创建模式有效）
        self._segment_map: Dict[str, Any] = {}

    # ========================================================================
    # 媒体文件管理
    # ========================================================================

    def _get_current_draft_path(self) -> str:
        """获取当前草稿目录路径"""
        if self.current_draft_name is None:
            raise ValueError("没有打开的草稿")
        return os.path.join(self.draft_folder_path, self.current_draft_name)

    def _copy_media_to_draft(
        self,
        source_path: str,
        media_type: str = "video",
    ) -> str:
        """
        将媒体文件拷贝到草稿目录，并返回占位符路径
        
        Args:
            source_path: 源文件路径
            media_type: 媒体类型 ("video", "image", "audio")
            
        Returns:
            占位符路径格式: {PLACEHOLDER}/media/{type}/{filename}
        """
        if self.current_draft_name is None:
            raise ValueError("没有打开的草稿，请先创建或加载草稿")
        
        # 检查源文件是否存在
        if not os.path.exists(source_path):
            raise FileNotFoundError(f"源文件不存在: {source_path}")
        
        # 确定媒体子目录
        if media_type == "image":
            subdir = IMAGE_DIR
        elif media_type == "audio":
            subdir = AUDIO_DIR
        else:
            subdir = VIDEO_DIR
        
        # 构建目标目录
        draft_path = self._get_current_draft_path()
        media_dir = os.path.join(draft_path, MEDIA_DIR, subdir)
        os.makedirs(media_dir, exist_ok=True)
        
        # 生成唯一文件名（避免冲突）
        original_name = os.path.basename(source_path)
        name, ext = os.path.splitext(original_name)
        unique_name = f"{uuid.uuid4().hex[:8]}_{name}{ext}"
        
        # 拷贝文件
        target_path = os.path.join(media_dir, unique_name)
        shutil.copy2(source_path, target_path)
        
        # 构建占位符路径
        placeholder_path = f"{DRAFT_PATH_PLACEHOLDER}/{MEDIA_DIR}/{subdir}/{unique_name}"
        
        return placeholder_path

    def _is_placeholder_path(self, path: str) -> bool:
        """检查路径是否已经是占位符路径"""
        return path.startswith(DRAFT_PATH_PLACEHOLDER)

    # ========================================================================
    # 草稿管理
    # ========================================================================

    def create_draft(
        self, name: str, width: int = 1920, height: int = 1080, fps: int = 30
    ) -> str:
        """创建新草稿"""
        self.script = self.draft_folder.create_draft(
            name, width, height, fps, allow_replace=True
        )
        self.current_draft_name = name
        self._is_template_mode = False
        self._track_counters = {k: 0 for k in self._track_counters}
        self._segment_map = {}
        return name

    def load_draft(self, draft_name: str) -> bool:
        """加载现有草稿作为模板（模板模式）"""
        try:
            self.script = self.draft_folder.duplicate_as_template(
                draft_name, draft_name
            )
            self.current_draft_name = draft_name
            self._is_template_mode = True
            return True
        except FileNotFoundError:
            return False

    def save_draft(self) -> str:
        """保存草稿"""
        if self.script is None:
            raise ValueError("没有打开的草稿")
        self.script.save()
        return self.script.save_path or ""

    def list_drafts(self) -> List[str]:
        """列出所有草稿"""
        return self.draft_folder.list_drafts()

    def get_duration(self) -> int:
        """获取草稿总时长（微秒）"""
        if self.script is None:
            return 0
        return self.script.duration

    def list_tracks(self) -> List[Dict[str, Any]]:
        """列出所有轨道"""
        if self.script is None:
            return []

        tracks = []
        for name, track in self.script.tracks.items():
            tracks.append(
                {
                    "name": name,
                    "type": track.track_type.name,
                    "segment_count": len(track.segments),
                }
            )
        return tracks

    # ========================================================================
    # 创建模式：添加素材
    # ========================================================================

    def _ensure_track(
        self, track_type: TrackType, track_name: Optional[str] = None
    ) -> str:
        """确保轨道存在"""
        if self.script is None:
            raise ValueError("没有打开的草稿")

        if track_name is None:
            self._track_counters[track_type] += 1
            track_name = f"{track_type.name}_{self._track_counters[track_type]}"

        if track_name not in self.script.tracks:
            self.script.add_track(track_type, track_name)

        return track_name

    def create_track(
        self, track_name: str, track_type: str = "video"
    ) -> str:
        """
        创建空轨道
        
        Args:
            track_name: 轨道名称
            track_type: 轨道类型 ("video", "audio", "text", "effect", "filter")
            
        Returns:
            轨道名称
        """
        if self.script is None:
            raise ValueError("没有打开的草稿")
        
        type_map = {
            "video": TrackType.video,
            "audio": TrackType.audio,
            "text": TrackType.text,
            "effect": TrackType.effect,
            "filter": TrackType.filter,
        }
        
        tt = type_map.get(track_type, TrackType.video)
        
        if track_name not in self.script.tracks:
            self.script.add_track(tt, track_name)
        
        return track_name

    def add_video(
        self,
        info: VideoInfo,
        track_name: Optional[str] = None,
        copy_media: bool = True,
    ) -> str:
        """
        添加视频片段
        
        Args:
            info: 视频信息
            track_name: 轨道名称
            copy_media: 是否拷贝媒体到草稿目录（默认 True）
        """
        if self.script is None:
            raise ValueError("没有打开的草稿")

        track_name = self._ensure_track(TrackType.video, track_name)

        # 使用原始路径创建 Material（需要读取媒体信息）
        material = VideoMaterial(info.path)
        
        # 拷贝媒体文件到草稿目录，并修改 material 的路径为占位符
        if copy_media and not self._is_placeholder_path(info.path):
            placeholder_path = self._copy_media_to_draft(info.path, media_type="video")
            material.path = placeholder_path
        
        target_range = Timerange(info.start, info.duration)
        source_range = (
            Timerange(info.source_start, info.source_duration)
            if info.source_duration
            else None
        )

        segment = VideoSegment(
            material,
            target_range,
            source_timerange=source_range,
            speed=info.speed if info.speed != 1.0 else None,
            volume=info.volume,
            clip_settings=ClipSettings(),
        )

        # 添加动画
        if info.in_animation and info.in_animation in INTRO_ANIMATION_MAP:
            segment.add_animation(INTRO_ANIMATION_MAP[info.in_animation])
        if info.out_animation and info.out_animation in OUTRO_ANIMATION_MAP:
            segment.add_animation(OUTRO_ANIMATION_MAP[info.out_animation])

        # 添加转场
        if info.transition and info.transition in TRANSITION_MAP:
            segment.add_transition(
                TRANSITION_MAP[info.transition], duration=info.transition_duration
            )

        # 添加蒙版
        if info.mask and info.mask in MASK_MAP:
            segment.add_mask(MASK_MAP[info.mask])

        self.script.add_segment(segment, track_name)
        self._segment_map[segment.segment_id] = segment

        return segment.segment_id

    def add_image(
        self,
        info: ImageInfo,
        track_name: Optional[str] = None,
        copy_media: bool = True,
    ) -> str:
        """
        添加图片片段
        
        Args:
            info: 图片信息
            track_name: 轨道名称
            copy_media: 是否拷贝媒体到草稿目录（默认 True）
        """
        if self.script is None:
            raise ValueError("没有打开的草稿")

        track_name = self._ensure_track(TrackType.video, track_name)

        # 使用原始路径创建 Material
        material = VideoMaterial(info.path)
        
        # 拷贝媒体文件到草稿目录，并修改 material 的路径为占位符
        if copy_media and not self._is_placeholder_path(info.path):
            placeholder_path = self._copy_media_to_draft(info.path, media_type="image")
            material.path = placeholder_path

        target_range = Timerange(info.start, info.duration)
        
        segment = VideoSegment(
            material,
            target_range,
            clip_settings=ClipSettings(),
        )

        # 添加动画
        if info.in_animation and info.in_animation in INTRO_ANIMATION_MAP:
            segment.add_animation(INTRO_ANIMATION_MAP[info.in_animation])
        if info.out_animation and info.out_animation in OUTRO_ANIMATION_MAP:
            segment.add_animation(OUTRO_ANIMATION_MAP[info.out_animation])

        # 添加转场
        if info.transition and info.transition in TRANSITION_MAP:
            segment.add_transition(
                TRANSITION_MAP[info.transition], duration=info.transition_duration
            )

        self.script.add_segment(segment, track_name)
        self._segment_map[segment.segment_id] = segment

        return segment.segment_id

    def add_audio(
        self,
        info: AudioInfo,
        track_name: Optional[str] = None,
        copy_media: bool = True,
    ) -> str:
        """
        添加音频片段
        
        Args:
            info: 音频信息
            track_name: 轨道名称
            copy_media: 是否拷贝媒体到草稿目录（默认 True）
        """
        if self.script is None:
            raise ValueError("没有打开的草稿")

        track_name = self._ensure_track(TrackType.audio, track_name)

        # 使用原始路径创建 Material
        material = AudioMaterial(info.path)
        
        # 拷贝媒体文件到草稿目录，并修改 material 的路径为占位符
        if copy_media and not self._is_placeholder_path(info.path):
            placeholder_path = self._copy_media_to_draft(info.path, media_type="audio")
            material.path = placeholder_path

        target_range = Timerange(info.start, info.duration)

        segment = AudioSegment(
            material,
            target_range,
            speed=info.speed if info.speed != 1.0 else None,
            volume=info.volume,
        )

        if info.fade_in > 0 or info.fade_out > 0:
            segment.add_fade(info.fade_in, info.fade_out)

        self.script.add_segment(segment, track_name)
        self._segment_map[segment.segment_id] = segment

        return segment.segment_id

    def add_text(self, info: TextInfo, track_name: Optional[str] = None) -> str:
        """添加文本片段"""
        if self.script is None:
            raise ValueError("没有打开的草稿")

        track_name = self._ensure_track(TrackType.text, track_name)

        style = TextStyle(
            size=info.size,
            color=info.color,
            alpha=info.alpha,
            align=info.align,
        )

        clip_settings = ClipSettings(
            transform_x=info.position_x,
            transform_y=info.position_y,
        )

        border = (
            TextBorder(color=info.border_color, width=info.border_width)
            if info.border_color
            else None
        )
        shadow = TextShadow(color=info.shadow_color) if info.shadow else None

        target_range = Timerange(info.start, info.duration)
        segment = TextSegment(
            info.text,
            target_range,
            style=style,
            clip_settings=clip_settings,
            border=border,
            shadow=shadow,
        )

        # 添加动画（传入时长参数）
        if info.in_animation and info.in_animation in TEXT_INTRO_MAP:
            segment.add_animation(TEXT_INTRO_MAP[info.in_animation], duration=info.in_animation_duration)
        if info.out_animation and info.out_animation in TEXT_OUTRO_MAP:
            segment.add_animation(TEXT_OUTRO_MAP[info.out_animation], duration=info.out_animation_duration)

        self.script.add_segment(segment, track_name)
        self._segment_map[segment.segment_id] = segment

        return segment.segment_id

    def add_effect(self, info: EffectInfo, track_name: Optional[str] = None) -> bool:
        """添加特效"""
        if self.script is None:
            raise ValueError("没有打开的草稿")

        track_name = self._ensure_track(TrackType.effect, track_name)

        try:
            effect_type = VideoSceneEffectType.from_name(info.name)
        except (KeyError, ValueError):
            return False

        target_range = Timerange(info.start, info.duration)
        self.script.add_effect(
            effect_type, target_range, track_name, params=info.params
        )
        return True

    def add_filter(self, info: FilterInfo, track_name: Optional[str] = None) -> bool:
        """添加滤镜"""
        if self.script is None:
            raise ValueError("没有打开的草稿")

        track_name = self._ensure_track(TrackType.filter, track_name)

        try:
            filter_type = FilterType.from_name(info.name)
        except (KeyError, ValueError):
            return False

        target_range = Timerange(info.start, info.duration)
        self.script.add_filter(
            filter_type, target_range, track_name, intensity=info.intensity
        )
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

    # ========================================================================
    # 模板模式：替换素材和文本
    # ========================================================================

    def replace_material_by_name(
        self, material_name: str, new_path: str, is_video: bool = True
    ) -> bool:
        """根据素材名称替换素材"""
        if self.script is None:
            raise ValueError("没有打开的草稿")

        try:
            if is_video:
                new_material = VideoMaterial(new_path)
            else:
                new_material = AudioMaterial(new_path)

            self.script.replace_material_by_name(material_name, new_material)
            return True
        except Exception:
            return False

    def replace_material_by_segment(
        self,
        track_type: str,
        track_index: int,
        segment_index: int,
        new_path: str,
        source_start_sec: Optional[float] = None,
        source_duration_sec: Optional[float] = None,
    ) -> bool:
        """根据片段位置替换素材"""
        if self.script is None:
            raise ValueError("没有打开的草稿")

        try:
            if track_type == "video":
                tt = TrackType.video
                new_material = VideoMaterial(new_path)
            elif track_type == "audio":
                tt = TrackType.audio
                new_material = AudioMaterial(new_path)
            else:
                return False

            track = self.script.get_imported_track(tt, index=track_index)

            source_timerange = None
            if source_start_sec is not None or source_duration_sec is not None:
                start = int((source_start_sec or 0) * SEC)
                duration = int((source_duration_sec or 0) * SEC) if source_duration_sec else None
                if duration:
                    source_timerange = Timerange(start, duration)

            self.script.replace_material_by_seg(
                track,
                segment_index,
                new_material,
                source_timerange=source_timerange,
                handle_shrink=ShrinkMode.cut_tail,
                handle_extend=[ExtendMode.push_tail],
            )
            return True
        except Exception:
            return False

    def replace_text(
        self, track_index: int, segment_index: int, new_text: str
    ) -> bool:
        """替换文本片段的内容（保留所有格式）"""
        if self.script is None:
            raise ValueError("没有打开的草稿")

        try:
            track = self.script.get_imported_track(TrackType.text, index=track_index)
            self.script.replace_text(track, segment_index, new_text)
            return True
        except Exception:
            return False

    # ========================================================================
    # 读取草稿内容
    # ========================================================================

    def get_draft_content(self) -> Dict[str, Any]:
        """获取当前草稿的详细内容"""
        if self.script is None:
            return {"error": "没有打开的草稿"}

        result = {
            "draft_name": self.current_draft_name,
            "duration_sec": self.script.duration / SEC,
            "is_template_mode": self._is_template_mode,
            "tracks": [],
            "segments": {"video": [], "audio": [], "text": []},
        }

        for track_name, track in self.script.tracks.items():
            track_info = {
                "name": track_name,
                "type": track.track_type.name,
                "segments": [],
            }

            for i, segment in enumerate(track.segments):
                seg_info = {
                    "index": i,
                    "segment_id": getattr(segment, "segment_id", None),
                    "start_sec": segment.target_timerange.start / SEC,
                    "duration_sec": segment.target_timerange.duration / SEC,
                }

                if isinstance(segment, TextSegment):
                    seg_info["type"] = "text"
                    seg_info["text"] = getattr(segment, "text", "")
                    result["segments"]["text"].append(seg_info)
                elif isinstance(segment, AudioSegment):
                    seg_info["type"] = "audio"
                    seg_info["path"] = (
                        segment.material.path if hasattr(segment, "material") else None
                    )
                    result["segments"]["audio"].append(seg_info)
                elif isinstance(segment, VideoSegment):
                    seg_info["type"] = "video"
                    seg_info["path"] = (
                        segment.material.path if hasattr(segment, "material") else None
                    )
                    result["segments"]["video"].append(seg_info)

                track_info["segments"].append(seg_info)

            result["tracks"].append(track_info)

        return result

    def read_draft_json(self, draft_name: str) -> Dict[str, Any]:
        """直接读取草稿的 JSON 文件内容"""
        import json

        draft_path = os.path.join(
            self.draft_folder_path, draft_name, "draft_content.json"
        )

        if not os.path.exists(draft_path):
            return {"error": f"草稿文件不存在: {draft_path}"}

        try:
            with open(draft_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            result = {
                "draft_name": draft_name,
                "texts": [],
                "videos": [],
                "audios": [],
                "tracks": [],
            }

            materials = data.get("materials", {})

            for text_item in materials.get("texts", []):
                content = text_item.get("content", "")
                text_content = content
                if isinstance(content, str):
                    try:
                        content_data = json.loads(content)
                        text_content = content_data.get("text", content[:100])
                    except json.JSONDecodeError:
                        text_content = content[:100]
                result["texts"].append(
                    {"id": text_item.get("id", ""), "text": text_content}
                )

            for video_item in materials.get("videos", []):
                result["videos"].append(
                    {
                        "id": video_item.get("id", ""),
                        "name": os.path.basename(video_item.get("path", "")),
                        "path": video_item.get("path", ""),
                        "duration_sec": video_item.get("duration", 0) / SEC,
                    }
                )

            for audio_item in materials.get("audios", []):
                result["audios"].append(
                    {
                        "id": audio_item.get("id", ""),
                        "name": os.path.basename(audio_item.get("path", "")),
                        "path": audio_item.get("path", ""),
                        "duration_sec": audio_item.get("duration", 0) / SEC,
                    }
                )

            for i, track in enumerate(data.get("tracks", [])):
                track_info = {
                    "index": i,
                    "type": track.get("type", ""),
                    "segment_count": len(track.get("segments", [])),
                }
                result["tracks"].append(track_info)

            return result

        except Exception as e:
            return {"error": str(e)}


# ============================================================================
# 全局实例管理
# ============================================================================

_jianying_draft_service: Optional[JianyingDraftService] = None


def get_jianying_draft_service() -> JianyingDraftService:
    """获取剪映草稿服务全局实例"""
    global _jianying_draft_service
    if _jianying_draft_service is None:
        draft_folder = os.environ.get(
            "JIANYING_DRAFT_FOLDER",
            os.path.expanduser("~/Movies/JianyingPro Drafts"),
        )
        _jianying_draft_service = JianyingDraftService(draft_folder)
    return _jianying_draft_service


def set_jianying_draft_folder(folder_path: str):
    """设置剪映草稿文件夹路径"""
    global _jianying_draft_service
    _jianying_draft_service = JianyingDraftService(folder_path)


def create_jianying_draft_service(draft_folder_path: str) -> JianyingDraftService:
    """创建剪映草稿服务实例"""
    return JianyingDraftService(draft_folder_path)
