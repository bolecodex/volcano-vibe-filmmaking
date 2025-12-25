"""
🚀 CharacterAgent CLI 入口

命令行运行人物提取 Agent
"""

import argparse
import sys


def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(
        description="👤 人物信息提取 Agent - 从章节中提取角色信息",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 快速模式（推荐）
  python -m agents.character_agent ./data/chapters/dog
  
  # Agent 模式（使用 LLM 智能分析）
  python -m agents.character_agent ./data/chapters/dog --agent
  
  # 指定输出目录
  python -m agents.character_agent ./data/chapters/dog -o ./output
  
  # 使用特定模型
  python -m agents.character_agent ./data/chapters/dog --model gpt-4o
        """
    )
    
    parser.add_argument(
        "chapters_dir",
        help="章节目录路径（如: ./data/chapters/dog）"
    )
    parser.add_argument(
        "-o", "--output",
        default="./data/chapters",
        help="输出目录（默认: ./data/chapters）"
    )
    parser.add_argument(
        "--agent",
        action="store_true",
        help="使用 Agent 模式（LLM 智能分析）"
    )
    parser.add_argument(
        "--model",
        help="指定使用的模型"
    )
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="安静模式（减少输出）"
    )
    
    args = parser.parse_args()
    
    try:
        from .agent import CharacterAgent
        
        # 创建 Agent
        agent = CharacterAgent(
            output_dir=args.output,
            model=args.model,
            verbose=not args.quiet,
            chapters_dir=args.chapters_dir  # 传递章节目录以检测项目
        )
        
        # 执行处理
        if args.agent:
            print("🤖 启动 Agent 模式...")
            result = agent.process(args.chapters_dir)
        else:
            print("⚡ 启动快速模式...")
            result = agent.process_quick(args.chapters_dir)
        
        # 输出结果
        if result.get("success"):
            print("\n✅ 处理成功!")
            if "output_file" in result:
                print(f"📁 输出文件: {result['output_file']}")
            if "summary" in result:
                summary = result["summary"]
                print(f"👥 角色数量: {summary.get('total_characters', 0)}")
                print(f"🔗 关系数量: {summary.get('total_relationships', 0)}")
            return 0
        else:
            print(f"\n❌ 处理失败: {result.get('error', '未知错误')}")
            return 1
            
    except ImportError as e:
        print(f"❌ 导入错误: {e}")
        print("请确保已安装所有依赖: pip install -r requirements.txt")
        return 1
    except Exception as e:
        print(f"❌ 发生错误: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())

