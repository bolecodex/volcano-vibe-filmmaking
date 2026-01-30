"""
📚 NovelAnalyzerOrchestrator 命令行入口 (重构版)

使用方式:
    # 通过项目ID分析
    python -m agents.novel_analyzer --project-id xxx-xxx-xxx
    
    # 通过文件创建项目并分析
    python -m agents.novel_analyzer test_novels/no1.md
    
    # 流式输出（推荐使用 -u 参数强制无缓冲输出以实时显示）
    python -u -m agents.novel_analyzer --project-id xxx -s
    
    # 安静模式（只显示进度和结果，不显示详细日志）
    python -u -m agents.novel_analyzer --project-id xxx -s -q
"""

import argparse
import sys
from pathlib import Path

from .agent import NovelAnalyzerOrchestrator, analyze_novel_stream


def main():
    parser = argparse.ArgumentParser(
        description="小说分析编排 Agent - 分析项目概要、实体、场景分镜"
    )
    parser.add_argument(
        "file_path",
        type=str,
        nargs="?",
        default=None,
        help="小说文件路径（可选，如果提供则创建项目并分析）"
    )
    parser.add_argument(
        "--project-id", "-p",
        type=str,
        default=None,
        help="项目 UUID（用于分析已存在的项目）"
    )
    parser.add_argument(
        "--model", "-m",
        type=str,
        default=None,
        help="指定使用的模型"
    )
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="禁用保存到数据库"
    )
    parser.add_argument(
        "--streaming", "-s",
        action="store_true",
        help="启用流式输出"
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="安静模式，减少输出"
    )
    
    args = parser.parse_args()
    
    # 检查参数
    if not args.project_id and not args.file_path:
        print("❌ 请提供 --project-id 或文件路径")
        parser.print_help()
        sys.exit(1)
    
    project_id = args.project_id
    
    # 如果提供了文件路径，创建项目
    if args.file_path and not args.project_id:
        file_path = Path(args.file_path)
        if not file_path.exists():
            print(f"❌ 文件不存在: {file_path}")
            sys.exit(1)
        
        print(f"📖 从文件创建项目: {file_path}")
        project_id = create_project_from_file(str(file_path))
        
        if not project_id:
            print("❌ 创建项目失败")
            sys.exit(1)
        
        print(f"[OK] 项目已创建: {project_id}")
    
    # 流式输出或普通输出
    if args.streaming:
        print(f"\n📖 开始流式分析项目: {project_id}\n", flush=True)
        
        # 追踪是否在输出 token
        in_token_stream = False
        
        for event in analyze_novel_stream(
            project_id=project_id,
            model=args.model,
            verbose=not args.quiet,
            save_to_db=not args.no_save,
        ):
            event_type = event.get("type")
            data = event.get("data", {})
            
            if event_type == "token":
                # 实时输出 LLM 生成的 token
                token = data.get("token", "")
                if token:
                    if not in_token_stream:
                        print("\n💬 ", end="", flush=True)
                        in_token_stream = True
                    print(token, end="", flush=True)
            elif event_type == "progress":
                if in_token_stream:
                    print("\n", flush=True)
                    in_token_stream = False
                print(f"[CHART] [{data.get('phase')}] {data.get('progress')}% - {data.get('message')}", flush=True)
            elif event_type == "phase_start":
                if in_token_stream:
                    print("\n", flush=True)
                    in_token_stream = False
                print(f"\n[START] 开始阶段: {data.get('phase')} - {data.get('message')}", flush=True)
            elif event_type == "phase_complete":
                if in_token_stream:
                    print("\n", flush=True)
                    in_token_stream = False
                print(f"[OK] 阶段完成: {data.get('phase')}", flush=True)
            elif event_type == "log":
                if not args.quiet:
                    if in_token_stream:
                        print("\n", flush=True)
                        in_token_stream = False
                    print(f"   {data.get('message')}", flush=True)
            elif event_type == "complete":
                if in_token_stream:
                    print("\n", flush=True)
                    in_token_stream = False
                result = data
                print_result_summary(result)
            elif event_type == "error":
                if in_token_stream:
                    print("\n", flush=True)
                print(f"❌ 错误: {data.get('error')}", flush=True)
                sys.exit(1)
    else:
        # 普通同步执行
        print(f"\n📖 开始分析项目: {project_id}\n")
        
        orchestrator = NovelAnalyzerOrchestrator(
            model=args.model,
            verbose=not args.quiet,
            save_to_db=not args.no_save,
        )
        
        result = orchestrator.run(project_id)
        
        if not result.get("success"):
            print(f"\n❌ 分析失败: {result.get('error')}")
            sys.exit(1)
        
        print_result_summary(result)
    
    print("\n[OK] 完成!")


def create_project_from_file(file_path: str) -> str:
    """从文件创建项目"""
    try:
        import json
        from backend.db_tools.base_tools import get_db_session, now_datetime
        from backend.db_tools.project_tools import create_project
        
        # 读取文件内容
        content = Path(file_path).read_text(encoding="utf-8")
        file_name = Path(file_path).stem
        
        # 创建项目
        result = create_project.invoke({
            "name": file_name,
            "source_content": content,
            "source_file": file_path,
        })
        
        # 解析返回的 JSON 格式结果
        try:
            result_data = json.loads(result)
            if result_data.get("success"):
                return result_data.get("project_id")
            else:
                print(f"创建项目失败: {result_data.get('error')}")
                return None
        except json.JSONDecodeError:
            # 兼容旧格式（如果还有的话）
            import re
            match = re.search(r'UUID:\s*([a-f0-9-]+)', result)
            if match:
                return match.group(1)
            return None
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"创建项目失败: {e}")
        return None


def print_result_summary(result: dict):
    """打印结果摘要"""
    print("\n" + "=" * 60)
    print("[CHART] 分析摘要:")
    print("=" * 60)
    
    summary = result.get("summary") or {}
    entities = result.get("entities") or {}
    scene_shots = result.get("scene_shots") or {}
    
    print(f"  [QUEUE] 名称: {summary.get('name', '未知')}")
    print(f"  [QUEUE] 类型: {summary.get('genre', '未知')}")
    print(f"  🎨 基调: {summary.get('tone', '未分析')}")
    print(f"  🕐 时代: {summary.get('era', '未知')}")
    print(f"  👤 角色数: {entities.get('characters_count', 0)}")
    print(f"  🗡️ 道具数: {entities.get('items_count', 0)}")
    print(f"  🎬 场景数: {scene_shots.get('total_scenes', 0)}")
    print(f"  📷 分镜数: {scene_shots.get('total_shots', 0)}")
    
    if result.get("errors"):
        print(f"\n[WARN]️ 警告: {len(result['errors'])} 个错误")
        for err in result["errors"]:
            print(f"  - {err}")
    
    # 打印格式化输出
    formatted_output = result.get("formatted_output", "")
    if formatted_output:
        print("\n" + "-" * 60)
        print(formatted_output)


if __name__ == "__main__":
    main()
