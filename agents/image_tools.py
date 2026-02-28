"""
🎨 图像生成工具模块 (LangChain Tool 版本)

提供基于 FAL.ai 平台的 AI 图像生成能力:
- 即梦5.0 (Seedream 5.0) - 字节跳动高质量图像生成模型
- 支持文生图 (text-to-image)
- 支持图生图/图像编辑 (image-to-image)
- 支持多种分辨率和宽高比
- 支持本地图片和网络图片作为输入

所有工具统一为 LangChain Tool 格式，便于 Agent 调用。
"""

import os
import json
import requests
import base64
import mimetypes
from typing import Dict, Any, List, Optional, Union
from pathlib import Path
from enum import Enum

# 加载 .env 文件中的环境变量
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    from langchain_core.tools import tool
except ImportError:
    def tool(func=None, **_kwargs):
        if func is None:
            def decorator(f):
                return f
            return decorator
        return func


# ============================================================================
# 配置
# ============================================================================

# FAL API 配置 - 可通过环境变量覆盖
FAL_API_URL = os.environ.get(
    "FAL_API_URL", 
    "https://ark.cn-beijing.volces.com/api/v3/images/generations"
)
FAL_API_KEY = os.environ.get("FAL_API_KEY", "")

# 模型ID - Seedream 5.0 (默认)
SEEDREAM_MODEL = "fal-ai/bytedance/seedream/v5/text-to-image"
SEEDREAM_EDIT_MODEL = "fal-ai/bytedance/seedream/v5/edit"

# 模型ID - Seedream 4.0
SEEDREAM_4_0_MODEL = "va.fal-ai/bytedance/seedream/v4/text-to-image"
SEEDREAM_4_0_EDIT_MODEL = "va.fal-ai/bytedance/seedream/v4/edit"


# ============================================================================
# 枚举定义
# ============================================================================

class ImageModel(str, Enum):
    """可用的图像生成模型"""
    SEEDREAM_5_0 = "seedream-5.0"      # 即梦 5.0（默认，质量更高）
    SEEDREAM_4_5 = "seedream-4.5"      # 即梦 4.5（风格一致性强，质量更高）
    SEEDREAM_4_0 = "seedream-4.0"      # 即梦 4.0（速度更快，真实感强）


# 模型ID映射表
MODEL_TEXT_TO_IMAGE_MAP = {
    "seedream-5.0": "fal-ai/bytedance/seedream/v5/text-to-image",
    "seedream-4.5": "fal-ai/bytedance/seedream/v4.5/text-to-image",
    "seedream-4.0": "va.fal-ai/bytedance/seedream/v4/text-to-image",
}

MODEL_EDIT_MAP = {
    "seedream-5.0": "fal-ai/bytedance/seedream/v5/edit",
    "seedream-4.5": "fal-ai/bytedance/seedream/v4.5/edit",
    "seedream-4.0": "va.fal-ai/bytedance/seedream/v4/edit",
}

# 模型版本映射（用于记录）
MODEL_VERSION_MAP = {
    "seedream-5.0": "5.0",
    "seedream-4.5": "4.5",
    "seedream-4.0": "4.0",
}

# 默认模型
DEFAULT_MODEL = "seedream-5.0"

# 模型详细信息（用于前端展示）
IMAGE_MODELS_INFO = [
    {
        "id": "seedream-5.0",
        "name": "即梦 5.0",
        "name_en": "Seedream 5.0",
        "description": "最新版本，质量更高，细节更丰富，适合动漫和艺术风格",
        "description_en": "Latest version, higher quality, richer details, suitable for anime and artistic styles",
        "provider": "ByteDance",
        "is_default": True,
        "supports": ["text-to-image", "image-to-image"],
        "max_resolution": "4K",
        "speed": "medium",
    },
    {
        "id": "seedream-4.5",
        "name": "即梦 4.5",
        "name_en": "Seedream 4.5",
        "description": "风格一致性强，质量更高，适合动漫和艺术风格",
        "description_en": "Strong style consistency, higher quality, suitable for anime and artistic styles",
        "provider": "ByteDance",
        "is_default": False,
        "supports": ["text-to-image", "image-to-image"],
        "max_resolution": "4K",
        "speed": "medium",
    },
    {
        "id": "seedream-4.0",
        "name": "即梦 4.0",
        "name_en": "Seedream 4.0",
        "description": "速度更快，真实感强，适合写实风格",
        "description_en": "Faster speed, strong realism, suitable for realistic styles",
        "provider": "ByteDance",
        "is_default": False,
        "supports": ["text-to-image", "image-to-image"],
        "max_resolution": "4K",
        "speed": "fast",
    },
]


