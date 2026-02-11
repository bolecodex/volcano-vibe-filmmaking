# -*- coding: utf-8 -*-
"""
📦🏞️ 公共道具库/场景库助手 API

提供与 PublicLibraryAgent 交互的 REST API，支持流式对话。
路由前缀由 __init__.py 中注册时决定。
"""

import json
import asyncio
import queue
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.api.common.page_context import PageContext, enhance_message_with_page_context

_STREAM_END = object()
_agent_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="public_lib_agent_")

# Agent 会话存储: { "prop": {sid: agent}, "scene": {sid: agent} }
_agent_sessions: Dict[str, Dict[str, Any]] = {"prop": {}, "scene": {}}


# ========== Pydantic ==========

class CreateSessionResponse(BaseModel):
    success: bool
    message: str
    session_id: str

class ChatRequest(BaseModel):
    session_id: str = Field(..., description="会话 ID")
    message: str = Field(..., description="用户消息")
    page_context: Optional[PageContext] = Field(None, description="页面上下文")

class ChatResponse(BaseModel):
    success: bool
    message: str
    response: str
    session_id: str


# ========== 工厂函数 ==========

def _create_agent_session(resource_type: str) -> str:
    from agents.public_library_agent import PublicLibraryAgent
    agent = PublicLibraryAgent(resource_type=resource_type, verbose=False)
    session_id = agent.thread_id
    _agent_sessions[resource_type][session_id] = agent
    return session_id


def _get_agent(resource_type: str, session_id: str):
    return _agent_sessions.get(resource_type, {}).get(session_id)


def _delete_session(resource_type: str, session_id: str) -> bool:
    if session_id in _agent_sessions.get(resource_type, {}):
        del _agent_sessions[resource_type][session_id]
        return True
    return False


# ========== 路由工厂 ==========

def create_library_agent_router(resource_type: str) -> APIRouter:
    """为指定资源类型创建 Agent API 路由"""
    router = APIRouter()
    label = "道具" if resource_type == "prop" else "场景"
    welcome_msg_map = {
        "prop": f"你好！我是公共道具库的智能助手。\n\n我可以帮助你创建和管理公共道具，包括：\n- 创建新道具（描述道具特点即可）\n- 查询现有道具\n- 更新道具信息\n- 删除道具\n\n你可以这样说：\n- \"创建一把古风宝剑\"\n- \"查看当前有哪些道具\"\n- \"搜索武器类道具\"\n\n有什么我可以帮你的吗？",
        "scene": f"你好！我是公共场景库的智能助手。\n\n我可以帮助你创建和管理公共场景，包括：\n- 创建新场景（描述场景特点即可）\n- 查询现有场景\n- 更新场景信息\n- 删除场景\n\n你可以这样说：\n- \"创建一个古风山顶场景\"\n- \"查看当前有哪些场景\"\n- \"搜索室外场景\"\n\n有什么我可以帮你的吗？",
    }

    @router.post("/sessions", response_model=CreateSessionResponse, summary=f"创建公共{label}库助手会话")
    async def create_session():
        try:
            loop = asyncio.get_running_loop()
            session_id = await loop.run_in_executor(_agent_executor, _create_agent_session, resource_type)
            return CreateSessionResponse(success=True, message="会话创建成功", session_id=session_id)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"创建会话失败: {str(e)}")

    @router.post("/chat/stream/structured", summary=f"与公共{label}库助手流式对话（结构化SSE）")
    async def chat_stream_structured(request: ChatRequest):
        agent = _get_agent(resource_type, request.session_id)
        if not agent:
            raise HTTPException(status_code=404, detail="会话不存在或已过期")
        enhanced_message = enhance_message_with_page_context(request.message, request.page_context)
        
        async def generate():
            event_queue: queue.Queue = queue.Queue()
            loop = asyncio.get_running_loop()
            def _run():
                try:
                    for event in agent.chat_stream_structured(enhanced_message):
                        event_queue.put(event)
                except Exception as e:
                    event_queue.put({"type": "error", "message": str(e)})
                finally:
                    event_queue.put(_STREAM_END)
            
            fut = loop.run_in_executor(_agent_executor, _run)
            try:
                yield ": stream-start\n\n"
                while True:
                    try:
                        event = event_queue.get_nowait()
                    except queue.Empty:
                        await asyncio.sleep(0.02)
                        continue
                    if event is _STREAM_END:
                        break
                    event_type = event.get("type", "unknown")
                    if event_type == "text":
                        yield f"event: text\ndata: {json.dumps({'content': event.get('content', '')}, ensure_ascii=False)}\n\n"
                    elif event_type == "tool_call":
                        yield f"event: tool_call\ndata: {json.dumps({'name': event.get('name'), 'args': event.get('args', {})}, ensure_ascii=False)}\n\n"
                    elif event_type == "tool_result":
                        result = event.get("result", "")
                        if len(result) > 500:
                            result = result[:500] + "...(截断)"
                        yield f"event: tool_result\ndata: {json.dumps({'name': event.get('name'), 'result': result}, ensure_ascii=False)}\n\n"
                    elif event_type == "done":
                        yield "event: done\ndata: {}\n\n"
                    elif event_type == "error":
                        yield f"event: error\ndata: {json.dumps({'message': event.get('message', '未知错误')}, ensure_ascii=False)}\n\n"
            finally:
                await fut
        
        return StreamingResponse(generate(), media_type="text/event-stream", headers={
            "Cache-Control": "no-cache", "Connection": "keep-alive",
            "X-Accel-Buffering": "no", "Access-Control-Allow-Origin": "*",
        })

    @router.delete("/sessions/{session_id}", summary=f"删除{label}助手会话")
    async def delete_session(session_id: str):
        if _delete_session(resource_type, session_id):
            return {"success": True, "message": "会话已删除"}
        raise HTTPException(status_code=404, detail="会话不存在")

    @router.post("/sessions/{session_id}/new", response_model=CreateSessionResponse, summary=f"新建{label}助手对话")
    async def new_conversation(session_id: str):
        _delete_session(resource_type, session_id)
        try:
            loop = asyncio.get_running_loop()
            new_sid = await loop.run_in_executor(_agent_executor, _create_agent_session, resource_type)
            return CreateSessionResponse(success=True, message="新对话已创建", session_id=new_sid)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"创建新对话失败: {str(e)}")

    return router


# 创建两个路由实例
prop_agent_router = create_library_agent_router("prop")
scene_agent_router = create_library_agent_router("scene")
