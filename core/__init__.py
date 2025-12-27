"""
Core 核心模块

本模块是项目的核心层，提供：
- config: 全局配置（LLM配置等）
- domain: 领域模型（单一真相来源）
- state: 状态管理（工作流状态、输出管理）
- interfaces: 抽象接口

架构原则：
- core/ 是稳定的核心层，不依赖 agents/ 或 backend/
- agents/ 和 backend/ 都依赖 core/，但彼此不直接依赖
"""

from .config import (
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

from .state import (
    OutputManager,
    ArtifactType,
    OutputPhase,
    ReviewStatus,
)

__all__ = [
    # Config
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
    # State
    "OutputManager",
    "ArtifactType",
    "OutputPhase",
    "ReviewStatus",
]

