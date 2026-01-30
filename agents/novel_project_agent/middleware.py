# -*- coding: utf-8 -*-
"""
🎯 SkillMiddleware - 技能按需加载中间件

实现真正的动态技能加载：
1. 初始只暴露核心查询工具
2. 调用 load_skill() 后，动态添加对应技能的工具
3. 通过 wrap_model_call 在每次模型调用时动态过滤可用工具

基于 LangChain 官方的 Skills 模式实现：
https://docs.langchain.com/oss/python/langchain/multi-agent/skills-sql-assistant
"""

import warnings
from typing import Callable, List, Set, Any, TypedDict

# 过滤 Pydantic 的 NotRequired 警告（Python 3.13 + Pydantic 兼容问题）
warnings.filterwarnings(
    "ignore",
    message="typing.NotRequired is not a Python type",
    category=UserWarning,
    module="pydantic"
)

from langchain_core.tools import BaseTool
from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse


# ============================================================================
# State Schema 扩展
# ============================================================================

class SkillState(TypedDict, total=False):
    """技能状态扩展 - 添加到 Agent State 中"""
    loaded_skills: List[str]


# ============================================================================
# 技能注册表
# ============================================================================

# 从 backend.db_tools.skills 导入技能定义
def _get_skill_registry():
    """延迟导入技能注册表，避免循环依赖"""
    from backend.db_tools.skills import SKILL_REGISTRY
    return SKILL_REGISTRY


def _get_core_tools():
    """获取核心工具列表"""
    from backend.db_tools.skills import get_core_tools
    return get_core_tools()


def _get_all_skill_tools():
    """获取所有技能的工具"""
    registry = _get_skill_registry()
    all_tools = []
    seen_names = set()
    
    for skill in registry.values():
        for tool in skill.tools:
            if tool.name not in seen_names:
                all_tools.append(tool)
                seen_names.add(tool.name)
    
    return all_tools


# ============================================================================
# SkillMiddleware
# ============================================================================

class SkillMiddleware(AgentMiddleware):
    """
    技能按需加载中间件
    
    功能：
    1. 在系统提示词中注入可用技能列表
    2. 根据 state.loaded_skills 动态过滤可用工具
    3. 初始只暴露核心工具，加载技能后才能使用对应工具
    
    使用方式：
        agent = create_deep_agent(
            model=model,
            tools=all_tools,  # 注册所有工具
            middleware=[SkillMiddleware()],
        )
    """
    
    # State Schema - 扩展 Agent State
    state_schema = SkillState
    
    def __init__(self):
        """初始化中间件"""
        self._skills_prompt: str = ""
        self._core_tool_names: Set[str] = set()
        self._skill_tool_mapping: dict = {}
        self._initialized = False
    
    def _ensure_initialized(self):
        """延迟初始化，避免导入时的循环依赖"""
        if self._initialized:
            return
        
        # 获取技能注册表
        registry = _get_skill_registry()
        
        # 构建技能摘要提示词
        skills_list = []
        for skill_name, skill in registry.items():
            skills_list.append(f"- **{skill_name}**: {skill.description}")
        self._skills_prompt = "\n".join(skills_list)
        
        # 获取核心工具名称
        core_tools = _get_core_tools()
        self._core_tool_names = {t.name for t in core_tools}
        
        # 构建技能到工具的映射
        for skill_name, skill in registry.items():
            self._skill_tool_mapping[skill_name] = {t.name for t in skill.tools}
        
        self._initialized = True
    
    def _get_available_tool_names(self, loaded_skills: List[str]) -> Set[str]:
        """
        根据已加载的技能获取可用工具名称
        
        Args:
            loaded_skills: 已加载的技能列表
            
        Returns:
            可用工具名称集合
        """
        self._ensure_initialized()
        
        # 始终可用的核心工具
        available = set(self._core_tool_names)
        
        # 添加已加载技能的工具
        for skill_name in loaded_skills:
            if skill_name in self._skill_tool_mapping:
                available.update(self._skill_tool_mapping[skill_name])
        
        return available
    
    def wrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        """
        拦截模型调用，动态过滤可用工具
        
        1. 从 state 中读取 loaded_skills
        2. 根据已加载技能过滤 tools 列表
        3. 将过滤后的工具传给模型
        """
        self._ensure_initialized()
        
        # 从 state 中读取已加载的技能
        state = request.state
        loaded_skills: List[str] = state.get("loaded_skills", [])
        
        # 获取可用工具名称
        available_tool_names = self._get_available_tool_names(loaded_skills)
        
        # 过滤工具列表
        filtered_tools = [
            tool for tool in request.tools
            if (isinstance(tool, dict) and tool.get("name") in available_tool_names)
            or (hasattr(tool, "name") and tool.name in available_tool_names)
        ]
        
        # 使用过滤后的工具调用模型
        modified_request = request.override(tools=filtered_tools)
        
        return handler(modified_request)
    
    def get_skills_prompt_addendum(self) -> str:
        """
        获取技能提示词片段（可选，用于注入系统提示词）
        
        Returns:
            技能列表的 Markdown 格式文本
        """
        self._ensure_initialized()
        
        return f"""

## 🎯 可用技能

{self._skills_prompt}

[TIP] 使用 `load_skill("技能名")` 加载需要的技能，加载后该技能的工具才可用。
"""


# ============================================================================
# 辅助函数
# ============================================================================

def get_all_tools_for_middleware(project_id: str) -> List[BaseTool]:
    """
    获取所有工具列表（用于 middleware 模式）
    
    在 middleware 模式下，需要预先注册所有工具，
    然后由 SkillMiddleware 在运行时动态过滤。
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        所有工具的列表（核心工具 + 所有技能工具）
    """
    from backend.db_tools.base_tools import set_project_context
    
    # 设置项目上下文
    if not set_project_context(project_id):
        raise ValueError(f"项目不存在: {project_id}")
    
    # 获取核心工具
    core_tools = _get_core_tools()
    core_tool_names = {t.name for t in core_tools}
    
    # 获取所有技能工具
    all_skill_tools = _get_all_skill_tools()
    
    # 合并（去重）
    all_tools = list(core_tools)
    for tool in all_skill_tools:
        if tool.name not in core_tool_names:
            all_tools.append(tool)
    
    return all_tools


# ============================================================================
# 导出
# ============================================================================

__all__ = [
    'SkillMiddleware',
    'SkillState',
    'get_all_tools_for_middleware',
]

