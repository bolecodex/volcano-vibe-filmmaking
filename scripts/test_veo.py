# -*- coding: utf-8 -*-
"""
Veo 视频生成测试脚本

测试所有 Veo 模型的视频生成能力，重点测试图生视频功能。
"""

import os
import sys
import time
import json

# 添加项目根目录到 path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.services.media.providers.veo.provider import VeoProvider
from backend.services.media.models import MediaGenerationRequest


def test_veo_models():
    """测试所有 Veo 模型"""
    provider = VeoProvider()
    
    # 测试图片路径
    test_image = "/Users/x013/Desktop/project/novel_split/test-img/64f1f6ffa3116784b6e8ae2fd1356e4f.jpg"
    
    # Veo 支持的尺寸：1600x900 (横屏), 900x1600 (竖屏)
    # 注意：Veo 不支持 480p，使用最小尺寸测试
    
    # 测试提示词
    prompt = "A graceful anime-style girl with blonde hair and a yellow floral jacket, slowly turns her head and smiles, gentle breeze blowing her hair, cinematic lighting"
    
    # 所有要测试的模型配置
    test_cases = [
        # 模型    模式    质量        描述
        ("veo3", "t2v", "standard", "Veo3 文生视频 Standard"),
        ("veo3", "i2v", "standard", "Veo3 图生视频 Standard (首帧)"),
        ("veo3.1", "t2v", "standard", "Veo3.1 文生视频 Standard"),
        ("veo3.1", "i2v", "standard", "Veo3.1 图生视频 Standard (首尾帧)"),
        # 多图参考模式需要多张图片
        # ("veo3.1-components", "i2v", "standard", "Veo3.1 Components 多图参考"),
    ]
    
    results = []
    
    for model_id, mode, quality, description in test_cases:
        print(f"\n{'='*60}")
        print(f"测试: {description}")
        print(f"模型: {model_id}, 模式: {mode}, 质量: {quality}")
        print(f"{'='*60}")
        
        # 构建请求
        request = MediaGenerationRequest(
            prompt=prompt,
            model=model_id,
            mode=mode,
            extra_params={
                "quality": quality,
                "size": "900x1600",  # 使用竖屏尺寸
            }
        )
        
        # 图生视频模式添加输入图片
        if mode == "i2v":
            request.input_image = test_image
            print(f"输入图片: {test_image}")
        
        # 提交任务
        print(f"\n提交任务...")
        result = provider._do_async_submit(request)
        
        if not result.success:
            print(f"❌ 提交失败: {result.error_message}")
            results.append({
                "description": description,
                "model": model_id,
                "mode": mode,
                "quality": quality,
                "success": False,
                "error": result.error_message,
            })
            continue
        
        print(f"✓ 提交成功!")
        print(f"  任务 ID: {result.task_id}")
        print(f"  请求 ID: {result.request_id}")
        
        results.append({
            "description": description,
            "model": model_id,
            "mode": mode,
            "quality": quality,
            "success": True,
            "request_id": result.request_id,
            "task_id": result.task_id,
        })
    
    # 打印汇总
    print(f"\n\n{'='*60}")
    print("测试汇总")
    print(f"{'='*60}")
    
    success_count = sum(1 for r in results if r.get("success"))
    print(f"成功: {success_count}/{len(results)}")
    
    for r in results:
        status = "✓" if r.get("success") else "❌"
        print(f"  {status} {r['description']}")
        if r.get("success"):
            print(f"      request_id: {r.get('request_id')}")
        else:
            print(f"      error: {r.get('error')}")
    
    # 返回请求 IDs 用于后续查询状态
    return [r.get("request_id") for r in results if r.get("success") and r.get("request_id")]


def query_status(request_ids):
    """查询任务状态"""
    if not request_ids:
        print("没有可查询的任务")
        return
    
    provider = VeoProvider()
    
    print(f"\n查询 {len(request_ids)} 个任务的状态...")
    
    for request_id in request_ids:
        print(f"\n{'='*40}")
        print(f"查询任务: {request_id}")
        
        result = provider._do_async_query(request_id)
        
        print(f"  状态: {result.status}")
        print(f"  成功: {result.success}")
        
        if result.assets:
            for asset in result.assets:
                print(f"  视频URL: {asset.url}")
        
        if result.error_message:
            print(f"  错误: {result.error_message}")
        
        if result.progress:
            print(f"  进度: {result.progress}%")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Veo 视频生成测试")
    parser.add_argument("--query", nargs="+", help="查询指定的 request_id")
    parser.add_argument("--submit", action="store_true", help="提交测试任务")
    
    args = parser.parse_args()
    
    if args.query:
        query_status(args.query)
    elif args.submit:
        request_ids = test_veo_models()
        if request_ids:
            print(f"\n\n提交成功的 request_ids: {request_ids}")
            print("\n等待 30 秒后查询状态...")
            time.sleep(30)
            query_status(request_ids)
    else:
        # 默认提交测试
        request_ids = test_veo_models()
        if request_ids:
            print(f"\n\n提交成功的 request_ids:")
            for rid in request_ids:
                print(f"  {rid}")
            print(f"\n使用以下命令查询状态:")
            print(f"  pdm run python scripts/test_veo.py --query {' '.join(request_ids)}")
