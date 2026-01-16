# -*- coding: utf-8 -*-
"""
🎤 TTS Agent - 语音合成智能体

基于豆包 TTS 2.0 的智能语音合成系统，采用两个 DeepAgent + 工具调用的分段执行模式。

主要组件：
- DialogueAnalyzerAgent: 对话分析 Agent（分析输入，生成对话列表和语音指令）
- VoiceMatcherAgent: 音色匹配 Agent（为角色匹配音色，生成试听）
- TTSPipelineController: 分段执行控制器（管理三阶段流水线）

使用示例：
    # 方式1: 使用流水线控制器（推荐）
    from agents.tts_agent import create_tts_pipeline
    
    pipeline = create_tts_pipeline()
    
    # 阶段一：分析输入
    result = await pipeline.stage1_analyze("职场面试")
    print(result["dialogue_list"])
    
    # 阶段二：匹配音色
    result = await pipeline.stage2_match()
    print(result["voice_mapping"])
    
    # 阶段三：批量合成
    result = await pipeline.stage3_synthesize()
    print(result["merged_audio"])
    
    # 方式2: 直接使用 Agent
    from agents.tts_agent import DialogueAnalyzerAgent, VoiceMatcherAgent
    
    # 对话分析
    analyzer = DialogueAnalyzerAgent()
    result = await analyzer.analyze("恋人分手")
    
    # 音色匹配
    matcher = VoiceMatcherAgent()
    result = await matcher.match(dialogue_list)
    
    # 方式3: 命令行使用
    # python -m agents.tts_agent -i                    # 交互模式
    # python -m agents.tts_agent -q "职场面试"          # 单次分析
    # python -m agents.tts_agent --pipeline "职场面试"  # 完整流水线
    # python -m agents.tts_agent --voices              # 查看音色列表
"""

# ============================================================================
# 数据模型
# ============================================================================

from .models import (
    InputType,
    SessionStatus,
    DialogueItem,
    VoiceMapping,
    TTSSession,
    parse_dialogue_list,
    parse_voice_mapping,
)

# ============================================================================
# 模板
# ============================================================================

from .templates import (
    # 音色模板
    VOICE_CATEGORY_TEMPLATES,
    FEMALE_2_0_VOICES,
    MALE_2_0_VOICES,
    FEMALE_EMOTION_VOICES,
    MALE_EMOTION_VOICES,
    ROLEPLAY_VOICES,
    VIDEO_DUBBING_VOICES,
    ALL_VOICES,
    # 映射
    PERSONALITY_VOICE_MAP,
    AGE_VOICE_MAP,
    # 辅助函数
    get_voice_by_id,
    get_voice_by_name,
    get_voices_by_gender,
    get_voices_by_category,
    get_voices_by_tag,
    recommend_voice,
    # 格式化函数
    format_voice_list,
    format_category_voices,
    format_all_voices_brief,
)

# ============================================================================
# 对话分析 Agent
# ============================================================================

from .dialogue_analyzer import (
    DialogueAnalyzerAgent,
    create_dialogue_analyzer,
    DIALOGUE_ANALYZER_TOOLS,
)

# ============================================================================
# 音色匹配 Agent
# ============================================================================

from .voice_matcher import (
    VoiceMatcherAgent,
    create_voice_matcher,
    VOICE_MATCHER_TOOLS,
)

# ============================================================================
# 控制器
# ============================================================================

from .controller import (
    TTSPipelineController,
    create_tts_pipeline,
)

# ============================================================================
# 数据库服务
# ============================================================================

from .session_repository import TTSSessionRepository
from .db_service import TTSSessionService

# ============================================================================
# 提示词
# ============================================================================

from .prompts import (
    DIALOGUE_ANALYZER_SYSTEM_PROMPT,
    DIALOGUE_ANALYZER_REFINE_PROMPT,
    VOICE_MATCHER_SYSTEM_PROMPT,
    VOICE_MATCHER_REMATCH_PROMPT,
)

# ============================================================================
# 工具
# ============================================================================

from .tools import (
    tts_preview,
    tts_synthesize,
    tts_synthesize_batch,
    audio_merge,
    get_voice_list,
    PREVIEW_TOOLS,
    SYNTHESIS_TOOLS,
    TTS_TOOLS,
)


# ============================================================================
# 导出列表
# ============================================================================

__all__ = [
    # 数据模型
    "InputType",
    "SessionStatus",
    "DialogueItem",
    "VoiceMapping",
    "TTSSession",
    "parse_dialogue_list",
    "parse_voice_mapping",
    # 模板
    "VOICE_CATEGORY_TEMPLATES",
    "FEMALE_2_0_VOICES",
    "MALE_2_0_VOICES",
    "FEMALE_EMOTION_VOICES",
    "MALE_EMOTION_VOICES",
    "ROLEPLAY_VOICES",
    "VIDEO_DUBBING_VOICES",
    "ALL_VOICES",
    "PERSONALITY_VOICE_MAP",
    "AGE_VOICE_MAP",
    "get_voice_by_id",
    "get_voice_by_name",
    "get_voices_by_gender",
    "get_voices_by_category",
    "get_voices_by_tag",
    "recommend_voice",
    "format_voice_list",
    "format_category_voices",
    "format_all_voices_brief",
    # Agents
    "DialogueAnalyzerAgent",
    "create_dialogue_analyzer",
    "DIALOGUE_ANALYZER_TOOLS",
    "VoiceMatcherAgent",
    "create_voice_matcher",
    "VOICE_MATCHER_TOOLS",
    # Controller
    "TTSPipelineController",
    "create_tts_pipeline",
    # Database Services
    "TTSSessionRepository",
    "TTSSessionService",
    # Prompts
    "DIALOGUE_ANALYZER_SYSTEM_PROMPT",
    "DIALOGUE_ANALYZER_REFINE_PROMPT",
    "VOICE_MATCHER_SYSTEM_PROMPT",
    "VOICE_MATCHER_REMATCH_PROMPT",
    # Tools
    "tts_preview",
    "tts_synthesize",
    "tts_synthesize_batch",
    "audio_merge",
    "get_voice_list",
    "PREVIEW_TOOLS",
    "SYNTHESIS_TOOLS",
    "TTS_TOOLS",
]
