# -*- coding: utf-8 -*-
"""
Seedance Video Agent 工具集

提供 LangChain Tool 格式的视频生成工具，基于 FAL.ai 平台的字节跳动 Seedance 模型
"""

import os

# 禁用 LangSmith 追踪（避免速率限制错误）
os.environ.setdefault("LANGCHAIN_TRACING_V2", "false")
os.environ.setdefault("LANGSMITH_TRACING", "false")

import json
import time
import requests
from typing import Optional, Dict, Any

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

FAL_QUEUE_API_URL = "https://queue.fal.run"
FAL_API_KEY = (
    os.environ.get("TEST_API_KEY", "")
    or os.environ.get("FAL_KEY", "") 
    or os.environ.get("FAL_API_KEY", "")
)

# 模型端点 - Seedance 1.5 Pro (最高质量)
SEEDANCE_T2V_ENDPOINT = "fal-ai/bytedance/seedance/v1.5/pro/text-to-video"
SEEDANCE_I2V_ENDPOINT = "fal-ai/bytedance/seedance/v1.5/pro/image-to-video"

# 模型端点 - Seedance 1.0 Pro (标准质量，根据 fal.ai 文档)
SEEDANCE_V1_PRO_T2V_ENDPOINT = "fal-ai/bytedance/seedance/v1/pro/text-to-video"
SEEDANCE_V1_PRO_I2V_ENDPOINT = "fal-ai/bytedance/seedance/v1/pro/image-to-video"

# 模型端点 - Seedance 1.0 Pro Fast (快速版)
SEEDANCE_FAST_T2V_ENDPOINT = "fal-ai/bytedance/seedance/v1/pro/fast/text-to-video"
SEEDANCE_FAST_I2V_ENDPOINT = "fal-ai/bytedance/seedance/v1/pro/fast/image-to-video"

# 模型端点 - Seedance 1.0 Lite (轻量版)
SEEDANCE_LITE_T2V_ENDPOINT = "fal-ai/bytedance/seedance/v1/lite/text-to-video"
SEEDANCE_LITE_REF2V_ENDPOINT = "fal-ai/bytedance/seedance/v1/lite/reference-to-video"
SEEDANCE_LITE_I2V_ENDPOINT = "fal-ai/bytedance/seedance/v1/lite/image-to-video"

# ByteDance 请求 URL 前缀 (用于状态查询和结果获取)
BYTEDANCE_REQUESTS_BASE = "fal-ai/bytedance/requests"

# ============================================================================
# 图片生成端点 (Seedream 和 FLUX)
# ============================================================================

# Seedream v4 (ByteDance 最新图片生成模型)
SEEDREAM_V4_T2I_ENDPOINT = "fal-ai/bytedance/seedream/v4/text-to-image"

# FLUX Pro (高质量图片生成)
FLUX_PRO_T2I_ENDPOINT = "fal-ai/flux-pro/v1.1"
FLUX_DEV_T2I_ENDPOINT = "fal-ai/flux/dev"


# ============================================================================
# 辅助函数
# ============================================================================

def _get_headers() -> Dict[str, str]:
    """获取请求头"""
    return {
        "Authorization": f"Key {FAL_API_KEY}",
        "Content-Type": "application/json",
    }


