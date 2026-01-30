# -*- coding: utf-8 -*-
"""
🎬 NovelProjectAgent 主类

小说项目助手 Agent 的核心实现:
- 绑定特定项目的 project_id (UUID)
- 使用 Skills 按需加载模式，初始只加载核心工具
- 管理项目的风格、角色、场景、分镜等数据
- 支持增删改查操作

Skills 模式优势:
- 初始工具数从 ~90 个减少到 ~10 个
- 显著降低 token 消耗
- 减少工具选择错误
- 按需加载，用什么加什么

调试模式:
- 使用 set_debug_mode(True) 开启 LangChain 调试日志
- 会输出 LLM 请求/响应、工具调用详情等
"""

import os
import uuid
import warnings
from typing import Optional, Dict, Any, Generator, Tuple, List

# 过滤 Pydantic 的 NotRequired 警告（Python 3.13 + Pydantic 兼容问题）
warnings.filterwarnings(
    "ignore",
    message="typing.NotRequired is not a Python type",
    category=UserWarning,
    module="pydantic"
)

from dotenv import load_dotenv
from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.tools import BaseTool

from .skills_prompts import get_skills_system_prompt

# 加载 .env 文件（如果存在）
load_dotenv()


# ============================================================================
# 调试模式控制
# ============================================================================

# 模块级别的调试状态
_debug_initialized = False
_pretty_callback_handler = None


class PrettyDebugHandler:
    """
    美化的调试日志处理器
    
    提供更易读的工具调用日志格式，替代默认的 LangChain 调试输出
    """
    
    def __init__(self, show_llm: bool = False, show_tool_input: bool = True, 
                 show_tool_output: bool = True, max_output_len: int = 500):
        """
        初始化美化调试处理器
        
        Args:
            show_llm: 是否显示 LLM 调用详情（默认关闭，因为内容太长）
            show_tool_input: 是否显示工具输入参数
            show_tool_output: 是否显示工具输出结果
            max_output_len: 输出内容最大长度（超过则截断）
        """
        from langchain_core.callbacks import BaseCallbackHandler
        
        self.show_llm = show_llm
        self.show_tool_input = show_tool_input
        self.show_tool_output = show_tool_output
        self.max_output_len = max_output_len
        self._handler = None
        self._create_handler()
    
    def _create_handler(self):
        """创建回调处理器"""
        from langchain_core.callbacks import BaseCallbackHandler
        import json
        
        parent = self
        
        class _PrettyCallbackHandler(BaseCallbackHandler):
            """内部回调处理器"""
            
            def on_tool_start(self, serialized, input_str, **kwargs):
                tool_name = serialized.get("name", "unknown")
                print(f"\n{'─'*60}")
                print(f"[TOOL] 工具调用: {tool_name}")
                if parent.show_tool_input:
                    try:
                        # 尝试美化 JSON
                        if isinstance(input_str, str):
                            try:
                                parsed = json.loads(input_str.replace("'", '"'))
                                formatted = json.dumps(parsed, ensure_ascii=False, indent=2)
                            except:
                                formatted = input_str
                        else:
                            formatted = json.dumps(input_str, ensure_ascii=False, indent=2)
                        print(f"[DL] 输入:")
                        for line in formatted.split('\n'):
                            print(f"   {line}")
                    except:
                        print(f"[DL] 输入: {input_str}")
            
            def on_tool_end(self, output, **kwargs):
                if parent.show_tool_output:
                    output_str = str(output)
                    if len(output_str) > parent.max_output_len:
                        output_str = output_str[:parent.max_output_len] + "... (截断)"
                    print(f"📤 输出:")
                    # 尝试美化输出
                    try:
                        parsed = json.loads(output_str)
                        formatted = json.dumps(parsed, ensure_ascii=False, indent=2)
                        for line in formatted.split('\n')[:20]:  # 最多显示20行
                            print(f"   {line}")
                        if len(formatted.split('\n')) > 20:
                            print(f"   ... (更多内容省略)")
                    except:
                        # 非 JSON，直接显示
                        lines = output_str.split('\n')[:15]
                        for line in lines:
                            print(f"   {line[:100]}")
                        if len(lines) > 15:
                            print(f"   ... (更多内容省略)")
                print(f"{'─'*60}")
            
            def on_tool_error(self, error, **kwargs):
                print(f"❌ 工具错误: {error}")
                print(f"{'─'*60}")
            
            def on_llm_start(self, serialized, prompts, **kwargs):
                if parent.show_llm:
                    model = serialized.get("name", serialized.get("id", ["unknown"])[-1])
                    print(f"\n{'═'*60}")
                    print(f"🤖 LLM 调用: {model}")
                    print(f"{'═'*60}")
            
            def on_llm_end(self, response, **kwargs):
                if parent.show_llm:
                    try:
                        text = response.generations[0][0].text
                        if len(text) > 300:
                            text = text[:300] + "..."
                        print(f"💬 LLM 响应: {text}")
                    except:
                        pass
        
        self._handler = _PrettyCallbackHandler()
    
    @property
    def handler(self):
        return self._handler


