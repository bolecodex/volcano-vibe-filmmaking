"""
🤖 Agent 创建方法演示

展示 LangChain v1.0 中创建 Agent 的方法：
1. create_agent - LangChain v1 标准方法，适合大多数场景
2. create_deep_agent - Deep Agents 库，适合复杂多步骤任务

运行方式:
    python -m agents.demo_agents
    
    # 或指定测试
    python -m agents.demo_agents --test create_agent
    python -m agents.demo_agents --test create_deep_agent
    python -m agents.demo_agents --test all
"""

import os
import argparse
from typing import Any, Optional
from datetime import datetime

from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# ============================================================================
# 工具定义
# ============================================================================

def get_current_time() -> str:
    """获取当前时间"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def calculate(expression: str) -> str:
    """
    计算数学表达式
    
    Args:
        expression: 数学表达式，如 "2 + 3 * 4"
        
    Returns:
        计算结果
    """
    try:
        # 安全地计算表达式
        allowed_chars = set("0123456789+-*/().% ")
        if not all(c in allowed_chars for c in expression):
            return f"错误：表达式包含不允许的字符"
        result = eval(expression)
        return f"计算结果: {expression} = {result}"
    except Exception as e:
        return f"计算错误: {str(e)}"


def search_knowledge(query: str) -> str:
    """
    搜索知识库（模拟）
    
    Args:
        query: 搜索查询
        
    Returns:
        搜索结果
    """
    # 模拟知识库
    knowledge_base = {
        "python": "Python 是一种高级编程语言，以其简洁易读的语法著称。",
        "langchain": "LangChain 是一个用于构建 LLM 应用的框架，支持链式调用和 Agent。",
        "agent": "Agent 是一种能够自主决策和执行任务的 AI 系统。",
        "llm": "大语言模型（LLM）是基于深度学习的自然语言处理模型。",
        "deepagents": "Deep Agents 是一个用于构建复杂 Agent 的库，支持任务规划、文件系统和子 Agent。",
    }
    
    query_lower = query.lower()
    results = []
    for key, value in knowledge_base.items():
        if key in query_lower or query_lower in key:
            results.append(f"- {key}: {value}")
    
    if results:
        return "找到以下相关信息:\n" + "\n".join(results)
    return f"未找到与 '{query}' 相关的信息"


def write_note(title: str, content: str) -> str:
    """
    写入笔记（模拟文件系统操作）
    
    Args:
        title: 笔记标题
        content: 笔记内容
        
    Returns:
        操作结果
    """
    return f"✅ 笔记已保存\n标题: {title}\n内容长度: {len(content)} 字符"


def read_note(title: str) -> str:
    """
    读取笔记（模拟）
    
    Args:
        title: 笔记标题
        
    Returns:
        笔记内容
    """
    notes = {
        "学习计划": "1. 学习 LangChain\n2. 掌握 Agent 开发\n3. 实践项目",
        "会议记录": "今日讨论了 AI Agent 的应用场景",
    }
    
    if title in notes:
        return f"📝 {title}:\n{notes[title]}"
    return f"未找到标题为 '{title}' 的笔记"


# ============================================================================
# 方法1: create_agent (LangChain v1 标准方法)
# ============================================================================

def demo_create_agent():
    """
    演示 create_agent 的使用
    
    create_agent 是 LangChain 1.0 的标准方法，特点:
    - 简洁的 API
    - 基于 LangGraph 构建
    - 支持 middleware 定制
    - 内置持久化、流式处理等
    """
    print("\n" + "=" * 70)
    print("🤖 方法1: create_agent (LangChain v1 标准方法)")
    print("=" * 70)
    
    try:
        from langchain.agents import create_agent
        from langchain_core.tools import tool
    except ImportError as e:
        print(f"❌ 需要安装 langchain >= 1.0: {e}")
        return False
    
    # 使用装饰器定义工具
    @tool
    def get_time() -> str:
        """获取当前时间"""
        return get_current_time()
    
    @tool
    def calc(expression: str) -> str:
        """计算数学表达式，例如 '2 + 3 * 4'"""
        return calculate(expression)
    
    @tool
    def search(query: str) -> str:
        """搜索知识库获取信息"""
        return search_knowledge(query)
    
    # 从配置获取模型
    from agents.llm_config import get_llm_config, create_llm
    
    config = get_llm_config()
    print(f"\n📋 当前配置:")
    print(f"   Provider: {config.provider}")
    print(f"   Model: {config.get_model_name()}")
    
    # 创建 Agent
    print("\n🔧 创建 Agent...")
    
    system_prompt = """你是一个有帮助的助手。你可以:
1. 获取当前时间
2. 进行数学计算
3. 搜索知识库

