# -*- coding: utf-8 -*-
"""
📦🏞️ PublicLibraryAgent - 公共道具库/场景库创建助手

通用的公共资源库 Agent，通过 resource_type 参数区分道具和场景。
"""

import uuid
import warnings
from typing import Optional, Dict, Any, Generator, List

warnings.filterwarnings("ignore", message="typing.NotRequired is not a Python type", category=UserWarning, module="pydantic")

from dotenv import load_dotenv
from langgraph.checkpoint.memory import InMemorySaver

load_dotenv()


class PublicLibraryAgent:
    """
    公共资源库创建助手（道具/场景通用）
    
    Args:
        resource_type: "prop" 或 "scene"
    """
    
    def __init__(
        self,
        resource_type: str = "prop",
        model: Optional[str] = None,
        checkpointer=None,
        thread_id: Optional[str] = None,
        verbose: bool = True,
    ):
        self.resource_type = resource_type
        self.verbose = verbose
        self.model_name = model
        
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
        
        if checkpointer is None:
            try:
                from backend.services.checkpointer_service import get_checkpointer
                checkpointer = get_checkpointer()
            except ImportError:
                checkpointer = InMemorySaver()
        self.checkpointer = checkpointer
        
        self._agent = None
        self._tools = None
        self._create_agent()
        
        prefix = "prop" if resource_type == "prop" else "scene"
        self._thread_id = thread_id or f"public_{prefix}_session_{uuid.uuid4().hex[:8]}"
    
    def _log(self, message: str):
        if self.verbose:
            print(message)
    
    def _create_agent(self):
        try:
            from deepagents import create_deep_agent
            
            if self.resource_type == "prop":
                from backend.db_tools.public_library_tools import PUBLIC_PROP_TOOLS
                from .prompts import get_prop_system_prompt
                self._tools = PUBLIC_PROP_TOOLS
                system_prompt = get_prop_system_prompt()
                label = "道具库"
            else:
                from backend.db_tools.public_library_tools import PUBLIC_SCENE_TOOLS
                from .prompts import get_scene_system_prompt
                self._tools = PUBLIC_SCENE_TOOLS
                system_prompt = get_scene_system_prompt()
                label = "场景库"
            
            self._agent = create_deep_agent(
                model=self.llm,
                tools=self._tools,
                system_prompt=system_prompt,
                checkpointer=self.checkpointer,
            )
            self._log(f"📦 公共{label}助手 Agent 已启动 (工具: {len(self._tools)})")
            
        except ImportError as e:
            self._log(f"[WARN] 无法导入依赖: {e}")
            self._agent = None
    
    @property
    def agent(self):
        return self._agent
    
    @property
    def tools(self) -> Optional[List]:
        return self._tools
    
    @property
    def thread_id(self) -> str:
        return self._thread_id
    
    @thread_id.setter
    def thread_id(self, value: str):
        self._thread_id = value
    
    def new_session(self) -> str:
        prefix = "prop" if self.resource_type == "prop" else "scene"
        self._thread_id = f"public_{prefix}_session_{uuid.uuid4().hex[:8]}"
        return self._thread_id
    
    def chat(self, message: str, thread_id: Optional[str] = None) -> str:
        if self._agent is None:
            return "Agent 未初始化"
        tid = thread_id or self._thread_id
        config = {"configurable": {"thread_id": tid}}
        try:
            result = self._agent.invoke(
                {"messages": [{"role": "user", "content": message}]},
                config=config,
            )
            if result and "messages" in result:
                last_msg = result["messages"][-1]
                if hasattr(last_msg, "content"):
                    return last_msg.content
                return str(last_msg)
            return str(result)
        except Exception as e:
            return f"执行出错: {str(e)}"
    
    def chat_stream(self, message: str, thread_id: Optional[str] = None) -> Generator[str, None, None]:
        if self._agent is None:
            yield "Agent 未初始化"
            return
        tid = thread_id or self._thread_id
        config = {"configurable": {"thread_id": tid}}
        try:
            for chunk, metadata in self._agent.stream(
                {"messages": [{"role": "user", "content": message}]},
                config=config,
                stream_mode="messages",
            ):
                if hasattr(chunk, 'content') and chunk.content:
                    if metadata.get("langgraph_node") in ["agent", "model"]:
                        yield chunk.content
        except Exception as e:
            yield f"\n执行出错: {str(e)}"
    
    def chat_stream_structured(self, message: str, thread_id: Optional[str] = None) -> Generator[Dict[str, Any], None, None]:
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
                if node in ["agent", "model"] and hasattr(chunk, "content") and chunk.content:
                    yield {"type": "text", "content": chunk.content}
                if hasattr(chunk, "tool_call_chunks") and chunk.tool_call_chunks:
                    for tc in chunk.tool_call_chunks:
                        if tc.get("name"):
                            yield {"type": "tool_call", "name": tc.get("name", "unknown"), "args": tc.get("args", {})}
                if node == "tools" and hasattr(chunk, "content"):
                    yield {"type": "tool_result", "name": getattr(chunk, "name", "unknown"), "result": chunk.content}
            yield {"type": "done"}
        except Exception as e:
            yield {"type": "error", "message": str(e)}
