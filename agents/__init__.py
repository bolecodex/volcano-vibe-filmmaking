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
)

# Character Agent (人物提取)
from .character_agent import (
    CharacterAgent,
    CharacterExtractor,
)

# Scene Agent (场景提取)
from .scene_agent import (
    SceneAgent,
    SceneExtractor,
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

# Highlight Agent (亮点分析)
from .highlight_agent import (
    HighlightAgent,
    HighlightExtractor,
    analyze_novel_highlights,
)

# 亮点分析领域模型
from core.domain.highlight import (
    HighlightType,
    Highlight,
    Synopsis,
    HighlightAnalysis,
    HighlightState,
)

# Style Prompt Agent (风格提示词生成)
from .style_prompt_agent import (
    StylePromptAgent,
    StylePromptExtractor,
)

# Entity Agent (实体提取：角色+场景)
from .entity_agent import (
    EntityAgent,
    EntityExtractor,
    extract_entities,
)

# 实体提取领域模型
from core.domain.entity import (
    EntityType,
    GenderType,
    AgeGroup,
    CharacterEntityType,
    CharacterImages,
    CharacterContext,
    CharacterEntity,
    SceneContext,
    SceneEntity,
    EntityExtractionResult,
    EntityState,
)

# Image Gen Agent (图像生成 - 多轮对话)
from .image_gen_agent import (
    ImageGenAgent,
    create_image_gen_agent,
    quick_generate,
    ImageGenState,
    GenerationRecord,
    GenerationMode,
    SessionManager,
    ContextLoader,
    IMAGE_GEN_TOOLS,
)

# Draft Agent (剪映草稿编辑)
from .draft_agent import (
    DraftAgent,
    create_draft_agent,
    run_agent as run_draft_agent,
    run_agent_stream as run_draft_agent_stream,
    ALL_TOOLS as DRAFT_TOOLS,
    create_draft,
    load_draft,
    save_draft_to_tos,
    add_images_to_draft,
    add_videos_to_draft,
    add_audios_to_draft,
    add_captions_to_draft,
    add_effects_to_draft,
    add_filters_to_draft,
    add_keyframes_to_segment,
    build_image_infos,
    build_video_infos,
    build_audio_infos,
    build_caption_infos,
    build_effect_infos,
    build_filter_infos,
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
    # Chapter 领域模型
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
    # Scene Agent
    'SceneAgent',
    'SceneExtractor',
    # 图像生成工具 (即梦4.5 Seedream) - LangChain Tools
    'seedream_text_to_image',
    'seedream_image_to_image',
    'seedream_generate_sequence',
    'SEEDREAM_TOOLS',
    'ImageSize',
    'AspectRatio',
    # Highlight Agent (亮点分析)
    'HighlightAgent',
    'HighlightExtractor',
    'analyze_novel_highlights',
    'HighlightType',
    'Highlight',
    'Synopsis',
    'HighlightAnalysis',
    'HighlightState',
    # Style Prompt Agent (风格提示词生成)
    'StylePromptAgent',
    'StylePromptExtractor',
    # Entity Agent (实体提取)
    'EntityAgent',
    'EntityExtractor',
    'extract_entities',
    'EntityType',
    'GenderType',
    'AgeGroup',
    'CharacterEntityType',
    'CharacterImages',
    'CharacterContext',
    'CharacterEntity',
    'SceneContext',
    'SceneEntity',
    'EntityExtractionResult',
    'EntityState',
    # Image Gen Agent (图像生成 - 多轮对话)
    'ImageGenAgent',
    'create_image_gen_agent',
    'quick_generate',
    'ImageGenState',
    'GenerationRecord',
    'GenerationMode',
    'SessionManager',
    'ContextLoader',
    'IMAGE_GEN_TOOLS',
    # Draft Agent (剪映草稿编辑)
    'DraftAgent',
    'create_draft_agent',
    'run_draft_agent',
    'run_draft_agent_stream',
    'DRAFT_TOOLS',
    'create_draft',
    'save_draft_to_tos',
    'generate_timelines',
    'build_image_infos',
    'add_images_to_draft',
    'build_video_infos',
    'add_videos_to_draft',
    'build_audio_infos',
    'add_audios_to_draft',
    'get_audio_timelines',
    'build_caption_infos',
    'add_captions_to_draft',
    'build_effect_infos',
    'add_effects_to_draft',
    'build_keyframe_infos',
    'add_keyframes_to_draft',
]