def _submit_request(endpoint: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """提交请求到 FAL 队列"""
    if not FAL_API_KEY:
        return {"success": False, "error": "未设置 FAL_KEY 环境变量"}
    
    try:
        response = requests.post(
            f"{FAL_QUEUE_API_URL}/{endpoint}",
            headers=_get_headers(),
            json=data,
            timeout=60,
        )
        response.raise_for_status()
        result = response.json()
        
        request_id = result.get("request_id", "")
        if not request_id:
            return {"success": False, "error": "未获取到请求ID"}
        
        return {
            "success": True,
            "request_id": request_id,
            "status_url": result.get("status_url", ""),
            "response_url": result.get("response_url", ""),
        }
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


# ============================================================================
# 图片生成辅助函数
# ============================================================================

# 同步 API URL（直接运行，非队列模式）
FAL_RUN_API_URL = "https://fal.run"

def _run_sync_image(
    endpoint: str,
    data: Dict[str, Any],
    timeout: int = 120,
    max_retries: int = 3,
) -> Dict[str, Any]:
    """
    同步调用图片生成 API（直接运行模式，带重试机制）
    
    Args:
        endpoint: API 端点
        data: 请求数据
        timeout: 超时时间（秒）
        max_retries: 最大重试次数
        
    Returns:
        包含结果的字典，包含 images 列表
    """
    if not FAL_API_KEY:
        return {"success": False, "error": "未设置 FAL_KEY 环境变量"}
    
    # 使用 Session 增加连接稳定性
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    
    session = requests.Session()
    retry_strategy = Retry(
        total=max_retries,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    
    url = f"{FAL_RUN_API_URL}/{endpoint}"
    
    for attempt in range(max_retries):
        try:
            print(f"  正在生成图片..." + (f" (重试 {attempt + 1}/{max_retries})" if attempt > 0 else ""))
            start_time = time.time()
            
            response = session.post(
                url,
                headers=_get_headers(),
                json=data,
                timeout=timeout,
            )
            response.raise_for_status()
            result_data = response.json()
            
            # 提取图片URL
            images = result_data.get("images", [])
            image_urls = [img.get("url", "") for img in images if isinstance(img, dict)]
            
            elapsed = round(time.time() - start_time, 1)
            print(f"  [{elapsed}s] 图片生成完成!")
            
            return {
                "success": True,
                "status": "completed",
                "images": images,
                "image_urls": image_urls,
                "image_url": image_urls[0] if image_urls else "",
                "seed": result_data.get("seed"),
                "elapsed_time": elapsed,
            }
            
        except requests.exceptions.Timeout:
            if attempt < max_retries - 1:
                print(f"  请求超时，正在重试...")
                time.sleep(2)
                continue
            return {"success": False, "error": f"请求超时 ({timeout}秒)"}
        except requests.exceptions.SSLError as e:
            if attempt < max_retries - 1:
                print(f"  SSL 连接错误，正在重试...")
                time.sleep(2)
                continue
            return {"success": False, "error": f"SSL 连接错误: {str(e)[:100]}"}
        except requests.exceptions.HTTPError as e:
            error_msg = f"HTTP 错误: {e.response.status_code}"
            try:
                error_detail = e.response.json()
                error_msg += f" - {json.dumps(error_detail, ensure_ascii=False)}"
            except Exception:
                error_msg += f" - {e.response.text[:200]}"
            return {"success": False, "error": error_msg}
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"  发生错误，正在重试: {str(e)[:50]}")
                time.sleep(2)
                continue
            return {"success": False, "error": str(e)}
    
    return {"success": False, "error": "达到最大重试次数"}


# ============================================================================
# 图片生成工具 (Text-to-Image Tools)
# ============================================================================

@tool
def seedream_text_to_image(
    prompt: str,
    image_size: str = "landscape_16_9",
    num_images: int = 1,
    enable_safety_checker: bool = True,
    enhance_prompt_mode: str = "standard",
    timeout: int = 120,
) -> str:
    """
    Seedream v4 文生图 - 使用 ByteDance Seedream 4.0 生成高质量图片
    
    这是字节跳动最新的图片生成模型，支持中英文双语提示词，
    特别擅长人物肖像、场景渲染和文字生成。
    
    [WARN]️ 重要：当用户需要创建视频时，应该先使用此工具生成图片，
    然后使用图生视频工具将图片转换为视频。这样可以获得更好的角色一致性。
    
    Args:
        prompt: 图片描述提示词，支持中英文，建议详细描述主体、风格、光影等
               例如: "A fashionable young woman with vibrant red hair, street style outfit"
        image_size: 图片尺寸 - 
                   "square_hd" (1024x1024), 
                   "square" (512x512),
                   "portrait_4_3" (竖版4:3),
                   "portrait_16_9" (竖版16:9，适合短视频),
                   "landscape_4_3" (横版4:3),
                   "landscape_16_9" (横版16:9，适合视频)
        num_images: 生成图片数量，默认1张
        enable_safety_checker: 是否启用安全检查
        enhance_prompt_mode: 提示词增强模式 - "standard"(高质量) 或 "fast"(快速)
        timeout: 超时时间（秒）
        
    Returns:
        JSON格式结果，包含 image_url 图片地址，用于后续图生视频
        
    Example:
        >>> seedream_text_to_image("A fashionable young woman with red hair, modern street style")
    """
    data = {
        "prompt": prompt,
        "image_size": image_size,
        "num_images": num_images,
        "enable_safety_checker": enable_safety_checker,
        "enhance_prompt_mode": enhance_prompt_mode,
    }
    
    result = _run_sync_image(SEEDREAM_V4_T2I_ENDPOINT, data, timeout=timeout)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def flux_pro_text_to_image(
    prompt: str,
    image_size: str = "landscape_16_9",
    num_images: int = 1,
    enable_safety_checker: bool = True,
    timeout: int = 120,
) -> str:
    """
    FLUX Pro 1.1 文生图 - 使用 Black Forest Labs FLUX 生成高质量图片
    
    FLUX 是业界领先的图片生成模型，以高保真度和精确的细节著称。
    
    [WARN]️ 重要：当用户需要创建视频时，应该先使用此工具或 seedream_text_to_image 生成图片，
    然后使用图生视频工具将图片转换为视频。
    
    Args:
        prompt: 图片描述提示词，建议使用详细的英文描述
        image_size: 图片尺寸 - 
                   "square_hd", "square", 
                   "portrait_4_3", "portrait_16_9",
                   "landscape_4_3", "landscape_16_9"
        num_images: 生成图片数量
        enable_safety_checker: 是否启用安全检查
        timeout: 超时时间（秒）
        
    Returns:
        JSON格式结果，包含 image_url 图片地址
        
    Example:
        >>> flux_pro_text_to_image("A stunning portrait of a woman with red hair")
    """
    data = {
        "prompt": prompt,
        "image_size": image_size,
        "num_images": num_images,
        "safety_tolerance": "5" if not enable_safety_checker else "2",
    }
    
    result = _run_sync_image(FLUX_PRO_T2I_ENDPOINT, data, timeout=timeout)
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
# LangChain Tools
# ============================================================================

@tool
def seedance_text_to_video(
    prompt: str,
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
    duration: str = "5",
    generate_audio: bool = True,
    enable_safety_checker: bool = True,
) -> str:
    """
    Seedance 文生视频 - 根据文字描述生成视频
    
    使用 ByteDance Seedance 1.5 Pro 模型，质量高，适合最终输出。
    
    Args:
        prompt: 视频描述提示词，建议使用详细的英文描述
        aspect_ratio: 宽高比 - "16:9"(横屏), "9:16"(竖屏), "1:1"(正方形)
        resolution: 分辨率 - "480p", "720p", "1080p"
        duration: 视频时长 - "5"(5秒), "10"(10秒)
        generate_audio: 是否生成音频
        enable_safety_checker: 是否启用安全检查
        
    Returns:
        JSON格式结果，包含 request_id 用于后续查询
        
    Example:
        >>> seedance_text_to_video("A cute dog running in the park", aspect_ratio="16:9")
    """
    data = {
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
        "duration": duration,
        "generate_audio": generate_audio,
        "enable_safety_checker": enable_safety_checker,
    }
    
    result = _submit_request(SEEDANCE_T2V_ENDPOINT, data)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_image_to_video(
    image_url: str,
    prompt: str,
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
    duration: str = "5",
    generate_audio: bool = True,
    enable_safety_checker: bool = True,
) -> str:
    """
    Seedance 图生视频 - 根据图片和描述生成视频
    
    使用 ByteDance Seedance 1.5 Pro 模型，让静态图片"动起来"。
    
    Args:
        image_url: 输入图片的 URL（可以是公开 URL 或 base64 数据 URI）
        prompt: 视频描述提示词，描述希望图片如何运动
        aspect_ratio: 宽高比 - "16:9"(横屏), "9:16"(竖屏), "1:1"(正方形)
        resolution: 分辨率 - "480p", "720p", "1080p"
        duration: 视频时长 - "5"(5秒), "10"(10秒)
        generate_audio: 是否生成音频
        enable_safety_checker: 是否启用安全检查
        
    Returns:
        JSON格式结果，包含 request_id 用于后续查询
        
    Example:
        >>> seedance_image_to_video("https://example.com/image.jpg", "The person starts walking forward")
    """
    data = {
        "image_url": image_url,
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
        "duration": duration,
        "generate_audio": generate_audio,
        "enable_safety_checker": enable_safety_checker,
    }
    
    result = _submit_request(SEEDANCE_I2V_ENDPOINT, data)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_fast_text_to_video(
    prompt: str,
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
    duration: str = "5",
) -> str:
    """
    Seedance 快速文生视频 - 根据文字描述快速生成视频
    
    使用 ByteDance Seedance 1.0 Pro Fast 模型，生成速度更快，适合快速迭代和预览。
    
    Args:
        prompt: 视频描述提示词，建议使用详细的英文描述
        aspect_ratio: 宽高比 - "16:9"(横屏), "9:16"(竖屏), "1:1"(正方形)
        resolution: 分辨率 - "480p", "720p", "1080p"
        duration: 视频时长 - "5"(5秒), "10"(10秒)
        
    Returns:
        JSON格式结果，包含 request_id 用于后续查询
        
    Example:
        >>> seedance_fast_text_to_video("A beautiful sunset over the ocean")
    """
    data = {
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
        "duration": duration,
    }
    
    result = _submit_request(SEEDANCE_FAST_T2V_ENDPOINT, data)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_fast_image_to_video(
    image_url: str,
    prompt: str,
    preserve_aspect_ratio: bool = True,
) -> str:
    """
    Seedance 快速图生视频 - 根据图片和描述快速生成视频
    
    使用 ByteDance Seedance 1.0 Pro Fast 模型，生成速度更快。
    
    Args:
        image_url: 输入图片的 URL（可以是公开 URL 或 base64 数据 URI）
        prompt: 视频描述提示词，描述希望图片如何运动
        preserve_aspect_ratio: 是否保留输入图像的原始宽高比
        
    Returns:
        JSON格式结果，包含 request_id 用于后续查询
        
    Example:
        >>> seedance_fast_image_to_video("https://example.com/photo.jpg", "Gentle wind blowing through")
    """
    data = {
        "image_url": image_url,
        "prompt": prompt,
    }
    
    if preserve_aspect_ratio:
        data["preserve_aspect_ratio"] = True
    
    result = _submit_request(SEEDANCE_FAST_I2V_ENDPOINT, data)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_v1_pro_image_to_video(
    image_url: str,
    prompt: str,
    preserve_aspect_ratio: bool = True,
) -> str:
    """
    Seedance 1.0 Pro 图生视频 - 根据图片和文本提示生成视频
    
    使用 ByteDance Seedance 1.0 Pro 模型，根据文档中描述的端点。
    根据文本描述为图像添加动画效果，支持保留原始宽高比。
    
    Args:
        image_url: 输入图片的 URL（可以是公开 URL 或 base64 数据 URI）
        prompt: 视频描述提示词，描述希望图片如何运动。
                例如: "A skier glides over fresh snow, joyously smiling while kicking up large clouds of snow as he turns."
        preserve_aspect_ratio: 是否保留输入图像的原始宽高比，默认为 True
        
    Returns:
        JSON格式结果，包含 request_id 用于后续查询
        
    Example:
        >>> seedance_v1_pro_image_to_video(
        ...     "https://storage.googleapis.com/falserverless/example_inputs/seedance_pro_i2v_img.jpg",
        ...     "A skier glides over fresh snow, accelerating gradually down the slope"
        ... )
    """
    data = {
        "image_url": image_url,
        "prompt": prompt,
    }
    
    if preserve_aspect_ratio:
        data["preserve_aspect_ratio"] = True
    
    result = _submit_request(SEEDANCE_V1_PRO_I2V_ENDPOINT, data)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_v1_pro_text_to_video(
    prompt: str,
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
    duration: str = "5",
) -> str:
    """
    Seedance 1.0 Pro 文生视频 - 根据文字描述生成视频
    
    使用 ByteDance Seedance 1.0 Pro 模型，生成更稳定的视频。
    
    Args:
        prompt: 视频描述提示词，建议使用详细的英文描述
        aspect_ratio: 宽高比 - "16:9"(横屏), "9:16"(竖屏), "1:1"(正方形)
        resolution: 分辨率 - "480p", "720p", "1080p"
        duration: 视频时长 - "5"(5秒), "10"(10秒)
        
    Returns:
        JSON格式结果，包含 request_id 用于后续查询
        
    Example:
        >>> seedance_v1_pro_text_to_video("A beautiful sunset over the ocean", aspect_ratio="16:9")
    """
    data = {
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
        "duration": duration,
    }
    
    result = _submit_request(SEEDANCE_V1_PRO_T2V_ENDPOINT, data)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_lite_text_to_video(
    prompt: str,
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
    duration: str = "5",
) -> str:
    """
    Seedance 1.0 Lite 文生视频 - 快速高效地根据文本提示生成视频
    
    使用 ByteDance Seedance 1.0 Lite 模型，根据文本提示生成高质量视频。
    这是一款快速高效的模型，支持多种宽高比、分辨率和时长。
    
    Args:
        prompt: 视频描述提示词，建议使用详细的英文描述
                例如: "A little dog is running in the sunshine. The camera follows the dog as it plays in a garden."
        aspect_ratio: 宽高比 - "16:9"(横屏), "9:16"(竖屏), "1:1"(正方形)
        resolution: 分辨率 - "480p", "720p", "1080p"
        duration: 视频时长 - "5"(5秒), "10"(10秒)
        
    Returns:
        JSON格式结果，包含 request_id 用于后续查询
        
    Example:
        >>> seedance_lite_text_to_video(
        ...     prompt="A little dog is running in the sunshine. The camera follows the dog as it plays in a garden.",
        ...     aspect_ratio="16:9",
        ...     resolution="720p",
        ...     duration="5"
        ... )
    """
    data = {
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
        "duration": duration,
    }
    
    result = _submit_request(SEEDANCE_LITE_T2V_ENDPOINT, data)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_lite_reference_to_video(
    prompt: str,
    reference_image_urls: list[str],
) -> str:
    """
    Seedance 1.0 Lite 参考图生视频 - 根据参考图片和文本提示生成视频
    
    使用 ByteDance Seedance 1.0 Lite 模型，提供参考图片和文本描述来生成视频。
    模型会以图像为参考，根据文本描述生成视频内容。
    
    Args:
        prompt: 视频描述提示词，描述希望生成的视频内容
                例如: "The girl catches the puppy and hugs it."
        reference_image_urls: 参考图片 URL 列表（1-2张图片），可以是公开 URL 或 base64 数据 URI
                             这些图片将作为视频生成的参考
        
    Returns:
        JSON格式结果，包含 request_id 用于后续查询
        
    Example:
        >>> seedance_lite_reference_to_video(
        ...     prompt="The girl catches the puppy and hugs it.",
        ...     reference_image_urls=[
        ...         "https://storage.googleapis.com/falserverless/example_inputs/seedance_reference.jpeg",
        ...         "https://storage.googleapis.com/falserverless/example_inputs/seedance_reference_2.jpeg"
        ...     ]
        ... )
    """
    data = {
        "prompt": prompt,
        "reference_image_urls": reference_image_urls,
    }
    
    result = _submit_request(SEEDANCE_LITE_REF2V_ENDPOINT, data)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_lite_image_to_video(
    image_url: str,
    prompt: str,
    preserve_aspect_ratio: bool = True,
) -> str:
    """
    Seedance 1.0 Lite 图生视频 - 根据起始图像和文本提示生成视频
    
    使用 ByteDance Seedance 1.0 Lite 模型，提供起始图像帧和文本提示生成视频。
    模型会根据文本描述为图像添加动画效果。
    
    Args:
        image_url: 输入图片的 URL（可以是公开 URL 或 base64 数据 URI）
                   这张图片将作为视频的起始帧
        prompt: 视频描述提示词，描述希望图像如何动画
                例如: "A little dog is running in the sunshine. The camera follows the dog as it plays in a garden."
        preserve_aspect_ratio: 是否保留输入图像的原始宽高比，默认为 True
        
    Returns:
        JSON格式结果，包含 request_id 用于后续查询
        
    Example:
        >>> seedance_lite_image_to_video(
        ...     image_url="https://fal.media/files/koala/f_xmiodPjhiKjdBkFmTu1.png",
        ...     prompt="A little dog is running in the sunshine. The camera follows the dog as it plays in a garden."
        ... )
    """
    data = {
        "image_url": image_url,
        "prompt": prompt,
    }
    
    if preserve_aspect_ratio:
        data["preserve_aspect_ratio"] = True
    
    result = _submit_request(SEEDANCE_LITE_I2V_ENDPOINT, data)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_query_task(request_id: str) -> str:
    """
    Seedance 任务查询 - 查询视频生成任务的进度
    
    Args:
        request_id: 请求 ID，从提交任务的返回结果中获取
        
    Returns:
        JSON格式结果，包含任务状态 (IN_QUEUE, IN_PROGRESS, COMPLETED, FAILED)
        
    Example:
        >>> seedance_query_task("abc123...")
    """
    if not FAL_API_KEY:
        return json.dumps({"success": False, "error": "未设置 FAL_KEY 环境变量"})
    
    try:
        url = f"{FAL_QUEUE_API_URL}/{BYTEDANCE_REQUESTS_BASE}/{request_id}/status"
        response = requests.get(url, headers=_get_headers(), timeout=30)
        response.raise_for_status()
        data = response.json()
        
        return json.dumps({
            "success": True,
            "request_id": request_id,
            "status": data.get("status", "UNKNOWN"),
            "logs": data.get("logs", []),
            "queue_position": data.get("queue_position"),
        }, ensure_ascii=False, indent=2)
    except requests.exceptions.HTTPError as e:
        error_msg = f"HTTP 错误: {e.response.status_code}"
        try:
            error_detail = e.response.json()
            error_msg += f" - {json.dumps(error_detail, ensure_ascii=False)}"
        except Exception:
            error_msg += f" - {e.response.text[:200]}"
        return json.dumps({"success": False, "error": error_msg})
    except Exception as e:
        return json.dumps({"success": False, "error": str(e)})


@tool
def seedance_wait_for_task(
    request_id: str,
    timeout: int = 600,
    poll_interval: int = 5,
) -> str:
    """
    Seedance 等待任务完成 - 轮询等待视频生成完成
    
    会持续查询任务状态直到完成或超时。
    
    Args:
        request_id: 请求 ID
        timeout: 超时时间（秒），默认600秒（10分钟）
        poll_interval: 轮询间隔（秒），默认5秒
        
    Returns:
        JSON格式结果，包含最终状态和视频URL
        
    Example:
        >>> seedance_wait_for_task("abc123...", timeout=300)
    """
    if not FAL_API_KEY:
        return json.dumps({"success": False, "error": "未设置 FAL_KEY 环境变量"})
    
    start_time = time.time()
    status_url = f"{FAL_QUEUE_API_URL}/{BYTEDANCE_REQUESTS_BASE}/{request_id}/status"
    result_url = f"{FAL_QUEUE_API_URL}/{BYTEDANCE_REQUESTS_BASE}/{request_id}"
    
    while time.time() - start_time < timeout:
        try:
            # 获取状态
            response = requests.get(status_url, headers=_get_headers(), timeout=30)
            response.raise_for_status()
            data = response.json()
            
            status = data.get("status", "")
            
            if status == "COMPLETED":
                # 获取结果
                result_response = requests.get(result_url, headers=_get_headers(), timeout=60)
                result_response.raise_for_status()
                result_data = result_response.json()
                
                # 提取视频URL
                video = result_data.get("video", {})
                if not video:
                    output = result_data.get("output", {})
                    video = output.get("video", {})
                
                video_url = video.get("url", "") if isinstance(video, dict) else str(video)
                
                return json.dumps({
                    "success": True,
                    "status": "completed",
                    "video_url": video_url,
                    "video": video,
                    "elapsed_time": round(time.time() - start_time, 1),
                }, ensure_ascii=False, indent=2)
                
            elif status == "FAILED":
                logs = data.get("logs", [])
                error_msg = "视频生成失败"
                if logs:
                    last_log = logs[-1] if isinstance(logs[-1], str) else logs[-1].get("message", "")
                    error_msg += f": {last_log}"
                return json.dumps({
                    "success": False,
                    "status": "failed",
                    "error": error_msg,
                })
            
            # 继续等待
            time.sleep(poll_interval)
            
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)})
    
    return json.dumps({
        "success": False,
        "status": "timeout",
        "error": f"任务超时 ({timeout}秒)",
    })


