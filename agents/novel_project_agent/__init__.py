# -*- coding: utf-8 -*-
"""
🎬 NovelProjectAgent 模块

小说项目助手 Agent - 使用 SkillMiddleware 动态技能加载模式

架构模式:
- 使用 LangChain AgentMiddleware 实现真正的动态工具加载
- 初始只暴露核心工具（~20个），高级功能需要加载技能
- load_skill() 返回 Command 更新 state.loaded_skills
- SkillMiddleware.wrap_model_call() 根据 state 动态过滤可用工具

使用方式:

1. 类实例化方式（推荐）:
    ```python
    from agents.novel_project_agent import NovelProjectAgent
    
    agent = NovelProjectAgent(project_id="da89bfc0-eba0-4ac8-9f6f-e9de4d33a0b9")
    
    # 基本操作（核心工具，直接可用）
    response = agent.chat("创建一个叫李白的角色")
    response = agent.chat("更新分镜3的台词")
    
    # 高级操作（Agent 会先加载技能）
    response = agent.chat("给李白生成角色图")  # 自动加载 asset_generation
    
    # 流式对话
    for chunk in agent.chat_stream("列出所有场景"):
        print(chunk, end="", flush=True)
    ```

2. 工厂函数方式:
    ```python
    from agents.novel_project_agent import create_novel_project_agent
    
    agent, checkpointer = create_novel_project_agent(project_id="...")
    
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "查看项目统计"}]},
        config={"configurable": {"thread_id": "session_1"}}
    )
    ```

3. 命令行方式:
    ```bash
    python -m agents.novel_project_agent --list-projects
    python -m agents.novel_project_agent --project-id <UUID> --interactive
    ```

核心工具（始终可用）:
- 项目: get_project_info, get_project_stats
- 角色: query/get/create/update/delete_character
- 场景: query/get/create/update/delete_scene
- 分镜: query/get/create/update/delete_shot

高级技能（按需加载）:
- character_management: 角色关系、别名、语音
- scene_storyboard: 批量分镜、重排序、关联
- prop_management: 道具管理
- asset_generation: 图片生成
- style_library: 风格/公共库
- project_info: 项目高级管理
"""

from .agent import (
    NovelProjectAgent,
    create_novel_project_agent,
    run_agent,
    run_agent_stream,
    set_debug_mode,
    get_debug_callbacks,
    PrettyDebugHandler,
)

# Skills 模式提示词
from .skills_prompts import (
    get_skills_system_prompt,
    SKILLS_SYSTEM_PROMPT_TEMPLATE,
    CHARACTER_CREATION_GUIDE,
    SCENE_CREATION_GUIDE,
    SHOT_CREATION_GUIDE,
    IMAGE_GENERATION_GUIDE,
)

# 兼容旧版提示词
from .prompts import (
    get_system_prompt,
    SYSTEM_PROMPT_TEMPLATE,
    CONFIRM_DELETE_PROMPT,
    CREATE_CHARACTER_GUIDE,
    CREATE_SCENE_GUIDE,
    CREATE_SHOT_GUIDE,
    CREATE_STYLE_GUIDE,
)

# Skills 系统
from .tools import (
    # Skills 模式（推荐）
    SKILL_REGISTRY,
    SkillDefinition,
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
    
    # 上下文管理
    set_project_context,
    get_project_context,
    get_current_db_id,
    get_current_project_id,
    resolve_project_id,
    
    # 全量模式（保留兼容）
    create_all_tools,
    create_entity_tools,
    create_asset_generation_tools,
    create_query_only_tools,
    ALL_TOOLS,
    PROJECT_TOOLS,
    STYLE_TOOLS,
    CHARACTER_TOOLS,
    PROP_TOOLS,
    SCENE_TOOLS,
    SHOT_TOOLS,
    RELATION_TOOLS,
    ASSET_TOOLS,
    PUBLIC_LIBRARY_TOOLS,
)

from .schemas import (
    # 枚举
    AssetStatus,
    AssetType,
    RoleType,
    ShotType,
    CameraAngle,
    CameraMovement,
    StyleCategory,
    # Agent State
    NovelProjectAgentState,
    # 上下文
    ProjectContext,
    # 数据模型
    CharacterInfo,
    SceneInfo,
    ShotInfo,
    StyleInfo,
    PropInfo,
    AssetInfo,
    ProjectStats,
)

# Middleware（SkillMiddleware 动态技能加载）
from .middleware import (
    SkillMiddleware,
    SkillState,
    get_all_tools_for_middleware,
)


__all__ = [
    # ============ Agent ============
    "NovelProjectAgent",
    "create_novel_project_agent",
    "run_agent",
    "run_agent_stream",
    "set_debug_mode",
    "get_debug_callbacks",
    "PrettyDebugHandler",
    
    # ============ Skills 系统（推荐）============
    # 技能注册表
    "SKILL_REGISTRY",
    "SkillDefinition",
    
    # 状态管理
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
    
    # Skills 提示词
    "get_skills_system_prompt",
    "SKILLS_SYSTEM_PROMPT_TEMPLATE",
    "CHARACTER_CREATION_GUIDE",
    "SCENE_CREATION_GUIDE",
    "SHOT_CREATION_GUIDE",
    "IMAGE_GENERATION_GUIDE",
    
    # ============ 上下文管理 ============
    "set_project_context",
    "get_project_context",
    "get_current_db_id",
    "get_current_project_id",
    "resolve_project_id",
    
    # ============ 全量模式（保留兼容）============
    "create_all_tools",
    "create_entity_tools",
    "create_asset_generation_tools",
    "create_query_only_tools",
    
    # 旧版提示词
    "get_system_prompt",
    "SYSTEM_PROMPT_TEMPLATE",
    "CONFIRM_DELETE_PROMPT",
    "CREATE_CHARACTER_GUIDE",
    "CREATE_SCENE_GUIDE",
    "CREATE_SHOT_GUIDE",
    "CREATE_STYLE_GUIDE",
    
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
    
    # ============ Middleware ============
    "SkillMiddleware",
    "SkillState",
    "get_all_tools_for_middleware",
    
    # ============ 数据模型 ============
    # 枚举
    "AssetStatus",
    "AssetType",
    "RoleType",
    "ShotType",
    "CameraAngle",
    "CameraMovement",
    "StyleCategory",
    
    # Agent State
    "NovelProjectAgentState",
    
    # 上下文
    "ProjectContext",
    
    # 数据模型
    "CharacterInfo",
    "SceneInfo",
    "ShotInfo",
    "StyleInfo",
    "PropInfo",
    "AssetInfo",
    "ProjectStats",
]
