# -*- coding: utf-8 -*-
"""
批量测试 Sora2 Provider - 测试 5 条视频生成
"""

import os
import sys
import time
import requests
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, Any, List
from concurrent.futures import ThreadPoolExecutor, as_completed

# 添加项目路径
backend_path = Path(__file__).parent
sys.path.insert(0, str(backend_path))

from dotenv import load_dotenv
load_dotenv()


# ============ 配置 ============

API_URL = "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks"

# 5 个测试提示词
TEST_PROMPTS = [
    {
        "prompt": "一只可爱的橘猫在阳光下打盹，毛茸茸的尾巴轻轻摇摆",
        "model": "sora2-portrait",
        "width": 720,
        "height": 1280,
    },
    {
        "prompt": "雨后的城市街道，霓虹灯倒映在湿润的地面上，行人撑着伞匆匆走过",
        "model": "sora2-landscape",
        "width": 1280,
        "height": 720,
    },
    {
        "prompt": "一杯热咖啡冒着蒸汽，阳光从窗户照进来，形成温暖的光影",
        "model": "sora2-portrait",
        "width": 720,
        "height": 1280,
    },
    {
        "prompt": "海边日落，金色的阳光洒在波光粼粼的海面上，海鸥在天空中飞翔",
        "model": "sora2-landscape",
        "width": 1280,
        "height": 720,
    },
    {
        "prompt": "樱花盛开的公园小路，花瓣随风飘落，一个女孩穿着和服慢慢走过",
        "model": "sora2-portrait",
        "width": 720,
        "height": 1280,
    },
]


def get_api_key():
    """获取 API Key"""
    for key_name in ["SORA2_API_KEY", "IMAGE_GEN_API_KEY", "FAL_API_KEY"]:
        api_key = os.environ.get(key_name, "")
        if api_key:
            print(f"✅ 使用 {key_name}: {api_key[:15]}...")
            return api_key
    return None


def submit_task(api_key: str, prompt_config: dict, task_num: int) -> dict:
    """提交视频生成任务"""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": prompt_config["model"],
        "prompt": prompt_config["prompt"],
        "duration": 5,
        "width": prompt_config["width"],
        "height": prompt_config["height"],
    }
    
    print(f"\n📤 [{task_num}] 提交任务...")
    print(f"   模型: {prompt_config['model']}")
    print(f"   提示词: {prompt_config['prompt'][:30]}...")
    
    try:
        response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
        response.raise_for_status()
        data = response.json()
        
        task_id = data.get("task_id") or data.get("id", "")
        if task_id:
            print(f"   ✅ Task ID: {task_id}")
            return {
                "task_num": task_num,
                "task_id": task_id,
                "prompt": prompt_config["prompt"],
                "status": "submitted"
            }
        else:
            print(f"   ❌ 未获取到 task_id，响应: {data}")
            return {
                "task_num": task_num,
                "task_id": None,
                "prompt": prompt_config["prompt"],
                "status": "failed",
                "error": "未获取到 task_id"
            }
            
    except requests.exceptions.HTTPError as e:
        error_detail = ""
        try:
            error_detail = e.response.json()
        except:
            error_detail = e.response.text[:500] if e.response else ""
        print(f"   ❌ HTTP 错误: {e.response.status_code} - {error_detail}")
        return {
            "task_num": task_num,
            "task_id": None,
            "prompt": prompt_config["prompt"],
            "status": "failed",
            "error": f"HTTP {e.response.status_code}: {error_detail}"
        }
    except Exception as e:
        print(f"   ❌ 请求失败: {e}")
        return {
            "task_num": task_num,
            "task_id": None,
            "prompt": prompt_config["prompt"],
            "status": "failed",
            "error": str(e)
        }