# ============================================================================
# 同步辅助函数
# ============================================================================

def _submit_and_wait(
    endpoint: str,
    data: Dict[str, Any],
    timeout: int = 600,
    poll_interval: int = 5,
) -> Dict[str, Any]:
    """
    提交请求并等待完成（同步方式）
    
    Args:
        endpoint: API 端点
        data: 请求数据
        timeout: 超时时间（秒）
        poll_interval: 轮询间隔（秒）
        
    Returns:
        包含结果的字典
    """
    # 步骤1: 提交请求
    submit_result = _submit_request(endpoint, data)
    if not submit_result.get("success"):
        return submit_result
    
    request_id = submit_result.get("request_id", "")
    if not request_id:
        return {"success": False, "error": "未获取到请求ID"}
    
    # 步骤2: 等待完成
    start_time = time.time()
    status_url = f"{FAL_QUEUE_API_URL}/{BYTEDANCE_REQUESTS_BASE}/{request_id}/status"
    result_url = f"{FAL_QUEUE_API_URL}/{BYTEDANCE_REQUESTS_BASE}/{request_id}"
    
    while time.time() - start_time < timeout:
        try:
            # 获取状态
            response = requests.get(status_url, headers=_get_headers(), timeout=30)
            response.raise_for_status()
            status_data = response.json()
            
            status = status_data.get("status", "")
            queue_position = status_data.get("queue_position")
            elapsed = round(time.time() - start_time, 0)
            
            # 打印进度
            if queue_position is not None:
                print(f"  [{elapsed}s] 状态: {status}, 队列位置: {queue_position}")
            else:
                print(f"  [{elapsed}s] 状态: {status}")
            
            if status == "COMPLETED":
                # 获取结果
                result_response = requests.get(result_url, headers=_get_headers(), timeout=60)
                result_response.raise_for_status()
                result_data = result_response.json()
                
                # 提取视频URL
                video = result_data.get("video", {})
                if not video:
                    output = result_data.get("output", {})
                    video = output.get("video", {})
                
                video_url = video.get("url", "") if isinstance(video, dict) else str(video)
                
                return {
                    "success": True,
                    "status": "completed",
                    "request_id": request_id,
                    "video_url": video_url,
                    "video": video,
                    "elapsed_time": round(time.time() - start_time, 1),
                }
                
            elif status == "FAILED":
                logs = status_data.get("logs", [])
                error_msg = "视频生成失败"
                if logs:
                    last_log = logs[-1] if isinstance(logs[-1], str) else logs[-1].get("message", "")
                    error_msg += f": {last_log}"
                return {
                    "success": False,
                    "status": "failed",
                    "request_id": request_id,
                    "error": error_msg,
                }
            
            # 继续等待
            time.sleep(poll_interval)
            
        except Exception as e:
            return {"success": False, "request_id": request_id, "error": str(e)}
    
    return {
        "success": False,
        "status": "timeout",
        "request_id": request_id,
        "error": f"任务超时 ({timeout}秒)",
    }


