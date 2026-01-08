# -*- coding: utf-8 -*-
"""
测试 Seedance Lite Reference-to-Video
"""

import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

# 配置
API_KEY = os.environ.get("TEST_API_KEY", "")
FAL_QUEUE_URL = "https://queue.fal.run"
ENDPOINT = "fal-ai/bytedance/seedance/v1/lite/reference-to-video"
STATUS_BASE = "fal-ai/bytedance/requests"


def submit_task():
    """提交视频生成任务"""
    headers = {
        "Authorization": f"Key {API_KEY}",
        "Content-Type": "application/json",
    }
    
    payload = {
        "prompt": "The girl catches the puppy and hugs it.",
        "reference_image_urls": [
            "https://storage.googleapis.com/falserverless/example_inputs/seedance_reference.jpeg",
            "https://storage.googleapis.com/falserverless/example_inputs/seedance_reference_2.jpeg"
        ],
        "aspect_ratio": "auto",
        "resolution": "720p",
        "duration": "5",
        "enable_safety_checker": True,
    }
    
    print("📤 提交任务...")
    print(f"   Prompt: {payload['prompt']}")
    print(f"   Reference Images: {len(payload['reference_image_urls'])} 张")
    for i, url in enumerate(payload['reference_image_urls'], 1):
        print(f"     [{i}] {url}")
    
    response = requests.post(
        f"{FAL_QUEUE_URL}/{ENDPOINT}",
        headers=headers,
        json=payload,
        timeout=60,
    )
    response.raise_for_status()
    data = response.json()
    
    request_id = data.get("request_id")
    print(f"✅ 提交成功! Request ID: {request_id}")
    return request_id


def query_status(request_id):
    """查询任务状态"""
    headers = {"Authorization": f"Key {API_KEY}"}
    
    status_url = f"{FAL_QUEUE_URL}/{STATUS_BASE}/{request_id}/status"
    result_url = f"{FAL_QUEUE_URL}/{STATUS_BASE}/{request_id}"
    
    response = requests.get(status_url, headers=headers, timeout=30)
    response.raise_for_status()
    data = response.json()
    
    status = data.get("status")
    print(f"📊 状态: {status}")
    
    if status == "COMPLETED":
        result_response = requests.get(result_url, headers=headers, timeout=60)
        result_response.raise_for_status()
        result_data = result_response.json()
        
        video = result_data.get("video", {})
        video_url = video.get("url", "") if isinstance(video, dict) else str(video)
        seed = result_data.get("seed", "N/A")
        
        if video_url:
            print(f"🎥 视频 URL: {video_url}")
            print(f"🌱 Seed: {seed}")
        return "COMPLETED", video_url
    
    elif status == "FAILED":
        print(f"❌ 失败: {data.get('logs', [])}")
        return "FAILED", None
    
    else:
        queue_pos = data.get("queue_position", "N/A")
        print(f"⏳ 处理中... 队列位置: {queue_pos}")
        return status, None


def main():
    print("\n🚀 Seedance Lite Reference-to-Video 测试\n")
    
    if not API_KEY:
        print("❌ 未设置 TEST_API_KEY")
        return
    
    print(f"✅ API Key: {API_KEY[:8]}...\n")
    
    # 提交
    request_id = submit_task()
    
    # 轮询状态
    print("\n⏳ 等待生成完成...\n")
    for i in range(60):
        time.sleep(5)
        status, url = query_status(request_id)
        
        if status == "COMPLETED":
            print("\n✨ 完成!")
            break
        elif status == "FAILED":
            print("\n💥 失败!")
            break
    else:
        print("\n⏰ 超时")


if __name__ == "__main__":
    main()