def set_debug_mode(enabled: bool = True, silent: bool = False, pretty: bool = False):
    """
    开启/关闭 LangChain 调试模式
    
    开启后会输出:
    - LLM 请求和响应的完整内容
    - 工具调用的参数和返回值
    - Agent 决策过程
    
    Args:
        enabled: True 开启调试, False 关闭调试
        silent: 是否静默模式（不输出提示信息）
        pretty: 是否使用美化格式（推荐，更易读）
        
    使用示例:
        from agents.novel_project_agent import set_debug_mode
        set_debug_mode(True)  # 开启调试（原始格式）
        set_debug_mode(True, pretty=True)  # 开启调试（美化格式，推荐）
        
        agent = NovelProjectAgent(project_id="...")
        agent.chat("你好")  # 会输出详细日志
        
    .env 文件配置:
        在项目根目录创建 .env 文件，添加:
        LANGCHAIN_DEBUG=true
        LANGCHAIN_DEBUG_PRETTY=true  # 可选，使用美化格式
    """
    from langchain_core.globals import set_debug, set_verbose
    
    # 检查是否使用美化格式
    if os.environ.get("LANGCHAIN_DEBUG_PRETTY", "").lower() in ("true", "1", "yes"):
        pretty = True
    
    if pretty and enabled:
        # 使用美化格式，不开启默认的 verbose 调试
        set_debug(False)
        set_verbose(False)
        
        # 设置回调处理器
        global _pretty_callback_handler
        _pretty_callback_handler = PrettyDebugHandler(
            show_llm=False,  # 默认不显示 LLM 详情（太长）
            show_tool_input=True,
            show_tool_output=True,
            max_output_len=800,
        )
        
        if not silent:
            print("🎨 LangChain 调试模式已开启（美化格式）")
            print("   [TIP] 工具调用会显示格式化的输入/输出")
    else:
        set_debug(enabled)
        set_verbose(enabled)
        
        if enabled:
            import logging
            logging.getLogger("langchain").setLevel(logging.DEBUG)
            logging.getLogger("langgraph").setLevel(logging.DEBUG)
            if not silent:
                print("🔍 LangChain 调试模式已开启（原始格式）")
        else:
            import logging
            logging.getLogger("langchain").setLevel(logging.WARNING)
            logging.getLogger("langgraph").setLevel(logging.WARNING)
            if not silent:
                print("🔇 LangChain 调试模式已关闭")


def get_debug_callbacks():
    """
    获取调试回调处理器列表
    
    在使用 Agent 时，将返回值添加到 callbacks 参数中：
    
        callbacks = get_debug_callbacks()
        agent.invoke(..., config={"callbacks": callbacks})
    
    Returns:
        回调处理器列表，如果未启用美化调试则返回空列表
    """
    global _pretty_callback_handler
    if _pretty_callback_handler:
        return [_pretty_callback_handler.handler]
    return []


