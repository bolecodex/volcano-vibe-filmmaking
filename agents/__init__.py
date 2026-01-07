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

# 领域模型从 core.domain 导入（部分模块可能不存在）
try:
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
except ImportError:
    # 部分领域模型可能未定义，使用占位符
    InputType = None
    ChapterStatus = None
    ChapterInfo = None
    SplitState = None
    CharacterType = None
    RelationType = None
    Character = None
    Relationship = None
    CharacterState = None

# Character Agent (人物提取)
try:
    from .character_agent import (
        CharacterAgent,
        CharacterExtractor,
    )
except ImportError:
    CharacterAgent = None
    CharacterExtractor = None

# Scene Agent (场景提取)
try:
    from .scene_agent import (
        SceneAgent,
        SceneExtractor,
    )
except ImportError:
    SceneAgent = None
    SceneExtractor = None

# 图像生成工具 (即梦4.5 Seedream) - LangChain Tool 版本
try:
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
except ImportError:
    seedream_text_to_image = None
    seedream_image_to_image = None
    seedream_generate_sequence = None
    SEEDREAM_TOOLS = []
    ImageSize = None
    AspectRatio = None

# Highlight Agent (亮点分析)
try:
    from .highlight_agent import (
        HighlightAgent,
        HighlightExtractor,
        analyze_novel_highlights,
    )
except ImportError:
    HighlightAgent = None
    HighlightExtractor = None
    analyze_novel_highlights = None

# 亮点分析领域模型
try:
    from core.domain.highlight import (
        HighlightType,
        Highlight,
        Synopsis,
        HighlightAnalysis,
        HighlightState,
    )
except ImportError:
    HighlightType = None
    Highlight = None
    Synopsis = None
    HighlightAnalysis = None
    HighlightState = None

# Style Prompt Agent (风格提示词生成)
try:
    from .style_prompt_agent import (
        StylePromptExtractor,
        create_style_prompt_agent,
        run_agent_stream as run_style_agent_stream,
        run_agent as run_style_agent,
    )
    # 为了向后兼容，创建别名
    StylePromptAgent = create_style_prompt_agent
except ImportError:
    StylePromptExtractor = None
    StylePromptAgent = None
    create_style_prompt_agent = None
    run_style_agent_stream = None
    run_style_agent = None

# Entity Agent (实体提取：角色+场景)
try:
    from .entity_agent import (
        EntityAgent,
        EntityExtractor,
        extract_entities,
    )
except ImportError:
    EntityAgent = None
    EntityExtractor = None
    extract_entities = None

# 实体提取领域模型
try:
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
except ImportError:
    EntityType = None
    GenderType = None
    AgeGroup = None
    CharacterEntityType = None
    CharacterImages = None
    CharacterContext = None
    CharacterEntity = None
    SceneContext = None
    SceneEntity = None
    EntityExtractionResult = None
    EntityState = None

# Image Gen Agent (图像生成 - 多轮对话)
try:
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
except ImportError:
    ImageGenAgent = None
    create_image_gen_agent = None
    quick_generate = None
    ImageGenState = None
    GenerationRecord = None
    GenerationMode = None
    SessionManager = None
    ContextLoader = None
    IMAGE_GEN_TOOLS = []

# Draft Agent (剪映草稿编辑)
try:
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
except ImportError:
    DraftAgent = None
    create_draft_agent = None
    run_draft_agent = None
    run_draft_agent_stream = None
    DRAFT_TOOLS = []
    create_draft = None
    load_draft = None
    save_draft_to_tos = None
    add_images_to_draft = None
    add_videos_to_draft = None
    add_audios_to_draft = None
    add_captions_to_draft = None
    add_effects_to_draft = None
    add_filters_to_draft = None
    add_keyframes_to_segment = None
    build_image_infos = None
    build_video_infos = None
    build_audio_infos = None
    build_caption_infos = None
    build_effect_infos = None
    build_filter_infos = None

# Project Summary Agent (项目概要提取)
try:
    from .project_summary_agent import (
        ProjectSummaryAgent,
        ProjectSummaryExtractor,
        ProjectSummaryState,
        extract_project_summary,
        analyze_novel_for_project,
    )
