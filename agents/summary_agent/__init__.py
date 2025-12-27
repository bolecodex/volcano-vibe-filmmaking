"""
📝 SummaryAgent - 章节概要分析 DeepAgent

功能:
- 并发生成所有章节概要
- 分层聚合生成全书总概要
- 提取关键元素（主线、转折点、高潮、结局）

模型已迁移至 core/domain/summary.py

两种实现:
- SummaryAgent: 基于 DeepAgent + ThreadPoolExecutor 的实现
- SummaryGraphAgent: 基于 LangGraph 图并发的实现 (推荐)
"""

from .agent import SummaryAgent
from .graph_agent import SummaryGraphAgent

# 领域模型从 core.domain 导入
from core.domain import (
    ChapterSummary,
    OverallSummary,
    SummaryState,
)

__all__ = [
    "SummaryAgent",
    "SummaryGraphAgent",
    "ChapterSummary",
    "OverallSummary", 
    "SummaryState",
]
