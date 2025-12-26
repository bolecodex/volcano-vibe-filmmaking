"""
🎙️ VoiceAgent CLI 入口

命令行使用方式:
    python -m agents.voice_agent --task scene_a --screenplay 剧本.md
    python -m agents.voice_agent --task scene_b --profiles 配音角色.md
"""

import argparse
import json
from pathlib import Path

from .agent import VoiceAgent


def main():
    parser = argparse.ArgumentParser(
        description="配音描述词生成 Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 场景A：生成配音角色
  python -m agents.voice_agent --task scene_a --screenplay 剧本.md
  
  # 场景B：生成配音台词描述词
  python -m agents.voice_agent --task scene_b
  
  # 指定工作目录
  python -m agents.voice_agent --task scene_a --work-dir /path/to/project
        """
    )
    
    parser.add_argument(
        "--task",
        choices=["scene_a", "scene_b", "a", "b"],
        default="scene_a",
        help="任务类型: scene_a/a=生成配音角色, scene_b/b=生成台词描述词"
    )
    
    parser.add_argument(
        "--screenplay",
        type=str,
        default=None,
        help="剧本文件路径"
    )
    
    parser.add_argument(
        "--profiles",
        type=str,
        default=None,
        help="声线档案文件路径（场景B使用）"
    )
    
    parser.add_argument(
        "--work-dir",
        type=str,
        default=".",
        help="工作目录路径"
    )
    
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="LLM 模型名称"
    )
    
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="输出文件路径"
    )
    
    parser.add_argument(
        "--concurrent",
        action="store_true",
        help="使用并发模式（更快但消耗更多API配额）"
    )
    
    parser.add_argument(
        "--max-dialogues",
        type=int,
        default=100,
        help="最大处理台词数（默认100，避免超时）"
    )
    
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="静默模式，不输出日志"
    )
    
    args = parser.parse_args()
    
    # 规范化任务类型
    task = args.task
    if task == "a":
        task = "scene_a"
    elif task == "b":
        task = "scene_b"
    
    # 创建 Agent
    agent = VoiceAgent(
        work_dir=args.work_dir,
        model=args.model,
        verbose=not args.quiet,
    )
    
    # 执行任务
    if task == "scene_a":
        result = agent.process_scene_a(args.screenplay)
    else:
        result = agent.process_scene_b(
            args.screenplay, 
            args.profiles,
            concurrent=args.concurrent,
            max_dialogues=args.max_dialogues,
        )
    
    # 输出结果
    if not args.quiet:
        print("\n" + "=" * 60)
        print("📊 处理结果")
        print("=" * 60)
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
