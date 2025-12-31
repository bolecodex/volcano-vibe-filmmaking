"""
LLM 模型配置模块

提供统一的 LLM 配置管理，支持多种模型提供商:
- doubao: 火山引擎豆包
- openai: OpenAI
- anthropic: Anthropic Claude
- custom: 自定义 OpenAI 兼容接口

快速切换模型示例:
    # 使用预设切换
    use_model("doubao")
    use_model("gpt-4o")
    use_model("claude")
    
    # 临时使用某个模型
    with use_model_context("gpt-4o"):
        # 在这个上下文中使用 gpt-4o
        llm = create_llm()
    # 退出后恢复原来的模型
"""

import os
from typing import Optional, Literal, Any, Dict
from dataclasses import dataclass, field
from contextlib import contextmanager
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()


# ============================================================================
# LLM 模型配置类
# ============================================================================

@dataclass
class LLMConfig:
    """
    LLM 模型配置类
    
    支持多种模型提供商:
    - doubao: 火山引擎豆包
    - openai: OpenAI
    - anthropic: Anthropic Claude
    - custom: 自定义 OpenAI 兼容接口
    
    使用示例:
        # 从环境变量自动配置
        config = LLMConfig.from_env()
        llm = config.create_llm()
        
        # 手动配置豆包
        config = LLMConfig(
            provider="doubao",
            model="doubao-seed-1-8-251215",
            api_key="your-api-key"
        )
        
        # 手动配置 OpenAI
        config = LLMConfig(
            provider="openai",
            model="gpt-4",
            api_key="your-api-key"
        )
        
        # 自定义 OpenAI 兼容接口
        config = LLMConfig(
            provider="custom",
            model="your-model",
            base_url="https://your-api.com/v1",
            api_key="your-api-key"
        )
    """
    
    provider: Literal["doubao", "openai", "anthropic", "custom"] = "anthropic"
    model: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    temperature: float = 0.7
    max_tokens: Optional[int] = 60000
    streaming: bool = False  # 是否启用流式输出
    extra_params: dict = field(default_factory=dict)
    
    # 默认模型配置
    DEFAULT_MODELS = {
        "doubao": "doubao-seed-1-8-251215",
        "openai": "gpt-4o",
        "anthropic": "claude-sonnet-4-5-20250929",
    }
    
    # 默认 base_url 配置
    DEFAULT_BASE_URLS = {
        "doubao": "https://ark.cn-beijing.volces.com/api/v3",
    }
    
    @classmethod
    def from_env(cls, provider: Optional[str] = None) -> "LLMConfig":
        """
        从环境变量创建配置
        
        自动检测顺序: doubao -> openai -> anthropic
        
        环境变量:
            豆包: DOUBAO_MODEL, DOUBAO_BASE_URL, ARK_API_KEY/DOUBAO_API_KEY
            OpenAI: OPENAI_API_KEY, OPENAI_MODEL (可选), OPENAI_BASE_URL (可选)
            Anthropic: ANTHROPIC_API_KEY, ANTHROPIC_MODEL (可选)
        
        Args:
            provider: 强制使用指定的提供商
            
        Returns:
            LLMConfig 实例
        """
        # 如果指定了提供商
        if provider:
            return cls._create_config_for_provider(provider)
        
        # 自动检测: 优先豆包
        doubao_model = os.getenv("DOUBAO_MODEL")
        doubao_base_url = os.getenv("DOUBAO_BASE_URL")
        doubao_api_key = os.getenv("ARK_API_KEY") or os.getenv("DOUBAO_API_KEY")
        
        if doubao_api_key and (doubao_model or doubao_base_url):
            return cls(
                provider="doubao",
                model=doubao_model,
                base_url=doubao_base_url or cls.DEFAULT_BASE_URLS["doubao"],
                api_key=doubao_api_key,
            )
        
        # 其次 OpenAI
        openai_api_key = os.getenv("OPENAI_API_KEY")
        if openai_api_key:
            return cls(
                provider="openai",
                model=os.getenv("OPENAI_MODEL"),
                base_url=os.getenv("OPENAI_BASE_URL"),
                api_key=openai_api_key,
            )
        
        # 最后 Anthropic
        anthropic_api_key = os.getenv("ANTHROPIC_API_KEY")
        if anthropic_api_key:
            return cls(
                provider="anthropic",
                model=os.getenv("ANTHROPIC_MODEL"),
                api_key=anthropic_api_key,
            )
        
        # 默认返回 Anthropic 配置（会让 deepagents 自动处理）
        return cls(provider="anthropic")
    
    @classmethod
    def _create_config_for_provider(cls, provider: str) -> "LLMConfig":
        """为指定提供商创建配置"""
        if provider == "doubao":
            return cls(
                provider="doubao",
                model=os.getenv("DOUBAO_MODEL"),
                base_url=os.getenv("DOUBAO_BASE_URL") or cls.DEFAULT_BASE_URLS["doubao"],
                api_key=os.getenv("ARK_API_KEY") or os.getenv("DOUBAO_API_KEY"),
            )
        elif provider == "openai":
            return cls(
                provider="openai",
                model=os.getenv("OPENAI_MODEL"),
                base_url=os.getenv("OPENAI_BASE_URL"),
                api_key=os.getenv("OPENAI_API_KEY"),
            )
        elif provider == "anthropic":
            return cls(
                provider="anthropic",
                model=os.getenv("ANTHROPIC_MODEL"),
                api_key=os.getenv("ANTHROPIC_API_KEY"),
            )
        else:
            raise ValueError(f"未知的提供商: {provider}")
    
    def get_model_name(self) -> str:
        """获取模型名称，如果未指定则使用默认值"""
        return self.model or self.DEFAULT_MODELS.get(self.provider, "claude-sonnet-4-5-20250929")
    
    def create_llm(self) -> Any:
        """
        创建 LLM 实例
        
        Returns:
            配置好的 LLM 模型实例，或模型名称字符串（让 deepagents 自动处理）
        """
        model_name = self.get_model_name()
        
        if self.provider == "doubao" or self.provider == "custom":
            # 豆包和自定义接口使用 ChatOpenAI
            if not self.api_key:
                raise ValueError(f"{self.provider} 需要配置 api_key")
            if not self.base_url:
                raise ValueError(f"{self.provider} 需要配置 base_url")
            
            from langchain_openai import ChatOpenAI
            params = {
                "model": model_name,
                "base_url": self.base_url,
                "api_key": self.api_key,
                "temperature": self.temperature,
                "streaming": self.streaming,
                **self.extra_params,
            }
            if self.max_tokens:
                params["max_tokens"] = self.max_tokens
            return ChatOpenAI(**params)
        
        elif self.provider == "openai":
            # 如果有自定义 base_url，使用 ChatOpenAI
            if self.base_url:
                from langchain_openai import ChatOpenAI
                params = {
                    "model": model_name,
                    "base_url": self.base_url,
                    "temperature": self.temperature,
                    "streaming": self.streaming,
                    **self.extra_params,
                }
                if self.api_key:
                    params["api_key"] = self.api_key
                if self.max_tokens:
                    params["max_tokens"] = self.max_tokens
                return ChatOpenAI(**params)
            
            # 使用 ChatOpenAI
            from langchain_openai import ChatOpenAI
            params = {
                "model": model_name,
                "temperature": self.temperature,
                "streaming": self.streaming,
                **self.extra_params,
            }
            if self.api_key:
                params["api_key"] = self.api_key
            if self.max_tokens:
                params["max_tokens"] = self.max_tokens
            return ChatOpenAI(**params)
        
        elif self.provider == "anthropic":
            # 使用 ChatAnthropic
            from langchain_anthropic import ChatAnthropic
            params = {
                "model": model_name,
                "temperature": self.temperature,
                "streaming": self.streaming,
                **self.extra_params,
            }
            if self.api_key:
                params["api_key"] = self.api_key
            if self.max_tokens:
                params["max_tokens"] = self.max_tokens
            return ChatAnthropic(**params)
        
        else:
            raise ValueError(f"未知的提供商: {self.provider}")
    
    def __repr__(self) -> str:
        api_key_display = "***" if self.api_key else None
        return (
            f"LLMConfig(provider={self.provider!r}, model={self.model!r}, "
            f"base_url={self.base_url!r}, api_key={api_key_display})"
        )


