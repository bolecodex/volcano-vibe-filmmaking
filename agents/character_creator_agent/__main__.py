# -*- coding: utf-8 -*-
"""
🎭 CharacterCreatorAgent 命令行入口

使用方法:
    python -m agents.character_creator_agent                    # 显示帮助
    python -m agents.character_creator_agent --test            # 运行测试
    python -m agents.character_creator_agent -i                # 交互模式
    python -m agents.character_creator_agent -q "查看角色库"   # 单次查询
"""

import argparse
import uuid

from .agent import CharacterCreatorAgent, create_character_creator_agent, run_agent, run_agent_stream
from .tools import count_characters, get_all_templates, query_characters, DB_PATH


def interactive_mode(stream: bool = True):
    """
    交互模式
    
    Args:
        stream: 是否使用流式输出
    """
    from agents.llm_config import get_current_model
    
    print("\n" + "=" * 60)
    print("🎭 角色创建 Agent 交互模式")
    if stream:
        print("🌊 流式输出已启用")
    print("🧠 对话记忆已启用")
    print("=" * 60)
    print(f"数据库: {DB_PATH}")
    print("\n可用命令:")
    print("  'exit' 或 'quit' - 退出")
    print("  'clear' 或 '清空' - 开启新对话")
    print("  'templates' 或 '模板' - 查看所有模板")
    print("  'list' 或 '列表' - 查看角色库")
    print("=" * 60 + "\n")
    
    agent, checkpointer = create_character_creator_agent()
    
    model_name = get_current_model()
    print(f"🤖 当前模型: {model_name}")
    
    thread_id = f"character_session_{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}}
    print(f"[LOG] 对话 ID: {thread_id}")
    
    while True:
        try:
            query = input("\n🧑 你: ").strip()
            
            if query.lower() in ['exit', 'quit', '退出']:
                print("[BYE] 再见!")
                break
            
            if query.lower() in ['clear', '清空']:
                thread_id = f"character_session_{uuid.uuid4().hex[:8]}"
                config = {"configurable": {"thread_id": thread_id}}
                print(f"🗑️ 已开启新对话! 新对话 ID: {thread_id}")
                continue
            
            if query.lower() in ['templates', '模板']:
                query = "请展示所有可用的角色模板"
            
            if query.lower() in ['list', '列表']:
                query = "请查询角色库中的所有角色"
            
            if not query:
                continue
            
            print("\n🤖 助手: ", end="", flush=True)
            
            if stream:
                for content in run_agent_stream(query, agent, config=config):
                    print(content, end="", flush=True)
                print()
            else:
                response = run_agent(query, agent, config=config)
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
        description="🎭 角色创建 Agent - 自然语言创建和管理角色"
    )
    parser.add_argument(
        "--query", "-q",
        type=str,
        help="执行单次查询"
    )
    parser.add_argument(
        "--interactive", "-i",
        action="store_true",
        help="交互模式"
    )
    parser.add_argument(
        "--no-stream",
        action="store_true",
        help="禁用流式输出"
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="运行测试"
    )
    parser.add_argument(
        "--model", "-m",
        type=str,
        default=None,
        help="使用的模型名称"
    )
    
    args = parser.parse_args()
    
    if args.test:
        print("🧪 测试角色工具...\n")
        
        print("1. 统计角色数量:")
        print(count_characters.invoke({}))
        print()
        
        print("2. 查看所有模板:")
        print(get_all_templates.invoke({}))
        print()
        
        print("3. 查询角色库:")
        print(query_characters.invoke({"limit": 5}))
        
    elif args.query:
        temp_thread_id = f"query_{uuid.uuid4().hex[:8]}"
        if args.no_stream:
            response = run_agent(args.query, thread_id=temp_thread_id)
            print(response)
        else:
            for content in run_agent_stream(args.query, thread_id=temp_thread_id):
                print(content, end="", flush=True)
            print()
        
    elif args.interactive:
        interactive_mode(stream=not args.no_stream)
        
    else:
        parser.print_help()
        print("\n示例:")
        print("  python -m agents.character_creator_agent --test")
        print("  python -m agents.character_creator_agent -q '查看角色库'")
        print("  python -m agents.character_creator_agent -i  # 交互模式")
        print("  python -m agents.character_creator_agent -q '帮我创建一个女剑客角色'")


if __name__ == "__main__":
    main()

