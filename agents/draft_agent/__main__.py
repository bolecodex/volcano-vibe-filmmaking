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
import os


def interactive_mode(stream: bool = True, draft_folder: str = None):
    """交互模式"""
    from .agent import create_draft_agent, run_agent, run_agent_stream
    from .tools import set_draft_folder

    print("\n" + "=" * 60)
    print("🎬 剪映草稿编辑 Agent (pyJianYingDraft)")
    if stream:
        print("🌊 流式输出已启用")
    print("🧠 对话记忆已启用")

    if draft_folder:
        set_draft_folder(draft_folder)
        print(f"[FILE] 草稿文件夹: {draft_folder}")
    else:
        default_folder = os.path.expanduser("~/Movies/JianyingPro Drafts")
        print(f"[FILE] 草稿文件夹: {default_folder} (默认)")

    print("=" * 60)
    print("\n可用命令:")
    print("  'exit' 或 'quit' - 退出")
    print("  'clear' 或 '清空' - 开启新对话")
    print("  'help' 或 '帮助' - 查看帮助")
    print("=" * 60 + "\n")

    agent, checkpointer = create_draft_agent(draft_folder)

    thread_id = f"draft_{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}}
    print(f"[LOG] 对话 ID: {thread_id}")

    while True:
        try:
            query = input("\n🧑 你: ").strip()

            if query.lower() in ["exit", "quit", "退出"]:
                print("[BYE] 再见!")
                break

            if query.lower() in ["clear", "清空"]:
                thread_id = f"draft_{uuid.uuid4().hex[:8]}"
                config["configurable"]["thread_id"] = thread_id
                print(f"🗑️ 已开启新对话! 新对话 ID: {thread_id}")
                continue

            if query.lower() in ["help", "帮助"]:
                print(
                    """
📖 使用帮助:

1. 创建草稿:
   "创建一个竖屏草稿，名字叫测试"
   "创建横屏草稿 1920x1080"

2. 添加图片:
   "添加图片 /path/to/image.jpg，显示3秒"
   "批量添加图片，加上渐显渐隐效果"

3. 添加视频:
   "添加视频 /path/to/video.mp4"
   "添加视频，0.5倍速播放"

4. 添加音频:
   "添加背景音乐 /path/to/audio.mp3"
   "添加音频，淡入1秒，淡出2秒"

5. 添加字幕:
   "添加字幕：你好世界，0-3秒"
   "导入 SRT 字幕文件"

6. 保存草稿:
   "保存草稿"

⏱️ 时间单位: 秒（自动转换为微秒）
                """
                )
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
            print("\n[BYE] 再见!")
            break
        except Exception as e:
            import traceback

            print(f"\n❌ 错误: {str(e)}")
            traceback.print_exc()


def main():
    parser = argparse.ArgumentParser(
        description="🎬 剪映草稿编辑 Agent - 自然语言编辑剪映草稿"
    )
    parser.add_argument("--query", "-q", type=str, help="执行单次查询")
    parser.add_argument("--interactive", "-i", action="store_true", help="交互模式")
    parser.add_argument("--draft-folder", type=str, help="剪映草稿文件夹路径")
    parser.add_argument("--no-stream", action="store_true", help="禁用流式输出")
    parser.add_argument("--test", action="store_true", help="运行测试")

    args = parser.parse_args()

    if args.test:
        print("🧪 测试草稿工具...\n")

        from .tools import create_draft, list_drafts, set_draft_folder

        if args.draft_folder:
            set_draft_folder(args.draft_folder)

        print("1. 列出现有草稿:")
        result = list_drafts.invoke({})
        print(result)

        print("\n2. 创建测试草稿:")
        result = create_draft.invoke(
            {"name": "test_draft", "width": 1080, "height": 1920}
        )
        print(result)

    elif args.query:
        from .agent import run_agent, run_agent_stream
        from .tools import set_draft_folder

        if args.draft_folder:
            set_draft_folder(args.draft_folder)

        temp_thread_id = f"query_{uuid.uuid4().hex[:8]}"

        if args.no_stream:
            response = run_agent(args.query, thread_id=temp_thread_id)
            print(response)
        else:
            for content in run_agent_stream(args.query, thread_id=temp_thread_id):
                print(content, end="", flush=True)
            print()

    elif args.interactive:
        interactive_mode(stream=not args.no_stream, draft_folder=args.draft_folder)

    else:
        parser.print_help()
        print("\n示例:")
        print("  python -m agents.draft_agent --test")
        print("  python -m agents.draft_agent -i")
        print("  python -m agents.draft_agent -q '创建竖屏草稿'")
        print(
            "  python -m agents.draft_agent -i --draft-folder ~/Movies/JianyingPro\\ Drafts"
        )


if __name__ == "__main__":
    main()
