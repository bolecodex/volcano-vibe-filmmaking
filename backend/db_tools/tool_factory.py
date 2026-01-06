# -*- coding: utf-8 -*-
"""
🏭 工具工厂

批量创建绑定项目上下文的工具实例
"""

from typing import List, Optional

from langchain_core.tools import BaseTool

from .base_tools import set_project_context
from .project_tools import PROJECT_TOOLS
from .character_tools import CHARACTER_TOOLS
from .prop_tools import PROP_TOOLS
from .scene_tools import SCENE_TOOLS
from .shot_tools import SHOT_TOOLS
from .relation_tools import RELATION_TOOLS
from .asset_tools import ASSET_TOOLS
from .style_tools import STYLE_TOOLS
from .public_library_tools import PUBLIC_LIBRARY_TOOLS
from .image_generation_tools import IMAGE_GENERATION_TOOLS


def create_all_tools(project_id: str) -> List[BaseTool]:
    """
    创建所有项目相关工具
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        工具列表
    """
    # 设置项目上下文
    if not set_project_context(project_id):
        raise ValueError(f"项目不存在: {project_id}")
    
    # 合并所有工具
    all_tools = (
        PROJECT_TOOLS +
        CHARACTER_TOOLS +
        PROP_TOOLS +
        SCENE_TOOLS +
        SHOT_TOOLS +
        RELATION_TOOLS +
        ASSET_TOOLS +
        STYLE_TOOLS +
        PUBLIC_LIBRARY_TOOLS +
        IMAGE_GENERATION_TOOLS
    )
    
    return all_tools


def create_entity_tools(project_id: str) -> List[BaseTool]:
    """
    仅创建实体管理工具（角色/道具/场景/分镜）
    
    适用于内容创作 Agent
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        工具列表
    """
    if not set_project_context(project_id):
        raise ValueError(f"项目不存在: {project_id}")
    
    return (
        CHARACTER_TOOLS +
        PROP_TOOLS +
        SCENE_TOOLS +
        SHOT_TOOLS +
        RELATION_TOOLS
    )


def create_asset_generation_tools(project_id: str) -> List[BaseTool]:
    """
    仅创建素材生成相关工具
    
    适用于图像/视频生成 Agent
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        工具列表
    """
    if not set_project_context(project_id):
        raise ValueError(f"项目不存在: {project_id}")
    
    return (
        ASSET_TOOLS +
        STYLE_TOOLS
    )


def create_query_only_tools(project_id: str) -> List[BaseTool]:
    """
    仅创建只读查询工具
    
    适用于展示/分析 Agent
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        工具列表
    """
    # 筛选出只读工具（query_*, get_*, list_*, count_*, search_*）
    read_only_prefixes = ("query_", "get_", "list_", "count_", "search_")
    
    if not set_project_context(project_id):
        raise ValueError(f"项目不存在: {project_id}")
    
    all_tools = (
        PROJECT_TOOLS +
        CHARACTER_TOOLS +
        PROP_TOOLS +
        SCENE_TOOLS +
        SHOT_TOOLS +
        ASSET_TOOLS +
        STYLE_TOOLS +
        PUBLIC_LIBRARY_TOOLS
    )
    
    return [t for t in all_tools if t.name.startswith(read_only_prefixes)]


def create_all_tools_with_sql(
    project_id: str,
    llm=None,
    include_sql_write: bool = False
) -> List[BaseTool]:
    """
    创建所有工具（包含 SQL 兜底工具包）
    
    Args:
        project_id: 项目 UUID
        llm: LLM 实例（用于 SQL 工具包），为空时自动创建
        include_sql_write: 是否包含 SQL 写入能力
        
    Returns:
        完整工具列表
    """
    from .sql_toolkit import create_sql_toolkit, create_readonly_sql_toolkit
    
    # 设置项目上下文
    if not set_project_context(project_id):
        raise ValueError(f"项目不存在: {project_id}")
    
    # 专用工具
    specialized_tools = (
        PROJECT_TOOLS +
        CHARACTER_TOOLS +
        PROP_TOOLS +
        SCENE_TOOLS +
        SHOT_TOOLS +
        RELATION_TOOLS +
        ASSET_TOOLS +
        STYLE_TOOLS +
        PUBLIC_LIBRARY_TOOLS +
        IMAGE_GENERATION_TOOLS
    )
    
    # SQL 兜底工具
    if llm is None:
        try:
            from langchain_openai import ChatOpenAI
            llm = ChatOpenAI(model="gpt-4o", temperature=0)
        except ImportError:
            # 如果没有安装 langchain-openai，返回不含 SQL 工具的列表
            return list(specialized_tools)
    
    try:
        if include_sql_write:
            sql_tools = create_sql_toolkit(llm)
        else:
            sql_tools = create_readonly_sql_toolkit(llm)
        
        return list(specialized_tools) + sql_tools
    except ImportError:
        # 如果 SQL toolkit 依赖未安装，返回专用工具
        return list(specialized_tools)


