# -*- coding: utf-8 -*-
"""
Veo 视频生成供应商

支持 Google Veo 系列模型：
- veo3: 快速首帧
- veo3.1: 快速首尾帧
- veo3-pro: 高质量
- veo3.1-pro: 高质量
- veo3.1-components: 多图参考
"""

from .provider import VeoProvider

__all__ = ["VeoProvider"]
