"""
🎨 图像生成工具模块 (LangChain Tool 版本)

提供 AI 图像生成能力:
- 即梦4.5 (Seedream 4.5) - 字节跳动高质量图像生成模型
- 支持文生图、图生图
- 支持多种分辨率和宽高比

所有工具统一为 LangChain Tool 格式，便于 Agent 调用。
"""

import os
import json
from typing import Dict, Any, List, Optional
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
# 枚举定义
# ============================================================================

class ImageSize(str, Enum):
    """图像分辨率"""
    SIZE_2K = "2K"  # 2048px
    SIZE_4K = "4K"  # 4096px
    CUSTOM = "custom"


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
# 内部核心实现 (私有函数)
# ============================================================================

def _get_replicate_client():
    """获取 Replicate 客户端"""
    try:
        import replicate
    except ImportError:
        raise ImportError("未安装 replicate 库。请运行: pip install replicate")
    
    if not os.environ.get("REPLICATE_API_TOKEN"):
        raise ValueError("未设置 REPLICATE_API_TOKEN 环境变量")
    
    return replicate


def _generate_image_core(
    prompt: str,
    size: str = "2K",
    aspect_ratio: str = "1:1",
    width: Optional[int] = None,
    height: Optional[int] = None,
    image_input: Optional[List[str]] = None,
    sequential_image_generation: str = "disabled",
    max_images: int = 1,
    save_to_path: Optional[str] = None,
    image_format: str = "png",
    filename_prefix: str = "seedream",
) -> Dict[str, Any]:
    """
    核心图像生成实现 (内部使用)
    
    Args:
        prompt: 图像描述提示词
        size: 分辨率 "2K"/"4K"/"custom"
        aspect_ratio: 宽高比
        width/height: 自定义尺寸 (size="custom"时)
        image_input: 参考图像URL列表 (图生图)
        sequential_image_generation: "disabled"/"auto"
        max_images: 最大图像数 (1-15)
        save_to_path: 本地保存路径
        image_format: "png"/"jpg"
        filename_prefix: 文件名前缀，生成的文件命名为 {prefix}_{index}.{ext}
    
    Returns:
        生成结果字典
    """
    try:
        replicate = _get_replicate_client()
    except (ImportError, ValueError) as e:
        return {"success": False, "error": str(e)}
    
    # 构建输入参数
    input_params = {
        "prompt": prompt,
        "size": size,
        "aspect_ratio": aspect_ratio,
        "sequential_image_generation": sequential_image_generation,
    }
    
    if size == "custom":
        if width:
            input_params["width"] = max(1024, min(4096, width))
        if height:
            input_params["height"] = max(1024, min(4096, height))
    
    if image_input:
        input_params["image_input"] = image_input[:14]
    
    if sequential_image_generation == "auto":
        input_params["max_images"] = max(1, min(15, max_images))
    
    try:
        output = replicate.run("bytedance/seedream-4.5", input=input_params)
        
        urls = []
        for item in output:
            if hasattr(item, 'url'):
                urls.append(item.url)
            elif isinstance(item, str):
                urls.append(item)
        
        result = {"success": True, "urls": urls, "count": len(urls)}
        
        # 保存到本地
        if save_to_path and urls:
            saved_files = []
            save_dir = Path(save_to_path)
            save_dir.mkdir(parents=True, exist_ok=True)
            ext = "png" if image_format.lower() == "png" else "jpg"
            
            for index, item in enumerate(output):
                file_path = save_dir / f"{filename_prefix}_{index}.{ext}"
                try:
                    if hasattr(item, 'read'):
                        with open(file_path, "wb") as f:
                            f.write(item.read())
                        saved_files.append(str(file_path))
                except Exception as e:
                    result.setdefault("warnings", []).append(f"保存文件 {index} 失败: {str(e)}")
            
            result["files"] = saved_files
            result["format"] = ext
        
        return result
        
    except Exception as e:
        return {"success": False, "error": f"图像生成失败: {str(e)}"}


# ============================================================================
# LangChain Tool - 统一对外接口
# ============================================================================