def get_available_image_models() -> list:
    """
    获取可用的图像生成模型列表
    
    Returns:
        模型信息列表
    """
    return IMAGE_MODELS_INFO


def get_model_id(model: str, mode: str = "text-to-image") -> str:
    """
    根据模型名称和模式获取实际的模型 ID
    
    Args:
        model: 模型名称 (seedream-5.0, seedream-4.5, seedream-4.0)
        mode: 模式 (text-to-image, edit)
    
    Returns:
        FAL 模型 ID
    """
    model = model or DEFAULT_MODEL
    if mode == "edit":
        return MODEL_EDIT_MAP.get(model, SEEDREAM_EDIT_MODEL)
    return MODEL_TEXT_TO_IMAGE_MAP.get(model, SEEDREAM_MODEL)


def get_model_version(model: str) -> str:
    """获取模型版本号"""
    model = model or DEFAULT_MODEL
    return MODEL_VERSION_MAP.get(model, "4.5")


class ImageSize(str, Enum):
    """图像分辨率"""
    SIZE_2K = "2K"        # 2048px (映射到 auto_2K)
    SIZE_4K = "4K"        # 4096px (映射到 auto_4K)
    AUTO_2K = "auto_2K"   # FAL 原生格式
    AUTO_4K = "auto_4K"   # FAL 原生格式
    CUSTOM = "custom"     # 自定义尺寸


class AspectRatio(str, Enum):
    """图像宽高比"""
    MATCH_INPUT = "match_input_image"
    SQUARE = "1:1"
    RATIO_4_3 = "4:3"
    RATIO_3_4 = "3:4"
    RATIO_16_9 = "16:9"
    RATIO_9_16 = "9:16"
    RATIO_3_2 = "3:2"
    RATIO_2_3 = "2:3"
    RATIO_21_9 = "21:9"


# ============================================================================
# 内部辅助函数
# ============================================================================

def _get_api_config() -> tuple[str, str]:
    """
    获取 FAL API 配置
    
    Returns:
        (api_url, api_key) 元组
    """
    api_url = FAL_API_URL
    api_key = FAL_API_KEY
    
    if not api_key:
        raise ValueError(
            "未设置 FAL_API_KEY 环境变量。"
            "请在 .env 文件中设置 FAL_API_KEY=your_api_key"
        )
    
    return api_url, api_key


def _normalize_size(size: str) -> str:
    """
    标准化尺寸参数，将简化格式转换为 FAL API 格式
    
    Args:
        size: 尺寸参数 ("2K", "4K", "auto_2K", "auto_4K", "custom")
    
    Returns:
        FAL API 格式的尺寸参数
    """
    size_mapping = {
        "2K": "auto_2K",
        "4K": "auto_4K",
        "auto_2K": "auto_2K",
        "auto_4K": "auto_4K",
        "custom": "custom",
    }
    return size_mapping.get(size, "auto_2K")


def _parse_image_size(
    image_size: str,
    width: Optional[int] = None,
    height: Optional[int] = None,
) -> Union[str, Dict[str, int]]:
    """
    解析图像尺寸参数
    
    Args:
        image_size: 预设尺寸或 "custom"
        width: 自定义宽度 (1920-4096)
        height: 自定义高度 (1920-4096)
    
    Returns:
        尺寸字符串或字典
    """
    if image_size == "custom" and width and height:
        return {
            "width": max(1920, min(4096, width)),
            "height": max(1920, min(4096, height)),
        }
    return image_size


def _is_local_path(path: str) -> bool:
    """
    判断路径是否为本地文件路径
    
    Args:
        path: 路径字符串
    
    Returns:
        是否为本地路径
    """
    if path.startswith("http://") or path.startswith("https://"):
        return False
    if path.startswith("data:"):
        return False
    return True


def _image_to_data_url(image_path: str) -> str:
    """
    将本地图片转换为 data URL (base64)
    
    Args:
        image_path: 本地图片路径
    
    Returns:
        data URL 格式的图片数据
    """
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(f"图片文件不存在: {image_path}")
    
    # 获取 MIME 类型
    mime_type, _ = mimetypes.guess_type(str(path))
    if mime_type is None:
        ext = path.suffix.lower()
        mime_map = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".gif": "image/gif",
            ".webp": "image/webp",
            ".bmp": "image/bmp",
        }
        mime_type = mime_map.get(ext, "image/png")
    
    with open(path, "rb") as f:
        image_data = f.read()
    
    base64_data = base64.b64encode(image_data).decode("utf-8")
    return f"data:{mime_type};base64,{base64_data}"


