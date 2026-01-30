"""
StylePromptAgent - 小说风格提示词生成 Agent

根据输入的小说内容，分析并生成详细的美术风格提示词。
支持将结果保存到数据库的 StyleAnchor 表。

使用 LangChain v1 的 create_agent 模式。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from langchain_core.tools import tool

from core.config import create_llm, get_llm_config
from .extractor import StylePromptExtractor, StylePromptResult, StyleLibrary
from .prompts import STYLE_PROMPT_SYSTEM


# ============================================================================
# 全局状态管理（用于工具函数访问）
# ============================================================================

class StylePromptContext:
    """风格提示词上下文，用于工具函数之间共享状态"""
    
    _instance: Optional["StylePromptContext"] = None
    
    def __init__(self):
        self.extractor: Optional[StylePromptExtractor] = None
        self.project_id: Optional[str] = None
        self._db_id: Optional[int] = None
        self.verbose: bool = True
        self.messages: List[str] = []
    
    @classmethod
    def get_instance(cls) -> "StylePromptContext":
        """获取单例实例"""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    @classmethod
    def reset(cls):
        """重置单例实例"""
        cls._instance = None
    
    def init_extractor(self, llm: Any = None, streaming: bool = False, 
                       on_token: Optional[callable] = None, use_database: bool = True):
        """初始化提取器"""
        if llm is None:
            llm = create_llm()
        self.extractor = StylePromptExtractor(
            llm=llm,
            streaming=streaming,
            on_token=on_token,
            use_database=use_database,
        )
    
    def log(self, message: str):
        """输出日志"""
        if self.verbose:
            print(message)
        self.messages.append(message)
    
    def _resolve_project_id(self) -> Optional[int]:
        """将项目 UUID 解析为数据库主键 ID"""
        if self._db_id:
            return self._db_id
        
        if not self.project_id:
            return None
        
        try:
            from backend.db_tools.base_tools import resolve_project_id
            result = resolve_project_id(self.project_id)
            if result:
                self._db_id = result[0]
                return self._db_id
        except ImportError:
            pass
        
        return None


# ============================================================================
# 工具定义
# ============================================================================

@tool
def load_novel_content(content: str) -> str:
    """加载小说内容进行风格分析
    
    Args:
        content: 小说文本内容
        
    Returns:
        加载结果说明
    """
    ctx = StylePromptContext.get_instance()
    if ctx.extractor is None:
        ctx.init_extractor()
    
    result = ctx.extractor.load_novel_content(content)
    if result.get("success"):
        return f"成功加载小说内容，共 {result['content_length']} 字符"
    return f"加载失败: {result.get('error')}"


@tool
def load_novel_file(file_path: str) -> str:
    """从文件加载小说内容进行风格分析
    
    Args:
        file_path: 小说文件路径
        
    Returns:
        加载结果说明
    """
    ctx = StylePromptContext.get_instance()
    if ctx.extractor is None:
        ctx.init_extractor()
    
    result = ctx.extractor.load_novel_file(file_path)
    if result.get("success"):
        return f"成功加载文件 {file_path}，共 {result['content_length']} 字符"
    return f"加载失败: {result.get('error')}"


@tool
def analyze_style_lite() -> str:
    """轻量级风格分析，用于风格库匹配
    
    分析小说的核心风格特征：题材类型、情绪基调、时代背景、视觉方向
    
    Returns:
        轻量分析结果
    """
    ctx = StylePromptContext.get_instance()
    if ctx.extractor is None:
        return "错误：请先加载小说内容"
    
    result = ctx.extractor.analyze_style_lite()
    if "error" in result:
        return f"分析失败: {result['error']}"
    
    analysis = result["analysis"]
    return (
        f"轻量分析完成:\n"
        f"- 题材类型: {analysis.get('genre', '未知')}\n"
        f"- 情绪基调: {analysis.get('mood', '未知')}\n"
        f"- 时代背景: {analysis.get('era', '未知')}\n"
        f"- 视觉方向: {analysis.get('visual_direction', '未知')}\n"
        f"- 关键词: {', '.join(analysis.get('keywords', []))}"
    )


@tool
def match_style() -> str:
    """从风格库中匹配最佳风格
    
    根据分析结果，从预定义的风格库中选择最匹配的风格
    
    Returns:
        匹配结果
    """
    ctx = StylePromptContext.get_instance()
    if ctx.extractor is None:
        return "错误：请先加载小说内容"
    
    result = ctx.extractor.match_style()
    if "error" in result:
        return f"匹配失败: {result['error']}"
    
    matched = result.get("matched_style", {})
    return (
        f"风格匹配完成:\n"
        f"- 匹配风格: {matched.get('name', '未知')} (ID: {matched.get('id', 0)})\n"
        f"- 风格描述: {matched.get('description', '')[:100]}...\n"
        f"- 匹配理由: {result.get('match_reason', '')}\n"
        f"- 置信度: {result.get('confidence', 0):.0%}"
    )


@tool
def run_style_matching() -> str:
    """执行完整的风格库匹配流程（推荐使用）
    
    自动执行: 轻量分析 -> 风格匹配
    
    Returns:
        完整的匹配结果
    """
    ctx = StylePromptContext.get_instance()
    if ctx.extractor is None:
        return "错误：请先加载小说内容"
    
    result = ctx.extractor.run_style_matching()
    if "error" in result:
        return f"匹配失败: {result['error']}"
    
    return result["formatted_output"]


@tool
def get_style_result() -> str:
    """获取当前的风格匹配结果
    
    Returns:
        风格匹配结果的格式化输出
    """
    ctx = StylePromptContext.get_instance()
    if ctx.extractor is None or ctx.extractor.state.result is None:
        return "没有可用的结果，请先进行风格分析"
    
    return ctx.extractor.state.result.to_formatted_output()


@tool
def get_style_anchor_data() -> str:
    """获取可保存到 StyleAnchor 表的数据
    
    Returns:
        StyleAnchor 格式的数据
    """
    ctx = StylePromptContext.get_instance()
    if ctx.extractor is None or ctx.extractor.state.result is None:
        return "没有可用的结果，请先进行风格分析"
    
    data = ctx.extractor.state.result.to_style_anchor_dict()
    lines = ["StyleAnchor 数据:"]
    for key, value in data.items():
        if value is not None:
            if isinstance(value, list):
                lines.append(f"  {key}: {', '.join(str(v) for v in value)}")
            else:
                lines.append(f"  {key}: {value}")
    return "\n".join(lines)


@tool
def list_style_templates(category: Optional[str] = None) -> str:
    """列出可用的风格模版
    
    Args:
        category: 分类筛选（anime/realistic/comic/watercolor/3d/pixel/sketch）
        
    Returns:
        模版列表
    """
    try:
        library = StyleLibrary.get_instance(use_database=True)
        styles = library.styles
        
        if not styles:
            return "暂无风格模版"
        
        if category:
            styles = [s for s in styles if s.get("category") == category]
        
        lines = [f"风格模版列表 (共 {len(styles)} 个):"]
        for s in styles[:20]:  # 限制显示数量
            builtin = " [内置]" if s.get("is_builtin") else ""
            lines.append(f"  ID {s['id']}: {s['name']}{builtin}")
            if s.get('description'):
                lines.append(f"    描述: {s['description'][:50]}...")
        
        return "\n".join(lines)
    except Exception as e:
        return f"查询失败: {str(e)}"


@tool
def save_style_to_database(project_id: str) -> str:
    """将风格结果保存到数据库的 StyleAnchor 表
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        保存结果
    """
    ctx = StylePromptContext.get_instance()
    if ctx.extractor is None or ctx.extractor.state.result is None:
        return "没有可保存的结果，请先进行风格分析"
    
    ctx.project_id = project_id
    ctx._db_id = None  # 清除缓存
    
    # 解析项目 ID
    db_id = ctx._resolve_project_id()
    if not db_id:
        return f"项目不存在: {project_id}"
    
    try:
        from backend.models.project_db import StyleAnchor, get_project_database
        from datetime import datetime
        
        db = get_project_database()
        session = db.get_session()
        
        try:
            result = ctx.extractor.state.result
            anchor_data = result.to_style_anchor_dict()
            
            # 查找现有的 StyleAnchor
            style_anchor = session.query(StyleAnchor).filter(
                StyleAnchor.project_id == db_id
            ).first()
            
            if style_anchor:
                # 更新现有记录
                for key, value in anchor_data.items():
                    if value is not None:
                        setattr(style_anchor, key, value)
                style_anchor.updated_at = datetime.utcnow()
                action = "更新"
            else:
                # 创建新记录
                style_anchor = StyleAnchor(
                    project_id=db_id,
                    **anchor_data
                )
                session.add(style_anchor)
                action = "创建"
            
            session.commit()
            return f"成功{action}风格锚点 (ID: {style_anchor.id})"
        finally:
            session.close()
            
    except ImportError as e:
        return f"数据库模块导入失败: {str(e)}"
    except Exception as e:
        return f"保存到数据库失败: {str(e)}"


# ============================================================================
# Agent 创建函数 (LangChain v1 模式)
# ============================================================================

def create_style_prompt_agent(
    model: Any = None,
    project_id: Optional[str] = None,
    verbose: bool = True,
    streaming: bool = False,
    on_token: Optional[callable] = None,
    use_database: bool = True,
    include_db_tools: bool = True,
):
    """
    创建风格提示词生成 Agent（LangChain v1 标准方法）
    
    Args:
        model: LLM 模型实例（可选，默认使用全局配置）
        project_id: 项目 UUID（用于保存到数据库）
        verbose: 是否输出详细日志
        streaming: 是否启用流式输出
        on_token: 流式输出时的 token 回调函数
        use_database: 是否使用数据库读取风格模版
        include_db_tools: 是否包含数据库保存工具
        
    Returns:
        LangChain Agent 实例
        
    使用示例:
        ```python
        from agents.style_prompt_agent import create_style_prompt_agent
        
        # 创建 Agent
        agent = create_style_prompt_agent()
        
        # 使用 Agent
        result = agent.invoke({
            "messages": [{"role": "user", "content": "分析这段小说的风格: ..."}]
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
    ctx = StylePromptContext.get_instance()
    ctx.project_id = project_id
    ctx.verbose = verbose
    ctx.messages = []
    
    # 获取或创建模型
    if model is None:
        model = create_llm()
    
    # 初始化提取器
    ctx.init_extractor(
        llm=model,
        streaming=streaming,
        on_token=on_token,
        use_database=use_database,
    )
    
    # 定义工具列表
    tools = [
        load_novel_content,
        load_novel_file,
        analyze_style_lite,
        match_style,
        run_style_matching,
        get_style_result,
        get_style_anchor_data,
        list_style_templates,
    ]
    
    if include_db_tools:
        tools.append(save_style_to_database)
    
    # 系统提示词
    system_prompt = f"""{STYLE_PROMPT_SYSTEM}

你可以使用以下工具来分析小说风格并生成提示词:

1. load_novel_content - 加载小说内容
2. load_novel_file - 从文件加载小说
3. analyze_style_lite - 轻量级风格分析
4. match_style - 从风格库匹配最佳风格
5. run_style_matching - 一键完成分析和匹配（推荐）
6. get_style_result - 获取结果
7. list_style_templates - 查看可用风格模版
8. save_style_to_database - 保存到数据库

推荐流程:
1. 先加载小说内容 (load_novel_content 或 load_novel_file)
2. 执行风格匹配 (run_style_matching)
3. 如需保存，调用 save_style_to_database

回答时请简洁明了，突出匹配结果和关键信息。"""

    # 创建 Agent
    agent = create_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
    )
    
    if verbose:
        print("[OK] StylePromptAgent 创建成功 (LangChain v1 模式)")
    
    return agent


def get_style_prompt_tools() -> List:
    """
    获取风格提示词工具列表（不创建 Agent）
    
    适用于需要将工具集成到其他 Agent 中的场景
    
    Returns:
        工具函数列表
    """
    return [
        load_novel_content,
        load_novel_file,
        analyze_style_lite,
        match_style,
        run_style_matching,
        get_style_result,
        get_style_anchor_data,
        list_style_templates,
        save_style_to_database,
    ]


# ============================================================================
# 流式输出函数
# ============================================================================

from typing import Generator

def run_agent_stream(
    query: str,
    agent=None,
    thread_id: Optional[str] = None,
    config: Optional[Dict] = None,
) -> Generator[str, None, None]:
    """
    流式运行 StylePromptAgent
    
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
        from agents.style_prompt_agent import create_style_prompt_agent, run_agent_stream
        
        agent = create_style_prompt_agent()
        for chunk in run_agent_stream("分析这段小说的风格...", agent=agent):
            print(chunk, end="", flush=True)
        ```
    """
    if agent is None:
        agent = create_style_prompt_agent(verbose=False)
    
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
    非流式运行 StylePromptAgent
    
    Args:
        query: 用户查询
        agent: Agent 实例（可选，不传则创建新的）
        thread_id: 对话线程 ID（可选）
        config: 自定义配置（可选）
        
    Returns:
        Agent 回复
        
    使用示例:
        ```python
        from agents.style_prompt_agent import create_style_prompt_agent, run_agent
        
        agent = create_style_prompt_agent()
        response = run_agent("分析这段小说的风格...", agent=agent)
        print(response)
        ```
    """
    if agent is None:
        agent = create_style_prompt_agent(verbose=False)
    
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


