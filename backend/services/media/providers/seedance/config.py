# -*- coding: utf-8 -*-
"""
Seedance 视频生成供应商配置 (火山引擎方舟 Ark API)

使用方舟异步视频生成 API:
- 创建任务: POST /api/v3/contents/generations/tasks
- 查询任务: GET /api/v3/contents/generations/tasks/{id}
"""

from core.config.api_config import get_api_base_url, get_api_key

# ==============================================================================
#                          方舟 API 模型名称映射
# ==============================================================================

ARK_VIDEO_MODEL_MAPPING = {
    "seedance-1.5-pro": "doubao-seedance-1-5-pro-251215",
}

SEEDANCE_CONFIG = {
    "provider_id": "seedance",
    "provider_name": "Seedance",
    "api_type": "async",
    "media_type": "video",
    
    "models": [
        {
            "model_id": "seedance-1.5-pro",
            "model_name": "Seedance 1.5 Pro",
            "description": "豆包视频生成模型，支持文生视频和图生视频",
            "tags": ["bytedance", "seedance", "video"],
            "is_default": True,
            "api_type": "async",
            "supported_modes": ["t2v", "i2v"],
            "supported_durations": ["5", "10"],
            "default_duration": "5",
            "supported_aspect_ratios": ["16:9", "9:16", "1:1"],
            "default_aspect_ratio": "16:9",
            "quality_tier": "high",
            "quality_score": 9.0,
            "avg_time": 120,
            "cost_per_unit": 0.10,
        },
    ]
}
