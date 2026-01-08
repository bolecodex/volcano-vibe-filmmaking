# -*- coding: utf-8 -*-
"""
🎬 SeedanceVideoAgent

基于字节跳动 Seedance (即舞) 模型的视频生成 Agent，支持多轮对话
"""

import uuid
from typing import Optional, Sequence
from typing_extensions import TypedDict, Annotated

from langchain_core.messages import (
    BaseMessage,
    HumanMessage,
    AIMessage,
    SystemMessage,
    ToolMessage,
)
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.memory import MemorySaver

from .tools import ALL_TOOLS
from .prompts import SYSTEM_PROMPT


# ============================================================================
# 状态定义
# ============================================================================


class AgentState(TypedDict):
    """Agent 状态"""
    messages: Annotated[Sequence[BaseMessage], add_messages]


# ============================================================================
# Agent 图构建
# ============================================================================


def create_agent_graph(llm, tools, system_prompt, checkpointer=None):
    """创建 Agent 图"""

    # 绑定工具到 LLM
    llm_with_tools = llm.bind_tools(tools)

    # 创建工具字典
    tool_map = {tool.name: tool for tool in tools}

    def call_model(state: AgentState):
        """调用模型"""
        messages = state["messages"]
        # 添加系统提示
        if not any(isinstance(m, SystemMessage) for m in messages):
            messages = [SystemMessage(content=system_prompt)] + list(messages)
        response = llm_with_tools.invoke(messages)
        return {"messages": [response]}

    def call_tools(state: AgentState):
        """执行工具调用"""
        last_message = state["messages"][-1]
        tool_calls = last_message.tool_calls

        results = []
        for tool_call in tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]

            if tool_name in tool_map:
                tool = tool_map[tool_name]
                try:
                    result = tool.invoke(tool_args)
                except Exception as e:
                    result = f"工具执行错误: {str(e)}"

                results.append(
                    ToolMessage(
                        content=str(result),
                        tool_call_id=tool_call["id"],
                        name=tool_name,
                    )
                )

        return {"messages": results}

    def should_continue(state: AgentState):
        """判断是否继续"""
        last_message = state["messages"][-1]
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            return "tools"
        return END

    # 构建图
    workflow = StateGraph(AgentState)
    workflow.add_node("agent", call_model)
    workflow.add_node("tools", call_tools)

    workflow.set_entry_point("agent")
    workflow.add_conditional_edges(
        "agent", should_continue, {"tools": "tools", END: END}
    )
    workflow.add_edge("tools", "agent")

    return workflow.compile(checkpointer=checkpointer)


# ============================================================================
# SeedanceVideoAgent 类
# ============================================================================


class SeedanceVideoAgent:
    """
    Seedance 视频生成 Agent

    支持多轮对话的视频生成助手，基于字节跳动 Seedance 模型
    """

    def __init__(
        self,
        model: Optional[str] = None,
        checkpointer=None,
        verbose: bool = True,
    ):
        """
        初始化 Agent

        Args:
            model: LLM 模型名称
            checkpointer: 检查点保存器（用于多轮对话）
            verbose: 是否输出日志
        """
        self.verbose = verbose
        self.model_name = model

        # 创建 LLM
        from core.config import LLMConfig, get_llm_config

        base_config = get_llm_config()
        streaming_config = LLMConfig(
            provider=base_config.provider,
            model=model or base_config.model,
            api_key=base_config.api_key,
            base_url=base_config.base_url,
            temperature=base_config.temperature,
            max_tokens=base_config.max_tokens,
            streaming=True,
            extra_params=base_config.extra_params,
        )
        self.llm = streaming_config.create_llm()

        # Checkpointer
        if checkpointer is None:
            checkpointer = MemorySaver()
        self.checkpointer = checkpointer

        # 创建 Agent
        self._agent = create_agent_graph(
            self.llm, ALL_TOOLS, SYSTEM_PROMPT, self.checkpointer
        )
        self._log("🎬 Seedance 视频生成 Agent 已启动")

        # 当前线程 ID
        self._thread_id = f"seedance_{uuid.uuid4().hex[:8]}"

    def _log(self, message: str):
        if self.verbose:
            print(message)

    @property
    def thread_id(self) -> str:
        return self._thread_id

    @thread_id.setter
    def thread_id(self, value: str):
        self._thread_id = value

    def new_session(self) -> str:
        """开启新对话"""
        self._thread_id = f"seedance_{uuid.uuid4().hex[:8]}"
        self._log(f"🗑️ 已开启新对话! 新对话 ID: {self._thread_id}")
        return self._thread_id

    def chat(self, message: str, thread_id: Optional[str] = None) -> str:
        """
        同步对话
        
        Args:
            message: 用户消息
            thread_id: 可选的线程ID，用于继续之前的对话
            
        Returns:
            Agent 回复
        """
        if thread_id:
            self._thread_id = thread_id

        config = {"configurable": {"thread_id": self._thread_id}}

        result = self._agent.invoke(
            {"messages": [HumanMessage(content=message)]}, config=config
        )

        if "messages" in result and result["messages"]:
            return result["messages"][-1].content
        return str(result)

    def chat_stream(self, message: str, thread_id: Optional[str] = None):
        """
        流式对话（token 级别流式输出）
        
        Args:
            message: 用户消息
            thread_id: 可选的线程ID
            
        Yields:
            流式输出的内容片段（token by token）
        """
        if thread_id:
            self._thread_id = thread_id

        config = {"configurable": {"thread_id": self._thread_id}}

        # 使用 stream_mode="messages" 来流式输出 LLM tokens
        for chunk, metadata in self._agent.stream(
            {"messages": [HumanMessage(content=message)]},
            config=config,
            stream_mode="messages",
        ):
            # 只处理 AI 消息的内容
            if hasattr(chunk, 'content') and chunk.content:
                # 检查是否是 agent 节点的输出
                if metadata.get("langgraph_node") in ["agent", "model"]:
                    yield chunk.content


