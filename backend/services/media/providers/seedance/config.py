# -*- coding: utf-8 -*-
"""
Seedance 供应商配置
"""

SEEDANCE_CONFIG = {
    "provider_id": "seedance",
    "provider_name": "Seedance",
    "fal_queue_url": "https://queue.fal.run",
    "api_key_env": "FAL_KEY",
    "api_type": "async",
    "media_type": "video",
    
    # Seedance 1.5 Pro 端点
    "endpoints": {
        "seedance-1.5-pro": {
            "t2v": "fal-ai/bytedance/seedance/v1.5/pro/text-to-video",
            "i2v": "fal-ai/bytedance/seedance/v1.5/pro/image-to-video",
        },
        "seedance-1.0-fast": {
            "t2v": "fal-ai/bytedance/seedance/v1/pro/fast/text-to-video",
            "i2v": "fal-ai/bytedance/seedance/v1/pro/fast/image-to-video",
        },
    },
    
    # 状态查询基础路径
    "bytedance_requests_base": "fal-ai/bytedance/requests",
    
    "models": [
        {
            "model_id": "seedance-1.5-pro",
            "model_name": "Seedance 1.5 Pro",
            "is_default": True,
            "api_type": "async",
            "supported_modes": ["t2v", "i2v"],
            "supported_durations": ["5", "10"],
            "supported_resolutions": ["480p", "720p", "1080p"],
            "supported_aspect_ratios": ["16:9", "9:16", "1:1"],
            "supports_audio": True,
            "quality_tier": "high",
            "quality_score": 9.0,
            "avg_time": 120,
            "cost_per_unit": 0.10,
        },
        {
            "model_id": "seedance-1.0-fast",
            "model_name": "Seedance 1.0 Fast",
            "is_default": False,
            "api_type": "async",
            "supported_modes": ["t2v", "i2v"],
            "supported_durations": ["5"],
            "supported_resolutions": ["480p", "720p"],
            "quality_tier": "standard",
            "quality_score": 7.5,
            "avg_time": 45,
            "cost_per_unit": 0.05,
            "is_fast": True,
        },
    ]
}

