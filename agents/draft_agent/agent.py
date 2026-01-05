# -*- coding: utf-8 -*-
"""
🎬 DraftAgent 主类

剪映草稿编辑 Agent 的核心实现:
- 创建空白草稿
- 添加图片、视频、音频、字幕
- 支持动画、转场、变速等效果
"""

import uuid
from typing import Optional, Dict, Any, Annotated, Sequence
from typing_extensions import TypedDict

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.memory import MemorySaver

from .tools import ALL_TOOLS as DRAFT_TOOLS
from .prompts import SYSTEM_PROMPT


# 定义状态
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]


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
                result = tool.invoke(tool_args)
                from langchain_core.messages import ToolMessage
                results.append(ToolMessage(
                    content=str(result),
                    tool_call_id=tool_call["id"],
                    name=tool_name
                ))
        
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
    workflow.add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
    workflow.add_edge("tools", "agent")
    
    return workflow.compile(checkpointer=checkpointer)


class DraftAgent:
    """
    剪映草稿编辑 Agent
    
    通过自然语言对话创建和编辑剪映草稿
    """
    
    def __init__(
        self,
        model: Optional[str] = None,
        checkpointer=None,
        verbose: bool = True,
    ):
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
            self.llm, DRAFT_TOOLS, SYSTEM_PROMPT, self.checkpointer
        )
        self._log("🚀 剪映草稿编辑 Agent 已启动（带记忆功能）")
        
        # 当前线程 ID
        self._thread_id = f"draft_session_{uuid.uuid4().hex[:8]}"
    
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
        self._thread_id = f"draft_session_{uuid.uuid4().hex[:8]}"
        self._log(f"🗑️ 已开启新对话! 新对话 ID: {self._thread_id}")
        return self._thread_id
    
    def chat(self, message: str, thread_id: Optional[str] = None) -> str:
        if thread_id:
            self._thread_id = thread_id
        
        config = {"configurable": {"thread_id": self._thread_id}}
        
        result = self._agent.invoke(
            {"messages": [HumanMessage(content=message)]},
            config=config
        )
        
        if "messages" in result and result["messages"]:
            return result["messages"][-1].content
        return str(result)
    
    def chat_stream(self, message: str, thread_id: Optional[str] = None):
        if thread_id:
            self._thread_id = thread_id
        
        config = {"configurable": {"thread_id": self._thread_id}}
        
        for event in self._agent.stream(
            {"messages": [HumanMessage(content=message)]},
            config=config,
            stream_mode="values",
        ):
            if "messages" in event and event["messages"]:
                last_msg = event["messages"][-1]
                if isinstance(last_msg, AIMessage) and last_msg.content:
                    yield last_msg.content


# ============================================================================
# 工厂函数
# ============================================================================

def create_draft_agent(checkpointer=None):
    """创建剪映草稿编辑 Agent"""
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
    
    agent = create_agent_graph(model, DRAFT_TOOLS, SYSTEM_PROMPT, checkpointer)
    print("🚀 剪映草稿编辑 Agent 已启动")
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
        {"messages": [HumanMessage(content=query)]},
        config=config
    )
    
    if "messages" in result and result["messages"]:
        return result["messages"][-1].content
    return str(result)


def run_agent_stream(query: str, agent=None, thread_id: str = None, config: dict = None):
    """流式运行 Agent"""
    if agent is None:
        agent, _ = create_draft_agent()
    
    if config is None:
        config = {}
    if thread_id and "configurable" not in config:
        config["configurable"] = {"thread_id": thread_id}
    
    for event in agent.stream(
        {"messages": [HumanMessage(content=query)]},
        config=config,
        stream_mode="values",
    ):
        if "messages" in event and event["messages"]:
            last_msg = event["messages"][-1]
            if isinstance(last_msg, AIMessage) and last_msg.content:
                yield last_msg.content
