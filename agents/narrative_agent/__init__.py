"""
📖 叙事结构Agent模块

提供叙事结构分析功能，包括：
- 情节分析：幕结构、冲突、情节节点
- 故事线分析：主线、支线、人物弧光
- 时间线和视角分析

模型已迁移至 core/domain/narrative.py

使用示例:
    from agents.narrative_agent import NarrativeAgent
    
    agent = NarrativeAgent(work_dir="./my_novel_project")
    result = agent.process()
    
    # 或使用直接模式（更快）
    result = agent.process_direct()
"""

from .agent import NarrativeAgent
from .extractor import NarrativeExtractor

# 领域模型从 core.domain 导入
from core.domain import (
    # 状态
    NarrativeState,
    # 中间结果
    ChapterAnalysis,
    BatchNarrativeAnalysis,
    # 输出模型
    NarrativeStructure,
    # 情节分析
    ActType,
    Act,
    ConflictType,
    Conflict,
    PlotPointType,
    PlotPoint,
    # 故事线分析
    StorylineType,
    Storyline,
    ArcType,
    CharacterArc,
    TimelineEvent,
    POVStructure,
    POVAnalysis,
)

__all__ = [
    # 主要类
    "NarrativeAgent",
    "NarrativeExtractor",
    # 状态
    "NarrativeState",
    # 中间结果
    "ChapterAnalysis",
    "BatchNarrativeAnalysis",
    # 输出模型
    "NarrativeStructure",
    # 情节分析
    "ActType",
    "Act",
    "ConflictType",
    "Conflict",
    "PlotPointType",
    "PlotPoint",
    # 故事线分析
    "StorylineType",
    "Storyline",
    "ArcType",
    "CharacterArc",
    "TimelineEvent",
    "POVStructure",
    "POVAnalysis",
]