def _process_image_urls(image_urls: List[str]) -> List[str]:
    """
    处理图片 URL 列表，将本地路径转换为 data URL
    
    Args:
        image_urls: 图片 URL 或本地路径列表
    
    Returns:
        处理后的 URL 列表
    """
    processed = []
    for url in image_urls:
        if _is_local_path(url):
            processed.append(_image_to_data_url(url))
        else:
            processed.append(url)
    return processed


def _download_image(url: str, save_path: Path) -> bool:
    """
    下载图像到本地
    
    Args:
        url: 图像URL
        save_path: 保存路径
    
    Returns:
        是否下载成功
    """
    try:
        response = requests.get(url, timeout=60)
        response.raise_for_status()
        with open(save_path, "wb") as f:
            f.write(response.content)
        return True
    except Exception:
        return False


# ============================================================================
# 核心生成函数 (内部使用)
# ============================================================================

def _generate_image_core(
    prompt: str,
    image_size: str = "auto_2K",
    width: Optional[int] = None,
    height: Optional[int] = None,
    aspect_ratio: Optional[str] = None,
    num_images: int = 1,
    max_images: int = 1,
    seed: Optional[int] = None,
    enable_safety_checker: bool = True,
    save_to_path: Optional[str] = None,
    filename_prefix: str = "seedream",
    api_url: Optional[str] = None,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
) -> Dict[str, Any]:
    """
    文生图核心实现 (内部使用)
    
    Args:
        prompt: 图像描述提示词
        image_size: 分辨率 "auto_2K"/"auto_4K"/"custom"
        width/height: 自定义尺寸 (image_size="custom"时)
        aspect_ratio: 宽高比 (会追加到 prompt)
        num_images: 独立生成次数 (1-6)
        max_images: 每次生成最大图像数 (1-6)
        seed: 随机种子
        enable_safety_checker: 是否启用安全检查
        save_to_path: 本地保存路径
        filename_prefix: 文件名前缀
        api_url: 自定义 API 地址
        api_key: 自定义 API Key
        model: 模型名称 (seedream-5.0, seedream-4.5, seedream-4.0)，默认 seedream-5.0
    
    Returns:
        生成结果字典
    """
    try:
        if api_url and api_key:
            url, key = api_url, api_key
        else:
            url, key = _get_api_config()
    except ValueError as e:
        return {"success": False, "error": str(e)}
    
    # 处理 prompt (添加宽高比)
    final_prompt = prompt
    if aspect_ratio and aspect_ratio not in ("1:1", "match_input_image"):
        final_prompt = f"{prompt}, {aspect_ratio} aspect ratio"
    
    # 构建输入参数
    input_params: Dict[str, Any] = {
        "prompt": final_prompt,
        "num_images": max(1, min(6, num_images)),
        "max_images": max(1, min(6, max_images)),
        "enable_safety_checker": enable_safety_checker,
    }
    
    # 处理图像尺寸
    parsed_size = _parse_image_size(image_size, width, height)
    input_params["image_size"] = parsed_size
    
    if seed is not None:
        input_params["seed"] = seed
    
    # 获取模型 ID
    model_id = get_model_id(model, mode="text-to-image")
    
    # 构建请求体
    request_body = {
        "model": model_id,
        "input": input_params,
    }
    
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    
    try:
        response = requests.post(
            url,
            headers=headers,
            json=request_body,
            timeout=300,  # 增加超时到300秒以支持组图生成
        )
        response.raise_for_status()
        
        result_data = response.json()
        
        # 解析响应
        if "output" in result_data:
            output_data = result_data["output"]
        else:
            output_data = result_data
        
        images = output_data.get("images", [])
        urls = [img.get("url") for img in images if img.get("url")]
        returned_seed = output_data.get("seed")
        
        result = {
            "success": True,
            "urls": urls,
            "count": len(urls),
            "seed": returned_seed,
            "model": model or DEFAULT_MODEL,
            "model_id": model_id,
            "model_version": get_model_version(model),
        }
        
        # 保存到本地
        if save_to_path and urls:
            saved_files = []
            save_dir = Path(save_to_path)
            save_dir.mkdir(parents=True, exist_ok=True)
            
            for index, img_url in enumerate(urls):
                ext = "png"
                if ".jpg" in img_url or ".jpeg" in img_url:
                    ext = "jpg"
                
                file_path = save_dir / f"{filename_prefix}_{index}.{ext}"
                if _download_image(img_url, file_path):
                    saved_files.append(str(file_path))
                else:
                    result.setdefault("warnings", []).append(
                        f"下载文件 {index} 失败: {img_url}"
                    )
            
            result["files"] = saved_files
        
        return result
        
    except requests.exceptions.Timeout:
        return {"success": False, "error": "请求超时，请稍后重试"}
    except requests.exceptions.HTTPError as e:
        error_msg = f"HTTP 错误: {e.response.status_code}"
        try:
            error_detail = e.response.json()
            error_msg += f" - {error_detail}"
        except Exception:
            error_msg += f" - {e.response.text[:200]}"
        return {"success": False, "error": error_msg}
    except Exception as e:
        return {"success": False, "error": f"图像生成失败: {str(e)}"}


