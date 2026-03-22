# -*- coding: utf-8 -*-
"""
Seedance 视频生成供应商 (火山引擎方舟 Ark API)

支持 Seedance 1.5 Pro 和 Seedance 2.0。
"""

from .provider import SeedanceProvider
from .config import SEEDANCE_CONFIG

__all__ = ["SeedanceProvider", "SEEDANCE_CONFIG"]