# ============================================================================
# 同步工具 (Sync Tools) - 提交并等待结果
# ============================================================================

@tool
def seedance_text_to_video_sync(
    prompt: str,
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
    duration: str = "5",
    generate_audio: bool = True,
    enable_safety_checker: bool = True,
    timeout: int = 600,
) -> str:
    """
    [同步] Seedance 1.5 Pro 文生视频 - 提交请求并等待视频生成完成
    
    使用 ByteDance Seedance 1.5 Pro 模型，一步完成视频生成。
    注意：此工具会阻塞等待直到视频生成完成或超时。
    
    Args:
        prompt: 视频描述提示词，建议使用详细的英文描述
        aspect_ratio: 宽高比 - "16:9"(横屏), "9:16"(竖屏), "1:1"(正方形)
        resolution: 分辨率 - "480p", "720p", "1080p"
        duration: 视频时长 - "5"(5秒), "10"(10秒)
        generate_audio: 是否生成音频
        enable_safety_checker: 是否启用安全检查
        timeout: 超时时间（秒），默认600秒（10分钟）
        
    Returns:
        JSON格式结果，包含 video_url 视频地址
        
    Example:
        >>> seedance_text_to_video_sync("A cute dog running in the park")
    """
    data = {
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
        "duration": duration,
        "generate_audio": generate_audio,
        "enable_safety_checker": enable_safety_checker,
    }
    
    result = _submit_and_wait(SEEDANCE_T2V_ENDPOINT, data, timeout=timeout)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_image_to_video_sync(
    image_url: str,
    prompt: str,
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
    duration: str = "5",
    generate_audio: bool = True,
    enable_safety_checker: bool = True,
    timeout: int = 600,
) -> str:
    """
    [同步] Seedance 1.5 Pro 图生视频 - 提交请求并等待视频生成完成
    
    使用 ByteDance Seedance 1.5 Pro 模型，让静态图片"动起来"。
    注意：此工具会阻塞等待直到视频生成完成或超时。
    
    Args:
        image_url: 输入图片的 URL（可以是公开 URL 或 base64 数据 URI）
        prompt: 视频描述提示词，描述希望图片如何运动
        aspect_ratio: 宽高比 - "16:9"(横屏), "9:16"(竖屏), "1:1"(正方形)
        resolution: 分辨率 - "480p", "720p", "1080p"
        duration: 视频时长 - "5"(5秒), "10"(10秒)
        generate_audio: 是否生成音频
        enable_safety_checker: 是否启用安全检查
        timeout: 超时时间（秒），默认600秒（10分钟）
        
    Returns:
        JSON格式结果，包含 video_url 视频地址
        
    Example:
        >>> seedance_image_to_video_sync("https://example.com/image.jpg", "The person starts walking")
    """
    data = {
        "image_url": image_url,
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
        "duration": duration,
        "generate_audio": generate_audio,
        "enable_safety_checker": enable_safety_checker,
    }
    
    result = _submit_and_wait(SEEDANCE_I2V_ENDPOINT, data, timeout=timeout)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_fast_text_to_video_sync(
    prompt: str,
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
    duration: str = "5",
    timeout: int = 300,
) -> str:
    """
    [同步] Seedance 1.0 Pro Fast 快速文生视频 - 提交请求并等待视频生成完成
    
    使用 ByteDance Seedance 1.0 Pro Fast 模型，生成速度更快。
    注意：此工具会阻塞等待直到视频生成完成或超时。
    
    Args:
        prompt: 视频描述提示词，建议使用详细的英文描述
        aspect_ratio: 宽高比 - "16:9"(横屏), "9:16"(竖屏), "1:1"(正方形)
        resolution: 分辨率 - "480p", "720p", "1080p"
        duration: 视频时长 - "5"(5秒), "10"(10秒)
        timeout: 超时时间（秒），默认300秒（5分钟）
        
    Returns:
        JSON格式结果，包含 video_url 视频地址
        
    Example:
        >>> seedance_fast_text_to_video_sync("A beautiful sunset over the ocean")
    """
    data = {
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
        "duration": duration,
    }
    
    result = _submit_and_wait(SEEDANCE_FAST_T2V_ENDPOINT, data, timeout=timeout)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_fast_image_to_video_sync(
    image_url: str,
    prompt: str,
    preserve_aspect_ratio: bool = True,
    timeout: int = 300,
) -> str:
    """
    [同步] Seedance 1.0 Pro Fast 快速图生视频 - 提交请求并等待视频生成完成
    
    使用 ByteDance Seedance 1.0 Pro Fast 模型，生成速度更快。
    注意：此工具会阻塞等待直到视频生成完成或超时。
    
    Args:
        image_url: 输入图片的 URL（可以是公开 URL 或 base64 数据 URI）
        prompt: 视频描述提示词，描述希望图片如何运动
        preserve_aspect_ratio: 是否保留输入图像的原始宽高比
        timeout: 超时时间（秒），默认300秒（5分钟）
        
    Returns:
        JSON格式结果，包含 video_url 视频地址
        
    Example:
        >>> seedance_fast_image_to_video_sync("https://example.com/photo.jpg", "Gentle wind blowing")
    """
    data = {
        "image_url": image_url,
        "prompt": prompt,
    }
    
    if preserve_aspect_ratio:
        data["preserve_aspect_ratio"] = True
    
    result = _submit_and_wait(SEEDANCE_FAST_I2V_ENDPOINT, data, timeout=timeout)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_lite_text_to_video_sync(
    prompt: str,
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
    duration: str = "5",
    timeout: int = 300,
) -> str:
    """
    [同步] Seedance 1.0 Lite 文生视频 - 提交请求并等待视频生成完成
    
    使用 ByteDance Seedance 1.0 Lite 模型，快速高效。
    注意：此工具会阻塞等待直到视频生成完成或超时。
    
    Args:
        prompt: 视频描述提示词，建议使用详细的英文描述
        aspect_ratio: 宽高比 - "16:9"(横屏), "9:16"(竖屏), "1:1"(正方形)
        resolution: 分辨率 - "480p", "720p", "1080p"
        duration: 视频时长 - "5"(5秒), "10"(10秒)
        timeout: 超时时间（秒），默认300秒（5分钟）
        
    Returns:
        JSON格式结果，包含 video_url 视频地址
        
    Example:
        >>> seedance_lite_text_to_video_sync("A little dog is running in the sunshine")
    """
    data = {
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
        "duration": duration,
    }
    
    result = _submit_and_wait(SEEDANCE_LITE_T2V_ENDPOINT, data, timeout=timeout)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_lite_image_to_video_sync(
    image_url: str,
    prompt: str,
    preserve_aspect_ratio: bool = True,
    timeout: int = 300,
) -> str:
    """
    [同步] Seedance 1.0 Lite 图生视频 - 提交请求并等待视频生成完成
    
    使用 ByteDance Seedance 1.0 Lite 模型，快速高效。
    注意：此工具会阻塞等待直到视频生成完成或超时。
    
    Args:
        image_url: 输入图片的 URL（可以是公开 URL 或 base64 数据 URI）
        prompt: 视频描述提示词，描述希望图像如何动画
        preserve_aspect_ratio: 是否保留输入图像的原始宽高比
        timeout: 超时时间（秒），默认300秒（5分钟）
        
    Returns:
        JSON格式结果，包含 video_url 视频地址
        
    Example:
        >>> seedance_lite_image_to_video_sync("https://example.com/dog.png", "The dog starts running")
    """
    data = {
        "image_url": image_url,
        "prompt": prompt,
    }
    
    if preserve_aspect_ratio:
        data["preserve_aspect_ratio"] = True
    
    result = _submit_and_wait(SEEDANCE_LITE_I2V_ENDPOINT, data, timeout=timeout)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_v1_pro_text_to_video_sync(
    prompt: str,
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
    duration: str = "5",
    timeout: int = 600,
) -> str:
    """
    [同步] Seedance 1.0 Pro 文生视频 - 提交请求并等待视频生成完成
    
    使用 ByteDance Seedance 1.0 Pro 模型，生成更稳定的视频。
    注意：此工具会阻塞等待直到视频生成完成或超时。
    
    Args:
        prompt: 视频描述提示词，建议使用详细的英文描述
        aspect_ratio: 宽高比 - "16:9"(横屏), "9:16"(竖屏), "1:1"(正方形)
        resolution: 分辨率 - "480p", "720p", "1080p"
        duration: 视频时长 - "5"(5秒), "10"(10秒)
        timeout: 超时时间（秒），默认600秒（10分钟）
        
    Returns:
        JSON格式结果，包含 video_url 视频地址
        
    Example:
        >>> seedance_v1_pro_text_to_video_sync("A beautiful sunset over the ocean")
    """
    data = {
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
        "duration": duration,
    }
    
    result = _submit_and_wait(SEEDANCE_V1_PRO_T2V_ENDPOINT, data, timeout=timeout)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_v1_pro_image_to_video_sync(
    image_url: str,
    prompt: str,
    preserve_aspect_ratio: bool = True,
    timeout: int = 600,
) -> str:
    """
    [同步] Seedance 1.0 Pro 图生视频 - 提交请求并等待视频生成完成
    
    使用 ByteDance Seedance 1.0 Pro 模型，根据文本描述为图像添加动画效果。
    注意：此工具会阻塞等待直到视频生成完成或超时。
    
    Args:
        image_url: 输入图片的 URL（可以是公开 URL 或 base64 数据 URI）
        prompt: 视频描述提示词，描述希望图片如何运动
        preserve_aspect_ratio: 是否保留输入图像的原始宽高比
        timeout: 超时时间（秒），默认600秒（10分钟）
        
    Returns:
        JSON格式结果，包含 video_url 视频地址
        
    Example:
        >>> seedance_v1_pro_image_to_video_sync("https://example.com/skier.jpg", "Skier glides over fresh snow")
    """
    data = {
        "image_url": image_url,
        "prompt": prompt,
    }
    
    if preserve_aspect_ratio:
        data["preserve_aspect_ratio"] = True
    
    result = _submit_and_wait(SEEDANCE_V1_PRO_I2V_ENDPOINT, data, timeout=timeout)
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedance_lite_reference_to_video_sync(
    prompt: str,
    reference_image_urls: list[str],
    timeout: int = 300,
) -> str:
    """
    [同步] Seedance 1.0 Lite 参考图生视频 - 提交请求并等待视频生成完成
    
    使用 ByteDance Seedance 1.0 Lite 模型，提供参考图片和文本描述来生成视频。
    模型会以图像为参考，根据文本描述生成视频内容。
    注意：此工具会阻塞等待直到视频生成完成或超时。
    
    Args:
        prompt: 视频描述提示词，描述希望生成的视频内容
                例如: "The girl catches the puppy and hugs it."
        reference_image_urls: 参考图片 URL 列表（1-2张图片）
        timeout: 超时时间（秒），默认300秒（5分钟）
        
    Returns:
        JSON格式结果，包含 video_url 视频地址
        
    Example:
        >>> seedance_lite_reference_to_video_sync(
        ...     prompt="The girl catches the puppy and hugs it.",
        ...     reference_image_urls=["https://example.com/girl.jpg", "https://example.com/puppy.jpg"]
        ... )
    """
    data = {
        "prompt": prompt,
        "reference_image_urls": reference_image_urls,
    }
    
    result = _submit_and_wait(SEEDANCE_LITE_REF2V_ENDPOINT, data, timeout=timeout)
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
# 工具列表
# ============================================================================