def _auto_init_debug():
    """自动初始化调试模式（只执行一次）"""
    global _debug_initialized
    if _debug_initialized:
        return
    _debug_initialized = True
    
    # 检查环境变量，自动开启调试模式
    debug_enabled = os.environ.get("LANGCHAIN_DEBUG", "").lower() in ("true", "1", "yes")
    pretty_enabled = os.environ.get("LANGCHAIN_DEBUG_PRETTY", "").lower() in ("true", "1", "yes")
    
    if debug_enabled:
        set_debug_mode(True, pretty=pretty_enabled)


# 模块加载时自动检查
_auto_init_debug()


class NovelProjectAgent:
    """
    小说项目助手 Agent（Skills 模式）
    
    使用 Skills 按需加载模式，初始只加载核心查询工具，
    需要操作时通过 load_skill() 动态加载对应技能。
    
    工作流程:
    1. 初始化时绑定 project_id (UUID)
    2. 创建 Skills 模式的工具集（初始 ~10 个）
    3. 用户请求时，Agent 判断是否需要加载技能
    4. 加载技能后执行具体操作
    
    使用示例:
        agent = NovelProjectAgent(project_id="da89bfc0-eba0-4ac8-9f6f-e9de4d33a0b9")
        
        # 查询（直接使用核心工具）
        response = agent.chat("这个项目有多少角色？")
        
        # 操作（Agent 会自动加载技能）
        response = agent.chat("创建一个叫李白的角色")
        
        # 流式输出
        for chunk in agent.chat_stream("列出所有场景"):
            print(chunk, end="", flush=True)
    """
    
    def __init__(
        self,
        project_id: str,
        model: Optional[str] = None,
        checkpointer=None,
        thread_id: Optional[str] = None,
        verbose: bool = True,
    ):
        """
        初始化小说项目助手 Agent（Skills 模式）
        
        Args:
            project_id: 项目 UUID（必须，如 "da89bfc0-eba0-4ac8-9f6f-e9de4d33a0b9"）
            model: 模型名称（可选）
            checkpointer: LangGraph checkpointer 用于持久化对话状态（可选，默认使用全局 SQLite）
            thread_id: 对话线程 ID（可选，用于恢复历史对话）
            verbose: 是否输出详细日志
        """
        self.verbose = verbose
        self.model_name = model
        self._project_id = project_id
        self._db_id: Optional[int] = None
        self._project_name: Optional[str] = None
        
        # 验证项目存在并获取数据库ID
        result = self._resolve_project_id(project_id)
        if not result:
            raise ValueError(f"项目不存在: {project_id}")
        self._db_id, self._project_name = result
        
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
        # 默认使用全局 SQLite checkpointer 实现持久化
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
        
        # 当前线程 ID（如果传入则使用传入的，否则生成新的）
        # 使用传入的 thread_id 可以恢复历史对话上下文
        if thread_id:
            self._thread_id = thread_id
        else:
            self._thread_id = f"project_{self._project_id[:8]}_session_{uuid.uuid4().hex[:8]}"
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
    
    @staticmethod
    def _resolve_project_id(project_id: str) -> Optional[Tuple[int, str]]:
        """
        将 project_id (UUID) 解析为数据库 ID
        
        Args:
            project_id: UUID 字符串
            
        Returns:
            (db_id, name) 元组，如果不存在返回 None
        """
        from backend.db_tools.base_tools import resolve_project_id
        return resolve_project_id(project_id)
    
    def _create_agent(self):
        """创建 Skills 模式的 DeepAgent（使用 Middleware）"""
        try:
            from deepagents import create_deep_agent
            from backend.db_tools import reset_skills
            from .middleware import SkillMiddleware, get_all_tools_for_middleware
            
            # 重置技能状态（新会话）
            reset_skills()
            
            # 获取所有工具（Middleware 会动态过滤）
            self._tools = get_all_tools_for_middleware(self._project_id)
            
            # 创建 SkillMiddleware
            skill_middleware = SkillMiddleware()
            
            # 获取 Skills 模式的系统提示词
            system_prompt = get_skills_system_prompt(self._project_id, self._project_name)
            
            self._agent = create_deep_agent(
                model=self.llm,
                tools=self._tools,
                system_prompt=system_prompt,
                checkpointer=self.checkpointer,
                middleware=[skill_middleware],  # 添加 Middleware
            )
            
            name_display = f" - {self._project_name}" if self._project_name else ""
            total_tools = len(self._tools)
            core_tools = len(skill_middleware._get_available_tool_names([]))
            self._log(f"[START] 小说项目助手 Agent 已启动 [SkillMiddleware 模式]")
            self._log(f"   📖 项目: {self._project_id[:8]}...{name_display}")
            self._log(f"   [TOOL] 注册工具: {total_tools} | 初始可用: {core_tools}")
            self._log(f"   [TIP] 通过 load_skill() 动态加载更多工具")
            
        except ImportError as e:
            self._log(f"[WARN]️ 无法导入依赖: {e}")
            self._agent = None
    
    @property
    def project_id(self) -> str:
        """获取当前项目的 project_id (UUID)"""
        return self._project_id
    
    @property
    def db_id(self) -> Optional[int]:
        """获取当前项目的数据库 ID"""
        return self._db_id
    
    @property
    def project_name(self) -> Optional[str]:
        """获取当前项目名称"""
        return self._project_name
    
    @property
    def agent(self):
        """获取内部 agent 实例"""
        return self._agent
    
    @property
    def tools(self) -> Optional[List[BaseTool]]:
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
        
        会重置技能状态，所有已加载的技能需要重新加载。
        
        Returns:
            新的会话 ID
        """
        from backend.db_tools import reset_skills
        
        # 重置技能状态
        reset_skills()
        
        self._thread_id = f"project_{self._project_id[:8]}_session_{uuid.uuid4().hex[:8]}"
        self._log(f"🗑️ 已开启新对话! 新对话 ID: {self._thread_id}")
        self._log(f"   [TIP] 技能状态已重置，需要时会重新加载")
        return self._thread_id
    
    def switch_project(self, project_id: str) -> bool:
        """
        切换到另一个项目
        
        Args:
            project_id: 新项目的 UUID
            
        Returns:
            是否切换成功
        """
        result = self._resolve_project_id(project_id)
        if not result:
            self._log(f"❌ 项目不存在: {project_id}")
            return False
        
        self._project_id = project_id
        self._db_id, self._project_name = result
        self._create_agent()
        self.new_session()
        self._log(f"[OK] 已切换到项目 {project_id[:8]}...")
        return True
    
    def get_project_info(self) -> Optional[Dict[str, Any]]:
        """
        获取当前项目信息
        
        Returns:
            项目信息字典
        """
        from backend.db_tools.base_tools import get_db_session
        from backend.models.project_db import Project
        
        session = get_db_session()
        try:
            project = session.query(Project).filter(
                Project.project_id == self._project_id
            ).first()
            
            if project:
                return project.to_dict(include_relations=True)
            return None
        finally:
            session.close()
    
    def get_skills_status(self) -> Dict[str, Any]:
        """
        获取当前技能加载状态
        
        Returns:
            技能状态字典
        """
        from backend.db_tools import get_skills_stats
        return get_skills_stats()
    
    def get_loaded_skills(self) -> List[str]:
        """
        获取已加载的技能列表
        
        Returns:
            技能名称列表
        """
        from backend.db_tools import get_loaded_skills
        return get_loaded_skills()
    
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
        
        # 添加调试回调（如果启用了美化调试模式）
        callbacks = get_debug_callbacks()
        config = {
            "configurable": {"thread_id": self._thread_id},
            "callbacks": callbacks,
        }
        
        result = self._agent.invoke(
            {"messages": [{"role": "user", "content": message}]},
            config=config
        )
        
        if "messages" in result:
            return result["messages"][-1].content
        return str(result)
    
    def chat_stream(self, message: str, thread_id: Optional[str] = None) -> Generator[str, None, None]:
        """
        与 Agent 流式对话（纯文本模式，向后兼容）
        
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
        
        # 添加调试回调（如果启用了美化调试模式）
        callbacks = get_debug_callbacks()
        config = {
            "configurable": {"thread_id": self._thread_id},
            "callbacks": callbacks,
        }
        
        for chunk, metadata in self._agent.stream(
            {"messages": [{"role": "user", "content": message}]},
            config=config,
            stream_mode="messages",
        ):
            if hasattr(chunk, 'content') and chunk.content:
                if metadata.get("langgraph_node") in ["agent", "model"]:
                    yield chunk.content
    
    def chat_stream_structured(self, message: str, thread_id: Optional[str] = None) -> Generator[Dict[str, Any], None, None]:
        """
        与 Agent 流式对话（结构化事件模式）
        
        输出结构化的事件流，包含思考过程、工具调用、执行结果等信息。
        
        Args:
            message: 用户消息
            thread_id: 对话线程 ID（可选）
            
        Yields:
            结构化事件字典，格式如下:
            
            # 文本内容
            {"type": "text", "content": "..."}
            
            # 工具调用开始
            {"type": "tool_call", "id": "xxx", "name": "create_character", "args": {...}}
            
            # 工具调用结果
            {"type": "tool_result", "id": "xxx", "name": "create_character", "success": True, "result": "..."}
            
            # 错误
            {"type": "error", "message": "..."}
            
            # 完成
            {"type": "done"}
        """
        if self._agent is None:
            yield {"type": "error", "message": "Agent 未初始化"}
            yield {"type": "done"}
            return
        
        if thread_id:
            self._thread_id = thread_id
        
        # 添加调试回调（如果启用了美化调试模式）
        callbacks = get_debug_callbacks()
        config = {
            "configurable": {"thread_id": self._thread_id},
            "callbacks": callbacks,
        }
        
        # 用于跟踪工具调用
        pending_tool_calls: Dict[str, Dict[str, Any]] = {}
        
        try:
            # 使用多模式流式输出，同时获取 messages 和 updates
            for mode, chunk in self._agent.stream(
                {"messages": [{"role": "user", "content": message}]},
                config=config,
                stream_mode=["messages", "updates"],
            ):
                if mode == "messages":
                    # 处理消息流
                    message_chunk, metadata = chunk
                    node_name = metadata.get("langgraph_node", "")
                    
                    # AI 文本内容
                    if hasattr(message_chunk, 'content') and message_chunk.content:
                        if node_name in ["agent", "model"]:
                            yield {"type": "text", "content": message_chunk.content}
                    
                    # AI 工具调用请求
                    if hasattr(message_chunk, 'tool_call_chunks') and message_chunk.tool_call_chunks:
                        for tool_call_chunk in message_chunk.tool_call_chunks:
                            call_id = tool_call_chunk.get("id") or tool_call_chunk.get("index", "")
                            
                            if call_id and call_id not in pending_tool_calls:
                                # 新的工具调用
                                tool_name = tool_call_chunk.get("name", "")
                                tool_args = tool_call_chunk.get("args", {})
                                
                                if tool_name:
                                    pending_tool_calls[call_id] = {
                                        "name": tool_name,
                                        "args": tool_args if isinstance(tool_args, dict) else {}
                                    }
                                    yield {
                                        "type": "tool_call",
                                        "id": str(call_id),
                                        "name": tool_name,
                                        "args": tool_args if isinstance(tool_args, dict) else {}
                                    }
                    
                    # 工具执行结果消息
                    if hasattr(message_chunk, 'type') and message_chunk.type == "tool":
                        tool_call_id = getattr(message_chunk, 'tool_call_id', None)
                        tool_name = getattr(message_chunk, 'name', '')
                        tool_content = getattr(message_chunk, 'content', '')
                        
                        # 判断是否成功（简单判断：不包含错误关键词）
                        is_success = not any(err in str(tool_content).lower() for err in ['error', 'failed', '失败', '错误'])
                        
                        yield {
                            "type": "tool_result",
                            "id": str(tool_call_id) if tool_call_id else "",
                            "name": tool_name,
                            "success": is_success,
                            "result": tool_content
                        }
                
                elif mode == "updates":
                    # 处理状态更新（可用于获取更详细的执行信息）
                    # updates 是一个字典，key 是节点名，value 是该节点的输出
                    if isinstance(chunk, dict):
                        for node_name, node_output in chunk.items():
                            # 工具节点的输出
                            if node_name == "tools" and isinstance(node_output, dict):
                                messages = node_output.get("messages", [])
                                for msg in messages:
                                    if hasattr(msg, 'type') and msg.type == "tool":
                                        tool_call_id = getattr(msg, 'tool_call_id', None)
                                        tool_name = getattr(msg, 'name', '')
                                        tool_content = getattr(msg, 'content', '')
                                        
                                        is_success = not any(err in str(tool_content).lower() for err in ['error', 'failed', '失败', '错误'])
                                        
                                        yield {
                                            "type": "tool_result",
                                            "id": str(tool_call_id) if tool_call_id else "",
                                            "name": tool_name,
                                            "success": is_success,
                                            "result": tool_content
                                        }
            
            yield {"type": "done"}
            
        except Exception as e:
            yield {"type": "error", "message": str(e)}
            yield {"type": "done"}
    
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
    
    def get_usage_info(self) -> Optional[Dict[str, Any]]:
        """
        获取最后一次对话的 token 使用信息
        
        从最后一条 AI 消息的 usage_metadata 获取精确的 token 消耗。
        
        Returns:
            包含 token 使用信息的字典:
            {
                "input_tokens": int,      # 输入 token 数
                "output_tokens": int,     # 输出 token 数  
                "total_tokens": int,      # 总 token 数
                "message_count": int,     # 消息数量
            }
            如果无法获取则返回 None
        """
        if self._agent is None:
            return None
        
        config = {"configurable": {"thread_id": self._thread_id}}
        
        try:
            state_snapshot = self._agent.get_state(config)
            
            if state_snapshot is None or state_snapshot.values is None:
                return None
            
            messages = state_snapshot.values.get("messages", [])
            
            if not messages:
                return {
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                    "message_count": 0,
                }
            
            # 从后往前找最后一条有 usage_metadata 的消息
            input_tokens = 0
            output_tokens = 0
            total_tokens = 0
            
            for msg in reversed(messages):
                if hasattr(msg, 'usage_metadata') and msg.usage_metadata:
                    usage_meta = msg.usage_metadata
                    # usage_metadata 可能是 dict 或对象
                    if isinstance(usage_meta, dict):
                        input_tokens = usage_meta.get('input_tokens', 0)
                        output_tokens = usage_meta.get('output_tokens', 0)
                        total_tokens = usage_meta.get('total_tokens', 0)
                    else:
                        input_tokens = getattr(usage_meta, 'input_tokens', 0)
                        output_tokens = getattr(usage_meta, 'output_tokens', 0)
                        total_tokens = getattr(usage_meta, 'total_tokens', 0)
                    
                    # 如果没有 total_tokens，自己计算
                    if not total_tokens and (input_tokens or output_tokens):
                        total_tokens = input_tokens + output_tokens
                    
                    break
            
            return {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": total_tokens,
                "message_count": len(messages),
            }
            
        except Exception:
            return None


