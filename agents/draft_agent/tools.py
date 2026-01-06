# -*- coding: utf-8 -*-
"""
🔧 剪映草稿工具

基于 pyJianYingDraft 的 Agent 工具定义
"""

import os
import json
from typing import Optional, List, Dict, Any

from langchain_core.tools import tool

from .draft_service import (
    PyJianYingDraftService,
    create_draft_service,
    ImageInfo,
    VideoInfo,
    AudioInfo,
    TextInfo,
    EffectInfo,
    FilterInfo,
    KeyframeInfo,
    SEC,
)


# ============================================================================
# 全局服务实例
# ============================================================================

_draft_service: Optional[PyJianYingDraftService] = None


def get_draft_service() -> PyJianYingDraftService:
    """获取草稿服务实例"""
    global _draft_service
    if _draft_service is None:
        # 默认草稿文件夹路径，可通过环境变量配置
        draft_folder = os.environ.get(
            "JIANYING_DRAFT_FOLDER",
            os.path.expanduser("~/Movies/JianyingPro Drafts"),
        )
        _draft_service = create_draft_service(draft_folder)
    return _draft_service


def set_draft_folder(folder_path: str):
    """设置草稿文件夹路径"""
    global _draft_service
    _draft_service = create_draft_service(folder_path)


# ============================================================================
# 草稿管理工具
# ============================================================================


@tool
def create_draft(
    name: str, width: int = 1920, height: int = 1080, fps: int = 30
) -> str:
    """
    创建新的剪映草稿

    Args:
        name: 草稿名称
        width: 画布宽度（像素），默认 1920
        height: 画布高度（像素），默认 1080（横屏），竖屏用 1920
        fps: 帧率，默认 30

    Returns:
        创建结果，包含草稿名称

    Examples:
        - 创建横屏草稿: create_draft("我的视频", 1920, 1080)
        - 创建竖屏草稿: create_draft("短视频", 1080, 1920)
    """
    service = get_draft_service()
    draft_name = service.create_draft(name, width, height, fps)
    return json.dumps(
        {
            "success": True,
            "draft_name": draft_name,
            "width": width,
            "height": height,
            "fps": fps,
            "message": f"草稿 '{draft_name}' 创建成功",
        },
        ensure_ascii=False,
    )


@tool
def save_draft() -> str:
    """
    保存当前草稿

    Returns:
        保存结果，包含保存路径
    """
    service = get_draft_service()
    try:
        path = service.save_draft()
        return json.dumps(
            {"success": True, "path": path, "message": "草稿保存成功"},
            ensure_ascii=False,
        )
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


@tool
def load_draft(name: str) -> str:
    """
    加载现有草稿（作为模板编辑）

    Args:
        name: 草稿名称

    Returns:
        加载结果
    """
    service = get_draft_service()
    success = service.load_draft(name)
    if success:
        return json.dumps(
            {
                "success": True,
                "draft_name": name,
                "message": f"草稿 '{name}' 加载成功",
            },
            ensure_ascii=False,
        )
    else:
        return json.dumps(
            {"success": False, "error": f"草稿 '{name}' 不存在"}, ensure_ascii=False
        )


@tool
def list_drafts() -> str:
    """
    列出所有草稿

    Returns:
        草稿列表
    """
    service = get_draft_service()
    drafts = service.list_drafts()
    return json.dumps(
        {"success": True, "drafts": drafts, "count": len(drafts)}, ensure_ascii=False
    )


@tool
def get_draft_info() -> str:
    """
    获取当前草稿信息

    Returns:
        草稿信息，包含时长、轨道等
    """
    service = get_draft_service()
    duration = service.get_duration()
    tracks = service.list_tracks()
    return json.dumps(
        {
            "success": True,
            "duration_us": duration,
            "duration_sec": duration / SEC,
            "tracks": tracks,
        },
        ensure_ascii=False,
    )


# ============================================================================
# 视频/图片工具
# ============================================================================


