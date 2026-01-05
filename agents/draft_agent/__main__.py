# -*- coding: utf-8 -*-
"""
🎬 DraftAgent 命令行入口

使用方法:
    python -m agents.draft_agent                    # 显示帮助
    python -m agents.draft_agent --test            # 运行测试
    python -m agents.draft_agent -i                # 交互模式
    python -m agents.draft_agent -q "创建草稿"     # 单次查询
"""

import argparse
import uuid

from .agent import DraftAgent, create_draft_agent, run_agent, run_agent_stream
from .tools import create_draft


def interactive_mode(stream: bool = True):
    """
    交互模式
    
    Args:
        stream: 是否使用流式输出
    """
    print("\n" + "=" * 60)
    print("🎬 剪映草稿编辑 Agent 交互模式")
    if stream:
        print("🌊 流式输出已启用")
    print("🧠 对话记忆已启用")
    print("=" * 60)
    print("\n可用命令:")
    print("  'exit' 或 'quit' - 退出")
    print("  'clear' 或 '清空' - 开启新对话")
    print("  'help' 或 '帮助' - 查看帮助")
    print("=" * 60 + "\n")
    
    agent, checkpointer = create_draft_agent()
    
    thread_id = f"draft_session_{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}}
    print(f"📝 对话 ID: {thread_id}")
    
    while True:
        try:
            query = input("\n🧑 你: ").strip()
            
            if query.lower() in ['exit', 'quit', '退出']:
                print("👋 再见!")
                break
            
            if query.lower() in ['clear', '清空']:
                thread_id = f"draft_session_{uuid.uuid4().hex[:8]}"
                config = {"configurable": {"thread_id": thread_id}}
                print(f"🗑️ 已开启新对话! 新对话 ID: {thread_id}")
                continue
            
            if query.lower() in ['help', '帮助']:
                print("""
📖 使用帮助:

1. 创建草稿:
   "创建一个 1080x1920 的竖屏草稿"
   "创建横屏草稿 1920x1080"

2. 添加图片:
   "添加3张图片，每张显示3秒"
   "添加图片，加上渐显渐隐效果"

3. 添加视频:
   "添加一个视频，0-10秒"
   "添加视频，使用子弹时间变速"

4. 添加音频:
   "添加背景音乐，0-30秒"

5. 添加字幕:
   "添加字幕：你好世界，0-3秒"
   "添加字幕，白色文字，带阴影"

⏱️ 时间单位说明:
   剪映使用微秒，1秒 = 1000000 微秒
   说"3秒"会自动转换为 3000000
                """)
                continue
            
            if not query:
                continue
            
            print("\n🤖 助手: ", end="", flush=True)
            
            if stream:
                for content in run_agent_stream(query, agent, config=config):
                    print(content, end="", flush=True)
                print()
            else:
                response = run_agent(query, agent, config=config)
                print(response)
            
        except KeyboardInterrupt:
            print("\n👋 再见!")
            break
        except Exception as e:
            import traceback
            print(f"\n❌ 错误: {str(e)}")
            traceback.print_exc()


def main():
    parser = argparse.ArgumentParser(
        description="🎬 剪映草稿编辑 Agent - 自然语言编辑剪映草稿"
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
    
    args = parser.parse_args()
    
    if args.test:
        print("🧪 测试草稿工具...\n")
        
        print("1. 创建空白草稿:")
        result = create_draft.invoke({"width": 1080, "height": 1920})
        print(result)
        print()
        
    elif args.query:
        temp_thread_id = f"query_{uuid.uuid4().hex[:8]}"
        if args.no_stream:
            response = run_agent(args.query, thread_id=temp_thread_id)
            print(response)
        else:
            for content in run_agent_stream(args.query, thread_id=temp_thread_id):
                print(content, end="", flush=True)
            print()
        
    elif args.interactive:
        interactive_mode(stream=not args.no_stream)
        
    else:
        parser.print_help()
        print("\n示例:")
        print("  python -m agents.draft_agent --test")
        print("  python -m agents.draft_agent -q '创建一个竖屏草稿'")
        print("  python -m agents.draft_agent -i  # 交互模式")


if __name__ == "__main__":
    main()
