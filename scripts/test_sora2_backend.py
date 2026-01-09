# -*- coding: utf-8 -*-
"""
测试 Sora2 后端集成 (通过 API)
验证 orientation 参数是否正确传递
"""
import requests
import time
import json
import os

API_BASE = "http://localhost:8000/api"
TEST_IMG = "/Users/x013/Desktop/project/novel_split/test-img/64f1f6ffa3116784b6e8ae2fd1356e4f.jpg"

def test_generate():
    url = f"{API_BASE}/media/generate"
    
    payload = {
        "prompt": "Test landscape video generation, scenic view, wide angle",
        "model": "sora2",
        "mode": "i2v",
        "input_image": TEST_IMG,
        "sync": False,
        "extra_params": {
            "orientation": "landscape",  # 关键参数：横屏
            "quality": "sd",
            "duration": "10"
        }
    }
    
    print(f"提交生成任务...")
    print(f"Payload: {json.dumps(payload, indent=2)}")
    
    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
        result = response.json()
        
        task_id = result.get("task_id")
        print(f"\n✅ 任务提交成功! Task ID: {task_id}")
        return task_id
        
    except Exception as e:
        print(f"\n❌ 提交失败: {e}")
        if 'response' in locals():
            print(f"Response: {response.text}")
        return None

def monitor_task(task_id):
    url = f"{API_BASE}/tasks/{task_id}"
    
    print(f"\n开始监控任务 {task_id}...")
    
    while True:
        try:
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                data = response.json()
                task = data.get("task", {})
                status = task.get("status")
                
                # 解析 output_result 看看有没有 request_id
                output_result = task.get("output_result")
                request_id = None
                if output_result:
                    if isinstance(output_result, str):
                        try:
                            output_result = json.loads(output_result)
                        except:
                            pass
                    if isinstance(output_result, dict):
                        request_id = output_result.get("request_id")
                
                print(f"Status: {status}, Request ID: {request_id}")
                
                if status in ["completed", "generated", "success"]:
                    print("\n✅ 任务完成!")
                    print(f"Result: {output_result}")
                    break
                elif status in ["failed", "error"]:
                    print("\n❌ 任务失败!")
                    print(f"Error: {task.get('error_message')}")
                    break
                
            time.sleep(5)
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"查询出错: {e}")
            time.sleep(5)

if __name__ == "__main__":
    if not os.path.exists(TEST_IMG):
        print(f"Error: 图片不存在 {TEST_IMG}")
        exit(1)
        
    task_id = test_generate()
    if task_id:
        monitor_task(task_id)
