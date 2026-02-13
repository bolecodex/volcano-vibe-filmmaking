# -*- coding: utf-8 -*-
"""
测试 Sora2 Provider (st-ai 网关)
"""

import os
import sys
import time
import uuid
import requests
from pathlib import Path
from enum import Enum
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

# 添加项目路径
backend_path = Path(__file__).parent
sys.path.insert(0, str(backend_path))

from dotenv import load_dotenv
load_dotenv()


# ============ 内联必要的类定义 ============

class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    GENERATED = "generated"
    FAILED = "failed"


class MediaType(str, Enum):
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"


@dataclass
class MediaGenerationRequest:
    prompt: str
    model: str = ""
    duration: str = ""
    input_image: str = ""
    aspect_ratio: str = ""
    resolution: str = ""
    generate_audio: bool = False
    extra_params: Dict[str, Any] = field(default_factory=dict)


# ============ 测试函数 ============

def test_sora2_t2v():
    """测试文生视频"""
    
    # 配置
    API_URL = "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks"
    
    # 尝试多个可能的 API Key 环境变量
    api_key = None
    for key_name in ["SORA2_API_KEY", "IMAGE_GEN_API_KEY", "FAL_API_KEY"]:
        api_key = os.environ.get(key_name, "")
        if api_key:
            print(f"✅ 使用 {key_name}: {api_key[:15]}...")
            break
    
    if not api_key:
        print("❌ 未设置 API Key 环境变量")
        print("   请设置 SORA2_API_KEY, IMAGE_GEN_API_KEY 或 FAL_API_KEY")
        return
    
    print(f"📍 API URL: {API_URL}")
    print()
    
    # 模型配置
    models = [
        {"model_id": "sora2-portrait", "model_name": "Sora2 竖屏", "aspect_ratio": "9:16"},
        {"model_id": "sora2-landscape", "model_name": "Sora2 横屏", "aspect_ratio": "16:9"},
    ]
    
    print("📋 可用模型:")
    for model in models:
        print(f"   - {model['model_id']}: {model['model_name']} ({model['aspect_ratio']})")
    print()
    
    # 选择模型
    model_id = "sora2-portrait"
    prompt = "一只可爱的橘猫在阳光下打盹，毛茸茸的尾巴轻轻摇摆"
    
    print(f"🎬 提交视频生成任务...")
    print(f"   模型: {model_id}")
    print(f"   提示词: {prompt}")
    print()
    
    # 构建请求
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": model_id,
        "prompt": prompt,
        "duration": 5,
        "width": 720,
        "height": 1280,
    }
    
    try:
        response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
        response.raise_for_status()
        data = response.json()
        
        task_id = data.get("task_id") or data.get("id", "")
        if not task_id:
            print(f"❌ 未获取到 task_id，响应: {data}")
            return
        
        print(f"✅ 任务已提交")
        print(f"   Task ID: {task_id}")
        print()
        
    except requests.exceptions.HTTPError as e:
        error_detail = ""
        try:
            error_detail = e.response.json()
        except:
            error_detail = e.response.text[:500] if e.response else ""
        print(f"❌ HTTP 错误: {e.response.status_code}")
        print(f"   详情: {error_detail}")
        return
    except Exception as e:
        print(f"❌ 请求失败: {e}")
        return
    
    # 轮询状态
    print("⏳ 等待生成完成...")
    max_wait = 300  # 最多等待5分钟
    start_time = time.time()
    
    while True:
        elapsed = time.time() - start_time
        if elapsed > max_wait:
            print(f"\n⏰ 超时，已等待 {max_wait} 秒")
            break
        
        try:
            status_url = f"{API_URL}/{task_id}"
            response = requests.get(status_url, headers={"Authorization": f"Bearer {api_key}"}, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            status = data.get("status", "").lower()
            progress = data.get("progress", 0)
            
            if status == "completed":
                print(f"\n✅ 生成完成!")
                content_url = f"{API_URL}/{task_id}/content"
                print(f"   📹 视频URL: {content_url}")
                break
            elif status == "failed":
                error_info = data.get("error", {})
                error_msg = error_info.get("message", "未知错误") if isinstance(error_info, dict) else str(error_info)
                print(f"\n❌ 生成失败: {error_msg}")
                break
            else:
                print(f"\r   状态: {status}, 进度: {progress}%, 已等待: {int(elapsed)}秒", end="", flush=True)
            
        except Exception as e:
            print(f"\n⚠️ 查询状态失败: {e}")
        
        time.sleep(5)


if __name__ == "__main__":
    print("=" * 50)
    print("Sora2 Provider 测试 (st-ai 网关)")
    print("=" * 50)
    print()
    test_sora2_t2v()
