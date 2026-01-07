# -*- coding: utf-8 -*-
"""
Sora2 Video Agent 工具集

提供 LangChain Tool 格式的视频生成工具
"""

import os
import json
import time
import requests
from typing import Optional, Dict, Any
from pathlib import Path

try:
    from langchain_core.tools import tool
except ImportError:
    def tool(func=None, **_kwargs):
        if func is None:
            def decorator(f):
                return f
            return decorator
        return func

# 加载环境变量
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


# ============================================================================
# 配置
# ============================================================================

SORA2_API_URL = os.environ.get("SORA2_API_URL", "https://api.dyuapi.com/v1/videos")
SORA2_API_KEY = os.environ.get("SORA2_API_KEY", "")


def _get_headers(content_type: str = "application/json") -> Dict[str, str]:
    """获取请求头"""
    headers = {"Authorization": f"Bearer {SORA2_API_KEY}"}
    if content_type:
        headers["Content-Type"] = content_type
    return headers


def _make_request(data: Dict[str, Any], method: str = "POST") -> Dict[str, Any]:
    """发送 JSON 请求"""
    if not SORA2_API_KEY:
        return {"success": False, "error": "未设置 SORA2_API_KEY 环境变量"}
    
    try:
        response = requests.post(
            SORA2_API_URL,
            headers=_get_headers(),
            json=data,
            timeout=300,
        )
        response.raise_for_status()
        return {"success": True, "data": response.json()}
    except requests.exceptions.Timeout:
        return {"success": False, "error": "请求超时"}
    except requests.exceptions.HTTPError as e:
        error_msg = f"HTTP 错误: {e.response.status_code}"
        try:
            error_detail = e.response.json()
            error_msg += f" - {json.dumps(error_detail, ensure_ascii=False)}"
        except Exception:
            error_msg += f" - {e.response.text[:200]}"
        return {"success": False, "error": error_msg}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _make_form_request(data: Dict[str, Any], files: Optional[Dict] = None) -> Dict[str, Any]:
    """发送 multipart/form-data 请求"""
    if not SORA2_API_KEY:
        return {"success": False, "error": "未设置 SORA2_API_KEY 环境变量"}
    
    try:
        headers = {"Authorization": f"Bearer {SORA2_API_KEY}"}
        response = requests.post(
            SORA2_API_URL,
            headers=headers,
            data=data,
            files=files,
            timeout=300,
        )
        response.raise_for_status()
        return {"success": True, "data": response.json()}
    except requests.exceptions.Timeout:
        return {"success": False, "error": "请求超时"}
    except requests.exceptions.HTTPError as e:
        error_msg = f"HTTP 错误: {e.response.status_code}"
        try:
            error_detail = e.response.json()
            error_msg += f" - {json.dumps(error_detail, ensure_ascii=False)}"
        except Exception:
            error_msg += f" - {e.response.text[:200]}"
        return {"success": False, "error": error_msg}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _is_local_path(path: str) -> bool:
    """判断是否为本地文件路径"""
    if not path:
        return False
    if path.startswith("http://") or path.startswith("https://"):
        return False
    return True


# ============================================================================
# LangChain Tools
# ============================================================================

