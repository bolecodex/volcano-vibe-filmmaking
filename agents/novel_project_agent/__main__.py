# -*- coding: utf-8 -*-
"""
🎬 NovelProjectAgent CLI 入口

使用方式:
    python -m agents.novel_project_agent --analysis-id da89bfc0-eba0-4ac8-9f6f-e9de4d33a0b9
    python -m agents.novel_project_agent --analysis-id <UUID> --query "查看项目统计"
    python -m agents.novel_project_agent --analysis-id <UUID> --interactive
    python -m agents.novel_project_agent --list-projects
"""

import argparse
import uuid
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))


def list_projects(limit: int = 20):
    """列出所有项目"""
    from .tools.project_tools import get_db
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            SELECT na.id, na.analysis_id, na.source_file, na.import_status, na.created_at,
                   na.novel_title, na.author, s.title
            FROM novel_analyses na
            LEFT JOIN synopses s ON na.id = s.analysis_id
            ORDER BY na.created_at DESC
            LIMIT ?
        """, (limit,))
        
        results = cursor.fetchall()
        conn.close()
        
        if not results:
            print("📭 暂无项目")
            return
        
        print(f"📚 项目列表 (共 {len(results)} 个)\n")
        print("=" * 70)
        
        for row in results:
            title = row['novel_title'] or row['title'] or '未命名'
            print(f"\n📖 {title}")
            print(f"   🔑 Analysis ID: {row['analysis_id']}")
            print(f"   ✍️ 作者: {row['author'] or '未知'}")
            print(f"   📄 源文件: {row['source_file'] or '无'}")
            print(f"   [CHART] 状态: {row['import_status']}")
            print(f"   🕐 创建: {row['created_at']}")
        
        print("\n" + "=" * 70)
        print("[TIP] 使用 --analysis-id <UUID> 来操作指定项目")
        print("   例如: python -m agents.novel_project_agent --analysis-id da89bfc0-eba0-4ac8-9f6f-e9de4d33a0b9 -i")
        
    except Exception as e:
        conn.close()
        print(f"❌ 查询错误: {str(e)}")


def interactive_mode(project_id: str, stream: bool = True):
    """
    交互模式
    
    Args:
        project_id: 项目 UUID
        stream: 是否使用流式输出
    """
    from .agent import NovelProjectAgent
    
    print("\n" + "=" * 70)
    print(f"🎬 小说项目助手 - 交互模式")
    print(f"🔑 Project ID: {project_id}")
    if stream:
        print("🌊 流式输出已启用")
    print("🧠 对话记忆已启用")
    print("=" * 70)
    print("输入 'exit' 或 'quit' 退出")
    print("输入 'clear' 或 '清空' 开启新对话")
    print("输入 'switch <uuid>' 切换项目")
    print("输入 'info' 查看当前项目信息")
    print("=" * 70 + "\n")
    
    try:
        agent = NovelProjectAgent(project_id=project_id)
    except ValueError as e:
        print(f"❌ 错误: {e}")
        return
    
    # 显示项目信息
    project_info = agent.get_project_info()
    if project_info:
        print(f"📖 项目: {project_info.get('title') or '未命名'}")
        print(f"✍️ 作者: {project_info.get('author') or '未知'}")
        print()
    
    while True:
        try:
            query = input("\n🧑 你: ").strip()
            
            if query.lower() in ['exit', 'quit', '退出']:
                print("[BYE] 再见!")
                break
            
            if query.lower() in ['clear', '清空']:
                agent.new_session()
                continue
            
            if query.lower().startswith('switch '):
                try:
                    new_id = query.split(maxsplit=1)[1].strip()
                    if agent.switch_project(new_id):
                        project_info = agent.get_project_info()
                        if project_info:
                            print(f"📖 项目: {project_info.get('title') or '未命名'}")
                except IndexError:
                    print("❌ 用法: switch <analysis_id>")
                continue
            
            if query.lower() == 'info':
                project_info = agent.get_project_info()
                if project_info:
                    print(f"\n🔑 Analysis ID: {project_info.get('analysis_id')}")
                    print(f"📖 标题: {project_info.get('title') or '未命名'}")
                    print(f"✍️ 作者: {project_info.get('author') or '未知'}")
                    print(f"📚 类型: {project_info.get('genre') or '未设置'}")
                    print(f"📄 源文件: {project_info.get('source_file') or '无'}")
                    print(f"[CHART] 状态: {project_info.get('import_status')}")
                continue
            
            if not query:
                continue
            
            print("\n🤖 Agent: ", end="", flush=True)
            
            if stream:
                for content in agent.chat_stream(query):
                    print(content, end="", flush=True)
                print()
            else:
                response = agent.chat(query)
                print(response)
            
        except KeyboardInterrupt:
            print("\n[BYE] 再见!")
            break
        except Exception as e:
            import traceback
            print(f"\n❌ 错误: {str(e)}")
            traceback.print_exc()


def main():
    parser = argparse.ArgumentParser(
        description="小说项目助手 Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m agents.novel_project_agent --list-projects
  python -m agents.novel_project_agent --analysis-id da89bfc0-eba0-4ac8-9f6f-e9de4d33a0b9 -i
  python -m agents.novel_project_agent -a <UUID> -q "有多少角色"
  python -m agents.novel_project_agent -a <UUID> -q "创建一个角色叫张三"
        """
    )
    parser.add_argument("--analysis-id", "-a", type=str, help="项目 Analysis ID (UUID)")
    parser.add_argument("--query", "-q", type=str, help="执行单次查询")
    parser.add_argument("--interactive", "-i", action="store_true", help="交互模式")
    parser.add_argument("--no-stream", action="store_true", help="禁用流式输出")
    parser.add_argument("--list-projects", "-l", action="store_true", help="列出所有项目")
    
    args = parser.parse_args()
    
    if args.list_projects:
        list_projects()
        return
    
    if args.analysis_id is None:
        parser.print_help()
        print("\n❌ 错误: 请指定项目 Analysis ID (--analysis-id) 或使用 --list-projects 查看项目列表")
        return
    
    if args.query:
        # 单次查询
        from .agent import run_agent, run_agent_stream
        
        if args.no_stream:
            response = run_agent(args.query, project_id=args.analysis_id)
            print(response)
        else:
            for content in run_agent_stream(args.query, project_id=args.analysis_id):
                print(content, end="", flush=True)
            print()
    
    elif args.interactive:
        # 交互模式
        interactive_mode(args.analysis_id, stream=not args.no_stream)
    
    else:
        # 默认进入交互模式
        interactive_mode(args.analysis_id, stream=not args.no_stream)


if __name__ == "__main__":
    main()
