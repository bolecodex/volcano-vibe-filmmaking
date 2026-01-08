#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Seedream Provider 测试脚本

测试统一媒体生成架构中的 Seedream 供应商
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from backend.services.media import get_registry
from backend.services.media.models import (
    MediaGenerationRequest, 
    GenerationMode,
)


def test_seedream_provider():
    """测试 Seedream Provider"""
    
    print("=" * 60)
    print("🧪 Seedream Provider 测试")
    print("=" * 60)
    
    # 1. 获取 registry 和 provider
    print("\n📦 获取 Provider...")
    registry = get_registry()
    provider = registry.get_provider("seedream")
    
    if not provider:
        print("❌ 未找到 seedream provider")
        return
    
    print(f"✅ Provider: {provider.provider_name} ({provider.provider_id})")
    print(f"   API Type: {provider.api_type}")
    print(f"   Media Type: {provider.media_type}")
    
    # 2. 显示支持的模型
    print("\n📋 支持的模型:")
    models = provider.get_supported_models()
    for m in models:
        default_mark = " (默认)" if m.get("is_default") else ""
        fast_mark = " ⚡" if m.get("is_fast") else ""
        print(f"   - {m['model_id']}: {m['model_name']}{default_mark}{fast_mark}")
        print(f"     质量: {m.get('quality_tier', 'N/A')}, 平均耗时: {m.get('avg_time', 'N/A')}s")
    
    # 3. 构建请求
    print("\n🚀 构建生成请求...")
    request = MediaGenerationRequest(
        prompt="A cute cat sitting on a windowsill, anime style, soft lighting, cozy atmosphere",
        model="seedream-4.5",
        mode=GenerationMode.TEXT_TO_IMAGE,
        aspect_ratio="1:1",
        size="2K",
        extra_params={
            "num_images": 1,
            "enable_safety_checker": True,
        }
    )
    
    print(f"   Prompt: {request.prompt[:50]}...")
    print(f"   Model: {request.model}")
    print(f"   Mode: {request.mode}")
    print(f"   Aspect Ratio: {request.aspect_ratio}")
    print(f"   Size: {request.size}")
    
    # 4. 执行生成
    print("\n⏳ 开始生成...")
    result = provider.generate(request)
    
    # 5. 显示结果
    print("\n📊 生成结果:")
    print(f"   Task ID: {result.task_id}")
    print(f"   Status: {result.status}")
    print(f"   Success: {result.success}")
    print(f"   Elapsed: {result.elapsed_seconds}s")
    
    if result.provider:
        print(f"   Provider: {result.provider.provider_name}")
    if result.model:
        print(f"   Model: {result.model.model_name}")
    
    if result.success and result.assets:
        print(f"\n✅ 生成成功! 共 {len(result.assets)} 张图片:")
        for idx, asset in enumerate(result.assets):
            print(f"\n   [{idx + 1}] ID: {asset.id}")
            print(f"       URL: {asset.url[:80]}...")
            print(f"       Format: {asset.file_format}")
            if asset.width and asset.height:
                print(f"       Size: {asset.width}x{asset.height}")
    else:
        print(f"\n❌ 生成失败:")
        print(f"   Error Code: {result.error_code}")
        print(f"   Error Message: {result.error_message}")
    
    print("\n" + "=" * 60)
    print("测试完成!")
    print("=" * 60)
    
    return result


if __name__ == "__main__":
    test_seedream_provider()

