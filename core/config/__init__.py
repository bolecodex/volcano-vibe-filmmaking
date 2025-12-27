"""
配置模块

提供全局配置管理，包括 LLM 配置。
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
)

__all__ = [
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
]

