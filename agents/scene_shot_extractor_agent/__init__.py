# -*- coding: utf-8 -*-
"""
🎬 场景与分镜头提取 Agent（组合模块）

这是一个组合模块，整合了 SceneExtractorAgent 和 ShotExtractorAgent。

## 重构说明

原有的 scene_shot_extractor_agent 已被拆分为两个独立的 Agent：
- scene_extractor_agent: 从剧本提取场景
- shot_extractor_agent: 从场景提取分镜

本模块提供：
1. SceneShotOrchestrator: 组合编排器，串联两个 Agent
2. 向后兼容的导出，保持原有代码可用

## 推荐使用方式

### 方式一：使用组合编排器（推荐）

    from agents.scene_shot_extractor_agent import SceneShotOrchestrator
    
    orchestrator = SceneShotOrchestrator(project_id="xxx")
    result = orchestrator.extract_from_project("xxx")

### 方式二：分步使用独立 Agent

    from agents.scene_extractor_agent import extract_scenes_from_project
    from agents.shot_extractor_agent import extract_shots_from_project
    
    # Step 1: 提取场景
    scene_result = extract_scenes_from_project("xxx")
    
    # Step 2: 提取分镜
    shot_result = extract_shots_from_project("xxx")

### 方式三：使用便捷函数

    from agents.scene_shot_extractor_agent import extract_scenes_and_shots_from_project
    
    result = extract_scenes_and_shots_from_project("xxx")
"""

# ============================================================================
#                              新的组合编排器（推荐）
# ============================================================================

from agents.scene_shot_extractor_agent.combined import (
    SceneShotOrchestrator,
    extract_scenes_and_shots,
    extract_scenes_and_shots_from_project,
)

# ============================================================================
#                              独立 Agent 导出
# ============================================================================

# 场景提取 Agent
from agents.scene_extractor_agent import (
    create_scene_extractor_agent,
    SceneExtractor,
    extract_scenes,
    extract_scenes_from_project,
)

# 分镜提取 Agent
from agents.shot_extractor_agent import (
    create_shot_extractor_agent,
    ShotExtractor,
    extract_shots,
    extract_shots_from_project,
)

# ============================================================================
#                              共享模型导出
# ============================================================================

from agents.shared_models import (
    # 输入数据结构
    CharacterInfo,
    StyleAnchorInfo,
    ProjectMetaInfo,
    PropInfo,
    
    # 场景模型
    SceneSegment,
    SceneCameraAngle,
    ExtractedScene,
    SceneExtractionMetadata,
    SceneExtractionResult,
    
    # 分镜模型
    ShotCharacterInfo,
    ShotPropInfo,
    ExtractedShot,
    ShotExtractionOptions,
    ShotExtractionMetadata,
    ShotExtractionResult,
    
    # 枚举类型
    TimeOfDay,
    ShotType,
    CameraAngle,
    CameraMovement,
    DialogueType,
    TransitionType,
)

# ============================================================================
#                              向后兼容导出（保持原有代码可用）
# ============================================================================

# 原有的 create_scene_shot_agent 现在指向组合 Agent 创建函数
def create_scene_shot_agent(
    project_id=None,
    model=None,
    llm_config=None,
    verbose=True,
    streaming=False,
    on_token=None,
    auto_save=True,
):
    """
    创建场景与分镜头提取 Agent（向后兼容）
    
    注意：这是一个兼容性封装。推荐使用 SceneShotOrchestrator 或独立的
    create_scene_extractor_agent / create_shot_extractor_agent。
    """
    from warnings import warn
    warn(
        "create_scene_shot_agent 已重构。推荐使用 SceneShotOrchestrator 或独立的 "
        "scene_extractor_agent / shot_extractor_agent。",
        DeprecationWarning,
        stacklevel=2
    )
    
    # 返回场景提取 Agent（因为它是流程的第一步）
    return create_scene_extractor_agent(
        project_id=project_id,
        model=model,
        llm_config=llm_config,
        verbose=verbose,
        streaming=streaming,
        on_token=on_token,
        auto_save=auto_save,
    )


# 原有的便捷函数也保持兼容
def extract_scenes_stream(*args, **kwargs):
    """向后兼容：流式提取场景"""
    from warnings import warn
    warn(
        "extract_scenes_stream 已移动到 scene_extractor_agent 模块",
        DeprecationWarning,
        stacklevel=2
    )
    # 简化版本，不支持流式
    return extract_scenes(*args, **kwargs)


# ============================================================================
#                              导出列表
# ============================================================================

__all__ = [
    # 新的组合编排器（推荐）
    "SceneShotOrchestrator",
    "extract_scenes_and_shots",
    "extract_scenes_and_shots_from_project",
    
    # 场景提取 Agent
    "create_scene_extractor_agent",
    "SceneExtractor",
    "extract_scenes",
    "extract_scenes_from_project",
    
    # 分镜提取 Agent
    "create_shot_extractor_agent",
    "ShotExtractor",
    "extract_shots",
    "extract_shots_from_project",
    
    # 向后兼容
    "create_scene_shot_agent",
    "extract_scenes_stream",
    
    # 输入数据结构
    "CharacterInfo",
    "StyleAnchorInfo",
    "ProjectMetaInfo",
    "PropInfo",
    
    # 场景模型
    "SceneSegment",
    "SceneCameraAngle",
    "ExtractedScene",
    "SceneExtractionMetadata",
    "SceneExtractionResult",
    
    # 分镜模型
    "ShotCharacterInfo",
    "ShotPropInfo",
    "ExtractedShot",
    "ShotExtractionOptions",
    "ShotExtractionMetadata",
    "ShotExtractionResult",
    
    # 枚举类型
    "TimeOfDay",
    "ShotType",
    "CameraAngle",
    "CameraMovement",
    "DialogueType",
    "TransitionType",
]
