"""
📝 SummaryAgent - 章节概要分析 DeepAgent

功能:
- 并发生成所有章节概要
- 分层聚合生成全书总概要
- 提取关键元素（主线、转折点、高潮、结局）

两种实现:
- SummaryAgent: 基于 DeepAgent + ThreadPoolExecutor 的实现
- SummaryGraphAgent: 基于 LangGraph 图并发的实现 (推荐)
"""

from .agent import SummaryAgent
from .graph_agent import SummaryGraphAgent
from .models import ChapterSummary, OverallSummary, SummaryState

__all__ = [
    "SummaryAgent",
    "SummaryGraphAgent",
    "ChapterSummary",
    "OverallSummary", 
    "SummaryState",
]