@tool
def add_video(
    path: str,
    start_sec: float = 0,
    duration_sec: float = 5,
    volume: float = 1.0,
    speed: float = 1.0,
    in_animation: Optional[str] = None,
    out_animation: Optional[str] = None,
    transition: Optional[str] = None,
    mask: Optional[str] = None,
    track_name: Optional[str] = None,
) -> str:
    """
    添加视频到草稿

    Args:
        path: 视频文件路径
        start_sec: 在时间轴上的开始时间（秒），默认 0
        duration_sec: 持续时长（秒），默认 5
        volume: 音量 0-1，默认 1.0
        speed: 播放速度，默认 1.0（正常速度）
        in_animation: 入场动画（渐显/向右滑动/向左滑动/向上滑动/向下滑动/斜切/放大/缩小）
        out_animation: 出场动画（渐隐/向右滑出/向左滑出/向上滑出/向下滑出）
        transition: 转场效果（叠化/闪白/闪黑/信号故障/运动模糊）
        mask: 蒙版形状（圆形/矩形/爱心/星形/线性/镜面）
        track_name: 轨道名称，不指定则自动创建

    Returns:
        添加结果，包含片段ID
    """
    service = get_draft_service()

    info = VideoInfo(
        path=path,
        start=int(start_sec * SEC),
        duration=int(duration_sec * SEC),
        volume=volume,
        speed=speed,
        in_animation=in_animation,
        out_animation=out_animation,
        transition=transition,
        mask=mask,
    )

    try:
        segment_id = service.add_video(info, track_name)
        return json.dumps(
            {
                "success": True,
                "segment_id": segment_id,
                "message": f"视频添加成功，时间: {start_sec}s - {start_sec + duration_sec}s",
            },
            ensure_ascii=False,
        )
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


@tool
def add_image(
    path: str,
    start_sec: float = 0,
    duration_sec: float = 3,
    in_animation: Optional[str] = None,
    out_animation: Optional[str] = None,
    transition: Optional[str] = None,
    track_name: Optional[str] = None,
) -> str:
    """
    添加图片到草稿

    Args:
        path: 图片文件路径
        start_sec: 在时间轴上的开始时间（秒），默认 0
        duration_sec: 持续时长（秒），默认 3
        in_animation: 入场动画（渐显/向右滑动/向左滑动/向上滑动/向下滑动/斜切/放大/缩小）
        out_animation: 出场动画（渐隐/向右滑出/向左滑出/向上滑出/向下滑出）
        transition: 转场效果（叠化/闪白/闪黑/信号故障/运动模糊）
        track_name: 轨道名称，不指定则自动创建

    Returns:
        添加结果，包含片段ID
    """
    service = get_draft_service()

    info = ImageInfo(
        path=path,
        start=int(start_sec * SEC),
        duration=int(duration_sec * SEC),
        in_animation=in_animation,
        out_animation=out_animation,
        transition=transition,
    )

    try:
        segment_id = service.add_image(info, track_name)
        return json.dumps(
            {
                "success": True,
                "segment_id": segment_id,
                "message": f"图片添加成功，时间: {start_sec}s - {start_sec + duration_sec}s",
            },
            ensure_ascii=False,
        )
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


@tool
def add_images_batch(
    paths: List[str],
    duration_per_image_sec: float = 3,
    start_sec: float = 0,
    in_animation: Optional[str] = None,
    out_animation: Optional[str] = None,
    transition: Optional[str] = None,
    track_name: Optional[str] = None,
) -> str:
    """
    批量添加图片到草稿（自动排列时间轴）

    Args:
        paths: 图片文件路径列表
        duration_per_image_sec: 每张图片持续时长（秒），默认 3
        start_sec: 第一张图片的开始时间（秒），默认 0
        in_animation: 入场动画
        out_animation: 出场动画
        transition: 转场效果
        track_name: 轨道名称

    Returns:
        添加结果
    """
    service = get_draft_service()

    results = []
    current_start = start_sec

    for i, path in enumerate(paths):
        info = ImageInfo(
            path=path,
            start=int(current_start * SEC),
            duration=int(duration_per_image_sec * SEC),
            in_animation=in_animation,
            out_animation=out_animation,
            transition=transition if i > 0 else None,  # 第一张不加转场
        )

        try:
            segment_id = service.add_image(info, track_name)
            results.append(
                {
                    "index": i,
                    "path": path,
                    "segment_id": segment_id,
                    "start": current_start,
                    "end": current_start + duration_per_image_sec,
                }
            )
        except Exception as e:
            results.append(
                {
                    "index": i,
                    "path": path,
                    "error": str(e),
                }
            )

        current_start += duration_per_image_sec

    return json.dumps(
        {
            "success": True,
            "total": len(paths),
            "results": results,
            "total_duration_sec": current_start - start_sec,
        },
        ensure_ascii=False,
    )


# ============================================================================
# 音频工具
# ============================================================================


