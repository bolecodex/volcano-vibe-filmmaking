"""
[QUEUE] ProjectSummaryAgent 命令行入口

使用方法:
    python -m agents.project_summary_agent <project_id>
    python -m agents.project_summary_agent --content "小说内容..."
    python -m agents.project_summary_agent --file novel.txt
"""

import argparse
import sys
import json

from .agent import ProjectSummaryAgent


def main():
    parser = argparse.ArgumentParser(
        description="项目概要提取 Agent - 从小说内容提取项目信息和元数据"
    )
    parser.add_argument(
        "project_id",
        nargs="?",
        help="项目ID（UUID）"
    )
    parser.add_argument(
        "--content",
        "-c",
        type=str,
        help="直接传入小说/剧本内容"
    )
    parser.add_argument(
        "--file",
        "-f",
        type=str,
        help="从文件读取内容"
    )
    parser.add_argument(
        "--model",
        "-m",
        type=str,
        default=None,
        help="使用的模型名称"
    )
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="不保存到数据库"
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
    if not args.project_id and not args.content and not args.file:
        parser.print_help()
        print("\n错误: 请提供项目ID、--content 或 --file 参数")
        sys.exit(1)
    
    # 创建 Agent
    agent = ProjectSummaryAgent(
        model=args.model,
        verbose=not args.quiet
    )
    
    # 处理
    if args.content:
        result = agent.analyze_content(args.content)
    elif args.file:
        try:
            with open(args.file, 'r', encoding='utf-8') as f:
                content = f.read()
            result = agent.analyze_content(content)
        except Exception as e:
            print(f"\n❌ 读取文件失败: {e}")
            sys.exit(1)
    else:
        result = agent.run(args.project_id, save_to_db=not args.no_save)
    
    if not result.get("success"):
        print(f"\n❌ 处理失败: {result.get('error')}")
        sys.exit(1)
    
    # 输出结果
    if args.json:
        output = {
            "success": True,
            "project": result.get("project"),
            "meta": result.get("meta"),
        }
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        print("\n" + "=" * 60)
        print("[QUEUE] 提取结果")
        print("=" * 60)
        print(result.get("formatted_output", ""))


if __name__ == "__main__":
    main()

