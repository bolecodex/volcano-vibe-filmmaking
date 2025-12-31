"""
📚 NovelAnalyzerOrchestrator - 小说分析编排 Agent

协调 HighlightAgent、StylePromptAgent、EntityAgent 完成小说综合分析。

功能:
- 分析故事梗概（标题、类型、概要、核心冲突）
- 分析美术风格（基础画风、风格词、详细描述）
- 提取主体列表（角色 + 场景，含绘画提示词）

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
]

