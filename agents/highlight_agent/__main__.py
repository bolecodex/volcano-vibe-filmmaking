"""
🌟 HighlightAgent 命令行入口

使用方法:
    python -m agents.highlight_agent <文件路径>
    python -m agents.highlight_agent --content "小说内容..."
"""

import argparse
import sys
import json

from .agent import HighlightAgent


def main():
    parser = argparse.ArgumentParser(
        description="小说亮点分析 Agent - 生成内容梗概和剧本亮点"
    )
    parser.add_argument(
        "file",
        nargs="?",
        help="小说/剧本文件路径"
    )
    parser.add_argument(
        "--content",
        "-c",
        type=str,
        help="直接传入小说/剧本内容"
    )
    parser.add_argument(
        "--model",
        "-m",
        type=str,
        default=None,
        help="使用的模型名称"
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default=None,
        help="输出文件路径"
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="输出 JSON 格式"
    )
    parser.add_argument(
        "--quiet",
        "-q",
        action="store_true",
        help="静默模式，不输出日志"
    )
    
    args = parser.parse_args()
    
    # 检查输入
    if not args.file and not args.content:
        parser.print_help()
        print("\n错误: 请提供文件路径或 --content 参数")
        sys.exit(1)
    
    # 创建 Agent
    agent = HighlightAgent(
        model=args.model,
        verbose=not args.quiet
    )
    
    # 分析
    if args.content:
        result = agent.analyze_content(args.content)
    else:
        result = agent.analyze_file(args.file)
    
    if not result.get("success"):
        print(f"\n❌ 分析失败: {result.get('error')}")
        sys.exit(1)
    
    # 输出结果
    if args.json:
        print(json.dumps(result.get("analysis"), ensure_ascii=False, indent=2))
    else:
        print("\n" + "=" * 60)
        print("📋 分析结果")
        print("=" * 60)
        print(result.get("formatted_output", ""))
    
    # 保存结果
    if args.output:
        save_result = agent.save_result(args.output)
        if save_result.get("success"):
            print(f"\n💾 结果已保存到: {save_result['output_file']}")
        else:
            print(f"\n⚠️ 保存失败: {save_result.get('error')}")


if __name__ == "__main__":
    main()

