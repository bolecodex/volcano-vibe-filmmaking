# -*- coding: utf-8 -*-
"""
🎭 CharacterCreatorAgent 主类

角色创建 Agent 的核心实现:
- 根据用户自然语言指令创建和管理角色
- 查询现有角色库
- 自动检查角色信息完整性
- 生成模板供用户选择
- 保存角色到数据库
"""

import uuid
from typing import Optional, Dict, Any

from langgraph.checkpoint.memory import InMemorySaver

from .tools import CHARACTER_TOOLS
from .prompts import SYSTEM_PROMPT


class CharacterCreatorAgent:
    """
    角色创建 Agent
    
    工作流程:
    1. 接收用户创建角色的请求
    2. 收集角色信息（名字、性别、风格等）
    3. 展示模板供用户选择
    4. 生成完整角色描述和提示词
    5. 保存角色到数据库
    
    使用示例:
        agent = CharacterCreatorAgent()
        response = agent.chat("帮我创建一个女剑客")
        print(response)
    """
    
    def __init__(
        self,
        model: Optional[str] = None,
        checkpointer=None,
        verbose: bool = True,
    ):
        """
        初始化角色创建 Agent
        
        Args:
            model: 模型名称（可选）
            checkpointer: LangGraph checkpointer 用于持久化对话状态（可选）
            verbose: 是否输出详细日志
        """
        self.verbose = verbose
        self.model_name = model
        
        # 创建 LLM（启用流式输出）
        from core.config import LLMConfig, get_llm_config
        base_config = get_llm_config()
        streaming_config = LLMConfig(
            provider=base_config.provider,
            model=model or base_config.model,
            api_key=base_config.api_key,
            base_url=base_config.base_url,
            temperature=base_config.temperature,
            max_tokens=base_config.max_tokens,
            streaming=True,  # 🔑 关键：启用流式输出
            extra_params=base_config.extra_params,
        )
        self.llm = streaming_config.create_llm()
        
        # Checkpointer（用于对话记忆）
        if checkpointer is None:
            checkpointer = InMemorySaver()
        self.checkpointer = checkpointer
        
        # 创建 Agent
        self._agent = None
        self._create_agent()
        
        # 当前线程 ID
        self._thread_id = f"character_session_{uuid.uuid4().hex[:8]}"
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
    
    def _create_agent(self):
        """创建 DeepAgent"""
        try:
            from deepagents import create_deep_agent
            
            self._agent = create_deep_agent(
                model=self.llm,
                tools=CHARACTER_TOOLS,
                system_prompt=SYSTEM_PROMPT,
                checkpointer=self.checkpointer,
            )
            self._log("[START] 角色创建 Agent 已启动（带记忆功能）")
        except ImportError as e:
            self._log(f"[WARN]️ 无法导入 deepagents: {e}")
            self._agent = None
    
    @property
    def agent(self):
        """获取内部 agent 实例"""
        return self._agent
    
    @property
    def thread_id(self) -> str:
        """获取当前线程 ID"""
        return self._thread_id
    
    @thread_id.setter
    def thread_id(self, value: str):
        """设置线程 ID"""
        self._thread_id = value
    
    def new_session(self) -> str:
        """
        开启新会话
        
        Returns:
            新的会话 ID
        """
        self._thread_id = f"character_session_{uuid.uuid4().hex[:8]}"
        self._log(f"🗑️ 已开启新对话! 新对话 ID: {self._thread_id}")
        return self._thread_id
    
    # ========================================================================
    # 公共接口
    # ========================================================================
    
    def chat(self, message: str, thread_id: Optional[str] = None) -> str:
        """
        与 Agent 对话（非流式）
        
        Args:
            message: 用户消息
            thread_id: 对话线程 ID（可选）
            
        Returns:
            Agent 回复
        """
        if self._agent is None:
            return "❌ Agent 未初始化"
        
        if thread_id:
            self._thread_id = thread_id
        
        config = {"configurable": {"thread_id": self._thread_id}}
        
        result = self._agent.invoke(
            {"messages": [{"role": "user", "content": message}]},
            config=config
        )
        
        if "messages" in result:
            return result["messages"][-1].content
        return str(result)
    
    def chat_stream(self, message: str, thread_id: Optional[str] = None):
        """
        与 Agent 流式对话
        
        Args:
            message: 用户消息
            thread_id: 对话线程 ID（可选）
            
        Yields:
            流式输出的内容块
        """
        if self._agent is None:
            yield "❌ Agent 未初始化"
            return
        
        if thread_id:
            self._thread_id = thread_id
        
        config = {"configurable": {"thread_id": self._thread_id}}
        
        for chunk, metadata in self._agent.stream(
            {"messages": [{"role": "user", "content": message}]},
            config=config,
            stream_mode="messages",
        ):
            if hasattr(chunk, 'content') and chunk.content:
                if metadata.get("langgraph_node") in ["agent", "model"]:
                    yield chunk.content
    
    def get_state(self) -> Optional[Dict[str, Any]]:
        """
        获取当前对话状态
        
        Returns:
            对话状态
        """
        if self._agent is None:
            return None
        
        config = {"configurable": {"thread_id": self._thread_id}}
        try:
            state = self._agent.get_state(config)
            if state and state.values:
                return state.values
        except Exception:
            pass
        return None