def _generate_image_edit_core(
    prompt: str,
    image_urls: List[str],
    image_size: str = "auto_2K",
    width: Optional[int] = None,
    height: Optional[int] = None,
    aspect_ratio: Optional[str] = None,
    num_images: int = 1,
    max_images: int = 1,
    seed: Optional[int] = None,
    enable_safety_checker: bool = True,
    save_to_path: Optional[str] = None,
    filename_prefix: str = "seedream_edit",
    api_url: Optional[str] = None,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
) -> Dict[str, Any]:
    """
    图生图核心实现 (内部使用)
    
    Args:
        prompt: 编辑指令描述
        image_urls: 输入图片 URL 或本地路径列表
        image_size: 分辨率 "auto_2K"/"auto_4K"/"custom"
        width/height: 自定义尺寸 (image_size="custom"时)
        aspect_ratio: 宽高比 (会追加到 prompt)，如 "16:9", "9:16" 等
        num_images: 独立生成次数 (1-6)
        max_images: 每次生成最大图像数 (1-6)
        seed: 随机种子
        enable_safety_checker: 是否启用安全检查
        save_to_path: 本地保存路径
        filename_prefix: 文件名前缀
        api_url: 自定义 API 地址
        api_key: 自定义 API Key
        model: 模型名称 (seedream-4.5, seedream-4.0)，默认 seedream-4.5
    
    Returns:
        生成结果字典
    """
    try:
        if api_url and api_key:
            url, key = api_url, api_key
        else:
            url, key = _get_api_config()
    except ValueError as e:
        return {"success": False, "error": str(e)}
    
    # 处理图片 URL（本地路径转 base64）
    try:
        processed_urls = _process_image_urls(image_urls)
    except FileNotFoundError as e:
        return {"success": False, "error": str(e)}
    except Exception as e:
        return {"success": False, "error": f"处理图片失败: {str(e)}"}
    
    # 处理 prompt (添加宽高比)
    final_prompt = prompt
    if aspect_ratio and aspect_ratio not in ("1:1", "match_input_image"):
        final_prompt = f"{prompt}, {aspect_ratio} aspect ratio"
    
    # 构建输入参数
    input_params: Dict[str, Any] = {
        "prompt": final_prompt,
        "image_urls": processed_urls,
        "num_images": max(1, min(6, num_images)),
        "max_images": max(1, min(6, max_images)),
        "enable_safety_checker": enable_safety_checker,
    }
    
    # 处理图像尺寸
    parsed_size = _parse_image_size(image_size, width, height)
    input_params["image_size"] = parsed_size
    
    if seed is not None:
        input_params["seed"] = seed
    
    # 获取模型 ID
    model_id = get_model_id(model, mode="edit")
    
    # 构建请求体
    request_body = {
        "model": model_id,
        "input": input_params,
    }
    
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    
    try:
        response = requests.post(
            url,
            headers=headers,
            json=request_body,
            timeout=180,
        )
        response.raise_for_status()
        
        result_data = response.json()
        
        if "output" in result_data:
            output_data = result_data["output"]
        else:
            output_data = result_data
        
        images = output_data.get("images", [])
        urls = [img.get("url") for img in images if img.get("url")]
        returned_seed = output_data.get("seed")
        
        result = {
            "success": True,
            "urls": urls,
            "count": len(urls),
            "seed": returned_seed,
            "model": model or DEFAULT_MODEL,
            "model_id": model_id,
            "model_version": get_model_version(model),
        }
        
        # 保存到本地
        if save_to_path and urls:
            saved_files = []
            save_dir = Path(save_to_path)
            save_dir.mkdir(parents=True, exist_ok=True)
            
            for index, img_url in enumerate(urls):
                ext = "png"
                if ".jpg" in img_url or ".jpeg" in img_url:
                    ext = "jpg"
                
                file_path = save_dir / f"{filename_prefix}_{index}.{ext}"
                if _download_image(img_url, file_path):
                    saved_files.append(str(file_path))
                else:
                    result.setdefault("warnings", []).append(
                        f"下载文件 {index} 失败: {img_url}"
                    )
            
            result["files"] = saved_files
        
        return result
        
    except requests.exceptions.Timeout:
        return {"success": False, "error": "请求超时，请稍后重试"}
    except requests.exceptions.HTTPError as e:
        error_msg = f"HTTP 错误: {e.response.status_code}"
        try:
            error_detail = e.response.json()
            error_msg += f" - {error_detail}"
        except Exception:
            error_msg += f" - {e.response.text[:200]}"
        return {"success": False, "error": error_msg}
    except Exception as e:
        return {"success": False, "error": f"图像编辑失败: {str(e)}"}


