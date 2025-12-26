"""
🎬 Screenplay Agent 命令行入口

用法:
    # 直接运行模块
    python -m agents.screenplay_agent --work-dir /path/to/project
    
    # 指定参数
    python -m agents.screenplay_agent \\
        --work-dir /path/to/project \\
        --episodes 12 \\
        --duration 24 \\
        --style condensed
    
    # 使用 DeepAgent 模式
    python -m agents.screenplay_agent \\
        --work-dir /path/to/project \\
        --use-agent
"""

import argparse
import json
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        description="🎬 剧本编剧 Agent - 将小说转换为动漫剧本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 基础用法
  python -m agents.screenplay_agent --work-dir ./my_novel_project
  
  # 指定配置
  python -m agents.screenplay_agent \\
      --work-dir ./my_novel_project \\
      --episodes 12 \\
      --duration 24 \\
      --style condensed
  
  # 快速处理（高度压缩）
  python -m agents.screenplay_agent \\
      --work-dir ./my_novel_project \\
      --episodes 6 \\
      --duration 10 \\
      --style condensed
  
  # 详细扩展
  python -m agents.screenplay_agent \\
      --work-dir ./my_novel_project \\
      --episodes 24 \\
      --style expanded
        """
    )
    
    # 必需参数
    parser.add_argument(
        "--work-dir", "-w",
        type=str,
        required=True,
        help="项目工作目录路径"
    )
    
    # 配置参数
    parser.add_argument(
        "--episodes", "-e",
        type=int,
        default=12,
        help="目标集数 (默认: 12)"
    )
    parser.add_argument(
        "--duration", "-d",
        type=int,
        default=24,
        help="单集时长(分钟) (默认: 24)"
    )
    parser.add_argument(
        "--style", "-s",
        type=str,
        choices=["faithful", "condensed", "expanded", "reimagined"],
        default="condensed",
        help="改编风格 (默认: condensed)"
    )
    parser.add_argument(
        "--tone",
        type=str,
        choices=["faithful_to_source", "darker", "lighter", "balanced"],
        default="faithful_to_source",
        help="整体基调 (默认: faithful_to_source)"
    )
    parser.add_argument(
        "--pacing",
        type=str,
        choices=["fast", "moderate", "slow"],
        default="moderate",
        help="节奏偏好 (默认: moderate)"
    )
    
    # 可选功能
    parser.add_argument(
        "--no-camera-notes",
        action="store_true",
        help="不包含镜头建议"
    )
    parser.add_argument(
        "--no-music-notes",
        action="store_true",
        help="不包含配乐建议"
    )
    parser.add_argument(
        "--no-parallel",
        action="store_true",
        help="禁用并行处理"
    )
    
    # 执行模式
    parser.add_argument(
        "--use-agent",
        action="store_true",
        help="使用 DeepAgent 模式（需要安装 deepagents）"
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="指定 LLM 模型"
    )
    
    # 输出控制
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="安静模式，减少输出"
    )
    parser.add_argument(
        "--output-json",
        action="store_true",
        help="以 JSON 格式输出结果"
    )
    parser.add_argument(
        "--output-format",
        type=str,
        nargs="+",
        choices=["json", "fountain", "pdf", "fdx"],
        default=["json"],
        help="输出格式 (可多选，默认: json)。选项: json, fountain, pdf, fdx"
    )
    
    args = parser.parse_args()
    
    # 检查工作目录
    work_dir = Path(args.work_dir)
    if not work_dir.exists():
        print(f"❌ 错误: 工作目录不存在: {work_dir}", file=sys.stderr)
        sys.exit(1)
    
    # 导入模块
    try:
        from agents.screenplay_agent import ScreenplayAgent, ScreenplayConfig
    except ImportError as e:
        print(f"❌ 导入失败: {e}", file=sys.stderr)
        sys.exit(1)
    
    # 创建配置
    config = ScreenplayConfig(
        target_episodes=args.episodes,
        episode_duration=args.duration,
        adaptation_style=args.style,
        tone=args.tone,
        pacing_preference=args.pacing,
        include_camera_notes=not args.no_camera_notes,
        include_music_notes=not args.no_music_notes,
        parallel_processing=not args.no_parallel,
        output_format=args.output_format,
    )
    
    # 打印配置
    if not args.quiet:
        print("\n" + "=" * 60)
        print("🎬 剧本编剧 Agent")
        print("=" * 60)
        print(f"📁 工作目录: {work_dir}")
        print(f"📺 目标集数: {config.target_episodes}")
        print(f"⏱️  单集时长: {config.episode_duration} 分钟")
        print(f"🎨 改编风格: {config.adaptation_style}")
        print(f"🎭 整体基调: {config.tone}")
        print(f"⚡ 节奏偏好: {config.pacing_preference}")
        print("=" * 60 + "\n")
    
    # 创建 Agent
    try:
        agent = ScreenplayAgent(
            work_dir=str(work_dir),
            model=args.model,
            verbose=not args.quiet
        )
    except Exception as e:
        print(f"❌ 创建 Agent 失败: {e}", file=sys.stderr)
        sys.exit(1)
    
    # 执行处理
    try:
        result = agent.process(screenplay_config=config, use_agent=args.use_agent)
    except Exception as e:
        print(f"❌ 处理失败: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    # 输出结果
    if args.output_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if not args.quiet:
            print("\n" + "=" * 60)
            print("📊 处理结果")
            print("=" * 60)
            
            if result.get("success"):
                state = result.get("state", {})
                print(f"✅ 处理成功")
                print(f"   - 总集数: {state.get('episodes_generated', 0)}")
                print(f"   - 总场景: {state.get('total_scenes_extracted', 0)}")
                print(f"   - 处理策略: {state.get('strategy', 'N/A')}")
                print(f"   - 压缩比: {state.get('compression_ratio', 0)}")
                
                # 输出文件位置
                layer4 = result.get("result", {}).get("layer4_output", {})
                
                # 显示所有格式的文件
                screenplay_files = layer4.get("screenplay_files", {})
                if screenplay_files:
                    print(f"\n📄 生成的剧本文件:")
                    for fmt, filepath in screenplay_files.items():
                        print(f"   - {fmt.upper()} 格式: {filepath}")
                
                # 向后兼容：如果只有 screenplay_file
                if layer4.get("screenplay_file") and not screenplay_files:
                    print(f"\n📄 剧本文件: {layer4['screenplay_file']}")
                
                if layer4.get("episodes_dir"):
                    print(f"📁 分集目录: {layer4['episodes_dir']}")
            else:
                print(f"❌ 处理失败: {result.get('error', '未知错误')}")
            
            print("=" * 60)
    
    # 返回状态码
    sys.exit(0 if result.get("success") else 1)


if __name__ == "__main__":
    main()

