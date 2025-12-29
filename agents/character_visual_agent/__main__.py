"""
🎨 CharacterVisualAgent CLI 入口

可以直接运行:
    python -m agents.character_visual_agent --work-dir /path/to/project
"""

import argparse
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        description="CharacterVisualAgent - 人物视觉设计 Agent"
    )
    parser.add_argument(
        "--work-dir", "-d",
        type=str,
        default=".",
        help="工作目录路径"
    )
    parser.add_argument(
        "--model", "-m",
        type=str,
        default=None,
        help="LLM 模型名称"
    )
    parser.add_argument(
        "--max-concurrency", "-c",
        type=int,
        default=10,
        help="最大并发数 (默认 10)"
    )
    parser.add_argument(
        "--prompts-only", "-p",
        action="store_true",
        help="只生成提示词，不生成图像"
    )
    parser.add_argument(
        "--types", "-t",
        type=str,
        default="protagonist,deuteragonist,antagonist,supporting",
        help="目标角色类型 (逗号分隔)"
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="静默模式"
    )
    
    args = parser.parse_args()
    
    # 检查工作目录
    work_dir = Path(args.work_dir)
    if not work_dir.exists():
        print(f"❌ 工作目录不存在: {work_dir}")
        sys.exit(1)
    
    # 导入 Agent
    from .agent import CharacterVisualAgent
    
    # 创建 Agent
    agent = CharacterVisualAgent(
        work_dir=str(work_dir),
        model=args.model,
        max_concurrency=args.max_concurrency,
        verbose=not args.quiet,
    )
    
    # 执行处理
    result = agent.process(generate_images=not args.prompts_only)
    
    if result.get("success"):
        print("\n✅ 处理完成!")
        if "result" in result:
            save_result = result["result"].get("save_result", {})
            print(f"   输出文件: {save_result.get('output_file', 'N/A')}")
            print(f"   成功角色: {save_result.get('success_count', 0)}")
    else:
        print(f"\n❌ 处理失败: {result.get('error', '未知错误')}")
        sys.exit(1)


if __name__ == "__main__":
    main()

