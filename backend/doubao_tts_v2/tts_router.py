# -*- coding: utf-8 -*-
"""
🎤 TTS API 路由器

基于 FastAPI 的 TTS Agent API 端点，支持 JSONL 流式交互

JSONL 格式：每行一个 JSON 对象，兼容 json-render 前端框架
- {"component": "StatusMessage", "props": {...}}
- {"component": "DialogueItem", "props": {...}}
- {"done": true, "summary": {...}}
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
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

# JSONL 渲染器 (json-render patch 格式)
from .jsonl_renderer import (
    render_root,
    render_component,
    render_info,
    render_success,
    render_warning,
    render_error,
    render_thinking,
    render_dialogue,
    render_voice_mapping,
    render_audio,
    render_progress,
    render_chunk,
    render_done,
)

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


@router.post("/sessions/{session_id}/reload")
async def reload_session(session_id: str):
    """
    重新从数据库加载会话（刷新内存缓存）
    
    当通过脚本或其他方式直接修改数据库后，调用此接口刷新内存中的会话数据。
    """
    # 从内存中移除旧的
    if session_id in _sessions:
        del _sessions[session_id]
    
    # 重新加载（会自动从数据库恢复）
    try:
        pipeline = _get_session(session_id)
        return {
            "success": True,
            "message": f"会话 {session_id} 已重新加载",
            "audio_files_count": len(pipeline.audio_files),
            "dialogue_count": len(pipeline.dialogue_list),
        }
    except HTTPException:
        return {"success": False, "message": f"会话 {session_id} 不存在"}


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
    阶段一：分析输入（JSONL 流式响应）
    
    分析用户输入的文本，自动识别输入类型（主题/长文/对话），
    生成标准化的对话列表和语音指令。
    
    返回 JSONL 流（兼容 json-render）：
    - {"component": "StatusMessage", "props": {"type": "info", ...}}
    - {"component": "ThinkingBlock", "props": {"content": ...}}
    - {"component": "DialogueItem", "props": {...}}
    - {"done": true, "summary": {...}}
    """
    pipeline = _get_session(session_id)
    user_input = request.user_input
    
    async def analyze_jsonl_generator():
        # 使用线程安全的 queue.Queue 收集事件（供同步线程和异步生成器通信）
        event_queue: queue.Queue = queue.Queue()
        loop = asyncio.get_running_loop()
        
        # 初始化根节点（json-render patch 格式）
        yield render_root()
        
        # 发送开始事件
        yield render_info("开始分析对话内容...")
        
        # 收集最终结果
        dialogue_list_holder: List[Dict[str, Any]] = []
        input_type_holder: List[str] = ["unknown"]
        
        def handle_dialogue(dialogue_item: Dict[str, Any]):
            """对话回调 - 每识别出一条对话就调用"""
            dialogue_list_holder.append(dialogue_item)
            event_queue.put({"type": "dialogue", "data": dialogue_item})
        
        def handle_thinking(content: str):
            """思考过程回调"""
            if content:
                event_queue.put({"type": "thinking", "data": content})
        
        def _run_analyze_in_thread():
            """在线程池中运行同步的 LLM 分析"""
            try:
                import asyncio as _asyncio
                
                # 创建新的事件循环运行 async 代码
                new_loop = _asyncio.new_event_loop()
                _asyncio.set_event_loop(new_loop)
                try:
                    # 使用真正的流式分析方法
                    result = new_loop.run_until_complete(
                        pipeline.dialogue_analyzer.analyze_stream_jsonl(
                            user_input=user_input,
                            on_dialogue=handle_dialogue,
                            on_thinking=handle_thinking,
                        )
                    )
                    
                    # 保存结果到 pipeline
                    if result.get("success"):
                        input_type_holder[0] = result.get("input_type", "unknown")
                        pipeline.user_input = user_input
                        pipeline.input_type = input_type_holder[0]
                        pipeline.dialogue_list = result.get("dialogue_list", [])
                        
                        # 保存到数据库
                        from backend.doubao_tts_v2.tts_db_models import SessionStatus
                        pipeline._update_status(SessionStatus.DIALOGUE_READY)
                        if pipeline.persist and pipeline._service:
                            pipeline._service.repo.update_user_input(pipeline.session_id, user_input)
                            pipeline._service.save_stage1_result(
                                pipeline.session_id,
                                input_type_holder[0],
                                pipeline.dialogue_list,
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
                
                if event_type == "thinking":
                    # 思考过程
                    yield render_thinking(event.get("data", ""))
                elif event_type == "dialogue":
                    # 🎯 真正的流式：每识别出一条对话就立即发送
                    item = event.get("data", {})
                    yield render_dialogue(
                        index=item.get("index", 0),
                        character=item.get("character", ""),
                        text=item.get("text", ""),
                        instruction=item.get("instruction", ""),
                        character_desc=item.get("character_desc", ""),
                        context=item.get("context", ""),
                    )
                elif event_type == "result":
                    result_holder["result"] = event.get("data", {})
                elif event_type == "error":
                    result_holder["error"] = event.get("data", "未知错误")
            
            # 等待线程完成
            await analyze_future
            
        except asyncio.CancelledError:
            # 客户端断开连接
            analyze_future.cancel()
            return
        
        # 发送最终结果
        if "error" in result_holder:
            yield render_error(result_holder["error"])
        else:
            result = result_holder.get("result", {})
            if result.get("success"):
                dialogue_count = len(result.get("dialogue_list", []))
                
                # 发送成功消息
                yield render_success(f"分析完成，共识别 {dialogue_count} 条对话")
                
                # 发送完成标记
                yield render_done({
                    "sessionId": session_id,
                    "inputType": result.get("input_type"),
                    "dialogueCount": dialogue_count,
                })
                
                # 同时推送到全局事件队列（供其他连接使用）
                _publish_event_nowait(session_id, "tts:analyze:complete", {
                    "session_id": session_id,
                    "dialogue_count": dialogue_count,
                    "input_type": result.get("input_type"),
                })
            else:
                yield render_error(result.get("error", "分析失败"))
                _publish_event_nowait(session_id, "tts:error", {
                    "session_id": session_id,
                    "error": result.get("error", "分析失败"),
                })
    
    return StreamingResponse(
        analyze_jsonl_generator(),
        media_type="application/x-ndjson",
        headers={
            "X-Content-Type-Options": "nosniff",
            "X-Accel-Buffering": "no",  # 禁用 nginx 缓冲
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Connection": "keep-alive",
        }
    )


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
    
    确认当前的对话列表，更新状态为 DIALOGUE_READY，进入音色匹配阶段。
    """
    pipeline = _get_session(session_id)
    
    result = pipeline.stage1_confirm()
    
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "确认失败"))
    
    return result


# ============================================================================
# 阶段二：音色匹配 API
# ============================================================================

@router.post("/sessions/{session_id}/match")
async def stage2_match(session_id: str):
    """
    阶段二：匹配音色（JSONL 流式响应）
    
    为每个角色匹配最佳音色。
    
    返回 JSONL 流（兼容 json-render）：
    - {"component": "StatusMessage", "props": {...}}
    - {"component": "ThinkingBlock", "props": {...}}
    - {"component": "VoiceMapping", "props": {...}}
    - {"done": true, "summary": {...}}
    """
    pipeline = _get_session(session_id)
    
    async def match_jsonl_generator():
        # 使用线程安全的 queue.Queue 收集 chunk
        event_queue: queue.Queue = queue.Queue()
        loop = asyncio.get_running_loop()
        
        # 发送开始事件
        yield render_info("开始匹配音色...")
        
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
                    # 流式文本片段作为思考过程展示
                    yield render_thinking(event.get("data", ""))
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
            yield render_error(result_holder["error"])
        else:
            result = result_holder.get("result", {})
            if result.get("success"):
                # 逐条发送音色匹配结果
                voice_mapping = result.get("voice_mapping", [])
                for mapping in voice_mapping:
                    yield render_voice_mapping(
                        character=mapping.get("character", ""),
                        voice_id=mapping.get("voice_id", ""),
                        voice_name=mapping.get("voice_name", ""),
                        reason=mapping.get("reason", ""),
                        preview_audio=mapping.get("preview_audio", ""),
                    )
                
                # 发送成功消息
                yield render_success(f"音色匹配完成，共匹配 {len(voice_mapping)} 个角色")
                
                # 发送完成标记
                yield render_done({
                    "sessionId": session_id,
                    "voiceMappingCount": len(voice_mapping),
                })
                
                _publish_event_nowait(session_id, "tts:match:complete", {
                    "session_id": session_id,
                    "count": len(voice_mapping),
                })
            else:
                yield render_error(result.get("error", "匹配失败"))
                _publish_event_nowait(session_id, "tts:error", {
                    "session_id": session_id,
                    "error": result.get("error", "匹配失败"),
                })
    
    return StreamingResponse(
        match_jsonl_generator(),
        media_type="application/x-ndjson",
        headers={"X-Content-Type-Options": "nosniff"}
    )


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

@router.post("/sessions/{session_id}/synthesize")
async def stage3_synthesize(session_id: str):
    """
    阶段三：批量合成（JSONL 流式响应）
    
    根据对话列表和音色映射，批量合成所有语音并合并。
    
    返回 JSONL 流（兼容 json-render）：
    - {"component": "StatusMessage", "props": {...}}
    - {"component": "Progress", "props": {...}}
    - {"component": "AudioPlayer", "props": {...}}
    - {"done": true, "summary": {...}}
    """
    pipeline = _get_session(session_id)
    
    async def synthesize_jsonl_generator():
        # 使用线程安全的 queue.Queue 收集进度事件
        event_queue: queue.Queue = queue.Queue()
        loop = asyncio.get_running_loop()
        
        total_items = len(pipeline.dialogue_list)
        
        # 发送开始事件
        yield render_info(f"开始批量合成，共 {total_items} 条对话...")
        yield render_progress(0, total_items, "准备中...")
        
        def _run_synthesize_in_thread():
            """在线程池中运行合成任务"""
            try:
                import asyncio as _asyncio
                
                new_loop = _asyncio.new_event_loop()
                _asyncio.set_event_loop(new_loop)
                try:
                    result = new_loop.run_until_complete(
                        pipeline.stage3_synthesize()
                    )
                    event_queue.put({"type": "result", "data": result})
                finally:
                    new_loop.close()
            except Exception as e:
                logger.exception("合成任务执行失败")
                event_queue.put({"type": "error", "data": str(e)})
            finally:
                event_queue.put(_STREAM_END)
        
        # 在线程池中启动合成任务
        synth_future = loop.run_in_executor(_tts_executor, _run_synthesize_in_thread)
        
        result_holder: Dict[str, Any] = {}
        
        try:
            while True:
                try:
                    event = event_queue.get_nowait()
                except queue.Empty:
                    await asyncio.sleep(0.1)
                    continue
                
                if event is _STREAM_END:
                    break
                
                event_type = event.get("type")
                
                if event_type == "progress":
                    # 进度更新
                    current = event.get("current", 0)
                    yield render_progress(current, total_items, f"合成第 {current}/{total_items} 条...")
                elif event_type == "audio":
                    # 单条音频完成
                    data = event.get("data", {})
                    yield render_audio(
                        index=data.get("index", 0),
                        path=data.get("path", ""),
                        duration=data.get("duration", 0),
                        character=data.get("character", ""),
                        text=data.get("text", ""),
                    )
                elif event_type == "result":
                    result_holder["result"] = event.get("data", {})
                elif event_type == "error":
                    result_holder["error"] = event.get("data", "未知错误")
            
            await synth_future
            
        except asyncio.CancelledError:
            synth_future.cancel()
            return
        
        # 发送最终结果
        if "error" in result_holder:
            yield render_error(result_holder["error"])
        else:
            result = result_holder.get("result", {})
            if result.get("success"):
                audio_files = result.get("audio_files", [])
                succeeded = result.get("succeeded", len(audio_files))
                failed = result.get("failed", 0)
                
                # 逐条发送音频结果
                dialogue_list = pipeline.dialogue_list
                for i, audio_path in enumerate(audio_files):
                    dialogue = dialogue_list[i] if i < len(dialogue_list) else {}
                    yield render_audio(
                        index=i,
                        path=audio_path,
                        character=dialogue.get("character", ""),
                        text=dialogue.get("text", ""),
                    )
                    yield render_progress(i + 1, total_items, f"已完成 {i + 1}/{total_items}")
                
                # 发送成功消息
                yield render_success(f"合成完成！成功 {succeeded} 条，失败 {failed} 条")
                
                # 发送完成标记
                yield render_done({
                    "sessionId": session_id,
                    "audioFiles": audio_files,
                    "mergedAudio": result.get("merged_audio"),
                    "outputDir": result.get("output_dir"),
                    "total": total_items,
                    "succeeded": succeeded,
                    "failed": failed,
                })
                
                _publish_event_nowait(session_id, "tts:synth:complete", {
                    "session_id": session_id,
                    "total": total_items,
                    "succeeded": succeeded,
                    "failed": failed,
                })
            else:
                yield render_error(result.get("error", "合成失败"))
                _publish_event_nowait(session_id, "tts:error", {
                    "session_id": session_id,
                    "error": result.get("error", "合成失败"),
                })
    
    return StreamingResponse(
        synthesize_jsonl_generator(),
        media_type="application/x-ndjson",
        headers={"X-Content-Type-Options": "nosniff"}
    )


@router.post("/sessions/{session_id}/synthesize/sync", response_model=SynthesisResultResponse)
async def stage3_synthesize_sync(session_id: str):
    """
    阶段三：批量合成（同步响应，非流式）
    
    根据对话列表和音色映射，批量合成所有语音并合并。
    返回标准 JSON 响应。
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
    for cat_info in VOICE_CATEGORY_TEMPLATES:
        categories.append({
            "category": cat_info.get("id", ""),
            "name": cat_info.get("name", ""),
            "description": cat_info.get("description", ""),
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
