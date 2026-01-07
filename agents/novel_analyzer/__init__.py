"""
📚 NovelAnalyzerOrchestrator - 小说分析编排 Agent (重构版)

协调六个子 Agent 完成小说综合分析:
- ScreenplayAgent: 剧本改编（第一步，为后续分析提供结构化文本）
- ProjectSummaryAgent: 项目概要分析（名称、类型、风格、时代等）
- StylePromptAgent: 风格提取（美术风格锚点）
- EntityExtractorAgent: 实体提取（角色、道具）
- SceneExtractorAgent: 场景提取（从剧本提取场景，生成多角度镜头）
- ShotExtractorAgent: 分镜头提取（从场景生成分镜序列）

工作流程:
0. Phase 0: ScreenplayAgent - 将小说改编为剧本（第一步）
1. Phase 1: ProjectSummaryAgent - 提取项目概要
2. Phase 2: StylePromptAgent - 提取美术风格锚点
3. Phase 3: EntityExtractorAgent - 提取实体（角色、道具）
4. Phase 4: SceneExtractorAgent - 提取场景
5. Phase 5: ShotExtractorAgent - 提取分镜头
6. Phase 6: 聚合结果并格式化输出

输入: 项目ID
输出:
- 剧本（Markdown 格式）
- 项目概要（名称、描述、类型、基调、时代、世界观、主题等）
- 风格锚点（基础风格、风格提示词、色彩方案等）
- 实体列表（角色、道具）
- 场景和分镜头

支持流式输出。

使用示例:
    from agents.novel_analyzer import NovelAnalyzerOrchestrator, analyze_novel
    
    # 方式1: 使用 Agent 类
    orchestrator = NovelAnalyzerOrchestrator()
    result = orchestrator.run(project_id="xxx-xxx-xxx")
    
    # 方式2: 使用便捷函数
    result = analyze_novel(project_id="xxx-xxx-xxx")
    
    # 方式3: 流式分析（可实时查看剧本生成）
    from agents.novel_analyzer import analyze_novel_stream
    for event in analyze_novel_stream(project_id="xxx-xxx-xxx"):
        if event["type"] == "progress":
            print(f"进度: {event['data']['progress']}%")
        elif event["type"] == "screenplay_token":
            # 实时输出剧本生成的内容
            print(event["data"]["token"], end="", flush=True)
        elif event["type"] == "complete":
            print("分析完成")
    
    # 方式3b: 使用回调函数流式输出剧本
    def on_screenplay(token):
        print(token, end="", flush=True)
    
    result = analyze_novel(
        project_id="xxx-xxx-xxx",
        streaming=True,
        on_screenplay_token=on_screenplay
    )
    
    # 方式4: 异步分析
    from agents.novel_analyzer import analyze_novel_async
    result = await analyze_novel_async(project_id="xxx-xxx-xxx")
    
    # 获取结果
    print(result["screenplay"])     # 剧本改编
    print(result["summary"])        # 项目概要
    print(result["entities"])       # 实体列表
    print(result["scenes"])         # 场景列表（新版分离）
    print(result["shots"])          # 分镜头列表（新版分离）
    print(result["scene_shots"])    # 场景分镜（兼容旧版合并结果）
    print(result["style_anchor"])   # 风格锚点
    print(result["formatted_output"])  # 格式化报告

输出格式:
    {
        "success": True,
        "project_id": "uuid-string",
        "screenplay": {
            "screenplay": "...(Markdown格式剧本)...",
            "screenplay_length": N,
            "project_name": "..."
        },
        "summary": {
            "name": "...",
            "description": "...",
            "genre": "...",
            "tone": "...",
            "era": "...",
            "world_setting": "...",
            "synopsis": "...",
            "themes": [...]
        },
        "entities": {
            "characters": [...],
            "items": [...],
            "characters_count": N,
            "items_count": N
        },
        "scenes": {
            "scenes": [...],
            "total_scenes": N,
            "total_camera_angles": N
        },
        "shots": {
            "shots": [...],
            "scenes_with_shots": [...],
            "total_shots": N,
            "total_duration_seconds": N
        },
        "scene_shots": {
            "scenes": [...],
            "total_scenes": N,
            "total_shots": N
        },
        "style_anchor": {
            "base_style": "...",
            "style_prompt": "...",
            "negative_prompt": "...",
            "lighting_style": "...",
            "color_palette": [...],
            "matched_style_name": "..."
        },
        "formatted_output": "# 小说分析报告\\n..."
    }
"""

from .agent import (
    NovelAnalyzerOrchestrator,
    analyze_novel,
    analyze_novel_stream,
    analyze_novel_async,
    analyze_novel_stream_async,
)
from .models import (
    AnalysisPhase,
    ScreenplayResult,
    SummaryResult,
    EntityResult,
    SceneResult,
    ShotResult,
    SceneShotResult,
    StyleResult,
    OrchestratorState,
    NovelAnalysisResult,
    # 兼容性别名
    ArtStyleResult,
    SynopsisResult,
    HighlightItem,
)

__all__ = [
    # Agent
    "NovelAnalyzerOrchestrator",
    "analyze_novel",
    "analyze_novel_stream",
    "analyze_novel_async",
    "analyze_novel_stream_async",
    # Models
    "AnalysisPhase",
    "ScreenplayResult",
    "SummaryResult",
    "EntityResult",
    "SceneResult",
    "ShotResult",
    "SceneShotResult",
    "StyleResult",
    "OrchestratorState",
    "NovelAnalysisResult",
    # 兼容性别名
    "ArtStyleResult",
    "SynopsisResult",
    "HighlightItem",
]
