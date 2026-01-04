"""
小说项目助手 Agent API

提供小说项目助手的对话接口，支持流式响应和会话记忆
绑定特定项目的 analysis_id，管理项目的风格、角色、场景、分镜等数据
"""
import uuid
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from langgraph.checkpoint.memory import InMemorySaver

router = APIRouter()


# ============ 会话管理 ============

# 存储活跃的会话 {session_id: {agent: NovelProjectAgent, analysis_id: str, ...}}
_active_sessions: Dict[str, Dict[str, Any]] = {}
# 共享的 checkpointer（用于跨请求保持对话记忆）
_checkpointer = InMemorySaver()


class CreateSessionRequest(BaseModel):
    """创建会话请求"""
    analysis_id: str  # 项目 UUID（必须）


class CreateSessionResponse(BaseModel):
    """创建会话响应"""
    success: bool
    message: str
    session_id: str
    analysis_id: str
    project_title: Optional[str] = None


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

def get_or_create_agent(session_id: str, analysis_id: Optional[str] = None):
    """获取或创建 Agent 实例"""
    global _checkpointer
    
    if session_id not in _active_sessions:
        if not analysis_id:
            raise ValueError("首次创建会话必须提供 analysis_id")
        
        from agents.novel_project_agent import NovelProjectAgent
        
        # 创建绑定项目的 Agent
        try:
            agent = NovelProjectAgent(
                analysis_id=analysis_id,
                checkpointer=_checkpointer,
                verbose=False,
            )
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))
        
        _active_sessions[session_id] = {
            "agent": agent,
            "analysis_id": analysis_id,
            "project_title": agent.project_title,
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
        
        for chunk, metadata in agent.agent.stream(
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
                state = agent.agent.get_state(config)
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

@router.post("/sessions", response_model=CreateSessionResponse, summary="创建小说项目会话")
async def create_session(request: CreateSessionRequest):
    """
    创建新的小说项目助手会话
    
    需要提供项目的 analysis_id (UUID)，返回唯一的 session_id 用于后续对话
    
    - **analysis_id**: 项目 UUID（必须）
    """
    try:
        session_id = f"novel_project_{uuid.uuid4().hex[:12]}"
        
        # 预创建 agent（确保会话已初始化并验证项目存在）
        agent = get_or_create_agent(session_id, request.analysis_id)
        
        session_data = _active_sessions.get(session_id, {})
        
        return CreateSessionResponse(
            success=True,
            message="会话创建成功",
            session_id=session_id,
            analysis_id=request.analysis_id,
            project_title=session_data.get("project_title")
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"创建会话失败: {str(e)}"
        )


@router.post("/chat/stream", summary="流式对话")
async def chat_stream(request: ChatRequest):
    """
    与小说项目助手进行流式对话
    
    使用 SSE（Server-Sent Events）格式返回流式响应
    
    - **session_id**: 会话 ID（从 /sessions 接口获取）
    - **message**: 用户消息
    
    响应格式：
    - `data: <内容>` - Agent 回复的内容片段
    - `data: [DONE]` - 响应结束标记
    - `data: [ERROR] <错误信息>` - 错误信息
    """
    try:
        if request.session_id not in _active_sessions:
            raise HTTPException(
                status_code=404,
                detail="会话不存在，请先创建会话"
            )
        
        agent = _active_sessions[request.session_id]["agent"]
        
        return StreamingResponse(
            stream_agent_response(agent, request.message, request.session_id),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"对话失败: {str(e)}"
        )


@router.post("/chat", response_model=ChatResponse, summary="非流式对话")
async def chat(request: ChatRequest):
    """
    与小说项目助手进行非流式对话
    
    - **session_id**: 会话 ID
    - **message**: 用户消息
    
    返回完整的 Agent 回复
    """
    try:
        if request.session_id not in _active_sessions:
            raise HTTPException(
                status_code=404,
                detail="会话不存在，请先创建会话"
            )
        
        agent = _active_sessions[request.session_id]["agent"]
        
        # 使用 NovelProjectAgent 的 chat 方法
        response_text = agent.chat(request.message, thread_id=request.session_id)
        
        return ChatResponse(
            success=True,
            message="对话成功",
            response=response_text,
            session_id=request.session_id
        )
    except HTTPException:
        raise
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
            "analysis_id": data.get("analysis_id"),
            "project_title": data.get("project_title"),
            "created_at": data.get("created_at")
        })
    
    return {
        "success": True,
        "total": len(sessions),
        "sessions": sessions
    }


@router.get("/sessions/{session_id}", summary="获取会话信息")
async def get_session(session_id: str):
    """
    获取指定会话的信息
    
    - **session_id**: 会话 ID
    """
    if session_id not in _active_sessions:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    data = _active_sessions[session_id]
    agent = data.get("agent")
    
    return {
        "success": True,
        "session_id": session_id,
        "analysis_id": data.get("analysis_id"),
        "project_title": data.get("project_title"),
        "created_at": data.get("created_at"),
        "project_info": agent.get_project_info() if agent else None
    }


@router.post("/sessions/{session_id}/new", summary="开启新对话")
async def new_conversation(session_id: str):
    """
    在当前会话中开启新对话（清空对话历史）
    
    - **session_id**: 会话 ID
    """
    if session_id not in _active_sessions:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    agent = _active_sessions[session_id]["agent"]
    new_thread_id = agent.new_session()
    
    # 更新会话中的 thread_id
    _active_sessions[session_id]["thread_id"] = new_thread_id
    
    return {
        "success": True,
        "message": "已开启新对话",
        "thread_id": new_thread_id
    }

