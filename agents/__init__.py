# Novel to Anime Agents
# 小说改编动漫系统 - Agent模块

# LLM 配置从 core 导入
from core.config import (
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

# 为了向后兼容，也从本地 llm_config 重新导出（将在未来版本移除）
# 注意：新代码应该使用 from core.config import ...

# Chapter Splitter Agent (DeepAgent 实现)
from .splitter_agent import (
    ChapterSplitterAgent,
    ChapterSplitter,
    organize_novel,
)

# 领域模型从 core.domain 导入
from core.domain import (
    # Chapter
    InputType,
    ChapterStatus,
    ChapterInfo,
    SplitState,
    # Character
    CharacterType,
    RelationType,
    Character,
    Relationship,
    CharacterState,
    # Narrative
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
    ChapterAnalysis,
    BatchNarrativeAnalysis,
    NarrativeStructure,
    NarrativeState,
    # Summary
    ChapterSummary,
    OverallSummary,
    SummaryState,
)

# Character Agent (人物提取)
from .character_agent import (
    CharacterAgent,
    CharacterExtractor,
)

# Narrative Agent (叙事结构分析)
from .narrative_agent import (
    NarrativeAgent,
    NarrativeExtractor,
)

# Summary Agent (章节概要)
from .summary_agent import (
    SummaryAgent,
)

# 图像生成工具 (即梦4.5 Seedream) - LangChain Tool 版本
from .image_tools import (
    # LangChain Tools
    seedream_text_to_image,
    seedream_image_to_image,
    seedream_generate_sequence,
    # 工具列表
    SEEDREAM_TOOLS,
    # 枚举
    ImageSize,
    AspectRatio,
)

# Character Visual Agent (人物视觉设计)
from .character_visual_agent import (
    CharacterVisualAgent,
    CharacterVisualGenerator,
    CharacterVisualRequest,
    CharacterVisualResult,
    ImageResult,
    SeedreamConfig,
    ConcurrencyConfig,
)

# Viral Detector Agent (爆点识别)
from .viral_detector import (
    ViralDetectorAgent,
    ViralMomentDetector,
)

# Short Drama Adapter Agent (短剧适配)
from .short_drama_adapter import (
    ShortDramaAdapterAgent,
    ShortDramaAdapter,
)

# Anime Enhancer Agent (动漫特效增强)
from .anime_enhancer import (
    AnimeEnhancerAgent,
    AnimeEffectEnhancer,
)

# Prop Agent (道具提取)
from .prop_agent import (
    PropAgent,
    PropExtractor,
    Prop,
    PropExtractionResult,
    PropState,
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
    # 图像生成工具 (即梦4.5 Seedream) - LangChain Tools
    'seedream_text_to_image',
    'seedream_image_to_image',
    'seedream_generate_sequence',
    'SEEDREAM_TOOLS',
    'ImageSize',
    'AspectRatio',
    # Character Visual Agent (人物视觉设计)
    'CharacterVisualAgent',
    'CharacterVisualGenerator',
    'CharacterVisualRequest',
    'CharacterVisualResult',
    'ImageResult',
    'SeedreamConfig',
    'ConcurrencyConfig',
    # Viral Detector Agent (爆点识别)
    'ViralDetectorAgent',
    'ViralMomentDetector',
    # Short Drama Adapter Agent (短剧适配)
    'ShortDramaAdapterAgent',
    'ShortDramaAdapter',
    # Anime Enhancer Agent (动漫特效增强)
    'AnimeEnhancerAgent',
    'AnimeEffectEnhancer',
    # Prop Agent (道具提取)
    'PropAgent',
    'PropExtractor',
    'Prop',
    'PropExtractionResult',
    'PropState',
]
