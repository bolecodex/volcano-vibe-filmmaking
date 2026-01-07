# -*- coding: utf-8 -*-
"""
🎬 场景提取 Agent

两阶段提取架构：
1. Stage 1: 从剧本提取场景列表，保存到数据库
2. Stage 2: 并发为每个场景生成多角度镜头，保存到数据库

主要组件:
- SceneExtractorAgent: 主编排 Agent
- SceneListAgent: Stage 1 场景列表提取
- CameraAngleAgent: Stage 2 多角度镜头生成
- 便捷函数: extract_scenes, extract_scenes_from_project

使用示例:

    from agents.scene_extractor_agent import SceneExtractorAgent
    
    # 创建 Agent
    agent = SceneExtractorAgent(project_id="your-project-uuid")
    
    # 非流式执行
    result = agent.run(screenplay_content)
    
    # 流式执行
    for chunk in agent.run_stream(screenplay_content):
        print(chunk, end="", flush=True)
    
    # 或使用便捷函数
    from agents.scene_extractor_agent import extract_scenes
    result = extract_scenes(screenplay, project_id)
"""

# 主 Agent
from agents.scene_extractor_agent.agent import (
    SceneExtractorAgent,
    extract_scenes,
    extract_scenes_stream,
    extract_scenes_from_project,
    extract_scenes_from_project_stream,
)

# Stage 1: 场景列表提取
from agents.scene_extractor_agent.scene_list_agent import SceneListAgent

# Stage 2: 多角度镜头生成
from agents.scene_extractor_agent.camera_angle_agent import (
    CameraAngleAgent,
    ConcurrentCameraAngleProcessor,
    get_scene_info_from_db,
    get_scene_infos_from_db,
)

# 工具
from agents.scene_extractor_agent.tools import (
    save_extracted_scene,
    finish_scene_extraction,
    save_camera_angles_for_scene,
    SCENE_LIST_TOOLS,
    CAMERA_ANGLE_TOOLS,
    ALL_TOOLS,
)

# Prompts
from agents.scene_extractor_agent.prompts import (
    SCENE_LIST_AGENT_SYSTEM_PROMPT,
    SCENE_LIST_TASK_PROMPT,
    CAMERA_ANGLE_AGENT_SYSTEM_PROMPT,
    CAMERA_ANGLE_TASK_PROMPT,
    get_style_info,
    DEFAULT_STYLE_INFO,
    DEMO_SCREENPLAY,
)


__all__ = [
    # 主 Agent
    "SceneExtractorAgent",
    
    # 便捷函数
    "extract_scenes",
    "extract_scenes_stream",
    "extract_scenes_from_project",
    "extract_scenes_from_project_stream",
    
    # Stage 1
    "SceneListAgent",
    
    # Stage 2
    "CameraAngleAgent",
    "ConcurrentCameraAngleProcessor",
    "get_scene_info_from_db",
    "get_scene_infos_from_db",
    
    # 工具
    "save_extracted_scene",
    "finish_scene_extraction",
    "save_camera_angles_for_scene",
    "SCENE_LIST_TOOLS",
    "CAMERA_ANGLE_TOOLS",
    "ALL_TOOLS",
    
    # Prompts
    "SCENE_LIST_AGENT_SYSTEM_PROMPT",
    "SCENE_LIST_TASK_PROMPT",
    "CAMERA_ANGLE_AGENT_SYSTEM_PROMPT",
    "CAMERA_ANGLE_TASK_PROMPT",
    "get_style_info",
    "DEFAULT_STYLE_INFO",
    "DEMO_SCREENPLAY",
]
