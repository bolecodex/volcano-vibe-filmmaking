# -*- coding: utf-8 -*-
"""
🗄️ TTS Session Repository - 数据库 CRUD 仓库

封装 SQLAlchemy 操作，提供底层数据访问接口。
"""

import logging
from datetime import datetime
from typing import List, Dict, Any, Optional
from contextlib import contextmanager

from sqlalchemy.orm import Session

# 导入数据库模型 - 使用完整包路径以避免重复导入
from backend.doubao_tts_v2.tts_db_models import (
    TTSSession,
    TTSDialogueItem,
    TTSVoiceMapping,
    SessionStatus,
    InputType,
    generate_session_id,
)
from backend.models.project_db import get_project_database

logger = logging.getLogger(__name__)


class TTSSessionRepository:
    """
    TTS 会话数据仓库
    
    提供 TTS 会话相关的所有 CRUD 操作。
    
    Usage:
        repo = TTSSessionRepository()
        
        # 创建会话
        session = repo.create(user_input="职场面试")
        
        # 保存对话列表
        repo.save_dialogue_list(session.id, dialogue_list)
        
        # 获取完整会话数据
        session = repo.get_by_uuid(session.session_id)
    """
    
    def __init__(self, db_session: Optional[Session] = None):
        """
        初始化仓库
        
        Args:
            db_session: 外部传入的数据库会话（可选），不传则使用内部管理
        """
        self._external_session = db_session
        self._db = None
    
    @contextmanager
    def _get_session(self):
        """获取数据库会话的上下文管理器"""
        if self._external_session:
            # 使用外部会话，不管理生命周期
            yield self._external_session
        else:
            # 使用内部会话，自动管理生命周期
            if self._db is None:
                self._db = get_project_database()
            session = self._db.get_session()
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise
            finally:
                session.close()
    
    # ========================================================================
    # 会话 CRUD
    # ========================================================================
    
    def create(
        self,
        user_input: Optional[str] = None,
        input_type: Optional[str] = None,
        project_id: Optional[int] = None,
        output_dir: Optional[str] = None,
    ) -> TTSSession:
        """
        创建新的 TTS 会话
        
        Args:
            user_input: 用户输入文本
            input_type: 输入类型 (topic/article/dialogue)
            project_id: 关联的项目 ID
            output_dir: 输出目录路径
        
        Returns:
            TTSSession: 创建的会话对象
        """
        with self._get_session() as session:
            tts_session = TTSSession(
                session_id=generate_session_id(),
                user_input=user_input,
                input_type=input_type,
                project_id=project_id,
                status=SessionStatus.CREATED.value,
            )
            session.add(tts_session)
            session.flush()  # 获取 ID
            
            logger.info(f"[OK] 创建 TTS 会话: {tts_session.session_id}")
            
            # 返回前需要 expunge 以便在会话外使用
            session.expunge(tts_session)
            return tts_session
    
    def get_by_id(self, session_db_id: int) -> Optional[TTSSession]:
        """
        根据数据库主键 ID 获取会话
        
        Args:
            session_db_id: 数据库主键 ID
        
        Returns:
            TTSSession 或 None
        """
        with self._get_session() as session:
            tts_session = session.query(TTSSession).filter(
                TTSSession.id == session_db_id
            ).first()
            
            if tts_session:
                session.expunge(tts_session)
            return tts_session
    
    def get_by_uuid(self, session_uuid: str) -> Optional[TTSSession]:
        """
        根据 UUID 获取会话
        
        Args:
            session_uuid: 会话 UUID
        
        Returns:
            TTSSession 或 None
        """
        with self._get_session() as session:
            tts_session = session.query(TTSSession).filter(
                TTSSession.session_id == session_uuid
            ).first()
            
            if tts_session:
                session.expunge(tts_session)
            return tts_session
    
    def get_full_session(self, session_uuid: str) -> Optional[Dict[str, Any]]:
        """
        获取完整会话数据（包括对话列表和音色映射）
        
        Args:
            session_uuid: 会话 UUID
        
        Returns:
            完整会话数据字典
        """
        with self._get_session() as session:
            tts_session = session.query(TTSSession).filter(
                TTSSession.session_id == session_uuid
            ).first()
            
            if not tts_session:
                return None
            
            # 转换为字典，包含关联数据
            result = tts_session.to_dict(include_dialogues=True, include_voices=True)
            
            # 转换 dialogue_items 为标准格式
            result["dialogue_list"] = [
                {
                    "id": item["id"],
                    "index": item["index"],
                    "character": item["character"],
                    "character_desc": item["character_desc"] or "",
                    "text": item["text"],
                    "instruction": item["instruction"] or "",
                    "context": item["context"] or "",
                    "audio_path": item["audio_path"],
                    "duration_ms": item["duration_ms"],
                }
                for item in result.get("dialogue_items", [])
            ]
            del result["dialogue_items"]
            
            # 转换 voice_mappings 为标准格式
            result["voice_mapping"] = [
                {
                    "id": mapping["id"],
                    "character": mapping["character"],
                    "voice_id": mapping["voice_id"],
                    "voice_name": mapping["voice_name"] or "",
                    "reason": mapping["reason"] or "",
                    "preview_audio": mapping["preview_audio"] or "",
                    "preview_text": mapping["preview_text"] or "",
                }
                for mapping in result.get("voice_mappings", [])
            ]
            del result["voice_mappings"]
            
            # 收集音频文件列表
            result["audio_files"] = [
                item["audio_path"]
                for item in result["dialogue_list"]
                if item.get("audio_path")
            ]
            
            return result
    
    def update_status(
        self,
        session_db_id: int,
        status: str,
        error: Optional[str] = None,
        error_stage: Optional[str] = None,
    ) -> bool:
        """
        更新会话状态
        
        Args:
            session_db_id: 数据库主键 ID
            status: 新状态
            error: 错误信息
            error_stage: 错误发生的阶段
        
        Returns:
            是否更新成功
        """
        with self._get_session() as session:
            tts_session = session.query(TTSSession).filter(
                TTSSession.id == session_db_id
            ).first()
            
            if not tts_session:
                return False
            
            tts_session.status = status
            tts_session.updated_at = datetime.utcnow()
            
            if error is not None:
                tts_session.error = error
            if error_stage is not None:
                tts_session.error_stage = error_stage
            
            logger.debug(f"[LOG] 更新会话状态: {tts_session.session_id} -> {status}")
            return True
    
    def update_status_by_uuid(
        self,
        session_uuid: str,
        status: str,
        error: Optional[str] = None,
        error_stage: Optional[str] = None,
    ) -> bool:
        """根据 UUID 更新会话状态"""
        with self._get_session() as session:
            tts_session = session.query(TTSSession).filter(
                TTSSession.session_id == session_uuid
            ).first()
            
            if not tts_session:
                return False
            
            tts_session.status = status
            tts_session.updated_at = datetime.utcnow()
            
            if error is not None:
                tts_session.error = error
            if error_stage is not None:
                tts_session.error_stage = error_stage
            
            return True
    
    def delete(self, session_db_id: int) -> bool:
        """
        删除会话（级联删除对话和映射）
        
        Args:
            session_db_id: 数据库主键 ID
        
        Returns:
            是否删除成功
        """
        with self._get_session() as session:
            tts_session = session.query(TTSSession).filter(
                TTSSession.id == session_db_id
            ).first()
            
            if not tts_session:
                return False
            
            session_uuid = tts_session.session_id
            session.delete(tts_session)
            
            logger.info(f"🗑️ 删除 TTS 会话: {session_uuid}")
            return True
    
    def delete_by_uuid(self, session_uuid: str) -> bool:
        """根据 UUID 删除会话"""
        with self._get_session() as session:
            tts_session = session.query(TTSSession).filter(
                TTSSession.session_id == session_uuid
            ).first()
            
            if not tts_session:
                return False
            
            session.delete(tts_session)
            logger.info(f"🗑️ 删除 TTS 会话: {session_uuid}")
            return True
    
    def list_all(
        self,
        project_id: Optional[int] = None,
        status: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """
        列出会话
        
        Args:
            project_id: 按项目过滤
            status: 按状态过滤
            limit: 返回数量限制
            offset: 偏移量
        
        Returns:
            会话列表（摘要信息）
        """
        with self._get_session() as session:
            query = session.query(TTSSession)
            
            if project_id is not None:
                query = query.filter(TTSSession.project_id == project_id)
            if status is not None:
                query = query.filter(TTSSession.status == status)
            
            query = query.order_by(TTSSession.created_at.desc())
            query = query.limit(limit).offset(offset)
            
            sessions = query.all()
            
            return [
                {
                    "id": s.id,
                    "session_id": s.session_id,
                    "status": s.status,
                    "user_input": s.user_input[:100] if s.user_input else None,
                    "input_type": s.input_type,
                    "created_at": s.created_at.isoformat() if s.created_at else None,
                    "updated_at": s.updated_at.isoformat() if s.updated_at else None,
                }
                for s in sessions
            ]
    
    # ========================================================================
    # 对话条目操作
    # ========================================================================
    
    def save_dialogue_list(
        self,
        session_db_id: int,
        dialogue_list: List[Dict[str, Any]],
        replace: bool = True,
    ) -> List[TTSDialogueItem]:
        """
        保存对话列表
        
        Args:
            session_db_id: 会话数据库主键 ID
            dialogue_list: 对话列表
            replace: 是否替换现有数据
        
        Returns:
            保存的对话条目列表
        """
        with self._get_session() as session:
            if replace:
                # 删除现有对话
                session.query(TTSDialogueItem).filter(
                    TTSDialogueItem.session_id == session_db_id
                ).delete()
            
            # 创建新对话
            items = []
            for i, item_data in enumerate(dialogue_list):
                item = TTSDialogueItem(
                    session_id=session_db_id,
                    index=item_data.get("index", i + 1),
                    character=item_data.get("character", ""),
                    character_desc=item_data.get("character_desc", ""),
                    text=item_data.get("text", ""),
                    instruction=item_data.get("instruction", ""),
                    context=item_data.get("context", ""),
                    audio_path=item_data.get("audio_path"),
                    duration_ms=item_data.get("duration_ms"),
                )
                session.add(item)
                items.append(item)
            
            session.flush()
            
            logger.debug(f"[SAVE] 保存 {len(items)} 条对话到会话 {session_db_id}")
            
            # Expunge 以便在会话外使用
            for item in items:
                session.expunge(item)
            
            return items
    
    def save_dialogue_list_by_uuid(
        self,
        session_uuid: str,
        dialogue_list: List[Dict[str, Any]],
        replace: bool = True,
    ) -> Optional[List[TTSDialogueItem]]:
        """根据 UUID 保存对话列表"""
        with self._get_session() as session:
            tts_session = session.query(TTSSession).filter(
                TTSSession.session_id == session_uuid
            ).first()
            
            if not tts_session:
                return None
            
            if replace:
                session.query(TTSDialogueItem).filter(
                    TTSDialogueItem.session_id == tts_session.id
                ).delete()
            
            items = []
            for i, item_data in enumerate(dialogue_list):
                item = TTSDialogueItem(
                    session_id=tts_session.id,
                    index=item_data.get("index", i + 1),
                    character=item_data.get("character", ""),
                    character_desc=item_data.get("character_desc", ""),
                    text=item_data.get("text", ""),
                    instruction=item_data.get("instruction", ""),
                    context=item_data.get("context", ""),
                    audio_path=item_data.get("audio_path"),
                    duration_ms=item_data.get("duration_ms"),
                )
                session.add(item)
                items.append(item)
            
            session.flush()
            
            logger.debug(f"[SAVE] 保存 {len(items)} 条对话到会话 {session_uuid}")
            return items
    
    def get_dialogue_list(self, session_db_id: int) -> List[Dict[str, Any]]:
        """
        获取对话列表
        
        Args:
            session_db_id: 会话数据库主键 ID
        
        Returns:
            对话列表
        """
        with self._get_session() as session:
            items = session.query(TTSDialogueItem).filter(
                TTSDialogueItem.session_id == session_db_id
            ).order_by(TTSDialogueItem.index).all()
            
            return [
                {
                    "id": item.id,
                    "index": item.index,
                    "character": item.character,
                    "character_desc": item.character_desc or "",
                    "text": item.text,
                    "instruction": item.instruction or "",
                    "context": item.context or "",
                    "audio_path": item.audio_path,
                    "duration_ms": item.duration_ms,
                }
                for item in items
            ]
    
    def update_dialogue_item(
        self,
        item_id: int,
        **updates,
    ) -> bool:
        """
        更新单条对话
        
        Args:
            item_id: 对话条目 ID
            **updates: 要更新的字段
        
        Returns:
            是否更新成功
        """
        with self._get_session() as session:
            item = session.query(TTSDialogueItem).filter(
                TTSDialogueItem.id == item_id
            ).first()
            
            if not item:
                return False
            
            for key, value in updates.items():
                if hasattr(item, key):
                    setattr(item, key, value)
            
            item.updated_at = datetime.utcnow()
            return True
    
    def update_dialogue_audio(
        self,
        item_id: int,
        audio_path: str,
        duration_ms: Optional[int] = None,
    ) -> bool:
        """
        更新对话音频路径
        
        Args:
            item_id: 对话条目 ID
            audio_path: 音频文件路径
            duration_ms: 音频时长（毫秒）
        
        Returns:
            是否更新成功
        """
        with self._get_session() as session:
            item = session.query(TTSDialogueItem).filter(
                TTSDialogueItem.id == item_id
            ).first()
            
            if not item:
                return False
            
            item.audio_path = audio_path
            if duration_ms is not None:
                item.duration_ms = duration_ms
            item.updated_at = datetime.utcnow()
            
            return True

    def clear_dialogue_audio(self, session_db_id: int) -> bool:
        """
        清空会话下所有对话条目的音频信息
        """
        with self._get_session() as session:
            session.query(TTSDialogueItem).filter(
                TTSDialogueItem.session_id == session_db_id
            ).update(
                {
                    TTSDialogueItem.audio_path: None,
                    TTSDialogueItem.duration_ms: None,
                    TTSDialogueItem.updated_at: datetime.utcnow(),
                },
                synchronize_session=False,
            )
            return True
    
    # ========================================================================
    # 音色映射操作
    # ========================================================================
    
    def save_voice_mapping(
        self,
        session_db_id: int,
        voice_mapping: List[Dict[str, Any]],
        replace: bool = True,
    ) -> List[TTSVoiceMapping]:
        """
        保存音色映射
        
        Args:
            session_db_id: 会话数据库主键 ID
            voice_mapping: 音色映射列表
            replace: 是否替换现有数据
        
        Returns:
            保存的音色映射列表
        """
        with self._get_session() as session:
            if replace:
                # 删除现有映射
                session.query(TTSVoiceMapping).filter(
                    TTSVoiceMapping.session_id == session_db_id
                ).delete()
            
            # 创建新映射
            mappings = []
            for mapping_data in voice_mapping:
                mapping = TTSVoiceMapping(
                    session_id=session_db_id,
                    character=mapping_data.get("character", ""),
                    voice_id=mapping_data.get("voice_id", ""),
                    voice_name=mapping_data.get("voice_name", ""),
                    reason=mapping_data.get("reason", ""),
                    preview_audio=mapping_data.get("preview_audio", ""),
                    preview_text=mapping_data.get("preview_text", ""),
                )
                session.add(mapping)
                mappings.append(mapping)
            
            session.flush()
            
            logger.debug(f"[SAVE] 保存 {len(mappings)} 个音色映射到会话 {session_db_id}")
            
            for mapping in mappings:
                session.expunge(mapping)
            
            return mappings
    
    def save_voice_mapping_by_uuid(
        self,
        session_uuid: str,
        voice_mapping: List[Dict[str, Any]],
        replace: bool = True,
    ) -> Optional[List[TTSVoiceMapping]]:
        """根据 UUID 保存音色映射"""
        with self._get_session() as session:
            tts_session = session.query(TTSSession).filter(
                TTSSession.session_id == session_uuid
            ).first()
            
            if not tts_session:
                return None
            
            if replace:
                session.query(TTSVoiceMapping).filter(
                    TTSVoiceMapping.session_id == tts_session.id
                ).delete()
            
            mappings = []
            for mapping_data in voice_mapping:
                mapping = TTSVoiceMapping(
                    session_id=tts_session.id,
                    character=mapping_data.get("character", ""),
                    voice_id=mapping_data.get("voice_id", ""),
                    voice_name=mapping_data.get("voice_name", ""),
                    reason=mapping_data.get("reason", ""),
                    preview_audio=mapping_data.get("preview_audio", ""),
                    preview_text=mapping_data.get("preview_text", ""),
                )
                session.add(mapping)
                mappings.append(mapping)
            
            session.flush()
            
            logger.debug(f"[SAVE] 保存 {len(mappings)} 个音色映射到会话 {session_uuid}")
            return mappings
    
    def get_voice_mapping(self, session_db_id: int) -> List[Dict[str, Any]]:
        """
        获取音色映射
        
        Args:
            session_db_id: 会话数据库主键 ID
        
        Returns:
            音色映射列表
        """
        with self._get_session() as session:
            mappings = session.query(TTSVoiceMapping).filter(
                TTSVoiceMapping.session_id == session_db_id
            ).all()
            
            return [
                {
                    "id": m.id,
                    "character": m.character,
                    "voice_id": m.voice_id,
                    "voice_name": m.voice_name or "",
                    "reason": m.reason or "",
                    "preview_audio": m.preview_audio or "",
                    "preview_text": m.preview_text or "",
                }
                for m in mappings
            ]
    
    def update_voice(
        self,
        session_db_id: int,
        character: str,
        voice_id: str,
        voice_name: Optional[str] = None,
        preview_audio: Optional[str] = None,
    ) -> bool:
        """
        更新单个角色的音色
        
        Args:
            session_db_id: 会话数据库主键 ID
            character: 角色名称
            voice_id: 新的音色 ID
            voice_name: 音色名称
            preview_audio: 试听音频路径
        
        Returns:
            是否更新成功
        """
        with self._get_session() as session:
            mapping = session.query(TTSVoiceMapping).filter(
                TTSVoiceMapping.session_id == session_db_id,
                TTSVoiceMapping.character == character,
            ).first()
            
            if not mapping:
                return False
            
            mapping.voice_id = voice_id
            if voice_name is not None:
                mapping.voice_name = voice_name
            if preview_audio is not None:
                mapping.preview_audio = preview_audio
            mapping.updated_at = datetime.utcnow()
            
            return True
    
    # ========================================================================
    # 合成结果更新
    # ========================================================================
    
    def update_merged_audio(
        self,
        session_db_id: int,
        merged_audio_path: str,
        total_duration_ms: Optional[int] = None,
    ) -> bool:
        """
        更新合并音频路径
        
        Args:
            session_db_id: 会话数据库主键 ID
            merged_audio_path: 合并音频文件路径
            total_duration_ms: 总时长（毫秒）
        
        Returns:
            是否更新成功
        """
        with self._get_session() as session:
            tts_session = session.query(TTSSession).filter(
                TTSSession.id == session_db_id
            ).first()
            
            if not tts_session:
                return False
            
            tts_session.merged_audio_path = merged_audio_path
            if total_duration_ms is not None:
                tts_session.total_duration_ms = total_duration_ms
            tts_session.updated_at = datetime.utcnow()
            
            return True

    def clear_merged_audio(self, session_db_id: int) -> bool:
        """
        清空合并音频路径和总时长
        """
        with self._get_session() as session:
            tts_session = session.query(TTSSession).filter(
                TTSSession.id == session_db_id
            ).first()
            
            if not tts_session:
                return False
            
            tts_session.merged_audio_path = None
            tts_session.total_duration_ms = None
            tts_session.updated_at = datetime.utcnow()
            
            return True
    
    def update_merged_audio_by_uuid(
        self,
        session_uuid: str,
        merged_audio_path: str,
        total_duration_ms: Optional[int] = None,
    ) -> bool:
        """根据 UUID 更新合并音频路径"""
        with self._get_session() as session:
            tts_session = session.query(TTSSession).filter(
                TTSSession.session_id == session_uuid
            ).first()
            
            if not tts_session:
                return False
            
            tts_session.merged_audio_path = merged_audio_path
            if total_duration_ms is not None:
                tts_session.total_duration_ms = total_duration_ms
            tts_session.updated_at = datetime.utcnow()
            
            return True
    
    def update_user_input(
        self,
        session_uuid: str,
        user_input: str,
        input_type: Optional[str] = None,
    ) -> bool:
        """更新用户输入"""
        with self._get_session() as session:
            tts_session = session.query(TTSSession).filter(
                TTSSession.session_id == session_uuid
            ).first()
            
            if not tts_session:
                return False
            
            tts_session.user_input = user_input
            if input_type:
                tts_session.input_type = input_type
            tts_session.updated_at = datetime.utcnow()
            
            return True


__all__ = [
    "TTSSessionRepository",
]
