"""
🎨 CharacterVisualAgent - 人物视觉设计 Agent

负责根据角色信息和风格锚点生成 AI 绘图提示词，并调用绘图工具生成角色视觉图像。

核心功能:
1. 接收 CharacterAgent 提取的人物信息和 StyleAnchorAgent 的风格锚点
2. 融合风格信息，生成符合风格的 AI 绘图提示词
3. 调用 Seedream 4.5 绘图工具生成角色视觉图像

主要组件:
- CharacterVisualAgent: 主控制器
- CharacterVisualGenerator: 核心生成逻辑
- PromptGenerator: 提示词生成器
"""

import logging

# 配置 character_visual_agent 的 logger
logger = logging.getLogger("character_visual_agent")

def setup_logging(
    level: int = logging.INFO,
    format_str: str = "%(asctime)s | %(name)s | %(levelname)s | %(message)s",
    datefmt: str = "%Y-%m-%d %H:%M:%S"
):
    """
    设置 CharacterVisualAgent 日志配置
    
    Args:
        level: 日志级别 (默认 INFO)
        format_str: 日志格式
        datefmt: 日期格式
    """
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(format_str, datefmt=datefmt))
    logger.addHandler(handler)
    logger.setLevel(level)
    return logger

from .agent import CharacterVisualAgent
from .generator import (
    CharacterVisualGenerator,
    CharacterVisualRequest,
    CharacterVisualResult,
    ImageResult,
    SeedreamConfig,
    ConcurrencyConfig,
)

__all__ = [
    # 主入口
    "CharacterVisualAgent",
    # 生成器
    "CharacterVisualGenerator",
    # 数据模型
    "CharacterVisualRequest",
    "CharacterVisualResult",
    "ImageResult",
    "SeedreamConfig",
    "ConcurrencyConfig",
    # 日志
    "logger",
    "setup_logging",
]