def create_tools_by_category(
    project_id: str,
    categories: List[str]
) -> List[BaseTool]:
    """
    按类别创建工具
    
    Args:
        project_id: 项目 UUID
        categories: 工具类别列表，可选值:
            - project: 项目管理
            - character: 角色管理
            - prop: 道具管理
            - scene: 场景管理
            - shot: 分镜管理
            - relation: 关联管理
            - asset: 素材管理
            - style: 风格管理
            - public: 公共库管理
            
    Returns:
        工具列表
    """
    if not set_project_context(project_id):
        raise ValueError(f"项目不存在: {project_id}")
    
    category_map = {
        "project": PROJECT_TOOLS,
        "character": CHARACTER_TOOLS,
        "prop": PROP_TOOLS,
        "scene": SCENE_TOOLS,
        "shot": SHOT_TOOLS,
        "relation": RELATION_TOOLS,
        "asset": ASSET_TOOLS,
        "style": STYLE_TOOLS,
        "public": PUBLIC_LIBRARY_TOOLS,
        "image": IMAGE_GENERATION_TOOLS,
    }
    
    tools = []
    for category in categories:
        if category in category_map:
            tools.extend(category_map[category])
    
    return tools


def get_all_tool_names() -> dict:
    """
    获取所有工具名称列表（按类别分组）
    
    Returns:
        工具名称字典
    """
    return {
        "project": [t.name for t in PROJECT_TOOLS],
        "character": [t.name for t in CHARACTER_TOOLS],
        "prop": [t.name for t in PROP_TOOLS],
        "scene": [t.name for t in SCENE_TOOLS],
        "shot": [t.name for t in SHOT_TOOLS],
        "relation": [t.name for t in RELATION_TOOLS],
        "asset": [t.name for t in ASSET_TOOLS],
        "style": [t.name for t in STYLE_TOOLS],
        "public": [t.name for t in PUBLIC_LIBRARY_TOOLS],
        "image": [t.name for t in IMAGE_GENERATION_TOOLS],
    }


def get_tool_count() -> dict:
    """
    获取各类别工具数量统计
    
    Returns:
        统计字典
    """
    return {
        "project": len(PROJECT_TOOLS),
        "character": len(CHARACTER_TOOLS),
        "prop": len(PROP_TOOLS),
        "scene": len(SCENE_TOOLS),
        "shot": len(SHOT_TOOLS),
        "relation": len(RELATION_TOOLS),
        "asset": len(ASSET_TOOLS),
        "style": len(STYLE_TOOLS),
        "public": len(PUBLIC_LIBRARY_TOOLS),
        "image": len(IMAGE_GENERATION_TOOLS),
        "total": (
            len(PROJECT_TOOLS) +
            len(CHARACTER_TOOLS) +
            len(PROP_TOOLS) +
            len(SCENE_TOOLS) +
            len(SHOT_TOOLS) +
            len(RELATION_TOOLS) +
            len(ASSET_TOOLS) +
            len(STYLE_TOOLS) +
            len(PUBLIC_LIBRARY_TOOLS) +
            len(IMAGE_GENERATION_TOOLS)
        )
    }


# 导出
__all__ = [
    'create_all_tools',
    'create_entity_tools',
    'create_asset_generation_tools',
    'create_query_only_tools',
    'create_all_tools_with_sql',
    'create_tools_by_category',
    'get_all_tool_names',
    'get_tool_count',
    
    # 工具列表
    'PROJECT_TOOLS',
    'CHARACTER_TOOLS',
    'PROP_TOOLS',
    'SCENE_TOOLS',
    'SHOT_TOOLS',
    'RELATION_TOOLS',
    'ASSET_TOOLS',
    'STYLE_TOOLS',
    'PUBLIC_LIBRARY_TOOLS',
    'IMAGE_GENERATION_TOOLS',
]