def analyze_novel_style_stream(
    novel_content: str,
    project_id: Optional[str] = None,
    model: Any = None,
    verbose: bool = True,
) -> Generator[str, None, None]:
    """
    流式便捷函数：分析小说内容并生成风格提示词
    
    Args:
        novel_content: 小说内容
        project_id: 项目 UUID（用于保存到数据库）
        model: LLM 模型实例
        verbose: 是否输出日志
        
    Yields:
        流式输出的内容块
        
    使用示例:
        ```python
        from agents.style_prompt_agent import analyze_novel_style_stream
        
        for chunk in analyze_novel_style_stream("小说内容..."):
            print(chunk, end="", flush=True)
        ```
    """
    # 创建 Agent
    agent = create_style_prompt_agent(
        model=model,
        project_id=project_id,
        verbose=verbose,
        streaming=True,
    )
    
    # 截断过长内容
    if len(novel_content) > 3000:
        content_preview = novel_content[:3000] + "..."
    else:
        content_preview = novel_content
    
    # 构建任务消息
    task_message = f"""请分析以下小说内容的风格，并从风格库中匹配最佳风格:

{content_preview}

请执行以下步骤:
1. 先加载这段小说内容
2. 执行完整的风格匹配 (run_style_matching)
3. 返回匹配结果"""

    # 流式输出
    for chunk in run_agent_stream(task_message, agent=agent):
        yield chunk