# ============================================================================
# 工厂函数（保持向后兼容）
# ============================================================================

def create_character_creator_agent(checkpointer=None):
    """
    创建角色创建 Agent
    
    这是一个工厂函数，保持与旧版本 API 的兼容性。
    
    Args:
        checkpointer: LangGraph checkpointer 用于持久化对话状态（可选）
    
    Returns:
        (agent, checkpointer) 元组
    """
    from core.config import LLMConfig, get_llm_config
    from deepagents import create_deep_agent
    
    # 获取当前配置并启用 streaming
    base_config = get_llm_config()
    streaming_config = LLMConfig(
        provider=base_config.provider,
        model=base_config.model,
        api_key=base_config.api_key,
        base_url=base_config.base_url,
        temperature=base_config.temperature,
        max_tokens=base_config.max_tokens,
        streaming=True,  # 🔑 关键：启用流式输出
        extra_params=base_config.extra_params,
    )
    model = streaming_config.create_llm()
    
    if checkpointer is None:
        checkpointer = InMemorySaver()
    
    agent = create_deep_agent(
        model=model,
        tools=CHARACTER_TOOLS,
        system_prompt=SYSTEM_PROMPT,
        checkpointer=checkpointer,
    )
    print("[START] 角色创建 Agent 已启动（带记忆功能，流式输出已启用）")
    return agent, checkpointer


# ============================================================================
# 便捷函数
# ============================================================================

def run_agent(query: str, agent=None, thread_id: str = None, config: dict = None):
    """
    运行 Agent 执行查询
    
    Args:
        query: 用户查询
        agent: Agent 实例
        thread_id: 对话线程 ID
        config: 自定义配置
        
    Returns:
        Agent 回复
    """
    if agent is None:
        agent, _ = create_character_creator_agent()
    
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


def run_agent_stream(query: str, agent=None, thread_id: str = None, config: dict = None):
    """
    流式运行 Agent
    
    Args:
        query: 用户查询
        agent: Agent 实例
        thread_id: 对话线程 ID
        config: 自定义配置
        
    Yields:
        流式输出的内容块
    """
    if agent is None:
        agent, _ = create_character_creator_agent()
    
    if config is None:
        config = {}
    if thread_id and "configurable" not in config:
        config["configurable"] = {"thread_id": thread_id}
    
    for chunk, metadata in agent.stream(
        {"messages": [{"role": "user", "content": query}]},
        config=config,
        stream_mode="messages",
    ):
        if hasattr(chunk, 'content') and chunk.content:
            if metadata.get("langgraph_node") in ["agent", "model"]:
                yield chunk.content