# ============================================================================
# LangChain Tool - 原有接口 (保持兼容)
# ============================================================================

@tool
def seedream_text_to_image(
    prompt: str,
    size: str = "2K",
    aspect_ratio: str = "1:1",
    save_path: str = "",
    filename_prefix: str = "seedream",
    model: str = "seedream-4.5",
) -> str:
    """
    即梦 文生图 - 根据文字描述生成图像
    
    Args:
        prompt: 图像描述提示词，建议使用详细的英文描述
        size: 图像分辨率 - "2K" (2048px) 或 "4K" (4096px)
        aspect_ratio: 宽高比 - "1:1"(正方形), "16:9"(横屏), "9:16"(竖屏), "4:3", "3:4"
        save_path: 本地保存路径 (可选，留空则只返回URL)
        filename_prefix: 文件名前缀，生成的文件命名为 {prefix}_{index}.png
        model: 模型选择 - "seedream-4.5"(默认,风格一致性强), "seedream-4.0"(速度快,真实感强)
        
    Returns:
        JSON格式结果: {"success": true, "urls": [...], "files": [...], "model": "...", "model_version": "..."}
    """
    result = _generate_image_core(
        prompt=prompt,
        image_size=_normalize_size(size),
        aspect_ratio=aspect_ratio,
        save_to_path=save_path if save_path else None,
        filename_prefix=filename_prefix,
        model=model,
    )
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedream_image_to_image(
    prompt: str,
    reference_images: str,
    size: str = "2K",
    aspect_ratio: str = "match_input_image",
    save_path: str = "",
    filename_prefix: str = "seedream",
    model: str = "seedream-4.5",
) -> str:
    """
    即梦 图生图 - 基于参考图像生成新图像
    
    支持 HTTP URL、Base64 Data URL 或本地文件路径。
    
    Args:
        prompt: 图像描述/变换提示词
        reference_images: 参考图像，多个用 "|" 分隔 (支持URL、Base64或本地路径)
        size: 图像分辨率 - "2K" 或 "4K"
        aspect_ratio: 宽高比，默认 "match_input_image" 保持原图比例
        save_path: 本地保存路径 (可选)
        filename_prefix: 文件名前缀，生成的文件命名为 {prefix}_{index}.png
        model: 模型选择 - "seedream-4.5"(默认,风格一致性强), "seedream-4.0"(速度快,真实感强)
        
    Returns:
        JSON格式结果: {"success": true, "urls": [...], "files": [...], "model": "...", "model_version": "..."}
    """
    # 解析图像列表
    images = []
    ref_str = reference_images.strip()
    
    # 优先检查 "|" 分隔符（支持多个 base64 或 URL 混合）
    if "|" in ref_str:
        images = [img.strip() for img in ref_str.split("|") if img.strip()]
    elif ref_str.startswith("data:"):
        images = [ref_str]
    elif ref_str.startswith("http://") or ref_str.startswith("https://"):
        images = [img.strip() for img in ref_str.split(",") if img.strip()]
    else:
        images = [ref_str] if ref_str else []
    
    result = _generate_image_edit_core(
        prompt=prompt,
        image_urls=images,
        image_size=_normalize_size(size),
        aspect_ratio=aspect_ratio if aspect_ratio != "match_input_image" else None,
        save_to_path=save_path if save_path else None,
        filename_prefix=filename_prefix,
        model=model,
    )
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def seedream_generate_sequence(
    prompt: str,
    max_images: int = 4,
    size: str = "2K",
    aspect_ratio: str = "16:9",
    save_path: str = "",
    filename_prefix: str = "seedream",
    model: str = "seedream-4.5",
) -> str:
    """
    即梦 序列生成 - 生成多张相关联的图像
    
    适用于故事场景序列、角色表情变化、动作分解等场景。
    
    Args:
        prompt: 图像描述提示词
        max_images: 最大图像数量 (1-6)
        size: 图像分辨率
        aspect_ratio: 宽高比
        save_path: 本地保存路径 (可选)
        filename_prefix: 文件名前缀，生成的文件命名为 {prefix}_{index}.png
        model: 模型选择 - "seedream-4.5"(默认,风格一致性强), "seedream-4.0"(速度快,真实感强)
        
    Returns:
        JSON格式结果: {"success": true, "urls": [...], "count": N, "model": "...", "model_version": "..."}
    """
    result = _generate_image_core(
        prompt=prompt,
        image_size=_normalize_size(size),
        aspect_ratio=aspect_ratio,
        num_images=max_images,
        max_images=1,
        save_to_path=save_path if save_path else None,
        filename_prefix=filename_prefix,
        model=model,
    )
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
# LangChain Tool - 扩展接口
# ============================================================================

