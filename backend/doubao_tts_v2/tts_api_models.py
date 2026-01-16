# -*- coding: utf-8 -*-
"""
🎤 TTS API 请求/响应模型

基于 Pydantic 的 API 数据模型定义
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum


# ============================================================================
# 枚举类型
# ============================================================================

class SessionStatusEnum(str, Enum):
    """会话状态"""
    CREATED = "created"
    ANALYZING = "analyzing"
    DIALOGUE_READY = "dialogue_ready"
    MATCHING = "matching"
    VOICE_READY = "voice_ready"
    SYNTHESIZING = "synthesizing"
    COMPLETED = "completed"
    ERROR = "error"


class InputTypeEnum(str, Enum):
    """输入类型"""
    TOPIC = "topic"
    ARTICLE = "article"
    DIALOGUE = "dialogue"


# ============================================================================
# 基础数据模型
# ============================================================================

class DialogueItemModel(BaseModel):
    """对话条目"""
    index: int = Field(..., description="对话序号")
    character: str = Field(..., description="角色名称")
    character_desc: str = Field(default="", description="角色描述")
    text: str = Field(..., description="台词内容")
    instruction: str = Field(default="", description="语音指令")
    context: str = Field(default="", description="上下文描述")


class VoiceMappingModel(BaseModel):
    """音色映射"""
    character: str = Field(..., description="角色名称")
    voice_id: str = Field(..., description="音色ID")
    voice_name: str = Field(default="", description="音色名称")
    reason: str = Field(default="", description="匹配理由")
    preview_text: str = Field(default="", description="试听文本")
    preview_audio: str = Field(default="", description="试听音频路径")


# ============================================================================
# 请求模型
# ============================================================================

class CreateSessionRequest(BaseModel):
    """创建会话请求"""
    project_id: Optional[int] = Field(None, description="关联的项目ID")


class AnalyzeRequest(BaseModel):
    """分析输入请求"""
    user_input: str = Field(..., description="用户输入文本")


class RefineDialogueRequest(BaseModel):
    """对话修改请求"""
    instruction: str = Field(..., description="修改指令")
    target_indices: Optional[List[int]] = Field(None, description="目标索引列表")


class UpdateDialogueRequest(BaseModel):
    """手动更新对话请求"""
    dialogue_list: List[DialogueItemModel] = Field(..., description="对话列表")


class RematchVoiceRequest(BaseModel):
    """重新匹配音色请求"""
    instruction: str = Field(..., description="修改指令")
    target_characters: Optional[List[str]] = Field(None, description="目标角色列表")


class ChangeVoiceRequest(BaseModel):
    """手动更换音色请求"""
    voice_id: str = Field(..., description="新的音色ID")
    voice_name: Optional[str] = Field(None, description="音色名称")


# ============================================================================
# 响应模型
# ============================================================================

class SessionResponse(BaseModel):
    """会话响应"""
    session_id: str
    status: SessionStatusEnum
    project_id: Optional[int] = None
    user_input: Optional[str] = None
    input_type: Optional[str] = None
    dialogue_count: int = 0
    voice_mapping_count: int = 0
    audio_files_count: int = 0
    merged_audio: Optional[str] = None
    error: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class DialogueListResponse(BaseModel):
    """对话列表响应"""
    success: bool
    session_id: str
    input_type: Optional[str] = None
    dialogue_list: List[DialogueItemModel] = []
    error: Optional[str] = None


class VoiceMappingResponse(BaseModel):
    """音色映射响应"""
    success: bool
    session_id: str
    voice_mapping: List[VoiceMappingModel] = []
    error: Optional[str] = None


class SynthesisResultResponse(BaseModel):
    """合成结果响应"""
    success: bool
    session_id: str
    audio_files: List[str] = []
    merged_audio: Optional[str] = None
    output_dir: Optional[str] = None
    error: Optional[str] = None


class ErrorResponse(BaseModel):
    """错误响应"""
    success: bool = False
    error: str
    detail: Optional[str] = None


# ============================================================================
# SSE 事件模型
# ============================================================================

class SSEEvent(BaseModel):
    """SSE 事件"""
    event: str = Field(..., description="事件类型")
    data: Dict[str, Any] = Field(default_factory=dict, description="事件数据")


class AnalyzeStartEvent(SSEEvent):
    """分析开始事件"""
    event: str = "tts:analyze:start"


class AnalyzeProgressEvent(SSEEvent):
    """分析进度事件"""
    event: str = "tts:analyze:progress"


class AnalyzeCompleteEvent(SSEEvent):
    """分析完成事件"""
    event: str = "tts:analyze:complete"


class MatchStartEvent(SSEEvent):
    """匹配开始事件"""
    event: str = "tts:match:start"


class PreviewReadyEvent(SSEEvent):
    """试听就绪事件"""
    event: str = "tts:preview:ready"


class MatchCompleteEvent(SSEEvent):
    """匹配完成事件"""
    event: str = "tts:match:complete"


class SynthStartEvent(SSEEvent):
    """合成开始事件"""
    event: str = "tts:synth:start"


class SynthProgressEvent(SSEEvent):
    """合成进度事件"""
    event: str = "tts:synth:progress"


class SynthCompleteEvent(SSEEvent):
    """合成完成事件"""
    event: str = "tts:synth:complete"


class TTSErrorEvent(SSEEvent):
    """错误事件"""
    event: str = "tts:error"
