# Novel to Anime Agents
# 小说改编动漫系统 - Agent模块

from .llm_config import (
    # 配置类
    LLMConfig,
    # 全局配置管理
    get_llm_config,
    set_llm_config,
    configure_llm,
    create_llm,
    # 快速切换
    use_model,
    use_model_context,
    get_current_model,
    get_current_provider,
    # 预设管理
    MODEL_PRESETS,
    register_model_preset,
    list_model_presets,
)

# Chapter Splitter Agent (DeepAgent 实现)
from .splitter_agent import (
    ChapterSplitterAgent,
    ChapterSplitter,
    organize_novel,
    InputType,
    ChapterStatus,
    ChapterInfo,
    SplitState,
)

# Character Agent (人物提取)
from .character_agent import (
    CharacterAgent,
    CharacterExtractor,
    Character,
    Relationship,
    CharacterType,
    RelationType,
    CharacterState,
)

# Narrative Agent (叙事结构分析)
from .narrative_agent import (
    NarrativeAgent,
    NarrativeExtractor,
    NarrativeState,
    NarrativeStructure,
    ChapterAnalysis,
    BatchNarrativeAnalysis,
    ActType,
    Act,
    ConflictType,
    Conflict,
    PlotPointType,
    PlotPoint,
    StorylineType,
    Storyline,
    ArcType,
    CharacterArc,
    TimelineEvent,
    POVStructure,
)

# Summary Agent (章节概要)
from .summary_agent import (
    SummaryAgent,
    ChapterSummary,
    OverallSummary,
    SummaryState,
)

__all__ = [
    # 配置类
    'LLMConfig',
    # 全局配置管理
    'get_llm_config',
    'set_llm_config',
    'configure_llm',
    'create_llm',
    # 快速切换
    'use_model',
    'use_model_context',
    'get_current_model',
    'get_current_provider',
    # 预设管理
    'MODEL_PRESETS',
    'register_model_preset',
    'list_model_presets',
    # Chapter Splitter Agent
    'ChapterSplitterAgent',
    'ChapterSplitter',
    'organize_novel',
    'InputType',
    'ChapterStatus',
    'ChapterInfo',
    'SplitState',
    # Character Agent
    'CharacterAgent',
    'CharacterExtractor',
    'Character',
    'Relationship',
    'CharacterType',
    'RelationType',
    'CharacterState',
    # Narrative Agent
    'NarrativeAgent',
    'NarrativeExtractor',
    'NarrativeState',
    'NarrativeStructure',
    'ChapterAnalysis',
    'BatchNarrativeAnalysis',
    'ActType',
    'Act',
    'ConflictType',
    'Conflict',
    'PlotPointType',
    'PlotPoint',
    'StorylineType',
    'Storyline',
    'ArcType',
    'CharacterArc',
    'TimelineEvent',
    'POVStructure',
    # Summary Agent
    'SummaryAgent',
    'ChapterSummary',
    'OverallSummary',
    'SummaryState',
]

