# -*- coding: utf-8 -*-
"""
🔧 剪映草稿工具定义

定义 DraftAgent 使用的所有工具函数
"""

import json
import random
from typing import Optional, List, Dict, Any

from langchain_core.tools import tool

from .utils import (
    encrypt_and_encode,
    decode_and_decrypt,
    save_draft_to_oss,
    fetch_draft_content,
    extract_oss_url,
)
from .draft_sdk import Draft, TrackTypes, MaterialType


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
    try:
        draft = Draft(width=width, height=height)
        draft.duration = 10000000  # 默认10秒
        
        # 加密并保存
        draft_content = encrypt_and_encode(draft.to_json())
        result = save_draft_to_oss(draft_content)
        
        return json.dumps({
            "success": True,
            "draft_url": result["draft_url"],
            "canvas": {"width": width, "height": height},
            "message": f"✅ 草稿创建成功！画布尺寸: {width}x{height}"
        }, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)


# ============================================================================
# 图片工具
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
    in_animation_duration: Optional[int] = None,
    out_animation_duration: Optional[int] = None,
    loop_animation_duration: Optional[int] = None,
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
        out_animation: 出场动画（多个用|分隔可随机选择）
        loop_animation: 循环动画（多个用|分隔可随机选择）
        in_animation_duration: 入场动画时长（微秒）
        out_animation_duration: 出场动画时长（微秒）
        loop_animation_duration: 循环动画时长（微秒）
        transition: 转场效果
        transition_duration: 转场时长（微秒）
        
    Returns:
        图片信息 JSON 字符串
    """
    infos = []
    
    for index, timeline in enumerate(timelines):
        item = {
            "image_url": imgs[index] if index < len(imgs) else "",
            "width": width,
            "height": height,
            "start": timeline["start"],
            "end": timeline["end"],
        }
        
        # 处理动画（随机选择）
        if in_animation:
            animations = in_animation.split("|")
            item["in_animation"] = random.choice(animations)
        if out_animation:
            animations = out_animation.split("|")
            item["out_animation"] = random.choice(animations)
        if loop_animation:
            animations = loop_animation.split("|")
            item["loop_animation"] = random.choice(animations)
        
        # 动画时长
        if in_animation_duration:
            item["in_animation_duration"] = in_animation_duration
        if out_animation_duration:
            item["out_animation_duration"] = out_animation_duration
        if loop_animation_duration:
            item["loop_animation_duration"] = loop_animation_duration
        
        # 转场
        if transition:
            item["transition"] = transition
        if transition_duration:
            item["transition_duration"] = transition_duration
        
        infos.append(item)
    
    return json.dumps({"infos": infos}, ensure_ascii=False)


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
        image_infos: 图片信息JSON（由 build_image_infos 生成）
        alpha: 透明度，0-1，默认 1
        scale_x: X轴缩放
        scale_y: Y轴缩放
        transform_x: X轴位移（像素）
        transform_y: Y轴位移（像素）
        
    Returns:
        操作结果
    """
    try:
        # 解析草稿URL
        oss_url = extract_oss_url(draft_url)
        
        # 获取并解密草稿
        encrypted_content = fetch_draft_content(oss_url)
        draft_json = decode_and_decrypt(encrypted_content)
        draft = Draft.from_json(draft_json)
        
        # 解析图片信息
        infos_data = json.loads(image_infos)
        image_list = infos_data.get("infos", infos_data) if isinstance(infos_data, dict) else infos_data
        
        # 添加视频轨道
        track = draft.add_track(TrackTypes.VIDEO)
        
        image_ids = []
        segment_ids = []
        segment_infos = []
        
        for i, img_info in enumerate(image_list):
            # 创建图片素材
            material = draft.create_video_material(
                path=img_info["image_url"],
                duration=5000000,
                width=img_info.get("width", 1024),
                height=img_info.get("height", 1024),
                material_type="photo"
            )
            
            # 添加片段
            start = img_info["start"]
            duration = img_info["end"] - img_info["start"]
            segment = track.add_segment(material.id, start, duration)
            
            # 设置透明度
            if 0 <= alpha <= 1:
                segment.clip.alpha = alpha
            
            # 设置缩放
            if scale_x is not None:
                segment.clip.scale.x = scale_x
            if scale_y is not None:
                segment.clip.scale.y = scale_y
            
            # 设置位移
            if transform_x is not None:
                segment.clip.transform.x = transform_x / draft.canvas_config["width"]
            if transform_y is not None:
                segment.clip.transform.y = transform_y / draft.canvas_config["height"]
            
            # 添加动画
            in_anim = img_info.get("in_animation", "")
            out_anim = img_info.get("out_animation", "")
            loop_anim = img_info.get("loop_animation", "")
            
            if in_anim or out_anim or loop_anim:
                animation = draft.create_video_animation(in_anim, out_anim, loop_anim)
                segment.extra_material_refs.append(animation.id)
                
                # 设置动画时长
                for anim in animation.animations:
                    if anim.type == "in" and img_info.get("in_animation_duration"):
                        anim.duration = img_info["in_animation_duration"]
                    elif anim.type == "out" and img_info.get("out_animation_duration"):
                        anim.duration = img_info["out_animation_duration"]
                    elif anim.type == "group" and img_info.get("loop_animation_duration"):
                        anim.duration = img_info["loop_animation_duration"]
            
            # 添加转场（非最后一个）
            if i < len(image_list) - 1 and img_info.get("transition"):
                trans_duration = img_info.get("transition_duration", 500000)
                # 校验转场时长
                if not (100000 <= trans_duration <= 2500000):
                    trans_duration = 500000
                transition = draft.create_transition(img_info["transition"], trans_duration)
                segment.extra_material_refs.append(transition.id)
            
            image_ids.append(material.id)
            segment_ids.append(segment.id)
            segment_infos.append({
                "id": segment.id,
                "start": start,
                "end": img_info["end"]
            })
        
        # 保存草稿
        draft_content = encrypt_and_encode(draft.to_json())
        result = save_draft_to_oss(draft_content, oss_url)
        
        return json.dumps({
            "success": True,
            "draft_url": result["draft_url"],
            "track_id": track.id,
            "image_ids": image_ids,
            "segment_ids": segment_ids,
            "segment_infos": segment_infos,
            "message": f"✅ 成功添加 {len(image_list)} 张图片"
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)


# ============================================================================
# 视频工具
# ============================================================================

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
def add_videos_to_draft(
    draft_url: str,
    video_infos: str,
    alpha: float = 1.0,
    scale_x: Optional[float] = None,
    scale_y: Optional[float] = None,
    transform_x: Optional[float] = None,
    transform_y: Optional[float] = None,
    scene_timelines: Optional[List[Dict[str, Any]]] = None
) -> str:
    """
    将视频添加到草稿
    
    Args:
        draft_url: 草稿URL
        video_infos: 视频信息JSON（由 build_video_infos 生成）
        alpha: 透明度，0-1，默认 1
        scale_x: X轴缩放
        scale_y: Y轴缩放
        transform_x: X轴位移（像素）
        transform_y: Y轴位移（像素）
        scene_timelines: 场景时间轴（用于变速），每项包含 start, end, curve_speed
        
    Returns:
        操作结果
    """
    try:
        # 解析草稿URL
        oss_url = extract_oss_url(draft_url)
        
        # 获取并解密草稿
        encrypted_content = fetch_draft_content(oss_url)
        draft_json = decode_and_decrypt(encrypted_content)
        draft = Draft.from_json(draft_json)
        
        # 解析视频信息
        infos_data = json.loads(video_infos)
        video_list = infos_data.get("infos", infos_data) if isinstance(infos_data, dict) else infos_data
        
        # 添加视频轨道
        track = draft.add_track(TrackTypes.VIDEO)
        
        video_ids = []
        segment_ids = []
        
        # 变速曲线预设
        CURVE_SPEED_PRESETS = {
            "蒙太奇": {
                "id": "6768648600848175619",
                "name": "蒙太奇",
                "speed_points": [
                    {"x": 0, "y": 0.9}, {"x": 0.1, "y": 0.9},
                    {"x": 0.5, "y": 6.8}, {"x": 0.65, "y": 0.3},
                    {"x": 0.8, "y": 1}, {"x": 1, "y": 1}
                ]
            },
            "英雄时刻": {
                "id": "6768650238149267981",
                "name": "英雄时刻",
                "speed_points": [
                    {"x": 0, "y": 1}, {"x": 0.35, "y": 5.5},
                    {"x": 0.45, "y": 0.5}, {"x": 0.55, "y": 0.5},
                    {"x": 0.65, "y": 5.5}, {"x": 1, "y": 1}
                ]
            },
            "子弹时间": {
                "id": "6768731518358524430",
                "name": "子弹时间",
                "speed_points": [
                    {"x": 0, "y": 5.2}, {"x": 0.4, "y": 5.2},
                    {"x": 0.46, "y": 0.5}, {"x": 0.54, "y": 0.5},
                    {"x": 0.6, "y": 5.2}, {"x": 1, "y": 5.2}
                ]
            },
            "跳接": {
                "id": "6768731594225095175",
                "name": "跳接",
                "speed_points": [
                    {"x": 0, "y": 0.6}, {"x": 0.43, "y": 0.6},
                    {"x": 0.5, "y": 6}, {"x": 0.57, "y": 0.6},
                    {"x": 1, "y": 0.6}
                ]
            },
            "闪进": {
                "id": "6768731653402530307",
                "name": "闪进",
                "speed_points": [
                    {"x": 0, "y": 5.2}, {"x": 0.4, "y": 5.2},
                    {"x": 0.6, "y": 1}, {"x": 1, "y": 1}
                ]
            },
            "闪出": {
                "id": "6768731733484376589",
                "name": "闪出",
                "speed_points": [
                    {"x": 0, "y": 1}, {"x": 0.4, "y": 1},
                    {"x": 0.6, "y": 5.2}, {"x": 1, "y": 5.2}
                ]
            },
        }
        
        for i, video_info in enumerate(video_list):
            # 创建视频素材
            material = draft.create_video_material(
                path=video_info["video_url"],
                duration=video_info.get("duration", video_info["end"] - video_info["start"]),
                width=video_info.get("width", 1024),
                height=video_info.get("height", 1024),
                material_type="video"
            )
            
            # 添加片段
            start = video_info["start"]
            duration = video_info["end"] - video_info["start"]
            segment = track.add_segment(material.id, start, duration)
            
            # 设置透明度
            if 0 <= alpha <= 1:
                segment.clip.alpha = alpha
            
            # 设置缩放
            if scale_x is not None:
                segment.clip.scale.x = scale_x
            if scale_y is not None:
                segment.clip.scale.y = scale_y
            
            # 设置位移
            if transform_x is not None:
                segment.clip.transform.x = transform_x / draft.canvas_config["width"]
            if transform_y is not None:
                segment.clip.transform.y = transform_y / draft.canvas_config["height"]
            
            # 设置音量
            if video_info.get("volume") is not None:
                segment.volume = video_info["volume"]
            
            # 添加遮罩
            mask_title = video_info.get("mask", "")
            if mask_title:
                valid_masks = ["圆形", "爱心", "星形", "矩形", "线性", "镜面"]
                if mask_title not in valid_masks:
                    mask_title = "圆形"
                mask = draft.create_mask(mask_title)
                segment.extra_material_refs.append(mask.id)
            
            # 添加转场（非最后一个）
            if i < len(video_list) - 1 and video_info.get("transition"):
                trans_duration = video_info.get("transition_duration", 500000)
                if not (100000 <= trans_duration <= 2500000):
                    trans_duration = 500000
                transition = draft.create_transition(video_info["transition"], trans_duration)
                segment.extra_material_refs.append(transition.id)
            
            # 处理变速
            if scene_timelines and i < len(scene_timelines):
                scene = scene_timelines[i]
                src_duration = video_info["end"] - video_info["start"]
                target_duration = scene["end"] - scene["start"]
                speed = src_duration / target_duration
                
                segment.speed = speed
                segment.target_timerange.start = scene["start"]
                segment.target_timerange.duration = target_duration
                
                curve_name = scene.get("curve_speed")
                if curve_name and curve_name in CURVE_SPEED_PRESETS:
                    curve_speed = CURVE_SPEED_PRESETS[curve_name]
                    speed_material = draft.create_speed(speed, curve_speed)
                else:
                    speed_material = draft.create_speed(speed)
                segment.extra_material_refs.append(speed_material.id)
            
            video_ids.append(material.id)
            segment_ids.append(segment.id)
        
        # 保存草稿
        draft_content = encrypt_and_encode(draft.to_json())
        result = save_draft_to_oss(draft_content, oss_url)
        
        return json.dumps({
            "success": True,
            "draft_url": result["draft_url"],
            "track_id": track.id,
            "video_ids": video_ids,
            "segment_ids": segment_ids,
            "message": f"✅ 成功添加 {len(video_list)} 个视频"
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)


# ============================================================================
# 音频工具
# ============================================================================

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
def add_audios_to_draft(
    draft_url: str,
    audio_infos: str
) -> str:
    """
    将音频添加到草稿
    
    Args:
        draft_url: 草稿URL
        audio_infos: 音频信息JSON（由 build_audio_infos 生成）
        
    Returns:
        操作结果
    """
    try:
        # 解析草稿URL
        oss_url = extract_oss_url(draft_url)
        
        # 获取并解密草稿
        encrypted_content = fetch_draft_content(oss_url)
        draft_json = decode_and_decrypt(encrypted_content)
        draft = Draft.from_json(draft_json)
        
        # 解析音频信息
        infos_data = json.loads(audio_infos)
        audio_list = infos_data.get("infos", infos_data) if isinstance(infos_data, dict) else infos_data
        
        # 添加音频轨道
        track = draft.add_track(TrackTypes.AUDIO)
        
        audio_ids = []
        
        for audio_info in audio_list:
            # 创建音频素材
            duration = audio_info["end"] - audio_info["start"]
            material = draft.create_audio_material(
                path=audio_info["audio_url"],
                duration=duration
            )
            
            # 添加片段
            segment = track.add_segment(material.id, audio_info["start"], duration)
            
            # 添加音频特效
            if audio_info.get("audio_effect"):
                effect = draft.create_audio_effect(audio_info["audio_effect"])
                segment.extra_material_refs.append(effect.id)
                material.check_flag = 3
            
            # 设置音量
            if audio_info.get("volume") is not None:
                segment.volume = audio_info["volume"]
            
            audio_ids.append(material.id)
        
        # 保存草稿
        draft_content = encrypt_and_encode(draft.to_json())
        result = save_draft_to_oss(draft_content, oss_url)
        
        return json.dumps({
            "success": True,
            "draft_url": result["draft_url"],
            "track_id": track.id,
            "audio_ids": audio_ids,
            "message": f"✅ 成功添加 {len(audio_list)} 个音频"
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)


# ============================================================================
# 字幕工具
# ============================================================================

@tool
def build_caption_infos(
    texts: List[str],
    timelines: List[Dict[str, int]],
    keywords: Optional[List[str]] = None,
    keyword_color: str = "#ff7100",
    keyword_font_size: int = 15,
    font_size: int = 15,
    in_animation: Optional[str] = None,
    out_animation: Optional[str] = None,
    loop_animation: Optional[str] = None,
    in_animation_duration: Optional[int] = None,
    out_animation_duration: Optional[int] = None,
    loop_animation_duration: Optional[int] = None
) -> str:
    """
    构建字幕信息数组
    
    Args:
        texts: 字幕文本列表
        timelines: 时间轴列表，每项包含 start 和 end（单位：微秒）
        keywords: 关键词列表（用于高亮，多个关键词用|分隔）
        keyword_color: 关键词颜色，默认 #ff7100
        keyword_font_size: 关键词字号，默认 15
        font_size: 普通文字字号，默认 15
        in_animation: 入场动画（多个用|分隔可随机选择）
        out_animation: 出场动画
        loop_animation: 循环动画
        in_animation_duration: 入场动画时长（微秒）
        out_animation_duration: 出场动画时长（微秒）
        loop_animation_duration: 循环动画时长（微秒）
        
    Returns:
        字幕信息 JSON 字符串
    """
    infos = []
    
    for index, timeline in enumerate(timelines):
        item = {
            "start": timeline["start"],
            "end": timeline["end"],
            "text": texts[index] if index < len(texts) else "",
        }
        
        # 关键词高亮
        if keywords and index < len(keywords):
            item["keyword"] = keywords[index]
            item["keyword_color"] = keyword_color
            item["keyword_font_size"] = keyword_font_size
            item["font_size"] = font_size
        
        # 处理动画（随机选择）
        if in_animation:
            animations = in_animation.split("|")
            item["in_animation"] = random.choice(animations)
        if out_animation:
            animations = out_animation.split("|")
            item["out_animation"] = random.choice(animations)
        if loop_animation:
            animations = loop_animation.split("|")
            item["loop_animation"] = random.choice(animations)
        
        # 动画时长
        if in_animation_duration:
            item["in_animation_duration"] = in_animation_duration
        if out_animation_duration:
            item["out_animation_duration"] = out_animation_duration
        if loop_animation_duration:
            item["loop_animation_duration"] = loop_animation_duration
        
        infos.append(item)
    
    return json.dumps({"infos": infos}, ensure_ascii=False)


@tool
def add_captions_to_draft(
    draft_url: str,
    caption_infos: str,
    font: str = "",
    alpha: float = 1.0,
    alignment: int = 1,
    text_color: str = "#ffffff",
    font_size: int = 15,
    underline: bool = False,
    bold: bool = False,
    italic: bool = False,
    letter_spacing: Optional[float] = None,
    line_spacing: Optional[float] = None,
    border_color: Optional[str] = None,
    has_shadow: bool = False,
    shadow_info: Optional[Dict[str, Any]] = None,
    text_effect: Optional[str] = None,
    scale_x: Optional[float] = None,
    scale_y: Optional[float] = None,
    transform_x: Optional[float] = None,
    transform_y: Optional[float] = None
) -> str:
    """
    将字幕添加到草稿
    
    Args:
        draft_url: 草稿URL
        caption_infos: 字幕信息JSON（由 build_caption_infos 生成）
        font: 字体名称
        alpha: 透明度，0-1，默认 1
        alignment: 对齐方式（0左/1中/2右/3竖排中/4竖排左/5竖排右）
        text_color: 文字颜色，默认 #ffffff
        font_size: 字号，默认 15
        underline: 是否下划线
        bold: 是否加粗
        italic: 是否斜体
        letter_spacing: 字间距
        line_spacing: 行间距
        border_color: 描边颜色
        has_shadow: 是否有阴影
        shadow_info: 阴影配置（shadow_color, shadow_alpha, shadow_distance, shadow_angle, shadow_diffuse）
        text_effect: 花字特效名称
        scale_x: X轴缩放
        scale_y: Y轴缩放
        transform_x: X轴位移（像素）
        transform_y: Y轴位移（像素）
        
    Returns:
        操作结果
    """
    try:
        # 解析草稿URL
        oss_url = extract_oss_url(draft_url)
        
        # 获取并解密草稿
        encrypted_content = fetch_draft_content(oss_url)
        draft_json = decode_and_decrypt(encrypted_content)
        draft = Draft.from_json(draft_json)
        
        # 解析字幕信息
        infos_data = json.loads(caption_infos)
        caption_list = infos_data.get("infos", infos_data) if isinstance(infos_data, dict) else infos_data
        
        # 添加文字轨道
        track = draft.add_track(TrackTypes.TEXT)
        
        text_ids = []
        segment_ids = []
        segment_infos = []
        
        # 处理对齐方式
        if alignment not in [0, 1, 2, 3, 4, 5]:
            alignment = 1
        
        for caption in caption_list:
            # 创建文字素材
            text_material = draft.create_text_material(caption["text"], font)
            text_material.alignment = alignment
            text_material.global_alpha = alpha
            text_material.text_color = text_color
            text_material.font_size = font_size
            
            # 竖排处理
            if alignment == 3:
                text_material.typesetting = 1
            elif alignment == 4:
                text_material.alignment = 1
                text_material.typesetting = 1
            elif alignment == 5:
                text_material.alignment = 4
                text_material.typesetting = 1
            
            # 字间距和行间距
            if letter_spacing is not None:
                text_material.letter_spacing = letter_spacing / 20
            if line_spacing is not None:
                text_material.line_spacing = line_spacing / 20
            
            # 描边
            if border_color:
                text_material.border_color = border_color
                text_material.border_width = 0.08
            
            # 阴影
            if has_shadow:
                text_material.has_shadow = True
                text_material.shadow_color = "#000000"
                text_material.shadow_alpha = 0.9
                text_material.shadow_distance = 5
                text_material.shadow_angle = -45
                text_material.shadow_diffuse = 0.025
                
                if shadow_info:
                    if shadow_info.get("shadow_color"):
                        text_material.shadow_color = shadow_info["shadow_color"]
                    if shadow_info.get("shadow_alpha"):
                        text_material.shadow_alpha = shadow_info["shadow_alpha"]
                    if shadow_info.get("shadow_distance"):
                        text_material.shadow_distance = shadow_info["shadow_distance"]
                    if shadow_info.get("shadow_angle"):
                        text_material.shadow_angle = shadow_info["shadow_angle"]
                    if shadow_info.get("shadow_diffuse"):
                        text_material.shadow_diffuse = shadow_info["shadow_diffuse"] / 100 / 6
            
            # 添加片段
            start = caption["start"]
            duration = caption["end"] - caption["start"]
            segment = track.add_segment(text_material.id, start, duration)
            
            # 设置缩放
            if scale_x is not None:
                segment.clip.scale.x = scale_x
            if scale_y is not None:
                segment.clip.scale.y = scale_y
            
            # 设置位移
            if transform_x is not None:
                segment.clip.transform.x = transform_x / draft.canvas_config["width"]
            if transform_y is not None:
                segment.clip.transform.y = transform_y / draft.canvas_config["height"]
            
            # 添加动画
            in_anim = caption.get("in_animation", "")
            out_anim = caption.get("out_animation", "")
            loop_anim = caption.get("loop_animation", "")
            
            if in_anim or out_anim or loop_anim:
                animation = draft.create_text_animation(in_anim, out_anim, loop_anim)
                segment.extra_material_refs.append(animation.id)
                
                # 设置动画时长
                for anim in animation.animations:
                    if anim.type == "in" and caption.get("in_animation_duration"):
                        anim.duration = caption["in_animation_duration"]
                    elif anim.type == "out" and caption.get("out_animation_duration"):
                        anim.duration = caption["out_animation_duration"]
                    elif anim.type == "loop" and caption.get("loop_animation_duration"):
                        anim.duration = caption["loop_animation_duration"]
            
            text_ids.append(text_material.id)
            segment_ids.append(segment.id)
            segment_infos.append({
                "id": segment.id,
                "start": start,
                "end": caption["end"]
            })
        
        # 保存草稿
        draft_content = encrypt_and_encode(draft.to_json())
        result = save_draft_to_oss(draft_content, oss_url)
        
        return json.dumps({
            "success": True,
            "draft_url": result["draft_url"],
            "track_id": track.id,
            "text_ids": text_ids,
            "segment_ids": segment_ids,
            "segment_infos": segment_infos,
            "message": f"✅ 成功添加 {len(caption_list)} 条字幕"
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)


# ============================================================================
# 音频时间线工具
# ============================================================================

@tool
def get_audio_timelines(mp3_urls: List[str]) -> str:
    """
    根据音频文件获取时间线
    
    自动解析每个音频文件的时长，生成连续的时间线。
    
    Args:
        mp3_urls: 音频URL列表
        
    Returns:
        包含 timelines 和 all_timelines 的 JSON 结果
        - timelines: 每个音频的时间线 [{start, end}, ...]
        - all_timelines: 总时间线 [{start: 0, end: 总时长}]
    """
    import httpx
    from mutagen.mp3 import MP3
    from mutagen import MutagenError
    import io
    
    timelines = []
    all_duration = 0
    
    try:
        for mp3_url in mp3_urls:
            # 下载音频文件
            response = httpx.get(mp3_url, timeout=60, follow_redirects=True)
            response.raise_for_status()
            
            # 解析音频时长
            audio_data = io.BytesIO(response.content)
            try:
                audio = MP3(audio_data)
                duration_seconds = audio.info.length
            except MutagenError:
                # 如果 MP3 解析失败，尝试使用通用方法
                from mutagen import File
                audio_data.seek(0)
                audio = File(audio_data)
                if audio and audio.info:
                    duration_seconds = audio.info.length
                else:
                    # 默认 5 秒
                    duration_seconds = 5.0
            
            # 转换为微秒
            duration = int(duration_seconds * 1_000_000)
            
            start = all_duration
            end = all_duration + duration
            
            timelines.append({
                "start": start,
                "end": end,
            })
            
            all_duration = end
        
        all_timelines = [{
            "start": 0,
            "end": int(all_duration)
        }]
        
        return json.dumps({
            "success": True,
            "timelines": timelines,
            "all_timelines": all_timelines,
            "total_duration": all_duration,
            "total_duration_seconds": all_duration / 1_000_000,
            "audio_count": len(mp3_urls),
            "message": f"✅ 成功解析 {len(mp3_urls)} 个音频，总时长 {all_duration / 1_000_000:.2f} 秒"
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)


# ============================================================================
# 特效工具
# ============================================================================

@tool
def build_effect_infos(
    effects: List[str],
    timelines: List[Dict[str, int]]
) -> str:
    """
    构建特效信息数组
    
    Args:
        effects: 特效名称列表（剪映内置特效名称）
        timelines: 时间轴列表，每项包含 start 和 end（单位：微秒）
        
    Returns:
        特效信息 JSON 字符串
    """
    infos = []
    
    for index, timeline in enumerate(timelines):
        item = {
            "effect_title": effects[index] if index < len(effects) else "",
            "start": timeline["start"],
            "end": timeline["end"],
        }
        infos.append(item)
    
    return json.dumps({"infos": infos}, ensure_ascii=False)


@tool
def add_effects_to_draft(
    draft_url: str,
    effect_infos: str
) -> str:
    """
    将特效添加到草稿
    
    Args:
        draft_url: 草稿URL
        effect_infos: 特效信息JSON（由 build_effect_infos 生成）
        
    Returns:
        操作结果
    """
    try:
        # 解析草稿URL
        oss_url = extract_oss_url(draft_url)
        
        # 获取并解密草稿
        encrypted_content = fetch_draft_content(oss_url)
        draft_json = decode_and_decrypt(encrypted_content)
        draft = Draft.from_json(draft_json)
        
        # 解析特效信息
        infos_data = json.loads(effect_infos)
        effect_list = infos_data.get("infos", infos_data) if isinstance(infos_data, dict) else infos_data
        
        # 添加特效轨道
        track = draft.add_track(TrackTypes.EFFECT)
        
        effect_ids = []
        segment_ids = []
        
        for effect_info in effect_list:
            # 创建特效素材
            effect = draft.create_video_effect(effect_info["effect_title"])
            
            # 添加片段
            start = effect_info["start"]
            duration = effect_info["end"] - effect_info["start"]
            segment = track.add_segment(effect.id, start, duration)
            
            effect_ids.append(effect.id)
            segment_ids.append(segment.id)
        
        # 保存草稿
        draft_content = encrypt_and_encode(draft.to_json())
        result = save_draft_to_oss(draft_content, oss_url)
        
        return json.dumps({
            "success": True,
            "draft_url": result["draft_url"],
            "track_id": track.id,
            "effect_ids": effect_ids,
            "segment_ids": segment_ids,
            "message": f"✅ 成功添加 {len(effect_list)} 个特效"
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)


# ============================================================================
# 关键帧工具
# ============================================================================

@tool
def build_keyframe_infos(
    segment_infos: List[Dict[str, Any]],
    ctype: str,
    offsets: str,
    values: str,
    width: Optional[int] = None,
    height: Optional[int] = None
) -> str:
    """
    构建关键帧信息数组
    
    用于创建动画效果，如位移、旋转、缩放、透明度变化等。
    
    Args:
        segment_infos: 片段信息列表，每项包含 id, start, end
        ctype: 关键帧类型，可选值：
            - KFTypePositionX: X轴位移（需要提供width）
            - KFTypePositionY: Y轴位移（需要提供height）
            - KFTypeRotation: 旋转（0-360度）
            - UNIFORM_SCALE: 缩放（0.01-5）
            - KFTypeAlpha: 透明度（0-1）
        offsets: 时间偏移百分比，用|分隔，如 "0|50|100" 表示开始、中间、结束
        values: 对应的值，用|分隔，如 "0|100|0"
        width: 画布宽度（KFTypePositionX 时必须）
        height: 画布高度（KFTypePositionY 时必须）
        
    Returns:
        关键帧信息 JSON 字符串
    """
    # 验证 ctype
    valid_ctypes = ['KFTypePositionX', 'KFTypePositionY', 'KFTypeRotation', 'UNIFORM_SCALE', 'KFTypeAlpha']
    if ctype not in valid_ctypes:
        return json.dumps({
            "success": False,
            "error": f"ctype 参数无效，必须是: {', '.join(valid_ctypes)}"
        }, ensure_ascii=False)
    
    # 数据校验
    if ctype == 'KFTypePositionX' and not width:
        return json.dumps({
            "success": False,
            "error": "KFTypePositionX 类型必须提供 width 参数"
        }, ensure_ascii=False)
    
    if ctype == 'KFTypePositionY' and not height:
        return json.dumps({
            "success": False,
            "error": "KFTypePositionY 类型必须提供 height 参数"
        }, ensure_ascii=False)
    
    keys = []
    offset_list = [int(x) for x in offsets.split('|')]
    value_list = [float(x) for x in values.split('|')]
    
    for info in segment_infos:
        segment_len = info["end"] - info["start"]
        
        for i, offset_percent in enumerate(offset_list):
            value = value_list[i] if i < len(value_list) else 0
            
            item = {
                "offset": int(offset_percent / 100 * segment_len),
                "property": ctype,
                "segment_id": info["id"],
                "value": 0
            }
            
            if ctype == 'KFTypePositionX':
                item["value"] = value / width
            elif ctype == 'KFTypePositionY':
                item["value"] = value / height
            elif ctype == 'KFTypeRotation':
                # 旋转值 0-360
                item["value"] = max(0, min(360, value))
            elif ctype == 'UNIFORM_SCALE':
                # 缩放值 0.01-5
                item["value"] = max(0.01, min(5, value))
            elif ctype == 'KFTypeAlpha':
                # 透明度 0-1
                item["value"] = max(0, min(1, value))
            
            keys.append(item)
    
    return json.dumps({"keyframes": keys}, ensure_ascii=False)


@tool
def add_keyframes_to_draft(
    draft_url: str,
    keyframe_infos: str
) -> str:
    """
    将关键帧添加到草稿中的片段
    
    Args:
        draft_url: 草稿URL
        keyframe_infos: 关键帧信息JSON（由 build_keyframe_infos 生成）
        
    Returns:
        操作结果
    """
    try:
        # 解析草稿URL
        oss_url = extract_oss_url(draft_url)
        
        # 获取并解密草稿
        encrypted_content = fetch_draft_content(oss_url)
        draft_json = decode_and_decrypt(encrypted_content)
        draft = Draft.from_json(draft_json)
        
        # 解析关键帧信息
        infos_data = json.loads(keyframe_infos)
        keyframes = infos_data.get("keyframes", infos_data) if isinstance(infos_data, dict) else infos_data
        
        # 添加关键帧到对应片段
        added_count = 0
        for kf in keyframes:
            segment = draft.get_segment_by_id(kf["segment_id"])
            if segment:
                segment.add_keyframe(kf["property"], kf["offset"], kf["value"])
                added_count += 1
        
        # 保存草稿
        draft_content = encrypt_and_encode(draft.to_json())
        result = save_draft_to_oss(draft_content, oss_url)
        
        return json.dumps({
            "success": True,
            "draft_url": result["draft_url"],
            "keyframes_added": added_count,
            "message": f"✅ 成功添加 {added_count} 个关键帧"
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)


# ============================================================================
# 时间线工具
# ============================================================================

@tool
def generate_timelines(
    num: int,
    duration: int,
    start: int = 0,
    split_type: int = 0
) -> str:
    """
    生成时间线数组
    
    根据数量和总时长自动生成时间线，支持平均分配和随机分配两种模式。
    
    Args:
        num: 分段数量（正整数）
        duration: 总时长（微秒，1秒=1000000）
        start: 起始时间（微秒），默认 0
        split_type: 分配模式，0=平均分配（默认），1=随机分配
        
    Returns:
        包含 timelines 和 all_timelines 的 JSON 结果
    """
    # 参数校验
    if num <= 0 or not isinstance(num, int):
        return json.dumps({
            "success": False,
            "error": "num 必须是正整数"
        }, ensure_ascii=False)
    
    if duration <= 0:
        return json.dumps({
            "success": False,
            "error": "duration 必须是正数"
        }, ensure_ascii=False)
    
    segments = []
    
    if split_type == 0:
        # 平均分配模式
        segment_length = duration / num
        for i in range(num):
            segments.append({
                "start": int(start + i * segment_length),
                "end": int(start + (i + 1) * segment_length)
            })
    else:
        # 随机分配模式
        import random
        points = sorted([random.random() * duration for _ in range(num - 1)])
        
        previous = 0
        for point in points:
            segments.append({
                "start": int(start + previous),
                "end": int(start + point)
            })
            previous = point
        segments.append({
            "start": int(start + previous),
            "end": int(start + duration)
        })
    
    all_timelines = [{
        "start": start,
        "end": start + duration
    }]
    
    return json.dumps({
        "success": True,
        "timelines": segments,
        "all_timelines": all_timelines,
        "num": num,
        "duration": duration,
        "duration_seconds": duration / 1_000_000,
        "split_type": "平均分配" if split_type == 0 else "随机分配",
        "message": f"✅ 成功生成 {num} 个时间段，总时长 {duration / 1_000_000:.2f} 秒"
    }, ensure_ascii=False, indent=2)


# ============================================================================
# 保存草稿工具
# ============================================================================

@tool
def save_draft_to_tos(
    draft_url: str,
    user_id: Optional[str] = None
) -> str:
    """
    保存草稿到火山云 TOS（最终保存）
    
    将草稿从临时 OSS 存储迁移到火山云 TOS 永久存储，并记录到服务器。
    
    Args:
        draft_url: 草稿URL
        user_id: 用户ID（可选，用于关联用户）
        
    Returns:
        包含新 draft_url 的结果
    """
    import uuid
    import httpx
    import tos
    
    # TOS 配置
    TOS_CONFIG = {
        "access_key_id": "REDACTED_VOLCENGINE_ACCESS_KEY_ID",
        "access_key_secret": "REDACTED_VOLCENGINE_ACCESS_KEY_SECRET",
        "region": "cn-guangzhou",
        "endpoint": "tos-cn-guangzhou.volces.com",
        "bucket": "jy-json",
    }
    
    try:
        # 解析草稿URL
        oss_url = extract_oss_url(draft_url)
        
        # 获取草稿内容（已加密）
        encrypted_content = fetch_draft_content(oss_url)
        
        # 生成新的文件名
        draft_id = str(uuid.uuid4())
        file_name = f"0925/draft/{draft_id}.json"
        
        # 创建 TOS 客户端
        tos_client = tos.TosClientV2(
            ak=TOS_CONFIG["access_key_id"],
            sk=TOS_CONFIG["access_key_secret"],
            endpoint=TOS_CONFIG["endpoint"],
            region=TOS_CONFIG["region"],
        )
        
        # 上传到 TOS
        tos_client.put_object(
            bucket=TOS_CONFIG["bucket"],
            key=file_name,
            content=encrypted_content.encode('utf-8'),
        )
        
        # 构建新的 URL
        tos_url = f"https://{TOS_CONFIG['bucket']}.{TOS_CONFIG['endpoint']}/{file_name}"
        new_draft_url = f"https://ts.fyshark.com/#/cozeToJianyin?drafId={tos_url}"
        
        # 调用 API 记录草稿
        if user_id:
            try:
                response = httpx.post(
                    "https://ts-api.fyshark.com/api/save_draft_record",
                    json={
                        "draft_id": draft_id,
                        "user_id": user_id,
                        "password": "3471qwn"
                    },
                    headers={
                        "accept": "application/json",
                        "Content-Type": "application/json"
                    },
                    timeout=30
                )
                response.raise_for_status()
            except Exception:
                # 记录失败不影响主流程
                pass
        
        return json.dumps({
            "success": True,
            "draft_url": new_draft_url,
            "tos_url": tos_url,
            "draft_id": draft_id,
            "user_id": user_id,
            "message": f"✅ 草稿已保存到 TOS，ID: {draft_id}"
        }, ensure_ascii=False, indent=2)
        
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)


# ============================================================================
# 工具列表
# ============================================================================

DRAFT_TOOLS = [
    # 草稿管理
    create_draft,
    save_draft_to_tos,
    # 时间线
    generate_timelines,
    # 图片
    build_image_infos,
    add_images_to_draft,
    # 视频
    build_video_infos,
    add_videos_to_draft,
    # 音频
    build_audio_infos,
    add_audios_to_draft,
    get_audio_timelines,
    # 字幕
    build_caption_infos,
    add_captions_to_draft,
    # 特效
    build_effect_infos,
    add_effects_to_draft,
    # 关键帧
    build_keyframe_infos,
    add_keyframes_to_draft,
]
