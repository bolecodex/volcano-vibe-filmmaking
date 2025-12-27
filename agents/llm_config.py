"""
LLM 配置模块 - 向后兼容层

已迁移至 core/config/llm_config.py
此文件保留用于向后兼容，新代码应使用 from core.config import ...
"""

# 全部从 core.config 导入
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

