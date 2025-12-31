"""
Backend 枚举类型和基础类型定义

这些类型用于 API 层，与领域模型分离。
"""
from enum import Enum


class ProjectPhase(str, Enum):
    """项目阶段"""
    INPUT = "input"
    ANALYSIS = "phase1_analysis"
    SCREENPLAY = "phase2_screenplay"
    VISUAL = "phase3_visual"
    COMPLETE = "complete"


class CharacterTypeEnum(str, Enum):
    """角色类型"""
    PROTAGONIST = "protagonist"       # 主角
    MAIN = "main"                     # 主要角色（兼容前端）
    DEUTERAGONIST = "deuteragonist"  # 第二主角
    ANTAGONIST = "antagonist"         # 反派
    SUPPORTING = "supporting"         # 配角
    MINOR = "minor"                   # 次要角色
    MENTIONED = "mentioned"           # 仅被提及


class RelationTypeEnum(str, Enum):
    """关系类型"""
    LOVER = "lover"
    SPOUSE = "spouse"
    FAMILY = "family"
    FRIEND = "friend"
    ALLY = "ally"
    MASTER = "master"
    DISCIPLE = "disciple"
    SUPERIOR = "superior"
    SUBORDINATE = "subordinate"
    ENEMY = "enemy"
    RIVAL = "rival"
    BETRAYER = "betrayer"
    ACQUAINTANCE = "acquaintance"
    STRANGER = "stranger"
    FORMER = "former"


class TaskStatusEnum(str, Enum):
    """任务状态"""
    PENDING = "pending"         # 等待执行
    RUNNING = "running"         # 正在运行
    COMPLETED = "completed"     # 已完成
    FAILED = "failed"           # 失败
    CANCELLED = "cancelled"     # 已取消


class TaskTypeEnum(str, Enum):
    """任务类型"""
    CHAPTER_SPLITTING = "chapter_splitting"
    CHARACTER_EXTRACTION = "character_extraction"
    NARRATIVE_EXTRACTION = "narrative_extraction"
    WORLDBUILDING_EXTRACTION = "worldbuilding_extraction"
    SCREENPLAY_GENERATION = "screenplay_generation"
    STORYBOARD = "storyboard_generation"  # 分镜生成
    STYLE_ANCHOR = "style_anchor"  # 风格锚点提取
    CHARACTER_VISUAL = "character_visual"  # 角色视觉生成
    ANALYSIS_PHASE = "analysis_phase"
    NOVEL_ANALYSIS = "novel_analysis"  # 小说综合分析

