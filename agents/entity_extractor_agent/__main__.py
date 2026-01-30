# -*- coding: utf-8 -*-
"""
CLI 入口

使用: python -m agents.entity_extractor_agent --file novel.md
"""

import argparse
import sys
from pathlib import Path

from agents.entity_extractor_agent.agent import EntityExtractorAgent


def main():
    parser = argparse.ArgumentParser(
        description="从小说中提取角色和道具"
    )
    parser.add_argument(
        "--file", "-f",
        type=str,
        help="小说文件路径"
    )
    parser.add_argument(
        "--project", "-p",
        type=str,
        default=None,
        help="项目 UUID"
    )
    parser.add_argument(
        "--style", "-s",
        type=str,
        default=None,
        help="风格提示词"
    )
    parser.add_argument(
        "--model", "-m",
        type=str,
        default=None,
        help="模型名称"
    )
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="不保存到数据库"
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="安静模式"
    )
    
    args = parser.parse_args()
    
    if not args.file:
        parser.print_help()
        sys.exit(1)
    
    file_path = Path(args.file)
    if not file_path.exists():
        print(f"❌ 文件不存在: {file_path}")
        sys.exit(1)
    
    agent = EntityExtractorAgent(
        project_id=args.project,
        model=args.model,
        verbose=not args.quiet,
        auto_save=not args.no_save,
    )
    
    result = agent.extract_from_file(
        str(file_path),
        style_prompt=args.style,
    )
    
    if result.get("success"):
        print("\n" + agent.get_formatted_output())
        
        if args.project and not args.no_save:
            print(f"\n[SAVE] 已保存到项目: {args.project}")
    else:
        print(f"\n❌ 提取失败: {result.get('error')}")
        sys.exit(1)


if __name__ == "__main__":
    main()

