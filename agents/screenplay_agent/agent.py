"""
ScreenplayAgent - 小说剧本改编 Agent

输入项目 ID 和改编要求，从数据库读取小说原文，
改编为标准 Markdown 格式剧本并保存到 screenplay 字段。

使用 LangChain v1 的 create_agent 模式。
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Generator, List, Optional

from langchain_core.tools import tool

from core.config import create_llm
from .prompts import (
    SCREENPLAY_SYSTEM, 
    SCREENPLAY_CONVERSION_PROMPT,
    SCREENPLAY_FORMAT_RULES_V1_1,
    get_screenplay_system_with_rules,
)


# ============================================================================
# 全局状态管理（用于工具函数访问）
# ============================================================================

class ScreenplayContext:
    """剧本改编上下文，用于工具函数之间共享状态"""
    
    _instance: Optional["ScreenplayContext"] = None
    
    def __init__(self):
        self.project_id: Optional[str] = None
        self.novel_content: Optional[str] = None
        self.screenplay: Optional[str] = None
        self.project_name: Optional[str] = None
        self.verbose: bool = True
        self.messages: List[str] = []
        # 流式输出相关
        self.streaming: bool = False
        self.on_token: Optional[Callable[[str], None]] = None
    
    @classmethod
    def get_instance(cls) -> "ScreenplayContext":
        """获取单例实例"""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    @classmethod
    def reset(cls):
        """重置单例实例"""
        cls._instance = None
    
    def log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)


# ============================================================================
# 工具定义
# ============================================================================

@tool
def load_novel_from_project(project_id: str) -> str:
    """从项目加载小说原文
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        加载结果说明
    """
    ctx = ScreenplayContext.get_instance()
    
    try:
        from backend.models.project_db import Project, get_project_database
    except ImportError as e:
        return f"数据库模块导入失败: {str(e)}"
    
    db = get_project_database()
    session = db.get_session()
    
    try:
        project = session.query(Project).filter(
            Project.project_id == project_id
        ).first()
        
        if not project:
            return f"项目不存在: {project_id}"
        
        if not project.source_content:
            return "项目没有小说原文内容 (source_content 为空)"
        
        ctx.project_id = project_id
        ctx.novel_content = project.source_content
        ctx.project_name = project.name
        
        ctx.log(f"📖 加载小说：{project.name}")
        ctx.log(f"   原文长度：{len(ctx.novel_content)} 字符")
        
        return f"成功加载小说 [{project.name}]，共 {len(ctx.novel_content)} 字符"
    finally:
        session.close()


@tool
def load_novel_content(content: str) -> str:
    """直接加载小说内容进行剧本改编
    
    Args:
        content: 小说文本内容
        
    Returns:
        加载结果说明
    """
    ctx = ScreenplayContext.get_instance()
    
    if not content or not content.strip():
        return "错误：内容为空"
    
    ctx.novel_content = content
    ctx.log(f"📖 加载小说内容，共 {len(content)} 字符")
    
    return f"成功加载小说内容，共 {len(content)} 字符"


@tool
def convert_to_screenplay(adaptation_requirements: str = "按照电影剧本风格改编，保持原作精髓") -> str:
    """将已加载的小说内容改编为剧本
    
    Args:
        adaptation_requirements: 改编要求/风格说明
        
    Returns:
        改编结果说明
    """
    ctx = ScreenplayContext.get_instance()
    
    if not ctx.novel_content:
        return "错误：请先加载小说内容"
    
    ctx.log(f"🎬 改编要求：{adaptation_requirements}")
    
    # 截断过长内容
    max_chars = 60000
    novel_content = ctx.novel_content
    if len(novel_content) > max_chars:
        novel_content = novel_content[:max_chars] + "\n\n... [内容过长已截断] ..."
        ctx.log(f"   [WARN]️ 内容已截断至 {max_chars} 字符")
    
    # 构建 prompt
    prompt = SCREENPLAY_CONVERSION_PROMPT.format(
        novel_content=novel_content,
        adaptation_requirements=adaptation_requirements,
    )
    
    ctx.log("🎬 正在改编剧本...")
    
    # 调用 LLM
    try:
        from langchain_core.messages import HumanMessage, SystemMessage
        
        model = create_llm()
        # 使用包含完整格式规则的系统提示
        system_content = get_screenplay_system_with_rules()
        messages = [
            SystemMessage(content=system_content),
            HumanMessage(content=prompt),
        ]
        
        # 支持流式输出
        if ctx.streaming:
            collected_content = []
            for chunk in model.stream(messages):
                if hasattr(chunk, 'content') and chunk.content:
                    collected_content.append(chunk.content)
                    if ctx.on_token:
                        ctx.on_token(chunk.content)
            ctx.screenplay = "".join(collected_content).strip()
        else:
            response = model.invoke(messages)
            ctx.screenplay = response.content.strip()
        
    except Exception as e:
        return f"LLM 调用失败: {str(e)}"
    
    ctx.log(f"[OK] 剧本生成完成，共 {len(ctx.screenplay)} 字符")
    
    return f"剧本改编完成，共 {len(ctx.screenplay)} 字符"


@tool
def get_screenplay() -> str:
    """获取生成的剧本内容
    
    Returns:
        剧本内容（Markdown 格式）
    """
    ctx = ScreenplayContext.get_instance()
    
    if not ctx.screenplay:
        return "没有可用的剧本，请先执行改编"
    
    return ctx.screenplay


@tool
def save_screenplay_to_database() -> str:
    """将剧本保存到数据库
    
    Returns:
        保存结果
    """
    ctx = ScreenplayContext.get_instance()
    
    if not ctx.screenplay:
        return "错误：没有可保存的剧本，请先执行改编"
    
    if not ctx.project_id:
        return "错误：没有关联的项目，请先从项目加载小说"
    
    try:
        from backend.models.project_db import Project, get_project_database
        from datetime import datetime
    except ImportError as e:
        return f"数据库模块导入失败: {str(e)}"
    
    db = get_project_database()
    session = db.get_session()
    
    try:
        project = session.query(Project).filter(
            Project.project_id == ctx.project_id
        ).first()
        
        if not project:
            return f"项目不存在: {ctx.project_id}"
        
        project.screenplay = ctx.screenplay
        project.updated_at = datetime.utcnow()
        session.commit()
        
        ctx.log(f"[SAVE] 剧本已保存到项目 [{project.name}]")
        
        return f"剧本已成功保存到项目 [{project.name}]"
    except Exception as e:
        session.rollback()
        return f"保存失败: {str(e)}"
    finally:
        session.close()


@tool
def get_project_screenplay_tool(project_id: str) -> str:
    """获取项目现有的剧本
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        剧本内容或错误信息
    """
    try:
        from backend.models.project_db import Project, get_project_database
    except ImportError as e:
        return f"数据库模块导入失败: {str(e)}"
    
    db = get_project_database()
    session = db.get_session()
    
    try:
        project = session.query(Project).filter(
            Project.project_id == project_id
        ).first()
        
        if not project:
            return f"项目不存在: {project_id}"
        
        if not project.screenplay:
            return "项目暂无剧本"
        
        return project.screenplay
    finally:
        session.close()


# ============================================================================
# Agent 创建函数 (LangChain v1 模式)
# ============================================================================

def create_screenplay_agent(
    model: Any = None,
    project_id: Optional[str] = None,
    verbose: bool = True,
    include_db_tools: bool = True,
):
    """
    创建剧本改编 Agent（LangChain v1 标准方法）
    
    Args:
        model: LLM 模型实例（可选，默认使用全局配置）
        project_id: 项目 UUID（用于自动加载小说）
        verbose: 是否输出详细日志
        include_db_tools: 是否包含数据库操作工具
        
    Returns:
        LangChain Agent 实例
        
    使用示例:
        ```python
        from agents.screenplay_agent import create_screenplay_agent
        
        # 创建 Agent
        agent = create_screenplay_agent()
        
        # 使用 Agent
        result = agent.invoke({
            "messages": [{"role": "user", "content": "将项目 xxx 改编为剧本"}]
        })
        
        # 获取回复
        last_message = result["messages"][-1]
        print(last_message.content)
        ```
    """
    try:
        from langchain.agents import create_agent
    except ImportError as e:
        raise ImportError(
            "需要安装 langchain >= 1.0: pip install langchain"
        ) from e
    
    # 初始化上下文
    ctx = ScreenplayContext.get_instance()
    ctx.project_id = project_id
    ctx.verbose = verbose
    ctx.messages = []
    
    # 获取或创建模型
    if model is None:
        model = create_llm()
    
    # 定义工具列表
    tools = [
        load_novel_from_project,
        load_novel_content,
        convert_to_screenplay,
        get_screenplay,
    ]
    
    if include_db_tools:
        tools.extend([
            save_screenplay_to_database,
            get_project_screenplay_tool,
        ])
    
    # 系统提示词（使用包含完整格式规则的版本）
    system_prompt = f"""{get_screenplay_system_with_rules()}

