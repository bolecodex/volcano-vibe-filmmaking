# -*- coding: utf-8 -*-
"""
统一 API 配置

使用火山引擎方舟（Volcengine Ark）作为 LLM 接入点。

配置来源（按优先级）:
1. 数据库 system_settings 表（通过前端界面可修改）
2. 环境变量（.env 文件中的 ARK_API_KEY）
3. 硬编码默认值（后备）

使用方式:
    from core.config.api_config import get_api_key, get_api_base_url
    
    api_key = get_api_key()
    base_url = get_api_base_url()
"""

import os
from typing import Optional

# ============================================================================
# 默认配置常量（后备值）
# ============================================================================

# 火山引擎方舟 API 地址
_DEFAULT_API_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"

# 默认 API Key（优先从环境变量 ARK_API_KEY 读取）
_DEFAULT_API_KEY = os.getenv("ARK_API_KEY", "")

# 向后兼容的常量名
UNIFIED_API_BASE_URL = _DEFAULT_API_BASE_URL
API_KEY_ENV_NAME = "SORA2_API_KEY"  # 保留用于兼容性


# ============================================================================
# API 端点（动态计算）
# ============================================================================

class ApiEndpoints:
    """API 端点常量"""
    
    @staticmethod
    def get_llm_url() -> str:
        """LLM 接口"""
        return get_api_base_url()
    
    @staticmethod
    def get_media_queue_url() -> str:
        """媒体生成接口"""
        return f"{get_api_base_url()}/va/queue/predictions"
    
    @staticmethod
    def get_videos_url() -> str:
        """视频生成接口"""
        return f"{get_api_base_url()}/videos"
    
    # 保留静态属性用于向后兼容
    LLM = _DEFAULT_API_BASE_URL
    MEDIA_QUEUE = f"{_DEFAULT_API_BASE_URL}/va/queue/predictions"
    VIDEOS = f"{_DEFAULT_API_BASE_URL}/videos"


# ============================================================================
# 数据库配置读取（延迟导入避免循环依赖）
# ============================================================================

def _get_setting_from_db(key: str, default: str) -> str:
    """
    从数据库读取配置
    
    使用延迟导入避免循环依赖问题
    """
    try:
        from backend.services.settings_service import get_setting
        value = get_setting(key)
        return value if value else default
    except Exception:
        # 数据库未初始化或导入失败时返回默认值
        return default


# ============================================================================
# 获取配置函数
# ============================================================================

def get_api_key() -> str:
    """
    获取统一 API Key
    
    从数据库 system_settings 表读取，如果未配置则使用默认值。
    
    Returns:
        API Key 字符串
    """
    return _get_setting_from_db('api_key', _DEFAULT_API_KEY)


def get_api_base_url() -> str:
    """
    获取统一 API 基础 URL
    
    从数据库 system_settings 表读取，如果未配置则使用默认值。
    
    Returns:
        API 基础 URL
    """
    return _get_setting_from_db('api_base_url', _DEFAULT_API_BASE_URL)


def get_media_queue_url() -> str:
    """
    获取媒体生成队列 URL
    
    Returns:
        媒体队列 API URL
    """
    base = get_api_base_url()
    return f"{base}/va/queue/predictions"


def get_videos_url() -> str:
    """
    获取视频生成 URL
    
    Returns:
        视频 API URL
    """
    base = get_api_base_url()
    return f"{base}/videos"


# ============================================================================
# 导出
# ============================================================================

__all__ = [
    # 常量（默认值，用于向后兼容）
    "UNIFIED_API_BASE_URL",
    "API_KEY_ENV_NAME",
    "ApiEndpoints",
    # 函数
    "get_api_key",
    "get_api_base_url",
    "get_media_queue_url",
    "get_videos_url",
]
