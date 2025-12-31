"""
风格提示词生成 Agent - 命令行入口

使用方法:
    python -m agents.style_prompt_agent <novel_file>
    
示例:
    python -m agents.style_prompt_agent test_novels/no1.md
    python -m agents.style_prompt_agent test_novels/no1.md --output style_output.md
    python -m agents.style_prompt_agent test_novels/no1.md --model gpt-4o
"""

import argparse
import sys
from pathlib import Path

from .agent import StylePromptAgent


def main():
    parser = argparse.ArgumentParser(
        description="根据小说内容生成美术风格提示词",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    python -m agents.style_prompt_agent test_novels/no1.md
    python -m agents.style_prompt_agent test_novels/no1.md --output style.md
    python -m agents.style_prompt_agent test_novels/no1.md --model gpt-4o --quiet
        """,
    )
    
    parser.add_argument(
        "novel_file",
        type=str,
        help="小说文件路径 (支持 .txt, .md 格式)",
    )
    
    parser.add_argument(
        "-o", "--output",
        type=str,
        default=None,
        help="输出文件路径 (可选，默认仅打印到终端)",
    )
    
    parser.add_argument(
        "-m", "--model",
        type=str,
        default=None,
        help="指定使用的 LLM 模型 (可选)",
    )
    
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="安静模式，减少输出",
    )
    
    args = parser.parse_args()
    
    # 检查文件是否存在
    novel_path = Path(args.novel_file)
    if not novel_path.exists():
        print(f"❌ 错误: 文件不存在 - {args.novel_file}")
        sys.exit(1)
    
    # 创建 Agent
    verbose = not args.quiet
    agent = StylePromptAgent(model=args.model, verbose=verbose)
    
    # 处理文件
    result = agent.process_file(str(novel_path))
    
    if not result.get("success"):
        print(f"\n❌ 处理失败: {result.get('error')}")
        sys.exit(1)
    
    # 输出结果
    if not verbose:
        print("\n" + "=" * 60)
        print("📋 生成结果:")
        print("=" * 60)
        print(result["formatted_output"])
    
    # 保存到文件
    if args.output:
        save_result = agent.save_result(args.output)
        if save_result.get("success"):
            print(f"\n💾 结果已保存到: {args.output}")
        else:
            print(f"\n⚠️ 保存失败: {save_result.get('error')}")
    
    print("\n✅ 处理完成!")


if __name__ == "__main__":
    main()

