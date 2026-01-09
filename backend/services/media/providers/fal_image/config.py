# -*- coding: utf-8 -*-
"""
Fal.ai 图片生成供应商配置

支持多个模型系列:

## Seedream (即梦) - ByteDance
- seedream-4.5: 风格一致性强, 质量更高, 适合动漫和艺术风格
- seedream-4.0: 速度更快, 真实感强, 适合写实风格

## Nano Banana - fal.ai
- nano-banana: 轻量级文生图模型
- nano-banana-pro: 高级版，支持更高分辨率和网络搜索

支持的模式:
- text-to-image (t2i): 文生图
- image-to-image (i2i): 图生图/图像编辑
"""

from typing import Dict, List, Any

# ==============================================================================
#                              模型系列定义
# ==============================================================================

# Seedream (即梦) 模型系列
SEEDREAM_MODELS: List[Dict[str, Any]] = [
    {
        "model_id": "seedream-4.5",
        "model_name": "即梦 4.5",
        "model_name_en": "Seedream 4.5",
        "series": "seedream",
        "description": "风格一致性强，质量更高，适合动漫和艺术风格",
        "description_en": "Strong style consistency, higher quality, suitable for anime and artistic styles",
        "provider": "ByteDance",
        "is_default": True,
        "api_type": "async",
        "supported_modes": ["t2i", "i2i"],
        "supported_aspect_ratios": ["1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3", "21:9"],
        "supported_sizes": ["2K", "4K", "custom"],
        "max_resolution": "4K",
        "quality_tier": "high",
        "quality_score": 8.5,
        "avg_time": 15,
        "cost_per_unit": 0.02,
        "max_images_per_request": 6,
        "supports_seed": True,
        "supports_safety_checker": True,
    },
    {
        "model_id": "seedream-4.0",
        "model_name": "即梦 4.0",
        "model_name_en": "Seedream 4.0",
        "series": "seedream",
        "description": "速度更快，真实感强，适合写实风格",
        "description_en": "Faster speed, strong realism, suitable for realistic styles",
        "provider": "ByteDance",
        "is_default": False,
        "api_type": "async",
        "supported_modes": ["t2i", "i2i"],
        "supported_aspect_ratios": ["1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3"],
        "supported_sizes": ["2K", "4K"],
        "max_resolution": "4K",
        "quality_tier": "standard",
        "quality_score": 7.5,
        "avg_time": 8,
        "cost_per_unit": 0.01,
        "is_fast": True,
        "max_images_per_request": 6,
        "supports_seed": True,
        "supports_safety_checker": True,
    },
]

# Nano Banana 模型系列
NANO_BANANA_MODELS: List[Dict[str, Any]] = [
    {
        "model_id": "nano-banana",
        "model_name": "Nano Banana",
        "model_name_en": "Nano Banana",
        "series": "nano-banana",
        "description": "轻量级文生图/图生图模型，支持多种宽高比和输出格式",
        "description_en": "Lightweight text-to-image and image editing model with various aspect ratios and output formats",
        "provider": "fal.ai",
        "is_default": False,
        "api_type": "async",
        "supported_modes": ["t2i", "i2i"],
        "supported_aspect_ratios": ["auto", "21:9", "16:9", "3:2", "4:3", "5:4", "1:1", "4:5", "3:4", "2:3", "9:16"],
        "supported_output_formats": ["jpeg", "png", "webp"],
        "quality_tier": "standard",
        "quality_score": 7.0,
        "avg_time": 10,
        "cost_per_unit": 0.01,
        "is_fast": True,
        "max_images_per_request": 4,
        "supports_seed": False,
        "supports_safety_checker": False,
    },
    {
        "model_id": "nano-banana-pro",
        "model_name": "Nano Banana Pro",
        "model_name_en": "Nano Banana Pro",
        "series": "nano-banana",
        "description": "高级版文生图/图生图模型，支持更高分辨率(1K/2K/4K)和网络搜索增强",
        "description_en": "Pro text-to-image and image editing model with higher resolution (1K/2K/4K) and web search enhancement",
        "provider": "fal.ai",
        "is_default": False,
        "api_type": "async",
        "supported_modes": ["t2i", "i2i"],
        "supported_aspect_ratios": ["auto", "21:9", "16:9", "3:2", "4:3", "5:4", "1:1", "4:5", "3:4", "2:3", "9:16"],
        "supported_resolutions": ["1K", "2K", "4K"],
        "supported_output_formats": ["jpeg", "png", "webp"],
        "quality_tier": "high",
        "quality_score": 8.0,
        "avg_time": 12,
        "cost_per_unit": 0.02,
        "max_images_per_request": 4,
        "supports_seed": False,
        "supports_safety_checker": False,
        "supports_web_search": True,
    },
]

