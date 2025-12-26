"""
🎙️ VoiceAgent - 配音描述词生成 Agent

根据剧本/小说为角色生成 AI 配音描述词：
- 场景A：生成角色声线档案（VoiceProfile）
- 场景B：生成配音台词描述词（VoiceScript）
"""

from .agent import VoiceAgent
from .models import (
    VoiceProfile,
    PerformanceParams,
    DialogueClip,
    VoiceScript,
    VoiceState,
)

__all__ = [
    "VoiceAgent",
    "VoiceProfile",
    "PerformanceParams",
    "DialogueClip",
    "VoiceScript",
    "VoiceState",
]