@tool
def seedream_text_to_image(
    prompt: str,
    size: str = "2K",
    aspect_ratio: str = "1:1",
    save_path: str = "",
    filename_prefix: str = "seedream",
) -> str:
    """
    即梦4.5 文生图 - 根据文字描述生成图像
    
    Args:
        prompt: 图像描述提示词，建议使用详细的英文描述
        size: 图像分辨率 - "2K" (2048px) 或 "4K" (4096px)
        aspect_ratio: 宽高比 - "1:1"(正方形), "16:9"(横屏), "9:16"(竖屏), "4:3", "3:4"
        save_path: 本地保存路径 (可选，留空则只返回URL)
        filename_prefix: 文件名前缀，生成的文件命名为 {prefix}_{index}.png
        
    Returns:
        JSON格式结果: {"success": true, "urls": [...], "files": [...]}
    """
    result = _generate_image_core(
        prompt=prompt,
        size=size,
        aspect_ratio=aspect_ratio,
        save_to_path=save_path if save_path else None,
        filename_prefix=filename_prefix,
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
) -> str:
    """
    即梦4.5 图生图 - 基于参考图像生成新图像
    
    支持 HTTP URL 或 Base64 Data URL 格式的图像输入。
    
    Args:
        prompt: 图像描述/变换提示词
        reference_images: 参考图像，多个用 "|" 分隔 (支持URL或Base64 Data URL)
        size: 图像分辨率 - "2K" 或 "4K"
        aspect_ratio: 宽高比，默认 "match_input_image" 保持原图比例
        save_path: 本地保存路径 (可选)
        filename_prefix: 文件名前缀，生成的文件命名为 {prefix}_{index}.png
        
    Returns:
        JSON格式结果: {"success": true, "urls": [...], "files": [...]}
    """
    # 解析图像列表
    # 注意: 不能用逗号分隔，因为 Base64 Data URL 中包含逗号
    # 格式: "data:image/png;base64,iVBORw0..." 会被错误分割
    # 使用 "|" 作为分隔符，或者检测单个 Data URL
    images = []
    ref_str = reference_images.strip()
    
    if ref_str.startswith("data:"):
        # 单个 Base64 Data URL
        images = [ref_str]
    elif "|" in ref_str:
        # 使用 | 分隔多个图像
        images = [img.strip() for img in ref_str.split("|") if img.strip()]
    elif ref_str.startswith("http://") or ref_str.startswith("https://"):
        # HTTP URL，可以用逗号分隔（URL 中不会有逗号）
        images = [img.strip() for img in ref_str.split(",") if img.strip()]
    else:
        # 其他情况，当作单个图像处理
        images = [ref_str] if ref_str else []
    
    result = _generate_image_core(
        prompt=prompt,
        size=size,
        aspect_ratio=aspect_ratio,
        image_input=images,
        save_to_path=save_path if save_path else None,
        filename_prefix=filename_prefix,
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
) -> str:
    """
    即梦4.5 序列生成 - 生成多张相关联的图像
    
    适用于故事场景序列、角色表情变化、动作分解等场景。
    
    Args:
        prompt: 图像描述提示词
        max_images: 最大图像数量 (1-15)
        size: 图像分辨率
        aspect_ratio: 宽高比
        save_path: 本地保存路径 (可选)
        filename_prefix: 文件名前缀，生成的文件命名为 {prefix}_{index}.png
        
    Returns:
        JSON格式结果: {"success": true, "urls": [...], "count": N}
    """
    result = _generate_image_core(
        prompt=prompt,
        size=size,
        aspect_ratio=aspect_ratio,
        sequential_image_generation="auto",
        max_images=max_images,
        save_to_path=save_path if save_path else None,
        filename_prefix=filename_prefix,
    )
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================================
# 工具列表 - 供 Agent 使用
# ============================================================================

SEEDREAM_TOOLS = [
    seedream_text_to_image,
    seedream_image_to_image,
    seedream_generate_sequence,
]


# ============================================================================
# 导出
# ============================================================================

__all__ = [
    # LangChain Tools
    "seedream_text_to_image",
    "seedream_image_to_image",
    "seedream_generate_sequence",
    # 工具列表
    "SEEDREAM_TOOLS",
    # 枚举
    "ImageSize",
    "AspectRatio",
]
