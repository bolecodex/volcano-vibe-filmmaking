"""
LLM 模型配置模块

提供统一的 LLM 配置管理，使用统一的 OpenAI 兼容接口。

可用模型:
- gpt-5-nano: 轻量级模型
- gpt-5-mini: 小型模型
- claude-sonnet-4-5-20250929: Claude Sonnet 4.5
- doubao-seed-1-8-251228: 豆包模型

快速切换模型示例:
    # 使用预设切换
    use_model("gpt-5-nano")
    use_model("claude-sonnet")
    use_model("doubao")
    
    # 临时使用某个模型
    with use_model_context("gpt-5-mini"):
        llm = create_llm()
    # 退出后恢复原来的模型
"""

import os
import json
from pathlib import Path
from typing import Optional, Literal, Any, Dict, List
from dataclasses import dataclass, field
from contextlib import contextmanager
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()


def _get_config_file_path() -> Path:
    """
    获取配置文件路径（支持打包环境）
    
    支持以下优先级:
    1. 环境变量 DATA_DIR
    2. 打包环境: 当前工作目录下的 data
    3. 开发环境: 项目根目录下的 data
    """
    import sys
    
    data_dir = os.environ.get('DATA_DIR')
    if data_dir:
        return Path(data_dir) / "llm_config.json"
    
    is_frozen = getattr(sys, 'frozen', False)
    if is_frozen:
        return Path.cwd() / "data" / "llm_config.json"
    else:
        return Path(__file__).parent.parent.parent / "data" / "llm_config.json"


# 配置文件路径（动态获取，支持打包环境）
_CONFIG_FILE_PATH = _get_config_file_path()


# ============================================================================
# 统一 API 配置 (从 api_config 导入)
# ============================================================================

from .api_config import UNIFIED_API_BASE_URL, get_api_key, get_api_base_url

# 向后兼容的别名（静态值，用于模块级常量）
UNIFIED_BASE_URL = UNIFIED_API_BASE_URL

# 动态获取 API Key（每次调用时从数据库读取）
def _get_unified_api_key() -> str:
    return get_api_key()

# 保留 UNIFIED_API_KEY 作为常量（向后兼容，但建议使用 get_api_key() 函数）
# 注意：不要在此处硬编码真实的 API Key，打包后会泄露
UNIFIED_API_KEY = ""  # 后备默认值

# 默认可用模型列表（仅火山引擎方舟模型）
_DEFAULT_AVAILABLE_MODELS: List[str] = [
    "doubao-seed-2-0-pro-260215",
    "doubao-seed-1-8-251228",
]

# 默认模型
_DEFAULT_MODEL = "doubao-seed-2-0-pro-260215"


def _get_llm_settings_from_db():
    """从数据库获取 LLM 设置"""
    try:
        from backend.services.settings_service import (
            get_llm_model,
            get_llm_available_models,
            get_llm_temperature,
            get_llm_max_tokens,
        )
        return {
            'model': get_llm_model(),
            'available_models': get_llm_available_models(),
            'temperature': get_llm_temperature(),
            'max_tokens': get_llm_max_tokens(),
        }
    except Exception:
        return None


# 动态属性（从数据库读取）
@property
def AVAILABLE_MODELS() -> List[str]:
    settings = _get_llm_settings_from_db()
    if settings:
        return settings.get('available_models', _DEFAULT_AVAILABLE_MODELS)
    return _DEFAULT_AVAILABLE_MODELS


@property  
def DEFAULT_MODEL() -> str:
    settings = _get_llm_settings_from_db()
    if settings:
        return settings.get('model', _DEFAULT_MODEL)
    return _DEFAULT_MODEL


# 保留模块级常量（用于直接导入）
AVAILABLE_MODELS: List[str] = _DEFAULT_AVAILABLE_MODELS
DEFAULT_MODEL = _DEFAULT_MODEL


# ============================================================================
# LLM 模型配置类
# ============================================================================

