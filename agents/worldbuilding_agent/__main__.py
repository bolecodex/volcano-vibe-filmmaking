"""
🌍 世界观构建Agent命令行入口

用法:
    python -m agents.worldbuilding_agent [options] [work_dir]

示例:
    # 分析当前目录下的项目
    python -m agents.worldbuilding_agent
    
    # 分析指定目录的项目
    python -m agents.worldbuilding_agent ./my_novel_project
    
    # 使用直接模式（更快）
    python -m agents.worldbuilding_agent --direct ./my_novel_project
    
    # 指定模型
    python -m agents.worldbuilding_agent --model gpt-4o ./my_novel_project
    
    # 指定每组章节数
    python -m agents.worldbuilding_agent --chapters-per-group 5 ./my_novel_project
"""

import argparse
import json
import sys
import traceback
from pathlib import Path

# 立即输出，确保能看到程序启动
print("[DEBUG] 🚀 世界观构建Agent 启动中...", flush=True)


def main():
    print("[DEBUG] 进入 main() 函数", flush=True)
    parser = argparse.ArgumentParser(
        description="世界观构建 Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s                              # 分析当前目录
  %(prog)s ./my_novel_project           # 分析指定目录
  %(prog)s --direct ./my_novel_project  # 使用直接模式
  %(prog)s --model gpt-4o               # 使用指定模型
        """
    )
    
    parser.add_argument(
        "work_dir",
        nargs="?",
        default=".",
        help="项目工作目录（默认: 当前目录）"
    )
    
    parser.add_argument(
        "--model",
        "-m",
        default=None,
        help="使用的模型名称（默认: 使用环境配置）"
    )
    
    parser.add_argument(
        "--direct",
        "-d",
        action="store_true",
        help="使用直接模式（跳过 Agent 决策，更快）"
    )
    
    parser.add_argument(
        "--chapters-per-group",
        "-g",
        type=int,
        default=10,
        help="每组章节数（默认: 10）"
    )
    
    parser.add_argument(
        "--quiet",
        "-q",
        action="store_true",
        help="安静模式，减少输出"
    )
    
    parser.add_argument(
        "--output",
        "-o",
        default=None,
        help="输出结果到指定 JSON 文件"
    )
    
    print("[DEBUG] 解析命令行参数...", flush=True)
    args = parser.parse_args()
    print(f"[DEBUG] 参数: work_dir={args.work_dir}, direct={args.direct}, model={args.model}", flush=True)
    
    # 检查工作目录
    work_dir = Path(args.work_dir).resolve()
    print(f"[DEBUG] 解析后的工作目录: {work_dir}", flush=True)
    
    if not work_dir.exists():
        print(f"❌ 错误: 目录不存在: {work_dir}", flush=True)
        sys.exit(1)
    print(f"[DEBUG] 目录存在 ✓", flush=True)
    
    # 导入必要的模块
    print("[DEBUG] 开始导入模块...", flush=True)
    try:
        print("[DEBUG]   导入 WorldbuildingAgent...", flush=True)
        from agents.worldbuilding_agent import WorldbuildingAgent
        print("[DEBUG]   导入 OutputManager...", flush=True)
        from schemas import OutputManager
        print("[DEBUG] 模块导入完成 ✓", flush=True)
    except ImportError as e:
        print(f"❌ 导入错误: {e}", flush=True)
        print(f"[DEBUG] 完整错误信息:\n{traceback.format_exc()}", flush=True)
        print("请确保在项目根目录运行，且已安装所有依赖", flush=True)
        sys.exit(1)
    
    # 创建输出管理器
    print(f"[DEBUG] 创建 OutputManager...", flush=True)
    output_manager = OutputManager(str(work_dir))
    print(f"[DEBUG] OutputManager 创建完成, is_initialized={output_manager.is_initialized}", flush=True)
    
    if not output_manager.is_initialized:
        print(f"❌ 错误: 项目未初始化", flush=True)
        print(f"   请先使用 ChapterSplitterAgent 分割章节", flush=True)
        sys.exit(1)
    
    # 创建 Agent
    print(f"\n🌍 世界观构建 Agent", flush=True)
    print(f"   工作目录: {work_dir}", flush=True)
    print(f"   模型: {args.model or '默认'}", flush=True)
    print(f"   每组章节数: {args.chapters_per_group}", flush=True)
    print(f"   模式: {'直接模式' if args.direct else 'Agent 模式'}", flush=True)
    print(flush=True)
    
    print("[DEBUG] 创建 WorldbuildingAgent...", flush=True)
    try:
        agent = WorldbuildingAgent(
            output_manager=output_manager,
            model=args.model,
            verbose=not args.quiet,
            chapters_per_group=args.chapters_per_group
        )
        print("[DEBUG] Agent 创建完成 ✓", flush=True)
    except Exception as e:
        print(f"❌ Agent 创建失败: {e}", flush=True)
        print(f"[DEBUG] 完整错误信息:\n{traceback.format_exc()}", flush=True)
        sys.exit(1)
    
    # 执行分析
    print(f"[DEBUG] 开始执行分析 (模式: {'直接' if args.direct else 'Agent'})...", flush=True)
    try:
        if args.direct:
            result = agent.process_direct()
        else:
            result = agent.process()
        print(f"[DEBUG] 分析执行完成", flush=True)
    except Exception as e:
        print(f"❌ 分析执行失败: {e}", flush=True)
        print(f"[DEBUG] 完整错误信息:\n{traceback.format_exc()}", flush=True)
        sys.exit(1)
    
    # 输出结果
    if result.get("success"):
        print("\n" + "=" * 60)
        print("✅ 分析完成！")
        print("=" * 60)
        
        summary = agent.get_summary()
        if summary.get("has_result"):
            result_info = summary.get("result", {})
            print(f"\n📊 结果摘要:")
            print(f"   小说类型: {summary.get('detected_novel_type', '未知')}")
            print(f"   势力数: {result_info.get('factions_count', 0)}")
            print(f"   地点数: {result_info.get('locations_count', 0)}")
            print(f"   物品数: {result_info.get('artifacts_count', 0)}")
            print(f"   生物数: {result_info.get('creatures_count', 0)}")
            print(f"   力量等级数: {result_info.get('power_levels_count', 0)}")
            print(f"   历史事件数: {result_info.get('historical_events_count', 0)}")
            print(f"   美学关键词数: {result_info.get('visual_keywords_count', 0)}")
        
        # 保存到指定文件
        if args.output:
            output_path = Path(args.output)
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2, default=str)
            print(f"\n💾 结果已保存到: {output_path}")
    else:
        print("\n" + "=" * 60)
        print(f"❌ 分析失败: {result.get('error', '未知错误')}")
        print("=" * 60)
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[DEBUG] 用户中断", flush=True)
        sys.exit(130)
    except Exception as e:
        print(f"\n❌ 未捕获的异常: {e}", flush=True)
        print(f"[DEBUG] 完整错误信息:\n{traceback.format_exc()}", flush=True)
        sys.exit(1)

