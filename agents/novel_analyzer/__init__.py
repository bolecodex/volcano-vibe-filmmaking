"""
📚 NovelAnalyzerOrchestrator - 小说分析编排 Agent

协调 HighlightAgent、StylePromptAgent、EntityAgent 完成小说综合分析。

功能:
- 分析故事梗概（标题、类型、概要、核心冲突）
- 分析美术风格（基础画风、风格词、详细描述）
- 提取主体列表（角色 + 场景，含绘画提示词）
- 支持执行记录和中断恢复（检查点机制）

使用示例:
    from agents.novel_analyzer import NovelAnalyzerOrchestrator, analyze_novel
    
    # 方式1: 使用 Agent 类
    orchestrator = NovelAnalyzerOrchestrator()
    result = orchestrator.analyze_file("novel.md")
    
    # 方式2: 使用便捷函数
    result = analyze_novel(file_path="novel.md")
    
    # 获取结果
    print(result["synopsis"])           # 故事梗概
    print(result["art_style"])          # 美术风格
    print(result["entities"])           # 主体列表
    print(result["formatted_output"])   # 格式化报告
    
    # 检查点功能（执行记录和中断恢复）
    orchestrator = NovelAnalyzerOrchestrator(
        enable_checkpoint=True,   # 启用检查点存储（默认 True）
        auto_resume=True,         # 自动检测并恢复未完成任务（默认 True）
    )
    
    # 列出未完成任务
    incomplete = orchestrator.list_incomplete_tasks()
    
    # 手动恢复指定任务
    result = orchestrator.resume_task("execution_id_here")
    
    # 清理已完成的旧任务
    orchestrator.cleanup_completed_tasks(older_than_days=7)

输出格式:
    {
        "success": True,
        "synopsis": {
            "title": "...",
            "genre": "...",
            "summary": "...",
            "core_conflict": "..."
        },
        "art_style": {
            "base_style": "...",
            "style_keywords": [...],
            "detailed_prompt": "...",
            "mood": "...",
            "genre": "..."
        },
        "entities": {
            "characters": [...],
            "scenes": [...],
            "character_count": N,
            "scene_count": N
        },
        "formatted_output": "# 小说分析报告\\n..."
    }
"""

from .agent import NovelAnalyzerOrchestrator, analyze_novel
from .models import (
    AnalysisPhase,
    ArtStyleResult,
    EntityResult,
    HighlightItem,
    NovelAnalysisResult,
    OrchestratorState,
    SynopsisResult,
)
from .checkpoint import CheckpointManager, ExecutionCheckpoint

__all__ = [
    # Agent
    "NovelAnalyzerOrchestrator",
    "analyze_novel",
    # Models
    "AnalysisPhase",
    "ArtStyleResult",
    "EntityResult",
    "HighlightItem",
    "NovelAnalysisResult",
    "OrchestratorState",
    "SynopsisResult",
    # Checkpoint
    "CheckpointManager",
    "ExecutionCheckpoint",
]

