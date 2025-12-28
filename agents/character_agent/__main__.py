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
  # 指定项目目录
  python -m agents.character_agent ./my_novel_project
  
  # 指定章节目录（自动推断项目目录）
  python -m agents.character_agent ./my_novel_project/phase1_analysis/chapters
  
  # 使用特定模型
  python -m agents.character_agent ./my_novel_project --model gpt-4o
        """
    )
    
    parser.add_argument(
        "work_dir",
        help="项目目录或章节目录路径"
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
        print("🔧 正在初始化...", flush=True)
        from .agent import CharacterAgent
        print("✓ 模块导入成功", flush=True)
        
        # 解析工作目录
        # 如果传入的是章节目录 (xxx/phase1_analysis/chapters)，向上推断项目目录
        work_path = Path(args.work_dir).resolve()
        
        if work_path.name == "chapters" and work_path.parent.name == "phase1_analysis":
            # 传入的是章节目录，向上两级获取项目目录
            work_dir = str(work_path.parent.parent)
            print(f"📂 检测到章节目录，推断项目目录: {work_dir}", flush=True)
        else:
            work_dir = str(work_path)
        
        print(f"📁 工作目录: {work_dir}", flush=True)
        print("🔧 正在创建 CharacterAgent...", flush=True)
        
        # 创建 Agent
        agent = CharacterAgent(
            work_dir=work_dir,
            model=args.model,
            verbose=not args.quiet
        )
        print("✓ Agent 创建成功", flush=True)
        
        # 执行处理
        print("🤖 启动 Agent 模式...", flush=True)
        result = agent.process()
        
        # 输出结果
        if result.get("success"):
            print("\n✅ 处理成功!")
            state = result.get("state", {})
            summary = state.get("summary", {})
            if summary:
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

