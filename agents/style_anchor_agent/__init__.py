"""
🎨 StyleAnchorAgent - 风格锚点提取 Agent

从小说中提取整体风格锚点，用于指导后续视觉化。

模型已迁移至 core/domain/style_anchor.py
"""

from .agent import StyleAnchorAgent
from .extractor import StyleAnchorExtractor

# 领域模型从 core.domain 导入
from core.domain import (
    StyleAnchor,
    StyleAnchorState,
)

__all__ = [
    "StyleAnchorAgent",
    "StyleAnchorExtractor",
    "StyleAnchor",
    "StyleAnchorState",
]
