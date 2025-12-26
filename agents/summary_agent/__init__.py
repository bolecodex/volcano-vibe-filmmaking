"""
📝 SummaryAgent - 章节概要分析 DeepAgent

功能:
- 并发生成所有章节概要
- 分层聚合生成全书总概要
- 提取关键元素（主线、转折点、高潮、结局）
"""

from .agent import SummaryAgent
from .models import ChapterSummary, OverallSummary, SummaryState

__all__ = [
    "SummaryAgent",
    "ChapterSummary",
    "OverallSummary", 
    "SummaryState",
]
