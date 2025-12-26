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

# Novel Chapter Agent (DeepAgent 实现)
from .novel_agent import (
    NovelChapterAgent,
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

# Style Anchor Agent (整体风格锚点)
from .style_anchor_agent import (
    StyleAnchorAgent,
    StyleAnchorExtractor,
    StyleAnchor,
    StyleAnchorState,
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
    # Novel Chapter Agent
    'NovelChapterAgent',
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

    # Style Anchor Agent
    'StyleAnchorAgent',
    'StyleAnchorExtractor',
    'StyleAnchor',
    'StyleAnchorState',
]

