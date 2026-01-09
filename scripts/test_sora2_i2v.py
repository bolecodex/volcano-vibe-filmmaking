# -*- coding: utf-8 -*-
"""
测试 Sora2 图生视频 API
"""
import os
import sys
import requests

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.config.api_config import get_api_key, get_videos_url

def test_sora2_i2v():
    """测试 Sora2 图生视频"""
    api_key = get_api_key()
    api_url = get_videos_url()
    
    print(f"API URL: {api_url}")
    print(f"API Key: {api_key[:10]}...{api_key[-4:]}" if api_key else "未设置")
    
    # 测试图片路径
    test_image_path = "/Users/x013/Desktop/project/novel_split/test-img/64f1f6ffa3116784b6e8ae2fd1356e4f.jpg"
    
    if not os.path.exists(test_image_path):
        print(f"Error: 测试图片不存在: {test_image_path}")
        return
    
    print(f"\n测试图片: {test_image_path}")
    print(f"文件大小: {os.path.getsize(test_image_path)} bytes")
    
    # 准备请求
    headers = {"Authorization": f"Bearer {api_key}"}
    
    # 读取图片文件
    with open(test_image_path, "rb") as f:
        img_data = f.read()
    
    # 构建 multipart/form-data
    files = {
        "model": (None, "sora2-portrait"),
        "prompt": (None, "制作成动画"),
        "input_reference": ("image.jpg", img_data, "image/jpeg"),
    }
    
    print(f"\n发送请求...")
    print(f"model: sora2-portrait")
    print(f"prompt: 制作成动画")
    print(f"input_reference: image.jpg ({len(img_data)} bytes)")
    
    try:
        response = requests.post(
            api_url,
            headers=headers,
            files=files,
            timeout=300,
        )
        
        print(f"\n响应状态码: {response.status_code}")
        print(f"响应头: {dict(response.headers)}")
        print(f"响应内容: {response.text}")
        
        if response.status_code == 200:
            data = response.json()
            task_id = data.get("id")
            print(f"\n✅ 成功! 任务 ID: {task_id}")
            return task_id
        else:
            print(f"\n❌ 失败!")
            
    except Exception as e:
        print(f"\n❌ 请求异常: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_sora2_i2v()