# ============================================================================
# 便捷函数
# ============================================================================

def analyze_novel_style(
    novel_content: str,
    project_id: Optional[str] = None,
    model: Any = None,
    verbose: bool = True,
    save_to_db: bool = False,
    streaming: bool = False,
    on_token: Optional[callable] = None,
) -> Dict[str, Any]:
    """
    便捷函数：分析小说内容并生成风格提示词
    
    Args:
        novel_content: 小说内容
        project_id: 项目 UUID（用于保存到数据库）
        model: LLM 模型实例
        verbose: 是否输出日志
        save_to_db: 是否保存到数据库
        streaming: 是否启用流式输出
        on_token: 流式输出时的 token 回调函数
        
    Returns:
        风格分析结果
    """
    # 初始化上下文
    ctx = StylePromptContext.get_instance()
    ctx.project_id = project_id
    ctx.verbose = verbose
    
    if model is None:
        model = create_llm()
    
    ctx.init_extractor(llm=model, use_database=True, streaming=streaming, on_token=on_token)
    
    # 加载内容
    ctx.extractor.load_novel_content(novel_content)
    
    # 执行匹配
    result = ctx.extractor.run_style_matching()
    
    if result.get("success") and save_to_db and project_id:
        save_result = save_style_to_database.invoke({"project_id": project_id})
        result["db_save_result"] = save_result
    
    return result


def analyze_novel_style_from_file(
    file_path: str,
    project_id: Optional[str] = None,
    model: Any = None,
    verbose: bool = True,
    save_to_db: bool = False,
) -> Dict[str, Any]:
    """
    便捷函数：从文件分析小说风格并生成提示词
    
    Args:
        file_path: 小说文件路径
        project_id: 项目 UUID（用于保存到数据库）
        model: LLM 模型实例
        verbose: 是否输出日志
        save_to_db: 是否保存到数据库
        
    Returns:
        风格分析结果
    """
    path = Path(file_path)
    if not path.exists():
        return {"success": False, "error": f"文件不存在: {file_path}"}
    
    content = path.read_text(encoding="utf-8")
    result = analyze_novel_style(
        novel_content=content,
        project_id=project_id,
        model=model,
        verbose=verbose,
        save_to_db=save_to_db,
    )
    result["source_file"] = str(path)
    return result
