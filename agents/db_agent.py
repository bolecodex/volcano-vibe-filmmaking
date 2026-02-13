# -*- coding: utf-8 -*-
"""
[CHART] 简单数据库读写 DeepAgent

一个能根据用户自然语言指令对 SQLite 数据库进行读写操作的 Agent。

使用方式:
    python -m agents.db_agent
    
    # 或指定查询
    python -m agents.db_agent --query "查看数据库有哪些表"
    python -m agents.db_agent --query "查询所有角色"
    python -m agents.db_agent --interactive  # 交互模式
"""

import os
import sqlite3
import json
import uuid
from typing import Optional, Dict, Any, List, Callable
from datetime import datetime
from dataclasses import dataclass

from dotenv import load_dotenv
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

load_dotenv()

# ============================================================================
# 配置
# ============================================================================

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "novel_analysis.db")
DB_PATH = os.path.abspath(DB_PATH)


def get_db():
    """获取数据库连接"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ============================================================================
# 数据库工具定义
# ============================================================================

@tool
def db_list_tables() -> str:
    """
    列出数据库中的所有表
    
    Returns:
        表名列表
    """
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
    tables = [row[0] for row in cursor.fetchall()]
    conn.close()
    
    if not tables:
        return "数据库中没有表"
    
    return f"[QUEUE] 数据库中有 {len(tables)} 个表:\n" + "\n".join(f"  • {t}" for t in tables)


@tool
def db_get_table_schema(table_name: str) -> str:
    """
    获取指定表的结构（列名、类型等）
    
    Args:
        table_name: 表名
        
    Returns:
        表结构信息
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute(f"PRAGMA table_info({table_name});")
        columns = cursor.fetchall()
        conn.close()
        
        if not columns:
            return f"表 '{table_name}' 不存在"
        
        output = f"[CHART] 表 '{table_name}' 结构:\n"
        output += "-" * 50 + "\n"
        for col in columns:
            col_id, name, col_type, not_null, default, pk = col
            flags = []
            if pk:
                flags.append("主键")
            if not_null:
                flags.append("非空")
            if default is not None:
                flags.append(f"默认={default}")
            
            flag_str = f" ({', '.join(flags)})" if flags else ""
            output += f"  • {name}: {col_type}{flag_str}\n"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 错误: {str(e)}"


@tool
def db_query(sql: str) -> str:
    """
    执行 SQL 查询语句（SELECT）
    
    Args:
        sql: SQL SELECT 语句
        
    Returns:
        查询结果
    """
    # 安全检查
    sql_upper = sql.strip().upper()
    if not sql_upper.startswith("SELECT"):
        return "❌ 此工具只允许 SELECT 查询。使用 db_execute 执行其他 SQL。"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute(sql)
        results = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        conn.close()
        
        if not results:
            return "查询结果: 无数据"
        
        # 格式化输出
        output = f"[OK] 查询成功，返回 {len(results)} 行:\n\n"
        
        # 表头
        output += " | ".join(columns) + "\n"
        output += "-" * (len(" | ".join(columns))) + "\n"
        
        # 数据行（限制显示前 20 行）
        for row in results[:20]:
            row_values = [str(v)[:30] if v is not None else "NULL" for v in row]
            output += " | ".join(row_values) + "\n"
        
        if len(results) > 20:
            output += f"\n... 还有 {len(results) - 20} 行未显示"
        
        return output
    except Exception as e:
        conn.close()
        return f"❌ 查询错误: {str(e)}"


