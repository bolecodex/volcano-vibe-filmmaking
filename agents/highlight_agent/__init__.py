"""
🌟 HighlightAgent - 小说亮点分析 Agent

功能:
- 分析小说/剧本内容
- 生成内容梗概（标题、类型、概要、核心冲突等）
- 提取剧本亮点（3-5个精彩看点）

输入:
- 小说/剧本文本内容

输出:
- 内容梗概
- 剧本亮点列表

使用示例:
    from agents.highlight_agent import HighlightAgent, analyze_novel_highlights
    
    # 方式1: 使用 Agent 类
    agent = HighlightAgent()
    result = agent.analyze_content(novel_content)
    print(result["formatted_output"])
    
    # 方式2: 使用便捷函数
    result = analyze_novel_highlights(novel_content)
    print(result["formatted_output"])

领域模型从 core.domain 导入
"""

from .agent import HighlightAgent, analyze_novel_highlights
from .extractor import HighlightExtractor

# 领域模型从 core.domain 导入
from core.domain.highlight import (
    HighlightType,
    Highlight,
    Synopsis,
    HighlightAnalysis,
    HighlightState,
)

__all__ = [
    # Agent
    "HighlightAgent",
    "analyze_novel_highlights",
    "HighlightExtractor",
    # 领域模型
    "HighlightType",
    "Highlight",
    "Synopsis",
    "HighlightAnalysis",
    "HighlightState",
]

