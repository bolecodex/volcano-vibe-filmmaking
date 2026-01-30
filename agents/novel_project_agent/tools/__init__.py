# -*- coding: utf-8 -*-
"""
[TOOL] 工具模块

使用 Skills 按需加载模式，而不是一次性加载全部工具。

Skills 模式优势:
- 初始工具数从 ~90 个减少到 ~10 个
- 按需加载，需要时调用 load_skill("技能名")
- 显著降低 token 消耗和工具选择错误
"""

# ============================================================================
# Skills 模式（推荐）
# ============================================================================

from backend.db_tools import (
    # 上下文管理
    ProjectContext,
    set_project_context,
    get_project_context,
    get_current_db_id,
    get_current_project_id,
    
    # Skills 系统
    SKILL_REGISTRY,
    SkillDefinition,
    SkillState,
    get_skill_state,
    reset_skills,
    get_loaded_skills,
    SKILLS_TOOLS,
    CORE_TOOLS,
    load_skill,
    list_available_skills,
    get_skill_info,
    create_skills_agent_tools,
    get_all_active_tools,
    get_skill_tools,
    get_core_tools,
    get_skills_stats,
)

from backend.db_tools.base_tools import resolve_project_id


# ============================================================================
# 全量模式（保留兼容，不推荐）
# ============================================================================

from backend.db_tools import (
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


# 合并的工具列表（全量模式，不推荐）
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
    # ============ Skills 模式（推荐）============
    # 技能系统
    "SKILL_REGISTRY",
    "SkillDefinition",
    "SkillState",
    "get_skill_state",
    "reset_skills",
    "get_loaded_skills",
    
    # Skills 工具
    "SKILLS_TOOLS",
    "CORE_TOOLS",
    "load_skill",
    "list_available_skills",
    "get_skill_info",
    
    # Skills 工厂函数
    "create_skills_agent_tools",
    "get_all_active_tools",
    "get_skill_tools",
    "get_core_tools",
    "get_skills_stats",
    
    # ============ 上下文管理 ============
    "ProjectContext",
    "set_project_context",
    "get_project_context",
    "get_current_db_id",
    "get_current_project_id",
    "resolve_project_id",
    
    # ============ 全量模式（保留兼容）============
    # 工厂函数
    "create_all_tools",
    "create_entity_tools",
    "create_asset_generation_tools",
    "create_query_only_tools",
    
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