@tool
def db_execute(sql: str, confirm: bool = False) -> str:
    """
    执行 SQL 修改语句（INSERT/UPDATE/DELETE）
    
    Args:
        sql: SQL 语句（INSERT/UPDATE/DELETE）
        confirm: 是否确认执行（危险操作需要设为 True）
        
    Returns:
        执行结果
    """
    sql_upper = sql.strip().upper()
    
    # 完全禁止的操作
    forbidden = ["DROP", "TRUNCATE", "ALTER", "CREATE"]
    for op in forbidden:
        if op in sql_upper:
            return f"❌ 禁止执行 {op} 操作"
    
    # 检查是否是修改语句
    is_modify = any(sql_upper.startswith(op) for op in ["INSERT", "UPDATE", "DELETE"])
    if not is_modify:
        return "❌ 此工具用于 INSERT/UPDATE/DELETE。使用 db_query 执行 SELECT。"
    
    # 危险操作需要确认
    if sql_upper.startswith("DELETE") and "WHERE" not in sql_upper:
        return "[WARN]️ 警告: DELETE 语句没有 WHERE 条件，这将删除所有数据！请添加 WHERE 条件或设置 confirm=True"
    
    if sql_upper.startswith("UPDATE") and "WHERE" not in sql_upper:
        return "[WARN]️ 警告: UPDATE 语句没有 WHERE 条件，这将更新所有数据！请添加 WHERE 条件或设置 confirm=True"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute(sql)
        affected = cursor.rowcount
        conn.commit()
        conn.close()
        
        operation = sql_upper.split()[0]
        return f"[OK] {operation} 成功，影响 {affected} 行"
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 执行错误: {str(e)}"


@tool
def db_insert(table_name: str, data: str) -> str:
    """
    向表中插入数据
    
    Args:
        table_name: 表名
        data: JSON 格式的数据，如 '{"name": "张三", "age": 25}'
        
    Returns:
        插入结果
    """
    try:
        record = json.loads(data)
    except json.JSONDecodeError as e:
        return f"❌ JSON 解析错误: {str(e)}"
    
    if not isinstance(record, dict):
        return "❌ data 必须是 JSON 对象格式"
    
    columns = ", ".join(record.keys())
    placeholders = ", ".join(["?" for _ in record])
    values = list(record.values())
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        sql = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"
        cursor.execute(sql, values)
        conn.commit()
        row_id = cursor.lastrowid
        conn.close()
        
        return f"[OK] 插入成功! 新记录 ID: {row_id}"
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 插入错误: {str(e)}"


@tool
def db_update(table_name: str, data: str, where: str) -> str:
    """
    更新表中的数据
    
    Args:
        table_name: 表名
        data: JSON 格式的更新数据，如 '{"status": "completed"}'
        where: WHERE 条件，如 "id = 1"
        
    Returns:
        更新结果
    """
    if not where or where.strip() == "":
        return "❌ 必须提供 WHERE 条件"
    
    try:
        updates = json.loads(data)
    except json.JSONDecodeError as e:
        return f"❌ JSON 解析错误: {str(e)}"
    
    if not isinstance(updates, dict):
        return "❌ data 必须是 JSON 对象格式"
    
    set_clause = ", ".join([f"{k} = ?" for k in updates.keys()])
    values = list(updates.values())
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        sql = f"UPDATE {table_name} SET {set_clause} WHERE {where}"
        cursor.execute(sql, values)
        affected = cursor.rowcount
        conn.commit()
        conn.close()
        
        return f"[OK] 更新成功，影响 {affected} 行"
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 更新错误: {str(e)}"


@tool
def db_delete(table_name: str, where: str, confirm: bool = False) -> str:
    """
    删除表中的数据
    
    Args:
        table_name: 表名
        where: WHERE 条件，如 "id = 1"
        confirm: 确认删除
        
    Returns:
        删除结果
    """
    if not where or where.strip() == "":
        return "❌ 必须提供 WHERE 条件"
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # 先查询将被删除的数据数量
        count_sql = f"SELECT COUNT(*) FROM {table_name} WHERE {where}"
        cursor.execute(count_sql)
        count = cursor.fetchone()[0]
        
        if count == 0:
            conn.close()
            return "没有符合条件的数据需要删除"
        
        if count > 10 and not confirm:
            conn.close()
            return f"[WARN]️ 警告: 将删除 {count} 条记录。请设置 confirm=True 确认删除。"
        
        # 执行删除
        sql = f"DELETE FROM {table_name} WHERE {where}"
        cursor.execute(sql)
        affected = cursor.rowcount
        conn.commit()
        conn.close()
        
        return f"[OK] 删除成功，删除了 {affected} 行"
    except Exception as e:
        conn.rollback()
        conn.close()
        return f"❌ 删除错误: {str(e)}"


