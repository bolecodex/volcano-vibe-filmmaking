"""
Schemas 模块
包含状态定义和输出管理器
"""

from .output_manager import (
    # 核心类
    OutputManager,
    OutputPhase,
    ArtifactType,
    ReviewStatus,
    Artifact,
    ProjectManifest,
    
    # 工厂函数
    create_output_manager,
    get_output_manager,
)

from .state import (
    # 枚举
    WorkflowPhase,
    ReviewStatus as StateReviewStatus,
    
    # 子状态类型
    ChapterInfo,
    CharacterInfo,
    PlotPoint,
    Storyline,
    WorldElement,
    SceneInfo,
    DialogueInfo,
    EpisodeInfo,
    StoryboardFrame,
    CharacterDesign,
    SceneRender,
    
    # 报告类型
    AnalysisReport,
    ScreenplayReport,
    VisualReport,
    
    # 主状态
    NovelToAnimeState,
    AnalysisState,
    ScreenplayState,
    VisualState,
    
    # 工厂函数
    create_initial_state,
    create_analysis_state,
    create_screenplay_state,
    create_visual_state,
    
    # 辅助函数
    add_message,
    add_error,
    add_warning,
    update_phase,
    request_review,
    complete_review,
)

__all__ = [
    # OutputManager
    "OutputManager",
    "OutputPhase", 
    "ArtifactType",
    "ReviewStatus",
    "Artifact",
    "ProjectManifest",
    "create_output_manager",
    "get_output_manager",
    
    # State
    "WorkflowPhase",
    "StateReviewStatus",
    "ChapterInfo",
    "CharacterInfo",
    "PlotPoint",
    "Storyline",
    "WorldElement",
    "SceneInfo",
    "DialogueInfo",
    "EpisodeInfo",
    "StoryboardFrame",
    "CharacterDesign",
    "SceneRender",
    "AnalysisReport",
    "ScreenplayReport",
    "VisualReport",
    "NovelToAnimeState",
    "AnalysisState",
    "ScreenplayState",
    "VisualState",
    "create_initial_state",
    "create_analysis_state",
    "create_screenplay_state",
    "create_visual_state",
    "add_message",
    "add_error",
    "add_warning",
    "update_phase",
    "request_review",
    "complete_review",
]

