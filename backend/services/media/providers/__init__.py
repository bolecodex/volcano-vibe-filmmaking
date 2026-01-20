# -*- coding: utf-8 -*-
"""
媒体生成供应商模块

统一导出所有供应商，供 Registry 使用。

可用供应商:
- FalImageProvider (fal_image): Fal.ai 图片生成 (支持 Seedream, Nano Banana 等模型)
- SeedanceProvider (seedance): Seedance 视频生成
- Sora2Provider (sora2): Sora2 视频生成
- VeoProvider (veo): Veo 视频生成 (veo3, veo3.1 等模型)

向后兼容:
- SeedreamProvider: FalImageProvider 的别名
"""

from .fal_image import FalImageProvider, SeedreamProvider
from .seedance import SeedanceProvider
from .sora2 import Sora2Provider
from .veo import VeoProvider

# 所有可用供应商类
# 视频模型顺序: Sora2 -> Veo -> Seedance
ALL_PROVIDERS = [
    FalImageProvider,
    Sora2Provider,
    VeoProvider,
    SeedanceProvider,
]

__all__ = [
    # 主要导出
    "FalImageProvider",
    "SeedanceProvider",
    "Sora2Provider",
    "VeoProvider",
    "ALL_PROVIDERS",
    # 向后兼容
    "SeedreamProvider",
]
