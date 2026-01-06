"""
配置模块

提供全局配置管理，包括 LLM 配置和流式输出支持。
"""

from .llm_config import (
    LLMConfig,
    get_llm_config,
    set_llm_config,
    configure_llm,
    create_llm,
    use_model,
    use_model_context,
    get_current_model,
    get_current_provider,
    MODEL_PRESETS,
    register_model_preset,
    list_model_presets,
    # 配置常量
    UNIFIED_BASE_URL,
    UNIFIED_API_KEY,
    AVAILABLE_MODELS,
    DEFAULT_MODEL,
)

from .streaming import (
    StreamingCallback,
    stream_llm_call,
    stream_llm_call_with_callback,
    astream_llm_call,
)

__all__ = [
    # 配置常量
    "UNIFIED_BASE_URL",
    "UNIFIED_API_KEY",
    "AVAILABLE_MODELS",
    "DEFAULT_MODEL",
    # LLM 配置
    "LLMConfig",
    "get_llm_config",
    "set_llm_config",
    "configure_llm",
    "create_llm",
    "use_model",
    "use_model_context",
    "get_current_model",
    "get_current_provider",
    "MODEL_PRESETS",
    "register_model_preset",
    "list_model_presets",
    # 流式输出
    "StreamingCallback",
    "stream_llm_call",
    "stream_llm_call_with_callback",
    "astream_llm_call",
]

