# -*- coding: utf-8 -*-
"""
🔧 工具模块

直接使用 backend/db_tools 中的工具
"""

# 从 backend/db_tools 导入所有工具
from backend.db_tools import (
    # 上下文管理
    ProjectContext,
    set_project_context,
    get_project_context,
    get_current_db_id,
    get_current_project_id,
    
    # 工具列表
    PROJECT_TOOLS,
    CHARACTER_TOOLS,
    PROP_TOOLS,
    SCENE_TOOLS,
    SHOT_TOOLS,
    RELATION_TOOLS,
    ASSET_TOOLS,
    STYLE_TOOLS,
    PUBLIC_LIBRARY_TOOLS,
    IMAGE_GENERATION_TOOLS,
    
    # 工厂函数
    create_all_tools,
    create_entity_tools,
    create_asset_generation_tools,
    create_query_only_tools,
)

from backend.db_tools.base_tools import resolve_project_id


# 合并的工具列表
ALL_TOOLS = (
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


__all__ = [
    # 工厂函数
    "create_all_tools",
    "create_entity_tools",
    "create_asset_generation_tools",
    "create_query_only_tools",
    
    # 上下文管理
    "ProjectContext",
    "set_project_context",
    "get_project_context",
    "get_current_db_id",
    "get_current_project_id",
    "resolve_project_id",
    
    # 工具列表
    "ALL_TOOLS",
    "PROJECT_TOOLS",
    "STYLE_TOOLS", 
    "CHARACTER_TOOLS",
    "PROP_TOOLS",
    "SCENE_TOOLS",
    "SHOT_TOOLS",
    "RELATION_TOOLS",
    "ASSET_TOOLS",
    "PUBLIC_LIBRARY_TOOLS",
    "IMAGE_GENERATION_TOOLS",
]
