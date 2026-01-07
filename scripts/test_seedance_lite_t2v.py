# -*- coding: utf-8 -*-
"""
Seedance 1.0 Lite 文生视频 API 测试脚本

使用 ByteDance Seedance 1.0 Lite 模型，快速高效地根据文本提示生成高质量视频。
支持多种宽高比、分辨率和时长。
"""

import os
# 禁用 LangSmith 追踪（必须在导入 langchain 之前设置）
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["LANGSMITH_TRACING"] = "false"
import json
from pathlib import Path
from dotenv import load_dotenv

# 加载项目根目录的 .env 文件
project_root = Path(__file__).parent.parent.parent
load_dotenv(project_root / ".env")

from tools import seedance_lite_text_to_video, seedance_query_task, seedance_wait_for_task


def test_lite_text_to_video(auto_wait: bool = False):
    """
    测试 Seedance 1.0 Lite 文生视频
    
    Args:
        auto_wait: 如果为 True，自动等待视频生成完成（用于 agent 自动化运行）
    """
    
    print("=" * 60)
    print("🎬 测试 Seedance 1.0 Lite 文生视频 API")
    print("=" * 60)
    
    # 检查 API 密钥
    fal_key = os.environ.get("TEST_API_KEY") or os.environ.get("FAL_KEY") or os.environ.get("TEST_FAL_KEY")
    if not fal_key:
        print("❌ 错误: 未设置 API 密钥环境变量")
        print("   请在 .env 文件中设置: TEST_API_KEY=your_api_key")
        return {"success": False, "error": "未设置 API 密钥"}
    
    print(f"✅ FAL_KEY 已设置 (前8位: {fal_key[:8]}...)")
    
    # 测试参数 (使用 fal.ai 官方示例)
    prompt = "A little dog is running in the sunshine. The camera follows the dog as it plays in a garden."
    
    # 可配置的参数
    aspect_ratio = "16:9"  # 可选: "16:9"(横屏), "9:16"(竖屏), "1:1"(正方形)
    resolution = "720p"     # 可选: "480p", "720p", "1080p"
    duration = "5"          # 可选: "5"(5秒), "10"(10秒)
    
    print(f"\n📝 提示词: {prompt}")
    print(f"📐 宽高比: {aspect_ratio}")
    print(f"📺 分辨率: {resolution}")
    print(f"⏱️ 时长: {duration}秒")
    
    # 1. 提交请求
    print("\n⏳ 正在提交请求...")
    result = seedance_lite_text_to_video.invoke({
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "resolution": resolution,
        "duration": duration,
    })
    
    result_data = json.loads(result)
    print(f"\n📤 请求结果:")
    print(json.dumps(result_data, ensure_ascii=False, indent=2))
    
    if not result_data.get("success"):
        print(f"\n❌ 请求失败: {result_data.get('error')}")
        return {"success": False, "error": result_data.get("error")}
    
    request_id = result_data.get("request_id")
    print(f"\n✅ 请求成功! Request ID: {request_id}")
    
    # 2. 查询状态
    print("\n⏳ 查询任务状态...")
    status_result = seedance_query_task.invoke({"request_id": request_id})
    status_data = json.loads(status_result)
    print(json.dumps(status_data, ensure_ascii=False, indent=2))
    
    # 3. 决定是否等待完成
    if auto_wait:
        # 自动模式：直接等待
        should_wait = True
        print("\n🤖 自动模式: 等待视频生成完成...")
    else:
        # 交互模式：询问用户
        wait_input = input("\n🤔 是否等待视频生成完成? (y/n, 默认 n): ").strip().lower()
        should_wait = (wait_input == 'y')
    
    if should_wait:
        print("\n⏳ 等待视频生成完成 (最长等待 10 分钟)...")
        print("   提示: Lite 模型生成速度较快，通常需要 1-3 分钟\n")
        
        final_result = seedance_wait_for_task.invoke({
            "request_id": request_id, 
            "timeout": 600, 
            "poll_interval": 10
        })
        final_data = json.loads(final_result)
        
        print("\n📥 最终结果:")
        print(json.dumps(final_data, ensure_ascii=False, indent=2))
        
        if final_data.get("success"):
            video_url = final_data.get("video_url")
            print(f"\n🎉 视频生成成功!")
            print(f"🔗 视频链接: {video_url}")
            return {"success": True, "video_url": video_url, "data": final_data}
        else:
            print(f"\n❌ 视频生成失败: {final_data.get('error')}")
            return {"success": False, "error": final_data.get("error")}
    else:
        print(f"\n💡 稍后可使用以下命令查询结果:")
        print(f'   seedance_query_task("{request_id}")')
        print(f'   seedance_wait_for_task("{request_id}")')
        return {"success": True, "request_id": request_id, "status": "submitted"}


if __name__ == "__main__":
    import sys
    
    # 解析命令行参数
    auto_mode = "--auto" in sys.argv or "-a" in sys.argv
    
    test_lite_text_to_video(auto_wait=auto_mode)
