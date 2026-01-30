# -*- coding: utf-8 -*-
"""
🎬 Seedance Video Agent 命令行入口

使用方法:
    python -m agents.seedance_video_agent                           # 显示帮助
    python -m agents.seedance_video_agent -i                        # 交互模式
    python -m agents.seedance_video_agent -q "生成一个跳舞视频"     # 单次查询
    python -m agents.seedance_video_agent --test                    # 运行测试
"""

import argparse
import uuid
import traceback

from .agent import (
    SeedanceVideoAgent,
    create_seedance_video_agent,
    run_agent,
    run_agent_stream,
)
from .tools import seedance_query_task


def interactive_mode(stream: bool = True):
    """
    交互模式
    
    Args:
        stream: 是否使用流式输出
    """
    print("\n" + "=" * 60)
    print("🎬 Seedance 视频生成 Agent 交互模式")
    if stream:
        print("🌊 流式输出已启用")
    print("🧠 对话记忆已启用")
    print("=" * 60)
    print("\n可用命令:")
    print("  'exit' 或 'quit' - 退出")
    print("  'clear' 或 '清空' - 开启新对话")
    print("  'status <request_id>' - 查询任务状态")
    print("=" * 60 + "\n")
    
    # 创建 Agent
    agent = SeedanceVideoAgent(verbose=True)
    
    print(f"[LOG] 对话 ID: {agent.thread_id}")
    
    while True:
        try:
            query = input("\n🧑 你: ").strip()
            
            if query.lower() in ['exit', 'quit', '退出']:
                print("[BYE] 再见!")
                break
            
            if query.lower() in ['clear', '清空']:
                agent.new_session()
                continue
            
            # 查询任务状态的快捷命令
            if query.lower().startswith('status '):
                request_id = query[7:].strip()
                if request_id:
                    print("\n🔍 查询任务状态...")
                    result = seedance_query_task.invoke({"request_id": request_id})
                    print(result)
                    continue
                else:
                    print("❌ 请提供 request_id")
                    continue
            
            if not query:
                continue
            
            print("\n🤖 助手: ", end="", flush=True)
            
            if stream:
                for content in agent.chat_stream(query):
                    print(content, end="", flush=True)
                print()
            else:
                response = agent.chat(query)
                print(response)
            
        except KeyboardInterrupt:
            print("\n[BYE] 再见!")
            break
        except Exception as e:
            print(f"\n❌ 错误: {str(e)}")
            traceback.print_exc()


def run_test():
    """运行测试"""
    print("🧪 测试 Seedance Video Agent 工具...\n")
    
    print("1. 测试创建 Agent:")
    try:
        agent = SeedanceVideoAgent(verbose=True)
        print(f"   [OK] Agent 创建成功! 对话 ID: {agent.thread_id}")
    except Exception as e:
        print(f"   ❌ Agent 创建失败: {e}")
        return
    
    print("\n2. 测试对话 (查询模型能力):")
    try:
        response = agent.chat("你好，请简单介绍一下你的视频生成能力。")
        print(f"   [OK] 回复:\n{response[:500]}...")
    except Exception as e:
        print(f"   ❌ 对话失败: {e}")
    
    print("\n3. 测试流式输出:")
    try:
        print("   🤖 ", end="", flush=True)
        for chunk in agent.chat_stream("用一句话概括你能做什么？"):
            print(chunk, end="", flush=True)
        print()
        print("   [OK] 流式输出正常")
    except Exception as e:
        print(f"\n   ❌ 流式输出失败: {e}")
    
    print("\n[OK] 测试完成!")


def main():
    parser = argparse.ArgumentParser(
        description="🎬 Seedance 视频生成 Agent - 基于字节跳动 Seedance 模型",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m agents.seedance_video_agent -i                          # 交互模式
  python -m agents.seedance_video_agent -q "生成一个跳舞视频"       # 单次查询
  python -m agents.seedance_video_agent -q "查询任务 <request_id>"  # 查询任务状态
  python -m agents.seedance_video_agent --test                      # 运行测试
  python -m agents.seedance_video_agent -q "..." --no-stream        # 禁用流式输出

视频生成提示:
  - 使用 seedance_text_to_video 从文字生成视频
  - 使用 seedance_image_to_video 让图片动起来
  - 使用 seedance_fast_* 版本快速预览
  - 视频生成通常需要 2-5 分钟
        """
    )
    parser.add_argument(
        "--query", "-q",
        type=str,
        help="执行单次查询"
    )
    parser.add_argument(
        "--interactive", "-i",
        action="store_true",
        help="交互模式"
    )
    parser.add_argument(
        "--no-stream",
        action="store_true",
        help="禁用流式输出"
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="运行测试"
    )
    parser.add_argument(
        "--model", "-m",
        type=str,
        default=None,
        help="使用的模型名称"
    )
    
    args = parser.parse_args()
    
    if args.test:
        run_test()
        
    elif args.query:
        # 单次查询
        temp_thread_id = f"seedance_query_{uuid.uuid4().hex[:8]}"
        
        if args.no_stream:
            response = run_agent(args.query, thread_id=temp_thread_id)
            print(response)
        else:
            for content in run_agent_stream(args.query, thread_id=temp_thread_id):
                print(content, end="", flush=True)
            print()
        
    elif args.interactive:
        # 交互模式
        interactive_mode(stream=not args.no_stream)
        
    else:
        # 默认显示帮助
        parser.print_help()
        print("\n[TIP] 快速开始:")
        print("  python -m agents.seedance_video_agent -i    # 进入交互模式")
        print("  python -m agents.seedance_video_agent --test # 运行测试")


if __name__ == "__main__":
    main()

