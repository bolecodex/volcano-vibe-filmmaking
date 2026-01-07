# -*- coding: utf-8 -*-
"""
🎬 场景提取 Agent CLI 入口

运行方式:
    python -m agents.scene_extractor_agent --demo
    python -m agents.scene_extractor_agent --project <uuid>
    python -m agents.scene_extractor_agent --screenplay <file> --project <uuid>
    python -m agents.scene_extractor_agent --demo --stream
    python -m agents.scene_extractor_agent --demo --concurrent 3

参数说明:
    --demo          使用示例剧本测试
    --project       项目 UUID
    --screenplay    剧本文件路径
    --stream        启用流式输出
    --concurrent    并发数（默认5）
    --model         模型名称
    --verbose       详细输出
"""

import argparse
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        description="🎬 场景提取 Agent - 从剧本提取场景并生成多角度镜头",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    # 使用示例剧本测试
    python -m agents.scene_extractor_agent --demo
    
    # 流式输出
    python -m agents.scene_extractor_agent --demo --stream
    
    # 从项目数据库加载剧本
    python -m agents.scene_extractor_agent --project abc-123-def
    
    # 从文件加载剧本
    python -m agents.scene_extractor_agent --screenplay my_script.txt --project abc-123
    
    # 调整并发数
    python -m agents.scene_extractor_agent --demo --concurrent 3
        """
    )
    
    parser.add_argument(
        "--demo", "-d",
        action="store_true",
        help="使用示例剧本测试（不需要项目ID，会自动创建临时项目）"
    )
    parser.add_argument(
        "--project", "-p",
        type=str,
        help="项目 UUID"
    )
    parser.add_argument(
        "--screenplay", "-s",
        type=str,
        help="剧本文件路径"
    )
    parser.add_argument(
        "--stream",
        action="store_true",
        help="启用流式输出"
    )
    parser.add_argument(
        "--concurrent", "-c",
        type=int,
        default=5,
        help="多角度镜头生成的并发数（默认5）"
    )
    parser.add_argument(
        "--model", "-m",
        type=str,
        help="模型名称（可选）"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        default=True,
        help="详细输出（默认开启）"
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="安静模式，只输出结果"
    )
    
    args = parser.parse_args()
    
    # 检查参数
    if not args.demo and not args.project:
        parser.error("请指定 --demo 或 --project")
    
    if args.quiet:
        args.verbose = False
    
    # Demo 模式
    if args.demo:
        run_demo(args)
    else:
        run_with_project(args)


def run_demo(args):
    """运行示例剧本测试"""
    from .prompts import DEMO_SCREENPLAY
    
    print("=" * 60)
    print("🎬 场景提取 Agent - Demo 模式")
    print("=" * 60)
    print()
    
    # 创建临时项目
    project_id = create_demo_project()
    if not project_id:
        print("❌ 无法创建临时项目")
        sys.exit(1)
    
    print(f"✅ 已创建临时项目: {project_id}")
    print()
    
    # 执行提取
    try:
        if args.stream:
            run_stream_extraction(
                screenplay=DEMO_SCREENPLAY,
                project_id=project_id,
                model=args.model,
                max_concurrent=args.concurrent,
            )
        else:
            run_extraction(
                screenplay=DEMO_SCREENPLAY,
                project_id=project_id,
                model=args.model,
                max_concurrent=args.concurrent,
                verbose=args.verbose,
            )
    except KeyboardInterrupt:
        print("\n\n⚠️ 用户中断")
    except Exception as e:
        print(f"\n❌ 执行失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


def run_with_project(args):
    """使用指定项目运行"""
    screenplay = None
    
    # 加载剧本
    if args.screenplay:
        screenplay_path = Path(args.screenplay)
        if not screenplay_path.exists():
            print(f"❌ 剧本文件不存在: {args.screenplay}")
            sys.exit(1)
        
        screenplay = screenplay_path.read_text(encoding="utf-8")
        print(f"✅ 已加载剧本: {args.screenplay} ({len(screenplay)} 字符)")
    
    print("=" * 60)
    print("🎬 场景提取 Agent")
    print("=" * 60)
    print(f"项目: {args.project}")
    print()
    
    try:
        if screenplay:
            # 使用提供的剧本
            if args.stream:
                run_stream_extraction(
                    screenplay=screenplay,
                    project_id=args.project,
                    model=args.model,
                    max_concurrent=args.concurrent,
                )
            else:
                run_extraction(
                    screenplay=screenplay,
                    project_id=args.project,
                    model=args.model,
                    max_concurrent=args.concurrent,
                    verbose=args.verbose,
                )
        else:
            # 从项目数据库加载剧本
            if args.stream:
                run_stream_from_project(
                    project_id=args.project,
                    model=args.model,
                    max_concurrent=args.concurrent,
                )
            else:
                run_from_project(
                    project_id=args.project,
                    model=args.model,
                    max_concurrent=args.concurrent,
                    verbose=args.verbose,
                )
    except KeyboardInterrupt:
        print("\n\n⚠️ 用户中断")
    except Exception as e:
        print(f"\n❌ 执行失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


def create_demo_project() -> str:
    """创建临时测试项目"""
    try:
        from backend.db_tools.project_tools import create_project
        from .prompts import DEMO_SCREENPLAY
        import re
        import json
        
        # 使用 db_tools 创建项目
        result = create_project.invoke({
            "name": "场景提取测试项目",
            "description": "自动创建的临时测试项目",
            "source_content": DEMO_SCREENPLAY,
        })
        
        # 尝试解析 JSON 结果
        try:
            data = json.loads(result)
            if data.get("success") and data.get("project_id"):
                return data["project_id"]
        except json.JSONDecodeError:
            pass
        
        # 从结果中解析 project_id (UUID 格式)
        match = re.search(r'UUID:\s*([a-f0-9-]+)', result)
        if match:
            return match.group(1)
        
        # 尝试其他格式
        match = re.search(r'"project_id":\s*"([a-f0-9-]+)"', result)
        if match:
            return match.group(1)
        
        print(f"⚠️ 无法解析项目ID: {result}")
        return None
            
    except Exception as e:
        print(f"⚠️ 创建项目失败: {e}")
        import traceback
        traceback.print_exc()
        return None


def run_extraction(
    screenplay: str,
    project_id: str,
    model: str = None,
    max_concurrent: int = 5,
    verbose: bool = True,
):
    """执行非流式提取"""
    from .agent import extract_scenes
    
    result = extract_scenes(
        screenplay=screenplay,
        project_id=project_id,
        model=model,
        max_concurrent=max_concurrent,
        verbose=verbose,
    )
    
    print()
    print("=" * 60)
    print("📊 提取结果")
    print("=" * 60)
    
    if result.get("success"):
        print(f"   ✅ 成功")
        print(f"   场景数量: {result.get('scenes_count', 0)}")
        print(f"   镜头角度: {result.get('total_angles', 0)}")
        print(f"   场景 IDs: {result.get('scene_ids', [])}")
    else:
        print(f"   ❌ 失败: {result.get('error', '未知错误')}")
    
    print("=" * 60)


def run_stream_extraction(
    screenplay: str,
    project_id: str,
    model: str = None,
    max_concurrent: int = 5,
):
    """执行流式提取"""
    from .agent import extract_scenes_stream
    
    gen = extract_scenes_stream(
        screenplay=screenplay,
        project_id=project_id,
        model=model,
        max_concurrent=max_concurrent,
    )
    
    result = None
    try:
        while True:
            chunk = next(gen)
            print(chunk, end="", flush=True)
    except StopIteration as e:
        result = e.value if hasattr(e, 'value') else None
    
    if result:
        print()
        print("📊 最终结果:")
        print(f"   成功: {result.get('success')}")
        print(f"   场景: {result.get('scenes_count', 0)}")
        print(f"   角度: {result.get('total_angles', 0)}")


def run_from_project(
    project_id: str,
    model: str = None,
    max_concurrent: int = 5,
    verbose: bool = True,
):
    """从项目执行非流式提取"""
    from .agent import extract_scenes_from_project
    
    result = extract_scenes_from_project(
        project_id=project_id,
        model=model,
        max_concurrent=max_concurrent,
        verbose=verbose,
    )
    
    print()
    print("=" * 60)
    print("📊 提取结果")
    print("=" * 60)
    
    if result.get("success"):
        print(f"   ✅ 成功")
        print(f"   场景数量: {result.get('scenes_count', 0)}")
        print(f"   镜头角度: {result.get('total_angles', 0)}")
    else:
        print(f"   ❌ 失败: {result.get('error', '未知错误')}")
    
    print("=" * 60)


def run_stream_from_project(
    project_id: str,
    model: str = None,
    max_concurrent: int = 5,
):
    """从项目执行流式提取"""
    from .agent import extract_scenes_from_project_stream
    
    gen = extract_scenes_from_project_stream(
        project_id=project_id,
        model=model,
        max_concurrent=max_concurrent,
    )
    
    result = None
    try:
        while True:
            chunk = next(gen)
            print(chunk, end="", flush=True)
    except StopIteration as e:
        result = e.value if hasattr(e, 'value') else None
    
    if result:
        print()
        print("📊 最终结果:")
        print(f"   成功: {result.get('success')}")
        print(f"   场景: {result.get('scenes_count', 0)}")
        print(f"   角度: {result.get('total_angles', 0)}")


if __name__ == "__main__":
    main()

