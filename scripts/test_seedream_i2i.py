#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Seedream Provider 图生图测试脚本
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


def test_image_to_image():
    """测试图生图功能"""
    
    print("=" * 60)
    print("🎨 Seedream 图生图 (Image-to-Image) 测试")
    print("=" * 60)
    
    # 获取 provider
    registry = get_registry()
    provider = registry.get_provider("seedream")
    
    if not provider:
        print("❌ 未找到 seedream provider")
        return
    
    print(f"✅ Provider: {provider.provider_name}")
    
    # 使用一个公开可访问的测试图片
    input_image_url = "https://images.unsplash.com/photo-1514888286974-6c03e2ca1dba?w=800"
    
    print(f"\n📷 输入图片: {input_image_url[:60]}...")
    
    # 构建图生图请求
    print("\n🚀 构建图生图请求...")
    request = MediaGenerationRequest(
        prompt="Transform this cat to a cyberpunk style, neon lights, futuristic city background, high detail",
        model="seedream-4.5",
        mode=GenerationMode.IMAGE_TO_IMAGE,
        input_image=input_image_url,  # 单张图片
        size="2K",
        extra_params={
            "num_images": 1,
            "enable_safety_checker": True,
        }
    )
    
    print(f"   Prompt: {request.prompt[:50]}...")
    print(f"   Model: {request.model}")
    print(f"   Mode: {request.mode}")
    print(f"   Input Image: {request.input_image[:50]}...")
    
    # 执行生成
    print("\n⏳ 开始图生图...")
    result = provider.generate(request)
    
    # 显示结果
    print("\n📊 生成结果:")
    print(f"   Task ID: {result.task_id}")
    print(f"   Status: {result.status}")
    print(f"   Success: {result.success}")
    print(f"   Elapsed: {result.elapsed_seconds}s")
    
    if result.success and result.assets:
        print(f"\n✅ 图生图成功! 共 {len(result.assets)} 张图片:")
        for idx, asset in enumerate(result.assets):
            print(f"\n   [{idx + 1}] ID: {asset.id}")
            print(f"       URL: {asset.url}")
            print(f"       Format: {asset.file_format}")
    else:
        print(f"\n❌ 生成失败:")
        print(f"   Error Code: {result.error_code}")
        print(f"   Error Message: {result.error_message}")
    
    print("\n" + "=" * 60)
    print("测试完成!")
    print("=" * 60)
    
    return result


if __name__ == "__main__":
    test_image_to_image()

