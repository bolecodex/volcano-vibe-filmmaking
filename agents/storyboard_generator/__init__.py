"""
🎬 StoryboardGeneratorAgent - 分镜生成 Agent

从小说内容直接生成分镜数据，输出标准 storyboard.json 格式。

功能:
- 场景识别: LLM 直接识别场景边界和元信息
- 镜头设计: 为每个场景设计镜头序列
- 提示词生成: 生成 AI 绘图提示词 (image/video)

使用示例:
    from agents.storyboard_generator import StoryboardGeneratorAgent, generate_storyboard
    
    # 方式1: 使用 Agent 类
    agent = StoryboardGeneratorAgent()
    result = agent.generate(novel_content)
    
    # 方式2: 使用便捷函数
    result = generate_storyboard(novel_content)
    
    # 方式3: 从分析结果生成
    result = agent.generate_from_analysis(
        content=novel_content,
        art_style=art_style_result,
        entities=entity_result
    )

输出格式:
    {
        "success": True,
        "storyboard": {
            "meta": {...},
            "scenes": [
                {
                    "sceneId": 1,
                    "sceneName": "...",
                    "location": "...",
                    "timeOfDay": "...",
                    "description": "...",
                    "atmosphere": "...",
                    "shots": [...]
                }
            ]
        }
    }
"""

from .agent import StoryboardGeneratorAgent, generate_storyboard
from .models import (
    StoryboardMeta,
    CameraInfo,
    DialogueInfo,
    PromptInfo,
    StoryboardShot,
    StoryboardScene,
    StoryboardData,
    StoryboardGeneratorState,
)

__all__ = [
    # Agent
    "StoryboardGeneratorAgent",
    "generate_storyboard",
    # Models
    "StoryboardMeta",
    "CameraInfo",
    "DialogueInfo",
    "PromptInfo",
    "StoryboardShot",
    "StoryboardScene",
    "StoryboardData",
    "StoryboardGeneratorState",
]

