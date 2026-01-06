# -*- coding: utf-8 -*-
"""
📦 数据库工具包

基于 LangChain 的数据库操作工具，供 AI Agent 调用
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
from .tool_factory import (
    create_all_tools,
    create_entity_tools,
    create_asset_generation_tools,
    create_query_only_tools,
    create_all_tools_with_sql,
)

__all__ = [
    # 上下文管理
    'ProjectContext',
    'set_project_context',
    'get_project_context',
    'get_current_db_id',
    'get_current_project_id',
    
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
    'QUEUE_TOOLS',
    'IMAGE_GENERATION_TOOLS',
    
    # 工厂函数
    'create_all_tools',
    'create_entity_tools',
    'create_asset_generation_tools',
    'create_query_only_tools',
    'create_all_tools_with_sql',
]

