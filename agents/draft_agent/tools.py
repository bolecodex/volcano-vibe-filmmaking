# -*- coding: utf-8 -*-
"""
🔧 剪映草稿工具定义

通过 Node.js 桥接调用真正的 jy_draft 包
"""

import json
import subprocess
import os
from typing import Optional, List, Dict, Any

from langchain_core.tools import tool


# ============================================================================
# Node.js 桥接调用
# ============================================================================

def call_jy_bridge(command: str, args: dict = None) -> dict:
    """
    调用 jy_bridge.js 执行命令
    
    Args:
        command: 命令名称
        args: 命令参数
        
    Returns:
        命令执行结果
    """
    bridge_path = os.path.join(os.path.dirname(__file__), "jy_bridge.js")
    args_json = json.dumps(args or {}, ensure_ascii=False)
    
    try:
        result = subprocess.run(
            ["node", bridge_path, command, args_json],
            capture_output=True,
            text=True,
            timeout=60,
            cwd=os.path.dirname(__file__),
        )
        
        if result.returncode != 0:
            return {
                "success": False,
                "error": f"Bridge error: {result.stderr}",
            }
        
        return json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "命令执行超时"}
    except json.JSONDecodeError as e:
        return {"success": False, "error": f"JSON 解析错误: {e}", "raw": result.stdout}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================================
# 草稿管理工具
# ============================================================================

@tool
def create_draft(width: int = 1080, height: int = 1920) -> str:
    """
    创建空白剪映草稿
    
    Args:
        width: 画布宽度，默认 1080
        height: 画布高度，默认 1920（竖屏）
        
    Returns:
        包含 draft_url 的 JSON 结果
    """
    result = call_jy_bridge("create_draft", {"width": width, "height": height})
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def load_draft(draft_url: str) -> str:
    """
    加载现有草稿
    
    Args:
        draft_url: 草稿URL
        
    Returns:
        草稿 JSON 内容
    """
    result = call_jy_bridge("load_draft", {"draft_url": draft_url})
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
# 图片工具
# ============================================================================

@tool
def add_images_to_draft(
    draft_url: str,
    image_infos: str,
    alpha: float = 1.0,
    scale_x: Optional[float] = None,
    scale_y: Optional[float] = None,
    transform_x: Optional[float] = None,
    transform_y: Optional[float] = None
) -> str:
    """
    将图片添加到草稿
    
    Args:
        draft_url: 草稿URL
        image_infos: 图片信息JSON，格式: {"infos": [{"image_url": "...", "width": 1024, "height": 1024, "start": 0, "end": 3000000, "in_animation": "...", "out_animation": "...", "transition": "..."}]}
        alpha: 透明度，0-1，默认 1
        scale_x: X轴缩放
        scale_y: Y轴缩放
        transform_x: X轴位移（像素）
        transform_y: Y轴位移（像素）
        
    Returns:
        操作结果
    """
    args = {
        "draft_url": draft_url,
        "image_infos": image_infos,
        "alpha": alpha,
    }
    if scale_x is not None:
        args["scale_x"] = scale_x
    if scale_y is not None:
        args["scale_y"] = scale_y
    if transform_x is not None:
        args["transform_x"] = transform_x
    if transform_y is not None:
        args["transform_y"] = transform_y
    
    result = call_jy_bridge("add_images", args)
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
# 视频工具
# ============================================================================

@tool
def add_videos_to_draft(
    draft_url: str,
    video_infos: str,
    alpha: float = 1.0,
    scale_x: Optional[float] = None,
    scale_y: Optional[float] = None,
    transform_x: Optional[float] = None,
    transform_y: Optional[float] = None,
    scene_timelines: Optional[str] = None
) -> str:
    """
    将视频添加到草稿
    
    Args:
        draft_url: 草稿URL
        video_infos: 视频信息JSON，格式: {"infos": [{"video_url": "...", "width": 1024, "height": 1024, "start": 0, "end": 5000000, "volume": 1.0, "mask": "圆形", "transition": "..."}]}
        alpha: 透明度，0-1，默认 1
        scale_x: X轴缩放
        scale_y: Y轴缩放
        transform_x: X轴位移（像素）
        transform_y: Y轴位移（像素）
        scene_timelines: 变速场景时间轴JSON，格式: [{"start": 0, "end": 3000000, "curve_speed": "蒙太奇"}]
        
    Returns:
        操作结果
    """
    args = {
        "draft_url": draft_url,
        "video_infos": video_infos,
        "alpha": alpha,
    }
    if scale_x is not None:
        args["scale_x"] = scale_x
    if scale_y is not None:
        args["scale_y"] = scale_y
    if transform_x is not None:
        args["transform_x"] = transform_x
    if transform_y is not None:
        args["transform_y"] = transform_y
    if scene_timelines is not None:
        args["scene_timelines"] = json.loads(scene_timelines) if isinstance(scene_timelines, str) else scene_timelines
    
    result = call_jy_bridge("add_videos", args)
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
# 音频工具
# ============================================================================

