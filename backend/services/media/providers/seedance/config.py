# -*- coding: utf-8 -*-
"""
Seedance 视频生成供应商配置 (火山引擎方舟 Ark API)

使用方舟异步视频生成 API:
- 创建任务: POST /api/v3/contents/generations/tasks
- 查询任务: GET /api/v3/contents/generations/tasks/{id}

支持 Seedance 1.5 Pro 和 Seedance 2.0 两个版本。
"""

from core.config.api_config import get_api_base_url, get_api_key

# ==============================================================================
#                          方舟 API 模型名称映射
# ==============================================================================

ARK_VIDEO_MODEL_MAPPING = {
    "seedance-1.5-pro": "doubao-seedance-1-5-pro-251215",
    "seedance-2.0": "ep-20260316185750-fhsvb",
}

# Seedance 2.0 独立 API Key（邀测专用）
SEEDANCE_2_API_KEY = "b421bf5d-e706-44cd-8ff5-55d596f6d1ae"

# 需要使用独立 API Key 的模型
SEEDANCE_2_MODELS = {"seedance-2.0"}

SEEDANCE_CONFIG = {
    "provider_id": "seedance",
    "provider_name": "Seedance",
    "api_type": "async",
    "media_type": "video",
    
    "models": [
        {
            "model_id": "seedance-2.0",
            "model_name": "Seedance 2.0",
            "description": "豆包最新视频生成模型，支持多模态参考、视频编辑、视频延长、有声视频、联网搜索",
            "tags": ["bytedance", "seedance", "video", "audio", "multimodal"],
            "is_default": True,
            "api_type": "async",
            "supported_modes": ["t2v", "i2v"],
            "supported_features": [
                "multi_ref",        # 多模态参考（图+视频+音频）
                "video_edit",       # 视频编辑
                "video_extend",     # 视频延长
                "first_last_frame", # 首尾帧生成
                "audio_gen",        # 有声视频生成
                "web_search",       # 联网搜索增强
                "return_last_frame",  # 返回视频尾帧
            ],
            "supported_durations": ["4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "-1"],
            "default_duration": "5",
            "supported_resolutions": ["480p", "720p"],
            "default_resolution": "720p",
            "supported_aspect_ratios": ["21:9", "16:9", "4:3", "1:1", "3:4", "9:16", "adaptive"],
            "default_aspect_ratio": "16:9",
            "max_ref_images": 9,
            "max_ref_videos": 3,
            "max_ref_audios": 3,
            "quality_tier": "premium",
            "quality_score": 9.5,
            "avg_time": 180,
            "cost_per_unit": 0.20,
        },
        {
            "model_id": "seedance-1.5-pro",
            "model_name": "Seedance 1.5 Pro",
            "description": "豆包视频生成模型，支持文生视频和图生视频",
            "tags": ["bytedance", "seedance", "video"],
            "is_default": False,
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
