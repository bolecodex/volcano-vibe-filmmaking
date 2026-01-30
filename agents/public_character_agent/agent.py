# -*- coding: utf-8 -*-
"""
🎭 PublicCharacterCreatorAgent 主类

公共角色库创建助手 Agent 的核心实现:
- 不绑定项目，操作全局公共资源库
- 支持角色的创建、查询、更新、删除
- 支持角色预览图生成
- 通过 SSE 推送操作结果到前端

与 NovelProjectAgent 的差异:
- 无需 project_id 绑定
- 工具数量少（~7个），无需 Skills 动态加载
- 操作对象是 PublicCharacter 而非 Character
"""

import uuid
import warnings
from typing import Optional, Dict, Any, Generator, List

# 过滤 Pydantic 的 NotRequired 警告
warnings.filterwarnings(
    "ignore",
    message="typing.NotRequired is not a Python type",
    category=UserWarning,
    module="pydantic"
)

from dotenv import load_dotenv
from langgraph.checkpoint.memory import InMemorySaver

from .prompts import get_system_prompt

# 加载 .env 文件
load_dotenv()


class PublicCharacterCreatorAgent:
    """
    公共角色库创建助手 Agent
    
    用于在公共角色库中创建和管理角色的 AI 助手。
    不绑定特定项目，操作全局公共资源库。
    
    使用示例:
        agent = PublicCharacterCreatorAgent()
        
        # 创建角色
        response = agent.chat("创建一个白衣剑客角色，性格洒脱不羁")
        
        # 流式输出
        for chunk in agent.chat_stream("列出所有古风角色"):
            print(chunk, end="", flush=True)
    """
    
    def __init__(
        self,
        model: Optional[str] = None,
        checkpointer=None,
        thread_id: Optional[str] = None,
        verbose: bool = True,
    ):
        """
        初始化公共角色库创建助手 Agent
        
        Args:
            model: 模型名称（可选）
            checkpointer: LangGraph checkpointer 用于持久化对话状态（可选）
            thread_id: 对话线程 ID（可选，用于恢复历史对话）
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
            streaming=True,
            extra_params=base_config.extra_params,
        )
        self.llm = streaming_config.create_llm()
        
        # Checkpointer（用于对话记忆）
        if checkpointer is None:
            try:
                from backend.services.checkpointer_service import get_checkpointer
                checkpointer = get_checkpointer()
            except ImportError:
                checkpointer = InMemorySaver()
        self.checkpointer = checkpointer
        
        # 创建 Agent
        self._agent = None
        self._tools = None
        self._create_agent()
        
        # 线程 ID
        if thread_id:
            self._thread_id = thread_id
        else:
            self._thread_id = f"public_char_session_{uuid.uuid4().hex[:8]}"
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
    
    def _create_agent(self):
        """创建 Agent"""
        try:
            from deepagents import create_deep_agent
            from backend.db_tools.public_library_tools import PUBLIC_LIBRARY_TOOLS
            
            # 公共库工具数量少，直接加载全部
            self._tools = PUBLIC_LIBRARY_TOOLS
            
            # 获取系统提示词
            system_prompt = get_system_prompt()
            
            self._agent = create_deep_agent(
                model=self.llm,
                tools=self._tools,
                system_prompt=system_prompt,
                checkpointer=self.checkpointer,
            )
            
            self._log(f"🎭 公共角色库助手 Agent 已启动")
            self._log(f"   [TOOL] 可用工具: {len(self._tools)}")
            
        except ImportError as e:
            self._log(f"[WARN]️ 无法导入依赖: {e}")
            self._agent = None
    
    @property
    def agent(self):
        """获取内部 agent 实例"""
        return self._agent
    
    @property
    def tools(self) -> Optional[List]:
        """获取当前工具列表"""
        return self._tools
    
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
        self._thread_id = f"public_char_session_{uuid.uuid4().hex[:8]}"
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
            thread_id: 可选的线程 ID（用于特定对话上下文）
            
        Returns:
            Agent 的回复文本
        """
        if self._agent is None:
            return "❌ Agent 未初始化"
        
        tid = thread_id or self._thread_id
        config = {"configurable": {"thread_id": tid}}
        
        try:
            result = self._agent.invoke(
                {"messages": [{"role": "user", "content": message}]},
                config=config,
            )
            
            # 提取最后一条消息
            if result and "messages" in result:
                last_msg = result["messages"][-1]
                if hasattr(last_msg, "content"):
                    return last_msg.content
                return str(last_msg)
            return str(result)
            
        except Exception as e:
            return f"❌ 执行出错: {str(e)}"
    
    def chat_stream(
        self,
        message: str,
        thread_id: Optional[str] = None,
    ) -> Generator[str, None, None]:
        """
        与 Agent 对话（流式输出）
        
        Args:
            message: 用户消息
            thread_id: 可选的线程 ID
            
        Yields:
            Agent 回复的文本片段
        """
        if self._agent is None:
            yield "❌ Agent 未初始化"
            return
        
        tid = thread_id or self._thread_id
        config = {"configurable": {"thread_id": tid}}
        
        try:
            for chunk, metadata in self._agent.stream(
                {"messages": [{"role": "user", "content": message}]},
                config=config,
                stream_mode="messages",
            ):
                # 提取流式消息内容
                if hasattr(chunk, 'content') and chunk.content:
                    # 只输出 AI 节点的消息
                    if metadata.get("langgraph_node") in ["agent", "model"]:
                        yield chunk.content
                            
        except Exception as e:
            yield f"\n❌ 流式执行出错: {str(e)}"
    
    def chat_stream_structured(
        self,
        message: str,
        thread_id: Optional[str] = None,
    ) -> Generator[Dict[str, Any], None, None]:
        """
        与 Agent 对话（结构化流式输出）
        
        返回结构化的事件对象，便于前端处理。
        
        Args:
            message: 用户消息
            thread_id: 可选的线程 ID
            
        Yields:
            结构化事件字典:
            - {"type": "text", "content": "..."}
            - {"type": "tool_call", "name": "...", "args": {...}}
            - {"type": "tool_result", "name": "...", "result": "..."}
            - {"type": "error", "message": "..."}
            - {"type": "done"}
        """
        if self._agent is None:
            yield {"type": "error", "message": "Agent 未初始化"}
            return
        
        tid = thread_id or self._thread_id
        config = {"configurable": {"thread_id": tid}}
        
        try:
            for chunk, metadata in self._agent.stream(
                {"messages": [{"role": "user", "content": message}]},
                config=config,
                stream_mode="messages",
            ):
                node = metadata.get("langgraph_node", "")
                
                # AI 文本输出
                if node in ["agent", "model"] and hasattr(chunk, "content") and chunk.content:
                    yield {"type": "text", "content": chunk.content}
                
                # 工具调用（从 tool_call_chunks 获取）
                if hasattr(chunk, "tool_call_chunks") and chunk.tool_call_chunks:
                    for tool_call_chunk in chunk.tool_call_chunks:
                        if tool_call_chunk.get("name"):
                            yield {
                                "type": "tool_call",
                                "name": tool_call_chunk.get("name", "unknown"),
                                "args": tool_call_chunk.get("args", {}),
                            }
                
                # 工具结果
                if node == "tools" and hasattr(chunk, "content"):
                    tool_name = getattr(chunk, "name", "unknown")
                    yield {
                        "type": "tool_result",
                        "name": tool_name,
                        "result": chunk.content,
                    }
            
            yield {"type": "done"}
            
        except Exception as e:
            yield {"type": "error", "message": str(e)}
