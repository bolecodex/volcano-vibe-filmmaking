"""
角色创建 Agent API

提供角色创建助手的对话接口，支持流式响应和会话记忆
"""
import uuid
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from langgraph.checkpoint.memory import InMemorySaver

router = APIRouter()


# ============ 会话管理 ============

# 存储活跃的会话
_active_sessions: Dict[str, Dict[str, Any]] = {}
# 共享的 checkpointer（用于跨请求保持对话记忆）
_checkpointer = InMemorySaver()


class CreateSessionRequest(BaseModel):
    """创建会话请求"""
    pass


class CreateSessionResponse(BaseModel):
    """创建会话响应"""
    success: bool
    message: str
    session_id: str


class ChatRequest(BaseModel):
    """对话请求"""
    session_id: str
    message: str


class ChatResponse(BaseModel):
    """对话响应（非流式）"""
    success: bool
    message: str
    response: str
    session_id: str


# ============ 工具函数 ============

def get_or_create_agent(session_id: str):
    """获取或创建 Agent 实例"""
    global _checkpointer
    
    if session_id not in _active_sessions:
        # 从重构后的模块导入
        from agents.character_creator_agent import create_character_creator_agent
        
        # 使用共享的 checkpointer
        agent, _ = create_character_creator_agent(checkpointer=_checkpointer)
        
        _active_sessions[session_id] = {
            "agent": agent,
            "thread_id": session_id,
            "created_at": __import__("datetime").datetime.now().isoformat()
        }
    
    return _active_sessions[session_id]["agent"]


def encode_sse_content(content: str) -> str:
    """
    将内容编码为 SSE 格式
    多行内容每行都需要以 data: 开头
    """
    lines = content.split('\n')
    encoded_lines = [f"data: {line}" for line in lines]
    return '\n'.join(encoded_lines) + '\n\n'


def stream_agent_response(agent, message: str, session_id: str):
    """流式生成 Agent 响应"""
    config = {"configurable": {"thread_id": session_id}}
    
    try:
        # 跟踪已输出的内容，避免重复
        full_response = ""
        last_ai_content = ""
        
        for chunk, metadata in agent.stream(
            {"messages": [{"role": "user", "content": message}]},
            config=config,
            stream_mode="messages",
        ):
            # 只处理有内容的 chunk
            if hasattr(chunk, 'content') and chunk.content:
                # 检查消息类型，跳过工具消息（ToolMessage）
                chunk_type = type(chunk).__name__
                
                # 只输出 AI 消息（AIMessage/AIMessageChunk），跳过工具消息
                if chunk_type in ["AIMessage", "AIMessageChunk"]:
                    content = chunk.content
                    # 避免重复输出相同内容
                    if content and content != last_ai_content:
                        full_response += content
                        last_ai_content = content
                        # SSE 格式输出（多行内容正确编码）
                        yield encode_sse_content(content)
        
        # 如果没有输出任何内容，从对话状态获取最后的 AI 回复
        if not full_response:
            try:
                state = agent.get_state(config)
                if state and state.values and "messages" in state.values:
                    messages = state.values["messages"]
                    # 从后往前找最后一条 AI 消息
                    for msg in reversed(messages):
                        msg_type = type(msg).__name__
                        if msg_type == "AIMessage" and hasattr(msg, 'content') and msg.content:
                            yield encode_sse_content(msg.content)
                            break
            except Exception:
                pass
        
        # 发送结束标记
        yield "data: [DONE]\n\n"
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        yield f"data: [ERROR] {str(e)}\n\n"


# ============ API 接口 ============

@router.post("/sessions", response_model=CreateSessionResponse, summary="创建角色创建会话")
async def create_session():
    """
    创建新的角色创建会话
    
    返回唯一的 session_id，用于后续对话
    """
    try:
        session_id = f"char_creator_{uuid.uuid4().hex[:12]}"
        
        # 预创建 agent（确保会话已初始化）
        get_or_create_agent(session_id)
        
        return CreateSessionResponse(
            success=True,
            message="会话创建成功",
            session_id=session_id
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"创建会话失败: {str(e)}"
        )


@router.post("/chat/stream", summary="流式对话")
async def chat_stream(request: ChatRequest):
    """
    与角色创建助手进行流式对话
    
    使用 SSE（Server-Sent Events）格式返回流式响应
    
    - **session_id**: 会话 ID（从 /sessions 接口获取）
    - **message**: 用户消息
    
    响应格式：
    - `data: <内容>` - Agent 回复的内容片段
    - `data: [DONE]` - 响应结束标记
    - `data: [ERROR] <错误信息>` - 错误信息
    """
    try:
        agent = get_or_create_agent(request.session_id)
        
        return StreamingResponse(
            stream_agent_response(agent, request.message, request.session_id),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            }
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"对话失败: {str(e)}"
        )


@router.post("/chat", response_model=ChatResponse, summary="非流式对话")
async def chat(request: ChatRequest):
    """
    与角色创建助手进行非流式对话
    
    - **session_id**: 会话 ID
    - **message**: 用户消息
    
    返回完整的 Agent 回复
    """
    try:
        agent = get_or_create_agent(request.session_id)
        config = {"configurable": {"thread_id": request.session_id}}
        
        result = agent.invoke(
            {"messages": [{"role": "user", "content": request.message}]},
            config=config
        )
        
        response_text = ""
        if "messages" in result:
            response_text = result["messages"][-1].content
        else:
            response_text = str(result)
        
        return ChatResponse(
            success=True,
            message="对话成功",
            response=response_text,
            session_id=request.session_id
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"对话失败: {str(e)}"
        )


@router.delete("/sessions/{session_id}", summary="结束会话")
async def delete_session(session_id: str):
    """
    结束并清理会话
    
    - **session_id**: 要结束的会话 ID
    """
    if session_id in _active_sessions:
        del _active_sessions[session_id]
        return {"success": True, "message": "会话已结束"}
    
    return {"success": True, "message": "会话不存在或已结束"}


@router.get("/sessions", summary="获取活跃会话列表")
async def list_sessions():
    """
    获取当前活跃的会话列表
    """
    sessions = []
    for session_id, data in _active_sessions.items():
        sessions.append({
            "session_id": session_id,
            "created_at": data.get("created_at")
        })
    
    return {
        "success": True,
        "total": len(sessions),
        "sessions": sessions
    }