@tool
def sora2_text_to_video(
    prompt: str,
    model: str = "sora2-portrait",
    style: str = "",
    storyboard: bool = False,
    trim: bool = False,
) -> str:
    """
    Sora2 文生视频 - 根据文字描述生成视频
    
    Args:
        prompt: 视频描述提示词，描述你想要生成的视频内容
        model: 模型名称，可选:
               - "sora2-landscape" (横屏10秒)
               - "sora2-portrait" (竖屏10秒，默认)
               - "sora2-landscape-15s" (横屏15秒)
               - "sora2-portrait-15s" (竖屏15秒)
               - "sora2-pro-landscape-25s" (横屏25秒)
               - "sora2-pro-portrait-25s" (竖屏25秒)
               - "sora2-pro-portrait-hd-15s" (竖屏15秒 高清)
               - "sora2-pro-landscape-hd-15s" (横屏15秒 高清)
        style: 视频风格，可选:
               - "anime" (动漫风格)
               - "festive" (节日风格)
               - "cinematic" (电影风格)
               - "realistic" (写实风格)
               - 留空使用默认风格
        storyboard: 是否启用故事板模式，用于多镜头视频
        trim: 是否删除首帧
        
    Returns:
        JSON格式结果，包含任务ID等信息
        
    Example:
        >>> sora2_text_to_video("可爱的狗狗在公园里奔跑", style="anime")
    """
    data = {
        "prompt": prompt,
        "model": model,
    }
    if style:
        data["style"] = style
    if storyboard:
        data["storyboard"] = True
    if trim:
        data["trim"] = True
    
    result = _make_request(data)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def sora2_image_to_video(
    prompt: str,
    image_source: str,
    model: str = "sora2-portrait",
    style: str = "",
    storyboard: bool = False,
    trim: bool = False,
) -> str:
    """
    Sora2 图生视频 - 根据图片和描述生成视频
    
    支持网络 URL 或本地文件路径作为图片来源。
    
    Args:
        prompt: 视频描述提示词
        image_source: 图片来源，可以是:
                     - 网络URL (如 "https://example.com/image.png")
                     - 本地文件路径 (如 "/path/to/image.png")
        model: 模型名称:
               - "sora2-landscape" (横屏10秒)
               - "sora2-portrait" (竖屏10秒，默认)
               - "sora2-landscape-15s" (横屏15秒)
               - "sora2-portrait-15s" (竖屏15秒)
               - "sora2-pro-landscape-25s" (横屏25秒)
               - "sora2-pro-portrait-25s" (竖屏25秒)
               - "sora2-pro-portrait-hd-15s" (竖屏15秒 高清)
               - "sora2-pro-landscape-hd-15s" (横屏15秒 高清)
        style: 视频风格 ("anime", "festive", "cinematic", "realistic")
        storyboard: 是否启用故事板模式
        trim: 是否删除首帧
        
    Returns:
        JSON格式结果
        
    Example:
        >>> sora2_image_to_video("让图片中的人物动起来", "https://example.com/photo.jpg")
    """
    if _is_local_path(image_source):
        # 本地文件 - 使用 form-data
        path = Path(image_source)
        if not path.exists():
            return json.dumps({"success": False, "error": f"文件不存在: {image_source}"})
        
        form_data = {
            "prompt": prompt,
            "model": model,
        }
        if style:
            form_data["style"] = style
        if storyboard:
            form_data["storyboard"] = "true"
        if trim:
            form_data["trim"] = "true"
        
        try:
            with open(path, "rb") as f:
                files = {"input_reference": (path.name, f, "image/png")}
                result = _make_form_request(form_data, files)
        except Exception as e:
            result = {"success": False, "error": str(e)}
    else:
        # URL - 使用 JSON
        data = {
            "prompt": prompt,
            "image_url": image_source,
            "model": model,
        }
        if style:
            data["style"] = style
        if storyboard:
            data["storyboard"] = True
        if trim:
            data["trim"] = True
        
        result = _make_request(data)
    
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def sora2_remix_video(
    prompt: str,
    remix_id: str,
    model: str = "sora2-portrait",
    style: str = "",
    storyboard: bool = False,
    image_source: str = "",
    trim: bool = False,
) -> str:
    """
    Sora2 Remix 二创视频 - 基于已有视频进行二次创作
    
    可以对之前生成的视频进行修改、融合新元素。
    
    Args:
        prompt: 二创描述，说明如何修改原视频
        remix_id: 原视频的 remix ID (格式如 "s_6934db54695c81918dde2c2531a2ae9f")
                 可以从之前生成的视频结果中获取
        model: 模型名称:
               - "sora2-landscape" (横屏10秒)
               - "sora2-portrait" (竖屏10秒，默认)
               - "sora2-landscape-15s" (横屏15秒)
               - "sora2-portrait-15s" (竖屏15秒)
               - "sora2-pro-landscape-25s" (横屏25秒)
               - "sora2-pro-portrait-25s" (竖屏25秒)
               - "sora2-pro-portrait-hd-15s" (竖屏15秒 高清)
               - "sora2-pro-landscape-hd-15s" (横屏15秒 高清)
        style: 视频风格
        storyboard: 是否启用故事板模式
        image_source: 可选的图片来源，用于图生视频 remix
        trim: 是否删除首帧
        
    Returns:
        JSON格式结果
        
    Example:
        >>> sora2_remix_video("加入烟花效果", "s_xxx", style="festive")
    """
    if image_source:
        # 带图片的 Remix
        if _is_local_path(image_source):
            path = Path(image_source)
            if not path.exists():
                return json.dumps({"success": False, "error": f"文件不存在: {image_source}"})
            
            form_data = {
                "prompt": prompt,
                "remix": remix_id,
                "model": model,
            }
            if style:
                form_data["style"] = style
            if storyboard:
                form_data["storyboard"] = "true"
            if trim:
                form_data["trim"] = "true"
            
            try:
                with open(path, "rb") as f:
                    files = {"input_reference": (path.name, f, "image/png")}
                    result = _make_form_request(form_data, files)
            except Exception as e:
                result = {"success": False, "error": str(e)}
        else:
            data = {
                "prompt": prompt,
                "remix": remix_id,
                "image_url": image_source,
                "model": model,
            }
            if style:
                data["style"] = style
            if storyboard:
                data["storyboard"] = True
            if trim:
                data["trim"] = True
            result = _make_request(data)
    else:
        # 纯文本 Remix
        data = {
            "prompt": prompt,
            "remix": remix_id,
            "model": model,
        }
        if style:
            data["style"] = style
        if storyboard:
            data["storyboard"] = True
        
        result = _make_request(data)
    
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def sora2_storyboard_video(
    prompt: str,
    model: str = "sora2-portrait",
    style: str = "",
    image_source: str = "",
    video_id: str = "",
) -> str:
    """
    Sora2 故事板视频 - 使用故事板格式生成多镜头视频
    
    故事板格式允许你精确控制每个镜头的时长和内容。
    
    Args:
        prompt: 故事板格式的提示词，格式如下:
               "Shot 1:
               duration: 5s
               Scene: 远景，飞船降落。
               
               Shot 2:
               duration: 3s
               Scene: 特写，宇航员走出舱门。"
        model: 模型名称:
               - "sora2-landscape" (横屏10秒)
               - "sora2-portrait" (竖屏10秒，默认)
               - "sora2-landscape-15s" (横屏15秒)
               - "sora2-portrait-15s" (竖屏15秒)
               - "sora2-pro-landscape-25s" (横屏25秒)
               - "sora2-pro-portrait-25s" (竖屏25秒)
               - "sora2-pro-portrait-hd-15s" (竖屏15秒 高清)
               - "sora2-pro-landscape-hd-15s" (横屏15秒 高清)
        style: 视频风格
        image_source: 可选的参考图片 (URL 或本地路径)
        video_id: 可选的参考视频 ID
        
    Returns:
        JSON格式结果
        
    Example:
        >>> prompt = '''Shot 1:
        ... duration: 5s
        ... Scene: 日出时分，城市天际线。
        ... 
        ... Shot 2:
        ... duration: 3s
        ... Scene: 街道上行人匆匆。'''
        >>> sora2_storyboard_video(prompt, style="cinematic")
    """
    if image_source and _is_local_path(image_source):
        path = Path(image_source)
        if not path.exists():
            return json.dumps({"success": False, "error": f"文件不存在: {image_source}"})
        
        form_data = {
            "prompt": prompt,
            "model": model,
        }
        if style:
            form_data["style"] = style
        if video_id:
            form_data["video_id"] = video_id
        
        try:
            with open(path, "rb") as f:
                files = {"input_reference": (path.name, f, "image/png")}
                result = _make_form_request(form_data, files)
        except Exception as e:
            result = {"success": False, "error": str(e)}
    else:
        data = {
            "prompt": prompt,
            "model": model,
            "storyboard": True,
        }
        if style:
            data["style"] = style
        if image_source:
            data["image_url"] = image_source
        if video_id:
            data["video_id"] = video_id
        
        result = _make_request(data)
    
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def sora2_create_character(
    prompt: str,
    timestamps: str,
    character_video_id: str = "",
    video_url: str = "",
) -> str:
    """
    Sora2 角色创建 - 从视频中训练角色
    
    从已有视频中提取角色，用于后续视频生成时保持角色一致性。
    
    Args:
        prompt: 角色描述/名称，用于标识这个角色
        timestamps: 时间戳范围，格式如 "1,3" 表示第1秒到第3秒
                   注意：相隔时间不能大于3秒
        character_video_id: 需要训练的视频任务 ID 
                           (如 "video_ac587076-b36f-4854-ade8-8fdb4e255a48")
        video_url: 或者提供视频下载 URL (二选一)
        
    Returns:
        JSON格式结果，包含角色 ID
        
    Example:
        >>> sora2_create_character("主角小明", "1,3", character_video_id="video_xxx")
    """
    if not character_video_id and not video_url:
        return json.dumps({"success": False, "error": "必须提供 character_video_id 或 video_url"})
    
    data = {
        "prompt": prompt,
        "model": "character-training",
        "timestamps": timestamps,
    }
    
    if character_video_id:
        data["character"] = character_video_id
    elif video_url:
        data["url"] = video_url
    
    result = _make_request(data)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def sora2_query_task(task_id: str) -> str:
    """
    Sora2 任务查询 - 查询视频生成或角色训练任务的进度
    
    Args:
        task_id: 任务 ID，可以是:
                - 视频任务 ID (如 "video_xxx")
                - 角色任务 ID (如 "char_xxx")
        
    Returns:
        JSON格式结果，包含任务状态、进度、结果URL等
        
    Example:
        >>> sora2_query_task("video_ea9d08b8-a2bf-4171-97c3-6bb4a19f6971")
    """
    if not SORA2_API_KEY:
        return json.dumps({"success": False, "error": "未设置 SORA2_API_KEY 环境变量"})
    
    try:
        url = f"{SORA2_API_URL}/{task_id}"
        headers = {"Authorization": f"Bearer {SORA2_API_KEY}"}
        
        response = requests.get(url, headers=headers, timeout=60)
        response.raise_for_status()
        
        return json.dumps({"success": True, "data": response.json()}, ensure_ascii=False, indent=2)
    except requests.exceptions.HTTPError as e:
        error_msg = f"HTTP 错误: {e.response.status_code}"
        try:
            error_detail = e.response.json()
            error_msg += f" - {json.dumps(error_detail, ensure_ascii=False)}"
        except Exception:
            error_msg += f" - {e.response.text[:200]}"
        return json.dumps({"success": False, "error": error_msg}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)


