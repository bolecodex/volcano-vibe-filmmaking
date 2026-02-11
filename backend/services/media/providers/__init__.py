# -*- coding: utf-8 -*-
"""
媒体生成供应商模块

统一导出所有供应商，供 Registry 使用。

可用供应商:
- FalImageProvider (fal_image): 图片生成 (Seedream via 火山引擎方舟 API)
- SeedanceProvider (seedance): 视频生成 (Seedance via 火山引擎方舟 API)

向后兼容:
- SeedreamProvider: FalImageProvider 的别名
"""

from .fal_image import FalImageProvider, SeedreamProvider
from .seedance import SeedanceProvider

# 所有可用供应商类（仅火山引擎方舟模型）
ALL_PROVIDERS = [
    FalImageProvider,
    SeedanceProvider,
]

__all__ = [
    # 主要导出
    "FalImageProvider",
    "SeedanceProvider",
    "ALL_PROVIDERS",
    # 向后兼容
    "SeedreamProvider",
]
