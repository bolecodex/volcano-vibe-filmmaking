# -*- coding: utf-8 -*-
"""
供应商注册表

管理所有供应商实例，提供模型查找和路由功能。
"""

from typing import Dict, Optional, List, Tuple, Any
from .base_provider import BaseProvider
from .models import MediaType


class ProviderRegistry:
    """
    供应商注册表
    
    管理所有供应商实例，提供模型查找和路由功能。
    """
    
    _instance = None
    
    # 供应商别名映射 (旧名 -> 新名)
    PROVIDER_ALIASES = {
        "seedream": "fal_image",  # 向后兼容: seedream -> fal_image
    }
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._providers: Dict[str, BaseProvider] = {}
            cls._instance._model_to_provider: Dict[str, str] = {}  # model_id -> provider_id 映射
            cls._instance._initialized = False
        return cls._instance
    
    def register(self, provider: BaseProvider):
        """注册供应商"""
        provider_id = provider.provider_id
        self._providers[provider_id] = provider
        
        # 建立 model_id -> provider_id 映射
        for model in provider.get_supported_models():
            model_id = model["model_id"]
            self._model_to_provider[model_id] = provider_id
    
    def get_provider(self, provider_id: str) -> Optional[BaseProvider]:
        """获取供应商实例（支持别名）"""
        # 首先尝试直接查找
        provider = self._providers.get(provider_id)
        if provider:
            return provider
        
        # 尝试通过别名查找
        aliased_id = self.PROVIDER_ALIASES.get(provider_id)
        if aliased_id:
            return self._providers.get(aliased_id)
        
        return None
    
    def get_provider_for_model(self, model_id: str) -> Optional[BaseProvider]:
        """根据 model_id 获取对应的供应商"""
        provider_id = self._model_to_provider.get(model_id)
        if provider_id:
            return self._providers.get(provider_id)
        return None
    
    def find_model(self, model_id: str) -> Tuple[Optional[BaseProvider], Optional[Dict]]:
        """查找模型，返回 (provider, model_config)"""
        provider = self.get_provider_for_model(model_id)
        if provider:
            model_config = provider.get_model_config(model_id)
            return provider, model_config
        return None, None
    
    def list_all_models(self, media_type: MediaType = None) -> List[Dict[str, Any]]:
        """列出所有可用模型"""
        result = []
        for provider in self._providers.values():
            if media_type and provider.media_type != media_type:
                continue
            
            for model in provider.get_supported_models():
                result.append({
                    "provider_id": provider.provider_id,
                    "provider_name": provider.provider_name,
                    **model
                })
        return result
    
    def list_providers(self) -> List[Dict[str, Any]]:
        """列出所有供应商"""
        return [
            {
                "provider_id": p.provider_id,
                "provider_name": p.provider_name,
                "api_type": p.api_type.value if hasattr(p.api_type, 'value') else str(p.api_type),
                "media_type": p.media_type.value if hasattr(p.media_type, 'value') else str(p.media_type),
                "models_count": len(p.get_supported_models()),
            }
            for p in self._providers.values()
        ]
    
    def initialize(self):
        """初始化注册表，注册所有供应商"""
        if self._initialized:
            return
        
        # 自动注册所有供应商
        from .providers import ALL_PROVIDERS
        
        for ProviderClass in ALL_PROVIDERS:
            self.register(ProviderClass())
        
        self._initialized = True
    
    def reset(self):
        """重置注册表（主要用于测试）"""
        self._providers.clear()
        self._model_to_provider.clear()
        self._initialized = False


# 全局单例
_registry: Optional[ProviderRegistry] = None


def get_registry() -> ProviderRegistry:
    """获取全局注册表实例"""
    global _registry
    if _registry is None:
        _registry = ProviderRegistry()
        _registry.initialize()
    return _registry

