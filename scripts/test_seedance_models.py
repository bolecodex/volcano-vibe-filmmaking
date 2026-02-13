# -*- coding: utf-8 -*-
"""
测试 Seedance 所有模型的请求
"""

import requests
import json
import time

# API 配置
API_KEY = "sk-Fe3qOH3gEemPlUYkA84uxEAYVdMgtFYdicRjIQq1lRBc0Bti"
QUEUE_URL = "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks"
STATUS_URL = "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks"

# 测试图片 URL
TEST_IMAGE_URL = "https://storage.googleapis.com/falserverless/example_inputs/cat.jpg"

# Seedance 端点配置
ENDPOINTS = {
    "seedance-1.5-pro": {
        "t2v": "fal-ai/bytedance/seedance/v1.5/pro/text-to-video",
        "i2v": "fal-ai/bytedance/seedance/v1.5/pro/image-to-video",
    },
    "seedance-1.0-pro": {
        "t2v": "fal-ai/bytedance/seedance/v1/pro/text-to-video",
        "i2v": "fal-ai/bytedance/seedance/v1/pro/image-to-video",
    },
    "seedance-1.0-fast": {
        "t2v": "fal-ai/bytedance/seedance/v1/pro/fast/text-to-video",
        "i2v": "fal-ai/bytedance/seedance/v1/pro/fast/image-to-video",
    },
    "seedance-lite-r2v": {
        "r2v": "fal-ai/bytedance/seedance/v1/lite/reference-to-video",
    },
    "seedance-1.0-lite": {
        "t2v": "fal-ai/bytedance/seedance/v1/lite/text-to-video",
        "i2v": "fal-ai/bytedance/seedance/v1/lite/image-to-video",
    },
}


def get_headers():
    return {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }


def test_create_task(model_id: str, mode: str, endpoint: str) -> dict:
    """测试创建任务"""
    print(f"\n{'='*60}")
    print(f"测试模型: {model_id} | 模式: {mode}")
    print(f"端点: {endpoint}")
    print("-" * 60)
    
    # 构建基础输入参数
    input_params = {
        "prompt": "A cat slowly turning its head and looking around",
        "aspect_ratio": "16:9",
        "resolution": "720p",
        "duration": "5",
        "enable_safety_checker": True,
    }
    
    # 根据模式添加特定参数
    if mode == "i2v":
        input_params["image_url"] = TEST_IMAGE_URL
    elif mode == "r2v":
        input_params["reference_image_urls"] = [TEST_IMAGE_URL]
        input_params["aspect_ratio"] = "auto"
    
    # seedance-1.5-pro 支持音频
    if model_id == "seedance-1.5-pro":
        input_params["generate_audio"] = True
    
    payload = {
        "model": endpoint,
        "input": input_params,
    }
    
    print(f"请求体: {json.dumps(payload, indent=2, ensure_ascii=False)}")
    
    try:
        response = requests.post(
            QUEUE_URL,
            headers=get_headers(),
            json=payload,
            timeout=60,
        )
        
        result = {
            "model_id": model_id,
            "mode": mode,
            "endpoint": endpoint,
            "status_code": response.status_code,
            "success": response.status_code == 200,
        }
        
        if response.status_code == 200:
            data = response.json()
            result["task_id"] = data.get("id", "")
            result["task_status"] = data.get("status", "")
            print(f"✅ 创建成功!")
            print(f"   任务ID: {result['task_id']}")
            print(f"   状态: {result['task_status']}")
        else:
            result["error"] = response.text[:500]
            print(f"❌ 创建失败!")
            print(f"   状态码: {response.status_code}")
            print(f"   错误: {result['error']}")
        
        return result
        
    except Exception as e:
        print(f"❌ 请求异常: {str(e)}")
        return {
            "model_id": model_id,
            "mode": mode,
            "endpoint": endpoint,
            "success": False,
            "error": str(e),
        }


def test_query_task(task_id: str) -> dict:
    """测试查询任务状态"""
    print(f"\n查询任务状态: {task_id}")
    
    try:
        response = requests.get(
            f"{STATUS_URL}/{task_id}",
            headers=get_headers(),
            timeout=30,
        )
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ 查询成功!")
            print(f"   状态: {data.get('status', 'unknown')}")
            return {"success": True, "data": data}
        else:
            print(f"❌ 查询失败: {response.status_code}")
            return {"success": False, "error": response.text}
            
    except Exception as e:
        print(f"❌ 查询异常: {str(e)}")
        return {"success": False, "error": str(e)}


def main():
    print("=" * 60)
    print("Seedance 模型测试")
    print("=" * 60)
    
    results = []
    task_ids = []
    
    # 测试所有模型的所有模式
    for model_id, modes in ENDPOINTS.items():
        for mode, endpoint in modes.items():
            result = test_create_task(model_id, mode, endpoint)
            results.append(result)
            
            if result.get("success") and result.get("task_id"):
                task_ids.append(result["task_id"])
            
            # 避免请求过快
            time.sleep(0.5)
    
    # 打印测试结果汇总
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    
    success_count = 0
    fail_count = 0
    
    for r in results:
        status = "✅" if r.get("success") else "❌"
        print(f"{status} {r['model_id']} | {r['mode']} | {r['endpoint']}")
        if r.get("success"):
            success_count += 1
        else:
            fail_count += 1
            if r.get("error"):
                print(f"   错误: {r['error'][:100]}")
    
    print("-" * 60)
    print(f"成功: {success_count} | 失败: {fail_count} | 总计: {len(results)}")
    
    # 查询创建的任务状态
    if task_ids:
        print("\n" + "=" * 60)
        print("查询任务状态")
        print("=" * 60)
        
        for task_id in task_ids[:3]:  # 只查询前3个，避免太多请求
            test_query_task(task_id)
            time.sleep(0.3)
    
    return results


if __name__ == "__main__":
    main()
