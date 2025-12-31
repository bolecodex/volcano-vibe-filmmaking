"""
🎬 SceneAgent - 场景提取分析 Agent

功能:
- 从小说章节中提取环境场景描述
- 并发处理多章节
- 合并相似场景去除重复
- 支持用户指定风格

两种实现:
- SceneAgent: 基于 DeepAgent 的实现
"""

from .agent import SceneAgent
from .extractor import SceneExtractor

# 领域模型从 core.domain 导入
from core.domain import (
    EnvironmentScene,
    SceneState,
)

__all__ = [
    "SceneAgent",
    "SceneExtractor",
    "EnvironmentScene",
    "SceneState",
]