except ImportError:
    ProjectSummaryAgent = None
    ProjectSummaryExtractor = None
    ProjectSummaryState = None
    extract_project_summary = None
    analyze_novel_for_project = None

# Sora2 Video Agent (视频生成 - 多轮对话)
try:
    from .sora2_video_agent import (
        Sora2VideoAgent,
        create_sora2_video_agent,
        run_agent as run_sora2_agent,
        run_agent_stream as run_sora2_agent_stream,
        ALL_TOOLS as SORA2_VIDEO_TOOLS,
        sora2_text_to_video,
        sora2_image_to_video,
        sora2_remix_video,
        sora2_storyboard_video,
        sora2_create_character,
        sora2_query_task,
        sora2_wait_for_task,
        VideoGenState,
        TaskRecord,
        TaskStatus,
    )
except ImportError:
    Sora2VideoAgent = None
    create_sora2_video_agent = None
    run_sora2_agent = None
    run_sora2_agent_stream = None
    SORA2_VIDEO_TOOLS = []
    sora2_text_to_video = None
    sora2_image_to_video = None
    sora2_remix_video = None
    sora2_storyboard_video = None
    sora2_create_character = None
    sora2_query_task = None
    sora2_wait_for_task = None
    VideoGenState = None
    TaskRecord = None
    TaskStatus = None

# Seedance Video Agent (视频生成 - 基于字节跳动 Seedance)
try:
    from .seedance_video_agent import (
        SeedanceVideoAgent,
        create_seedance_video_agent,
        run_agent as run_seedance_agent,
        run_agent_stream as run_seedance_agent_stream,
        ALL_TOOLS as SEEDANCE_VIDEO_TOOLS,
        seedance_text_to_video,
        seedance_image_to_video,
        seedance_fast_text_to_video,
        seedance_fast_image_to_video,
        seedance_query_task,
        seedance_wait_for_task,
        VideoGenState as SeedanceVideoGenState,
        TaskRecord as SeedanceTaskRecord,
        TaskStatus as SeedanceTaskStatus,
    )
except ImportError:
    SeedanceVideoAgent = None
    create_seedance_video_agent = None
    run_seedance_agent = None
    run_seedance_agent_stream = None
    SEEDANCE_VIDEO_TOOLS = []
    seedance_text_to_video = None
    seedance_image_to_video = None
    seedance_fast_text_to_video = None
    seedance_fast_image_to_video = None
    seedance_query_task = None
    seedance_wait_for_task = None
    SeedanceVideoGenState = None
    SeedanceTaskRecord = None
    SeedanceTaskStatus = None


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
    'create_style_prompt_agent',
    'run_style_agent_stream',
    'run_style_agent',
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
    'build_image_infos',
    'add_images_to_draft',
    'build_video_infos',
    'add_videos_to_draft',
    'build_audio_infos',
    'add_audios_to_draft',
    'build_caption_infos',
    'add_captions_to_draft',
    'build_effect_infos',
    'add_effects_to_draft',
    # Project Summary Agent (项目概要提取)
    'ProjectSummaryAgent',
    'ProjectSummaryExtractor',
    'ProjectSummaryState',
    'extract_project_summary',
    'analyze_novel_for_project',
    # Sora2 Video Agent (视频生成 - 多轮对话)
    'Sora2VideoAgent',
    'create_sora2_video_agent',
    'run_sora2_agent',
    'run_sora2_agent_stream',
    'SORA2_VIDEO_TOOLS',
    'sora2_text_to_video',
    'sora2_image_to_video',
    'sora2_remix_video',
    'sora2_storyboard_video',
    'sora2_create_character',
    'sora2_query_task',
    'sora2_wait_for_task',
    'VideoGenState',
    'TaskRecord',
    'TaskStatus',
    # Seedance Video Agent (视频生成 - 基于字节跳动 Seedance)
    'SeedanceVideoAgent',
    'create_seedance_video_agent',
    'run_seedance_agent',
    'run_seedance_agent_stream',
    'SEEDANCE_VIDEO_TOOLS',
    'seedance_text_to_video',
    'seedance_image_to_video',
    'seedance_fast_text_to_video',
    'seedance_fast_image_to_video',
    'seedance_query_task',
    'seedance_wait_for_task',
    'SeedanceVideoGenState',
    'SeedanceTaskRecord',
    'SeedanceTaskStatus',
]

