"""
🎨 StylePromptAgent - 小说风格提示词生成 Agent

根据输入的小说内容，分析并生成详细的美术风格提示词。
用于指导 AI 绘画、视频制作等视觉化工作。

输出格式:
- 美术风格
- 基础画风风格词
- 详细风格描述
"""

from .agent import StylePromptAgent
from .extractor import StylePromptExtractor

__all__ = [
    "StylePromptAgent",
    "StylePromptExtractor",
]

