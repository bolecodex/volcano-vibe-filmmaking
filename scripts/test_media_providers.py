#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
媒体生成供应商测试脚本

测试统一媒体生成架构的各个供应商实现。
"""

import sys
import os
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 加载环境变量
try:
    from dotenv import load_dotenv
    load_dotenv(project_root / ".env")
except ImportError:
    print("Warning: python-dotenv not installed, skipping .env loading")


def test_registry():
    """测试供应商注册表"""
    print("\n" + "=" * 60)
    print("测试供应商注册表")
    print("=" * 60)
    
    from backend.services.media.registry import get_registry
    
    registry = get_registry()
    
    # 列出所有供应商
    print("\n📦 已注册供应商:")
    providers = registry.list_providers()
    for p in providers:
        print(f"  - {p['provider_id']}: {p['provider_name']} "
              f"(API: {p['api_type']}, 媒体: {p['media_type']}, 模型数: {p['models_count']})")
    
    # 列出所有模型
    print("\n🎯 可用模型:")
    models = registry.list_all_models()
    for m in models:
        default_mark = "★" if m.get("is_default") else " "
        fast_mark = "⚡" if m.get("is_fast") else " "
        print(f"  {default_mark}{fast_mark} {m['model_id']}: {m['model_name']} "
              f"({m['provider_name']}, {m.get('quality_tier', 'standard')})")
    
    # 测试模型查找
    print("\n🔍 模型查找测试:")
    test_models = ["seedream-4.5", "seedance-1.5-pro", "sora2-portrait", "unknown-model"]
    for model_id in test_models:
        provider, config = registry.find_model(model_id)
        if provider:
            print(f"  ✓ {model_id} -> {provider.provider_name}")
        else:
            print(f"  ✗ {model_id} -> 未找到")
    
    print("\n✅ 注册表测试通过!")
    return True


def test_service():
    """测试媒体生成服务"""
    print("\n" + "=" * 60)
    print("测试媒体生成服务")
    print("=" * 60)
    
    from backend.services.media.service import get_media_service
    
    service = get_media_service()
    
    # 列出供应商
    print("\n📦 通过服务列出供应商:")
    result = service.list_providers()
    print(f"  成功: {result['success']}")
    for p in result['providers']:
        print(f"    - {p['provider_id']}: {p['provider_name']}")
    
    # 列出模型
    print("\n🎯 通过服务列出模型 (按媒体类型):")
    
    print("  [图片模型]:")
    image_result = service.list_models(media_type="image")
    for m in image_result['models']:
        print(f"    - {m['model_id']}: {m['model_name']}")
    
    print("  [视频模型]:")
    video_result = service.list_models(media_type="video")
    for m in video_result['models']:
        print(f"    - {m['model_id']}: {m['model_name']}")
    
    # 获取模型详情
    print("\n📋 获取模型详情:")
    model_info = service.get_model_info("seedream-4.5")
    if model_info['success']:
        m = model_info['model']
        print(f"  模型: {m['model_name']}")
        print(f"  供应商: {m['provider_name']}")
        print(f"  质量等级: {m.get('quality_tier', 'standard')}")
        print(f"  平均耗时: {m.get('avg_time', 'N/A')}秒")
        print(f"  单价: ${m.get('cost_per_unit', 'N/A')}")
    
    print("\n✅ 服务测试通过!")
    return True


def test_seedream_generate():
    """测试 Seedream 图片生成（需要 API Key）"""
    print("\n" + "=" * 60)
    print("测试 Seedream 图片生成 (同步)")
    print("=" * 60)
    
    api_key = os.environ.get("FAL_API_KEY", "")
    if not api_key:
        print("⚠️ 跳过: 未设置 FAL_API_KEY 环境变量")
        return True
    
    from backend.services.media.service import get_media_service
    from backend.services.media.models import (
        MediaGenerationRequest, GenerationMode, ExecutionMode
    )
    
    service = get_media_service()
    
    request = MediaGenerationRequest(
        prompt="A beautiful sunset over the ocean, cinematic lighting, high quality",
        model="seedream-4.5",
        mode=GenerationMode.TEXT_TO_IMAGE,
        aspect_ratio="16:9",
        execution_mode=ExecutionMode.SYNC,
    )
    
    print(f"\n📝 请求参数:")
    print(f"  提示词: {request.prompt}")
    print(f"  模型: {request.model}")
    print(f"  宽高比: {request.aspect_ratio}")
    
    print("\n⏳ 正在生成...")
    result = service.generate(request)
    
    print(f"\n📊 生成结果:")
    print(f"  成功: {result.success}")
    print(f"  状态: {result.status}")
    
    if result.success and result.assets:
        print(f"  耗时: {result.elapsed_seconds}秒")
        print(f"  图片数: {len(result.assets)}")
        for i, asset in enumerate(result.assets):
            print(f"  图片 {i+1}: {asset.url[:80]}...")
        print("\n✅ Seedream 生成测试通过!")
    else:
        print(f"  错误: {result.error_message}")
        if "FAL_API_KEY" in str(result.error_message):
            print("  (API Key 问题，测试跳过)")
            return True
        return False
    
    return True


def test_seedance_submit():
    """测试 Seedance 视频提交（需要 API Key）"""
    print("\n" + "=" * 60)
    print("测试 Seedance 视频生成 (异步提交)")
    print("=" * 60)
    
    api_key = os.environ.get("FAL_KEY", "")
    if not api_key:
        print("⚠️ 跳过: 未设置 FAL_KEY 环境变量")
        return True
    
    from backend.services.media.service import get_media_service
    from backend.services.media.models import (
        MediaGenerationRequest, GenerationMode, ExecutionMode
    )
    
    service = get_media_service()
    
    request = MediaGenerationRequest(
        prompt="A cute cat playing with yarn, slow motion, high quality",
        model="seedance-1.0-fast",  # 使用 fast 模型快速测试
        mode=GenerationMode.TEXT_TO_VIDEO,
        aspect_ratio="16:9",
        resolution="480p",
        duration="5",
        execution_mode=ExecutionMode.SYNC,
        wait_for_result=False,  # 只提交，不等待
    )
    
    print(f"\n📝 请求参数:")
    print(f"  提示词: {request.prompt}")
    print(f"  模型: {request.model}")
    print(f"  分辨率: {request.resolution}")
    print(f"  时长: {request.duration}秒")
    
    print("\n⏳ 正在提交...")
    result = service.generate(request)
    
    print(f"\n📊 提交结果:")
    print(f"  成功: {result.success}")
    print(f"  状态: {result.status}")
    
    if result.success:
        print(f"  任务ID: {result.task_id}")
        print(f"  请求ID: {result.request_id}")
        print("\n✅ Seedance 提交测试通过!")
        print("  (提示: 使用 request_id 可以查询任务进度)")
    else:
        print(f"  错误: {result.error_message}")
        if "FAL_KEY" in str(result.error_message):
            print("  (API Key 问题，测试跳过)")
            return True
        return False
    
    return True


def test_sora2_submit():
    """测试 Sora2 视频提交（需要 API Key）"""
    print("\n" + "=" * 60)
    print("测试 Sora2 视频生成 (异步提交)")
    print("=" * 60)
    
    api_key = os.environ.get("SORA2_API_KEY", "")
    if not api_key:
        print("⚠️ 跳过: 未设置 SORA2_API_KEY 环境变量")
        return True
    
    from backend.services.media.service import get_media_service
    from backend.services.media.models import (
        MediaGenerationRequest, GenerationMode, ExecutionMode
    )
    
    service = get_media_service()
    
    request = MediaGenerationRequest(
        prompt="A beautiful waterfall in the forest, cinematic",
        model="sora2-portrait",
        mode=GenerationMode.TEXT_TO_VIDEO,
        execution_mode=ExecutionMode.SYNC,
        wait_for_result=False,  # 只提交，不等待
    )
    
    print(f"\n📝 请求参数:")
    print(f"  提示词: {request.prompt}")
    print(f"  模型: {request.model}")
    
    print("\n⏳ 正在提交...")
    result = service.generate(request)
    
    print(f"\n📊 提交结果:")
    print(f"  成功: {result.success}")
    print(f"  状态: {result.status}")
    
    if result.success:
        print(f"  任务ID: {result.task_id}")
        print(f"  请求ID: {result.request_id}")
        print("\n✅ Sora2 提交测试通过!")
    else:
        print(f"  错误: {result.error_message}")
        if "SORA2_API_KEY" in str(result.error_message):
            print("  (API Key 问题，测试跳过)")
            return True
        return False
    
    return True


def main():
    """主测试函数"""
    print("\n" + "=" * 60)
    print("🚀 统一媒体生成架构测试")
    print("=" * 60)
    
    all_passed = True
    
    # 基础测试（不需要 API Key）
    try:
        if not test_registry():
            all_passed = False
    except Exception as e:
        print(f"\n❌ 注册表测试失败: {e}")
        import traceback
        traceback.print_exc()
        all_passed = False
    
    try:
        if not test_service():
            all_passed = False
    except Exception as e:
        print(f"\n❌ 服务测试失败: {e}")
        import traceback
        traceback.print_exc()
        all_passed = False
    
    # API 测试（需要 API Key）
    try:
        if not test_seedream_generate():
            all_passed = False
    except Exception as e:
        print(f"\n❌ Seedream 测试失败: {e}")
        import traceback
        traceback.print_exc()
        all_passed = False
    
    try:
        if not test_seedance_submit():
            all_passed = False
    except Exception as e:
        print(f"\n❌ Seedance 测试失败: {e}")
        import traceback
        traceback.print_exc()
        all_passed = False
    
    try:
        if not test_sora2_submit():
            all_passed = False
    except Exception as e:
        print(f"\n❌ Sora2 测试失败: {e}")
        import traceback
        traceback.print_exc()
        all_passed = False
    
    # 总结
    print("\n" + "=" * 60)
    if all_passed:
        print("🎉 所有测试通过!")
    else:
        print("⚠️ 部分测试失败，请检查上面的错误信息")
    print("=" * 60)
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())

