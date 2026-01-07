# -*- coding: utf-8 -*-
"""
测试 Seedance 1.0 Pro Fast 文生视频功能
"""

import sys
import os
import json

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.video_agent.video_tools import (
    submit_fast_text_to_video,
    get_request_status,
    get_request_result,
    poll_until_complete,
)


def test_fast_text_to_video():
    """测试快速文生视频"""
    
    # 测试提示词
    prompt = "Inside a quiet dojo, a martial artist moves with precision and grace. The performance highlights the beauty and discipline inherent in the ancient practice. Each form unfolds clearly, a testament to dedication and skill."
    
    print("=" * 60)
    print("🎬 测试 Seedance 1.0 Pro Fast 快速文生视频")
    print("=" * 60)
    print(f"\n📝 提示词: {prompt[:80]}...")
    print()
    
    # 1. 提交请求
    print("📤 正在提交请求...")
    result = submit_fast_text_to_video(
        prompt=prompt,
        aspect_ratio="16:9",
        resolution="720p",
        duration="5",
    )
    
    if not result.get("success"):
        print(f"❌ 提交失败: {result.get('error')}")
        return
    
    request_id = result.get("request_id")
    print(f"✅ 提交成功!")
    print(f"   Request ID: {request_id}")
    print(f"   Status URL: {result.get('status_url')}")
    print()
    
    # 2. 轮询等待结果
    print("⏳ 等待视频生成完成...")
    print("   (Fast 模型通常需要 1-3 分钟)")
    print()
    
    def on_progress(status, logs):
        if logs:
            last_log = logs[-1] if isinstance(logs[-1], str) else logs[-1].get("message", "")
            print(f"   📊 {status}: {last_log}")
        else:
            print(f"   📊 状态: {status}")
    
    final_result = poll_until_complete(
        request_id=request_id,
        max_wait_time=300,  # 最长等待5分钟
        poll_interval=5,    # 每5秒轮询
        on_progress=on_progress,
    )
    
    print()
    
    if not final_result.get("success"):
        print(f"❌ 生成失败: {final_result.get('error')}")
        return
    
    video_url = final_result.get("video_url")
    print("=" * 60)
    print("✅ 视频生成成功!")
    print("=" * 60)
    print(f"\n🎥 视频 URL: {video_url}")
    print()
    
    # 打印完整结果
    print("📋 完整响应:")
    print(json.dumps(final_result, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    test_fast_text_to_video()