@tool
def text_to_image(
    prompt: str,
    aspect_ratio: str = "",
    image_size: str = "auto_2K",
    num_images: int = 1,
    save_path: str = "",
    filename_prefix: str = "seedream",
    model: str = "seedream-4.5",
) -> str:
    """
    文生图 - 根据文字描述生成图像
    
    使用 ByteDance Seedream 模型，支持高质量图像生成。
    
    Args:
        prompt: 图像描述提示词，建议使用详细的描述
        aspect_ratio: 宽高比 (可选) - "16:9", "9:16", "4:3", "3:4", "21:9", "2:3", "3:2" 等
                     留空则生成正方形图像
        image_size: 图像分辨率 - "auto_2K" (自动2K), "auto_4K" (自动4K), "2K", "4K"
        num_images: 生成图像数量 (1-6)
        save_path: 本地保存路径 (可选，留空则只返回URL)
        filename_prefix: 文件名前缀，生成的文件命名为 {prefix}_{index}.png
        model: 模型选择 - "seedream-4.5"(默认,风格一致性强), "seedream-4.0"(速度快,真实感强)
        
    Returns:
        JSON格式结果: {"success": true, "urls": [...], "files": [...], "seed": 42, "model": "...", "model_version": "..."}
    """
    result = _generate_image_core(
        prompt=prompt,
        image_size=_normalize_size(image_size),
        aspect_ratio=aspect_ratio if aspect_ratio else None,
        num_images=num_images,
        save_to_path=save_path if save_path else None,
        filename_prefix=filename_prefix,
        model=model,
    )
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def text_to_image_custom_size(
    prompt: str,
    width: int,
    height: int,
    num_images: int = 1,
    save_path: str = "",
    filename_prefix: str = "seedream",
    model: str = "seedream-4.5",
) -> str:
    """
    自定义尺寸文生图 - 指定宽高生成图像
    
    [WARN]️ 注意: 自定义尺寸可能需要 API 服务商的额外配置支持。
    如果遇到 403 错误，请改用 text_to_image 的预设尺寸。
    
    Args:
        prompt: 图像描述提示词
        width: 图像宽度 (1920-4096)
        height: 图像高度 (1920-4096)
        num_images: 生成图像数量 (1-6)
        save_path: 本地保存路径 (可选)
        filename_prefix: 文件名前缀
        model: 模型选择 - "seedream-4.5"(默认,风格一致性强), "seedream-4.0"(速度快,真实感强)
        
    Returns:
        JSON格式结果: {"success": true, "urls": [...], "files": [...], "model": "...", "model_version": "..."}
    """
    result = _generate_image_core(
        prompt=prompt,
        image_size="custom",
        width=width,
        height=height,
        num_images=num_images,
        save_to_path=save_path if save_path else None,
        filename_prefix=filename_prefix,
        model=model,
    )
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def generate_multiple_images(
    prompt: str,
    num_images: int = 4,
    max_images: int = 1,
    aspect_ratio: str = "",
    image_size: str = "auto_2K",
    seed: int = -1,
    save_path: str = "",
    filename_prefix: str = "seedream",
    model: str = "seedream-4.5",
) -> str:
    """
    批量生成 - 生成多张图像
    
    适用于需要多个变体选择的场景。
    
    Args:
        prompt: 图像描述提示词
        num_images: 独立生成次数 (1-6)，每次生成可能产生多张图像
        max_images: 每次生成的最大图像数 (1-6)
        aspect_ratio: 宽高比 (可选) - "16:9", "9:16", "4:3", "3:4" 等
        image_size: 图像分辨率 - "auto_2K", "auto_4K", "2K", "4K"
        seed: 随机种子 (-1 表示随机)
        save_path: 本地保存路径 (可选)
        filename_prefix: 文件名前缀
        model: 模型选择 - "seedream-4.5"(默认,风格一致性强), "seedream-4.0"(速度快,真实感强)
        
    Returns:
        JSON格式结果: {"success": true, "urls": [...], "count": N, "seed": 42, "model": "...", "model_version": "..."}
    """
    result = _generate_image_core(
        prompt=prompt,
        image_size=_normalize_size(image_size),
        aspect_ratio=aspect_ratio if aspect_ratio else None,
        num_images=num_images,
        max_images=max_images,
        seed=seed if seed >= 0 else None,
        save_to_path=save_path if save_path else None,
        filename_prefix=filename_prefix,
        model=model,
    )
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def image_to_image(
    prompt: str,
    image_urls: List[str],
    image_size: str = "auto_2K",
    num_images: int = 1,
    save_path: str = "",
    filename_prefix: str = "seedream_edit",
    model: str = "seedream-4.5",
) -> str:
    """
    图生图/图像编辑 - 根据输入图片和提示词生成新图像
    
    使用 ByteDance Seedream Edit 模型，支持基于多张图片的编辑操作。
    可用于：产品替换、风格迁移、图像合成、文字添加等。
    
    Args:
        prompt: 编辑指令，描述如何处理输入图片
                例如: "将图1中的产品替换为图2中的产品"
        image_urls: 输入图片列表，可以是:
                   - 网络URL (http:// 或 https:// 开头)
                   - 本地文件路径 (自动转换为base64)
        image_size: 输出图像分辨率 - "auto_2K", "auto_4K", "2K", "4K"
        num_images: 生成图像数量 (1-6)
        save_path: 本地保存路径 (可选，留空则只返回URL)
        filename_prefix: 文件名前缀，生成的文件命名为 {prefix}_{index}.png
        model: 模型选择 - "seedream-4.5"(默认,风格一致性强), "seedream-4.0"(速度快,真实感强)
        
    Returns:
        JSON格式结果: {"success": true, "urls": [...], "files": [...], "seed": 42, "model": "...", "model_version": "..."}
    """
    result = _generate_image_edit_core(
        prompt=prompt,
        image_urls=image_urls,
        image_size=_normalize_size(image_size),
        num_images=num_images,
        save_to_path=save_path if save_path else None,
        filename_prefix=filename_prefix,
        model=model,
    )
    return json.dumps(result, ensure_ascii=False, indent=2)


