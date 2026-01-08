# -*- coding: utf-8 -*-
"""
统一媒体生成服务模块

提供图片和视频生成的统一抽象层：
- 统一的请求/响应模型
- Provider 抽象和注册表
- 同步/异步调用处理
"""

from .models import (
    MediaType,
    GenerationMode,
    ApiType,
    TaskStatus,
    ExecutionMode,
    MediaGenerationRequest,
    MediaGenerationResult,
    GeneratedAsset,
    ProviderInfo,
    ModelInfo,
    CostInfo,
)
from .base_provider import BaseProvider
from .registry import ProviderRegistry, get_registry
from .service import MediaGenerationService, get_media_service

__all__ = [
    # Enums
    "MediaType",
    "GenerationMode",
    "ApiType",
    "TaskStatus",
    "ExecutionMode",
    # Models
    "MediaGenerationRequest",
    "MediaGenerationResult",
    "GeneratedAsset",
    "ProviderInfo",
    "ModelInfo",
    "CostInfo",
    # Provider
    "BaseProvider",
    # Registry
    "ProviderRegistry",
    "get_registry",
    # Service
    "MediaGenerationService",
    "get_media_service",
]

