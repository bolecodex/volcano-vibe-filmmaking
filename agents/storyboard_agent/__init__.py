"""
🎬 StoryboardAgent - 分镜设计 Agent

将剧本场景转化为动漫分镜脚本。

模型已迁移至 core/domain/storyboard.py

核心功能:
- 分镜拆解: 识别节拍点、划分帧边界、预估时长
- 镜头设计: 设计景别、机位、运动、构图
- 画面描述: 生成可视化的画面描述

使用示例:
    from agents.storyboard_agent import StoryboardAgent
    
    agent = StoryboardAgent(work_dir="/path/to/project")
    result = agent.process_quick()
"""

# 领域模型从 core.domain 导入
from core.domain import (
    ShotType,
    CameraMovement,
    CameraAngle,
    FrameType,
    StoryboardFrame,
    SceneStoryboard,
    EpisodeStoryboard,
    StoryboardConfig,
    StoryboardState,
    ValidationResult,
)

from .generator import StoryboardGenerator
from .validator import StoryboardValidator, validate_storyboard
from .agent import (
    StoryboardAgent,
    create_storyboard_agent,
    process_storyboard,
)

__all__ = [
    # 数据模型
    "ShotType",
    "CameraMovement",
    "CameraAngle",
    "FrameType",
    "StoryboardFrame",
    "SceneStoryboard",
    "EpisodeStoryboard",
    "StoryboardConfig",
    "StoryboardState",
    "ValidationResult",
    # 生成器
    "StoryboardGenerator",
    # 验证器
    "StoryboardValidator",
    "validate_storyboard",
    # Agent
    "StoryboardAgent",
    "create_storyboard_agent",
    "process_storyboard",
]
