# -*- coding: utf-8 -*-
"""
🎤 TTS API 路由器

基于 FastAPI 的 TTS Agent API 端点，支持 SSE 流式交互
"""

import json
import asyncio
import logging
from typing import Dict, Any, Optional
from datetime import datetime

from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from sse_starlette.sse import EventSourceResponse

from .tts_api_models import (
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
    ErrorResponse,
    DialogueItemModel,
    VoiceMappingModel,
    SessionStatusEnum,
)
from .tts_db_models import (
    TTSSession,
    TTSDialogueItem,
    TTSVoiceMapping,
    SessionStatus,
    generate_session_id,
)

# 延迟导入 Agent 模块，避免循环依赖
def _get_controller():
    from agents.tts_agent import create_tts_pipeline
    return create_tts_pipeline


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tts", tags=["TTS Agent"])


# ============================================================================
# 会话存储（内存版本，生产环境应使用数据库）
# ============================================================================

_sessions: Dict[str, Any] = {}


def _get_session(session_id: str):
    """获取会话"""
    if session_id not in _sessions:
        raise HTTPException(status_code=404, detail=f"会话不存在: {session_id}")
    return _sessions[session_id]


# ============================================================================
# 会话管理 API
# ============================================================================

@router.post("/sessions", response_model=SessionResponse)
async def create_session(request: CreateSessionRequest):
    """
    创建 TTS 会话
    
    创建一个新的 TTS 会话，用于后续的对话分析、音色匹配和语音合成。
    """
    create_pipeline = _get_controller()
    pipeline = create_pipeline()
    
    _sessions[pipeline.session_id] = pipeline
    
    return SessionResponse(
        session_id=pipeline.session_id,
        status=SessionStatusEnum(pipeline.status.value),
        project_id=request.project_id,
        created_at=pipeline.created_at,
        updated_at=pipeline.updated_at,
    )


@router.get("/sessions/{session_id}", response_model=SessionResponse)
async def get_session(session_id: str):
    """获取会话信息"""
    pipeline = _get_session(session_id)
    
    return SessionResponse(
        session_id=pipeline.session_id,
        status=SessionStatusEnum(pipeline.status.value),
        user_input=pipeline.user_input,
        input_type=pipeline.input_type,
        dialogue_count=len(pipeline.dialogue_list),
        voice_mapping_count=len(pipeline.voice_mapping),
        audio_files_count=len(pipeline.audio_files),
        merged_audio=pipeline.merged_audio,
        error=pipeline.error,
        created_at=pipeline.created_at,
        updated_at=pipeline.updated_at,
    )


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    """删除/取消会话"""
    if session_id in _sessions:
        del _sessions[session_id]
    return {"success": True, "message": f"会话 {session_id} 已删除"}


# ============================================================================
# SSE 事件流
# ============================================================================

@router.get("/sessions/{session_id}/stream")
async def session_stream(session_id: str):
    """
    SSE 事件流
    
    连接到会话的事件流，实时接收分析、匹配、合成进度通知。
    """
    pipeline = _get_session(session_id)
    
    async def event_generator():
        # 发送初始状态
        yield {
            "event": "tts:session:connected",
            "data": json.dumps({
                "session_id": session_id,
                "status": pipeline.status.value,
            }),
        }
        
        # 保持连接，等待事件
        last_status = pipeline.status
        while True:
            await asyncio.sleep(0.5)
            
            # 检查状态变化
            if pipeline.status != last_status:
                yield {
                    "event": f"tts:status:changed",
                    "data": json.dumps({
                        "session_id": session_id,
                        "old_status": last_status.value,
                        "new_status": pipeline.status.value,
                    }),
                }
                last_status = pipeline.status
            
            # 如果会话完成或出错，结束流
            if pipeline.status in [SessionStatus.COMPLETED, SessionStatus.ERROR]:
                yield {
                    "event": "tts:session:ended",
                    "data": json.dumps({
                        "session_id": session_id,
                        "status": pipeline.status.value,
                    }),
                }
                break
    
    return EventSourceResponse(event_generator())


# ============================================================================
# 阶段一：对话分析 API
# ============================================================================

@router.post("/sessions/{session_id}/analyze", response_model=DialogueListResponse)
async def stage1_analyze(session_id: str, request: AnalyzeRequest):
    """
    阶段一：分析输入
    
    分析用户输入的文本，自动识别输入类型（主题/长文/对话），
    生成标准化的对话列表和语音指令。
    """
    pipeline = _get_session(session_id)
    
    result = await pipeline.stage1_analyze(request.user_input)
    
    if result.get("success"):
        return DialogueListResponse(
            success=True,
            session_id=session_id,
            input_type=result.get("input_type"),
            dialogue_list=[
                DialogueItemModel(**item) for item in result.get("dialogue_list", [])
            ],
        )
    else:
        raise HTTPException(status_code=400, detail=result.get("error", "分析失败"))


@router.post("/sessions/{session_id}/dialogue/refine", response_model=DialogueListResponse)
async def stage1_refine(session_id: str, request: RefineDialogueRequest):
    """
    阶段一：对话式修改
    
    根据用户的自然语言指令修改对话列表。支持指定目标索引或由 AI 智能识别。
    """
    pipeline = _get_session(session_id)
    
    result = await pipeline.stage1_refine(
        instruction=request.instruction,
        target_indices=request.target_indices,
    )
    
    if result.get("success"):
        return DialogueListResponse(
            success=True,
            session_id=session_id,
            dialogue_list=[
                DialogueItemModel(**item) for item in result.get("dialogue_list", [])
            ],
        )
    else:
        raise HTTPException(status_code=400, detail=result.get("error", "修改失败"))