@tool
def sora2_wait_for_task(
    task_id: str,
    timeout: int = 600,
    poll_interval: int = 10,
) -> str:
    """
    Sora2 等待任务完成 - 轮询等待视频生成完成
    
    会持续查询任务状态直到完成或超时。
    
    Args:
        task_id: 任务 ID
        timeout: 超时时间（秒），默认600秒（10分钟）
        poll_interval: 轮询间隔（秒），默认10秒
        
    Returns:
        JSON格式结果，包含最终状态和视频URL
        
    Example:
        >>> sora2_wait_for_task("video_xxx", timeout=300)
    """
    if not SORA2_API_KEY:
        return json.dumps({"success": False, "error": "未设置 SORA2_API_KEY 环境变量"})
    
    start_time = time.time()
    url = f"{SORA2_API_URL}/{task_id}"
    headers = {"Authorization": f"Bearer {SORA2_API_KEY}"}
    
    while time.time() - start_time < timeout:
        try:
            response = requests.get(url, headers=headers, timeout=60)
            response.raise_for_status()
            data = response.json()
            
            status = data.get("status", "").lower()
            
            if status in ("completed", "succeeded", "success"):
                return json.dumps({
                    "success": True,
                    "status": "completed",
                    "data": data,
                    "elapsed_time": round(time.time() - start_time, 1),
                }, ensure_ascii=False, indent=2)
            elif status in ("failed", "error"):
                return json.dumps({
                    "success": False,
                    "status": "failed",
                    "error": data.get("error", "任务失败"),
                    "data": data,
                }, ensure_ascii=False, indent=2)
            
            # 继续等待
            time.sleep(poll_interval)
            
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, ensure_ascii=False)
    
    return json.dumps({
        "success": False,
        "status": "timeout",
        "error": f"任务超时 ({timeout}秒)",
    }, ensure_ascii=False, indent=2)


# ============================================================================
# 工具列表
# ============================================================================

SORA2_VIDEO_TOOLS = [
    sora2_text_to_video,
    sora2_image_to_video,
    sora2_remix_video,
    sora2_storyboard_video,
    sora2_create_character,
    sora2_query_task,
    sora2_wait_for_task,
]

ALL_TOOLS = SORA2_VIDEO_TOOLS

__all__ = [
    "sora2_text_to_video",
    "sora2_image_to_video",
    "sora2_remix_video",
    "sora2_storyboard_video",
    "sora2_create_character",
    "sora2_query_task",
    "sora2_wait_for_task",
    "SORA2_VIDEO_TOOLS",
    "ALL_TOOLS",
]