# ==============================================================================
#                              API 端点映射
# ==============================================================================

# Text-to-Image API 端点
T2I_MODEL_ENDPOINTS: Dict[str, str] = {
    # Seedream 系列
    "seedream-4.5": "va.fal-ai/bytedance/seedream/v4.5/text-to-image",
    "seedream-4.0": "va.fal-ai/bytedance/seedream/v4/text-to-image",
    # Nano Banana 系列
    "nano-banana": "va.fal-ai/nano-banana",
    "nano-banana-pro": "va.fal-ai/nano-banana-pro",
}

# Image-to-Image / Edit API 端点
I2I_MODEL_ENDPOINTS: Dict[str, str] = {
    # Seedream 系列
    "seedream-4.5": "va.fal-ai/bytedance/seedream/v4.5/edit",
    "seedream-4.0": "va.fal-ai/bytedance/seedream/v4/edit",
    # Nano Banana 系列
    "nano-banana": "va.fal-ai/nano-banana/edit",
    "nano-banana-pro": "va.fal-ai/nano-banana-pro/edit",
}

# ==============================================================================
#                              主配置
# ==============================================================================

# 导入统一 API 配置
from core.config.api_config import get_media_queue_url, API_KEY_ENV_NAME

FAL_IMAGE_CONFIG: Dict[str, Any] = {
    # 供应商信息
    "provider_id": "fal_image",
    "provider_name": "Fal 图片",
    "provider_name_en": "Fal Image",
    
    # API 配置 (异步队列模式) - 使用统一配置
    "fal_queue_url": get_media_queue_url(),
    "api_key_env": API_KEY_ENV_NAME,  # 统一使用 SORA2_API_KEY
    "api_type": "async",
    "media_type": "image",
    
    # 状态查询基础路径 (用于异步查询)
    "bytedance_requests_base": "fal-ai/bytedance/requests",
    
    # 模型端点映射
    "model_mapping": T2I_MODEL_ENDPOINTS,
    "edit_model_mapping": I2I_MODEL_ENDPOINTS,
    
    # 支持的尺寸规格 (Seedream 专用)
    "supported_sizes": ["2K", "4K", "auto_2K", "auto_4K", "custom"],
    "size_mapping": {
        "2K": "auto_2K",
        "4K": "auto_4K",
        "auto_2K": "auto_2K",
        "auto_4K": "auto_4K",
        "custom": "custom",
    },
    
    # 支持的宽高比 (通用)
    "supported_aspect_ratios": [
        "1:1",      # 正方形
        "16:9",     # 横屏
        "9:16",     # 竖屏
        "4:3",      # 传统横屏
        "3:4",      # 传统竖屏
        "3:2",      # 摄影横屏
        "2:3",      # 摄影竖屏
        "21:9",     # 超宽屏
    ],
    
    # 模型列表 (合并所有系列)
    "models": SEEDREAM_MODELS + NANO_BANANA_MODELS,
    
    # 模型系列索引 (便于按系列查询)
    "model_series": {
        "seedream": SEEDREAM_MODELS,
        "nano-banana": NANO_BANANA_MODELS,
    },
}

# ==============================================================================
#                              向后兼容
# ==============================================================================

# 保留原有的 SEEDREAM_CONFIG 别名
SEEDREAM_CONFIG = FAL_IMAGE_CONFIG

# ==============================================================================
#                              默认值
# ==============================================================================

DEFAULT_MODEL = "seedream-4.5"
DEFAULT_SIZE = "auto_2K"
DEFAULT_ASPECT_RATIO = "1:1"

# ==============================================================================
#                              辅助函数
# ==============================================================================

def get_model_series(model_id: str) -> str:
    """获取模型所属系列"""
    for model in FAL_IMAGE_CONFIG["models"]:
        if model["model_id"] == model_id:
            return model.get("series", "unknown")
    return "unknown"


def is_seedream_model(model_id: str) -> bool:
    """判断是否为 Seedream 系列模型"""
    return get_model_series(model_id) == "seedream"


def is_nano_banana_model(model_id: str) -> bool:
    """判断是否为 Nano Banana 系列模型"""
    return get_model_series(model_id) == "nano-banana"


def get_model_endpoint(model_id: str, is_edit: bool = False) -> str:
    """获取模型对应的 API 端点"""
    endpoints = I2I_MODEL_ENDPOINTS if is_edit else T2I_MODEL_ENDPOINTS
    return endpoints.get(model_id, endpoints.get(DEFAULT_MODEL))
