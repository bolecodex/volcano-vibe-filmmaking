# -*- coding: utf-8 -*-
"""
🎬 Seedance Video Agent 测试脚本

测试 Agent 的对话能力和工具调用功能
"""

import os
# 禁用 LangSmith 追踪（必须在导入 langchain 之前设置）
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["LANGSMITH_TRACING"] = "false"

import sys
from pathlib import Path
from dotenv import load_dotenv

# 加载项目根目录的 .env 文件
project_root = Path(__file__).parent.parent.parent
load_dotenv(project_root / ".env")

# 添加项目根目录到 Python 路径
sys.path.insert(0, str(project_root))


def test_agent_simple():
    """简单测试：测试 Agent 对话能力（不实际生成视频）"""
    
    print("=" * 60)
    print("🎬 测试 Seedance Video Agent - 对话能力")
    print("=" * 60)
    
    from agents.seedance_video_agent import SeedanceVideoAgent
    
    # 创建 Agent
    agent = SeedanceVideoAgent(verbose=True)
    
    # 测试 1: 询问能力
    print("\n" + "-" * 40)
    print("📝 测试 1: 询问 Agent 能力")
    print("-" * 40)
    
    response = agent.chat("你好！请介绍一下你能做什么？")
    print(f"\n🤖 Agent 回复:\n{response}")
    
    # 测试 2: 请求提示词优化建议
    print("\n" + "-" * 40)
    print("📝 测试 2: 请求提示词优化")
    print("-" * 40)
    
    response = agent.chat("我想生成一个视频：一只猫在草地上追蝴蝶。帮我优化一下提示词，但不要实际生成。")
    print(f"\n🤖 Agent 回复:\n{response}")
    
    # 测试 3: 询问模型选择建议
    print("\n" + "-" * 40)
    print("📝 测试 3: 模型选择建议")
    print("-" * 40)
    
    response = agent.chat("我要给抖音做竖屏视频，应该用什么参数？")
    print(f"\n🤖 Agent 回复:\n{response}")
    
    print("\n" + "=" * 60)
    print("✅ Agent 对话测试完成!")
    print("=" * 60)


def test_agent_video_generation():
    """完整测试：测试 Agent 视频生成功能（会实际调用 API）"""
    
    print("=" * 60)
    print("🎬 测试 Seedance Video Agent - 视频生成")
    print("=" * 60)
    
    # 检查 API 密钥
    fal_key = os.environ.get("TEST_API_KEY") or os.environ.get("FAL_KEY")
    if not fal_key:
        print("❌ 错误: 未设置 API 密钥")
        print("   请在 .env 文件中设置 TEST_API_KEY 或 FAL_KEY")
        return
    
    print(f"✅ API Key 已设置 (前8位: {fal_key[:8]}...)")
    
    from agents.seedance_video_agent import SeedanceVideoAgent
    
    # 创建 Agent
    agent = SeedanceVideoAgent(verbose=True)
    
    # 请求生成视频
    print("\n" + "-" * 40)
    print("📝 请求生成视频")
    print("-" * 40)
    
    prompt = """
    帮我用快速版模型生成一个5秒的测试视频：
    一只可爱的橘猫在阳光明媚的花园里悠闲地散步，周围有飞舞的蝴蝶。
    使用 720p 分辨率，16:9 横屏。
    """
    
    print(f"📤 用户请求: {prompt.strip()}")
    
    response = agent.chat(prompt)
    print(f"\n🤖 Agent 回复:\n{response}")
    
    # 继续对话，查询状态
    print("\n" + "-" * 40)
    print("📝 查询任务状态")
    print("-" * 40)
    
    response = agent.chat("帮我查一下刚才的任务状态")
    print(f"\n🤖 Agent 回复:\n{response}")