@tool
def db_count(table_name: str, where: Optional[str] = None) -> str:
    """
    统计表中的记录数
    
    Args:
        table_name: 表名
        where: WHERE 条件（可选）
        
    Returns:
        记录数
    """
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        if where:
            sql = f"SELECT COUNT(*) FROM {table_name} WHERE {where}"
        else:
            sql = f"SELECT COUNT(*) FROM {table_name}"
        
        cursor.execute(sql)
        count = cursor.fetchone()[0]
        conn.close()
        
        condition = f" (条件: {where})" if where else ""
        return f"[CHART] 表 '{table_name}'{condition} 共有 {count} 条记录"
    except Exception as e:
        conn.close()
        return f"❌ 统计错误: {str(e)}"


# ============================================================================
# 上下文限制检测
# ============================================================================

# 模型上下文限制配置（token 数量）
MODEL_CONTEXT_LIMITS: Dict[str, int] = {
    # Claude 模型
    "claude-sonnet-4-5-20250929": 200000,
    "claude-3-5-sonnet": 200000,
    "claude-3-opus": 200000,
    "claude-3-sonnet": 200000,
    "claude-3-haiku": 200000,
    # GPT 模型
    "gpt-5-nano": 128000,
    "gpt-5-mini": 128000,
    "gpt-4o": 128000,
    "gpt-4o-mini": 128000,
    "gpt-4-turbo": 128000,
    "gpt-4": 8192,
    "gpt-3.5-turbo": 16385,
    # 豆包模型
    "doubao-seed-1-8-251228": 128000,
    "doubao": 128000,
}

# 默认上下文限制
DEFAULT_CONTEXT_LIMIT = 128000

# 警告阈值（达到此百分比时发出警告）
CONTEXT_WARNING_THRESHOLD = 0.8  # 80%


@dataclass
class ContextUsageInfo:
    """上下文使用情况信息"""
    current_tokens: int          # 当前上下文使用量（来自 input_tokens 或估算）
    max_tokens: int              # 模型上下文限制
    usage_percent: float         # 使用百分比
    is_warning: bool             # 是否达到警告阈值
    is_critical: bool            # 是否达到临界阈值
    message_count: int           # 消息数量
    # 本轮消耗（从 usage_metadata 获取的精确值）
    last_input_tokens: int = 0   # 本轮输入 token（= 当前上下文大小）
    last_output_tokens: int = 0  # 本轮输出 token
    last_total_tokens: int = 0   # 本轮总 token
    is_precise: bool = False     # 是否使用精确值（来自 usage_metadata）
    
    def get_status_emoji(self) -> str:
        """获取状态表情"""
        if self.is_critical:
            return "🔴"
        elif self.is_warning:
            return "🟡"
        else:
            return "🟢"
    
    def get_progress_bar(self, width: int = 20) -> str:
        """生成进度条"""
        filled = int(self.usage_percent * width)
        empty = width - filled
        bar = "█" * filled + "░" * empty
        return f"[{bar}]"
    
    def format_display(self) -> str:
        """格式化显示"""
        status = self.get_status_emoji()
        bar = self.get_progress_bar()
        
        # 精确值标记
        precise_mark = "" if self.is_precise else "~"
        
        # 基础信息
        base_info = (
            f"{status} 上下文: {bar} {self.usage_percent:.1%} "
            f"({precise_mark}{self.current_tokens:,}/{self.max_tokens:,} tokens, {self.message_count} 条消息)"
        )
        
        # 如果有本轮消耗信息，添加显示
        if self.last_total_tokens > 0:
            base_info += f" | 本轮: ↑{self.last_input_tokens:,} ↓{self.last_output_tokens:,}"
        
        return base_info


def estimate_tokens(text: str) -> int:
    """
    估算文本的 token 数量
    
    优先使用 tiktoken，如果没安装则使用字符估算
    
    Args:
        text: 输入文本
        
    Returns:
        估算的 token 数量
    """
    try:
        import tiktoken
        # 使用 cl100k_base 编码器（适用于 GPT-4, Claude 等）
        encoding = tiktoken.get_encoding("cl100k_base")
        return len(encoding.encode(text))
    except ImportError:
        # 如果没安装 tiktoken，使用简单估算
        # 中文大约 1.5 字符/token，英文大约 4 字符/token
        # 混合文本取平均值约 2.5 字符/token
        return len(text) // 2


