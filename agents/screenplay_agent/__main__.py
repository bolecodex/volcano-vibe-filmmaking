"""
剧本改编 Agent - 命令行入口

使用方法:
    python -m agents.screenplay_agent <project_id> [--requirements "改编要求"]
    
示例:
    python -m agents.screenplay_agent abc-123-def
    python -m agents.screenplay_agent abc-123-def --requirements "电影风格，突出悬疑氛围"
    python -m agents.screenplay_agent abc-123-def --output screenplay.md
    python -m agents.screenplay_agent abc-123-def --stream  # 流式输出
"""

import argparse
import sys
from pathlib import Path

from .agent import convert_novel_to_screenplay, convert_novel_to_screenplay_stream


def main():
    parser = argparse.ArgumentParser(
        description="将小说改编为标准剧本格式",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    python -m agents.screenplay_agent abc-123-def
    python -m agents.screenplay_agent abc-123-def --requirements "电影风格"
    python -m agents.screenplay_agent abc-123-def --output screenplay.md --no-save
        """,
    )
    
    parser.add_argument(
        "project_id",
        type=str,
        help="项目 UUID",
    )
    
    parser.add_argument(
        "-r", "--requirements",
        type=str,
        default="按照电影剧本风格改编，保持原作精髓，突出戏剧冲突",
        help="改编要求/风格说明",
    )
    
    parser.add_argument(
        "-o", "--output",
        type=str,
        default=None,
        help="输出文件路径（可选）",
    )
    
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="不保存到数据库",
    )
    
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="安静模式",
    )
    
    parser.add_argument(
        "-s", "--stream",
        action="store_true",
        help="流式输出模式",
    )
    
    args = parser.parse_args()
    
    print("\n" + "=" * 60)
    print("🎬 ScreenplayAgent - 小说剧本改编")
    print("=" * 60)
    
    # 流式输出模式
    if args.stream:
        print(f"\n[START] 流式输出模式")
        print("=" * 60 + "\n")
        
        collected_chunks = []
        gen = convert_novel_to_screenplay_stream(
            project_id=args.project_id,
            adaptation_requirements=args.requirements,
            verbose=not args.quiet,
        )
        
        try:
            for chunk in gen:
                print(chunk, end="", flush=True)
                collected_chunks.append(chunk)
        except StopIteration as e:
            # Generator 返回的最终结果
            result = e.value if e.value else {}
        
        screenplay = "".join(collected_chunks)
        
        # 保存到文件
        if args.output:
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(screenplay, encoding="utf-8")
            print(f"\n\n[SAVE] 剧本已保存到: {args.output}")
        
        print("\n\n[OK] 流式输出完成!")
        return
    
    # 非流式模式
    result = convert_novel_to_screenplay(
        project_id=args.project_id,
        adaptation_requirements=args.requirements,
        save_to_db=not args.no_save,
        verbose=not args.quiet,
    )
    
    if not result["success"]:
        print(f"\n❌ 错误: {result['error']}")
        sys.exit(1)
    
    # 输出剧本
    print("\n" + "=" * 60)
    print("📄 生成的剧本:")
    print("=" * 60)
    print(result["screenplay"])
    
    # 保存到文件
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(result["screenplay"], encoding="utf-8")
        print(f"\n[SAVE] 剧本已保存到: {args.output}")
    
    print("\n[OK] 完成!")


if __name__ == "__main__":
    main()
