# -*- coding: utf-8 -*-
"""
图片生成供应商 (火山引擎方舟 Ark API)

使用 Seedream (即梦) 模型通过方舟 API 生成图片。

支持的模式:
- text-to-image (t2i): 文生图
- image-to-image (i2i): 图生图/图像编辑

使用示例:
    from backend.services.media.providers.fal_image import FalImageProvider
    
    provider = FalImageProvider()
    result = provider.text_to_image(
        prompt="A beautiful sunset over the ocean",
        model="seedream-4.5",
        aspect_ratio="16:9"
    )
"""

from .provider import FalImageProvider
from .config import (
    FAL_IMAGE_CONFIG,
    SEEDREAM_CONFIG,
    DEFAULT_MODEL,
    DEFAULT_SIZE,
    DEFAULT_ASPECT_RATIO,
    SEEDREAM_MODELS,
)

# 向后兼容别名
SeedreamProvider = FalImageProvider

# 向后兼容: 空列表
NANO_BANANA_MODELS = []

__all__ = [
    "FalImageProvider",
    "FAL_IMAGE_CONFIG",
    "SeedreamProvider",
    "SEEDREAM_CONFIG",
    "DEFAULT_MODEL",
    "DEFAULT_SIZE",
    "DEFAULT_ASPECT_RATIO",
    "SEEDREAM_MODELS",
    "NANO_BANANA_MODELS",
]
