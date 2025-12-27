"""
Schemas 模块
包含状态定义和输出管理器

已迁移至 core/state/
此文件保留用于向后兼容，新代码应使用 from core.state import ...
"""

# 全部从 core.state 导入（保持向后兼容）
from core.state import (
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
    
    # 工作流状态
    WorkflowPhase,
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

# 为了兼容性保留的别名
StateReviewStatus = ReviewStatus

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