@dataclass
class LLMConfig:
    """
    LLM 模型配置类
    
    使用统一的 OpenAI 兼容接口，支持多种模型。
    
    可用模型:
    - gpt-5-nano: 轻量级模型
    - gpt-5-mini: 小型模型
    - claude-sonnet-4-5-20250929: Claude Sonnet 4.5
    - doubao-seed-1-8-251228: 豆包模型
    
    使用示例:
        # 从默认配置创建
        config = LLMConfig.from_env()
        llm = config.create_llm()
        
        # 指定模型
        config = LLMConfig(model="gpt-5-nano")
        llm = config.create_llm()
    """
    
    # 保留 provider 字段以兼容旧代码，但实际上都使用统一接口
    provider: Literal["doubao", "openai", "anthropic", "custom"] = "custom"
    model: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    temperature: float = 0.7
    max_tokens: Optional[int] = 60000
    streaming: bool = False  # 是否启用流式输出
    extra_params: dict = field(default_factory=dict)
    
    # 默认模型配置（兼容旧代码）
    DEFAULT_MODELS = {
        "doubao": "doubao-seed-2-0-pro-260215",
        "openai": "gpt-5-nano",
        "anthropic": "claude-sonnet-4-5-20250929",
        "custom": DEFAULT_MODEL,
    }
    
    # 统一 base_url（兼容旧代码）
    DEFAULT_BASE_URLS = {
        "doubao": UNIFIED_BASE_URL,
        "openai": UNIFIED_BASE_URL,
        "anthropic": UNIFIED_BASE_URL,
        "custom": UNIFIED_BASE_URL,
    }
    
    @classmethod
    def from_env(cls, provider: Optional[str] = None) -> "LLMConfig":
        """
        从环境变量创建配置
        
        优先使用统一配置（UNIFIED_*），环境变量仅在明确设置 USE_ENV_LLM_CONFIG=true 时生效。
        
        环境变量（需要 USE_ENV_LLM_CONFIG=true 才生效）:
            LLM_MODEL: 模型名称
            LLM_BASE_URL: API 地址
            LLM_API_KEY: API 密钥
        
        Args:
            provider: 提供商（兼容旧代码，实际使用统一接口）
            
        Returns:
            LLMConfig 实例
        """
        # 检查是否明确要求使用环境变量配置
        use_env = os.getenv("USE_ENV_LLM_CONFIG", "").lower() == "true"
        
        if use_env:
            # 使用环境变量配置
            model = os.getenv("LLM_MODEL") or DEFAULT_MODEL
            base_url = os.getenv("LLM_BASE_URL") or UNIFIED_BASE_URL
            api_key = os.getenv("LLM_API_KEY") or UNIFIED_API_KEY
        else:
            # 优先使用统一配置
            model = DEFAULT_MODEL
            base_url = UNIFIED_BASE_URL
            api_key = UNIFIED_API_KEY
        
        return cls(
            provider="custom",
            model=model,
            base_url=base_url,
            api_key=api_key,
        )
    
    @classmethod
    def _create_config_for_provider(cls, provider: str) -> "LLMConfig":
        """为指定提供商创建配置（兼容旧代码，实际使用统一接口）"""
        model = cls.DEFAULT_MODELS.get(provider, DEFAULT_MODEL)
        return cls(
            provider="custom",
            model=model,
            base_url=UNIFIED_BASE_URL,
            api_key=UNIFIED_API_KEY,
        )
    
    def get_model_name(self) -> str:
        """获取模型名称，如果未指定则使用默认值"""
        return self.model or DEFAULT_MODEL
    
    def create_llm(self) -> Any:
        """
        创建 LLM 实例
        
        所有模型都通过统一的 OpenAI 兼容接口创建。
        
        Returns:
            配置好的 LLM 模型实例
        """
        model_name = self.get_model_name()
        base_url = self.base_url or UNIFIED_BASE_URL
        api_key = self.api_key or UNIFIED_API_KEY
        
        from langchain_openai import ChatOpenAI
        params = {
            "model": model_name,
            "base_url": base_url,
            "api_key": api_key,
            "temperature": self.temperature,
            "streaming": self.streaming,
            **self.extra_params,
        }
        if self.max_tokens:
            params["max_tokens"] = self.max_tokens
        return ChatOpenAI(**params)
    
    def __repr__(self) -> str:
        api_key_display = "***" if self.api_key else None
        return (
            f"LLMConfig(model={self.model!r}, "
            f"base_url={self.base_url!r}, api_key={api_key_display})"
        )


