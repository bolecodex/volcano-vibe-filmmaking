# -*- coding: utf-8 -*-
"""
🎤 TTS API 路由器

基于 FastAPI 的 TTS Agent API 端点，支持 SSE 流式交互
"""

import json
import asyncio
import queue
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, HTTPException, BackgroundTasks, Query
from fastapi.responses import StreamingResponse, FileResponse
from sse_starlette.sse import EventSourceResponse
from pydantic import BaseModel, Field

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
# 延迟导入 Agent 模块和数据库模型，避免循环依赖和热重载时的重复注册问题
def _get_db_models():
    from backend.doubao_tts_v2.tts_db_models import (
        TTSSession,
        TTSDialogueItem,
        TTSVoiceMapping,
        SessionStatus,
        generate_session_id,
    )
    return TTSSession, TTSDialogueItem, TTSVoiceMapping, SessionStatus, generate_session_id


def _get_controller():
    from agents.tts_agent import create_tts_pipeline
    return create_tts_pipeline


def _get_service():
    from agents.tts_agent import TTSSessionService
    return TTSSessionService()


logger = logging.getLogger(__name__)

# 专用线程池：运行 LLM/Agent 的同步逻辑，避免阻塞 FastAPI 事件循环
_tts_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="tts_agent_")

# 特殊标记：表示流结束
_STREAM_END = object()

router = APIRouter(tags=["TTS Agent"])


# ============================================================================
# 会话列表响应模型
# ============================================================================

class SessionSummary(BaseModel):
    """会话摘要"""
    session_id: str
    status: str
    user_input: Optional[str] = None
    input_type: Optional[str] = None
    dialogue_count: int = 0
    voice_mapping_count: int = 0
    has_merged_audio: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class SessionListResponse(BaseModel):
    """会话列表响应"""
    success: bool
    sessions: List[SessionSummary]
    total: int
    page: int
    page_size: int
    has_more: bool


class VoiceInfo(BaseModel):
    """音色信息"""
    voice_id: str
    name: str
    gender: str
    description: str = ""
    tags: List[str] = []
    category: str = ""


class VoiceCategoryInfo(BaseModel):
    """音色分类信息"""
    category: str
    name: str
    count: int
    voices: List[VoiceInfo] = []


# ============================================================================
# 会话存储（内存版本，生产环境应使用数据库）
# ============================================================================

_sessions: Dict[str, Any] = {}
_event_queues: Dict[str, asyncio.Queue] = {}


def _get_event_queue(session_id: str) -> asyncio.Queue:
    """获取会话事件队列"""
    if session_id not in _event_queues:
        _event_queues[session_id] = asyncio.Queue()
    return _event_queues[session_id]


def _publish_event_nowait(session_id: str, event: str, data: Dict[str, Any]):
    """同步发布事件到队列（不阻塞）"""
    try:
        queue = _get_event_queue(session_id)
        queue.put_nowait({
            "event": event,
            "data": json.dumps(data, ensure_ascii=False),
        })
        logger.info(f"📤 SSE 事件已发布: {event}, queue_size={queue.qsize()}")
    except Exception:
        logger.exception("发布 SSE 事件失败: %s", event)


def _get_session(session_id: str):
    """
    获取会话
    
    优先从内存获取，如果不存在则尝试从数据库恢复。
    这样刷新页面后可以继续使用之前的会话。
    """
    if session_id in _sessions:
        return _sessions[session_id]
    
    # 尝试从数据库恢复会话
    service = _get_service()
    if service.session_exists(session_id):
        # 使用工厂函数恢复会话，它会自动从数据库加载
        create_pipeline = _get_controller()
        pipeline = create_pipeline(session_id=session_id)
        
        # 验证确实是同一个会话（session_id 匹配）
        if pipeline.session_id == session_id:
            _sessions[session_id] = pipeline
            logger.info(f"📂 从数据库恢复会话: {session_id}")
            return pipeline
    
    raise HTTPException(status_code=404, detail=f"会话不存在: {session_id}")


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


