# -*- coding: utf-8 -*-
"""
Sora2 供应商配置

重构后使用单一模型，通过参数动态选择 API model:
- orientation: portrait(竖屏) / landscape(横屏)
- duration: 10 / 15 / 25 秒
- quality: sd(标清) / hd(高清)
"""

# 导入统一 API 配置
from core.config.api_config import get_videos_url, API_KEY_ENV_NAME

# 参数组合 -> API model_id 映射
# (orientation, duration, quality) -> model_id
MODEL_MAPPING = {
    # 标清 10s
    ("portrait", "10", "sd"): "sora2-portrait",
    ("landscape", "10", "sd"): "sora2-landscape",
    # 标清 15s
    ("portrait", "15", "sd"): "sora2-portrait-15s",
    ("landscape", "15", "sd"): "sora2-landscape-15s",
    # 高清 15s
    ("portrait", "15", "hd"): "sora2-pro-portrait-hd-15s",
    ("landscape", "15", "hd"): "sora2-pro-landscape-hd-15s",
    # 高清 25s
    ("portrait", "25", "hd"): "sora2-pro-portrait-25s",
    ("landscape", "25", "hd"): "sora2-pro-landscape-25s",
}


def get_api_model_id(orientation: str = "landscape", duration: str = "10", quality: str = "sd") -> str:
    """根据参数组合获取实际的 API model_id
    
    Args:
        orientation: portrait / landscape
        duration: 10 / 15 / 25
        quality: sd / hd
        
    Returns:
        API model_id，如果组合无效则返回默认值 sora2-landscape
    """
    key = (orientation, duration, quality)
    return MODEL_MAPPING.get(key, "sora2-landscape")


SORA2_CONFIG = {
    "provider_id": "sora2",
    "provider_name": "Sora2",
    "api_url": get_videos_url(),  # 使用统一配置
    "api_key_env": API_KEY_ENV_NAME,  # 统一使用 SORA2_API_KEY
    "api_type": "async",
    "media_type": "video",
    
    "models": [
        {
            "model_id": "sora2",
            "model_name": "Sora2",
            "is_default": True,
            "api_type": "async",
            "supported_modes": ["t2v", "i2v"],
            
            # 动态参数选项
            "supported_orientations": ["landscape", "portrait"],
            "supported_durations": ["10", "15", "25"],
            "supported_qualities": ["sd", "hd"],
            
            # 默认值
            "default_orientation": "landscape",
            "default_duration": "10",
            "default_quality": "sd",
            
            # 元信息
            "quality_tier": "high",
            "quality_score": 8.5,
            "avg_time": 120,
            "cost_per_unit": 0.10,
        },
    ],
    
    # 支持的风格
    "supported_styles": ["anime", "festive", "cinematic", "realistic"],
}