# 图片生成工具
IMAGE_GENERATION_TOOLS = [
    seedream_text_to_image,
    flux_pro_text_to_image,
]

SEEDANCE_VIDEO_TOOLS = [
    # 1.5 Pro (最高质量) - 异步
    seedance_text_to_video,
    seedance_image_to_video,
    # 1.0 Pro (标准版) - 异步
    seedance_v1_pro_text_to_video,
    seedance_v1_pro_image_to_video,
    # 1.0 Pro Fast (快速版) - 异步
    seedance_fast_text_to_video,
    seedance_fast_image_to_video,
    # 1.0 Lite (轻量版) - 异步
    seedance_lite_text_to_video,
    seedance_lite_reference_to_video,
    seedance_lite_image_to_video,
    # 任务管理
    seedance_query_task,
    seedance_wait_for_task,
]

# 同步工具列表
SEEDANCE_SYNC_TOOLS = [
    # 1.5 Pro - 同步
    seedance_text_to_video_sync,
    seedance_image_to_video_sync,
    # 1.0 Pro - 同步
    seedance_v1_pro_text_to_video_sync,
    seedance_v1_pro_image_to_video_sync,
    # 1.0 Pro Fast - 同步
    seedance_fast_text_to_video_sync,
    seedance_fast_image_to_video_sync,
    # 1.0 Lite - 同步
    seedance_lite_text_to_video_sync,
    seedance_lite_reference_to_video_sync,
    seedance_lite_image_to_video_sync,
]

