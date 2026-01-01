"""
图像生成对话 API

提供图像生成 Agent 的对话接口：
- 启动会话
- 发送消息进行对话
- 获取会话信息
- 获取对话历史
"""
import asyncio
from pathlib import Path
from typing import Optional, Dict, Any

from fastapi import APIRouter, HTTPException, Path as PathParam, Query
from pydantic import BaseModel

from ..models.requests import (
    ImageGenStartSessionRequest,
    ImageGenChatRequest,
)
from ..models.responses import (
    ImageGenSessionResponse,
    ImageGenChatResponse,
    ImageGenSessionDetailResponse,
    ImageGenSessionListResponse,
    ImageGenConversationHistoryResponse,
    ImageGenSessionInfo,
    ImageGenConversationMessage,
)
from ..services.project_service import get_project_service

# 添加父目录到路径以导入 agents
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from agents.image_gen_agent import ImageGenAgent

router = APIRouter()

# 全局 Agent 实例（单例模式，数据通过 analysis_id 从数据库获取）
_agent_instance: Optional[ImageGenAgent] = None

# 默认输出目录（相对于项目根目录）
DEFAULT_OUTPUT_DIR = Path(__file__).parent.parent.parent / "output" / "shot_images"
DEFAULT_SESSION_DIR = Path(__file__).parent.parent.parent / "data" / "image_gen_sessions"


# ============ 辅助函数 ============

def _get_output_dir() -> Path:
    """
    获取输出目录
    
    优先使用当前打开项目的路径，否则使用默认路径
    """
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is not None:
        project_path = Path(current_project["project_path"])
        output_dir = project_path / "output" / "shot_images"
    else:
        # 使用默认输出目录
        output_dir = DEFAULT_OUTPUT_DIR
    
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def _get_session_dir() -> Path:
    """
    获取会话存储目录
    
    优先使用当前打开项目的路径，否则使用默认路径
    """
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is not None:
        project_path = Path(current_project["project_path"])
        session_dir = project_path / "sessions"
    else:
        # 使用默认会话目录
        session_dir = DEFAULT_SESSION_DIR
    
    session_dir.mkdir(parents=True, exist_ok=True)
    return session_dir


def _get_agent() -> ImageGenAgent:
    """
    获取或创建 ImageGenAgent 实例
    
    注意：Agent 通过 analysis_id 从 SQLite 数据库获取数据，
    不再强制要求打开项目。
    """
    global _agent_instance
    
    if _agent_instance is None:
        output_dir = _get_output_dir()
        session_dir = _get_session_dir()
        
        _agent_instance = ImageGenAgent(
            output_dir=str(output_dir),
            session_storage_dir=str(session_dir),
            verbose=False
        )
    
    return _agent_instance


def _convert_session_to_info(state) -> ImageGenSessionInfo:
    """将 ImageGenState 转换为 ImageGenSessionInfo"""
    from datetime import datetime
    
    return ImageGenSessionInfo(
        session_id=state.session_id,
        analysis_id=state.analysis_id,
        scene_id=state.scene_id,
        shot_id=state.shot_id,
        scene_name=state.scene_data.get("scene_name") if state.scene_data else None,
        characters=state.characters_in_shot,
        has_image=state.has_image,
        conversation_count=len([m for m in state.conversation_history if m.role == "user"]),
        generation_count=len(state.generation_history),
        created_at=state.created_at.isoformat() if state.created_at else None,
        updated_at=state.updated_at.isoformat() if state.updated_at else None,
    )


# ============ 会话管理接口 ============

@router.post("/sessions", response_model=ImageGenSessionResponse, summary="启动图像生成会话")
async def start_session(request: ImageGenStartSessionRequest):
    """
    启动新的图像生成会话
    
    根据分析ID、场景ID和镜头ID创建或获取现有会话。
    
    - **analysis_id**: 分析记录UUID
    - **scene_id**: 场景ID
    - **shot_id**: 镜头ID
    
    如果该镜头已有会话，将返回现有会话。
    """
    try:
        agent = _get_agent()
        
        # 启动会话
        state = agent.start_session(
            analysis_id=request.analysis_id,
            scene_id=request.scene_id,
            shot_id=request.shot_id
        )
        
        return ImageGenSessionResponse(
            success=True,
            message="会话启动成功",
            session_id=state.session_id,
            analysis_id=state.analysis_id,
            scene_id=state.scene_id,
            shot_id=state.shot_id,
            scene_name=state.scene_data.get("scene_name") if state.scene_data else None,
            characters=state.characters_in_shot,
            has_image=state.has_image
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"启动会话失败: {str(e)}"
        )


