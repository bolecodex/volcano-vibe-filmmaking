"""
📚 NovelAnalyzerOrchestrator - 小说分析编排 Agent

协调 HighlightAgent、StylePromptAgent、EntityAgent 完成小说综合分析。

功能:
- 分析故事梗概（标题、类型、概要、核心冲突）
- 分析美术风格（基础画风、风格词、详细描述）
- 提取主体列表（角色 + 场景，含绘画提示词）
- 支持执行记录和中断恢复（检查点机制）
- 每个分析任务使用 UUID 目录隔离，便于管理多个分析任务

输出目录结构:
    {output_dir}/
    ├── .checkpoints/                    # 检查点索引目录
    │   └── {uuid}.checkpoint.json       # 检查点文件
    └── {uuid}/                          # 每个分析任务的 UUID 目录
        ├── characters.json              # 角色数据
        ├── scenes.json                  # 场景数据
        ├── analysis.json                # 解析后的结构化分析结果
        ├── full_result.json             # 完整聚合结果（含原始数据）
        └── report.md                    # Markdown 格式报告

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
    print(result["task_id"])            # 任务 UUID
    print(result["task_output_dir"])    # 任务输出目录
    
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
        "task_id": "uuid-string",           # 任务 UUID
        "task_output_dir": "/path/to/uuid", # 任务输出目录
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