@tool
def add_audios_to_draft(
    draft_url: str,
    audio_infos: str
) -> str:
    """
    将音频添加到草稿
    
    Args:
        draft_url: 草稿URL
        audio_infos: 音频信息JSON，格式: {"infos": [{"audio_url": "...", "start": 0, "end": 5000000, "volume": 1.0, "audio_effect": "回声"}]}
        
    Returns:
        操作结果
    """
    result = call_jy_bridge("add_audios", {
        "draft_url": draft_url,
        "audio_infos": audio_infos,
    })
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
# 字幕工具
# ============================================================================

@tool
def add_captions_to_draft(
    draft_url: str,
    caption_infos: str,
    font: str = "",
    alpha: float = 1.0,
    alignment: int = 1,
    text_color: str = "#ffffff",
    font_size: int = 15,
    letter_spacing: Optional[float] = None,
    line_spacing: Optional[float] = None,
    border_color: Optional[str] = None,
    has_shadow: bool = False,
    shadow_color: Optional[str] = None,
    shadow_alpha: Optional[float] = None,
    scale_x: Optional[float] = None,
    scale_y: Optional[float] = None,
    transform_x: Optional[float] = None,
    transform_y: Optional[float] = None
) -> str:
    """
    将字幕添加到草稿
    
    Args:
        draft_url: 草稿URL
        caption_infos: 字幕信息JSON，格式: {"infos": [{"text": "...", "start": 0, "end": 3000000, "in_animation": "...", "out_animation": "..."}]}
        font: 字体名称
        alpha: 透明度，0-1，默认 1
        alignment: 对齐方式（0左/1中/2右/3竖排中/4竖排左/5竖排右）
        text_color: 文字颜色，默认 #ffffff
        font_size: 字号，默认 15
        letter_spacing: 字间距
        line_spacing: 行间距
        border_color: 描边颜色
        has_shadow: 是否有阴影
        shadow_color: 阴影颜色
        shadow_alpha: 阴影透明度
        scale_x: X轴缩放
        scale_y: Y轴缩放
        transform_x: X轴位移（像素）
        transform_y: Y轴位移（像素）
        
    Returns:
        操作结果
    """
    args = {
        "draft_url": draft_url,
        "caption_infos": caption_infos,
        "font": font,
        "alpha": alpha,
        "alignment": alignment,
        "text_color": text_color,
        "font_size": font_size,
        "has_shadow": has_shadow,
    }
    
    if letter_spacing is not None:
        args["letter_spacing"] = letter_spacing
    if line_spacing is not None:
        args["line_spacing"] = line_spacing
    if border_color is not None:
        args["border_color"] = border_color
    if shadow_color is not None or shadow_alpha is not None:
        args["shadow_info"] = {}
        if shadow_color:
            args["shadow_info"]["shadow_color"] = shadow_color
        if shadow_alpha:
            args["shadow_info"]["shadow_alpha"] = shadow_alpha
    if scale_x is not None:
        args["scale_x"] = scale_x
    if scale_y is not None:
        args["scale_y"] = scale_y
    if transform_x is not None:
        args["transform_x"] = transform_x
    if transform_y is not None:
        args["transform_y"] = transform_y
    
    result = call_jy_bridge("add_captions", args)
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
# 特效工具
# ============================================================================

@tool
def add_effects_to_draft(
    draft_url: str,
    effect_infos: str
) -> str:
    """
    将特效添加到草稿
    
    Args:
        draft_url: 草稿URL
        effect_infos: 特效信息JSON，格式: {"infos": [{"effect_name": "闪白", "start": 0, "end": 500000}]}
        
    Returns:
        操作结果
    """
    result = call_jy_bridge("add_effects", {
        "draft_url": draft_url,
        "effect_infos": effect_infos,
    })
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def add_filters_to_draft(
    draft_url: str,
    filter_infos: str
) -> str:
    """
    将滤镜添加到草稿
    
    Args:
        draft_url: 草稿URL
        filter_infos: 滤镜信息JSON，格式: {"infos": [{"filter_name": "复古", "start": 0, "end": 5000000, "intensity": 0.8}]}
        
    Returns:
        操作结果
    """
    result = call_jy_bridge("add_filters", {
        "draft_url": draft_url,
        "filter_infos": filter_infos,
    })
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
# 关键帧工具
# ============================================================================

