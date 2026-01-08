#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🎬 测试 VideoDirectorAgent

测试视频生成包工头 Agent 的功能。

用法:
    # 使用默认参数测试
    python scripts/test_video_director_agent.py
    
    # 指定项目和分镜
    python scripts/test_video_director_agent.py --project-id <uuid> --shot-ids 1 2 3
    
    # 快速模式（用于测试）
    python scripts/test_video_director_agent.py --mode fast
    
    # 列出所有项目
    python scripts/test_video_director_agent.py --list-projects
    
    # 列出项目的所有分镜
    python scripts/test_video_director_agent.py --project-id <uuid> --list-shots
"""

import sys
import os
import argparse
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 加载环境变量
from dotenv import load_dotenv
load_dotenv(project_root / ".env")


def list_projects():
    """列出所有可用的项目"""
    from backend.db_tools.base_tools import get_db_session, Project
    
    print("=" * 60)
    print("📋 可用项目列表")
    print("=" * 60)
    
    session = get_db_session()
    try:
        projects = session.query(Project).order_by(Project.updated_at.desc()).all()
        
        if not projects:
            print("\n⚠️ 没有找到任何项目")
            return []
        
        for p in projects:
            print(f"\n  📁 {p.name}")
            print(f"     ID: {p.project_id}")
            print(f"     创建时间: {p.created_at}")
        
        print("\n" + "=" * 60)
        return projects
    finally:
        session.close()


def list_shots(project_id: str, limit: int = 20):
    """列出项目的分镜"""
    from backend.db_tools.base_tools import (
        get_db_session, set_project_context, Shot, Scene
    )
    
    print("=" * 60)
    print(f"📋 项目分镜列表 (前 {limit} 个)")
    print("=" * 60)
    
    if not set_project_context(project_id):
        print(f"\n❌ 项目不存在: {project_id}")
        return []
    
    session = get_db_session()
    try:
        shots = session.query(Shot).order_by(Shot.shot_number).limit(limit).all()
        
        if not shots:
            print("\n⚠️ 此项目没有分镜")
            return []
        
        for shot in shots:
            scene = session.query(Scene).filter(Scene.id == shot.scene_id).first()
            scene_name = scene.name if scene else "未知场景"
            action_brief = (shot.action_description or "")[:40]
            if action_brief and len(shot.action_description or "") > 40:
                action_brief += "..."
            
            print(f"\n  🎬 分镜 #{shot.id} (编号: {shot.shot_number})")
            print(f"     场景: {scene_name}")
            print(f"     类型: {shot.shot_type or '-'}")
            print(f"     动作: {action_brief or '-'}")
        
        print("\n" + "=" * 60)
        print(f"💡 提示: 使用 --shot-ids {' '.join(str(s.id) for s in shots[:3])} 来测试")
        return shots
    finally:
        session.close()


def test_director_run(
    project_id: str,
    shot_ids: list,
    video_model: str = "fast",
    max_workers: int = 1,
):
    """
    测试 VideoDirectorAgent.run() 方法（直接调用，不经过 LLM）
    """
    print("=" * 60)
    print("🎬 测试 VideoDirectorAgent.run()")
    print("=" * 60)
    print(f"\n📋 配置:")
    print(f"   项目ID: {project_id}")
    print(f"   分镜IDs: {shot_ids}")
    print(f"   视频模式: {video_model}")
    print(f"   并发数: {max_workers}")
    print("\n" + "-" * 60)
    
    from agents.seedance_video_agent.director import VideoDirectorAgent
    
    try:
        agent = VideoDirectorAgent(
            max_workers=max_workers,
            video_model=video_model,
            verbose=True,
        )
        
        print("\n⏳ 开始执行视频生成...")
        result = agent.run(
            project_id=project_id,
            shot_ids=shot_ids,
            video_model=video_model,
        )
        
        print("\n" + "=" * 60)
        print("📊 执行结果:")
        print("=" * 60)
        print(f"\n  ✅ 成功: {result.get('success')}")
        print(f"  📈 总数: {result.get('total')}")
        print(f"  ✔️  完成: {result.get('completed')}")
        print(f"  ❌ 失败: {result.get('failed')}")
        
        if result.get('results'):
            print("\n  📹 详细结果:")
            for r in result['results']:
                status_emoji = "✅" if r.get('status') == 'success' else "❌"
                print(f"\n    {status_emoji} 分镜 #{r.get('shot_id')}")
                if r.get('video_url'):
                    print(f"       视频: {r.get('video_url')}")
                if r.get('error'):
                    print(f"       错误: {r.get('error')}")
        
        return result
        
    except Exception as e:
        print(f"\n❌ 执行失败: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


def test_director_chat(
    project_id: str,
    shot_ids: list,
    video_model: str = "fast",
    max_workers: int = 1,
):
    """
    测试 VideoDirectorAgent.chat() 方法（通过 LLM 决策）
    """
    print("=" * 60)
    print("🧠 测试 VideoDirectorAgent.chat() (LLM 模式)")
    print("=" * 60)
    print(f"\n📋 配置:")
    print(f"   项目ID: {project_id}")
    print(f"   分镜IDs: {shot_ids}")
    print(f"   视频模式: {video_model}")
    print(f"   并发数: {max_workers}")
    print("\n" + "-" * 60)
    
    from agents.seedance_video_agent.director import VideoDirectorAgent
    
    try:
        agent = VideoDirectorAgent(
            max_workers=max_workers,
            video_model=video_model,
            verbose=True,
        )
        
        print("\n⏳ 开始执行（LLM 决策模式）...")
        response = agent.chat(
            project_id=project_id,
            shot_ids=shot_ids,
            video_model=video_model,
        )
        
        print("\n" + "=" * 60)
        print("💬 Agent 回复:")
        print("=" * 60)
        print(f"\n{response}")
        
        return response
        
    except Exception as e:
        print(f"\n❌ 执行失败: {e}")
        import traceback
        traceback.print_exc()
        return None


def test_worker_directly(
    project_id: str,
    shot_id: int,
    video_model: str = "fast",
):
    """
    直接测试 Worker（不经过 Director）
    """
    print("=" * 60)
    print("🔧 直接测试 Worker")
    print("=" * 60)
    print(f"\n📋 配置:")
    print(f"   项目ID: {project_id}")
    print(f"   分镜ID: {shot_id}")
    print(f"   视频模式: {video_model}")
    print("\n" + "-" * 60)
    
    from agents.seedance_video_agent.worker import run_shot_video_worker
    
    try:
        print("\n⏳ 开始执行视频生成...")
        result = run_shot_video_worker(
            project_id=project_id,
            shot_id=shot_id,
            video_model=video_model,
        )
        
        print("\n" + "=" * 60)
        print("📊 执行结果:")
        print("=" * 60)
        
        status_emoji = "✅" if result.get('status') == 'success' else "❌"
        print(f"\n  {status_emoji} 状态: {result.get('status')}")
        print(f"  🎬 分镜ID: {result.get('shot_id')}")
        
        if result.get('video_url'):
            print(f"  📹 视频URL: {result.get('video_url')}")
        if result.get('prompt'):
            print(f"  📝 使用的提示词: {result.get('prompt')[:100]}...")
        if result.get('error'):
            print(f"  ❌ 错误: {result.get('error')}")
        
        return result
        
    except Exception as e:
        print(f"\n❌ 执行失败: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


def main():
    parser = argparse.ArgumentParser(
        description="测试 VideoDirectorAgent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 列出所有项目
  python scripts/test_video_director_agent.py --list-projects
  
  # 列出项目的分镜
  python scripts/test_video_director_agent.py --project-id <uuid> --list-shots
  
  # 测试单个 Worker
  python scripts/test_video_director_agent.py --project-id <uuid> --shot-ids 1 --test worker
  
  # 测试 Director.run() (直接模式)
  python scripts/test_video_director_agent.py --project-id <uuid> --shot-ids 1 2 3 --test run
  
  # 测试 Director.chat() (LLM 模式)
  python scripts/test_video_director_agent.py --project-id <uuid> --shot-ids 1 2 3 --test chat
        """
    )
    
    parser.add_argument(
        "--project-id", "-p",
        help="项目 UUID"
    )
    parser.add_argument(
        "--shot-ids", "-s",
        nargs="+",
        type=int,
        help="分镜 ID 列表"
    )
    parser.add_argument(
        "--mode", "-m",
        choices=["fast", "image", "reference"],
        default="fast",
        help="视频生成模式 (默认: fast)"
    )
    parser.add_argument(
        "--workers", "-w",
        type=int,
        default=1,
        help="并发 Worker 数量 (默认: 1)"
    )
    parser.add_argument(
        "--test", "-t",
        choices=["worker", "run", "chat"],
        default="run",
        help="测试类型: worker(直接测试Worker), run(Director.run), chat(Director.chat)"
    )
    parser.add_argument(
        "--list-projects",
        action="store_true",
        help="列出所有项目"
    )
    parser.add_argument(
        "--list-shots",
        action="store_true",
        help="列出项目的分镜"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="列出分镜时的数量限制 (默认: 20)"
    )
    
    args = parser.parse_args()
    
    # 列出项目
    if args.list_projects:
        list_projects()
        return
    
    # 列出分镜
    if args.list_shots:
        if not args.project_id:
            print("❌ 错误: --list-shots 需要 --project-id 参数")
            sys.exit(1)
        list_shots(args.project_id, args.limit)
        return
    
    # 执行测试
    if not args.project_id:
        print("❌ 错误: 需要 --project-id 参数")
        print("💡 提示: 使用 --list-projects 查看可用项目")
        sys.exit(1)
    
    if not args.shot_ids:
        print("❌ 错误: 需要 --shot-ids 参数")
        print("💡 提示: 使用 --list-shots 查看项目的分镜")
        sys.exit(1)
    
    if args.test == "worker":
        if len(args.shot_ids) > 1:
            print("⚠️ 警告: worker 模式只测试第一个分镜")
        test_worker_directly(
            project_id=args.project_id,
            shot_id=args.shot_ids[0],
            video_model=args.mode,
        )
    elif args.test == "run":
        test_director_run(
            project_id=args.project_id,
            shot_ids=args.shot_ids,
            video_model=args.mode,
            max_workers=args.workers,
        )
    elif args.test == "chat":
        test_director_chat(
            project_id=args.project_id,
            shot_ids=args.shot_ids,
            video_model=args.mode,
            max_workers=args.workers,
        )


if __name__ == "__main__":
    main()
