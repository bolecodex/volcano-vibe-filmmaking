# -*- coding: utf-8 -*-
"""
🎬 场景提取 Agent

从剧本（screenplay）中提取场景信息，生成场景 Prompt 和多角度镜头。

主要组件:
- create_scene_extractor_agent: 创建场景提取 Agent
- SceneExtractor: 核心提取器
- 便捷函数: extract_scenes, extract_scenes_from_project

使用示例:

    from agents.scene_extractor_agent import create_scene_extractor_agent
    
    # 创建 Agent
    agent = create_scene_extractor_agent(project_id="your-project-uuid")
    
    # 执行提取任务
    result = agent.invoke({
        "messages": [{"role": "user", "content": "从项目剧本中提取场景"}]
    })
    
    # 或使用便捷函数
    from agents.scene_extractor_agent import extract_scenes_from_project
    
    result = extract_scenes_from_project("your-project-uuid")
"""

# Agent 创建
from agents.scene_extractor_agent.agent import (
    create_scene_extractor_agent,
    get_scene_extractor_tools,
    SCENE_EXTRACTOR_TOOLS,
    AGENT_SYSTEM_PROMPT,
)

# 流式输出函数
from agents.scene_extractor_agent.agent import (
    run_agent_stream,
    run_agent,
)

# 上下文管理
from agents.scene_extractor_agent.agent import (
    SceneExtractorContext,
    get_context,
    init_context,
)

# 工具函数
from agents.scene_extractor_agent.agent import (
    load_screenplay_content,
    load_screenplay_from_project,
    load_project_config,
    set_extraction_style,
    extract_scenes_batch,
    extract_scenes_stepwise,
    save_scenes_to_db,
    get_scenes_summary,
    get_scenes_json,
)

# 便捷函数
from agents.scene_extractor_agent.agent import (
    extract_scenes,
    extract_scenes_from_project,
)

# 流式便捷函数
from agents.scene_extractor_agent.agent import (
    extract_scenes_stream,
    extract_scenes_from_project_stream,
)

# 核心提取器
from agents.scene_extractor_agent.extractor import SceneExtractor

# Prompts
from agents.scene_extractor_agent.prompts import (
    SCENE_SYSTEM_PROMPT,
    SCREENPLAY_SCENE_SPLIT_PROMPT,
    SCENE_ANALYSIS_PROMPT,
    SCENE_PROMPT_GENERATION,
    CAMERA_ANGLES_GENERATION,
    BATCH_SCENE_EXTRACTION_PROMPT,
    get_style_info,
)


__all__ = [
    # Agent 创建
    "create_scene_extractor_agent",
    "get_scene_extractor_tools",
    "SCENE_EXTRACTOR_TOOLS",
    "AGENT_SYSTEM_PROMPT",
    
    # 流式输出函数
    "run_agent_stream",
    "run_agent",
    
    # 上下文管理
    "SceneExtractorContext",
    "get_context",
    "init_context",
    
    # 工具函数
    "load_screenplay_content",
    "load_screenplay_from_project",
    "load_project_config",
    "set_extraction_style",
    "extract_scenes_batch",
    "extract_scenes_stepwise",
    "save_scenes_to_db",
    "get_scenes_summary",
    "get_scenes_json",
    
    # 便捷函数
    "extract_scenes",
    "extract_scenes_from_project",
    
    # 流式便捷函数
    "extract_scenes_stream",
    "extract_scenes_from_project_stream",
    
    # 核心提取器
    "SceneExtractor",
    
    # Prompts
    "SCENE_SYSTEM_PROMPT",
    "SCREENPLAY_SCENE_SPLIT_PROMPT",
    "SCENE_ANALYSIS_PROMPT",
    "SCENE_PROMPT_GENERATION",
    "CAMERA_ANGLES_GENERATION",
    "BATCH_SCENE_EXTRACTION_PROMPT",
    "get_style_info",
]