# ============================================================================
# 全局配置实例
# ============================================================================

# 默认配置（从环境变量加载）
_default_config: Optional[LLMConfig] = None


def get_llm_config() -> LLMConfig:
    """
    获取全局 LLM 配置
    
    如果未设置，自动从环境变量创建
    """
    global _default_config
    if _default_config is None:
        _default_config = LLMConfig.from_env()
    return _default_config


def set_llm_config(config: LLMConfig) -> None:
    """
    设置全局 LLM 配置
    
    Args:
        config: LLMConfig 实例
    """
    global _default_config
    _default_config = config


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
        provider: 模型提供商
        model: 模型名称
        api_key: API 密钥
        base_url: API 地址
        temperature: 温度参数
        **kwargs: 其他参数
        
    Returns:
        配置好的 LLMConfig 实例
        
    使用示例:
        # 配置豆包
        configure_llm(
            provider="doubao",
            model="doubao-seed-1-8-251215",
            api_key="your-key"
        )
        
        # 配置 OpenAI
        configure_llm(provider="openai", model="gpt-4o")
        
        # 从环境变量自动配置
        configure_llm()
    """
    if provider is None and model is None and api_key is None:
        # 从环境变量自动配置
        config = LLMConfig.from_env()
    else:
        config = LLMConfig(
            provider=provider or "anthropic",
            model=model,
            api_key=api_key,
            base_url=base_url,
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
    # 豆包模型
    "doubao": {"provider": "doubao", "model": None},  # 使用环境变量中的模型
    "doubao-seed": {"provider": "doubao", "model": "doubao-seed-1-8-251215"},
    "doubao-pro": {"provider": "doubao", "model": "doubao-pro-32k"},
    "doubao-lite": {"provider": "doubao", "model": "doubao-lite-32k"},
    
    # OpenAI 模型
    "openai": {"provider": "openai", "model": None},  # 使用环境变量中的模型
    "gpt-4o": {"provider": "openai", "model": "gpt-4o"},
    "gpt-4o-mini": {"provider": "openai", "model": "gpt-4o-mini"},
    "gpt-4-turbo": {"provider": "openai", "model": "gpt-4-turbo"},
    "gpt-4": {"provider": "openai", "model": "gpt-4"},
    "gpt-3.5": {"provider": "openai", "model": "gpt-3.5-turbo"},
    "o1": {"provider": "openai", "model": "o1"},
    "o1-mini": {"provider": "openai", "model": "o1-mini"},
    "o1-preview": {"provider": "openai", "model": "o1-preview"},
    
    # Anthropic 模型
    "anthropic": {"provider": "anthropic", "model": None},  # 使用环境变量中的模型
    "claude": {"provider": "anthropic", "model": "claude-sonnet-4-5-20250929"},
    "claude-sonnet": {"provider": "anthropic", "model": "claude-sonnet-4-5-20250929"},
    "claude-opus": {"provider": "anthropic", "model": "claude-3-opus-20240229"},
    "claude-haiku": {"provider": "anthropic", "model": "claude-3-haiku-20240307"},
}


def register_model_preset(
    name: str,
    provider: Literal["doubao", "openai", "anthropic", "custom"],
    model: Optional[str] = None,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    **kwargs
) -> None:
    """
    注册自定义模型预设
    
    Args:
        name: 预设名称（用于快速切换）
        provider: 模型提供商
        model: 模型名称
        base_url: API 地址（可选）
        api_key: API 密钥（可选）
        **kwargs: 其他配置参数
        
    使用示例:
        # 注册一个自定义模型
        register_model_preset(
            "my-model",
            provider="custom",
            model="my-custom-model",
            base_url="https://my-api.com/v1",
            api_key="my-key"
        )
        
        # 然后可以快速切换
        use_model("my-model")
    """
    preset = {"provider": provider, "model": model}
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


def use_model(
    name_or_model: str,
    temperature: float = 0.7,
    **kwargs
) -> LLMConfig:
    """
    快速切换到指定模型
    
    可以使用预设名称或直接指定模型名称
    
    Args:
        name_or_model: 预设名称（如 "gpt-4o", "claude", "doubao"）
                       或完整模型名称（如 "gpt-4-turbo-2024-04-09"）
        temperature: 温度参数
        **kwargs: 其他配置参数
        
    Returns:
        配置好的 LLMConfig 实例
        
    使用示例:
        # 使用预设
        use_model("gpt-4o")
        use_model("claude")
        use_model("doubao")
        
        # 使用完整模型名称
        use_model("gpt-4-turbo-2024-04-09")
        
        # 带额外参数
        use_model("gpt-4o", temperature=0.5, max_tokens=4096)
    """
    # 检查是否是预设名称
    if name_or_model in MODEL_PRESETS:
        preset = MODEL_PRESETS[name_or_model].copy()
        preset["temperature"] = temperature
        preset.update(kwargs)
        
        provider = preset.pop("provider")
        model = preset.pop("model", None)
        
        # 从环境变量补充 API 密钥和 base_url
        if provider == "doubao":
            preset.setdefault("api_key", os.getenv("ARK_API_KEY") or os.getenv("DOUBAO_API_KEY"))
            preset.setdefault("base_url", os.getenv("DOUBAO_BASE_URL") or LLMConfig.DEFAULT_BASE_URLS.get("doubao"))
        elif provider == "openai":
            preset.setdefault("api_key", os.getenv("OPENAI_API_KEY"))
            if os.getenv("OPENAI_BASE_URL"):
                preset.setdefault("base_url", os.getenv("OPENAI_BASE_URL"))
        elif provider == "anthropic":
            preset.setdefault("api_key", os.getenv("ANTHROPIC_API_KEY"))
        
        config = LLMConfig(
            provider=provider,
            model=model,
            **preset
        )
    else:
        # 尝试自动检测提供商
        if name_or_model.startswith("gpt-") or name_or_model.startswith("o1"):
            provider = "openai"
        elif name_or_model.startswith("claude"):
            provider = "anthropic"
        elif name_or_model.startswith("doubao"):
            provider = "doubao"
        else:
            # 默认使用 OpenAI 兼容接口
            provider = "openai"
        
        config = LLMConfig(
            provider=provider,
            model=name_or_model,
            temperature=temperature,
            **kwargs
        )
        
        # 从环境变量补充配置
        if provider == "doubao":
            config.api_key = config.api_key or os.getenv("ARK_API_KEY") or os.getenv("DOUBAO_API_KEY")
            config.base_url = config.base_url or os.getenv("DOUBAO_BASE_URL") or LLMConfig.DEFAULT_BASE_URLS.get("doubao")
        elif provider == "openai":
            config.api_key = config.api_key or os.getenv("OPENAI_API_KEY")
            config.base_url = config.base_url or os.getenv("OPENAI_BASE_URL")
        elif provider == "anthropic":
            config.api_key = config.api_key or os.getenv("ANTHROPIC_API_KEY")
    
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
        # 临时使用 GPT-4o
        with use_model_context("gpt-4o"):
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
        当前提供商名称
    """
    config = get_llm_config()
    return config.provider


# ============================================================================
# 便捷导出
# ============================================================================

__all__ = [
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
]

