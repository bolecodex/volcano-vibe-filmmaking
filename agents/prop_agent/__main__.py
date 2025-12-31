"""
🎭 PropAgent 命令行入口

使用示例:
    # 从项目加载
    python -m agents.prop_agent --work-dir ./output --style "水墨画"
    
    # 从文本文件加载
    python -m agents.prop_agent --input novel.txt --style "赛博朋克"
"""

import argparse
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        description="道具提取与生图提示词生成 Agent"
    )
    parser.add_argument(
        "--work-dir", "-w",
        type=str,
        help="工作目录路径（包含已分割的章节）"
    )
    parser.add_argument(
        "--input", "-i",
        type=str,
        help="输入文本文件路径"
    )
    parser.add_argument(
        "--style", "-s",
        type=str,
        required=True,
        help="画风，如：水墨画、赛博朋克、日系动漫"
    )
    parser.add_argument(
        "--model", "-m",
        type=str,
        help="使用的模型名称"
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="安静模式，只输出结果"
    )
    
    args = parser.parse_args()
    
    # 验证参数
    if not args.work_dir and not args.input:
        print("错误: 必须指定 --work-dir 或 --input")
        sys.exit(1)
    
    from .agent import PropAgent
    
    # 创建 Agent
    agent = PropAgent(
        work_dir=args.work_dir,
        model=args.model,
        verbose=not args.quiet
    )
    
    # 处理
    if args.input:
        # 从文件读取文本
        input_path = Path(args.input)
        if not input_path.exists():
            print(f"错误: 文件不存在: {args.input}")
            sys.exit(1)
        
        text = input_path.read_text(encoding="utf-8")
        result = agent.process_text(text=text, style=args.style)
    else:
        result = agent.process(style=args.style)
    
    # 输出结果
    if result["success"]:
        print("\n" + "=" * 60)
        print("📋 生成的提示词:")
        print("=" * 60)
        print(result["output"])
    else:
        print(f"❌ 处理失败: {result.get('error', '未知错误')}")
        sys.exit(1)


if __name__ == "__main__":
    main()