@router.get("/sessions", response_model=ImageGenSessionListResponse, summary="获取会话列表")
async def list_sessions(
    analysis_id: Optional[str] = Query(None, description="筛选指定分析记录的会话")
):
    """
    获取当前项目的所有图像生成会话列表
    
    返回所有已创建的会话摘要信息。
    
    - **analysis_id**: 可选，筛选指定分析记录的会话
    """
    try:
        agent = _get_agent()
        
        # 获取会话列表（返回字典列表）
        session_dicts = agent.session_manager.list_sessions(
            analysis_id=analysis_id,
            active_only=False
        )
        
        sessions = []
        for session_dict in session_dicts:
            # 尝试获取完整状态以获取更多信息
            session_id = session_dict.get("session_id")
            if session_id:
                state = agent.get_session(session_id)
                if state:
                    sessions.append(_convert_session_to_info(state))
                else:
                    # 如果无法加载完整状态，使用字典数据构建基本信息
                    sessions.append(ImageGenSessionInfo(
                        session_id=session_dict.get("session_id", ""),
                        analysis_id=session_dict.get("analysis_id", ""),
                        scene_id=session_dict.get("scene_id", 0),
                        shot_id=session_dict.get("shot_id", 0),
                        scene_name=None,
                        characters=[],
                        has_image=session_dict.get("has_image", False),
                        conversation_count=session_dict.get("conversation_count", 0),
                        generation_count=session_dict.get("generation_count", 0),
                        created_at=session_dict.get("created_at"),
                        updated_at=session_dict.get("updated_at"),
                    ))
        
        return ImageGenSessionListResponse(
            success=True,
            message=f"获取到 {len(sessions)} 个会话",
            total=len(sessions),
            sessions=sessions
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取会话列表失败: {str(e)}"
        )


@router.get("/sessions/{session_id}", response_model=ImageGenSessionDetailResponse, summary="获取会话详情")
async def get_session_detail(
    session_id: str = PathParam(..., description="会话ID")
):
    """
    获取指定会话的详细信息
    
    - **session_id**: 会话ID
    """
    try:
        agent = _get_agent()
        
        state = agent.get_session(session_id)
        if not state:
            raise HTTPException(
                status_code=404,
                detail=f"会话不存在: {session_id}"
            )
        
        return ImageGenSessionDetailResponse(
            success=True,
            message="获取会话详情成功",
            session=_convert_session_to_info(state)
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取会话详情失败: {str(e)}"
        )


# ============ 对话接口 ============

@router.post("/chat", response_model=ImageGenChatResponse, summary="发送对话消息")
async def chat(request: ImageGenChatRequest):
    """
    向图像生成 Agent 发送对话消息
    
    支持多轮对话，Agent 会根据消息内容智能决策：
    - 生成新图片（文生图）
    - 修改现有图片（图生图）
    - 回答用户问题
    
    - **session_id**: 会话ID
    - **message**: 用户消息内容
    
    返回助手的回复和可能生成的图片信息。
    """
    try:
        agent = _get_agent()
        
        # 检查会话是否存在
        state = agent.get_session(request.session_id)
        if not state:
            raise HTTPException(
                status_code=404,
                detail=f"会话不存在: {request.session_id}"
            )
        
        # 执行对话（在线程池中运行，避免阻塞）
        result = await asyncio.to_thread(
            agent.chat,
            request.session_id,
            request.message
        )
        
        if not result.get("success"):
            return ImageGenChatResponse(
                success=False,
                message=result.get("error", "对话失败"),
                response="",
                session_id=request.session_id,
                error=result.get("error")
            )
        
        # 提取生成信息
        generated_image = result.get("generated_image")
        mode = result.get("mode")
        
        # 获取图片路径（如果有）
        image_path = None
        if state.has_image and state.current_image_path:
            image_path = state.current_image_path
        
        return ImageGenChatResponse(
            success=True,
            message="对话成功",
            response=result.get("response", ""),
            session_id=request.session_id,
            generated_image=generated_image,
            image_path=image_path,
            mode=mode
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"对话失败: {str(e)}"
        )


@router.get("/sessions/{session_id}/history", response_model=ImageGenConversationHistoryResponse, summary="获取对话历史")
async def get_conversation_history(
    session_id: str = PathParam(..., description="会话ID"),
    limit: int = Query(50, ge=1, le=200, description="返回的消息数量限制")
):
    """
    获取指定会话的对话历史
    
    - **session_id**: 会话ID
    - **limit**: 返回的消息数量限制（默认50，最大200）
    """
    try:
        agent = _get_agent()
        
        state = agent.get_session(session_id)
        if not state:
            raise HTTPException(
                status_code=404,
                detail=f"会话不存在: {session_id}"
            )
        
        # 获取对话历史（限制数量）
        messages = []
        history = state.conversation_history[-limit:] if limit > 0 else state.conversation_history
        
        for msg in history:
            # 处理图片路径转换为静态文件URL
            image_url = msg.image_url if hasattr(msg, 'image_url') else None
            image_path = msg.image_path if hasattr(msg, 'image_path') else None
            
            messages.append(ImageGenConversationMessage(
                role=msg.role,
                content=msg.content,
                timestamp=msg.timestamp.isoformat() if hasattr(msg, 'timestamp') and msg.timestamp else "",
                image_url=image_url,
                image_path=image_path
            ))
        
        return ImageGenConversationHistoryResponse(
            success=True,
            message="获取对话历史成功",
            session_id=session_id,
            total=len(state.conversation_history),
            messages=messages
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取对话历史失败: {str(e)}"
        )

