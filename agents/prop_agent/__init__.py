"""
🎭 PropAgent 模块

道具信息提取与生图提示词生成 Agent
- 从小说文本中精准提取道具信息
- 自动去重处理
- 根据用户指定画风生成生图提示词
"""

from .agent import PropAgent
from .extractor import PropExtractor
from .models import (
    Prop,
    PropExtractionResult,
    PropState,
)

__all__ = [
    # Agent
    "PropAgent",
    "PropExtractor",
    # Models
    "Prop",
    "PropExtractionResult",
    "PropState",
]
