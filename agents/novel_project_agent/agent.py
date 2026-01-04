# -*- coding: utf-8 -*-
"""
🎬 NovelProjectAgent 主类

小说项目助手 Agent 的核心实现:
- 绑定特定项目的 analysis_id (UUID)
- 管理项目的风格、角色、场景、分镜等数据
- 支持增删改查操作
"""

import uuid
from typing import Optional, Dict, Any, Generator

from langgraph.checkpoint.memory import InMemorySaver

from .prompts import get_system_prompt
from .tools import create_all_tools, resolve_analysis_id, set_project_context
from .tools.project_tools import get_db


class NovelProjectAgent:
    """
    小说项目助手 Agent
    
    绑定一个项目的 analysis_id (UUID)，对该项目的所有数据进行增删改查操作。
    
    工作流程:
    1. 初始化时绑定 analysis_id (UUID)
    2. 创建项目专属的工具集
    3. 接收用户指令，执行相应操作
    4. 返回操作结果
    
    使用示例:
        agent = NovelProjectAgent(analysis_id="da89bfc0-eba0-4ac8-9f6f-e9de4d33a0b9")
        response = agent.chat("这个项目有多少角色？")
        print(response)
        
        # 流式输出
        for chunk in agent.chat_stream("列出所有场景"):
            print(chunk, end="", flush=True)
        
        # 切换项目
        agent.switch_project("another-uuid-here")
    """
    
    def __init__(
        self,
        analysis_id: str,
        model: Optional[str] = None,
        checkpointer=None,
        verbose: bool = True,
    ):
        """
        初始化小说项目助手 Agent
        
        Args:
            analysis_id: 项目 UUID（必须，如 "da89bfc0-eba0-4ac8-9f6f-e9de4d33a0b9"）
            model: 模型名称（可选）
            checkpointer: LangGraph checkpointer 用于持久化对话状态（可选）
            verbose: 是否输出详细日志
        """
        self.verbose = verbose
        self.model_name = model
        self._analysis_id = analysis_id
        self._db_id: Optional[int] = None
        self._project_title: Optional[str] = None
        
        # 验证项目存在并获取数据库ID
        result = resolve_analysis_id(analysis_id)
        if not result:
            raise ValueError(f"项目不存在: {analysis_id}")
        self._db_id, self._project_title = result
        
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
            checkpointer = InMemorySaver()
        self.checkpointer = checkpointer
        
        # 创建 Agent
        self._agent = None
        self._tools = None
        self._create_agent()
        
        # 当前线程 ID
        self._thread_id = f"project_{self._analysis_id[:8]}_session_{uuid.uuid4().hex[:8]}"
    
    def _log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
    
    def _create_agent(self):
        """创建 DeepAgent"""
        try:
            from deepagents import create_deep_agent
            
            # 设置项目上下文
            set_project_context(self._analysis_id)
            
            # 创建绑定项目的工具集
            self._tools = create_all_tools(self._analysis_id)
            
            # 获取项目专属的系统提示词
            system_prompt = get_system_prompt(self._analysis_id, self._project_title)
            
            self._agent = create_deep_agent(
                model=self.llm,
                tools=self._tools,
                system_prompt=system_prompt,
                checkpointer=self.checkpointer,
            )
            title_display = f" - {self._project_title}" if self._project_title else ""
            self._log(f"🚀 小说项目助手 Agent 已启动（{self._analysis_id[:8]}...{title_display}）")
        except ImportError as e:
            self._log(f"⚠️ 无法导入 deepagents: {e}")
            self._agent = None
    
    @property
    def analysis_id(self) -> str:
        """获取当前项目的 analysis_id (UUID)"""
        return self._analysis_id
    
    @property
    def db_id(self) -> Optional[int]:
        """获取当前项目的数据库 ID"""
        return self._db_id
    
    @property
    def project_title(self) -> Optional[str]:
        """获取当前项目标题"""
        return self._project_title
    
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
        self._thread_id = f"project_{self._analysis_id[:8]}_session_{uuid.uuid4().hex[:8]}"
        self._log(f"🗑️ 已开启新对话! 新对话 ID: {self._thread_id}")
        return self._thread_id
    
    def switch_project(self, analysis_id: str) -> bool:
        """
        切换到另一个项目
        
        Args:
            analysis_id: 新项目的 UUID
            
        Returns:
            是否切换成功
        """
        result = resolve_analysis_id(analysis_id)
        if not result:
            self._log(f"❌ 项目不存在: {analysis_id}")
            return False
        
        self._analysis_id = analysis_id
        self._db_id, self._project_title = result
        self._create_agent()
        self.new_session()
        self._log(f"✅ 已切换到项目 {analysis_id[:8]}...")
        return True
    
    def get_project_info(self) -> Optional[Dict[str, Any]]:
        """
        获取当前项目信息
        
        Returns:
            项目信息字典
        """
        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute("""
                SELECT na.id, na.analysis_id, na.source_file, na.import_status,
                       na.created_at, na.updated_at, na.novel_title, na.author,
                       s.title, s.genre
                FROM novel_analyses na
                LEFT JOIN synopses s ON na.id = s.analysis_id
                WHERE na.analysis_id = ?
            """, (self._analysis_id,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    "id": row["id"],
                    "analysis_id": row["analysis_id"],
                    "source_file": row["source_file"],
                    "title": row["novel_title"] or row["title"],
                    "author": row["author"],
                    "genre": row["genre"],
                    "import_status": row["import_status"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            return None
        except Exception:
            conn.close()
            return None
    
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
    
    def chat_stream(self, message: str, thread_id: Optional[str] = None) -> Generator[str, None, None]:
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
# 工厂函数
# ============================================================================

def create_novel_project_agent(analysis_id: str, checkpointer=None):
    """
    创建小说项目助手 Agent
    
    Args:
        analysis_id: 项目 UUID
        checkpointer: LangGraph checkpointer 用于持久化对话状态（可选）
    
    Returns:
        (agent, checkpointer) 元组
    """
    from core.config import LLMConfig, get_llm_config
    from deepagents import create_deep_agent
    
    # 验证项目存在
    result = resolve_analysis_id(analysis_id)
    if not result:
        raise ValueError(f"项目不存在: {analysis_id}")
    db_id, title = result
    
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
    
    # 设置项目上下文
    set_project_context(analysis_id)
    
    # 创建工具
    tools = create_all_tools(analysis_id)
    
    # 获取系统提示词
    system_prompt = get_system_prompt(analysis_id, title)
    
    agent = create_deep_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
        checkpointer=checkpointer,
    )
    title_display = f" - {title}" if title else ""
    print(f"🚀 小说项目助手 Agent 已启动（{analysis_id[:8]}...{title_display}）")
    return agent, checkpointer


# ============================================================================
# 便捷函数
# ============================================================================

def run_agent(query: str, analysis_id: str, agent=None, thread_id: str = None, config: dict = None):
    """
    运行 Agent 执行查询
    
    Args:
        query: 用户查询
        analysis_id: 项目 UUID
        agent: Agent 实例
        thread_id: 对话线程 ID
        config: 自定义配置
        
    Returns:
        Agent 回复
    """
    if agent is None:
        agent, _ = create_novel_project_agent(analysis_id)
    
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


def run_agent_stream(query: str, analysis_id: str, agent=None, thread_id: str = None, config: dict = None):
    """
    流式运行 Agent
    
    Args:
        query: 用户查询
        analysis_id: 项目 UUID
        agent: Agent 实例
        thread_id: 对话线程 ID
        config: 自定义配置
        
    Yields:
        流式输出的内容块
    """
    if agent is None:
        agent, _ = create_novel_project_agent(analysis_id)
    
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