def test_sync_video_generation():
    """测试同步工具：直接调用同步 API 生成视频（会阻塞等待结果）"""
    
    print("=" * 60)
    print("🎬 测试同步视频生成工具")
    print("=" * 60)
    
    # 检查 API 密钥
    fal_key = os.environ.get("TEST_API_KEY") or os.environ.get("FAL_KEY")
    if not fal_key:
        print("❌ 错误: 未设置 API 密钥")
        print("   请在 .env 文件中设置 TEST_API_KEY 或 FAL_KEY")
        return
    
    print(f"✅ API Key 已设置 (前8位: {fal_key[:8]}...)")
    
    from agents.seedance_video_agent.tools import (
        seedance_fast_text_to_video_sync,
        seedance_lite_text_to_video_sync,
    )
    import json
    
    # 测试提示词
    prompt = "A cute orange cat walking leisurely in a sunny garden with butterflies flying around. Smooth camera movement, cinematic lighting."
    
    print(f"\n📝 测试提示词: {prompt}")
    print("\n" + "-" * 40)
    print("⏳ 使用 Lite 模型同步生成视频（约1-3分钟）...")
    print("-" * 40)
    
    # 使用 Lite 模型（更快）
    result = seedance_lite_text_to_video_sync.invoke({
        "prompt": prompt,
        "aspect_ratio": "16:9",
        "resolution": "720p",
        "duration": "5",
        "timeout": 300,  # 5分钟超时
    })
    
    # 解析结果
    result_data = json.loads(result)
    
    if result_data.get("success"):
        print("\n✅ 视频生成成功!")
        print(f"   耗时: {result_data.get('elapsed_time', 'N/A')} 秒")
        print(f"   视频URL: {result_data.get('video_url', 'N/A')}")
        print(f"   Request ID: {result_data.get('request_id', 'N/A')}")
    else:
        print(f"\n❌ 视频生成失败: {result_data.get('error', '未知错误')}")
        print(f"   状态: {result_data.get('status', 'N/A')}")
    
    print("\n" + "=" * 60)
    print("✅ 同步测试完成!")
    print("=" * 60)
    
    return result_data


def test_agent_interactive():
    """交互式测试：与 Agent 进行多轮对话"""
    
    print("=" * 60)
    print("🎬 Seedance Video Agent 交互式测试")
    print("=" * 60)
    print("提示: 输入 'exit' 或 'quit' 退出")
    print("      输入 'new' 开启新对话")
    print("=" * 60)
    
    from agents.seedance_video_agent import SeedanceVideoAgent
    
    agent = SeedanceVideoAgent(verbose=True)
    
    while True:
        try:
            user_input = input("\n👤 你: ").strip()
            
            if not user_input:
                continue
            
            if user_input.lower() in ['exit', 'quit', 'q']:
                print("👋 再见!")
                break
            
            if user_input.lower() == 'new':
                agent.new_session()
                continue
            
            # 流式输出
            print("\n🤖 Agent: ", end="", flush=True)
            last_content = ""
            for content in agent.chat_stream(user_input):
                # 只输出新增的内容
                if content.startswith(last_content):
                    new_content = content[len(last_content):]
                    print(new_content, end="", flush=True)
                    last_content = content
                else:
                    # 内容被重置，重新输出
                    print(f"\n{content}", end="", flush=True)
                    last_content = content
            print()  # 换行
            
        except KeyboardInterrupt:
            print("\n👋 再见!")
            break
        except Exception as e:
            print(f"\n❌ 错误: {e}")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Seedance Video Agent 测试工具")
    parser.add_argument(
        "--mode", "-m",
        choices=["simple", "video", "sync", "interactive"],
        default="simple",
        help="测试模式: simple(对话测试), video(异步视频生成), sync(同步视频生成), interactive(交互式)"
    )
    
    args = parser.parse_args()
    
    if args.mode == "simple":
        test_agent_simple()
    elif args.mode == "video":
        test_agent_video_generation()
    elif args.mode == "sync":
        test_sync_video_generation()
    elif args.mode == "interactive":
        test_agent_interactive()


if __name__ == "__main__":
    main()
