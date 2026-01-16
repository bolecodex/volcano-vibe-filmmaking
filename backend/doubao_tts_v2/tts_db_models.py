# -*- coding: utf-8 -*-
"""
TTS Agent 数据库模型

基于 TTS_Agent架构设计.md 设计文档实现

包含:
- TTSSession: TTS 会话主表
- TTSDialogueItem: 对话条目表
- TTSVoiceMapping: 音色映射表
"""

import json
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional
from sqlalchemy import (
    Column, Integer, String, Text, Boolean, DateTime, 
    ForeignKey, Index, Enum as SQLEnum
)
from sqlalchemy.orm import relationship
from enum import Enum

# 导入项目数据库 Base
from backend.models.project_db import ProjectBase


def generate_session_id() -> str:
    """生成会话 UUID"""
    return str(uuid.uuid4())


# ============================================================================
#                              枚举定义
# ============================================================================

class SessionStatus(str, Enum):
    """TTS 会话状态"""
    CREATED = "created"              # 刚创建
    ANALYZING = "analyzing"          # 正在分析输入
    DIALOGUE_READY = "dialogue_ready"  # 对话列表就绪，等待确认
    MATCHING = "matching"            # 正在匹配音色
    VOICE_READY = "voice_ready"      # 音色匹配完成，等待确认
    SYNTHESIZING = "synthesizing"    # 正在批量合成
    COMPLETED = "completed"          # 合成完成
    ERROR = "error"                  # 发生错误


class InputType(str, Enum):
    """输入类型"""
    TOPIC = "topic"           # 主题输入，需要生成对话
    ARTICLE = "article"       # 长文输入，需要提取对话
    DIALOGUE = "dialogue"     # 对话输入，直接解析


# ============================================================================
#                              TTS 会话主表
# ============================================================================

class TTSSession(ProjectBase):
    """
    TTS 会话主表
    
    存储 TTS 任务的状态和元数据，支持三阶段流程的状态管理。
    """
    __tablename__ = 'tts_sessions'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(64), unique=True, nullable=False, default=generate_session_id, comment='UUID，唯一标识')
    project_id = Column(Integer, ForeignKey('projects.id', ondelete='SET NULL'), nullable=True, comment='关联项目ID (可选)')
    
    # 状态管理
    status = Column(String(32), default=SessionStatus.CREATED.value, nullable=False, comment='会话状态')
    
    # 输入数据
    user_input = Column(Text, nullable=True, comment='用户原始输入')
    input_type = Column(String(16), nullable=True, comment='输入类型: topic/article/dialogue')
    
    # 输出数据
    merged_audio_path = Column(String(512), nullable=True, comment='合并音频文件路径')
    total_duration_ms = Column(Integer, nullable=True, comment='总音频时长 (毫秒)')
    
    # 错误处理
    error = Column(Text, nullable=True, comment='错误信息')
    error_stage = Column(String(32), nullable=True, comment='发生错误的阶段')
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    dialogue_items = relationship("TTSDialogueItem", back_populates="session", cascade="all, delete-orphan", order_by="TTSDialogueItem.index")
    voice_mappings = relationship("TTSVoiceMapping", back_populates="session", cascade="all, delete-orphan")
    
    # 索引
    __table_args__ = (
        Index('idx_tts_sessions_status', 'status'),
        Index('idx_tts_sessions_project', 'project_id'),
        Index('idx_tts_sessions_created', 'created_at'),
        {'extend_existing': True},
    )
    
    def to_dict(self, include_dialogues: bool = False, include_voices: bool = False) -> Dict[str, Any]:
        result = {
            "id": self.id,
            "session_id": self.session_id,
            "project_id": self.project_id,
            "status": self.status,
            "user_input": self.user_input,
            "input_type": self.input_type,
            "merged_audio_path": self.merged_audio_path,
            "total_duration_ms": self.total_duration_ms,
            "error": self.error,
            "error_stage": self.error_stage,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_dialogues:
            result["dialogue_items"] = [item.to_dict() for item in self.dialogue_items]
        if include_voices:
            result["voice_mappings"] = [mapping.to_dict() for mapping in self.voice_mappings]
        return result


# ============================================================================
#                              对话条目表
# ============================================================================

class TTSDialogueItem(ProjectBase):
    """
    对话条目表
    
    存储对话分析阶段生成的对话列表，每条对话独立存储，支持单条编辑。
    """
    __tablename__ = 'tts_dialogue_items'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey('tts_sessions.id', ondelete='CASCADE'), nullable=False)
    
    # 对话内容
    index = Column(Integer, nullable=False, comment='对话序号 (从1开始)')
    character = Column(String(64), nullable=False, comment='角色名称')
    character_desc = Column(String(256), nullable=True, comment='角色描述 (用于音色匹配)')
    text = Column(Text, nullable=False, comment='台词内容')
    instruction = Column(String(512), nullable=True, comment='语音指令，如 [#用悲伤的语气说]')
    context = Column(Text, nullable=True, comment='上下文描述 (用于 context_texts 参数)')
    
    # 合成结果
    audio_path = Column(String(512), nullable=True, comment='单句音频文件路径')
    duration_ms = Column(Integer, nullable=True, comment='音频时长 (毫秒)')
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    session = relationship("TTSSession", back_populates="dialogue_items")
    
    # 索引
    __table_args__ = (
        Index('idx_tts_dialogues_session', 'session_id'),
        Index('idx_tts_dialogues_index', 'session_id', 'index'),
        {'extend_existing': True},
    )
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "session_id": self.session_id,
            "index": self.index,
            "character": self.character,
            "character_desc": self.character_desc,
            "text": self.text,
            "instruction": self.instruction,
            "context": self.context,
            "audio_path": self.audio_path,
            "duration_ms": self.duration_ms,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


# ============================================================================
#                              音色映射表
# ============================================================================

class TTSVoiceMapping(ProjectBase):
    """
    音色映射表
    
    存储音色匹配阶段生成的角色-音色映射关系，每个角色一条记录。
    """
    __tablename__ = 'tts_voice_mappings'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(Integer, ForeignKey('tts_sessions.id', ondelete='CASCADE'), nullable=False)
    
    # 角色信息
    character = Column(String(64), nullable=False, comment='角色名称')
    
    # 音色信息
    voice_id = Column(String(128), nullable=False, comment='豆包音色 ID')
    voice_name = Column(String(128), nullable=True, comment='音色显示名称')
    reason = Column(Text, nullable=True, comment='匹配理由')
    
    # 试听信息
    preview_audio = Column(String(512), nullable=True, comment='试听音频文件路径')
    preview_text = Column(String(512), nullable=True, comment='试听文本 (第一句台词)')
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关系
    session = relationship("TTSSession", back_populates="voice_mappings")
    
    # 索引和约束
    __table_args__ = (
        Index('idx_tts_voices_session', 'session_id'),
        Index('idx_tts_voices_character', 'session_id', 'character', unique=True),  # 会话内角色唯一
        {'extend_existing': True},
    )
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "session_id": self.session_id,
            "character": self.character,
            "voice_id": self.voice_id,
            "voice_name": self.voice_name,
            "reason": self.reason,
            "preview_audio": self.preview_audio,
            "preview_text": self.preview_text,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
