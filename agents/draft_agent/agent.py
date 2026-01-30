# -*- coding: utf-8 -*-
"""
🎬 DraftAgent

基于 pyJianYingDraft 的剪映草稿编辑 Agent
支持多轮对话和自主决策调用工具
"""

import uuid
from typing import Optional, Sequence, Callable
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
from backend.services.jianying_draft import set_jianying_draft_folder
from .prompts import SYSTEM_PROMPT


# ============================================================================
# 常量配置
# ============================================================================

MAX_TOOL_ITERATIONS = 15  # 最大工具调用轮次，防止无限循环


# ============================================================================
# 状态定义
# ============================================================================


class AgentState(TypedDict):
    """Agent 状态"""

    messages: Annotated[Sequence[BaseMessage], add_messages]
    tool_call_count: int  # 工具调用计数


# ============================================================================
# Agent 图构建
# ============================================================================


def create_agent_graph(
    llm,
    tools,
    system_prompt,
    checkpointer=None,
    on_tool_call: Optional[Callable[[str, dict, str], None]] = None,
    max_iterations: int = MAX_TOOL_ITERATIONS,
):
    """
    创建 Agent 图

    Args:
        llm: LLM 实例
        tools: 工具列表
        system_prompt: 系统提示词
        checkpointer: 检查点保存器
        on_tool_call: 工具调用回调 (tool_name, tool_args, result) -> None
        max_iterations: 最大工具调用轮次
    """

    # 绑定工具到 LLM
    llm_with_tools = llm.bind_tools(tools)

    # 创建工具字典
    tool_map = {tool.name: tool for tool in tools}

    def call_model(state: AgentState):
        """调用模型"""
        messages = list(state["messages"])

        # 添加系统提示
        if not any(isinstance(m, SystemMessage) for m in messages):
            messages = [SystemMessage(content=system_prompt)] + messages

        response = llm_with_tools.invoke(messages)
        return {"messages": [response]}

    def call_tools(state: AgentState):
        """执行工具调用"""
        last_message = state["messages"][-1]
        tool_calls = last_message.tool_calls
        current_count = state.get("tool_call_count", 0)

        results = []
        for tool_call in tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]

            if tool_name in tool_map:
                tool = tool_map[tool_name]
                try:
                    result = tool.invoke(tool_args)
                except Exception as e:
                    result = f"❌ 工具执行错误: {str(e)}"

                # 回调通知
                if on_tool_call:
                    on_tool_call(tool_name, tool_args, str(result))

                results.append(
                    ToolMessage(
                        content=str(result),
                        tool_call_id=tool_call["id"],
                        name=tool_name,
                    )
                )
            else:
                results.append(
                    ToolMessage(
                        content=f"❌ 未知工具: {tool_name}",
                        tool_call_id=tool_call["id"],
                        name=tool_name,
                    )
                )

        return {"messages": results, "tool_call_count": current_count + 1}

    def should_continue(state: AgentState):
        """判断是否继续"""
        last_message = state["messages"][-1]
        current_count = state.get("tool_call_count", 0)

        # 检查是否超过最大迭代次数
        if current_count >= max_iterations:
            return END

        # 检查是否有工具调用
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
# DraftAgent 类
# ============================================================================


