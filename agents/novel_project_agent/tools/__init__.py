# -*- coding: utf-8 -*-
"""
🔧 工具模块

汇总导出所有工具函数

注意：本模块使用 analysis_id (UUID) 作为项目标识符
"""

from .project_tools import (
    PROJECT_TOOLS,
    get_project_info,
    get_project_stats,
    list_highlights,
    validate_project,
    # 上下文管理
    set_project_context,
    get_project_context,
    get_current_db_id,
    get_current_analysis_id,
    resolve_analysis_id,
)

from .style_tools import (
    STYLE_TOOLS,
    get_art_style,
    update_art_style,
    list_style_keywords,
    list_prompt_templates,
    get_prompt_template,
)

from .character_tools import (
    CHARACTER_TOOLS,
    query_characters,
    get_character_detail,
    create_character,
    update_character,
    delete_character,
    count_characters,
)

from .storyboard_tools import (
    STORYBOARD_TOOLS,
    query_scenes,
    get_scene_detail,
    create_scene,
    update_scene,
    delete_scene,
    query_shots,
    get_shot_detail,
    create_shot,
    update_shot,
    delete_shot,
    reorder_shots,
)


def create_all_tools(analysis_id: str):
    """
    创建所有工具（绑定项目上下文）
    
    Args:
        analysis_id: 项目 UUID
        
    Returns:
        工具列表
    """
    from .project_tools import create_project_tools
    from .style_tools import create_style_tools
    from .character_tools import create_character_tools
    from .storyboard_tools import create_storyboard_tools
    
    tools = []
    tools.extend(create_project_tools(analysis_id))
    tools.extend(create_style_tools(analysis_id))
    tools.extend(create_character_tools(analysis_id))
    tools.extend(create_storyboard_tools(analysis_id))
    
    return tools


# 所有工具（不绑定项目，需要手动设置上下文）
ALL_TOOLS = PROJECT_TOOLS + STYLE_TOOLS + CHARACTER_TOOLS + STORYBOARD_TOOLS

__all__ = [
    # 工厂函数
    "create_all_tools",
    
    # 上下文管理
    "set_project_context",
    "get_project_context",
    "get_current_db_id",
    "get_current_analysis_id",
    "resolve_analysis_id",
    
    # 工具列表
    "ALL_TOOLS",
    "PROJECT_TOOLS",
    "STYLE_TOOLS", 
    "CHARACTER_TOOLS",
    "STORYBOARD_TOOLS",
    
    # 项目工具
    "get_project_info",
    "get_project_stats",
    "list_highlights",
    "validate_project",
    
    # 风格工具
    "get_art_style",
    "update_art_style",
    "list_style_keywords",
    "list_prompt_templates",
    "get_prompt_template",
    
    # 角色工具
    "query_characters",
    "get_character_detail",
    "create_character",
    "update_character",
    "delete_character",
    "count_characters",
    
    # 分镜工具
    "query_scenes",
    "get_scene_detail",
    "create_scene",
    "update_scene",
    "delete_scene",
    "query_shots",
    "get_shot_detail",
    "create_shot",
    "update_shot",
    "delete_shot",
    "reorder_shots",
]
