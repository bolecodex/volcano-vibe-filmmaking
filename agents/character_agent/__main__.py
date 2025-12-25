"""
🚀 CharacterAgent CLI 入口

命令行运行人物提取 Agent
"""

import argparse
import sys
from pathlib import Path


def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(
        description="👤 人物信息提取 Agent - 从章节中提取角色信息",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 快速模式 - 指定项目目录
  python -m agents.character_agent ./my_novel_project
  
  # 快速模式 - 指定章节目录（自动推断项目目录）
  python -m agents.character_agent ./my_novel_project/phase1_analysis/chapters
  
  # Agent 模式（使用 LLM 智能分析）
  python -m agents.character_agent ./my_novel_project --agent
  
  # 使用特定模型
  python -m agents.character_agent ./my_novel_project --model gpt-4o
        """
    )
    
    parser.add_argument(
        "work_dir",
        help="项目目录或章节目录路径"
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
        
        # 解析工作目录
        # 如果传入的是章节目录 (xxx/phase1_analysis/chapters)，向上推断项目目录
        work_path = Path(args.work_dir).resolve()
        
        if work_path.name == "chapters" and work_path.parent.name == "phase1_analysis":
            # 传入的是章节目录，向上两级获取项目目录
            work_dir = str(work_path.parent.parent)
            print(f"📂 检测到章节目录，推断项目目录: {work_dir}")
        else:
            work_dir = str(work_path)
        
        # 创建 Agent
        agent = CharacterAgent(
            work_dir=work_dir,
            model=args.model,
            verbose=not args.quiet
        )
        
        # 执行处理
        if args.agent:
            print("🤖 启动 Agent 模式...")
            result = agent.process()
        else:
            print("⚡ 启动快速模式...")
            result = agent.process_quick()
        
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

