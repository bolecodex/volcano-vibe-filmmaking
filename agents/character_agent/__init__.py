"""
👤 CharacterAgent 模块 (LLM 驱动版)

人物信息提取与分析 Agent
- 使用 LLM 从章节中智能提取角色
- 自动合并同一角色的不同称呼
- 过滤一次性角色
- 精炼整合角色描述
- 🚀 LangGraph 并发提取（50 并发）

模型已迁移至 core/domain/character.py
"""

from .agent import CharacterAgent

# 领域模型从 core.domain 导入
from core.domain import (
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
from .concurrent_extractor import (
    LangGraphConcurrentExtractor,
    ChapterExtractionResult,
    create_concurrent_extraction_tool,
)

__all__ = [
    # Agent
    "CharacterAgent",
    "CharacterExtractor",
    # 并发提取
    "LangGraphConcurrentExtractor",
    "ChapterExtractionResult",
    "create_concurrent_extraction_tool",
    # Models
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
