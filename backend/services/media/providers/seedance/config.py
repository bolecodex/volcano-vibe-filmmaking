# -*- coding: utf-8 -*-
"""
Seedance 供应商配置
"""

# 导入统一 API 配置
from core.config.api_config import get_media_queue_url, API_KEY_ENV_NAME

SEEDANCE_CONFIG = {
    "provider_id": "seedance",
    "provider_name": "Seedance",
    "fal_queue_url": get_media_queue_url(),  # 使用统一配置
    "api_key_env": API_KEY_ENV_NAME,  # 统一使用 SORA2_API_KEY
    "api_type": "async",
    "media_type": "video",
    
    # Seedance 端点
    "endpoints": {
        "seedance-1.5-pro": {
            "t2v": "fal-ai/bytedance/seedance/v1.5/pro/text-to-video",
            "i2v": "fal-ai/bytedance/seedance/v1.5/pro/image-to-video",
        },
        "seedance-1.0-pro": {
            "t2v": "fal-ai/bytedance/seedance/v1/pro/text-to-video",
            "i2v": "fal-ai/bytedance/seedance/v1/pro/image-to-video",
        },
        "seedance-1.0-fast": {
            "t2v": "fal-ai/bytedance/seedance/v1/pro/fast/text-to-video",
            "i2v": "fal-ai/bytedance/seedance/v1/pro/fast/image-to-video",
        },
        "seedance-lite-r2v": {
            "r2v": "fal-ai/bytedance/seedance/v1/lite/reference-to-video",
        },
        "seedance-1.0-lite": {
            "t2v": "fal-ai/bytedance/seedance/v1/lite/text-to-video",
            "i2v": "fal-ai/bytedance/seedance/v1/lite/image-to-video",
        },
    },
    
    # 状态查询基础路径
    "bytedance_requests_base": "fal-ai/bytedance/requests",
    
    "models": [
        {
            "model_id": "seedance-1.5-pro",
            "model_name": "Seedance 1.5 Pro",
            "description": "Generate videos with audio with Seedance 1.5 (supports start & end frame)",
            "tags": ["bytedance", "seedance", "audio"],
            "is_default": False,
            "supports_end_frame": True,  # i2v 模式支持 end_image_url
            "api_type": "async",
            "supported_modes": ["t2v", "i2v"],
            "supported_durations": ["4", "5", "6", "7", "8", "9", "10", "11", "12"],
            "default_duration": "5",
            "supported_resolutions": ["480p", "720p"],
            "default_resolution": "720p",
            "supported_aspect_ratios": ["21:9", "16:9", "4:3", "1:1", "3:4", "9:16"],
            "default_aspect_ratio": "16:9",
            "supports_audio": True,
            "default_generate_audio": True,
            "supports_camera_fixed": True,
            "default_camera_fixed": False,
            "supports_seed": True,
            "supports_safety_checker": True,
            "default_safety_checker": True,
            "quality_tier": "high",
            "quality_score": 9.0,
            "avg_time": 120,
            "cost_per_unit": 0.10,
        },
        {
            "model_id": "seedance-1.0-pro",
            "model_name": "Seedance 1.0 Pro",
            "description": "Seedance 1.0 Pro, a high quality video generation model developed by Bytedance",
            "tags": ["bytedance", "high-quality", "t2v", "i2v"],
            "is_default": False,
            "supports_end_frame": True,  # i2v 模式支持 end_image_url
            "api_type": "async",
            "supported_modes": ["t2v", "i2v"],  # 支持 text-to-video 和 image-to-video
            "supported_durations": ["2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"],
            "default_duration": "5",
            "supported_resolutions": ["480p", "720p", "1080p"],
            "default_resolution": "1080p",
            "supported_aspect_ratios": ["21:9", "16:9", "4:3", "1:1", "3:4", "9:16"],
            "default_aspect_ratio": "16:9",
            "supports_camera_fixed": True,
            "default_camera_fixed": False,
            "supports_seed": True,
            "supports_safety_checker": True,
            "default_safety_checker": True,
            "quality_tier": "high",
            "quality_score": 8.5,
            "avg_time": 90,
            "cost_per_unit": 0.08,
        },
        {
            "model_id": "seedance-1.0-fast",
            "model_name": "Seedance 1.0 Pro Fast",
            "description": "Seedance 1.0 Pro Fast, a next-generation video model designed to deliver maximum performance at minimal cost",
            "tags": ["bytedance", "fast", "motion"],
            "is_default": False,
            "is_fast": True,
            "api_type": "async",
            "supported_modes": ["t2v", "i2v"],
            "supported_durations": ["2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"],
            "default_duration": "5",
            "supported_resolutions": ["480p", "720p", "1080p"],
            "default_resolution": "1080p",
            "supported_aspect_ratios": ["21:9", "16:9", "4:3", "1:1", "3:4", "9:16"],
            "default_aspect_ratio": "16:9",
            "supports_camera_fixed": True,
            "default_camera_fixed": False,
            "supports_seed": True,
            "supports_safety_checker": True,
            "default_safety_checker": True,
            "quality_tier": "standard",
            "quality_score": 7.5,
            "avg_time": 45,
            "cost_per_unit": 0.05,
        },
        {
            "model_id": "seedance-lite-r2v",
            "model_name": "Seedance Lite Reference-to-Video",
            "description": "Seedance Lite allows the use of 1 to 4 images as reference to create a high-quality video",
            "tags": ["bytedance", "reference-to-video", "image-to-video"],
            "is_default": False,
            "api_type": "async",
            "supported_modes": ["r2v"],  # Reference-to-Video 模式
            "min_reference_images": 1,
            "max_reference_images": 4,
            "supported_durations": ["2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"],
            "default_duration": "5",
            "supported_resolutions": ["480p", "720p"],
            "default_resolution": "720p",
            "supported_aspect_ratios": ["21:9", "16:9", "4:3", "1:1", "3:4", "9:16", "auto"],
            "default_aspect_ratio": "auto",
            "supports_camera_fixed": True,
            "default_camera_fixed": False,
            "supports_seed": True,
            "supports_safety_checker": True,
            "default_safety_checker": True,
            "quality_tier": "high",
            "quality_score": 8.0,
            "avg_time": 90,
            "cost_per_unit": 0.07,
        },
        {
            "model_id": "seedance-1.0-lite",
            "model_name": "Seedance 1.0 Lite",
            "description": "Seedance 1.0 Lite, a lightweight image-to-video model for fast video generation",
            "tags": ["bytedance", "lite", "image-to-video", "fast"],
            "is_default": False,
            "supports_end_frame": True,  # 支持 end_image_url
            "api_type": "async",
            "supported_modes": ["t2v", "i2v"],  # 支持 text-to-video 和 image-to-video
            "supported_durations": ["2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"],
            "default_duration": "5",
            "supported_resolutions": ["480p", "720p", "1080p"],
            "default_resolution": "720p",
            "supported_aspect_ratios": ["21:9", "16:9", "4:3", "1:1", "3:4", "9:16", "9:21", "auto"],
            "default_aspect_ratio": "16:9",
            "supports_camera_fixed": True,
            "default_camera_fixed": False,
            "supports_seed": True,
            "supports_safety_checker": True,
            "default_safety_checker": True,
            "quality_tier": "standard",
            "quality_score": 7.5,
            "avg_time": 60,
            "cost_per_unit": 0.05,
        },
    ]
}