@tool
def add_keyframes_to_segment(
    draft_url: str,
    segment_id: str,
    keyframes: str
) -> str:
    """
    为片段添加关键帧动画
    
    Args:
        draft_url: 草稿URL
        segment_id: 片段ID
        keyframes: 关键帧JSON，格式: [{"property": "alpha", "offset": 0, "value": 0}, {"property": "alpha", "offset": 1000000, "value": 1}]
                   property 可选: alpha, scale_x, scale_y, transform_x, transform_y, rotation
        
    Returns:
        操作结果
    """
    result = call_jy_bridge("add_keyframes", {
        "draft_url": draft_url,
        "segment_id": segment_id,
        "keyframes": keyframes,
    })
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
# 保存工具
# ============================================================================

@tool
def save_draft_to_tos(draft_url: str, user_id: Optional[str] = None) -> str:
    """
    将草稿永久保存到火山云 TOS
    
    Args:
        draft_url: 草稿URL
        user_id: 用户ID（可选，用于保存草稿记录）
        
    Returns:
        包含永久链接的结果
    """
    args = {"draft_url": draft_url}
    if user_id:
        args["user_id"] = user_id
    result = call_jy_bridge("save_draft_to_tos", args)
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
# 辅助工具
# ============================================================================

@tool
def build_image_infos(
    imgs: List[str],
    timelines: List[Dict[str, int]],
    width: int = 1024,
    height: int = 1024,
    in_animation: Optional[str] = None,
    out_animation: Optional[str] = None,
    loop_animation: Optional[str] = None,
    transition: Optional[str] = None,
    transition_duration: Optional[int] = None
) -> str:
    """
    构建图片信息数组
    
    Args:
        imgs: 图片URL列表
        timelines: 时间轴列表，每项包含 start 和 end（单位：微秒，1秒=1000000）
        width: 图片宽度，默认 1024
        height: 图片高度，默认 1024
        in_animation: 入场动画（多个用|分隔可随机选择）
        out_animation: 出场动画
        loop_animation: 循环动画
        transition: 转场效果
        transition_duration: 转场时长（微秒）
        
    Returns:
        图片信息 JSON 字符串
    """
    import random
    infos = []
    
    for index, timeline in enumerate(timelines):
        item = {
            "image_url": imgs[index] if index < len(imgs) else "",
            "width": width,
            "height": height,
            "start": timeline["start"],
            "end": timeline["end"],
        }
        
        if in_animation:
            animations = in_animation.split("|")
            item["in_animation"] = random.choice(animations)
        if out_animation:
            animations = out_animation.split("|")
            item["out_animation"] = random.choice(animations)
        if loop_animation:
            animations = loop_animation.split("|")
            item["loop_animation"] = random.choice(animations)
        if transition:
            item["transition"] = transition
        if transition_duration:
            item["transition_duration"] = transition_duration
        
        infos.append(item)
    
    return json.dumps({"infos": infos}, ensure_ascii=False)


@tool
def build_video_infos(
    video_urls: List[str],
    timelines: List[Dict[str, int]],
    width: int = 1024,
    height: int = 1024,
    volume: Optional[float] = None,
    mask: Optional[str] = None,
    transition: Optional[str] = None,
    transition_duration: Optional[int] = None
) -> str:
    """
    构建视频信息数组
    
    Args:
        video_urls: 视频URL列表
        timelines: 时间轴列表，每项包含 start 和 end（单位：微秒）
        width: 视频宽度，默认 1024
        height: 视频高度，默认 1024
        volume: 音量，0-1
        mask: 遮罩形状（圆形/爱心/星形/矩形/线性/镜面）
        transition: 转场效果
        transition_duration: 转场时长（微秒）
        
    Returns:
        视频信息 JSON 字符串
    """
    infos = []
    
    for index, timeline in enumerate(timelines):
        item = {
            "video_url": video_urls[index] if index < len(video_urls) else "",
            "width": width,
            "height": height,
            "start": timeline["start"],
            "end": timeline["end"],
            "duration": timeline["end"] - timeline["start"],
        }
        
        if mask:
            item["mask"] = mask
        if volume is not None:
            item["volume"] = volume
        if transition:
            item["transition"] = transition
        if transition_duration:
            item["transition_duration"] = transition_duration
        
        infos.append(item)
    
    return json.dumps({"infos": infos}, ensure_ascii=False)


