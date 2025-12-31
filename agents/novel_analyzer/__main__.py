"""
📚 NovelAnalyzerOrchestrator 命令行入口

使用方式:
    python -m agents.novel_analyzer test_novels/no1.md
    python -m agents.novel_analyzer test_novels/no1.md --output output/analysis_result.md
"""

import argparse
import sys
from pathlib import Path

from .agent import NovelAnalyzerOrchestrator


def main():
    parser = argparse.ArgumentParser(
        description="小说分析编排 Agent - 分析故事梗概、美术风格、主体列表"
    )
    parser.add_argument(
        "file_path",
        type=str,
        help="小说文件路径"
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default=None,
        help="输出目录路径 (默认: ./output/novel_analysis)"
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
        help="禁用自动保存 JSON 结果"
    )
    parser.add_argument(
        "--streaming", "-s",
        action="store_true",
        help="启用流式输出（实时显示 LLM 生成的 token）"
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="安静模式，减少输出"
    )
    parser.add_argument(
        "--storyboard",
        action="store_true",
        help="启用 Phase 4 分镜生成"
    )
    
    args = parser.parse_args()
    
    # 检查文件是否存在
    file_path = Path(args.file_path)
    if not file_path.exists():
        print(f"❌ 文件不存在: {file_path}")
        sys.exit(1)
    
    # 流式输出回调
    def on_token(token: str):
        print(token, end="", flush=True)
    
    # 创建编排器
    orchestrator = NovelAnalyzerOrchestrator(
        model=args.model,
        verbose=not args.quiet,
        output_dir=args.output,
        auto_save=not args.no_save,
        streaming=args.streaming,
        on_token=on_token if args.streaming else None,
        enable_storyboard=args.storyboard
    )
    
    # 执行分析
    print(f"\n📖 开始分析: {file_path}\n")
    result = orchestrator.analyze_file(str(file_path))
    
    if not result.get("success"):
        print(f"\n❌ 分析失败: {result.get('error')}")
        sys.exit(1)
    
    # 输出结果
    formatted_output = result.get("formatted_output", "")
    saved_files = result.get("saved_files", {})
    
    if saved_files:
        print("\n💾 文件已保存:")
        for file_type, file_path in saved_files.items():
            print(f"   - {file_type}: {file_path}")
    else:
        # 打印到控制台
        print("\n" + "=" * 60)
        print(formatted_output)
    
    # 打印摘要
    print("\n" + "=" * 60)
    print("📊 分析摘要:")
    print("=" * 60)
    
    synopsis = result.get("synopsis") or {}
    art_style = result.get("art_style") or {}
    entities = result.get("entities") or {}
    
    print(f"  📋 标题: {synopsis.get('title', '未知')}")
    print(f"  📋 类型: {synopsis.get('genre', '未知')}")
    print(f"  🎨 画风: {art_style.get('base_style', '未分析')}")
    print(f"  👤 角色数: {entities.get('character_count', 0)}")
    print(f"  🏠 场景数: {entities.get('scene_count', 0)}")
    
    if result.get("errors"):
        print(f"\n⚠️ 警告: {len(result['errors'])} 个错误")
        for err in result["errors"]:
            print(f"  - {err}")
    
    print("\n✅ 完成!")


if __name__ == "__main__":
    main()

