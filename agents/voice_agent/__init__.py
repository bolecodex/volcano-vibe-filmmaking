"""
🎙️ VoiceAgent - 配音描述词生成 Agent

根据剧本/小说为角色生成 AI 配音描述词：
- 场景A：生成角色声线档案（VoiceProfile）
- 场景B：生成配音台词描述词（VoiceScript）

模型已迁移至 core/domain/voice.py
"""

from .agent import VoiceAgent
from .extractor import VoiceExtractor

# 领域模型从 core.domain 导入
from core.domain import (
    VoiceProfile,
    PerformanceParams,
    DialogueClip,
    VoiceScript,
    VoiceState,
)

__all__ = [
    "VoiceAgent",
    "VoiceExtractor",
    "VoiceProfile",
    "PerformanceParams",
    "DialogueClip",
    "VoiceScript",
    "VoiceState",
]