def get_model_context_limit(model_name: str) -> int:
    """
    获取模型的上下文限制
    
    Args:
        model_name: 模型名称
        
    Returns:
        上下文限制（token 数量）
    """
    # 精确匹配
    if model_name in MODEL_CONTEXT_LIMITS:
        return MODEL_CONTEXT_LIMITS[model_name]
    
    # 模糊匹配
    model_lower = model_name.lower()
    for key, limit in MODEL_CONTEXT_LIMITS.items():
        if key.lower() in model_lower or model_lower in key.lower():
            return limit
    
    return DEFAULT_CONTEXT_LIMIT


def check_context_usage(
    agent,
    config: dict,
    model_name: str = None,
    include_last_usage: bool = True
) -> Optional[ContextUsageInfo]:
    """
    检查当前上下文使用情况
    
    优先使用 usage_metadata 中的 input_tokens 作为精确的上下文使用量，
    如果没有则使用估算值。
    
    Args:
        agent: LangGraph Agent 实例
        config: 配置（包含 thread_id）
        model_name: 模型名称（可选，用于获取上下文限制）
        include_last_usage: 是否包含最后一次请求的 token 消耗信息
        
    Returns:
        ContextUsageInfo 对象，如果无法获取状态则返回 None
    """
    try:
        # 获取当前状态
        state_snapshot = agent.get_state(config)
        
        if state_snapshot is None or state_snapshot.values is None:
            return None
        
        # 获取消息列表
        messages = state_snapshot.values.get("messages", [])
        max_tokens = get_model_context_limit(model_name or "")
        
        if not messages:
            return ContextUsageInfo(
                current_tokens=0,
                max_tokens=max_tokens,
                usage_percent=0.0,
                is_warning=False,
                is_critical=False,
                message_count=0,
                is_precise=False
            )
        
        # 从最后一条 AI 消息获取精确的 usage_metadata
        last_input_tokens = 0
        last_output_tokens = 0
        last_total_tokens = 0
        is_precise = False
        
        # 从后往前找最后一条有 usage_metadata 的消息
        for msg in reversed(messages):
            if hasattr(msg, 'usage_metadata') and msg.usage_metadata:
                usage_meta = msg.usage_metadata
                # usage_metadata 可能是 dict 或对象
                if isinstance(usage_meta, dict):
                    last_input_tokens = usage_meta.get('input_tokens', 0)
                    last_output_tokens = usage_meta.get('output_tokens', 0)
                    last_total_tokens = usage_meta.get('total_tokens', 0)
                else:
                    last_input_tokens = getattr(usage_meta, 'input_tokens', 0)
                    last_output_tokens = getattr(usage_meta, 'output_tokens', 0)
                    last_total_tokens = getattr(usage_meta, 'total_tokens', 0)
                
                # 如果没有 total_tokens，自己计算
                if not last_total_tokens and (last_input_tokens or last_output_tokens):
                    last_total_tokens = last_input_tokens + last_output_tokens
                
                is_precise = last_input_tokens > 0
                break
        
        # 使用 input_tokens 作为当前上下文大小（精确值）
        # 如果没有精确值，则使用估算
        if is_precise:
            current_tokens = last_input_tokens
        else:
            # 估算模式：计算所有消息的 token 数
            total_text = ""
            for msg in messages:
                if hasattr(msg, 'content'):
                    content = msg.content if isinstance(msg.content, str) else str(msg.content)
                    total_text += content + "\n"
                elif isinstance(msg, dict) and 'content' in msg:
                    total_text += str(msg['content']) + "\n"
            current_tokens = estimate_tokens(total_text)
        
        usage_percent = current_tokens / max_tokens if max_tokens > 0 else 0
        
        return ContextUsageInfo(
            current_tokens=current_tokens,
            max_tokens=max_tokens,
            usage_percent=usage_percent,
            is_warning=usage_percent >= CONTEXT_WARNING_THRESHOLD,
            is_critical=usage_percent >= 0.95,
            message_count=len(messages),
            last_input_tokens=last_input_tokens,
            last_output_tokens=last_output_tokens,
            last_total_tokens=last_total_tokens,
            is_precise=is_precise
        )
        
    except Exception as e:
        # 如果获取状态失败，返回 None
        return None