# 完整工具列表（包含图片和视频生成）
ALL_TOOLS = IMAGE_GENERATION_TOOLS + SEEDANCE_VIDEO_TOOLS + SEEDANCE_SYNC_TOOLS

# 推荐的工作流工具集（先图后视频）
# 这个工具集只包含图片生成和图生视频工具，不包含文生视频
# 用于强制 Agent 遵循 "先生成图片，再用图片生成视频" 的工作流
IMAGE_TO_VIDEO_WORKFLOW_TOOLS = [
    # 图片生成
    seedream_text_to_image,
    flux_pro_text_to_image,
    # 同步图生视频（推荐使用）
    seedance_image_to_video_sync,
    seedance_v1_pro_image_to_video_sync,
    seedance_fast_image_to_video_sync,
    seedance_lite_image_to_video_sync,
    seedance_lite_reference_to_video_sync,
]

__all__ = [
    # 图片生成
    "seedream_text_to_image",
    "flux_pro_text_to_image",
    # 1.5 Pro - 异步
    "seedance_text_to_video",
    "seedance_image_to_video",
    # 1.0 Pro - 异步
    "seedance_v1_pro_text_to_video",
    "seedance_v1_pro_image_to_video",
    # 1.0 Pro Fast - 异步
    "seedance_fast_text_to_video",
    "seedance_fast_image_to_video",
    # 1.0 Lite - 异步
    "seedance_lite_text_to_video",
    "seedance_lite_reference_to_video",
    "seedance_lite_image_to_video",
    # 任务管理
    "seedance_query_task",
    "seedance_wait_for_task",
    # 1.5 Pro - 同步
    "seedance_text_to_video_sync",
    "seedance_image_to_video_sync",
    # 1.0 Pro - 同步
    "seedance_v1_pro_text_to_video_sync",
    "seedance_v1_pro_image_to_video_sync",
    # 1.0 Pro Fast - 同步
    "seedance_fast_text_to_video_sync",
    "seedance_fast_image_to_video_sync",
    # 1.0 Lite - 同步
    "seedance_lite_text_to_video_sync",
    "seedance_lite_reference_to_video_sync",
    "seedance_lite_image_to_video_sync",
    # 工具集合
    "IMAGE_GENERATION_TOOLS",
    "SEEDANCE_VIDEO_TOOLS",
    "SEEDANCE_SYNC_TOOLS",
    "ALL_TOOLS",
    "IMAGE_TO_VIDEO_WORKFLOW_TOOLS",
]

