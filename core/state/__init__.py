"""
状态管理模块

提供：
- OutputManager: 统一输出管理器
- 工作流状态定义
"""

from .output_manager import (
    OutputManager,
    ArtifactType,
    OutputPhase,
    ReviewStatus,
    Artifact,
    ProjectManifest,
    create_output_manager,
    get_output_manager,
)

from .workflow_state import (
    WorkflowPhase,
    NovelToAnimeState,
    AnalysisState,
    ScreenplayState,
    VisualState,
    create_initial_state,
    create_analysis_state,
    create_screenplay_state,
    create_visual_state,
    add_message,
    add_error,
    add_warning,
    update_phase,
    request_review,
    complete_review,
)

__all__ = [
    # Output Manager
    "OutputManager",
    "ArtifactType",
    "OutputPhase",
    "ReviewStatus",
    "Artifact",
    "ProjectManifest",
    "create_output_manager",
    "get_output_manager",
    # Workflow State
    "WorkflowPhase",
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