class DraftAgent:
    """
    剪映草稿编辑 Agent

    基于 pyJianYingDraft 实现，支持：
    - 多轮对话（通过 MemorySaver 保存对话历史）
    - 自主决策调用工具（LLM 根据用户意图自动选择工具）
    - 工具调用过程可视化
    """

    def __init__(
        self,
        draft_folder: Optional[str] = None,
        model: Optional[str] = None,
        checkpointer=None,
        verbose: bool = True,
        show_tool_calls: bool = True,
        max_iterations: int = MAX_TOOL_ITERATIONS,
    ):
        """
        初始化 Agent

        Args:
            draft_folder: 剪映草稿文件夹路径，不指定则使用默认路径
            model: LLM 模型名称
            checkpointer: 检查点保存器
            verbose: 是否输出日志
            show_tool_calls: 是否显示工具调用过程
            max_iterations: 最大工具调用轮次
        """
        self.verbose = verbose
        self.show_tool_calls = show_tool_calls
        self.model_name = model
        self.max_iterations = max_iterations

        # 设置草稿文件夹
        if draft_folder:
            set_jianying_draft_folder(draft_folder)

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

        # Checkpointer - 用于保存对话历史，实现多轮对话
        if checkpointer is None:
            checkpointer = MemorySaver()
        self.checkpointer = checkpointer

        # 工具调用回调
        def on_tool_call(name: str, args: dict, result: str):
            if self.show_tool_calls:
                self._log(f"  [TOOL] 调用工具: {name}")
                if args:
                    args_str = ", ".join(f"{k}={v}" for k, v in list(args.items())[:3])
                    self._log(f"     参数: {args_str}")

        # 创建 Agent
        self._agent = create_agent_graph(
            self.llm,
            ALL_TOOLS,
            SYSTEM_PROMPT,
            self.checkpointer,
            on_tool_call=on_tool_call,
            max_iterations=max_iterations,
        )
        self._log("[START] 剪映草稿编辑 Agent 已启动（基于 pyJianYingDraft）")
        self._log(f"   支持多轮对话 [v] | 自主决策 [v] | 最大工具轮次: {max_iterations}")

        # 当前线程 ID - 同一个 thread_id 共享对话历史
        self._thread_id = f"draft_{uuid.uuid4().hex[:8]}"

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
        """开启新对话（清空对话历史）"""
        self._thread_id = f"draft_{uuid.uuid4().hex[:8]}"
        self._log(f"🗑️ 已开启新对话! 新对话 ID: {self._thread_id}")
        return self._thread_id

    def chat(self, message: str, thread_id: Optional[str] = None) -> str:
        """
        同步对话

        Args:
            message: 用户消息
            thread_id: 对话线程ID，相同ID共享对话历史

        Returns:
            Agent 回复
        """
        if thread_id:
            self._thread_id = thread_id

        config = {"configurable": {"thread_id": self._thread_id}}

        result = self._agent.invoke(
            {"messages": [HumanMessage(content=message)], "tool_call_count": 0},
            config=config,
        )

        if "messages" in result and result["messages"]:
            return result["messages"][-1].content
        return str(result)

    def chat_stream(self, message: str, thread_id: Optional[str] = None):
        """
        流式对话

        Args:
            message: 用户消息
            thread_id: 对话线程ID

        Yields:
            Agent 回复片段
        """
        if thread_id:
            self._thread_id = thread_id

        config = {"configurable": {"thread_id": self._thread_id}}

        for event in self._agent.stream(
            {"messages": [HumanMessage(content=message)], "tool_call_count": 0},
            config=config,
            stream_mode="values",
        ):
            if "messages" in event and event["messages"]:
                last_msg = event["messages"][-1]
                if isinstance(last_msg, AIMessage) and last_msg.content:
                    yield last_msg.content

    def get_history(self) -> list:
        """获取当前对话历史"""
        config = {"configurable": {"thread_id": self._thread_id}}
        state = self._agent.get_state(config)
        if state and state.values:
            return list(state.values.get("messages", []))
        return []

    def clear_history(self):
        """清空当前对话历史（开启新会话）"""
        return self.new_session()


# ============================================================================
# 工厂函数
# ============================================================================


def create_draft_agent(
    draft_folder: Optional[str] = None,
    checkpointer=None,
    show_tool_calls: bool = True,
):
    """创建 DraftAgent 实例"""
    from core.config import LLMConfig, get_llm_config

    # 设置草稿文件夹
    if draft_folder:
        set_jianying_draft_folder(draft_folder)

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

    # 工具调用回调
    def on_tool_call(name: str, args: dict, result: str):
        if show_tool_calls:
            print(f"  [TOOL] 调用工具: {name}")

    agent = create_agent_graph(
        model, ALL_TOOLS, SYSTEM_PROMPT, checkpointer, on_tool_call=on_tool_call
    )
    print("[START] 剪映草稿编辑 Agent 已启动")
    print("   支持多轮对话 [v] | 自主决策 [v]")
    return agent, checkpointer


# ============================================================================
# 便捷函数
# ============================================================================


def run_agent(query: str, agent=None, thread_id: str = None, config: dict = None):
    """运行 Agent 执行查询"""
    if agent is None:
        agent, _ = create_draft_agent()

    if config is None:
        config = {}
    if thread_id and "configurable" not in config:
        config["configurable"] = {"thread_id": thread_id}

    result = agent.invoke(
        {"messages": [HumanMessage(content=query)], "tool_call_count": 0}, config=config
    )

    if "messages" in result and result["messages"]:
        return result["messages"][-1].content
    return str(result)


def run_agent_stream(
    query: str, agent=None, thread_id: str = None, config: dict = None
):
    """流式运行 Agent"""
    if agent is None:
        agent, _ = create_draft_agent()

    if config is None:
        config = {}
    if thread_id and "configurable" not in config:
        config["configurable"] = {"thread_id": thread_id}

    for event in agent.stream(
        {"messages": [HumanMessage(content=query)], "tool_call_count": 0},
        config=config,
        stream_mode="values",
    ):
        if "messages" in event and event["messages"]:
            last_msg = event["messages"][-1]
            if isinstance(last_msg, AIMessage) and last_msg.content:
                yield last_msg.content