@tool
def image_to_image_advanced(
    prompt: str,
    image_urls: List[str],
    image_size: str = "auto_2K",
    num_images: int = 1,
    max_images: int = 1,
    seed: int = -1,
    save_path: str = "",
    filename_prefix: str = "seedream_edit",
    model: str = "seedream-4.5",
) -> str:
    """
    图生图高级版 - 更多参数控制的图像编辑
    
    提供更精细的参数控制，适用于需要复现结果或批量生成的场景。
    
    Args:
        prompt: 编辑指令，描述如何处理输入图片
        image_urls: 输入图片列表 (支持网络URL和本地路径)
        image_size: 输出图像分辨率 - "auto_2K", "auto_4K", "2K", "4K"
        num_images: 独立生成次数 (1-6)
        max_images: 每次生成的最大图像数 (1-6)
        seed: 随机种子 (-1 表示随机)，用于复现结果
        save_path: 本地保存路径 (可选)
        filename_prefix: 文件名前缀
        model: 模型选择 - "seedream-4.5"(默认,风格一致性强), "seedream-4.0"(速度快,真实感强)
        
    Returns:
        JSON格式结果: {"success": true, "urls": [...], "count": N, "seed": 42, "model": "...", "model_version": "..."}
    """
    result = _generate_image_edit_core(
        prompt=prompt,
        image_urls=image_urls,
        image_size=_normalize_size(image_size),
        num_images=num_images,
        max_images=max_images,
        seed=seed if seed >= 0 else None,
        save_to_path=save_path if save_path else None,
        filename_prefix=filename_prefix,
        model=model,
    )
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
# 便捷函数 - 非 Tool 版本，供直接调用
# ============================================================================

