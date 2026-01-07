# -*- coding: utf-8 -*-
"""
🎬 图生视频测试脚本

测试使用 ByteDance Seedance 1.5 Pro 的图生视频功能
"""

import os
import sys

# 添加项目根目录到 Python 路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)
sys.path.insert(0, os.path.join(project_root, "backend"))

from video_agent.video_tools import (
    generate_video_from_image,
    submit_image_to_video,
    get_request_status,
    get_request_result,
)

# 测试用的公开图片 URL（一个静态的风景图）
TEST_IMAGE_URL = "https://images.unsplash.com/photo-1506905925346-21bda4d32df4?w=1280"

# 测试提示词 - 描述希望图片如何运动
TEST_PROMPT = "The camera slowly pans across the majestic mountain landscape, clouds gently drifting by, creating a serene and cinematic atmosphere. Soft wind rustles through the scene."


def test_submit_only():
    """仅测试提交请求（不等待结果）"""
    print("=" * 60)
    print("🚀 测试图生视频 - 仅提交请求")
    print("=" * 60)
    
    print(f"\n📷 图片 URL: {TEST_IMAGE_URL[:50]}...")
    print(f"📝 提示词: {TEST_PROMPT[:50]}...")
    
    result = submit_image_to_video(
        image_url=TEST_IMAGE_URL,
        prompt=TEST_PROMPT,
        aspect_ratio="16:9",
        resolution="720p",
        duration="5",
        generate_audio=False,  # 暂时不生成音频
    )
    
    print("\n📋 提交结果:")
    for key, value in result.items():
        print(f"  {key}: {value}")
    
    if result.get("success"):
        print("\n✅ 请求提交成功！")
        print(f"📌 Request ID: {result.get('request_id')}")
        print("\n💡 你可以使用以下命令检查状态:")
        print(f"   python -c \"from video_tools import get_request_status; print(get_request_status('{result.get('request_id')}'))\"")
    else:
        print("\n❌ 请求提交失败!")
    
    return result


def test_full_process():
    """完整测试：提交 + 等待 + 获取结果"""
    print("=" * 60)
    print("🎬 测试图生视频 - 完整流程")
    print("=" * 60)
    
    print(f"\n📷 图片 URL: {TEST_IMAGE_URL}")
    print(f"📝 提示词: {TEST_PROMPT}")
    print("\n⏳ 开始生成视频（这可能需要 2-5 分钟）...")
    
    result = generate_video_from_image(
        image_url=TEST_IMAGE_URL,
        prompt=TEST_PROMPT,
        aspect_ratio="16:9",
        resolution="720p",
        duration="5",
        generate_audio=False,  # 暂时不生成音频，加快速度
        save_to_path="./test_videos",  # 保存到本地
        sync_mode=True,
        max_wait_time=600,  # 最长等待 10 分钟
    )
    
    print("\n📋 生成结果:")
    for key, value in result.items():
        if key == "video":
            print(f"  {key}: {{... video details ...}}")
        elif key == "raw_response":
            print(f"  {key}: {{... raw response ...}}")
        else:
            print(f"  {key}: {value}")
    
    if result.get("success"):
        print("\n✅ 视频生成成功！")
        print(f"🎥 视频 URL: {result.get('video_url')}")
        if result.get("local_file"):
            print(f"💾 本地文件: {result.get('local_file')}")
    else:
        print("\n❌ 视频生成失败!")
        print(f"错误: {result.get('error')}")
    
    return result


def check_status(request_id: str):
    """检查特定请求的状态"""
    print(f"\n🔍 检查请求状态: {request_id}")
    
    status = get_request_status(request_id)
    print(f"📊 状态: {status}")
    
    if status.get("status") == "COMPLETED":
        print("\n📥 获取结果...")
        result = get_request_result(request_id)
        print(f"🎥 视频 URL: {result.get('video_url')}")
    
    return status


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="图生视频测试脚本")
    parser.add_argument(
        "--mode", 
        choices=["submit", "full", "status"],
        default="submit",
        help="测试模式: submit(仅提交), full(完整流程), status(检查状态)"
    )
    parser.add_argument(
        "--request-id",
        help="请求ID（用于 status 模式）"
    )
    parser.add_argument(
        "--image-url",
        help="自定义图片URL"
    )
    parser.add_argument(
        "--prompt",
        help="自定义提示词"
    )
    
    args = parser.parse_args()
    
    # 更新测试参数
    if args.image_url:
        TEST_IMAGE_URL = args.image_url
    if args.prompt:
        TEST_PROMPT = args.prompt
    
    if args.mode == "submit":
        test_submit_only()
    elif args.mode == "full":
        test_full_process()
    elif args.mode == "status":
        if not args.request_id:
            print("❌ status 模式需要提供 --request-id 参数")
            sys.exit(1)
        check_status(args.request_id)
