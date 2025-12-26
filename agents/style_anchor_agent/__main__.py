import argparse
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="🎨 整体风格提取 Agent")
    parser.add_argument("work_dir", help="项目目录或章节目录路径")
    parser.add_argument("--agent", action="store_true", help="使用 Agent 模式")
    parser.add_argument("--model", help="指定使用的模型")
    parser.add_argument("--strategy", default="auto", help="抽样策略: auto/all")
    parser.add_argument("--max-samples", type=int, default=3, help="最大抽样章节数")
    parser.add_argument("-q", "--quiet", action="store_true", help="安静模式")

    args = parser.parse_args()

    try:
        from .agent import StyleAnchorAgent

        work_path = Path(args.work_dir).resolve()
        if work_path.name == "chapters" and work_path.parent.name == "phase1_analysis":
            work_dir = str(work_path.parent.parent)
            print(f"📂 检测到章节目录，推断项目目录: {work_dir}")
        else:
            work_dir = str(work_path)

        agent = StyleAnchorAgent(work_dir=work_dir, model=args.model, verbose=not args.quiet)

        if args.agent:
            print("🤖 启动 Agent 模式...")
            result = agent.process()
        else:
            print("⚡ 启动快速模式...")
            result = agent.process_quick(sample_strategy=args.strategy, max_samples=args.max_samples)

        if result.get("success"):
            print("\n✅ 处理成功!")
            if result.get("output_file"):
                print(f"📁 输出JSON: {result['output_file']}")
            if result.get("output_md_file"):
                print(f"📄 风格文件: {result['output_md_file']}")
            return 0

        print(f"\n❌ 处理失败: {result.get('error', '未知错误')}")
        return 1

    except Exception as e:
        print(f"❌ 发生错误: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
