# -*- coding: utf-8 -*-
"""
📦 数据库工具包

基于 LangChain 的数据库操作工具，供 AI Agent 调用

工具加载模式:
1. 全量加载: create_all_tools() - 一次性加载所有工具（约 90 个）
2. Skills 模式: create_skills_agent_tools() - 按需加载，初始约 10 个工具

推荐使用 Skills 模式，可显著减少 token 消耗和工具选择错误率。
"""

from .base_tools import (
    ProjectContext,
    set_project_context,
    get_project_context,
    get_current_db_id,
    get_current_project_id,
)

from .project_tools import PROJECT_TOOLS
from .character_tools import CHARACTER_TOOLS
from .prop_tools import PROP_TOOLS
from .scene_tools import SCENE_TOOLS
from .shot_tools import SHOT_TOOLS
from .relation_tools import RELATION_TOOLS
from .asset_tools import ASSET_TOOLS
from .style_tools import STYLE_TOOLS
from .public_library_tools import PUBLIC_LIBRARY_TOOLS
from .queue_tools import QUEUE_TOOLS
from .image_generation_tools import IMAGE_GENERATION_TOOLS
from .download_tools import DOWNLOAD_TOOLS
from .screenplay_tools import SCREENPLAY_TOOLS
from .tool_factory import (
    create_all_tools,
    create_entity_tools,
    create_asset_generation_tools,
    create_query_only_tools,
    create_all_tools_with_sql,
)

# Skills 按需加载系统
from .skills import (
    # 技能注册表
    SKILL_REGISTRY,
    SkillDefinition,
    
    # 状态管理
    SkillState,
    get_skill_state,
    reset_skills,
    get_loaded_skills,
    
    # 工具
    SKILLS_TOOLS,
    CORE_TOOLS,
    load_skill,
    list_available_skills,
    get_skill_info,
    
    # 创建函数
    create_skills_agent_tools,
    get_all_active_tools,
    get_skill_tools,
    get_core_tools,
    
    # 统计
    get_skills_stats,
)

__all__ = [
    # 上下文管理
    'ProjectContext',
    'set_project_context',
    'get_project_context',
    'get_current_db_id',
    'get_current_project_id',
    
    # 工具列表（全量模式）
    'PROJECT_TOOLS',
    'CHARACTER_TOOLS',
    'PROP_TOOLS',
    'SCENE_TOOLS',
    'SHOT_TOOLS',
    'RELATION_TOOLS',
    'ASSET_TOOLS',
    'STYLE_TOOLS',
    'PUBLIC_LIBRARY_TOOLS',
    'QUEUE_TOOLS',
    'IMAGE_GENERATION_TOOLS',
    'DOWNLOAD_TOOLS',
    'SCREENPLAY_TOOLS',
    
    # 工厂函数（全量模式）
    'create_all_tools',
    'create_entity_tools',
    'create_asset_generation_tools',
    'create_query_only_tools',
    'create_all_tools_with_sql',
    
    # === Skills 按需加载模式 ===
    # 技能注册表
    'SKILL_REGISTRY',
    'SkillDefinition',
    
    # 状态管理
    'SkillState',
    'get_skill_state',
    'reset_skills',
    'get_loaded_skills',
    
    # Skills 工具
    'SKILLS_TOOLS',
    'CORE_TOOLS',
    'load_skill',
    'list_available_skills',
    'get_skill_info',
    
    # Skills 创建函数
    'create_skills_agent_tools',
    'get_all_active_tools',
    'get_skill_tools',
    'get_core_tools',
    
    # 统计
    'get_skills_stats',
]