def create_context_callback(
    agent,
    config: dict,
    model_name: str = None,
    on_warning: Callable[[ContextUsageInfo], None] = None,
    on_critical: Callable[[ContextUsageInfo], None] = None,
    show_always: bool = True
) -> Callable[[], Optional[ContextUsageInfo]]:
    """
    创建上下文检查回调函数
    
    Args:
        agent: LangGraph Agent 实例
        config: 配置（包含 thread_id）
        model_name: 模型名称
        on_warning: 警告时的回调函数
        on_critical: 临界时的回调函数
        show_always: 是否总是显示上下文信息
        
    Returns:
        回调函数
    """
    def callback() -> Optional[ContextUsageInfo]:
        # 从 usage_metadata 获取精确的 token 消耗
        usage = check_context_usage(agent, config, model_name, include_last_usage=True)
        
        if usage is None:
            return None
        
        # 显示信息
        if show_always or usage.is_warning:
            print(f"\n{usage.format_display()}")
        
        # 触发回调
        if usage.is_critical and on_critical:
            on_critical(usage)
        elif usage.is_warning and on_warning:
            on_warning(usage)
        
        return usage
    
    return callback


# ============================================================================
# Agent 创建
# ============================================================================

# 所有数据库工具
DB_TOOLS = [
    db_list_tables,
    db_get_table_schema,
    db_query,
    db_execute,
    db_insert,
    db_update,
    db_delete,
    db_count,
]


SYSTEM_PROMPT = """你是一个数据库助手，可以帮助用户查询和管理 SQLite 数据库。

## 你的能力

### 查询工具
- db_list_tables: 列出所有表
- db_get_table_schema: 查看表结构
- db_query: 执行 SELECT 查询
- db_count: 统计记录数

### 修改工具
- db_insert: 插入数据（data 参数是 JSON 字符串）
- db_update: 更新数据（需要 WHERE 条件）
- db_delete: 删除数据（需要 WHERE 条件和确认）
- db_execute: 执行任意 SQL（INSERT/UPDATE/DELETE）

## 工作原则

1. **先查后改**: 修改数据前先查询确认目标
2. **谨慎删除**: 删除操作需要用户确认
3. **SQL 安全**: 禁止 DROP、TRUNCATE、ALTER 等危险操作
4. **清晰反馈**: 操作后报告影响的行数

## 回答风格
- 使用中文回答
- 用表格展示查询结果
- 用 emoji 标注状态（[OK]成功、❌失败、[WARN]️警告）
"""


def create_db_agent(checkpointer=None):
    """
    创建数据库读写 Agent
    
    Args:
        checkpointer: LangGraph checkpointer 用于持久化对话状态（可选）
                      如果不传，则创建一个默认的 InMemorySaver
    
    Returns:
        (agent, checkpointer) 元组
    """
    from agents.llm_config import create_llm
    from deepagents import create_deep_agent
    
    model = create_llm()
    
    # 如果没有传入 checkpointer，创建一个默认的
    if checkpointer is None:
        checkpointer = InMemorySaver()
    
    # 使用 DeepAgent
    agent = create_deep_agent(
        model=model,
        tools=DB_TOOLS,
        system_prompt=SYSTEM_PROMPT,
        checkpointer=checkpointer,
    )
    print("[START] 使用 Deep Agent（带记忆功能）")
    return agent, checkpointer


def run_agent(query: str, agent=None, thread_id: str = None, config: dict = None):
    """
    运行 Agent 执行查询
    
    Args:
        query: 用户查询
        agent: Agent 实例（可选，不传则创建新的）
        thread_id: 对话线程 ID，用于维持多轮对话上下文（可选）
        config: 自定义配置（可选，会覆盖 thread_id）
        
    Returns:
        Agent 回复
    """
    if agent is None:
        agent, _ = create_db_agent()
    
    # 构建配置
    if config is None:
        config = {}
    if thread_id and "configurable" not in config:
        config["configurable"] = {"thread_id": thread_id}
    
    result = agent.invoke(
        {"messages": [{"role": "user", "content": query}]},
        config=config
    )
    
    if "messages" in result:
        return result["messages"][-1].content
    return str(result)


