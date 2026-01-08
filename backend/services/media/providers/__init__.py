# -*- coding: utf-8 -*-
"""
媒体生成供应商模块

统一导出所有供应商，供 Registry 使用。

可用供应商:
- FalImageProvider (fal_image): Fal.ai 图片生成 (支持 Seedream, Nano Banana 等模型)
- SeedanceProvider (seedance): Seedance 视频生成
- Sora2Provider (sora2): Sora2 视频生成

向后兼容:
- SeedreamProvider: FalImageProvider 的别名
"""

from .fal_image import FalImageProvider, SeedreamProvider
from .seedance import SeedanceProvider
from .sora2 import Sora2Provider

# 所有可用供应商类
ALL_PROVIDERS = [
    FalImageProvider,
    SeedanceProvider,
    Sora2Provider,
]

__all__ = [
    # 主要导出
    "FalImageProvider",
    "SeedanceProvider",
    "Sora2Provider",
    "ALL_PROVIDERS",
    # 向后兼容
    "SeedreamProvider",
]
