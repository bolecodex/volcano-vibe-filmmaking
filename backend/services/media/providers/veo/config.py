# -*- coding: utf-8 -*-
"""
Veo 供应商配置

支持 Google Veo 系列模型，通过 sora2.pub 网关调用：
- veo3: 首帧模式（通过 quality 参数选择 standard/pro）
- veo3.1: 首尾帧模式（通过 quality 参数选择 standard/pro）
- veo3.1-components: 多图参考
"""

# 模型 + 质量 -> API model_id 映射
# (model_id, quality) -> api_model_id
MODEL_QUALITY_MAPPING = {
    # ("veo3", "standard"): "veo3",          # 暂时禁用 veo3
    # ("veo3", "pro"): "veo3-pro",           # 暂时禁用 veo3
    ("veo3.1", "standard"): "veo3.1",
    ("veo3.1", "pro"): "veo3.1-pro",
    ("veo3.1-components", "standard"): "veo3.1-components",
    ("veo3.1-components", "pro"): "veo3.1-components",  # 多图参考没有 pro 版本
}


def get_api_model_id(model_id: str = "veo3.1", quality: str = "standard") -> str:
    """根据模型和质量参数获取实际的 API model_id
    
    Args:
        model_id: veo3.1 / veo3.1-components
        quality: standard / pro
        
    Returns:
        API model_id
    """
    key = (model_id, quality)
    return MODEL_QUALITY_MAPPING.get(key, model_id)


VEO_CONFIG = {
    "provider_id": "veo",
    "provider_name": "Veo",
    "api_url": "https://api.sora2.pub/v1/videos",
    "api_key_env": "IMAGE_GEN_API_KEY",
    "api_type": "async",
    "media_type": "video",
    
    "models": [
        # 暂时禁用 veo3
        # {
        #     "model_id": "veo3",
        #     "model_name": "Veo3 首帧",
        #     "is_default": False,
        #     "api_type": "async",
        #     "supported_modes": ["t2v", "i2v"],
        #     
        #     # 尺寸选项
        #     "supported_sizes": ["1600x900", "900x1600"],
        #     "default_size": "1600x900",
        #     
        #     # 分辨率选项（供前端使用）
        #     "supported_resolutions": ["1600x900", "900x1600"],
        #     "default_resolution": "1600x900",
        #     
        #     # 质量选项
        #     "supported_qualities": ["standard", "pro"],
        #     "default_quality": "standard",
        #     
        #     # 元信息
        #     "quality_tier": "standard",
        #     "quality_score": 8.0,
        #     "avg_time": 90,
        #     "cost_per_unit": 0.10,
        # },
        {
            "model_id": "veo3.1",
            "model_name": "Veo3.1 首尾帧",
            "is_default": False,
            "api_type": "async",
            "supported_modes": ["t2v", "i2v"],
            "supports_end_frame": True,  # 支持首尾帧模式
            
            # 尺寸选项
            "supported_sizes": ["1600x900", "900x1600"],
            "default_size": "1600x900",
            
            # 分辨率选项（供前端使用）
            "supported_resolutions": ["1600x900", "900x1600"],
            "default_resolution": "1600x900",
            
            # 质量选项
            "supported_qualities": ["standard", "pro"],
            "default_quality": "standard",
            
            # 时长（固定值，用于显示）
            "duration": "8",
            
            # 元信息
            "quality_tier": "standard",
            "quality_score": 8.5,
            "avg_time": 90,
            "cost_per_unit": 0.10,
        },
        {
            "model_id": "veo3.1-components",
            "model_name": "Veo3.1 多图参考",
            "is_default": False,
            "api_type": "async",
            "supported_modes": ["t2v", "r2v"],  # 多图参考模式
            
            # 尺寸选项 - 多图参考模式只支持 16:9
            "supported_sizes": ["1600x900"],
            "default_size": "1600x900",
            
            # 分辨率选项（供前端使用）
            "supported_resolutions": ["1600x900"],
            "default_resolution": "1600x900",
            
            # 质量选项（多图参考无 pro 版本）
            "supported_qualities": ["standard"],
            "default_quality": "standard",
            
            # 多图参考配置（与 Seedance R2V 保持一致）
            "min_reference_images": 1,
            "max_reference_images": 3,
            
            # 元信息
            "quality_tier": "high",
            "quality_score": 8.5,
            "avg_time": 90,
            "cost_per_unit": 0.12,
        },
    ],
}