# ============================================================================
# 全局配置实例
# ============================================================================

# 默认配置（从环境变量加载）
_default_config: Optional[LLMConfig] = None


def _load_config_from_file() -> Optional[Dict[str, Any]]:
    """从 JSON 文件加载配置"""
    try:
        if _CONFIG_FILE_PATH.exists():
            with open(_CONFIG_FILE_PATH, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        print(f"[LLMConfig] 加载配置文件失败: {e}")
    return None


def _save_config_to_file(config: "LLMConfig", available_models: Optional[List[str]] = None) -> bool:
    """保存配置到 JSON 文件"""
    try:
        # 确保目录存在
        _CONFIG_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
        
        # 构建配置数据
        config_data = {
            "base_url": config.base_url or UNIFIED_BASE_URL,
            "api_key": config.api_key or UNIFIED_API_KEY,
            "current_model": config.get_model_name(),
            "available_models": available_models or AVAILABLE_MODELS,
        }
        
        with open(_CONFIG_FILE_PATH, 'w', encoding='utf-8') as f:
            json.dump(config_data, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"[LLMConfig] 保存配置文件失败: {e}")
        return False


def _load_config_from_db() -> Optional[Dict[str, Any]]:
    """从数据库加载配置"""
    try:
        from backend.services.settings_service import (
            get_api_key as db_get_api_key,
            get_api_base_url as db_get_api_base_url,
            get_llm_model,
            get_llm_temperature,
            get_llm_max_tokens,
            get_llm_available_models,
        )
        return {
            "base_url": db_get_api_base_url(),
            "api_key": db_get_api_key(),
            "current_model": get_llm_model(),
            "temperature": get_llm_temperature(),
            "max_tokens": get_llm_max_tokens(),
            "available_models": get_llm_available_models(),
        }
    except Exception as e:
        # 数据库未初始化时返回 None
        return None


def get_llm_config() -> LLMConfig:
    """
    获取全局 LLM 配置
    
    优先从数据库加载，如果数据库不可用则从 JSON 文件加载，最后使用默认配置
    """
    global _default_config
    if _default_config is None:
        # 1. 尝试从数据库加载
        db_config = _load_config_from_db()
        if db_config:
            _default_config = LLMConfig(
                provider="custom",
                model=db_config.get("current_model", _DEFAULT_MODEL),
                base_url=db_config.get("base_url", UNIFIED_BASE_URL),
                api_key=db_config.get("api_key", get_api_key()),
                temperature=db_config.get("temperature", 0.7),
                max_tokens=db_config.get("max_tokens", 60000),
            )
            return _default_config
        
        # 2. 尝试从文件加载（向后兼容）
        file_config = _load_config_from_file()
        if file_config:
            _default_config = LLMConfig(
                provider="custom",
                model=file_config.get("current_model", DEFAULT_MODEL),
                base_url=file_config.get("base_url", UNIFIED_BASE_URL),
                api_key=file_config.get("api_key", UNIFIED_API_KEY),
            )
        else:
            _default_config = LLMConfig.from_env()
    return _default_config


def set_llm_config(
    config: LLMConfig, 
    save_to_file: bool = True,
    available_models: Optional[List[str]] = None
) -> None:
    """
    设置全局 LLM 配置
    
    Args:
        config: LLMConfig 实例
        save_to_file: 是否保存到配置文件（默认 True）
        available_models: 可用模型列表（可选，用于保存到配置文件）
    """
    global _default_config
    _default_config = config
    
    if save_to_file:
        _save_config_to_file(config, available_models)


def configure_llm(
    provider: Optional[Literal["doubao", "openai", "anthropic", "custom"]] = None,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    temperature: float = 0.7,
    **kwargs
) -> LLMConfig:
    """
    配置并设置全局 LLM
    
    便捷方法，用于快速配置 LLM
    
    Args:
        provider: 模型提供商（兼容旧代码）
        model: 模型名称
        api_key: API 密钥
        base_url: API 地址
        temperature: 温度参数
        **kwargs: 其他参数
        
    Returns:
        配置好的 LLMConfig 实例
        
    使用示例:
        # 配置指定模型
        configure_llm(model="gpt-5-nano")
        
        # 使用默认配置
        configure_llm()
    """
    config = LLMConfig(
        provider="custom",
        model=model or DEFAULT_MODEL,
        api_key=api_key or UNIFIED_API_KEY,
        base_url=base_url or UNIFIED_BASE_URL,
        temperature=temperature,
        extra_params=kwargs,
    )
    
    set_llm_config(config)
    return config


def create_llm(config: Optional[LLMConfig] = None) -> Any:
    """
    创建 LLM 实例
    
    Args:
        config: LLM 配置，如果为 None 则使用全局配置
        
    Returns:
        配置好的 LLM 模型实例
    """
    if config is None:
        config = get_llm_config()
    return config.create_llm()


# ============================================================================
# 模型预设配置
# ============================================================================

# 预设模型别名映射
MODEL_PRESETS: Dict[str, Dict[str, Any]] = {
    # GPT 模型
    "gpt-5-nano": {"provider": "custom", "model": "gpt-5-nano"},
    "gpt-5-mini": {"provider": "custom", "model": "gpt-5-mini"},
    "nano": {"provider": "custom", "model": "gpt-5-nano"},
    "mini": {"provider": "custom", "model": "gpt-5-mini"},
    
    # Claude 模型
    "claude": {"provider": "custom", "model": "claude-sonnet-4-5-20250929"},
    "claude-sonnet": {"provider": "custom", "model": "claude-sonnet-4-5-20250929"},
    "sonnet": {"provider": "custom", "model": "claude-sonnet-4-5-20250929"},
    
    # 豆包模型
    "doubao": {"provider": "custom", "model": "doubao-seed-2-0-pro-260215"},
    "doubao-seed": {"provider": "custom", "model": "doubao-seed-2-0-pro-260215"},
    "doubao-seed-2": {"provider": "custom", "model": "doubao-seed-2-0-pro-260215"},
    "doubao-seed-1-8": {"provider": "custom", "model": "doubao-seed-1-8-251228"},
    
    # 兼容旧代码的别名
    "openai": {"provider": "custom", "model": "gpt-5-nano"},
    "anthropic": {"provider": "custom", "model": "claude-sonnet-4-5-20250929"},
    "gpt-4o": {"provider": "custom", "model": "gpt-5-nano"},  # 映射到 nano
    "gpt-4o-mini": {"provider": "custom", "model": "gpt-5-mini"},  # 映射到 mini
}


def register_model_preset(
    name: str,
    provider: Literal["doubao", "openai", "anthropic", "custom"] = "custom",
    model: Optional[str] = None,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    **kwargs
) -> None:
    """
    注册自定义模型预设
    
    Args:
        name: 预设名称（用于快速切换）
        provider: 模型提供商（兼容旧代码）
        model: 模型名称
        base_url: API 地址（可选）
        api_key: API 密钥（可选）
        **kwargs: 其他配置参数
        
    使用示例:
        register_model_preset("my-model", model="gpt-5-nano")
        use_model("my-model")
    """
    preset = {"provider": "custom", "model": model or DEFAULT_MODEL}
    if base_url:
        preset["base_url"] = base_url
    if api_key:
        preset["api_key"] = api_key
    preset.update(kwargs)
    MODEL_PRESETS[name] = preset


def list_model_presets() -> Dict[str, Dict[str, Any]]:
    """
    列出所有可用的模型预设
    
    Returns:
        预设名称到配置的映射
    """
    return MODEL_PRESETS.copy()


def list_available_models() -> List[str]:
    """
    列出所有可用的模型
    
    Returns:
        可用模型名称列表
    """
    return AVAILABLE_MODELS.copy()


def use_model(
    name_or_model: str,
    temperature: float = 0.7,
    **kwargs
) -> LLMConfig:
    """
    快速切换到指定模型
    
    可以使用预设名称或直接指定模型名称
    
    Args:
        name_or_model: 预设名称（如 "gpt-5-nano", "claude", "doubao"）
                       或完整模型名称
        temperature: 温度参数
        **kwargs: 其他配置参数
        
    Returns:
        配置好的 LLMConfig 实例
        
    使用示例:
        # 使用预设
        use_model("gpt-5-nano")
        use_model("claude")
        use_model("doubao")
        
        # 使用完整模型名称
        use_model("claude-sonnet-4-5-20250929")
        
        # 带额外参数
        use_model("gpt-5-nano", temperature=0.5, max_tokens=4096)
    """
    # 检查是否是预设名称
    if name_or_model in MODEL_PRESETS:
        preset = MODEL_PRESETS[name_or_model].copy()
        model = preset.pop("model", DEFAULT_MODEL)
        preset.pop("provider", None)  # 移除 provider，统一使用 custom
    else:
        # 直接使用模型名称
        model = name_or_model
        preset = {}
    
    # 合并额外参数
    preset.update(kwargs)
    
    config = LLMConfig(
        provider="custom",
        model=model,
        base_url=preset.pop("base_url", UNIFIED_BASE_URL),
        api_key=preset.pop("api_key", UNIFIED_API_KEY),
        temperature=temperature,
        extra_params=preset,
    )
    
    set_llm_config(config)
    return config


@contextmanager
def use_model_context(
    name_or_model: str,
    temperature: float = 0.7,
    **kwargs
):
    """
    临时切换模型的上下文管理器
    
    退出上下文后会恢复原来的模型配置
    
    Args:
        name_or_model: 预设名称或模型名称
        temperature: 温度参数
        **kwargs: 其他配置参数
        
    使用示例:
        # 临时使用 gpt-5-nano
        with use_model_context("gpt-5-nano"):
            llm = create_llm()
            result = llm.invoke("Hello")
        # 退出后恢复原来的模型
        
        # 临时使用 Claude 进行特定任务
        with use_model_context("claude", temperature=0.2):
            llm = create_llm()
            analysis = llm.invoke("分析这段代码...")
    """
    global _default_config
    
    # 保存当前配置
    previous_config = _default_config
    
    try:
        # 切换到新模型
        use_model(name_or_model, temperature=temperature, **kwargs)
        yield get_llm_config()
    finally:
        # 恢复原来的配置
        _default_config = previous_config


def get_current_model() -> str:
    """
    获取当前使用的模型名称
    
    Returns:
        当前模型名称
    """
    config = get_llm_config()
    return config.get_model_name()


def get_current_provider() -> str:
    """
    获取当前使用的提供商
    
    Returns:
        当前提供商名称（统一返回 "custom"）
    """
    config = get_llm_config()
    return config.provider


# ============================================================================
# 便捷导出
# ============================================================================

__all__ = [
    # 配置常量
    "UNIFIED_BASE_URL",
    "UNIFIED_API_KEY",
    "AVAILABLE_MODELS",
    "DEFAULT_MODEL",
    # 配置类
    "LLMConfig",
    # 全局配置管理
    "get_llm_config",
    "set_llm_config",
    "configure_llm",
    "create_llm",
    # 快速切换
    "use_model",
    "use_model_context",
    "get_current_model",
    "get_current_provider",
    # 预设管理
    "MODEL_PRESETS",
    "register_model_preset",
    "list_model_presets",
    "list_available_models",
]