# ============================================================================
# 工厂函数
# ============================================================================

def create_novel_project_agent(project_id: str, checkpointer=None):
    """
    创建小说项目助手 Agent（SkillMiddleware 模式）
    
    使用 SkillMiddleware 实现真正的动态技能加载：
    - 初始只暴露核心工具
    - 调用 load_skill() 后动态添加对应技能的工具
    
    Args:
        project_id: 项目 UUID
        checkpointer: LangGraph checkpointer 用于持久化对话状态（可选）
    
    Returns:
        (agent, checkpointer) 元组
    """
    from core.config import LLMConfig, get_llm_config
    from deepagents import create_deep_agent
    from backend.db_tools import reset_skills
    from backend.db_tools.base_tools import resolve_project_id
    from .middleware import SkillMiddleware, get_all_tools_for_middleware
    
    # 验证项目存在
    result = resolve_project_id(project_id)
    if not result:
        raise ValueError(f"项目不存在: {project_id}")
    db_id, name = result
    
    # 获取当前配置并启用 streaming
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
        checkpointer = InMemorySaver()
    
    # 重置技能状态
    reset_skills()
    
    # 获取所有工具（Middleware 会动态过滤）
    tools = get_all_tools_for_middleware(project_id)
    
    # 创建 SkillMiddleware
    skill_middleware = SkillMiddleware()
    
    # 获取 Skills 模式的系统提示词
    system_prompt = get_skills_system_prompt(project_id, name)
    
    agent = create_deep_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
        checkpointer=checkpointer,
        middleware=[skill_middleware],  # 添加 Middleware
    )
    
    name_display = f" - {name}" if name else ""
    total_tools = len(tools)
    core_tools = len(skill_middleware._get_available_tool_names([]))
    print(f"[START] 小说项目助手 Agent 已启动 [SkillMiddleware 模式]")
    print(f"   📖 项目: {project_id[:8]}...{name_display}")
    print(f"   [TOOL] 注册工具: {total_tools} | 初始可用: {core_tools}")
    print(f"   [TIP] 通过 load_skill() 动态加载更多工具")
    
    return agent, checkpointer


