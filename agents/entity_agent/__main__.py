"""
EntityAgent 命令行入口

使用示例:
    python -m agents.entity_agent --file test_novels/no1.md --output ./output
    python -m agents.entity_agent --file test_novels/no1.md --style "暗黑、压抑的写实风格"
"""

import argparse
import json
import sys
from pathlib import Path

from .agent import EntityAgent


def main():
    parser = argparse.ArgumentParser(
        description="从小说中提取角色和场景实体"
    )
    parser.add_argument(
        "--file", "-f",
        type=str,
        required=True,
        help="小说文件路径"
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default="./output",
        help="输出目录 (默认: ./output)"
    )
    parser.add_argument(
        "--style", "-s",
        type=str,
        default=None,
        help="画风设定 (默认使用完整的风格描述)"
    )
    parser.add_argument(
        "--model", "-m",
        type=str,
        default=None,
        help="LLM 模型名称 (可选)"
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="安静模式，减少输出"
    )
    
    args = parser.parse_args()
    
    # 检查文件是否存在
    if not Path(args.file).exists():
        print(f"错误: 文件不存在: {args.file}")
        sys.exit(1)
    
    # 创建 Agent
    agent = EntityAgent(
        model=args.model,
        style=args.style,
        verbose=not args.quiet
    )
    
    # 提取实体
    result = agent.extract_from_file(args.file)
    
    if not result.get("success"):
        print(f"错误: {result.get('error')}")
        sys.exit(1)
    
    # 保存结果
    save_result = agent.save_results(output_dir=args.output)
    
    if save_result.get("success"):
        print(f"\n✅ 结果已保存:")
        print(f"   - 角色: {save_result.get('characters_file')}")
        print(f"   - 场景: {save_result.get('scenes_file')}")
    else:
        print(f"错误: {save_result.get('error')}")
        sys.exit(1)
    
    # 输出统计
    print(f"\n📊 提取统计:")
    print(f"   - 角色数量: {result.get('character_count', 0)}")
    print(f"   - 场景数量: {result.get('scene_count', 0)}")


if __name__ == "__main__":
    main()