@tool
def add_audio(
    path: str,
    start_sec: float = 0,
    duration_sec: float = 10,
    volume: float = 1.0,
    fade_in_sec: float = 0,
    fade_out_sec: float = 0,
    track_name: Optional[str] = None,
) -> str:
    """
    添加音频到草稿

    Args:
        path: 音频文件路径
        start_sec: 在时间轴上的开始时间（秒），默认 0
        duration_sec: 持续时长（秒），默认 10
        volume: 音量 0-1，默认 1.0
        fade_in_sec: 淡入时长（秒），默认 0
        fade_out_sec: 淡出时长（秒），默认 0
        track_name: 轨道名称，不指定则自动创建

    Returns:
        添加结果，包含片段ID
    """
    service = get_draft_service()

    info = AudioInfo(
        path=path,
        start=int(start_sec * SEC),
        duration=int(duration_sec * SEC),
        volume=volume,
        fade_in=int(fade_in_sec * SEC),
        fade_out=int(fade_out_sec * SEC),
    )

    try:
        segment_id = service.add_audio(info, track_name)
        return json.dumps(
            {
                "success": True,
                "segment_id": segment_id,
                "message": f"音频添加成功，时间: {start_sec}s - {start_sec + duration_sec}s",
            },
            ensure_ascii=False,
        )
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


# ============================================================================
# 文本/字幕工具
# ============================================================================


