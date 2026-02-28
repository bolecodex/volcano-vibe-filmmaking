# -*- coding: utf-8 -*-
"""
图片生成供应商配置 (火山引擎方舟 Ark API)

使用 Seedream (即梦) 模型通过方舟 API 生成图片。
API 端点: POST /api/v3/images/generations (OpenAI 兼容格式)

支持的模式:
- text-to-image (t2i): 文生图
- image-to-image (i2i): 图生图/图像编辑
"""

from typing import Dict, List, Any

# ==============================================================================
#                              模型定义
# ==============================================================================

SEEDREAM_MODELS: List[Dict[str, Any]] = [
    {
        "model_id": "seedream-5.0",
        "model_name": "即梦 5.0",
        "model_name_en": "Seedream 5.0",
        "series": "seedream",
        "description": "最新版本，质量更高，细节更丰富，适合动漫与艺术风格",
        "provider": "ByteDance",
        "is_default": True,
        "api_type": "async",
        "supported_modes": ["t2i", "i2i"],
        "supported_aspect_ratios": ["1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3", "21:9"],
        "supported_sizes": ["1920x1920", "2560x1440", "1440x2560", "2240x1680", "1680x2240"],
        "quality_tier": "high",
        "quality_score": 9.0,
        "avg_time": 15,
        "cost_per_unit": 0.02,
        "max_images_per_request": 4,
        "supports_seed": True,
    },
    {
        "model_id": "seedream-4.5",
        "model_name": "即梦 4.5",
        "model_name_en": "Seedream 4.5",
        "series": "seedream",
        "description": "风格一致性强，质量更高，适合动漫和艺术风格",
        "provider": "ByteDance",
        "is_default": False,
        "api_type": "async",
        "supported_modes": ["t2i", "i2i"],
        "supported_aspect_ratios": ["1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3", "21:9"],
        "supported_sizes": ["1920x1920", "2560x1440", "1440x2560", "2240x1680", "1680x2240"],
        "quality_tier": "high",
        "quality_score": 8.5,
        "avg_time": 15,
        "cost_per_unit": 0.02,
        "max_images_per_request": 4,
        "supports_seed": True,
    },
]

# ==============================================================================
#                              方舟 API 模型名称映射
# ==============================================================================

# model_id -> 方舟 API model 参数
ARK_MODEL_MAPPING: Dict[str, str] = {
    "seedream-5.0": "doubao-seedream-5-0-260128",
    "seedream-4.5": "doubao-seedream-4-5-251128",
}

# ==============================================================================
#                              主配置
# ==============================================================================

from core.config.api_config import get_api_base_url, get_api_key

FAL_IMAGE_CONFIG: Dict[str, Any] = {
    # 供应商信息
    "provider_id": "fal_image",
    "provider_name": "即梦图片",
    "provider_name_en": "Seedream Image",
    
    # API 配置
    "api_type": "async",
    "media_type": "image",
    
    # 模型列表
    "models": SEEDREAM_MODELS,
    
    # 支持的宽高比
    "supported_aspect_ratios": [
        "1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3", "21:9",
    ],
    
    # 尺寸映射 (宽高比 -> 像素尺寸)
    # 方舟 Seedream 要求至少 3686400 像素 (约 1920x1920)
    "aspect_ratio_to_size": {
        "1:1": "1920x1920",
        "16:9": "2560x1440",
        "9:16": "1440x2560",
        "4:3": "2240x1680",
        "3:4": "1680x2240",
        "3:2": "2400x1600",
        "2:3": "1600x2400",
        "21:9": "2940x1260",
    },
}

# 向后兼容
SEEDREAM_CONFIG = FAL_IMAGE_CONFIG

# ==============================================================================
#                              默认值
# ==============================================================================

DEFAULT_MODEL = "seedream-5.0"
DEFAULT_SIZE = "1920x1920"
DEFAULT_ASPECT_RATIO = "1:1"

# ==============================================================================
#                              辅助函数
# ==============================================================================

def get_ark_model_name(model_id: str) -> str:
    """获取方舟 API 的模型名称"""
    return ARK_MODEL_MAPPING.get(model_id, ARK_MODEL_MAPPING[DEFAULT_MODEL])


def get_size_from_aspect_ratio(aspect_ratio: str) -> str:
    """根据宽高比获取像素尺寸"""
    return FAL_IMAGE_CONFIG["aspect_ratio_to_size"].get(aspect_ratio, DEFAULT_SIZE)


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
    """不再支持 nano-banana"""
    return False


def get_model_endpoint(model_id: str, is_edit: bool = False) -> str:
    """获取模型端点 (向后兼容，返回方舟模型名称)"""
    return get_ark_model_name(model_id)
