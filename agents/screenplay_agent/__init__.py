"""
🎬 Screenplay Agent - 剧本编剧模块

将小说分析结果转换为动漫剧本格式。

模型已迁移至 core/domain/screenplay.py

主要组件:
- ScreenplayAgent: 剧本编剧主 Agent
- ScreenplayExtractor: 场景提取器核心逻辑
- ScreenplayConfig: 用户配置
- ScreenplayData: 剧本数据结构

使用示例:
    from agents.screenplay_agent import ScreenplayAgent, ScreenplayConfig
    
    # 创建 Agent
    agent = ScreenplayAgent(work_dir="/path/to/project")
    
    # 配置（可选）
    config = ScreenplayConfig(
        target_episodes=12,
        episode_duration=24,
        adaptation_style="condensed"
    )
    
    # 执行
    result = agent.process(config=config)
    
    # 获取结果
    episodes = agent.get_episodes()
    scenes = agent.get_scenes()
"""

# 领域模型从 core.domain 导入
from core.domain import (
    # 枚举
    ProcessingStrategy,
    BatchMode,
    AdaptationStyle,
    ToneStyle,
    PacingPreference,
    SceneImportance,
    ScenePacing,
    TransitionType,
    DialogueExtension,
    
    # 配置
    ScreenplayConfig,
    ContextManagementConfig,
    
    # 场景相关
    SceneHeading,
    Dialogue,
    TechnicalNotes,
    SourceReference,
    Scene,
    Transition,
    
    # 集相关
    EpisodeStructure,
    EpisodeStats,
    EndHook,
    Episode,
    
    # 剧本
    ScreenplayMeta,
    AdaptationNote,
    CharacterInScreenplay,
    LocationInfo,
    ChapterSceneData,
    ProcessingBatch,
    ScreenplayState,
    ScreenplayData,
)

from .extractor import ScreenplayExtractor

from .agent import (
    ScreenplayAgent,
    create_screenplay_agent,
    process_screenplay,
)

from .tools import (
    SCREENPLAY_TOOLS,
    get_tools_descriptions,
)

__all__ = [
    # 主类
    "ScreenplayAgent",
    "ScreenplayExtractor",
    
    # 便捷函数
    "create_screenplay_agent",
    "process_screenplay",
    
    # 枚举
    "ProcessingStrategy",
    "BatchMode",
    "AdaptationStyle",
    "ToneStyle",
    "PacingPreference",
    "SceneImportance",
    "ScenePacing",
    "TransitionType",
    "DialogueExtension",
    
    # 配置
    "ScreenplayConfig",
    "ContextManagementConfig",
    
    # 数据模型
    "SceneHeading",
    "Dialogue",
    "TechnicalNotes",
    "SourceReference",
    "Scene",
    "Transition",
    "EpisodeStructure",
    "EpisodeStats",
    "EndHook",
    "Episode",
    "ScreenplayMeta",
    "AdaptationNote",
    "CharacterInScreenplay",
    "LocationInfo",
    "ChapterSceneData",
    "ProcessingBatch",
    "ScreenplayState",
    "ScreenplayData",
    
    # 工具
    "SCREENPLAY_TOOLS",
    "get_tools_descriptions",
]
