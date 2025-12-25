"""
👤 CharacterAgent 模块 (LLM 驱动版)

人物信息提取与分析 Agent
- 使用 LLM 从章节中智能提取角色
- 自动合并同一角色的不同称呼
- 过滤一次性角色
- 精炼整合角色描述
"""

from .agent import CharacterAgent
from .models import (
    Character,
    Relationship,
    CharacterType,
    RelationType,
    CharacterState,
    ChapterCharacter,
    RawSnippet,
    SnippetType,
    MergeLog,
    FilteredCharacter,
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
    "ChapterCharacter",
    "RawSnippet",
    "SnippetType",
    "MergeLog",
    "FilteredCharacter",
]