你可以使用以下工具来完成剧本改编任务:

1. load_novel_from_project - 从项目加载小说原文
2. load_novel_content - 直接加载小说内容
3. convert_to_screenplay - 将小说改编为剧本
4. get_screenplay - 获取生成的剧本
5. save_screenplay_to_database - 保存剧本到数据库
6. get_project_screenplay_tool - 获取项目现有剧本

推荐流程:
1. 先加载小说内容 (load_novel_from_project 或 load_novel_content)
2. 执行剧本改编 (convert_to_screenplay)
3. 查看剧本结果 (get_screenplay)
4. 如需保存，调用 save_screenplay_to_database

回答时请简洁明了，重点展示改编结果。"""

    # 创建 Agent
    agent = create_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
    )
    
    if verbose:
        print("[OK] ScreenplayAgent 创建成功 (LangChain v1 模式)")
    
    return agent


def get_screenplay_tools() -> List:
    """
    获取剧本改编工具列表（不创建 Agent）
    
    适用于需要将工具集成到其他 Agent 中的场景
    
    Returns:
        工具函数列表
    """
    return [
        load_novel_from_project,
        load_novel_content,
        convert_to_screenplay,
        get_screenplay,
        save_screenplay_to_database,
        get_project_screenplay_tool,
    ]


# ============================================================================
# 流式输出函数
# ============================================================================

def run_agent_stream(
    query: str,
    agent=None,
    thread_id: Optional[str] = None,
    config: Optional[Dict] = None,
) -> Generator[str, None, None]:
    """
    流式运行 ScreenplayAgent
    
    使用 stream_mode="messages" 流式输出 LLM tokens。
    
    Args:
        query: 用户查询
        agent: Agent 实例（可选，不传则创建新的）
        thread_id: 对话线程 ID，用于维持多轮对话上下文（可选）
        config: 自定义配置（可选，会覆盖 thread_id）
        
    Yields:
        流式输出的内容块
        
    使用示例:
        ```python
        from agents.screenplay_agent import create_screenplay_agent, run_agent_stream
        
        agent = create_screenplay_agent()
        for chunk in run_agent_stream("将项目 xxx 改编为电影剧本", agent=agent):
            print(chunk, end="", flush=True)
        ```
    """
    if agent is None:
        agent = create_screenplay_agent(verbose=False)
    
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
            # 检查是否是 AI 消息节点
            if metadata.get("langgraph_node") in ["agent", "model"]:
                yield chunk.content


def run_agent(
    query: str,
    agent=None,
    thread_id: Optional[str] = None,
    config: Optional[Dict] = None,
) -> str:
    """
    非流式运行 ScreenplayAgent
    
    Args:
        query: 用户查询
        agent: Agent 实例（可选，不传则创建新的）
        thread_id: 对话线程 ID（可选）
        config: 自定义配置（可选）
        
    Returns:
        Agent 回复
        
    使用示例:
        ```python
        from agents.screenplay_agent import create_screenplay_agent, run_agent
        
        agent = create_screenplay_agent()
        response = run_agent("将项目 xxx 改编为电影剧本", agent=agent)
        print(response)
        ```
    """
    if agent is None:
        agent = create_screenplay_agent(verbose=False)
    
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
        last_message = result["messages"][-1]
        if hasattr(last_message, "content"):
            return last_message.content
        return str(last_message)
    return str(result)


# ============================================================================
# 便捷函数（保持向后兼容）
# ============================================================================

def convert_novel_to_screenplay(
    project_id: str,
    adaptation_requirements: str = "按照电影剧本风格改编，保持原作精髓",
    model: Any = None,
    save_to_db: bool = True,
    verbose: bool = True,
) -> Dict[str, Any]:
    """
    将小说改编为剧本（便捷函数，保持向后兼容）
    
    Args:
        project_id: 项目 UUID
        adaptation_requirements: 改编要求/风格说明
        model: LLM 模型实例（可选）
        save_to_db: 是否保存到数据库
        verbose: 是否输出日志
        
    Returns:
        {
            "success": True/False,
            "screenplay": "Markdown 格式剧本",
            "error": "错误信息（如有）"
        }
    """
    # 初始化上下文
    ctx = ScreenplayContext.get_instance()
    ctx.verbose = verbose
    ctx.messages = []
    
    # 加载小说
    load_result = load_novel_from_project.invoke({"project_id": project_id})
    if "成功" not in load_result:
        return {"success": False, "error": load_result}
    
    # 执行改编
    convert_result = convert_to_screenplay.invoke({
        "adaptation_requirements": adaptation_requirements
    })
    if "完成" not in convert_result:
        return {"success": False, "error": convert_result}
    
    # 保存到数据库
    if save_to_db:
        save_result = save_screenplay_to_database.invoke({})
        if "成功" not in save_result and "已保存" not in save_result:
            return {"success": False, "error": save_result, "screenplay": ctx.screenplay}
    
    return {
        "success": True,
        "screenplay": ctx.screenplay,
        "project_name": ctx.project_name,
        "screenplay_length": len(ctx.screenplay) if ctx.screenplay else 0,
    }


def get_project_screenplay(project_id: str) -> Dict[str, Any]:
    """
    获取项目的剧本（便捷函数，保持向后兼容）
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        {
            "success": True/False,
            "screenplay": "剧本内容",
            "error": "错误信息（如有）"
        }
    """
    try:
        from backend.models.project_db import Project, get_project_database
    except ImportError as e:
        return {"success": False, "error": f"数据库模块导入失败: {str(e)}"}
    
    db = get_project_database()
    session = db.get_session()
    
    try:
        project = session.query(Project).filter(
            Project.project_id == project_id
        ).first()
        
        if not project:
            return {"success": False, "error": f"项目不存在: {project_id}"}
        
        if not project.screenplay:
            return {"success": False, "error": "项目暂无剧本"}
        
        return {
            "success": True,
            "screenplay": project.screenplay,
            "project_name": project.name,
        }
    finally:
        session.close()


# ============================================================================
# 流式便捷函数
# ============================================================================

def convert_novel_to_screenplay_stream(
    project_id: Optional[str] = None,
    novel_content: Optional[str] = None,
    adaptation_requirements: str = "按照电影剧本风格改编，保持原作精髓",
    model: Any = None,
    verbose: bool = True,
) -> Generator[str, None, Dict[str, Any]]:
    """
    流式将小说改编为剧本
    
    支持两种输入方式：
    1. 传入 project_id 从数据库加载小说
    2. 直接传入 novel_content
    
    Args:
        project_id: 项目 UUID（从数据库加载小说）
        novel_content: 小说内容（直接传入）
        adaptation_requirements: 改编要求/风格说明
        model: LLM 模型实例（可选）
        verbose: 是否输出日志
        
    Yields:
        流式输出的剧本内容块
        
    Returns:
        最终返回结果字典 {"success": bool, "screenplay": str, ...}
        
    使用示例:
        ```python
        from agents.screenplay_agent import convert_novel_to_screenplay_stream
        
        # 方式1：从项目加载
        result = None
        for chunk in convert_novel_to_screenplay_stream(project_id="xxx"):
            print(chunk, end="", flush=True)
            result = chunk  # 最后一个值是结果字典
        
        # 方式2：直接传入内容
        for chunk in convert_novel_to_screenplay_stream(novel_content="小说内容..."):
            print(chunk, end="", flush=True)
        ```
    """
    from langchain_core.messages import HumanMessage, SystemMessage
    
    # 初始化上下文
    ctx = ScreenplayContext.get_instance()
    ctx.verbose = verbose
    ctx.messages = []
    ctx.streaming = True
    ctx.screenplay = None
    
    result = {"success": False, "screenplay": None}
    
    # 加载小说内容
    if project_id:
        load_result = load_novel_from_project.invoke({"project_id": project_id})
        if "成功" not in load_result:
            result["error"] = load_result
            return result
    elif novel_content:
        load_result = load_novel_content.invoke({"content": novel_content})
        if "成功" not in load_result:
            result["error"] = load_result
            return result
    else:
        result["error"] = "请提供 project_id 或 novel_content"
        return result
    
    if not ctx.novel_content:
        result["error"] = "小说内容加载失败"
        return result
    
    ctx.log(f"🎬 改编要求：{adaptation_requirements}")
    
    # 截断过长内容
    max_chars = 60000
    content = ctx.novel_content
    if len(content) > max_chars:
        content = content[:max_chars] + "\n\n... [内容过长已截断] ..."
        ctx.log(f"   [WARN]️ 内容已截断至 {max_chars} 字符")
    
    # 构建 prompt
    prompt = SCREENPLAY_CONVERSION_PROMPT.format(
        novel_content=content,
        adaptation_requirements=adaptation_requirements,
    )
    
    ctx.log("🎬 正在流式生成剧本...")
    
    # 获取或创建模型
    if model is None:
        model = create_llm()
    
    # 使用包含完整格式规则的系统提示
    system_content = get_screenplay_system_with_rules()
    messages = [
        SystemMessage(content=system_content),
        HumanMessage(content=prompt),
    ]
    
    # 流式生成
    collected_content = []
    try:
        for chunk in model.stream(messages):
            if hasattr(chunk, 'content') and chunk.content:
                collected_content.append(chunk.content)
                yield chunk.content
        
        ctx.screenplay = "".join(collected_content).strip()
        ctx.log(f"[OK] 剧本生成完成，共 {len(ctx.screenplay)} 字符")
        
        result = {
            "success": True,
            "screenplay": ctx.screenplay,
            "project_name": ctx.project_name,
            "screenplay_length": len(ctx.screenplay),
        }
    except Exception as e:
        result = {"success": False, "error": f"LLM 调用失败: {str(e)}"}
    
    return result


def convert_content_to_screenplay_stream(
    novel_content: str,
    adaptation_requirements: str = "按照电影剧本风格改编，保持原作精髓",
    model: Any = None,
    verbose: bool = True,
) -> Generator[str, None, None]:
    """
    流式将小说内容改编为剧本（简化版本，直接 yield 内容）
    
    Args:
        novel_content: 小说内容
        adaptation_requirements: 改编要求/风格说明
        model: LLM 模型实例（可选）
        verbose: 是否输出日志
        
    Yields:
        流式输出的剧本内容块
        
    使用示例:
        ```python
        from agents.screenplay_agent import convert_content_to_screenplay_stream
        
        for chunk in convert_content_to_screenplay_stream("小说内容..."):
            print(chunk, end="", flush=True)
        ```
    """
    from langchain_core.messages import HumanMessage, SystemMessage
    
    # 初始化上下文
    ctx = ScreenplayContext.get_instance()
    ctx.verbose = verbose
    ctx.messages = []
    ctx.streaming = True
    
    # 加载内容
    ctx.novel_content = novel_content
    
    if verbose:
        print(f"📖 加载小说内容，共 {len(novel_content)} 字符")
        print(f"🎬 改编要求：{adaptation_requirements}")
    
    # 截断过长内容
    max_chars = 60000
    content = novel_content
    if len(content) > max_chars:
        content = content[:max_chars] + "\n\n... [内容过长已截断] ..."
        if verbose:
            print(f"   [WARN]️ 内容已截断至 {max_chars} 字符")
    
    # 构建 prompt
    prompt = SCREENPLAY_CONVERSION_PROMPT.format(
        novel_content=content,
        adaptation_requirements=adaptation_requirements,
    )
    
    if verbose:
        print("🎬 正在流式生成剧本...")
    
    # 获取或创建模型
    if model is None:
        model = create_llm()
    
    # 使用包含完整格式规则的系统提示
    system_content = get_screenplay_system_with_rules()
    messages = [
        SystemMessage(content=system_content),
        HumanMessage(content=prompt),
    ]
    
    # 流式生成
    collected_content = []
    try:
        for chunk in model.stream(messages):
            if hasattr(chunk, 'content') and chunk.content:
                collected_content.append(chunk.content)
                yield chunk.content
        
        ctx.screenplay = "".join(collected_content).strip()
        if verbose:
            print(f"\n[OK] 剧本生成完成，共 {len(ctx.screenplay)} 字符")
    except Exception as e:
        if verbose:
            print(f"\n❌ LLM 调用失败: {str(e)}")
