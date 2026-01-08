# -*- coding: utf-8 -*-
"""
Fal.ai 图片生成供应商

统一的图片生成供应商，通过 fal.ai API 访问多种图片生成模型。

支持的模型系列:
- Seedream (即梦): seedream-4.5, seedream-4.0 (ByteDance)
- Nano Banana: nano-banana, nano-banana-pro (fal.ai)

支持的模式:
- text-to-image (t2i): 文生图
- image-to-image (i2i): 图生图/图像编辑

使用示例:
    from backend.services.media.providers.fal_image import FalImageProvider
    
    provider = FalImageProvider()
    
    # 文生图 - Seedream 模型
    result = provider.text_to_image(
        prompt="A beautiful sunset over the ocean",
        model="seedream-4.5",
        size="2K",
        aspect_ratio="16:9"
    )
    
    # 图生图 - Seedream 模型
    result = provider.image_to_image(
        prompt="Transform this image to anime style",
        image_urls=["https://example.com/image.jpg"],
        model="seedream-4.5"
    )
    
    # 文生图 - Nano Banana 模型
    result = provider.text_to_image(
        prompt="A black lab swimming in a pool",
        model="nano-banana",
        aspect_ratio="16:9",
        num_images=1,
        output_format="png"
    )
    
    # 图片编辑 - Nano Banana 模型
    result = provider.image_to_image(
        prompt="make the man wear sunglasses",
        image_urls=["https://example.com/photo.jpg"],
        model="nano-banana",
        aspect_ratio="auto",  # 默认保持原图比例
        output_format="png"
    )
    
    # 高清文生图 - Nano Banana Pro 模型
    result = provider.text_to_image(
        prompt="A stunning landscape photo",
        model="nano-banana-pro",
        aspect_ratio="16:9",
        resolution="2K",  # 支持 1K/2K/4K
        enable_web_search=True,  # 启用网络搜索增强
        output_format="png"
    )

向后兼容:
    # 保留 SeedreamProvider 别名以保持向后兼容
    SeedreamProvider = FalImageProvider
"""

from .provider import FalImageProvider
from .config import (
    FAL_IMAGE_CONFIG,
    # 向后兼容的别名
    SEEDREAM_CONFIG,
    DEFAULT_MODEL,
    DEFAULT_SIZE,
    DEFAULT_ASPECT_RATIO,
    # 模型系列常量
    SEEDREAM_MODELS,
    NANO_BANANA_MODELS,
)

# 向后兼容别名
SeedreamProvider = FalImageProvider

__all__ = [
    # 主要导出
    "FalImageProvider",
    "FAL_IMAGE_CONFIG",
    # 向后兼容
    "SeedreamProvider",
    "SEEDREAM_CONFIG",
    # 常量
    "DEFAULT_MODEL",
    "DEFAULT_SIZE",
    "DEFAULT_ASPECT_RATIO",
    "SEEDREAM_MODELS",
    "NANO_BANANA_MODELS",
]
