# -*- coding: utf-8 -*-
"""
🎬 测试 Seedance Video Agent

测试 "先图后视频" 工作流

运行方式:
    python -m agents.seedance_video_agent.test_deep_agent
    python -m agents.seedance_video_agent.test_deep_agent "小猫在捉老鼠"
    python -m agents.seedance_video_agent.test_deep_agent --test workflow
"""

import os
import sys
import warnings

# ============================================================================
# 禁用所有追踪和警告信息
# ============================================================================

# 禁用 LangSmith 追踪
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING"] = "false"

# 禁用警告
warnings.filterwarnings("ignore")

# 添加项目根目录到路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import argparse
import json

from dotenv import load_dotenv
load_dotenv()


def print_result(title: str, result: dict):
    """格式化打印结果"""
    print(f"\n{'─' * 60}")
    print(f"📋 {title}")
    print(f"{'─' * 60}")
    
    if result.get("success"):
        print(f"✅ 状态: 成功")
    else:
        print(f"❌ 状态: 失败")
        if result.get("error"):
            print(f"❌ 错误: {result.get('error')}")
        return
    
    if result.get("image_url"):
        print(f"🖼️ 图片 URL:")
        print(f"   {result.get('image_url')}")
    
    if result.get("video_url"):
        print(f"🎬 视频 URL:")
        print(f"   {result.get('video_url')}")
    
    if result.get("elapsed_time"):
        print(f"⏱️ 耗时: {result.get('elapsed_time')} 秒")


def test_image_generation(prompt: str = None):
    """测试图片生成"""
    from agents.seedance_video_agent.tools import seedream_text_to_image
    
    if not prompt:
        prompt = "A cute fluffy orange kitten in a playful hunting pose, crouching low with focused eyes, in a cozy home environment, soft natural lighting, photorealistic, high detail"
    
    print("\n" + "=" * 60)
    print("🖼️ 步骤 1: 生成图片")
    print("=" * 60)
    print(f"📝 提示词: {prompt[:60]}...")
    
    try:
        result = seedream_text_to_image.invoke({
            "prompt": prompt,
            "image_size": "landscape_16_9",
            "num_images": 1,
        })
        
        result_dict = json.loads(result)
        print_result("图片生成结果", result_dict)
        
        return result_dict.get("image_url") if result_dict.get("success") else None
            
    except Exception as e:
        print(f"❌ 错误: {e}")
        return None


def test_image_to_video(image_url: str, action_prompt: str = None):
    """测试图生视频"""
    from agents.seedance_video_agent.tools import seedance_fast_image_to_video_sync
    
    if not action_prompt:
        action_prompt = "The kitten pounces forward quickly, chasing and catching a small mouse, natural playful movement, dynamic action"
    
    print("\n" + "=" * 60)
    print("🎬 步骤 2: 图生视频")
    print("=" * 60)
    print(f"🖼️ 使用图片: {image_url[:50]}...")
    print(f"📝 动作描述: {action_prompt[:50]}...")
    
    try:
        result = seedance_fast_image_to_video_sync.invoke({
            "image_url": image_url,
            "prompt": action_prompt,
            "preserve_aspect_ratio": True,
        })
        
        result_dict = json.loads(result)
        print_result("视频生成结果", result_dict)
        
        return result_dict.get("video_url") if result_dict.get("success") else None
            
    except Exception as e:
        print(f"❌ 错误: {e}")
        return None


def test_workflow(scene: str = "小猫在捉老鼠"):
    """测试完整工作流"""
    print("\n" + "🎬" * 30)
    print(f"        测试场景: {scene}")
    print("🎬" * 30)
    
    # 根据场景生成提示词
    if "猫" in scene and "老鼠" in scene:
        image_prompt = "A cute fluffy orange kitten in a playful hunting pose, crouching low with focused intense eyes, a small grey mouse visible nearby, in a cozy home environment with wooden floor, soft warm lighting, photorealistic, highly detailed fur texture"
        action_prompt = "The kitten suddenly pounces forward with quick agile movement, chasing and catching the small mouse, playful hunting behavior, natural dynamic motion, cute and energetic"
    else:
        # 通用提示词
        image_prompt = f"A beautiful scene depicting: {scene}, photorealistic, high quality, detailed"
        action_prompt = f"The scene comes to life with natural movement depicting: {scene}, dynamic motion, cinematic quality"
    
    # 步骤1: 生成图片
    image_url = test_image_generation(image_prompt)
    
    if not image_url:
        print("\n❌ 工作流中断: 图片生成失败")
        return None, None
    
    # 步骤2: 图生视频
    video_url = test_image_to_video(image_url, action_prompt)
    
    if not video_url:
        print("\n❌ 工作流中断: 视频生成失败")
        return image_url, None
    
    # 完成
    print("\n" + "=" * 60)
    print("🎉 工作流完成!")
    print("=" * 60)
    print(f"\n🖼️ 图片 URL:\n   {image_url}")
    print(f"\n🎬 视频 URL:\n   {video_url}")
    
    return image_url, video_url


def test_agent(query: str = "小猫在捉老鼠"):
    """测试标准 Agent"""
    print("\n" + "=" * 60)
    print("🤖 测试 Seedance Agent")
    print("=" * 60)
    print(f"📝 用户输入: {query}")
    print("─" * 60)
    
    from agents.seedance_video_agent import SeedanceVideoAgent
    
    try:
        agent = SeedanceVideoAgent(verbose=False)
        result = agent.chat(query)
        
        print("\n🤖 Agent 回复:")
        print("─" * 60)
        print(result)
        
        return True
        
    except Exception as e:
        print(f"❌ 错误: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    parser = argparse.ArgumentParser(description="测试 Seedance Video Agent")
    parser.add_argument(
        "query",
        nargs="?",
        default=None,
        help="要测试的场景描述"
    )
    parser.add_argument(
        "--test",
        choices=["image", "workflow", "agent"],
        default="workflow",
        help="测试类型: image(仅图片), workflow(完整流程), agent(Agent对话)"
    )
    
    args = parser.parse_args()
    
    print("\n" + "🎬" * 30)
    print("     Seedance Video Agent 测试")
    print("🎬" * 30)
    
    query = args.query or "小猫在捉老鼠"
    
    if args.test == "image":
        test_image_generation()
    elif args.test == "workflow":
        test_workflow(query)
    elif args.test == "agent":
        test_agent(query)
    
    print("\n" + "🎬" * 30)
    print("            测试完成!")
    print("🎬" * 30 + "\n")


if __name__ == "__main__":
    main()
