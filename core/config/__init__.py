"""
配置模块

提供全局配置管理，包括 LLM 配置、API 配置和流式输出支持。
"""

from .api_config import (
    UNIFIED_API_BASE_URL,
    API_KEY_ENV_NAME,
    ApiEndpoints,
    get_api_key,
    get_api_base_url,
    get_media_queue_url,
    get_videos_url,
)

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
    # 统一 API 配置
    "UNIFIED_API_BASE_URL",
    "API_KEY_ENV_NAME",
    "ApiEndpoints",
    "get_api_key",
    "get_api_base_url",
    "get_media_queue_url",
    "get_videos_url",
    # LLM 配置常量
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

