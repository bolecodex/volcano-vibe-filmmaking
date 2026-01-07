#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试视频生成工具 - Seedance 1.5 Pro

测试 FAL.ai 字节跳动 Seedance 1.5 Pro 文生视频 API
"""

import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.video_agent.video_tools import (
    submit_text_to_video,
    get_request_status,
    get_request_result,
    poll_until_complete,
    generate_video_from_text,
    get_available_video_models,
)


def test_list_models():
    """测试获取可用模型列表"""
    print("=" * 60)
    print("📋 测试获取可用模型列表")
    print("=" * 60)
    
    models = get_available_video_models()
    for m in models:
        print(f"\n  模型ID: {m['id']}")
        print(f"  名称: {m['name_cn']} ({m['name']})")
        print(f"  提供商: {m['provider']}")
        print(f"  最高分辨率: {m['max_resolution']}")
        print(f"  最长时长: {m['max_duration']}秒")
        print(f"  支持音频: {m['supports_audio']}")
        print(f"  端点: {m['endpoint']}")
    
    print("\n" + "=" * 60)
    return models


def test_submit_request():
    """测试提交视频生成请求（异步模式）"""
    print("=" * 60)
    print("🚀 测试提交视频生成请求（异步模式）")
    print("=" * 60)
    
    prompt = (
        "A beautiful sunset over the ocean, "
        "waves gently rolling on the beach, "
        "golden light reflecting on the water, "
        "peaceful and serene atmosphere"
    )
    
    print(f"\n📝 Prompt: {prompt}")
    print("\n⏳ 正在提交请求...")
    
    result = submit_text_to_video(
        prompt=prompt,
        aspect_ratio="16:9",
        resolution="720p",
        duration="5",
        generate_audio=True,
    )
    
    print("\n📊 提交结果:")
    print(f"  - 成功: {result.get('success')}")
    
    if result.get('success'):
        print(f"  - 请求ID: {result.get('request_id')}")
        print(f"  - 状态URL: {result.get('status_url')}")
        print(f"  - 结果URL: {result.get('response_url')}")
    else:
        print(f"  - 错误: {result.get('error')}")
    
    print("\n" + "=" * 60)
    return result


def test_generate_video_sync():
    """测试同步生成视频（提交 + 轮询等待）"""
    print("=" * 60)
    print("🎬 测试 Seedance 1.5 Pro 文生视频（同步模式）")
    print("=" * 60)
    
    prompt = (
        "A beautiful sunset over the ocean, "
        "waves gently rolling on the beach, "
        "golden light reflecting on the water, "
        "peaceful and serene atmosphere"
    )
    
    print(f"\n📝 Prompt: {prompt}")
    print("\n⏳ 正在生成视频，请稍候（可能需要 1-3 分钟）...")
    
    result = generate_video_from_text(
        prompt=prompt,
        aspect_ratio="16:9",
        resolution="720p",
        duration="5",
        generate_audio=True,
        sync_mode=True,
        max_wait_time=900,  # 最多等待15分钟
    )
    
    print("\n📊 生成结果:")
    print(f"  - 成功: {result.get('success')}")
    
    if result.get('success'):
        print(f"  - 视频URL: {result.get('video_url')}")
        print(f"  - 请求ID: {result.get('request_id')}")
        if result.get('local_file'):
            print(f"  - 本地文件: {result.get('local_file')}")
    else:
        print(f"  - 错误: {result.get('error')}")
    
    print("\n" + "=" * 60)
    return result


def test_check_status(request_id: str):
    """测试检查请求状态"""
    print("=" * 60)
    print(f"🔍 测试检查请求状态: {request_id}")
    print("=" * 60)
    
    result = get_request_status(request_id)
    
    print("\n📊 状态结果:")
    print(f"  - 成功: {result.get('success')}")
    
    if result.get('success'):
        print(f"  - 请求ID: {result.get('request_id')}")
        print(f"  - 状态: {result.get('status')}")
        print(f"  - 队列位置: {result.get('queue_position')}")
        if result.get('logs'):
            print(f"  - 日志: {result.get('logs')[-1]}")
    else:
        print(f"  - 错误: {result.get('error')}")
    
    print("\n" + "=" * 60)
    return result


def test_get_result(request_id: str):
    """测试获取请求结果"""
    print("=" * 60)
    print(f"📥 测试获取请求结果: {request_id}")
    print("=" * 60)
    
    result = get_request_result(request_id)
    
    print("\n📊 结果:")
    print(f"  - 成功: {result.get('success')}")
    
    if result.get('success'):
        print(f"  - 视频URL: {result.get('video_url')}")
        print(f"  - 请求ID: {result.get('request_id')}")
    else:
        print(f"  - 错误: {result.get('error')}")
    
    print("\n" + "=" * 60)
    return result


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="测试视频生成工具")
    parser.add_argument("--mode", choices=["list", "submit", "sync", "status", "result"], 
                        default="sync", help="测试模式")
    parser.add_argument("--request-id", help="请求ID（用于 status/result 模式）")
    
    args = parser.parse_args()
    
    if args.mode == "list":
        test_list_models()
    elif args.mode == "submit":
        test_submit_request()
    elif args.mode == "sync":
        test_generate_video_sync()
    elif args.mode == "status":
        if not args.request_id:
            print("❌ 错误: status 模式需要 --request-id 参数")
            sys.exit(1)
        test_check_status(args.request_id)
    elif args.mode == "result":
        if not args.request_id:
            print("❌ 错误: result 模式需要 --request-id 参数")
            sys.exit(1)
        test_get_result(args.request_id)
