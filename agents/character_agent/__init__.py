"""
👤 CharacterAgent 模块

人物信息提取与分析 Agent
从章节内容中提取角色信息、属性、关系等
"""

from .agent import CharacterAgent
from .models import (
    Character,
    Relationship,
    CharacterType,
    RelationType,
    CharacterState
)
from .extractor import CharacterExtractor

__all__ = [
    "CharacterAgent",
    "CharacterExtractor",
    "Character",
    "Relationship",
    "CharacterType",
    "RelationType",
    "CharacterState",
]