@tool
def build_audio_infos(
    mp3_urls: List[str],
    timelines: List[Dict[str, int]],
    audio_effect: Optional[str] = None,
    volume: Optional[float] = None
) -> str:
    """
    构建音频信息数组
    
    Args:
        mp3_urls: 音频URL列表
        timelines: 时间轴列表，每项包含 start 和 end（单位：微秒）
        audio_effect: 音频特效
        volume: 音量，0-1
        
    Returns:
        音频信息 JSON 字符串
    """
    infos = []
    
    for index, timeline in enumerate(timelines):
        item = {
            "audio_url": mp3_urls[index] if index < len(mp3_urls) else "",
            "start": timeline["start"],
            "end": timeline["end"],
        }
        
        if audio_effect:
            item["audio_effect"] = audio_effect
        if volume is not None:
            item["volume"] = volume
        
        infos.append(item)
    
    return json.dumps({"infos": infos}, ensure_ascii=False)


@tool
def build_caption_infos(
    texts: List[str],
    timelines: List[Dict[str, int]],
    in_animation: Optional[str] = None,
    out_animation: Optional[str] = None,
    loop_animation: Optional[str] = None
) -> str:
    """
    构建字幕信息数组
    
    Args:
        texts: 字幕文本列表
        timelines: 时间轴列表，每项包含 start 和 end（单位：微秒）
        in_animation: 入场动画（多个用|分隔可随机选择）
        out_animation: 出场动画
        loop_animation: 循环动画
        
    Returns:
        字幕信息 JSON 字符串
    """
    import random
    infos = []
    
    for index, timeline in enumerate(timelines):
        item = {
            "start": timeline["start"],
            "end": timeline["end"],
            "text": texts[index] if index < len(texts) else "",
        }
        
        if in_animation:
            animations = in_animation.split("|")
            item["in_animation"] = random.choice(animations)
        if out_animation:
            animations = out_animation.split("|")
            item["out_animation"] = random.choice(animations)
        if loop_animation:
            animations = loop_animation.split("|")
            item["loop_animation"] = random.choice(animations)
        
        infos.append(item)
    
    return json.dumps({"infos": infos}, ensure_ascii=False)


@tool
def build_effect_infos(
    effect_names: List[str],
    timelines: List[Dict[str, int]]
) -> str:
    """
    构建特效信息数组
    
    Args:
        effect_names: 特效名称列表
        timelines: 时间轴列表，每项包含 start 和 end（单位：微秒）
        
    Returns:
        特效信息 JSON 字符串
    """
    infos = []
    
    for index, timeline in enumerate(timelines):
        item = {
            "effect_name": effect_names[index] if index < len(effect_names) else "",
            "start": timeline["start"],
            "end": timeline["end"],
        }
        infos.append(item)
    
    return json.dumps({"infos": infos}, ensure_ascii=False)


@tool
def build_filter_infos(
    filter_names: List[str],
    timelines: List[Dict[str, int]],
    intensity: float = 1.0
) -> str:
    """
    构建滤镜信息数组
    
    Args:
        filter_names: 滤镜名称列表
        timelines: 时间轴列表，每项包含 start 和 end（单位：微秒）
        intensity: 滤镜强度，0-1，默认 1
        
    Returns:
        滤镜信息 JSON 字符串
    """
    infos = []
    
    for index, timeline in enumerate(timelines):
        item = {
            "filter_name": filter_names[index] if index < len(filter_names) else "",
            "start": timeline["start"],
            "end": timeline["end"],
            "intensity": intensity,
        }
        infos.append(item)
    
    return json.dumps({"infos": infos}, ensure_ascii=False)


# ============================================================================
# 导出工具列表
# ============================================================================

ALL_TOOLS = [
    # 草稿管理
    create_draft,
    load_draft,
    save_draft_to_tos,
    # 素材添加
    add_images_to_draft,
    add_videos_to_draft,
    add_audios_to_draft,
    add_captions_to_draft,
    add_effects_to_draft,
    add_filters_to_draft,
    add_keyframes_to_segment,
    # 辅助构建
    build_image_infos,
    build_video_infos,
    build_audio_infos,
    build_caption_infos,
    build_effect_infos,
    build_filter_infos,
]