请根据用户的问题选择合适的工具来回答。回答时要简洁明了。"""

    try:
        # 获取模型
        model = create_llm()
        
        agent = create_agent(
            model=model,
            tools=[get_time, calc, search],
            system_prompt=system_prompt,
        )
        
        print("✅ Agent 创建成功!")
        
        # 测试查询
        test_queries = [
            "现在几点了?",
            "计算 (10 + 5) * 3",
            "什么是 LangChain?",
        ]
        
        print("\n🧪 开始测试:")
        for query in test_queries:
            print(f"\n📝 问题: {query}")
            print("-" * 50)
            
            try:
                result = agent.invoke({
                    "messages": [{"role": "user", "content": query}]
                })
                
                # 获取最后一条消息作为回复
                if "messages" in result:
                    last_message = result["messages"][-1]
                    if hasattr(last_message, "content"):
                        print(f"🤖 回答: {last_message.content}")
                    else:
                        print(f"🤖 回答: {last_message}")
                else:
                    print(f"🤖 结果: {result}")
                    
            except Exception as e:
                print(f"❌ 执行错误: {str(e)}")
        
        print("\n✅ create_agent 演示完成!")
        return True
        
    except Exception as e:
        print(f"❌ 创建 Agent 失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


# ============================================================================
# 方法2: create_deep_agent (Deep Agents 库)
# ============================================================================

def demo_create_deep_agent():
    """
    演示 create_deep_agent 的使用
    
    create_deep_agent 是 Deep Agents 库的方法，特点:
    - 专为复杂多步骤任务设计
    - 内置任务规划 (TodoList)
    - 内置文件系统管理
    - 支持子 Agent 生成
    - 跨会话持久记忆
    """
    print("\n" + "=" * 70)
    print("🚀 方法2: create_deep_agent (Deep Agents 库)")
    print("=" * 70)
    
    try:
        from deepagents import create_deep_agent
        from deepagents.backends import FilesystemBackend
        from langchain_core.tools import tool
    except ImportError as e:
        print(f"❌ 需要安装 deepagents: {e}")
        return False
    
    # 使用装饰器定义工具
    @tool
    def get_time() -> str:
        """获取当前时间"""
        return get_current_time()
    
    @tool
    def calc(expression: str) -> str:
        """计算数学表达式"""
        return calculate(expression)
    
    @tool
    def search(query: str) -> str:
        """搜索知识库"""
        return search_knowledge(query)
    
    @tool
    def save_note(title: str, content: str) -> str:
        """保存笔记到文件系统"""
        return write_note(title, content)
    
    @tool
    def load_note(title: str) -> str:
        """从文件系统读取笔记"""
        return read_note(title)
    
    # 从配置获取模型
    from agents.llm_config import get_llm_config, create_llm
    
    config = get_llm_config()
    print(f"\n📋 当前配置:")
    print(f"   Provider: {config.provider}")
    print(f"   Model: {config.get_model_name()}")
    
    # 创建 Deep Agent
    print("\n🔧 创建 Deep Agent...")
    
    system_prompt = """你是一个专业的研究助手。你可以:
1. 获取当前时间
2. 进行数学计算
3. 搜索知识库
4. 保存和读取笔记

你的特点:
- 可以规划复杂任务（使用内置的 todo 工具）
- 可以管理文件（使用内置的文件系统工具）
- 可以记住重要信息

对于复杂任务，请先制定计划，然后逐步执行。"""

    try:
        # 获取模型
        model = create_llm()
        
        # 使用虚拟文件系统后端（不持久化到磁盘）
        backend = FilesystemBackend(virtual_mode=True)
        
        agent = create_deep_agent(
            model=model,
            tools=[get_time, calc, search, save_note, load_note],
            system_prompt=system_prompt,
            backend=backend,
        )
        
        print("✅ Deep Agent 创建成功!")
        print("\n📦 内置功能:")
        print("   • TodoListMiddleware - 任务规划")
        print("   • FilesystemMiddleware - 文件管理")
        print("   • SubAgentMiddleware - 子 Agent")
        
        # 测试查询
        test_queries = [
            "帮我了解一下 LangChain 是什么，并记录下来",
            "计算 2**10 是多少",
        ]
        
        print("\n🧪 开始测试:")
        for query in test_queries:
            print(f"\n📝 任务: {query}")
            print("-" * 50)
            
            try:
                result = agent.invoke({
                    "messages": [{"role": "user", "content": query}]
                })
                
                # 获取最后一条消息作为回复
                if "messages" in result:
                    last_message = result["messages"][-1]
                    if hasattr(last_message, "content"):
                        content = last_message.content
                        # 截断过长的输出
                        if len(content) > 500:
                            content = content[:500] + "..."
                        print(f"🤖 回答: {content}")
                    else:
                        print(f"🤖 回答: {last_message}")
                else:
                    print(f"🤖 结果: {result}")
                    
            except Exception as e:
                print(f"❌ 执行错误: {str(e)}")
        
        print("\n✅ create_deep_agent 演示完成!")
        return True
        
    except Exception as e:
        print(f"❌ 创建 Deep Agent 失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


# ============================================================================
# 对比总结
# ============================================================================

def show_comparison():
    """显示两种方法的对比"""
    print("\n" + "=" * 70)
    print("📊 create_agent vs create_deep_agent 对比")
    print("=" * 70)
    
    comparison = """