@router.put("/sessions/{session_id}/dialogue", response_model=DialogueListResponse)
async def stage1_update(session_id: str, request: UpdateDialogueRequest):
    """
    阶段一：手动更新对话列表
    
    直接替换当前的对话列表。
    """
    pipeline = _get_session(session_id)
    
    dialogue_list = [item.model_dump() for item in request.dialogue_list]
    result = pipeline.stage1_update(dialogue_list)
    
    return DialogueListResponse(
        success=True,
        session_id=session_id,
        dialogue_list=request.dialogue_list,
    )


@router.post("/sessions/{session_id}/dialogue/confirm")
async def stage1_confirm(session_id: str):
    """
    阶段一：确认对话列表
    
    确认当前的对话列表，进入音色匹配阶段。
    """
    pipeline = _get_session(session_id)
    
    if not pipeline.dialogue_list:
        raise HTTPException(status_code=400, detail="对话列表为空")
    
    return {
        "success": True,
        "session_id": session_id,
        "message": "对话列表已确认，可以进行音色匹配",
        "dialogue_count": len(pipeline.dialogue_list),
    }


# ============================================================================
# 阶段二：音色匹配 API
# ============================================================================

@router.post("/sessions/{session_id}/match", response_model=VoiceMappingResponse)
async def stage2_match(session_id: str):
    """
    阶段二：匹配音色
    
    为每个角色匹配最佳音色，并生成试听音频。
    """
    pipeline = _get_session(session_id)
    
    result = await pipeline.stage2_match()
    
    if result.get("success"):
        return VoiceMappingResponse(
            success=True,
            session_id=session_id,
            voice_mapping=[
                VoiceMappingModel(**item) for item in result.get("voice_mapping", [])
            ],
        )
    else:
        raise HTTPException(status_code=400, detail=result.get("error", "匹配失败"))


@router.post("/sessions/{session_id}/voice/rematch", response_model=VoiceMappingResponse)
async def stage2_rematch(session_id: str, request: RematchVoiceRequest):
    """
    阶段二：对话式重新匹配
    
    根据用户的自然语言指令重新匹配音色。
    """
    pipeline = _get_session(session_id)
    
    result = await pipeline.stage2_rematch(
        instruction=request.instruction,
        target_characters=request.target_characters,
    )
    
    if result.get("success"):
        return VoiceMappingResponse(
            success=True,
            session_id=session_id,
            voice_mapping=[
                VoiceMappingModel(**item) for item in result.get("voice_mapping", [])
            ],
        )
    else:
        raise HTTPException(status_code=400, detail=result.get("error", "重新匹配失败"))


@router.put("/sessions/{session_id}/voice/{character}", response_model=VoiceMappingResponse)
async def stage2_change_voice(
    session_id: str,
    character: str,
    request: ChangeVoiceRequest,
):
    """
    阶段二：手动更换音色
    
    为指定角色更换音色。
    """
    pipeline = _get_session(session_id)
    
    result = pipeline.stage2_change_voice(
        character=character,
        voice_id=request.voice_id,
        voice_name=request.voice_name or "",
    )
    
    return VoiceMappingResponse(
        success=True,
        session_id=session_id,
        voice_mapping=[
            VoiceMappingModel(**item) for item in result.get("voice_mapping", [])
        ],
    )


@router.post("/sessions/{session_id}/voice/confirm")
async def stage2_confirm(session_id: str):
    """
    阶段二：确认音色选择
    
    确认当前的音色映射，进入批量合成阶段。
    """
    pipeline = _get_session(session_id)
    
    if not pipeline.voice_mapping:
        raise HTTPException(status_code=400, detail="音色映射为空")
    
    return {
        "success": True,
        "session_id": session_id,
        "message": "音色选择已确认，可以进行批量合成",
        "voice_mapping_count": len(pipeline.voice_mapping),
    }


# ============================================================================
# 阶段三：批量合成 API
# ============================================================================

@router.post("/sessions/{session_id}/synthesize", response_model=SynthesisResultResponse)
async def stage3_synthesize(session_id: str):
    """
    阶段三：批量合成
    
    根据对话列表和音色映射，批量合成所有语音并合并。
    """
    pipeline = _get_session(session_id)
    
    result = await pipeline.stage3_synthesize()
    
    if result.get("success"):
        return SynthesisResultResponse(
            success=True,
            session_id=session_id,
            audio_files=result.get("audio_files", []),
            merged_audio=result.get("merged_audio"),
            output_dir=result.get("output_dir"),
        )
    else:
        raise HTTPException(status_code=400, detail=result.get("error", "合成失败"))


# ============================================================================
# 音色查询 API
# ============================================================================

@router.get("/voices")
async def get_voices(
    gender: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = 20,
):
    """
    获取可用音色列表
    
    查询豆包 TTS 可用的音色，支持按性别和类别过滤。
    """
    from agents.tts_agent import get_voice_list
    
    result = get_voice_list.invoke({
        "gender": gender,
        "category": category,
        "limit": limit,
    })
    
    return result