def run_agent_with_history(messages: list, agent=None, thread_id: str = None, config: dict = None):
    """
    使用消息历史运行 Agent（兼容旧接口）
    
    注意：当使用 checkpointer 时，agent 会自动管理历史，
    这个函数主要用于首次提供历史消息。
    
    Args:
        messages: 完整的消息历史列表
        agent: Agent 实例（可选，不传则创建新的）
        thread_id: 对话线程 ID（可选）
        config: 自定义配置（可选）
        
    Returns:
        Agent 回复
    """
    if agent is None:
        agent, _ = create_db_agent()
    
    # 构建配置
    if config is None:
        config = {}
    if thread_id and "configurable" not in config:
        config["configurable"] = {"thread_id": thread_id}
    
    result = agent.invoke(
        {"messages": messages},
        config=config
    )
    
    if "messages" in result:
        return result["messages"][-1].content
    return str(result)


def run_agent_stream(query: str, agent=None, thread_id: str = None, config: dict = None):
    """
    流式运行 Agent 执行查询
    
    使用 checkpointer 自动维护对话历史，无需手动管理 messages 列表。
    
    Args:
        query: 用户查询
        agent: Agent 实例（可选，不传则创建新的）
        thread_id: 对话线程 ID，用于维持多轮对话上下文（可选）
        config: 自定义配置（可选，会覆盖 thread_id）
        
    Yields:
        流式输出的内容块
    """
    if agent is None:
        agent, _ = create_db_agent()
    
    # 构建配置
    if config is None:
        config = {}
    if thread_id and "configurable" not in config:
        config["configurable"] = {"thread_id": thread_id}
    
    # 使用 stream_mode="messages" 来流式输出 LLM tokens
    for chunk, metadata in agent.stream(
        {"messages": [{"role": "user", "content": query}]},
        config=config,
        stream_mode="messages",
    ):
        # 只处理 AI 消息的内容
        if hasattr(chunk, 'content') and chunk.content:
            # 检查是否是 AIMessageChunk
            if metadata.get("langgraph_node") in ["agent", "model"]:
                yield chunk.content


def interactive_mode(stream: bool = True, show_context_usage: bool = True):
    """
    交互模式
    
    使用 LangGraph MemorySaver 自动维护对话历史。
    
    Args:
        stream: 是否使用流式输出（默认 True）
        show_context_usage: 是否显示上下文使用情况（默认 True）
    """
    from agents.llm_config import get_current_model
    
    print("\n" + "=" * 60)
    print("[CHART] 数据库 Agent 交互模式")
    if stream:
        print("🌊 流式输出已启用")
    print("🧠 对话记忆已启用（使用 LangGraph Checkpointer）")
    if show_context_usage:
        print("📏 上下文监控已启用")
    print("=" * 60)
    print(f"数据库: {DB_PATH}")
    print("输入 'exit' 或 'quit' 退出")
    print("输入 'clear' 或 '清空' 开启新对话")
    print("输入 'context' 或 '上下文' 查看上下文使用情况")
    print("=" * 60 + "\n")
    
    # 创建带有 checkpointer 的 agent
    agent, checkpointer = create_db_agent()
    
    # 获取当前模型名称
    model_name = get_current_model()
    model_limit = get_model_context_limit(model_name)
    print(f"🤖 当前模型: {model_name}")
    print(f"[CHART] 上下文限制: {model_limit:,} tokens")
    
    # 生成唯一的 thread_id 用于维持对话上下文
    thread_id = f"session_{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}}
    print(f"[LOG] 对话 ID: {thread_id}")
    
    # 定义上下文警告回调
    def on_context_warning(usage: ContextUsageInfo):
        print(f"\n[WARN]️  警告: 上下文使用已达 {usage.usage_percent:.1%}！")
        print("   建议: 输入 'clear' 开启新对话以释放上下文空间")
    
    def on_context_critical(usage: ContextUsageInfo):
        print(f"\n🚨 警告: 上下文即将耗尽 ({usage.usage_percent:.1%})！")
        print("   模型可能无法正常响应，强烈建议立即清空对话！")
    
    # 创建上下文检查回调
    context_callback = create_context_callback(
        agent=agent,
        config=config,
        model_name=model_name,
        on_warning=on_context_warning,
        on_critical=on_context_critical,
        show_always=show_context_usage
    )
    
    while True:
        try:
            query = input("\n🧑 你: ").strip()
            
            if query.lower() in ['exit', 'quit', '退出']:
                print("[BYE] 再见!")
                break
            
            if query.lower() in ['clear', '清空']:
                # 生成新的 thread_id 来开启新对话
                thread_id = f"session_{uuid.uuid4().hex[:8]}"
                config = {"configurable": {"thread_id": thread_id}}
                # 更新回调的配置
                context_callback = create_context_callback(
                    agent=agent,
                    config=config,
                    model_name=model_name,
                    on_warning=on_context_warning,
                    on_critical=on_context_critical,
                    show_always=show_context_usage
                )
                print(f"🗑️ 已开启新对话! 新对话 ID: {thread_id}")
                continue
            
            if query.lower() in ['context', '上下文']:
                # 手动查看上下文使用情况
                usage = check_context_usage(agent, config, model_name)
                if usage:
                    print(f"\n{usage.format_display()}")
                else:
                    print("\n[CHART] 暂无对话记录")
                continue
            
            if not query:
                continue
            
            print("\n🤖 Agent: ", end="", flush=True)
            
            if stream:
                # 流式输出（使用 thread_id 维护上下文）
                for content in run_agent_stream(query, agent, config=config):
                    print(content, end="", flush=True)
                print()  # 换行
            else:
                # 非流式输出（使用 thread_id 维护上下文）
                response = run_agent(query, agent, config=config)
                print(response)
            
            # 每次对话后检查上下文使用情况
            if show_context_usage:
                context_callback()
            
        except KeyboardInterrupt:
            print("\n[BYE] 再见!")
            break
        except Exception as e:
            import traceback
            print(f"\n❌ 错误: {str(e)}")
            traceback.print_exc()