# ============================================================================
# 工厂函数
# ============================================================================


def create_seedance_video_agent(checkpointer=None):
    """
    创建 SeedanceVideoAgent 实例
    
    Args:
        checkpointer: 检查点保存器
        
    Returns:
        (agent, checkpointer) 元组
    """
    from core.config import LLMConfig, get_llm_config

    base_config = get_llm_config()
    streaming_config = LLMConfig(
        provider=base_config.provider,
        model=base_config.model,
        api_key=base_config.api_key,
        base_url=base_config.base_url,
        temperature=base_config.temperature,
        max_tokens=base_config.max_tokens,
        streaming=True,
        extra_params=base_config.extra_params,
    )
    model = streaming_config.create_llm()

    if checkpointer is None:
        checkpointer = MemorySaver()

    agent = create_agent_graph(model, ALL_TOOLS, SYSTEM_PROMPT, checkpointer)
    print("🎬 Seedance 视频生成 Agent 已启动")
    return agent, checkpointer


# ============================================================================
# 便捷函数
# ============================================================================


def run_agent(query: str, agent=None, thread_id: str = None, config: dict = None):
    """
    运行 Agent 执行查询
    
    Args:
        query: 用户查询
        agent: Agent 实例，不提供则自动创建
        thread_id: 线程ID
        config: 额外配置
        
    Returns:
        Agent 回复
    """
    if agent is None:
        agent, _ = create_seedance_video_agent()

    if config is None:
        config = {}
    if thread_id and "configurable" not in config:
        config["configurable"] = {"thread_id": thread_id}

    result = agent.invoke({"messages": [HumanMessage(content=query)]}, config=config)

    if "messages" in result and result["messages"]:
        return result["messages"][-1].content
    return str(result)


def run_agent_stream(
    query: str, agent=None, thread_id: str = None, config: dict = None
):
    """
    流式运行 Agent（token 级别流式输出）
    
    使用 stream_mode="messages" 流式输出 LLM tokens。
    
    Args:
        query: 用户查询
        agent: Agent 实例（可选，不传则创建新的）
        thread_id: 对话线程 ID，用于维持多轮对话上下文（可选）
        config: 自定义配置（可选，会覆盖 thread_id）
        
    Yields:
        流式输出的内容块（token by token）
        
    使用示例:
        ```python
        from agents.seedance_video_agent import create_seedance_video_agent, run_agent_stream
        
        agent, _ = create_seedance_video_agent()
        for chunk in run_agent_stream("生成一个跳舞视频", agent=agent):
            print(chunk, end="", flush=True)
        ```
    """
    if agent is None:
        agent, _ = create_seedance_video_agent()

    if config is None:
        config = {}
    if thread_id and "configurable" not in config:
        config["configurable"] = {"thread_id": thread_id}

    # 使用 stream_mode="messages" 来流式输出 LLM tokens
    for chunk, metadata in agent.stream(
        {"messages": [HumanMessage(content=query)]},
        config=config,
        stream_mode="messages",
    ):
        # 只处理 AI 消息的内容
        if hasattr(chunk, 'content') and chunk.content:
            # 检查是否是 agent 节点的输出
            if metadata.get("langgraph_node") in ["agent", "model"]:
                yield chunk.content