def generate_image(
    prompt: str,
    aspect_ratio: Optional[str] = None,
    image_size: str = "auto_2K",
    width: Optional[int] = None,
    height: Optional[int] = None,
    num_images: int = 1,
    max_images: int = 1,
    seed: Optional[int] = None,
    enable_safety_checker: bool = True,
    save_to_path: Optional[str] = None,
    filename_prefix: str = "seedream",
    api_url: Optional[str] = None,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
) -> Dict[str, Any]:
    """
    直接调用图像生成 (非 LangChain Tool 版本)
    
    提供完整参数控制，适合在代码中直接调用。
    
    Args:
        prompt: 图像描述提示词
        aspect_ratio: 宽高比 (可选)
        image_size: 分辨率 "auto_2K"/"auto_4K"/"2K"/"4K"/"custom"
        width/height: 自定义尺寸 (image_size="custom"时)
        num_images: 独立生成次数 (1-6)
        max_images: 每次生成最大图像数 (1-6)
        seed: 随机种子
        enable_safety_checker: 是否启用安全检查
        save_to_path: 本地保存路径
        filename_prefix: 文件名前缀
        api_url: 自定义 API 地址
        api_key: 自定义 API Key
        model: 模型名称 (seedream-4.5, seedream-4.0)，默认 seedream-4.5
    
    Returns:
        生成结果字典
    """
    return _generate_image_core(
        prompt=prompt,
        image_size=_normalize_size(image_size),
        width=width,
        height=height,
        aspect_ratio=aspect_ratio,
        num_images=num_images,
        max_images=max_images,
        seed=seed,
        enable_safety_checker=enable_safety_checker,
        save_to_path=save_to_path,
        filename_prefix=filename_prefix,
        api_url=api_url,
        api_key=api_key,
        model=model,
    )


def edit_image(
    prompt: str,
    image_urls: List[str],
    image_size: str = "auto_2K",
    width: Optional[int] = None,
    height: Optional[int] = None,
    num_images: int = 1,
    max_images: int = 1,
    seed: Optional[int] = None,
    enable_safety_checker: bool = True,
    save_to_path: Optional[str] = None,
    filename_prefix: str = "seedream_edit",
    api_url: Optional[str] = None,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
) -> Dict[str, Any]:
    """
    直接调用图生图/图像编辑 (非 LangChain Tool 版本)
    
    提供完整参数控制，适合在代码中直接调用。
    
    Args:
        prompt: 编辑指令，描述如何处理输入图片
        image_urls: 输入图片列表 (网络URL或本地路径)
        image_size: 分辨率 "auto_2K"/"auto_4K"/"2K"/"4K"/"custom"
        width/height: 自定义尺寸 (image_size="custom"时)
        num_images: 独立生成次数 (1-6)
        max_images: 每次生成最大图像数 (1-6)
        seed: 随机种子
        enable_safety_checker: 是否启用安全检查
        save_to_path: 本地保存路径
        filename_prefix: 文件名前缀
        api_url: 自定义 API 地址
        api_key: 自定义 API Key
        model: 模型名称 (seedream-4.5, seedream-4.0)，默认 seedream-4.5
    
    Returns:
        生成结果字典
    """
    return _generate_image_edit_core(
        prompt=prompt,
        image_urls=image_urls,
        image_size=_normalize_size(image_size),
        width=width,
        height=height,
        num_images=num_images,
        max_images=max_images,
        seed=seed,
        enable_safety_checker=enable_safety_checker,
        save_to_path=save_to_path,
        filename_prefix=filename_prefix,
        api_url=api_url,
        api_key=api_key,
        model=model,
    )


# ============================================================================
# 工具列表 - 供 Agent 使用
# ============================================================================

# 原有工具列表 (保持兼容)
SEEDREAM_TOOLS = [
    seedream_text_to_image,
    seedream_image_to_image,
    seedream_generate_sequence,
]

# 扩展工具列表
IMAGE_GEN_TOOLS = [
    text_to_image,
    text_to_image_custom_size,
    generate_multiple_images,
    image_to_image,
    image_to_image_advanced,
]

# 所有工具
ALL_IMAGE_TOOLS = SEEDREAM_TOOLS + IMAGE_GEN_TOOLS


# ============================================================================
# 导出
# ============================================================================

__all__ = [
    # LangChain Tools - 原有接口
    "seedream_text_to_image",
    "seedream_image_to_image",
    "seedream_generate_sequence",
    # LangChain Tools - 扩展接口
    "text_to_image",
    "text_to_image_custom_size",
    "generate_multiple_images",
    "image_to_image",
    "image_to_image_advanced",
    # 便捷函数
    "generate_image",
    "edit_image",
    # 内部核心函数 (供其他模块直接调用)
    "_generate_image_core",
    "_generate_image_edit_core",
    "_normalize_size",
    # 工具列表
    "SEEDREAM_TOOLS",
    "IMAGE_GEN_TOOLS",
    "ALL_IMAGE_TOOLS",
    # 枚举
    "ImageSize",
    "AspectRatio",
    # 配置
    "FAL_API_URL",
    "FAL_API_KEY",
    "SEEDREAM_MODEL",
    "SEEDREAM_EDIT_MODEL",
    # 模型信息
    "IMAGE_MODELS_INFO",
    "get_available_image_models",
]
