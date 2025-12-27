"""
🎬 StoryboardAgent CLI 入口

命令行使用:
    # 快速模式（直接执行）
    python -m agents.storyboard_agent quick --project ./my_novel_project/
    
    # Agent 模式
    python -m agents.storyboard_agent process --project ./my_novel_project/
    
    # 处理单个场景
    python -m agents.storyboard_agent process-scene --project ./my_novel_project/ --episode 1 --scene 1
    
    # 验证分镜
    python -m agents.storyboard_agent validate --project ./my_novel_project/
"""

import argparse
import json
import sys
from pathlib import Path

from .agent import StoryboardAgent, process_storyboard
from core.domain import StoryboardConfig


def main():
    parser = argparse.ArgumentParser(
        description="🎬 StoryboardAgent - 分镜设计 Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 快速模式生成分镜
  python -m agents.storyboard_agent quick --project ./my_novel_project/
  
  # 使用指定模型
  python -m agents.storyboard_agent quick --project ./my_novel_project/ --model gpt-4o
  
  # 处理单个场景
  python -m agents.storyboard_agent process-scene --project ./my_novel_project/ --episode 1 --scene 1
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="可用命令")
    
    # 快速模式
    quick_parser = subparsers.add_parser("quick", help="快速模式（直接执行）")
    quick_parser.add_argument("--project", "-p", required=True, help="项目目录路径")
    quick_parser.add_argument("--model", "-m", help="模型名称")
    quick_parser.add_argument("--quiet", "-q", action="store_true", help="安静模式")
    
    # Agent 模式
    process_parser = subparsers.add_parser("process", help="Agent 模式")
    process_parser.add_argument("--project", "-p", required=True, help="项目目录路径")
    process_parser.add_argument("--model", "-m", help="模型名称")
    process_parser.add_argument("--quiet", "-q", action="store_true", help="安静模式")
    
    # 单场景模式
    scene_parser = subparsers.add_parser("process-scene", help="处理单个场景")
    scene_parser.add_argument("--project", "-p", required=True, help="项目目录路径")
    scene_parser.add_argument("--episode", "-e", type=int, required=True, help="集数")
    scene_parser.add_argument("--scene", "-s", type=int, required=True, help="场景编号")
    scene_parser.add_argument("--model", "-m", help="模型名称")
    scene_parser.add_argument("--quiet", "-q", action="store_true", help="安静模式")
    
    # 验证模式
    validate_parser = subparsers.add_parser("validate", help="验证分镜脚本")
    validate_parser.add_argument("--project", "-p", required=True, help="项目目录路径")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    # 执行命令
    if args.command == "quick":
        result = process_storyboard(
            work_dir=args.project,
            model=args.model,
            verbose=not args.quiet
        )
        
        if result.get("success"):
            print("\n✅ 分镜设计完成")
            print(f"   输出文件: {len(result.get('files', []))} 个")
        else:
            print(f"\n❌ 处理失败: {result.get('error')}")
            sys.exit(1)
    
    elif args.command == "process":
        agent = StoryboardAgent(
            work_dir=args.project,
            model=args.model,
            verbose=not args.quiet
        )
        result = agent.process(use_agent=True)
        
        if result.get("success"):
            print("\n✅ 分镜设计完成")
        else:
            print(f"\n❌ 处理失败: {result.get('error')}")
            sys.exit(1)
    
    elif args.command == "process-scene":
        agent = StoryboardAgent(
            work_dir=args.project,
            model=args.model,
            verbose=not args.quiet
        )
        result = agent.process_scene(
            episode_number=args.episode,
            scene_number=args.scene
        )
        
        if result.get("success"):
            print("\n✅ 场景分镜生成完成")
            print(json.dumps(result["scene"], ensure_ascii=False, indent=2))
        else:
            print(f"\n❌ 处理失败: {result.get('error')}")
            sys.exit(1)
    
    elif args.command == "validate":
        from .validator import validate_storyboard
        from .models import EpisodeStoryboard
        
        project_dir = Path(args.project)
        storyboard_dir = project_dir / "phase3_visual" / "storyboard"
        
        if not storyboard_dir.exists():
            print(f"❌ 分镜目录不存在: {storyboard_dir}")
            sys.exit(1)
        
        # 加载分镜数据
        episodes = []
        episodes_dir = storyboard_dir / "episodes"
        
        if episodes_dir.exists():
            for ep_file in sorted(episodes_dir.glob("episode_*.json")):
                with open(ep_file, 'r', encoding='utf-8') as f:
                    ep_data = json.load(f)
                    episodes.append(EpisodeStoryboard.from_dict(ep_data))
        
        if not episodes:
            # 尝试从完整文件加载
            full_file = storyboard_dir / "storyboard.json"
            if full_file.exists():
                with open(full_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for ep_data in data.get("episodes", []):
                        episodes.append(EpisodeStoryboard.from_dict(ep_data))
        
        if not episodes:
            print("❌ 未找到分镜数据")
            sys.exit(1)
        
        result = validate_storyboard(episodes)
        print(result["summary"])
        
        if not result["is_valid"]:
            sys.exit(1)


if __name__ == "__main__":
    main()

