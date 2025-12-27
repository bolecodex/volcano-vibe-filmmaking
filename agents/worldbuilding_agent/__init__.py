"""
🌍 世界观构建Agent模块

提供世界观构建分析功能，包括：
- 时空背景分析：时代、地理、历史
- 社会体系分析：政治、阶层、文化
- 力量体系分析：等级、能力、规则
- 势力组织分析：宗门、势力关系
- 视觉指南生成：风格、色彩、氛围

模型已迁移至 core/domain/worldbuilding.py

使用示例:
    from agents.worldbuilding_agent import WorldbuildingAgent
    
    agent = WorldbuildingAgent(work_dir="./my_novel_project")
    result = agent.process()
    
    # 或使用直接模式（更快）
    result = agent.process_direct()
"""

from .agent import WorldbuildingAgent
from .extractor import WorldbuildingExtractor

# 领域模型从 core.domain 导入
from core.domain import (
    # ====== 状态管理 ======
    WorldbuildingState,
    
    # ====== 中间结果模型 ======
    ChapterWorldbuildingClues,
    GroupWorldbuildingData,
    
    # ====== 最终输出模型 ======
    WorldbuildingData,
    WorldbuildingMeta,
    
    # ====== 枚举类型 ======
    NovelType,
    WorldType,
    PeriodType,
    RegionType,
    LocationType,
    FactionType,
    WorldArtifactType as ArtifactType,
    CreatureType,
    PowerSystemType,
    
    # ====== 时代相关模型 ======
    Era,
    HistoricalEvent,
    
    # ====== 地理相关模型 ======
    Geography,
    Region,
    Location,
    
    # ====== 社会相关模型 ======
    Society,
    SocialClass,
    EconomySystem,
    CulturalPractice,
    
    # ====== 力量体系模型 ======
    PowerSystem,
    PowerLevel,
    Ability,
    
    # ====== 势力组织模型 ======
    Faction,
    
    # ====== 物品模型 ======
    WorldArtifact as Artifact,
    
    # ====== 生物模型 ======
    Creature,
    
    # ====== 语言术语模型 ======
    LanguageTerms,
    Honorific,
    Term,
    
    # ====== 视觉指南模型 ======
    VisualGuidelines,
)

__all__ = [
    # ====== 主要类 ======
    "WorldbuildingAgent",
    "WorldbuildingExtractor",
    
    # ====== 状态管理 ======
    "WorldbuildingState",
    
    # ====== 中间结果模型 ======
    "ChapterWorldbuildingClues",
    "GroupWorldbuildingData",
    
    # ====== 最终输出模型 ======
    "WorldbuildingData",
    "WorldbuildingMeta",
    
    # ====== 枚举类型 ======
    "NovelType",
    "WorldType",
    "PeriodType",
    "RegionType",
    "LocationType",
    "FactionType",
    "ArtifactType",
    "CreatureType",
    "PowerSystemType",
    
    # ====== 时代相关模型 ======
    "Era",
    "HistoricalEvent",
    
    # ====== 地理相关模型 ======
    "Geography",
    "Region",
    "Location",
    
    # ====== 社会相关模型 ======
    "Society",
    "SocialClass",
    "EconomySystem",
    "CulturalPractice",
    
    # ====== 力量体系模型 ======
    "PowerSystem",
    "PowerLevel",
    "Ability",
    
    # ====== 势力组织模型 ======
    "Faction",
    
    # ====== 物品模型 ======
    "Artifact",
    
    # ====== 生物模型 ======
    "Creature",
    
    # ====== 语言术语模型 ======
    "LanguageTerms",
    "Honorific",
    "Term",
    
    # ====== 视觉指南模型 ======
    "VisualGuidelines",
]
