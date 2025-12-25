"""
💻 命令行入口和便捷函数

提供：
- organize_novel: 便捷函数
- main: 命令行入口
"""

import sys
from typing import Optional, Dict, Any

from .agent import NovelChapterAgent


def organize_novel(
    input_source: str,
    output_dir: str = "./data/chapters",
    output_subdir: Optional[str] = None,
    quick_mode: bool = True,
    verbose: bool = True
) -> Dict[str, Any]:
    """
    整理小说章节的便捷函数
    
    Args:
        input_source: 输入源（文件路径或纯文本）
        output_dir: 输出目录
        output_subdir: 输出子目录名称
        quick_mode: 是否使用快速模式（不经过 Agent 决策）
        verbose: 是否输出详细日志
        
    Returns:
        处理结果
        
    使用示例:
        # 处理单个文件
        result = organize_novel("./novel.txt")
        
        # 处理多个文件
        result = organize_novel("./part1.txt,./part2.txt")
        
        # 处理纯文本
        result = organize_novel("这是小说的内容...")
    """
    agent = NovelChapterAgent(
        output_dir=output_dir,
        verbose=verbose
    )
    
    if quick_mode:
        return agent.process_quick(input_source, output_subdir)
    else:
        return agent.process(input_source, output_subdir)


def main():
    """命令行入口"""
    if len(sys.argv) < 2:
        print("📖 小说章节整理 DeepAgent")
        print("=" * 40)
        print("\n用法: python -m agents.novel_agent <输入源> [输出子目录] [选项]")
        print("\n输入源可以是:")
        print("  - 单个文件: novel.txt")
        print("  - 多个文件: part1.txt,part2.txt")
        print("  - 目录: ./chapters/")
        print("\n选项:")
        print("  --agent   使用 Agent 模式（默认使用快速模式）")
        print("  --quiet   静默模式")
        print("\n示例:")
        print("  python -m agents.novel_agent novel.txt my_novel")
        print("  python -m agents.novel_agent novel.txt my_novel --agent")
        sys.exit(0)
    
    input_source = sys.argv[1]
    output_subdir = None
    quick_mode = True
    verbose = True
    
    for arg in sys.argv[2:]:
        if arg == "--agent":
            quick_mode = False
        elif arg == "--quiet":
            verbose = False
        elif not arg.startswith("--"):
            output_subdir = arg
    
    result = organize_novel(
        input_source=input_source,
        output_subdir=output_subdir,
        quick_mode=quick_mode,
        verbose=verbose
    )
    
    if not result["success"]:
        print(f"\n❌ 处理失败: {result.get('error', '未知错误')}")
        sys.exit(1)


if __name__ == "__main__":
    main()