@router.get("/sessions", response_model=SessionListResponse)
async def list_sessions(
    project_id: Optional[int] = Query(None, description="关联项目ID"),
    status: Optional[str] = Query(None, description="状态筛选"),
    search: Optional[str] = Query(None, description="关键词搜索"),
    sort_by: str = Query("created_at", description="排序字段"),
    sort_order: str = Query("desc", description="排序方向: asc/desc"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
):
    """
    获取会话列表
    
    支持分页、筛选和搜索。
    """
    service = _get_service()
    
    # 获取所有会话
    all_sessions = service.list_sessions(
        project_id=project_id,
        status=status,
        limit=1000,  # 获取更多用于筛选
    )
    
    # 搜索过滤
    if search:
        search_lower = search.lower()
        all_sessions = [
            s for s in all_sessions
            if (s.get("user_input") and search_lower in s.get("user_input", "").lower())
            or (s.get("session_id") and search_lower in s.get("session_id", "").lower())
        ]
    
    # 排序
    reverse = sort_order == "desc"
    if sort_by == "created_at":
        all_sessions.sort(key=lambda x: x.get("created_at", ""), reverse=reverse)
    elif sort_by == "updated_at":
        all_sessions.sort(key=lambda x: x.get("updated_at", ""), reverse=reverse)
    elif sort_by == "status":
        all_sessions.sort(key=lambda x: x.get("status", ""), reverse=reverse)
    
    # 分页
    total = len(all_sessions)
    start = (page - 1) * page_size
    end = start + page_size
    paginated = all_sessions[start:end]
    
    # 转换为响应格式
    sessions = []
    for s in paginated:
        sessions.append(SessionSummary(
            session_id=s.get("session_id", ""),
            status=s.get("status", "created"),
            user_input=s.get("user_input"),
            input_type=s.get("input_type"),
            dialogue_count=s.get("dialogue_count", 0),
            voice_mapping_count=s.get("voice_mapping_count", 0),
            has_merged_audio=bool(s.get("merged_audio_path")),
            created_at=datetime.fromisoformat(s["created_at"]) if s.get("created_at") else None,
            updated_at=datetime.fromisoformat(s["updated_at"]) if s.get("updated_at") else None,
        ))
    
    return SessionListResponse(
        success=True,
        sessions=sessions,
        total=total,
        page=page,
        page_size=page_size,
        has_more=end < total,
    )


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    """删除/取消会话"""
    # 从内存中删除
    if session_id in _sessions:
        del _sessions[session_id]
    
    # 从数据库中删除
    service = _get_service()
    service.delete_session(session_id)
    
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
    _, _, _, SessionStatus, _ = _get_db_models()
    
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
            try:
                queued_event = await asyncio.wait_for(
                    _get_event_queue(session_id).get(),
                    timeout=0.5,
                )
                if queued_event:
                    yield queued_event
            except asyncio.TimeoutError:
                pass
            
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
# 阶段一：对话分析 API (流式)
# ============================================================================

@router.post("/sessions/{session_id}/analyze")
async def stage1_analyze(session_id: str, request: AnalyzeRequest):
    """
    阶段一：分析输入（SSE 流式响应）
    
    分析用户输入的文本，自动识别输入类型（主题/长文/对话），
    生成标准化的对话列表和语音指令。
    
    返回 SSE 事件流：
    - tts:analyze:start: 开始分析
    - tts:analyze:chunk: 流式内容片段
    - tts:analyze:complete: 分析完成，包含完整结果
    - tts:error: 分析失败
    """
    pipeline = _get_session(session_id)
    user_input = request.user_input
    
    async def analyze_stream_generator():
        # 使用线程安全的 queue.Queue 收集 chunk（供同步线程和异步生成器通信）
        event_queue: queue.Queue = queue.Queue()
        loop = asyncio.get_running_loop()
        
        # 发送开始事件
        yield {
            "event": "tts:analyze:start",
            "data": json.dumps({
                "session_id": session_id,
                "message": "开始分析对话",
            }, ensure_ascii=False),
        }
        
        def handle_chunk(chunk: str):
            """同步回调，在线程中调用"""
            if chunk:
                logger.debug(f"📝 收到 chunk: {repr(chunk[:50] if len(chunk) > 50 else chunk)}")
                event_queue.put({"type": "chunk", "data": chunk})
        
        def _run_analyze_in_thread():
            """在线程池中运行同步的 LLM 分析"""
            try:
                # 使用同步版本的 analyze 方法，带 chunk 回调
                # 由于 stage1_analyze 内部调用了 analyze_stream，
                # 而 analyze_stream 实际是同步迭代的（虽然标记为 async），
                # 我们直接在线程中运行整个分析流程
                import asyncio as _asyncio
                
                # 创建新的事件循环运行 async 代码
                new_loop = _asyncio.new_event_loop()
                _asyncio.set_event_loop(new_loop)
                try:
                    result = new_loop.run_until_complete(
                        pipeline.stage1_analyze(user_input, on_chunk=handle_chunk)
                    )
                    event_queue.put({"type": "result", "data": result})
                finally:
                    new_loop.close()
            except Exception as e:
                logger.exception("分析任务执行失败")
                event_queue.put({"type": "error", "data": str(e)})
            finally:
                event_queue.put(_STREAM_END)
        
        # 在线程池中启动分析任务，不阻塞事件循环
        analyze_future = loop.run_in_executor(_tts_executor, _run_analyze_in_thread)
        
        result_holder: Dict[str, Any] = {}
        
        try:
            # 从队列中读取事件并 yield
            while True:
                try:
                    event = event_queue.get_nowait()
                except queue.Empty:
                    # 队列空，让出控制权
                    await asyncio.sleep(0.02)
                    continue
                
                if event is _STREAM_END:
                    break
                
                event_type = event.get("type")
                
                if event_type == "chunk":
                    yield {
                        "event": "tts:analyze:chunk",
                        "data": json.dumps({
                            "session_id": session_id,
                            "chunk": event.get("data", ""),
                        }, ensure_ascii=False),
                    }
                elif event_type == "result":
                    result_holder["result"] = event.get("data", {})
                elif event_type == "error":
                    result_holder["error"] = event.get("data", "未知错误")
            
            # 等待线程完成（应该已经完成了）
            await analyze_future
            
        except asyncio.CancelledError:
            # 客户端断开连接
            analyze_future.cancel()
            return
        
        # 发送最终结果
        if "error" in result_holder:
            yield {
                "event": "tts:error",
                "data": json.dumps({
                    "session_id": session_id,
                    "error": result_holder["error"],
                }, ensure_ascii=False),
            }
        else:
            result = result_holder.get("result", {})
            if result.get("success"):
                # 同时推送到全局事件队列（供其他 SSE 连接使用）
                _publish_event_nowait(session_id, "tts:analyze:complete", {
                    "session_id": session_id,
                    "dialogue_count": len(result.get("dialogue_list", [])),
                    "input_type": result.get("input_type"),
                })
                
                yield {
                    "event": "tts:analyze:complete",
                    "data": json.dumps({
                        "success": True,
                        "session_id": session_id,
                        "input_type": result.get("input_type"),
                        "dialogue_list": result.get("dialogue_list", []),
                    }, ensure_ascii=False),
                }
            else:
                _publish_event_nowait(session_id, "tts:error", {
                    "session_id": session_id,
                    "error": result.get("error", "分析失败"),
                })
                yield {
                    "event": "tts:error",
                    "data": json.dumps({
                        "session_id": session_id,
                        "error": result.get("error", "分析失败"),
                    }, ensure_ascii=False),
                }
    
    return EventSourceResponse(analyze_stream_generator())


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

@router.post("/sessions/{session_id}/match")
async def stage2_match(session_id: str):
    """
    阶段二：匹配音色（SSE 流式响应）
    
    为每个角色匹配最佳音色。
    
    返回 SSE 事件流：
    - tts:match:start: 开始匹配
    - tts:match:chunk: 流式内容片段
    - tts:match:complete: 匹配完成，包含完整结果
    - tts:error: 匹配失败
    """
    pipeline = _get_session(session_id)
    
    async def match_stream_generator():
        # 使用线程安全的 queue.Queue 收集 chunk
        event_queue: queue.Queue = queue.Queue()
        loop = asyncio.get_running_loop()
        
        # 发送开始事件
        yield {
            "event": "tts:match:start",
            "data": json.dumps({
                "session_id": session_id,
                "message": "开始匹配音色",
            }, ensure_ascii=False),
        }
        
        def handle_chunk(chunk: str):
            """同步回调，在线程中调用"""
            if chunk:
                event_queue.put({"type": "chunk", "data": chunk})
        
        def _run_match_in_thread():
            """在线程池中运行同步的 LLM 匹配"""
            try:
                import asyncio as _asyncio
                
                new_loop = _asyncio.new_event_loop()
                _asyncio.set_event_loop(new_loop)
                try:
                    result = new_loop.run_until_complete(
                        pipeline.stage2_match(on_chunk=handle_chunk)
                    )
                    event_queue.put({"type": "result", "data": result})
                finally:
                    new_loop.close()
            except Exception as e:
                logger.exception("匹配任务执行失败")
                event_queue.put({"type": "error", "data": str(e)})
            finally:
                event_queue.put(_STREAM_END)
        
        # 在线程池中启动匹配任务
        match_future = loop.run_in_executor(_tts_executor, _run_match_in_thread)
        
        result_holder: Dict[str, Any] = {}
        
        try:
            while True:
                try:
                    event = event_queue.get_nowait()
                except queue.Empty:
                    await asyncio.sleep(0.02)
                    continue
                
                if event is _STREAM_END:
                    break
                
                event_type = event.get("type")
                
                if event_type == "chunk":
                    yield {
                        "event": "tts:match:chunk",
                        "data": json.dumps({
                            "session_id": session_id,
                            "chunk": event.get("data", ""),
                        }, ensure_ascii=False),
                    }
                elif event_type == "result":
                    result_holder["result"] = event.get("data", {})
                elif event_type == "error":
                    result_holder["error"] = event.get("data", "未知错误")
            
            await match_future
            
        except asyncio.CancelledError:
            match_future.cancel()
            return
        
        # 发送最终结果
        if "error" in result_holder:
            yield {
                "event": "tts:error",
                "data": json.dumps({
                    "session_id": session_id,
                    "error": result_holder["error"],
                }, ensure_ascii=False),
            }
        else:
            result = result_holder.get("result", {})
            if result.get("success"):
                _publish_event_nowait(session_id, "tts:match:complete", {
                    "session_id": session_id,
                    "count": len(result.get("voice_mapping", [])),
                })
                
                yield {
                    "event": "tts:match:complete",
                    "data": json.dumps({
                        "success": True,
                        "session_id": session_id,
                        "voice_mapping": result.get("voice_mapping", []),
                    }, ensure_ascii=False),
                }
            else:
                _publish_event_nowait(session_id, "tts:error", {
                    "session_id": session_id,
                    "error": result.get("error", "匹配失败"),
                })
                yield {
                    "event": "tts:error",
                    "data": json.dumps({
                        "session_id": session_id,
                        "error": result.get("error", "匹配失败"),
                    }, ensure_ascii=False),
                }
    
    return EventSourceResponse(match_stream_generator())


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
    
    _publish_event_nowait(session_id, "tts:synth:start", {
        "session_id": session_id,
        "message": "开始批量合成",
    })
    result = await pipeline.stage3_synthesize()
    
    if result.get("success"):
        _publish_event_nowait(session_id, "tts:synth:complete", {
            "session_id": session_id,
            "total": result.get("total", len(result.get("audio_files", []))),
            "succeeded": result.get("succeeded", len(result.get("audio_files", []))),
            "failed": result.get("failed", 0),
        })
        return SynthesisResultResponse(
            success=True,
            session_id=session_id,
            audio_files=result.get("audio_files", []),
            merged_audio=result.get("merged_audio"),
            output_dir=result.get("output_dir"),
        )
    else:
        _publish_event_nowait(session_id, "tts:error", {
            "session_id": session_id,
            "error": result.get("error", "合成失败"),
        })
        raise HTTPException(status_code=400, detail=result.get("error", "合成失败"))


# ============================================================================
# 音色查询 API
# ============================================================================

@router.get("/voices")
async def get_voices(
    gender: Optional[str] = Query(None, description="性别筛选: male/female"),
    category: Optional[str] = Query(None, description="分类筛选"),
    search: Optional[str] = Query(None, description="搜索关键词"),
    limit: int = Query(50, ge=1, le=200, description="返回数量限制"),
):
    """
    获取可用音色列表
    
    查询豆包 TTS 可用的音色，支持按性别、类别过滤和搜索。
    """
    from agents.tts_agent import (
        ALL_VOICES,
        get_voices_by_gender,
        get_voices_by_category,
    )
    
    # 获取音色列表
    if gender:
        voices = get_voices_by_gender(gender)
    elif category:
        voices = get_voices_by_category(category)
    else:
        voices = ALL_VOICES.copy()
    
    # 搜索过滤
    if search:
        search_lower = search.lower()
        voices = [
            v for v in voices
            if search_lower in v.get("name", "").lower()
            or search_lower in v.get("description", "").lower()
            or any(search_lower in tag.lower() for tag in v.get("tags", []))
        ]
    
    # 限制数量
    voices = voices[:limit]
    
    # 转换为标准格式
    result = []
    for v in voices:
        result.append({
            "voice_id": v.get("voice_id", ""),
            "name": v.get("name", ""),
            "gender": v.get("gender", ""),
            "description": v.get("description", ""),
            "tags": v.get("tags", []),
            "category": v.get("category", ""),
        })
    
    return {
        "success": True,
        "voices": result,
        "total": len(result),
    }


@router.get("/voices/categories")
async def get_voice_categories():
    """
    获取音色分类列表
    
    返回所有可用的音色分类及其音色数量。
    """
    from agents.tts_agent import VOICE_CATEGORY_TEMPLATES
    
    categories = []
    for cat_key, cat_info in VOICE_CATEGORY_TEMPLATES.items():
        categories.append({
            "category": cat_key,
            "name": cat_info.get("name", cat_key),
            "description": cat_info.get("description", ""),
            "count": len(cat_info.get("voices", [])),
        })
    
    return {
        "success": True,
        "categories": categories,
    }


@router.get("/voices/{voice_id}")
async def get_voice_detail(voice_id: str):
    """
    获取单个音色详情
    """
    from agents.tts_agent import get_voice_by_id
    
    voice = get_voice_by_id(voice_id)
    if not voice:
        raise HTTPException(status_code=404, detail=f"音色不存在: {voice_id}")
    
    return {
        "success": True,
        "voice": voice,
    }


# ============================================================================
# 会话详情完整数据 API
# ============================================================================

@router.get("/sessions/{session_id}/full")
async def get_session_full(session_id: str):
    """
    获取会话完整数据（包含对话列表和音色映射）
    """
    # 先检查内存
    if session_id in _sessions:
        pipeline = _sessions[session_id]
        return {
            "success": True,
            "session_id": pipeline.session_id,
            "status": pipeline.status.value,
            "user_input": pipeline.user_input,
            "input_type": pipeline.input_type,
            "dialogue_list": pipeline.dialogue_list,
            "voice_mapping": pipeline.voice_mapping,
            "audio_files": pipeline.audio_files,
            "merged_audio": pipeline.merged_audio,
            "output_dir": pipeline.output_dir,
            "error": pipeline.error,
            "created_at": pipeline.created_at.isoformat(),
            "updated_at": pipeline.updated_at.isoformat(),
        }
    
    # 从数据库加载
    service = _get_service()
    data = service.load_session(session_id)
    
    if not data:
        raise HTTPException(status_code=404, detail=f"会话不存在: {session_id}")
    
    return {
        "success": True,
        **data,
    }