def query_task_status(api_key: str, task: dict) -> dict:
    """查询任务状态"""
    if not task.get("task_id"):
        return task
    
    headers = {"Authorization": f"Bearer {api_key}"}
    status_url = f"{API_URL}/{task['task_id']}"
    
    try:
        response = requests.get(status_url, headers=headers, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        status = data.get("status", "").lower()
        progress = data.get("progress", 0)
        
        task["status"] = status
        task["progress"] = progress
        
        if status == "completed":
            # 从 API 响应中获取真实的视频 URL
            task["video_url"] = data.get("video_url", "")
        elif status == "failed":
            error_info = data.get("error", {})
            task["error"] = error_info.get("message", "未知错误") if isinstance(error_info, dict) else str(error_info)
            
    except Exception as e:
        task["query_error"] = str(e)
    
    return task


def poll_all_tasks(api_key: str, tasks: List[dict], max_wait: int = 300):
    """轮询所有任务状态"""
    print("\n" + "=" * 60)
    print("⏳ 开始轮询任务状态...")
    print("=" * 60)
    
    start_time = time.time()
    pending_tasks = [t for t in tasks if t.get("task_id")]
    
    while pending_tasks and (time.time() - start_time) < max_wait:
        elapsed = int(time.time() - start_time)
        print(f"\n⏱️  已等待: {elapsed}秒 | 待完成: {len(pending_tasks)}个任务")
        
        still_pending = []
        for task in pending_tasks:
            task = query_task_status(api_key, task)
            status = task.get("status", "unknown")
            progress = task.get("progress", 0)
            
            if status == "completed":
                print(f"   ✅ [{task['task_num']}] 已完成!")
            elif status == "failed":
                print(f"   ❌ [{task['task_num']}] 失败: {task.get('error', '未知')}")
            else:
                print(f"   🔄 [{task['task_num']}] {status} ({progress}%)")
                still_pending.append(task)
        
        pending_tasks = still_pending
        
        if pending_tasks:
            time.sleep(10)  # 每10秒查询一次
    
    if pending_tasks:
        print(f"\n⏰ 超时，仍有 {len(pending_tasks)} 个任务未完成")


def print_summary(tasks: List[dict]):
    """打印结果汇总"""
    print("\n" + "=" * 60)
    print("📊 测试结果汇总")
    print("=" * 60)
    
    completed = []
    failed = []
    pending = []
    
    for task in tasks:
        status = task.get("status", "unknown")
        if status == "completed":
            completed.append(task)
        elif status == "failed":
            failed.append(task)
        else:
            pending.append(task)
    
    print(f"\n✅ 成功: {len(completed)} 个")
    for t in completed:
        print(f"   [{t['task_num']}] {t['prompt'][:30]}...")
        print(f"       📹 {t.get('video_url', 'N/A')}")
    
    print(f"\n❌ 失败: {len(failed)} 个")
    for t in failed:
        print(f"   [{t['task_num']}] {t['prompt'][:30]}...")
        print(f"       原因: {t.get('error', '未知')}")
    
    print(f"\n⏳ 进行中: {len(pending)} 个")
    for t in pending:
        print(f"   [{t['task_num']}] {t['prompt'][:30]}... ({t.get('status', 'unknown')})")
    
    print("\n" + "=" * 60)


def main():
    print("=" * 60)
    print("🎬 Sora2 批量测试 - 5 条视频生成")
    print("=" * 60)
    
    # 获取 API Key
    api_key = get_api_key()
    if not api_key:
        print("❌ 未设置 API Key 环境变量")
        print("   请设置 SORA2_API_KEY, IMAGE_GEN_API_KEY 或 FAL_API_KEY")
        return
    
    print(f"\n📍 API URL: {API_URL}")
    print(f"📝 测试数量: {len(TEST_PROMPTS)} 条")
    
    # 提交所有任务
    print("\n" + "=" * 60)
    print("📤 提交任务...")
    print("=" * 60)
    
    tasks = []
    for i, prompt_config in enumerate(TEST_PROMPTS, 1):
        task = submit_task(api_key, prompt_config, i)
        tasks.append(task)
        time.sleep(1)  # 间隔1秒，避免请求过快
    
    # 轮询状态
    poll_all_tasks(api_key, tasks, max_wait=600)  # 最多等待10分钟
    
    # 打印汇总
    print_summary(tasks)


if __name__ == "__main__":
    main()