@tool
def add_text(
    text: str,
    start_sec: float = 0,
    duration_sec: float = 3,
    font_size: float = 8.0,
    color: str = "#ffffff",
    position_y: float = -0.8,
    align: int = 1,
    in_animation: Optional[str] = None,
    out_animation: Optional[str] = None,
    border_color: Optional[str] = None,
    shadow: bool = False,
    track_name: Optional[str] = None,
) -> str:
    """
    添加文本/字幕到草稿

    Args:
        text: 文本内容
        start_sec: 在时间轴上的开始时间（秒），默认 0
        duration_sec: 持续时长（秒），默认 3
        font_size: 字体大小，默认 8.0
        color: 文字颜色（十六进制），默认 #ffffff（白色）
        position_y: 垂直位置 -1到1，默认 -0.8（屏幕下方）
        align: 对齐方式 0左/1中/2右，默认 1（居中）
        in_animation: 入场动画（渐显/打字机/复古打字机/弹跳）
        out_animation: 出场动画（渐隐/弹簧/故障闪动）
        border_color: 描边颜色（十六进制），不设置则无描边
        shadow: 是否添加阴影，默认 False
        track_name: 轨道名称，不指定则自动创建

    Returns:
        添加结果，包含片段ID
    """
    service = get_draft_service()

    # 解析颜色
    def hex_to_rgb(hex_color: str) -> tuple:
        hex_color = hex_color.lstrip("#")
        return tuple(int(hex_color[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    text_color = hex_to_rgb(color)
    border = hex_to_rgb(border_color) if border_color else None

    info = TextInfo(
        text=text,
        start=int(start_sec * SEC),
        duration=int(duration_sec * SEC),
        size=font_size,
        color=text_color,
        position_y=position_y,
        align=align,
        in_animation=in_animation,
        out_animation=out_animation,
        border_color=border,
        shadow=shadow,
    )

    try:
        segment_id = service.add_text(info, track_name)
        return json.dumps(
            {
                "success": True,
                "segment_id": segment_id,
                "message": f"文本添加成功: '{text[:20]}...' 时间: {start_sec}s - {start_sec + duration_sec}s",
            },
            ensure_ascii=False,
        )
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


@tool
def add_subtitles_batch(
    subtitles: List[Dict[str, Any]],
    font_size: float = 5.0,
    color: str = "#ffffff",
    position_y: float = -0.8,
    track_name: Optional[str] = None,
) -> str:
    """
    批量添加字幕

    Args:
        subtitles: 字幕列表，每项包含 text, start_sec, end_sec
                   例如: [{"text": "你好", "start_sec": 0, "end_sec": 2}, ...]
        font_size: 字体大小，默认 5.0
        color: 文字颜色，默认 #ffffff
        position_y: 垂直位置，默认 -0.8
        track_name: 轨道名称

    Returns:
        添加结果
    """
    service = get_draft_service()

    def hex_to_rgb(hex_color: str) -> tuple:
        hex_color = hex_color.lstrip("#")
        return tuple(int(hex_color[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    text_color = hex_to_rgb(color)
    results = []

    for i, sub in enumerate(subtitles):
        text = sub.get("text", "")
        start_sec = sub.get("start_sec", 0)
        end_sec = sub.get("end_sec", start_sec + 3)

        info = TextInfo(
            text=text,
            start=int(start_sec * SEC),
            duration=int((end_sec - start_sec) * SEC),
            size=font_size,
            color=text_color,
            position_y=position_y,
            align=1,
        )

        try:
            segment_id = service.add_text(info, track_name)
            results.append(
                {
                    "index": i,
                    "text": text[:20],
                    "segment_id": segment_id,
                }
            )
        except Exception as e:
            results.append(
                {
                    "index": i,
                    "text": text[:20],
                    "error": str(e),
                }
            )

    return json.dumps(
        {"success": True, "total": len(subtitles), "results": results},
        ensure_ascii=False,
    )


@tool
def import_srt_subtitles(
    srt_path: str, track_name: str = "subtitles", time_offset_sec: float = 0
) -> str:
    """
    导入 SRT 字幕文件

    Args:
        srt_path: SRT 文件路径
        track_name: 字幕轨道名称，默认 "subtitles"
        time_offset_sec: 时间偏移（秒），默认 0

    Returns:
        导入结果
    """
    service = get_draft_service()

    try:
        service.import_srt(srt_path, track_name, int(time_offset_sec * SEC))
        return json.dumps(
            {"success": True, "message": f"SRT 字幕导入成功: {srt_path}"},
            ensure_ascii=False,
        )
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


# ============================================================================
# 特效/滤镜工具
# ============================================================================


@tool
def add_effect(
    name: str,
    start_sec: float = 0,
    duration_sec: float = 3,
    track_name: Optional[str] = None,
) -> str:
    """
    添加视频特效

    Args:
        name: 特效名称（如：全息扫描、胶片闪切、故障闪烁等）
        start_sec: 开始时间（秒）
        duration_sec: 持续时长（秒）
        track_name: 轨道名称

    Returns:
        添加结果
    """
    service = get_draft_service()

    info = EffectInfo(
        name=name,
        start=int(start_sec * SEC),
        duration=int(duration_sec * SEC),
    )

    try:
        success = service.add_effect(info, track_name)
        if success:
            return json.dumps(
                {"success": True, "message": f"特效 '{name}' 添加成功"},
                ensure_ascii=False,
            )
        else:
            return json.dumps(
                {"success": False, "error": f"未找到特效: {name}"}, ensure_ascii=False
            )
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


@tool
def add_filter(
    name: str,
    start_sec: float = 0,
    duration_sec: float = 10,
    intensity: float = 100.0,
    track_name: Optional[str] = None,
) -> str:
    """
    添加滤镜

    Args:
        name: 滤镜名称（如：哈苏蓝、原生肤、冰雪世界等）
        start_sec: 开始时间（秒）
        duration_sec: 持续时长（秒）
        intensity: 滤镜强度 0-100，默认 100
        track_name: 轨道名称

    Returns:
        添加结果
    """
    service = get_draft_service()

    info = FilterInfo(
        name=name,
        start=int(start_sec * SEC),
        duration=int(duration_sec * SEC),
        intensity=intensity,
    )

    try:
        success = service.add_filter(info, track_name)
        if success:
            return json.dumps(
                {"success": True, "message": f"滤镜 '{name}' 添加成功"},
                ensure_ascii=False,
            )
        else:
            return json.dumps(
                {"success": False, "error": f"未找到滤镜: {name}"}, ensure_ascii=False
            )
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


# ============================================================================
# 关键帧工具
# ============================================================================


@tool
def add_keyframes(segment_id: str, keyframes: List[Dict[str, Any]]) -> str:
    """
    为片段添加关键帧动画

    Args:
        segment_id: 片段ID（从 add_video/add_image/add_text 返回）
        keyframes: 关键帧列表，每项包含:
                   - property: 属性名（alpha/scale_x/scale_y/transform_x/transform_y/rotation）
                   - time_offset_sec: 相对片段开始的时间偏移（秒）
                   - value: 属性值

    Returns:
        添加结果

    Example:
        淡入效果: [
            {"property": "alpha", "time_offset_sec": 0, "value": 0},
            {"property": "alpha", "time_offset_sec": 1, "value": 1}
        ]
    """
    service = get_draft_service()

    results = []
    for kf in keyframes:
        info = KeyframeInfo(
            property=kf.get("property", "alpha"),
            time_offset=int(kf.get("time_offset_sec", 0) * SEC),
            value=kf.get("value", 1.0),
        )

        success = service.add_keyframe(segment_id, info)
        results.append(
            {
                "property": info.property,
                "time_offset_sec": kf.get("time_offset_sec", 0),
                "value": info.value,
                "success": success,
            }
        )

    return json.dumps(
        {"success": all(r["success"] for r in results), "results": results},
        ensure_ascii=False,
    )


# ============================================================================
# 导出工具列表
# ============================================================================

ALL_TOOLS = [
    # 草稿管理
    create_draft,
    save_draft,
    load_draft,
    list_drafts,
    get_draft_info,
    # 视频/图片
    add_video,
    add_image,
    add_images_batch,
    # 音频
    add_audio,
    # 文本/字幕
    add_text,
    add_subtitles_batch,
    import_srt_subtitles,
    # 特效/滤镜
    add_effect,
    add_filter,
    # 关键帧
    add_keyframes,
]
