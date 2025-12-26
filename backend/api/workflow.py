"""
工作流 API
包含 SSE 流式推送接口
"""
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from sse_starlette.sse import EventSourceResponse
from typing import AsyncGenerator
import json
from datetime import datetime
from urllib.parse import unquote

from ..services.workflow_service import get_workflow_service
from ..models.schemas import WorkflowStatusResponse

router = APIRouter()


@router.get("/stream/progress/{project_path:path}", summary="进度流 (SSE)")
async def stream_progress(project_path: str, request: Request):
    """
    SSE 进度流
    
    - **project_path**: 项目路径
    
    返回 Server-Sent Events 流，包含以下事件类型：
    - `progress`: 进度更新
    - `phase_complete`: 阶段完成
    - `complete`: 工作流完成
    - `error`: 错误
    - `heartbeat`: 心跳（每30秒）
    """
    decoded_path = unquote(project_path)
    
    async def event_generator() -> AsyncGenerator[dict, None]:
        workflow_service = get_workflow_service()
        
        async for data in workflow_service.get_progress_stream(decoded_path):
            # 检查客户端是否断开
            if await request.is_disconnected():
                break
            
            event_type = data.get("type", "progress")
            yield {
                "event": event_type,
                "data": json.dumps(data, ensure_ascii=False)
            }
    
    return EventSourceResponse(event_generator())


@router.get("/stream/logs/{project_path:path}", summary="日志流 (SSE)")
async def stream_logs(project_path: str, request: Request):
    """
    SSE 日志流
    
    - **project_path**: 项目路径
    
    返回实时日志的 Server-Sent Events 流
    """
    decoded_path = unquote(project_path)
    
    async def log_generator() -> AsyncGenerator[dict, None]:
        # 简单实现：目前只发送心跳
        # 实际实现中应该从日志队列获取
        import asyncio
        
        try:
            while True:
                if await request.is_disconnected():
                    break
                
                yield {
                    "event": "heartbeat",
                    "data": json.dumps({
                        "timestamp": datetime.now().isoformat()
                    })
                }
                
                await asyncio.sleep(30)
                
        except asyncio.CancelledError:
            pass
    
    return EventSourceResponse(log_generator())


@router.get("/status/{project_path:path}", response_model=WorkflowStatusResponse, summary="获取工作流状态")
async def get_workflow_status(project_path: str):
    """
    获取工作流当前状态
    
    - **project_path**: 项目路径
    """
    decoded_path = unquote(project_path)
    
    workflow_service = get_workflow_service()
    workflow = workflow_service.get_workflow_status(decoded_path)
    
    if not workflow:
        return WorkflowStatusResponse(
            status="idle",
            phase=None,
            progress=0,
            message="工作流未启动"
        )
    
    return WorkflowStatusResponse(
        status=workflow.status.value,
        phase=workflow.phase,
        progress=workflow.progress,
        message=workflow.message,
        current_step=workflow.current_step,
        error=workflow.error
    )

