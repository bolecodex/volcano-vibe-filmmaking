# -*- coding: utf-8 -*-
"""
📦 共享数据模型

为 scene_extractor_agent 和 shot_extractor_agent 提供共享的数据结构
"""

from agents.shared_models.input_models import (
    CharacterInfo,
    StyleAnchorInfo,
    ProjectMetaInfo,
    PropInfo,
)

from agents.shared_models.enums import (
    TimeOfDay,
    ShotType,
    CameraAngle,
    CameraMovement,
    DialogueType,
    TransitionType,
)

from agents.shared_models.scene_models import (
    SceneSegment,
    SceneCameraAngle,
    ExtractedScene,
    SceneExtractionMetadata,
    SceneExtractionResult,
    SceneExtractorState,
)

from agents.shared_models.shot_models import (
    ShotCharacterInfo,
    ShotPropInfo,
    ExtractedShot,
    ShotExtractionOptions,
    ShotExtractionMetadata,
    ShotExtractionResult,
    ShotExtractorState,
)

__all__ = [
    # 输入模型
    "CharacterInfo",
    "StyleAnchorInfo",
    "ProjectMetaInfo",
    "PropInfo",
    
    # 枚举类型
    "TimeOfDay",
    "ShotType",
    "CameraAngle",
    "CameraMovement",
    "DialogueType",
    "TransitionType",
    
    # 场景模型
    "SceneSegment",
    "SceneCameraAngle",
    "ExtractedScene",
    "SceneExtractionMetadata",
    "SceneExtractionResult",
    "SceneExtractorState",
    
    # 分镜模型
    "ShotCharacterInfo",
    "ShotPropInfo",
    "ExtractedShot",
    "ShotExtractionOptions",
    "ShotExtractionMetadata",
    "ShotExtractionResult",
    "ShotExtractorState",
]

