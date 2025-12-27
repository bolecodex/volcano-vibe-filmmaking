"""
💻 命令行入口和便捷函数

提供：
- organize_novel: 便捷函数
- main: 命令行入口
"""

import sys
from typing import Optional, Dict, Any

from .agent import ChapterSplitterAgent


def organize_novel(
    input_source: str,
    work_dir: str = "./data/chapters",
    project_name: Optional[str] = None,
    quick_mode: bool = True,
    verbose: bool = True
) -> Dict[str, Any]:
    """
    分割小说章节的便捷函数
    
    Args:
        input_source: 输入源（文件路径或纯文本）
        work_dir: 工作目录
        project_name: 项目名称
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
    agent = ChapterSplitterAgent(
        work_dir=work_dir,
        verbose=verbose
    )
    
    # 确定项目名称
    if project_name is None:
        # 从输入源推断项目名称
        from pathlib import Path
        if Path(input_source).exists():
            project_name = Path(input_source).stem
        else:
            project_name = "novel"
    
    if quick_mode:
        return agent.process_quick(novel_file=input_source, project_name=project_name)
    else:
        return agent.process(novel_file=input_source, project_name=project_name)


def main():
    """命令行入口"""
    if len(sys.argv) < 2:
        print("📖 小说章节分割 Agent")
        print("=" * 40)
        print("\n用法: python -m agents.splitter_agent <输入源> [项目名称] [选项]")
        print("\n输入源可以是:")
        print("  - 单个文件: novel.txt")
        print("  - 多个文件: part1.txt,part2.txt")
        print("  - 目录: ./chapters/")
        print("\n选项:")
        print("  --agent   使用 Agent 模式（默认使用快速模式）")
        print("  --quiet   静默模式")
        print("\n示例:")
        print("  python -m agents.splitter_agent novel.txt my_novel")
        print("  python -m agents.splitter_agent novel.txt my_novel --agent")
        sys.exit(0)
    
    input_source = sys.argv[1]
    project_name = None
    quick_mode = True
    verbose = True
    
    for arg in sys.argv[2:]:
        if arg == "--agent":
            quick_mode = False
        elif arg == "--quiet":
            verbose = False
        elif not arg.startswith("--"):
            project_name = arg
    
    result = organize_novel(
        input_source=input_source,
        project_name=project_name,
        quick_mode=quick_mode,
        verbose=verbose
    )
    
    if not result["success"]:
        print(f"\n❌ 处理失败: {result.get('error', '未知错误')}")
        sys.exit(1)


if __name__ == "__main__":
    main()

