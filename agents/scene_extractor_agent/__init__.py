# -*- coding: utf-8 -*-
"""
🎬 场景提取 Agent (LangGraph 版本)

使用 LangGraph StateGraph + Send API 实现并行场景处理。

两阶段提取架构：
1. Stage 1: 从剧本提取场景列表，保存到数据库
2. Stage 2: 并发为每个场景生成多角度镜头，保存到数据库

主要组件:
- SceneExtractorAgent: 主编排 Agent
- create_graph: 创建 LangGraph StateGraph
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

# LangGraph 组件
from agents.scene_extractor_agent.graph import (
    create_graph,
    create_scene_extraction_graph,
    create_scene_extraction_graph_v2,
)

from agents.scene_extractor_agent.state import (
    ExtractedSceneInfo,
    CameraAngleInfo,
    CameraAngleResult,
    SceneError,
    SceneExtractionState,
    CameraAngleWorkerState,
)

from agents.scene_extractor_agent.nodes import (
    get_llm,
    set_llm,
    reset_llm,
    reset_llm_semaphore,
    load_context_node,
    extract_scenes_node,
    save_scenes_node,
    camera_angle_worker,
    aggregate_and_save_node,
)

# Prompts
from agents.scene_extractor_agent.prompts import (
    # 新版 LangGraph prompts
    SCENE_EXTRACTION_SYSTEM_PROMPT,
    SCENE_EXTRACTION_USER_PROMPT,
    CAMERA_ANGLE_SYSTEM_PROMPT,
    CAMERA_ANGLE_USER_PROMPT,
    # 旧版 prompts（保持兼容）
    SCENE_LIST_AGENT_SYSTEM_PROMPT,
    SCENE_LIST_TASK_PROMPT,
    CAMERA_ANGLE_AGENT_SYSTEM_PROMPT,
    CAMERA_ANGLE_TASK_PROMPT,
    get_style_info,
    DEFAULT_STYLE_INFO,
    DEMO_SCREENPLAY,
)

# 工具（保持兼容）
from agents.scene_extractor_agent.tools import (
    save_extracted_scene,
    finish_scene_extraction,
    save_camera_angles_for_scene,
    SCENE_LIST_TOOLS,
    CAMERA_ANGLE_TOOLS,
    ALL_TOOLS,
)

# 旧版组件（保持向后兼容，但标记为 deprecated）
try:
    from agents.scene_extractor_agent.scene_list_agent import SceneListAgent
    from agents.scene_extractor_agent.camera_angle_agent import (
        CameraAngleAgent,
        ConcurrentCameraAngleProcessor,
        get_scene_info_from_db,
        get_scene_infos_from_db,
    )
    _LEGACY_AVAILABLE = True
except ImportError:
    _LEGACY_AVAILABLE = False
    SceneListAgent = None
    CameraAngleAgent = None
    ConcurrentCameraAngleProcessor = None
    get_scene_info_from_db = None
    get_scene_infos_from_db = None


__all__ = [
    # 主 Agent
    "SceneExtractorAgent",
    
    # 便捷函数
    "extract_scenes",
    "extract_scenes_stream",
    "extract_scenes_from_project",
    "extract_scenes_from_project_stream",
    
    # LangGraph 组件
    "create_graph",
    "create_scene_extraction_graph",
    "create_scene_extraction_graph_v2",
    
    # State 类型
    "ExtractedSceneInfo",
    "CameraAngleInfo",
    "CameraAngleResult",
    "SceneError",
    "SceneExtractionState",
    "CameraAngleWorkerState",
    
    # 节点函数
    "get_llm",
    "set_llm",
    "reset_llm",
    "load_context_node",
    "extract_scenes_node",
    "save_scenes_node",
    "camera_angle_worker",
    "aggregate_and_save_node",
    
    # Prompts
    "SCENE_EXTRACTION_SYSTEM_PROMPT",
    "SCENE_EXTRACTION_USER_PROMPT",
    "CAMERA_ANGLE_SYSTEM_PROMPT",
    "CAMERA_ANGLE_USER_PROMPT",
    "SCENE_LIST_AGENT_SYSTEM_PROMPT",
    "SCENE_LIST_TASK_PROMPT",
    "CAMERA_ANGLE_AGENT_SYSTEM_PROMPT",
    "CAMERA_ANGLE_TASK_PROMPT",
    "get_style_info",
    "DEFAULT_STYLE_INFO",
    "DEMO_SCREENPLAY",
    
    # 工具
    "save_extracted_scene",
    "finish_scene_extraction",
    "save_camera_angles_for_scene",
    "SCENE_LIST_TOOLS",
    "CAMERA_ANGLE_TOOLS",
    "ALL_TOOLS",
    
    # 旧版组件（向后兼容）
    "SceneListAgent",
    "CameraAngleAgent",
    "ConcurrentCameraAngleProcessor",
    "get_scene_info_from_db",
    "get_scene_infos_from_db",
]
