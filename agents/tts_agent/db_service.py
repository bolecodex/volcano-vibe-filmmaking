# -*- coding: utf-8 -*-
"""
🎯 TTS Session Service - 业务逻辑服务

提供高级业务操作接口，封装 Repository 的底层操作。
"""

import os
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

from .session_repository import TTSSessionRepository

# 导入状态枚举 - 使用完整包路径
from backend.doubao_tts_v2.tts_db_models import SessionStatus

logger = logging.getLogger(__name__)


class TTSSessionService:
    """
    TTS 会话业务服务
    
    提供高级业务操作接口，包括：
    - 会话生命周期管理
    - 阶段数据保存
    - 状态管理
    - 会话查询
    
    Usage:
        service = TTSSessionService()
        
        # 创建会话
        result = service.create_session(user_input="职场面试")
        session_uuid = result["session_id"]
        
        # 保存阶段一结果
        service.save_stage1_result(session_uuid, "topic", dialogue_list)
        
        # 加载完整会话
        data = service.load_session(session_uuid)
    """
    
    def __init__(self, repository: Optional[TTSSessionRepository] = None):
        """
        初始化服务
        
        Args:
            repository: 仓库实例（可选），不传则创建新实例
        """
        self.repo = repository or TTSSessionRepository()
    
    # ========================================================================
    # 会话生命周期
    # ========================================================================
    
    def create_session(
        self,
        user_input: Optional[str] = None,
        project_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        创建新会话
        
        Args:
            user_input: 用户输入文本
            project_id: 关联的项目 ID
        
        Returns:
            {
                "session_id": "uuid",
                "db_id": 123,
                "status": "created",
                "created_at": "..."
            }
        """
        tts_session = self.repo.create(
            user_input=user_input,
            project_id=project_id,
        )
        
        return {
            "session_id": tts_session.session_id,
            "db_id": tts_session.id,
            "status": tts_session.status,
            "created_at": tts_session.created_at.isoformat() if tts_session.created_at else None,
        }
    
    def load_session(self, session_uuid: str) -> Optional[Dict[str, Any]]:
        """
        加载完整会话数据
        
        Args:
            session_uuid: 会话 UUID
        
        Returns:
            完整会话数据字典，包含：
            - session_id, db_id, status
            - user_input, input_type
            - dialogue_list
            - voice_mapping
            - audio_files, merged_audio
            - 等
        """
        data = self.repo.get_full_session(session_uuid)
        
        if data:
            # 添加 db_id 别名
            data["db_id"] = data["id"]
        
        return data
    
    def delete_session(self, session_uuid: str) -> bool:
        """
        删除会话
        
        Args:
            session_uuid: 会话 UUID
        
        Returns:
            是否删除成功
        """
        return self.repo.delete_by_uuid(session_uuid)
    
    def clone_session(self, session_uuid: str) -> Optional[Dict[str, Any]]:
        """
        克隆会话
        
        复制对话列表和音色映射，状态重置为 dialogue_ready。
        
        Args:
            session_uuid: 原会话 UUID
        
        Returns:
            新会话信息
        """
        # 加载原会话
        original = self.repo.get_full_session(session_uuid)
        if not original:
            return None
        
        # 创建新会话
        new_session = self.repo.create(
            user_input=original.get("user_input"),
            project_id=original.get("project_id"),
        )
        
        # 复制对话列表
        dialogue_list = original.get("dialogue_list", [])
        if dialogue_list:
            # 清除音频路径
            for item in dialogue_list:
                item.pop("id", None)
                item.pop("audio_path", None)
                item.pop("duration_ms", None)
            
            self.repo.save_dialogue_list(new_session.id, dialogue_list)
        
        # 复制音色映射
        voice_mapping = original.get("voice_mapping", [])
        if voice_mapping:
            # 清除试听音频
            for mapping in voice_mapping:
                mapping.pop("id", None)
                mapping.pop("preview_audio", None)
            
            self.repo.save_voice_mapping(new_session.id, voice_mapping)
        
        # 更新状态
        new_status = SessionStatus.DIALOGUE_READY.value
        if voice_mapping:
            new_status = SessionStatus.VOICE_READY.value
        
        self.repo.update_status(new_session.id, new_status)
        
        logger.info(f"[QUEUE] 克隆会话: {session_uuid} -> {new_session.session_id}")
        
        return {
            "session_id": new_session.session_id,
            "db_id": new_session.id,
            "status": new_status,
            "cloned_from": session_uuid,
        }
    
    # ========================================================================
    # 阶段数据保存
    # ========================================================================
    
    def save_stage1_result(
        self,
        session_uuid: str,
        input_type: str,
        dialogue_list: List[Dict[str, Any]],
    ) -> bool:
        """
        保存阶段一结果（对话分析）
        
        - 更新 user_input（如果传入）和 input_type
        - 替换 dialogue_list
        - 更新状态为 dialogue_ready
        
        Args:
            session_uuid: 会话 UUID
            input_type: 输入类型
            dialogue_list: 对话列表
        
        Returns:
            是否保存成功
        """
        # 获取会话基本信息
        tts_session = self.repo.get_by_uuid(session_uuid)
        if not tts_session:
            logger.error(f"会话不存在: {session_uuid}")
            return False

        # 清理旧的合成结果，避免音频与对话错配
        self.clear_stage3_result(session_uuid)
        
        # 保存对话列表（去除旧音频字段）
        cleaned_list = []
        for item in dialogue_list:
            if not isinstance(item, dict):
                continue
            cleaned = dict(item)
            cleaned.pop("audio_path", None)
            cleaned.pop("duration_ms", None)
            cleaned_list.append(cleaned)
        self.repo.save_dialogue_list(tts_session.id, cleaned_list)
        
        # 更新状态和 input_type
        from backend.doubao_tts_v2.tts_db_models import TTSSession
        from backend.models.project_db import get_project_database
        
        db = get_project_database()
        session = db.get_session()
        try:
            db_session = session.query(TTSSession).filter(
                TTSSession.session_id == session_uuid
            ).first()
            
            if db_session:
                db_session.input_type = input_type
                db_session.status = SessionStatus.DIALOGUE_READY.value
                db_session.updated_at = datetime.utcnow()
            
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"保存阶段一结果失败: {e}")
            return False
        finally:
            session.close()
        
        logger.info(f"[OK] 保存阶段一结果: {session_uuid}, {len(dialogue_list)} 条对话")
        return True
    
    def save_stage2_result(
        self,
        session_uuid: str,
        voice_mapping: List[Dict[str, Any]],
    ) -> bool:
        """
        保存阶段二结果（音色匹配）
        
        - 替换 voice_mapping
        - 更新状态为 voice_ready
        
        Args:
            session_uuid: 会话 UUID
            voice_mapping: 音色映射列表
        
        Returns:
            是否保存成功
        """
        tts_session = self.repo.get_by_uuid(session_uuid)
        if not tts_session:
            logger.error(f"会话不存在: {session_uuid}")
            return False

        # 音色变化后，清理旧的合成结果
        self.clear_stage3_result(session_uuid)
        
        # 保存音色映射
        self.repo.save_voice_mapping(tts_session.id, voice_mapping)
        
        # 更新状态
        self.repo.update_status(tts_session.id, SessionStatus.VOICE_READY.value)
        
        logger.info(f"[OK] 保存阶段二结果: {session_uuid}, {len(voice_mapping)} 个映射")
        return True

    def clear_stage3_result(self, session_uuid: str) -> bool:
        """
        清理阶段三合成结果（音频路径/合并音频）
        """
        tts_session = self.repo.get_by_uuid(session_uuid)
        if not tts_session:
            logger.error(f"会话不存在: {session_uuid}")
            return False

        self.repo.clear_dialogue_audio(tts_session.id)
        self.repo.clear_merged_audio(tts_session.id)
        return True
    
    def save_stage3_result(
        self,
        session_uuid: str,
        audio_files: List[str],
        merged_audio: Optional[str] = None,
        total_duration_ms: Optional[int] = None,
        audio_durations: Optional[List[int]] = None,
        audio_results: Optional[List[Dict[str, Any]]] = None,
    ) -> bool:
        """
        保存阶段三结果（批量合成）
        
        - 更新各对话条目的 audio_path 和 duration_ms
        - 更新 merged_audio_path
        - 更新状态为 completed
        
        Args:
            session_uuid: 会话 UUID
            audio_files: 音频文件路径列表（仅用于兼容，优先使用 audio_results）
            merged_audio: 合并音频路径
            total_duration_ms: 总时长
            audio_durations: 每个分句的时长列表（毫秒），已弃用，使用 audio_results
            audio_results: 包含原始索引的合成结果列表，每项包含:
                - index: 对话列表中的原始索引（0-based）
                - audio_path: 音频文件路径
                - duration_ms: 时长（毫秒）
        
        Returns:
            是否保存成功
        """
        tts_session = self.repo.get_by_uuid(session_uuid)
        if not tts_session:
            logger.error(f"会话不存在: {session_uuid}")
            return False
        
        # 获取对话列表
        dialogue_list = self.repo.get_dialogue_list(tts_session.id)
        
        if audio_results:
            # 🆕 新方式：使用包含原始索引的结果列表
            for result in audio_results:
                result_index = result.get("index")
                audio_path = result.get("audio_path")
                duration_ms = result.get("duration_ms")
                
                if result_index is not None and result_index < len(dialogue_list):
                    item_id = dialogue_list[result_index].get("id")
                    if item_id:
                        self.repo.update_dialogue_audio(item_id, audio_path, duration_ms)
                        logger.debug(f"更新对话 {result_index} 音频: {audio_path}")
        else:
            # 旧方式（兼容）：按顺序匹配（不安全，仅用于兼容旧调用）
            for i, audio_path in enumerate(audio_files):
                if i < len(dialogue_list):
                    item_id = dialogue_list[i].get("id")
                    if item_id:
                        duration_ms = None
                        if audio_durations and i < len(audio_durations):
                            duration_ms = audio_durations[i]
                        self.repo.update_dialogue_audio(item_id, audio_path, duration_ms)
        
        # 更新合并音频
        if merged_audio:
            self.repo.update_merged_audio(
                tts_session.id,
                merged_audio,
                total_duration_ms,
            )
        
        # 更新状态
        self.repo.update_status(tts_session.id, SessionStatus.COMPLETED.value)
        
        logger.info(f"[OK] 保存阶段三结果: {session_uuid}, {len(audio_files)} 个音频")
        return True
    
    # ========================================================================
    # 状态管理
    # ========================================================================
    
    def update_status(
        self,
        session_uuid: str,
        status: str,
    ) -> bool:
        """
        更新会话状态
        
        Args:
            session_uuid: 会话 UUID
            status: 新状态
        
        Returns:
            是否更新成功
        """
        return self.repo.update_status_by_uuid(session_uuid, status)
    
    def mark_error(
        self,
        session_uuid: str,
        stage: str,
        error_message: str,
    ) -> bool:
        """
        标记错误
        
        Args:
            session_uuid: 会话 UUID
            stage: 错误发生的阶段
            error_message: 错误信息
        
        Returns:
            是否更新成功
        """
        return self.repo.update_status_by_uuid(
            session_uuid,
            SessionStatus.ERROR.value,
            error=error_message,
            error_stage=stage,
        )
    
    def get_session_status(self, session_uuid: str) -> Optional[str]:
        """
        获取会话状态
        
        Args:
            session_uuid: 会话 UUID
        
        Returns:
            状态字符串
        """
        tts_session = self.repo.get_by_uuid(session_uuid)
        return tts_session.status if tts_session else None
    
    # ========================================================================
    # 查询
    # ========================================================================
    
    def list_sessions(
        self,
        project_id: Optional[int] = None,
        status: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """
        列出会话
        
        Args:
            project_id: 按项目过滤
            status: 按状态过滤
            limit: 返回数量限制
        
        Returns:
            会话列表（摘要信息）
        """
        return self.repo.list_all(
            project_id=project_id,
            status=status,
            limit=limit,
        )
    
    def session_exists(self, session_uuid: str) -> bool:
        """
        检查会话是否存在
        
        Args:
            session_uuid: 会话 UUID
        
        Returns:
            是否存在
        """
        return self.repo.get_by_uuid(session_uuid) is not None


__all__ = [
    "TTSSessionService",
]
