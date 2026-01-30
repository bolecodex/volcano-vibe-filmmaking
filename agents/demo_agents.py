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
    return f"[OK] 笔记已保存\n标题: {title}\n内容长度: {len(content)} 字符"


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
        return f"[LOG] {title}:\n{notes[title]}"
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
    print(f"\n[QUEUE] 当前配置:")
    print(f"   Provider: {config.provider}")
    print(f"   Model: {config.get_model_name()}")
    
    # 创建 Agent
    print("\n[TOOL] 创建 Agent...")
    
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
        
        print("[OK] Agent 创建成功!")
        
        # 测试查询
        test_queries = [
            "现在几点了?",
            "计算 (10 + 5) * 3",
            "什么是 LangChain?",
        ]
        
        print("\n🧪 开始测试:")
        for query in test_queries:
            print(f"\n[LOG] 问题: {query}")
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
        
        print("\n[OK] create_agent 演示完成!")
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
    print("[START] 方法2: create_deep_agent (Deep Agents 库)")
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
    print(f"\n[QUEUE] 当前配置:")
    print(f"   Provider: {config.provider}")
    print(f"   Model: {config.get_model_name()}")
    
    # 创建 Deep Agent
    print("\n[TOOL] 创建 Deep Agent...")
    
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
        
        print("[OK] Deep Agent 创建成功!")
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
            print(f"\n[LOG] 任务: {query}")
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
        
        print("\n[OK] create_deep_agent 演示完成!")
        return True
        
    except Exception as e:
        print(f"❌ 创建 Deep Agent 失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


# ============================================================================
# 方法3: create_deep_agent 输出 JSONL 数据
# ============================================================================

def demo_deep_agent_jsonl_output():
    """
    演示使用 DeepAgent 流式输出 JSONL 格式的数据
    
    特点:
    - 流式输出: 实时显示 Agent 思考和工具调用过程
    - JSONL 格式: 每行一个独立的 JSON 对象
    - 适合流式处理和大规模数据
    """
    print("\n" + "=" * 70)
    print("[LOG] 方法3: create_deep_agent 流式输出 JSONL 数据")
    print("=" * 70)
    
    try:
        from deepagents import create_deep_agent
        from deepagents.backends import FilesystemBackend
        from langchain_core.tools import tool
        from pydantic import BaseModel, Field
    except ImportError as e:
        print(f"❌ 需要安装 deepagents: {e}")
        return False
    
    import json
    import tempfile
    from pathlib import Path
    from typing import List, Optional
    
    # ========================================
    # 定义结构化数据模型
    # ========================================
    
    class BookInfo(BaseModel):
        """书籍信息结构"""
        title: str = Field(description="书名")
        author: str = Field(description="作者")
        genre: str = Field(description="类型/流派")
        summary: str = Field(description="简介，50字以内")
        tags: List[str] = Field(description="标签列表", default_factory=list)
        rating: Optional[float] = Field(description="评分 1-10", default=None)
    
    class CharacterInfo(BaseModel):
        """角色信息结构"""
        name: str = Field(description="角色名")
        role: str = Field(description="角色类型: 主角/配角/反派")
        personality: str = Field(description="性格特点")
        background: str = Field(description="背景故事，30字以内")
    
    class SceneInfo(BaseModel):
        """场景信息结构"""
        scene_id: int = Field(description="场景编号")
        location: str = Field(description="场景地点")
        time: str = Field(description="时间")
        characters: List[str] = Field(description="出场角色")
        description: str = Field(description="场景描述")
        mood: str = Field(description="氛围: 紧张/欢快/悲伤/神秘/平静")
    
    # ========================================
    # JSONL 输出管理器
    # ========================================
    
    class JSONLOutputManager:
        """JSONL 输出管理器"""
        
        def __init__(self, output_dir: Optional[str] = None):
            if output_dir:
                self.output_dir = Path(output_dir)
            else:
                self.output_dir = Path(tempfile.mkdtemp(prefix="deepagent_jsonl_"))
            self.output_dir.mkdir(parents=True, exist_ok=True)
            self.data_buffer: dict[str, list] = {}
        
        def add_record(self, category: str, record: dict) -> str:
            """添加一条记录到指定类别"""
            if category not in self.data_buffer:
                self.data_buffer[category] = []
            self.data_buffer[category].append(record)
            return f"[OK] 已添加记录到 {category}，当前共 {len(self.data_buffer[category])} 条"
        
        def save_jsonl(self, category: str) -> str:
            """保存指定类别的数据到 JSONL 文件"""
            if category not in self.data_buffer:
                return f"❌ 类别 '{category}' 不存在"
            
            file_path = self.output_dir / f"{category}.jsonl"
            with open(file_path, "w", encoding="utf-8") as f:
                for record in self.data_buffer[category]:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
            
            return f"[OK] 已保存 {len(self.data_buffer[category])} 条记录到 {file_path}"
        
        def get_stats(self) -> str:
            """获取当前数据统计"""
            stats = []
            for category, records in self.data_buffer.items():
                stats.append(f"  • {category}: {len(records)} 条记录")
            return "[CHART] 数据统计:\n" + "\n".join(stats) if stats else "[CHART] 暂无数据"
        
        def get_all_data(self) -> dict:
            """获取所有数据"""
            return self.data_buffer.copy()
    
    # 创建输出管理器实例
    output_manager = JSONLOutputManager()
    
    # ========================================
    # 定义工具
    # ========================================
    
    @tool
    def add_book(title: str, author: str, genre: str, summary: str, tags: str, rating: float = None) -> str:
        """
        添加一本书籍信息到 JSONL 数据集
        
        Args:
            title: 书名
            author: 作者名
            genre: 类型，如 玄幻/言情/科幻/悬疑/历史
            summary: 简介，50字以内
            tags: 标签，用逗号分隔，如 "热血,升级,系统"
            rating: 评分 1-10，可选
        """
        record = BookInfo(
            title=title,
            author=author,
            genre=genre,
            summary=summary,
            tags=[t.strip() for t in tags.split(",") if t.strip()],
            rating=rating
        )
        return output_manager.add_record("books", record.model_dump())
    
    @tool
    def add_character(name: str, role: str, personality: str, background: str) -> str:
        """
        添加一个角色信息到 JSONL 数据集
        
        Args:
            name: 角色名
            role: 角色类型，主角/配角/反派
            personality: 性格特点
            background: 背景故事，30字以内
        """
        record = CharacterInfo(
            name=name,
            role=role,
            personality=personality,
            background=background
        )
        return output_manager.add_record("characters", record.model_dump())
    
    @tool
    def add_scene(scene_id: int, location: str, time: str, characters: str, description: str, mood: str) -> str:
        """
        添加一个场景信息到 JSONL 数据集
        
        Args:
            scene_id: 场景编号
            location: 场景地点
            time: 时间
            characters: 出场角色，用逗号分隔
            description: 场景描述
            mood: 氛围，紧张/欢快/悲伤/神秘/平静
        """
        record = SceneInfo(
            scene_id=scene_id,
            location=location,
            time=time,
            characters=[c.strip() for c in characters.split(",") if c.strip()],
            description=description,
            mood=mood
        )
        return output_manager.add_record("scenes", record.model_dump())
    
    @tool
    def save_data(category: str) -> str:
        """
        保存指定类别的数据到 JSONL 文件
        
        Args:
            category: 数据类别，books/characters/scenes
        """
        return output_manager.save_jsonl(category)
    
    @tool
    def get_data_stats() -> str:
        """获取当前数据统计信息"""
        return output_manager.get_stats()
    
    # ========================================
    # 创建 DeepAgent
    # ========================================
    
    from agents.llm_config import get_llm_config, create_llm
    
    config = get_llm_config()
    print(f"\n[QUEUE] 当前配置:")
    print(f"   Provider: {config.provider}")
    print(f"   Model: {config.get_model_name()}")
    print(f"   输出目录: {output_manager.output_dir}")
    
    print("\n[TOOL] 创建 DeepAgent...")
    
    system_prompt = """你是一个专业的数据生成助手，负责创建结构化的 JSONL 数据集。

你的工具:
1. add_book - 添加书籍信息
2. add_character - 添加角色信息
3. add_scene - 添加场景信息
4. save_data - 保存数据到 JSONL 文件
5. get_data_stats - 查看当前数据统计

工作流程:
1. 根据用户需求，使用相应工具添加数据
2. 确保数据质量和多样性
3. 完成后使用 save_data 保存到文件

注意事项:
- 每次添加数据后会自动累积
- 数据要丰富、真实、有创意
- 中文优先"""

    try:
        model = create_llm()
        backend = FilesystemBackend(virtual_mode=True)
        
        agent = create_deep_agent(
            model=model,
            tools=[add_book, add_character, add_scene, save_data, get_data_stats],
            system_prompt=system_prompt,
            backend=backend,
        )
        
        print("[OK] DeepAgent 创建成功!")
        print("🌊 使用流式输出模式")
        
        # ========================================
        # 测试: 流式生成 JSONL 数据
        # ========================================
        
        test_task = """请帮我创建一个小型网文数据集:
1. 添加 3 本不同类型的网络小说（玄幻、言情、科幻各一本）
2. 为第一本玄幻小说添加 2 个主要角色
3. 添加 2 个精彩场景
4. 最后保存所有数据并显示统计

请一步步执行，每添加完一类数据后报告进度。"""
        
        print(f"\n[LOG] 任务: {test_task}")
        print("-" * 50)
        print("\n🌊 开始流式输出...\n")
        
        try:
            # 使用 stream 流式输出
            stream = agent.stream({
                "messages": [{"role": "user", "content": test_task}]
            })
            
            # 处理流式事件
            final_content = ""
            tool_calls_count = 0
            
            for event in stream:
                # 处理不同类型的流式事件
                if isinstance(event, dict):
                    # 检查是否有 agent 输出
                    if "agent" in event:
                        agent_output = event["agent"]
                        if "messages" in agent_output:
                            for msg in agent_output["messages"]:
                                # AI 消息内容
                                if hasattr(msg, "content") and msg.content:
                                    print(f"💭 {msg.content}", flush=True)
                                    final_content = msg.content
                                
                                # 工具调用
                                if hasattr(msg, "tool_calls") and msg.tool_calls:
                                    for tc in msg.tool_calls:
                                        tool_calls_count += 1
                                        tool_name = tc.get("name", "unknown")
                                        tool_args = tc.get("args", {})
                                        print(f"[TOOL] 调用工具: {tool_name}", flush=True)
                                        # 显示部分参数
                                        if tool_args:
                                            args_preview = str(tool_args)[:80]
                                            if len(str(tool_args)) > 80:
                                                args_preview += "..."
                                            print(f"   参数: {args_preview}", flush=True)
                    
                    # 检查是否有工具执行结果
                    if "tools" in event:
                        tools_output = event["tools"]
                        if "messages" in tools_output:
                            for msg in tools_output["messages"]:
                                if hasattr(msg, "content") and msg.content:
                                    result_preview = msg.content[:100]
                                    if len(msg.content) > 100:
                                        result_preview += "..."
                                    print(f"   [OK] 结果: {result_preview}", flush=True)
                
                # 处理纯消息格式
                elif hasattr(event, "content") and event.content:
                    print(event.content, end="", flush=True)
                    final_content += event.content
            
            print(f"\n\n[CHART] 流式输出统计:")
            print(f"   • 工具调用次数: {tool_calls_count}")
            print(f"   • 最终回复长度: {len(final_content)} 字符")
            
        except Exception as e:
            print(f"❌ 执行错误: {str(e)}")
            import traceback
            traceback.print_exc()
        
        # ========================================
        # 显示生成的数据
        # ========================================
        
        print("\n" + "=" * 50)
        print("📦 生成的 JSONL 数据预览:")
        print("=" * 50)
        
        all_data = output_manager.get_all_data()
        for category, records in all_data.items():
            print(f"\n[FILE] {category}.jsonl ({len(records)} 条):")
            for i, record in enumerate(records[:3], 1):  # 最多显示3条
                print(f"   {i}. {json.dumps(record, ensure_ascii=False)[:100]}...")
            if len(records) > 3:
                print(f"   ... 还有 {len(records) - 3} 条")
        
        if not all_data:
            print("   (暂无数据)")
        
        print(f"\n📂 文件保存位置: {output_manager.output_dir}")
        print("\n[OK] JSONL 输出演示完成!")
        return True
        
    except Exception as e:
        print(f"❌ 创建 DeepAgent 失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


# ============================================================================
# 对比总结
# ============================================================================

def show_comparison():
    """显示两种方法的对比"""
    print("\n" + "=" * 70)
    print("[CHART] create_agent vs create_deep_agent 对比")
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
│ 任务规划            │ ❌ 无内置              │ [OK] TodoListMiddleware  │
├─────────────────────┼────────────────────────┼────────────────────────┤
│ 文件系统            │ ❌ 需自定义            │ [OK] FilesystemMiddleware│
├─────────────────────┼────────────────────────┼────────────────────────┤
│ 子 Agent            │ ❌ 需自定义            │ [OK] SubAgentMiddleware  │
├─────────────────────┼────────────────────────┼────────────────────────┤
│ 持久记忆            │ [OK] 通过 checkpointer   │ [OK] 内置                │
├─────────────────────┼────────────────────────┼────────────────────────┤
│ Middleware 支持     │ [OK] 支持                │ [OK] 支持                │
├─────────────────────┼────────────────────────┼────────────────────────┤
│ 流式处理            │ [OK] 支持                │ [OK] 支持                │
├─────────────────────┼────────────────────────┼────────────────────────┤
│ 人机交互            │ [OK] 支持                │ [OK] 支持                │
└─────────────────────┴────────────────────────┴────────────────────────┘

[TIP] 选择建议:
   • 简单任务 → create_agent
   • 需要规划/记忆/子Agent → create_deep_agent
   • 需要完全控制流程 → LangGraph StateGraph

[LOG] 代码示例:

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
        choices=["create_agent", "create_deep_agent", "jsonl", "all", "compare"],
        default="compare",
        help="选择要测试的方法: create_agent, create_deep_agent, jsonl(JSONL输出), all, compare"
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
    elif args.test == "jsonl":
        results["jsonl_output"] = demo_deep_agent_jsonl_output()
    elif args.test == "all":
        results["create_agent"] = demo_create_agent()
        results["create_deep_agent"] = demo_create_deep_agent()
        results["jsonl_output"] = demo_deep_agent_jsonl_output()
        show_comparison()
    else:  # compare
        show_comparison()
    
    # 显示测试结果
    if results:
        print("\n" + "=" * 70)
        print("[CHART] 测试结果汇总")
        print("=" * 70)
        for name, success in results.items():
            status = "[OK] 成功" if success else "❌ 失败"
            print(f"   {name}: {status}")
    
    print("\n" + "🎯" * 35)
    print("                   演示完成!")
    print("🎯" * 35 + "\n")


if __name__ == "__main__":
    main()