┌─────────────────────┬────────────────────────┬────────────────────────┐
│        特性         │     create_agent       │   create_deep_agent    │
├─────────────────────┼────────────────────────┼────────────────────────┤
│ 来源                │ langchain.agents       │ deepagents             │
├─────────────────────┼────────────────────────┼────────────────────────┤
│ 复杂度              │ 简单                   │ 中等                   │
├─────────────────────┼────────────────────────┼────────────────────────┤
│ 适用场景            │ 大多数场景             │ 复杂多步骤任务         │
├─────────────────────┼────────────────────────┼────────────────────────┤
│ 任务规划            │ ❌ 无内置              │ ✅ TodoListMiddleware  │
├─────────────────────┼────────────────────────┼────────────────────────┤
│ 文件系统            │ ❌ 需自定义            │ ✅ FilesystemMiddleware│
├─────────────────────┼────────────────────────┼────────────────────────┤
│ 子 Agent            │ ❌ 需自定义            │ ✅ SubAgentMiddleware  │
├─────────────────────┼────────────────────────┼────────────────────────┤
│ 持久记忆            │ ✅ 通过 checkpointer   │ ✅ 内置                │
├─────────────────────┼────────────────────────┼────────────────────────┤
│ Middleware 支持     │ ✅ 支持                │ ✅ 支持                │
├─────────────────────┼────────────────────────┼────────────────────────┤
│ 流式处理            │ ✅ 支持                │ ✅ 支持                │
├─────────────────────┼────────────────────────┼────────────────────────┤
│ 人机交互            │ ✅ 支持                │ ✅ 支持                │
└─────────────────────┴────────────────────────┴────────────────────────┘

💡 选择建议:
   • 简单任务 → create_agent
   • 需要规划/记忆/子Agent → create_deep_agent
   • 需要完全控制流程 → LangGraph StateGraph

📝 代码示例:

## create_agent (简单用法)
```python
from langchain.agents import create_agent

agent = create_agent(
    model="claude-sonnet-4-5-20250929",
    tools=[search_web, analyze_data],
    system_prompt="你是一个研究助手。",
)

result = agent.invoke({
    "messages": [{"role": "user", "content": "搜索 Python"}]
})
```

## create_deep_agent (复杂任务)
```python
from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

agent = create_deep_agent(
    model="claude-sonnet-4-5-20250929",
    tools=[search, write_file],
    system_prompt="你是一个研究专家。",
    backend=FilesystemBackend(virtual_mode=True),  # 虚拟模式或指定目录
)
# 自动包含: TodoList, Filesystem, SubAgent 中间件
```
"""
    print(comparison)


# ============================================================================
# 主函数
# ============================================================================

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="Agent 创建方法演示")
    parser.add_argument(
        "--test", 
        choices=["create_agent", "create_deep_agent", "all", "compare"],
        default="compare",
        help="选择要测试的方法"
    )
    parser.add_argument(
        "--provider",
        choices=["doubao", "openai", "anthropic"],
        default=None,
        help="指定 LLM 提供商"
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="指定模型名称"
    )
    
    args = parser.parse_args()
    
    # 配置 LLM
    if args.provider or args.model:
        from agents.llm_config import use_model, configure_llm
        if args.model:
            use_model(args.model)
        elif args.provider:
            configure_llm(provider=args.provider)
    
    print("\n" + "🎯" * 35)
    print("        LangChain v1.0 Agent 创建方法演示")
    print("🎯" * 35)
    
    results = {}
    
    if args.test == "create_agent":
        results["create_agent"] = demo_create_agent()
    elif args.test == "create_deep_agent":
        results["create_deep_agent"] = demo_create_deep_agent()
    elif args.test == "all":
        results["create_agent"] = demo_create_agent()
        results["create_deep_agent"] = demo_create_deep_agent()
        show_comparison()
    else:  # compare
        show_comparison()
    
    # 显示测试结果
    if results:
        print("\n" + "=" * 70)
        print("📊 测试结果汇总")
        print("=" * 70)
        for name, success in results.items():
            status = "✅ 成功" if success else "❌ 失败"
            print(f"   {name}: {status}")
    
    print("\n" + "🎯" * 35)
    print("                   演示完成!")
    print("🎯" * 35 + "\n")


if __name__ == "__main__":
    main()
