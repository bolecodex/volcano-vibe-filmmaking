# -*- coding: utf-8 -*-
"""
豆包语音合成 2.0 模块

提供火山引擎豆包语音合成 API 的 Python 封装。
支持大模型音色、多种音频格式、语速调节等功能。

TTS Agent 相关组件：
- tts_api_models: API 请求/响应 Pydantic 模型
- tts_router: FastAPI 路由器
- tts_db_models: 数据库模型
"""

# 核心服务（始终可用）
from .service import DoubaoTTSService
from .models import TTSConfig, TTSResult, AudioEncoding, VoicePresets

__all__ = [
    # 核心服务
    "DoubaoTTSService",
    "TTSConfig",
    "TTSResult",
    "AudioEncoding",
    "VoicePresets",
]

# 数据库模型（需要 backend models 支持，可能不可用）
try:
    from .tts_db_models import TTSSession, TTSDialogueItem, TTSVoiceMapping, SessionStatus
    __all__.extend([
        "TTSSession",
        "TTSDialogueItem",
        "TTSVoiceMapping",
        "SessionStatus",
    ])
except ImportError:
    # 独立运行时可能没有 models.project_db
    TTSSession = None
    TTSDialogueItem = None
    TTSVoiceMapping = None
    SessionStatus = None

# API 相关（需要 FastAPI 和数据库模型支持，可能不可用）
try:
    from .tts_api_models import (
        SessionStatusEnum,
        DialogueItemModel,
        VoiceMappingModel,
        CreateSessionRequest,
        AnalyzeRequest,
        RefineDialogueRequest,
        UpdateDialogueRequest,
        RematchVoiceRequest,
        ChangeVoiceRequest,
        SessionResponse,
        DialogueListResponse,
        VoiceMappingResponse,
        SynthesisResultResponse,
    )
    from .tts_router import router as tts_router
    
    __all__.extend([
        "SessionStatusEnum",
        "DialogueItemModel",
        "VoiceMappingModel",
        "CreateSessionRequest",
        "AnalyzeRequest",
        "RefineDialogueRequest",
        "UpdateDialogueRequest",
        "RematchVoiceRequest",
        "ChangeVoiceRequest",
        "SessionResponse",
        "DialogueListResponse",
        "VoiceMappingResponse",
        "SynthesisResultResponse",
        "tts_router",
    ])
except ImportError:
    # 独立运行时可能没有 FastAPI 或 models.project_db
    pass
