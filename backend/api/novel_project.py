# -*- coding: utf-8 -*-
"""
小说项目助手 API

提供与 NovelProjectAgent 交互的 REST API 接口，支持流式对话。

接口规范：
- POST /novel-project/sessions - 创建会话
- POST /novel-project/chat - 非流式对话
- POST /novel-project/chat/stream - 流式对话 (SSE)
- DELETE /novel-project/sessions/{session_id} - 删除会话
- POST /novel-project/sessions/{session_id}/new - 开启新对话
"""

import uuid
import asyncio
import queue
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

# 特殊标记：表示流结束
_STREAM_END = object()

# 专用线程池：运行 LLM/Agent 的同步逻辑，避免阻塞 FastAPI 事件循环
# 同时限制并发，避免占满默认线程池影响其他接口
_agent_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="novel_project_agent_")

# ========== Pydantic 模型 ==========

class CreateSessionRequest(BaseModel):
    """创建会话请求"""
    analysis_id: str  # 项目 UUID


class CreateSessionResponse(BaseModel):
    """创建会话响应"""
    success: bool
    message: str
    session_id: str
    analysis_id: str
    project_title: str | None = None


class ChatRequest(BaseModel):
    """对话请求"""
    session_id: str
    message: str


class ChatResponse(BaseModel):
    """对话响应"""
    success: bool
    message: str
    response: str
    session_id: str


class NewConversationResponse(BaseModel):
    """新对话响应"""
    success: bool
    message: str
    thread_id: str


# ========== 会话管理 ==========

# 存储活跃的 Agent 实例
# key: session_id, value: NovelProjectAgent instance
_agent_sessions: Dict[str, Any] = {}


def get_agent(session_id: str):
    """获取指定会话的 Agent"""
    if session_id not in _agent_sessions:
        return None
    return _agent_sessions[session_id]


def create_agent_session(project_id: str) -> tuple[str, Any, str | None]:
    """
    创建新的 Agent 会话
    
    Args:
        project_id: 项目 UUID
        
    Returns:
        (session_id, agent, project_title) 元组
    """
    from agents.novel_project_agent import NovelProjectAgent
    
    # 创建 Agent 实例
    agent = NovelProjectAgent(project_id=project_id, verbose=False)
    
    # 生成会话 ID
    session_id = str(uuid.uuid4())
    
    # 存储 Agent
    _agent_sessions[session_id] = agent
    
    return session_id, agent, agent.project_name


def delete_agent_session(session_id: str) -> bool:
    """删除 Agent 会话"""
    if session_id in _agent_sessions:
        del _agent_sessions[session_id]
        return True
    return False


# ========== 路由定义 ==========

router = APIRouter()


@router.post("/sessions", response_model=CreateSessionResponse, summary="创建项目助手会话")
async def create_session(request: CreateSessionRequest):
    """
    创建小说项目助手会话
    
    - 绑定到指定的项目 (analysis_id)
    - 返回会话 ID 用于后续对话
    """
    try:
        loop = asyncio.get_running_loop()
        session_id, agent, project_title = await loop.run_in_executor(
            _agent_executor,
            create_agent_session,
            request.analysis_id,
        )
        
        return CreateSessionResponse(
            success=True,
            message="会话创建成功",
            session_id=session_id,
            analysis_id=request.analysis_id,
            project_title=project_title,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建会话失败: {str(e)}")


@router.post("/chat", response_model=ChatResponse, summary="与项目助手对话（非流式）")
async def chat(request: ChatRequest):
    """
    与项目助手进行对话（非流式）
    
    - 使用 session_id 标识会话
    - 返回完整的回复内容
    """
    agent = get_agent(request.session_id)
    if not agent:
        raise HTTPException(status_code=404, detail="会话不存在或已过期")
    
    try:
        loop = asyncio.get_running_loop()
        response = await loop.run_in_executor(_agent_executor, agent.chat, request.message)
        
        return ChatResponse(
            success=True,
            message="对话成功",
            response=response,
            session_id=request.session_id,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"对话失败: {str(e)}")


@router.post("/chat/stream", summary="与项目助手流式对话（SSE）")
async def chat_stream(request: ChatRequest):
    """
    与项目助手进行流式对话（SSE）
    
    - 使用 session_id 标识会话
    - 通过 Server-Sent Events 返回流式内容
    - 事件格式: data: 内容\\n\\n
    - 完成标记: data: [DONE]\\n\\n
    - 错误标记: data: [ERROR]错误信息\\n\\n
    """
    agent = get_agent(request.session_id)
    if not agent:
        raise HTTPException(status_code=404, detail="会话不存在或已过期")
    
    async def generate():
        # 用线程安全队列把同步 generator 的 chunk “搬运”到 async generator
        event_queue: queue.Queue = queue.Queue()
        loop = asyncio.get_running_loop()
        
        def _run_stream_in_thread():
            try:
                for chunk in agent.chat_stream(request.message):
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
                    # 让出控制权，避免阻塞事件循环
                    await asyncio.sleep(0.02)
                    continue
                
                if event is _STREAM_END:
                    break
                
                if event.get("type") == "error":
                    yield f"data: [ERROR]{event.get('data', '')}\n\n"
                    return
                
                chunk = event.get("data", "")
                if not chunk:
                    continue
                
                # 处理多行内容：每行都加 data: 前缀
                lines = chunk.split("\n")
                for i, line in enumerate(lines):
                    yield f"data: {line}\n"
                    if i < len(lines) - 1:
                        yield "data: \n"
                yield "\n"
            
            # 发送完成标记
            yield "data: [DONE]\n\n"
            
        except asyncio.CancelledError:
            # 客户端断开连接：尽量取消 future（线程内 LLM 调用未必可中断）
            stream_future.cancel()
            return
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


@router.delete("/sessions/{session_id}", summary="删除项目助手会话")
async def delete_session(session_id: str):
    """
    删除项目助手会话
    
    - 清理 Agent 实例和会话数据
    """
    if delete_agent_session(session_id):
        return {"success": True, "message": "会话已删除"}
    else:
        raise HTTPException(status_code=404, detail="会话不存在")


@router.post("/sessions/{session_id}/new", response_model=NewConversationResponse, summary="开启新对话")
async def new_conversation(session_id: str):
    """
    开启新对话
    
    - 清空对话历史
    - 保持 Agent 实例和项目绑定
    """
    agent = get_agent(session_id)
    if not agent:
        raise HTTPException(status_code=404, detail="会话不存在或已过期")
    
    try:
        new_thread_id = agent.new_session()
        
        return NewConversationResponse(
            success=True,
            message="已开启新对话",
            thread_id=new_thread_id,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"开启新对话失败: {str(e)}")

