# -*- coding: utf-8 -*-
"""
🎭 公共角色库助手 API

提供与 PublicCharacterCreatorAgent 交互的 REST API 接口，支持流式对话。

接口规范：
- POST /public-character-agent/sessions - 创建会话
- POST /public-character-agent/sessions/{session_id}/new - 新建对话（清空历史）
- POST /public-character-agent/chat - 非流式对话
- POST /public-character-agent/chat/stream - 流式对话 (SSE)
- POST /public-character-agent/chat/stream/structured - 结构化流式对话
- DELETE /public-character-agent/sessions/{session_id} - 删除会话
- GET /public-character-agent/sessions/list - 获取所有会话
"""

import uuid
import json
import asyncio
import queue
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

# 导入公共页面上下文模块
from backend.api.common.page_context import (
    PageContext,
    enhance_message_with_page_context,
)

# 特殊标记：表示流结束
_STREAM_END = object()

# 专用线程池
_agent_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="public_char_agent_")

# Agent 会话存储（session_id -> Agent）
_agent_sessions: Dict[str, Any] = {}


# ========== Pydantic 模型 ==========

class CreateSessionResponse(BaseModel):
    """创建会话响应"""
    success: bool
    message: str
    session_id: str


class ChatRequest(BaseModel):
    """对话请求"""
    session_id: str = Field(..., description="会话 ID")
    message: str = Field(..., description="用户消息")
    page_context: Optional[PageContext] = Field(None, description="页面上下文信息（可选）")


class ChatResponse(BaseModel):
    """对话响应"""
    success: bool
    message: str
    response: str
    session_id: str


class DeleteSessionResponse(BaseModel):
    """删除会话响应"""
    success: bool
    message: str


# ========== Agent 管理 ==========

def create_agent_session() -> str:
    """
    创建 Agent 会话（同步函数，在线程池中执行）
    
    Returns:
        session_id
    """
    from agents.public_character_agent import PublicCharacterCreatorAgent
    
    # 创建新 Agent
    agent = PublicCharacterCreatorAgent(verbose=False)
    session_id = agent.thread_id
    
    # 存储会话
    _agent_sessions[session_id] = agent
    
    return session_id


def get_agent(session_id: str):
    """获取已存在的 Agent"""
    return _agent_sessions.get(session_id)


def delete_agent_session(session_id: str) -> bool:
    """删除 Agent 会话"""
    if session_id in _agent_sessions:
        del _agent_sessions[session_id]
        return True
    return False


# ========== 路由定义 ==========

router = APIRouter()


