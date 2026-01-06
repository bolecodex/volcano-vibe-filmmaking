# -*- coding: utf-8 -*-
"""
🎬 NovelProjectAgent 模块

小说项目助手 Agent - 管理小说项目的所有数据（风格、角色、道具、场景、分镜）

使用方式:

1. 类实例化方式:
    ```python
    from agents.novel_project_agent import NovelProjectAgent
    
    agent = NovelProjectAgent(project_id="da89bfc0-eba0-4ac8-9f6f-e9de4d33a0b9")
    
    # 流式对话
    for chunk in agent.chat_stream("这个项目有多少角色？"):
        print(chunk, end="", flush=True)
    
    # 非流式对话
    response = agent.chat("列出所有场景")
    print(response)
    
    # 切换项目
    agent.switch_project("another-uuid")
    ```

2. 工厂函数方式:
    ```python
    from agents.novel_project_agent import create_novel_project_agent
    
    agent, checkpointer = create_novel_project_agent(project_id="da89bfc0-eba0-4ac8-9f6f-e9de4d33a0b9")
    
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "查看项目统计"}]},
        config={"configurable": {"thread_id": "session_1"}}
    )
    ```

3. 命令行方式:
    ```bash
    # 列出所有项目
    python -m agents.novel_project_agent --list-projects
    
    # 交互模式
    python -m agents.novel_project_agent --project-id <UUID> --interactive
    
    # 单次查询
    python -m agents.novel_project_agent --project-id <UUID> --query "有多少角色"
    ```

关键概念:
    - project_id: 项目的 UUID 标识符（如 "da89bfc0-eba0-4ac8-9f6f-e9de4d33a0b9"）
    - 所有操作都限定在指定的项目范围内
    - 支持风格、角色、道具、场景、分镜的 CRUD 操作
"""

from .agent import (
    NovelProjectAgent,
    create_novel_project_agent,
    run_agent,
    run_agent_stream,
)

from .prompts import (
    get_system_prompt,
    SYSTEM_PROMPT_TEMPLATE,
    CONFIRM_DELETE_PROMPT,
    CREATE_CHARACTER_GUIDE,
    CREATE_SCENE_GUIDE,
    CREATE_SHOT_GUIDE,
    CREATE_STYLE_GUIDE,
)

from .tools import (
    create_all_tools,
    create_entity_tools,
    create_asset_generation_tools,
    create_query_only_tools,
    set_project_context,
    get_project_context,
    get_current_db_id,
    get_current_project_id,
    resolve_project_id,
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


__all__ = [
    # Agent 类
    "NovelProjectAgent",
    
    # 工厂函数
    "create_novel_project_agent",
    "create_all_tools",
    "create_entity_tools",
    "create_asset_generation_tools",
    "create_query_only_tools",
    
    # 运行函数
    "run_agent",
    "run_agent_stream",
    
    # 上下文管理
    "set_project_context",
    "get_project_context",
    "get_current_db_id",
    "get_current_project_id",
    "resolve_project_id",
    
    # 提示词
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
    
    # 枚举
    "AssetStatus",
    "AssetType",
    "RoleType",
    "ShotType",
    "CameraAngle",
    "CameraMovement",
    "StyleCategory",
    
    # 数据模型
    "ProjectContext",
    "CharacterInfo",
    "SceneInfo",
    "ShotInfo",
    "StyleInfo",
    "PropInfo",
    "AssetInfo",
    "ProjectStats",
]
