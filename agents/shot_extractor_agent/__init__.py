# -*- coding: utf-8 -*-
"""
🎞️ 分镜提取 Agent

从场景数据中提取分镜序列，生成分镜 Prompt。

主要组件:
- create_shot_extractor_agent: 创建分镜提取 Agent
- ShotExtractor: 核心提取器
- 便捷函数: extract_shots, extract_shots_from_project

使用示例:

    from agents.shot_extractor_agent import create_shot_extractor_agent
    
    # 创建 Agent
    agent = create_shot_extractor_agent(project_id="your-project-uuid")
    
    # 执行提取任务
    result = agent.invoke({
        "messages": [{"role": "user", "content": "从项目场景中提取分镜"}]
    })
    
    # 或使用便捷函数
    from agents.shot_extractor_agent import extract_shots_from_project
    
    result = extract_shots_from_project("your-project-uuid")
"""

# Agent 创建
from agents.shot_extractor_agent.agent import (
    create_shot_extractor_agent,
    get_shot_extractor_tools,
    SHOT_EXTRACTOR_TOOLS,
    AGENT_SYSTEM_PROMPT,
)

# 流式输出函数
from agents.shot_extractor_agent.agent import (
    run_agent_stream,
    run_agent,
)

# 上下文管理
from agents.shot_extractor_agent.agent import (
    ShotExtractorContext,
    get_context,
    init_context,
)

# 工具函数
from agents.shot_extractor_agent.agent import (
    load_scenes_data,
    load_scenes_from_db,
    load_project_config,
    set_shot_options,
    extract_shots_for_scene,
    extract_all_shots,
    save_shots_to_db,
    get_shots_summary,
    get_shots_json,
)

# 便捷函数
from agents.shot_extractor_agent.agent import (
    extract_shots,
    extract_shots_from_project,
)

# 流式便捷函数
from agents.shot_extractor_agent.agent import (
    extract_shots_stream,
    extract_shots_from_project_stream,
)

# 并行提取 (基于 LangGraph)
from agents.shot_extractor_agent.parallel_extractor import (
    extract_shots_parallel,
    extract_shots_parallel_stream,
    create_parallel_shot_extractor_graph,
    SceneTaskInput,
    ShotResult,
    ParallelShotState,
    WorkerState,
)

# 核心提取器
from agents.shot_extractor_agent.extractor import ShotExtractor

# Prompts
from agents.shot_extractor_agent.prompts import (
    SHOT_SYSTEM_PROMPT,
    SHOT_GENERATION_PROMPT,
    SHOT_PROMPT_GENERATION,
    BATCH_SHOT_EXTRACTION_PROMPT,
    get_style_info,
)


__all__ = [
    # Agent 创建
    "create_shot_extractor_agent",
    "get_shot_extractor_tools",
    "SHOT_EXTRACTOR_TOOLS",
    "AGENT_SYSTEM_PROMPT",
    
    # 流式输出函数
    "run_agent_stream",
    "run_agent",
    
    # 上下文管理
    "ShotExtractorContext",
    "get_context",
    "init_context",
    
    # 工具函数
    "load_scenes_data",
    "load_scenes_from_db",
    "load_project_config",
    "set_shot_options",
    "extract_shots_for_scene",
    "extract_all_shots",
    "save_shots_to_db",
    "get_shots_summary",
    "get_shots_json",
    
    # 便捷函数
    "extract_shots",
    "extract_shots_from_project",
    
    # 流式便捷函数
    "extract_shots_stream",
    "extract_shots_from_project_stream",
    
    # 并行提取 (基于 LangGraph)
    "extract_shots_parallel",
    "extract_shots_parallel_stream",
    "create_parallel_shot_extractor_graph",
    "SceneTaskInput",
    "ShotResult",
    "ParallelShotState",
    "WorkerState",
    
    # 核心提取器
    "ShotExtractor",
    
    # Prompts
    "SHOT_SYSTEM_PROMPT",
    "SHOT_GENERATION_PROMPT",
    "SHOT_PROMPT_GENERATION",
    "BATCH_SHOT_EXTRACTION_PROMPT",
    "get_style_info",
]

