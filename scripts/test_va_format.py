# -*- coding: utf-8 -*-
"""
测试 va.fal-ai 格式的端点
"""

import os
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.environ.get("TEST_API_KEY", "")
FAL_QUEUE_URL = "https://queue.fal.run"

# 老板发的格式
ENDPOINT_VA = "va.fal-ai/bytedance/seedance/v1/lite/text-to-video"
# 正常格式
ENDPOINT_NORMAL = "fal-ai/bytedance/seedance/v1/lite/text-to-video"


def test_endpoint(name, endpoint):
    """测试端点"""
    print(f"\n📤 测试 {name}...")
    print(f"   URL: {FAL_QUEUE_URL}/{endpoint}")
    
    headers = {
        "Authorization": f"Key {API_KEY}",
        "Content-Type": "application/json",
    }
    
    payload = {
        "prompt": "A cat sleeping on a cozy couch",
        "aspect_ratio": "16:9",
        "resolution": "480p",  # 用低分辨率快速测试
        "duration": "2",
    }
    
    try:
        response = requests.post(
            f"{FAL_QUEUE_URL}/{endpoint}",
            headers=headers,
            json=payload,
            timeout=30,
        )
        
        print(f"   状态码: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"   ✅ 成功! Request ID: {data.get('request_id')}")
            return True
        else:
            print(f"   ❌ 失败: {response.text[:200]}")
            return False
            
    except Exception as e:
        print(f"   ❌ 异常: {e}")
        return False


def main():
    print("🧪 测试端点格式\n")
    
    if not API_KEY:
        print("❌ 未设置 TEST_API_KEY")
        return
    
    # 测试老板发的格式
    test_endpoint("va.fal-ai (老板格式)", ENDPOINT_VA)
    
    # 测试正常格式
    test_endpoint("fal-ai (正常格式)", ENDPOINT_NORMAL)


if __name__ == "__main__":
    main()