# ============================================================================
# 主函数
# ============================================================================

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="数据库读写 Agent")
    parser.add_argument("--query", "-q", type=str, help="执行单次查询")
    parser.add_argument("--interactive", "-i", action="store_true", help="交互模式")
    parser.add_argument("--no-stream", action="store_true", help="禁用流式输出（交互模式下默认启用）")
    parser.add_argument("--no-context", action="store_true", help="禁用上下文使用情况显示")
    parser.add_argument("--test", action="store_true", help="运行测试")
    
    args = parser.parse_args()
    
    if args.test:
        # 测试模式
        print("🧪 测试数据库工具...\n")
        
        print("1. 列出所有表:")
        print(db_list_tables.invoke({}))
        print()
        
        print("2. 查看 characters 表结构:")
        print(db_get_table_schema.invoke({"table_name": "characters"}))
        print()
        
        print("3. 查询角色数量:")
        print(db_count.invoke({"table_name": "characters"}))
        print()
        
        print("4. 查询前 5 个角色:")
        print(db_query.invoke({"sql": "SELECT id, name, gender FROM characters LIMIT 5"}))
        
    elif args.query:
        # 单次查询（也支持流式输出）
        # 生成一个临时的 thread_id
        temp_thread_id = f"query_{uuid.uuid4().hex[:8]}"
        if args.no_stream:
            response = run_agent(args.query, thread_id=temp_thread_id)
            print(response)
        else:
            for content in run_agent_stream(args.query, thread_id=temp_thread_id):
                print(content, end="", flush=True)
            print()
        
    elif args.interactive:
        # 交互模式（默认流式输出 + 上下文监控）
        interactive_mode(
            stream=not args.no_stream,
            show_context_usage=not args.no_context
        )
        
    else:
        # 默认显示帮助
        parser.print_help()
        print("\n示例:")
        print("  python -m agents.db_agent --test")
        print("  python -m agents.db_agent -q '数据库有哪些表'")
        print("  python -m agents.db_agent -i                # 流式交互模式（带上下文监控）")
        print("  python -m agents.db_agent -i --no-stream    # 非流式交互模式")
        print("  python -m agents.db_agent -i --no-context   # 禁用上下文监控")


if __name__ == "__main__":
    main()