@router.post("/sessions", response_model=CreateSessionResponse, summary="创建公共角色库助手会话")
async def create_session():
    """
    创建公共角色库助手会话
    
    - 返回会话 ID 用于后续对话
    - 不需要绑定项目
    """
    try:
        loop = asyncio.get_running_loop()
        session_id = await loop.run_in_executor(
            _agent_executor,
            create_agent_session,
        )
        
        return CreateSessionResponse(
            success=True,
            message="会话创建成功",
            session_id=session_id,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建会话失败: {str(e)}")


@router.post("/chat", response_model=ChatResponse, summary="与公共角色库助手对话（非流式）")
async def chat(request: ChatRequest):
    """
    与公共角色库助手进行对话（非流式）
    
    - 使用 session_id 标识会话
    - 返回完整的回复内容
    - 支持 page_context 页面上下文（可选）
    """
    agent = get_agent(request.session_id)
    
    if not agent:
        raise HTTPException(status_code=404, detail="会话不存在或已过期")
    
    try:
        # 用页面上下文增强消息
        enhanced_message = enhance_message_with_page_context(request.message, request.page_context)
        
        loop = asyncio.get_running_loop()
        response = await loop.run_in_executor(_agent_executor, agent.chat, enhanced_message)
        
        return ChatResponse(
            success=True,
            message="对话成功",
            response=response,
            session_id=request.session_id,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"对话失败: {str(e)}")


@router.post("/chat/stream", summary="与公共角色库助手流式对话（SSE）")
async def chat_stream(request: ChatRequest):
    """
    与公共角色库助手进行流式对话（SSE）
    
    - 使用 session_id 标识会话
    - 通过 Server-Sent Events 返回流式内容
    - 事件格式: data: 内容\\n\\n
    - 完成标记: data: [DONE]\\n\\n
    - 错误标记: data: [ERROR]错误信息\\n\\n
    - 支持 page_context 页面上下文（可选）
    """
    agent = get_agent(request.session_id)
    
    if not agent:
        raise HTTPException(status_code=404, detail="会话不存在或已过期")
    
    # 用页面上下文增强消息
    enhanced_message = enhance_message_with_page_context(request.message, request.page_context)
    
    async def generate():
        event_queue: queue.Queue = queue.Queue()
        loop = asyncio.get_running_loop()
        
        def _run_stream_in_thread():
            try:
                for chunk in agent.chat_stream(enhanced_message):
                    if chunk:
                        event_queue.put({"type": "chunk", "data": chunk})
            except Exception as e:
                event_queue.put({"type": "error", "data": str(e)})
            finally:
                event_queue.put(_STREAM_END)
        
        stream_future = loop.run_in_executor(_agent_executor, _run_stream_in_thread)
        
        try:
            yield ": stream-start\n\n"
            
            while True:
                try:
                    event = event_queue.get_nowait()
                except queue.Empty:
                    await asyncio.sleep(0.02)
                    continue
                
                if event is _STREAM_END:
                    yield "data: [DONE]\n\n"
                    break
                
                if event["type"] == "error":
                    yield f"data: [ERROR]{event['data']}\n\n"
                    break
                
                if event["type"] == "chunk":
                    # 转义换行符以符合 SSE 规范
                    chunk_escaped = event["data"].replace("\n", "\\n")
                    yield f"data: {chunk_escaped}\n\n"
        
        finally:
            await stream_future
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.post("/chat/stream/structured", summary="与公共角色库助手流式对话（结构化SSE）")
async def chat_stream_structured(request: ChatRequest):
    """
    与公共角色库助手进行流式对话（结构化 SSE）
    
    返回结构化事件，便于前端处理工具调用等信息。
    
    事件格式:
    - event: text\\ndata: {"content": "..."}
    - event: tool_call\\ndata: {"name": "...", "args": {...}}
    - event: tool_result\\ndata: {"name": "...", "result": "..."}
    - event: done\\ndata: {}
    - event: error\\ndata: {"message": "..."}
    
    支持 page_context 页面上下文（可选）
    """
    agent = get_agent(request.session_id)
    
    if not agent:
        raise HTTPException(status_code=404, detail="会话不存在或已过期")
    
    # 用页面上下文增强消息
    enhanced_message = enhance_message_with_page_context(request.message, request.page_context)
    
    async def generate():
        event_queue: queue.Queue = queue.Queue()
        loop = asyncio.get_running_loop()
        
        def _run_stream_in_thread():
            try:
                for event in agent.chat_stream_structured(enhanced_message):
                    event_queue.put(event)
            except Exception as e:
                event_queue.put({"type": "error", "message": str(e)})
            finally:
                event_queue.put(_STREAM_END)
        
        stream_future = loop.run_in_executor(_agent_executor, _run_stream_in_thread)
        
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
                    # 工具结果可能很长，截断显示
                    result = event.get("result", "")
                    if len(result) > 500:
                        result = result[:500] + "...(截断)"
                    yield f"event: tool_result\ndata: {json.dumps({'name': event.get('name'), 'result': result}, ensure_ascii=False)}\n\n"
                
                elif event_type == "done":
                    yield "event: done\ndata: {}\n\n"
                
                elif event_type == "error":
                    yield f"event: error\ndata: {json.dumps({'message': event.get('message', '未知错误')}, ensure_ascii=False)}\n\n"
        
        finally:
            await stream_future
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.delete("/sessions/{session_id}", response_model=DeleteSessionResponse, summary="删除会话")
async def delete_session(session_id: str):
    """
    删除公共角色库助手会话
    """
    if delete_agent_session(session_id):
        return DeleteSessionResponse(
            success=True,
            message="会话已删除",
        )
    else:
        raise HTTPException(status_code=404, detail="会话不存在")


@router.post("/sessions/{session_id}/new", response_model=CreateSessionResponse, summary="新建对话（保留会话）")
async def new_conversation(session_id: str):
    """
    在当前会话基础上新建对话
    
    - 删除旧会话，创建新会话
    - 返回新的会话 ID
    - 清空对话历史，重新开始
    """
    # 先删除旧会话
    delete_agent_session(session_id)
    
    try:
        loop = asyncio.get_running_loop()
        new_session_id = await loop.run_in_executor(
            _agent_executor,
            create_agent_session,
        )
        
        return CreateSessionResponse(
            success=True,
            message="新对话已创建",
            session_id=new_session_id,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建新对话失败: {str(e)}")


@router.get("/sessions/list", summary="获取所有活跃会话")
async def list_sessions():
    """
    获取所有活跃的公共角色库助手会话
    """
    sessions = []
    for session_id, agent in _agent_sessions.items():
        sessions.append({
            "session_id": session_id,
            "thread_id": agent.thread_id if hasattr(agent, 'thread_id') else None,
        })
    
    return {
        "success": True,
        "total": len(sessions),
        "sessions": sessions,
    }