# ============================================================================
# 便捷函数
# ============================================================================

def run_agent(query: str, project_id: str, agent=None, thread_id: str = None, config: dict = None):
    """
    运行 Agent 执行查询
    
    Args:
        query: 用户查询
        project_id: 项目 UUID
        agent: Agent 实例
        thread_id: 对话线程 ID
        config: 自定义配置
        
    Returns:
        Agent 回复
    """
    if agent is None:
        agent, _ = create_novel_project_agent(project_id)
    
    if config is None:
        config = {}
    if "configurable" not in config:
        config["configurable"] = {"thread_id": thread_id or f"session_{uuid.uuid4().hex[:8]}"}
    elif thread_id:
        config["configurable"]["thread_id"] = thread_id
    
    result = agent.invoke(
        {"messages": [{"role": "user", "content": query}]},
        config=config
    )
    
    if "messages" in result:
        return result["messages"][-1].content
    return str(result)


def run_agent_stream(query: str, project_id: str, agent=None, thread_id: str = None, config: dict = None):
    """
    流式运行 Agent
    
    Args:
        query: 用户查询
        project_id: 项目 UUID
        agent: Agent 实例
        thread_id: 对话线程 ID
        config: 自定义配置
        
    Yields:
        流式输出的内容块
    """
    if agent is None:
        agent, _ = create_novel_project_agent(project_id)
    
    if config is None:
        config = {}
    if "configurable" not in config:
        config["configurable"] = {"thread_id": thread_id or f"session_{uuid.uuid4().hex[:8]}"}
    elif thread_id:
        config["configurable"]["thread_id"] = thread_id
    
    for chunk, metadata in agent.stream(
        {"messages": [{"role": "user", "content": query}]},
        config=config,
        stream_mode="messages",
    ):
        if hasattr(chunk, 'content') and chunk.content:
            if metadata.get("langgraph_node") in ["agent", "model"]:
                yield chunk.content
