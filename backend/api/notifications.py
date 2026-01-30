# -*- coding: utf-8 -*-
"""
[BELL] 通知 API

提供 SSE 消息推送端点，支持前端实时接收后端消息。

端点:
    GET /api/notifications/stream      - SSE 消息流
    GET /api/notifications/stats       - 服务统计信息
    POST /api/notifications/broadcast  - 手动广播消息（调试用）
"""

import json
import asyncio
from typing import Optional
from fastapi import APIRouter, Query, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.services.notification_service import notification_service
from backend.services.message_registry import (
    message_registry,
    get_event_schema,
    get_event_types,
    is_valid_event,
    SSEEvents,
)

router = APIRouter()


# ============ Pydantic 模型 ============

class BroadcastRequest(BaseModel):
    """广播请求"""
    event_type: str = Field(..., description="事件类型，如 character:created")
    payload: dict = Field(default_factory=dict, description="事件数据")
    project_id: Optional[str] = Field(None, description="目标项目 ID（可选）")


class BroadcastResponse(BaseModel):
    """广播响应"""
    success: bool
    message: str
    client_count: int


class StatsResponse(BaseModel):
    """统计响应"""
    total_clients: int
    clients: list


# ============ 辅助函数 ============

def _sse_format(data: dict, event: Optional[str] = None) -> str:
    """
    格式化 SSE 消息
    
    Args:
        data: 消息数据
        event: 事件名称（可选）
        
    Returns:
        SSE 格式字符串
    """
    lines = []
    if event:
        lines.append(f"event: {event}")
    lines.append(f"data: {json.dumps(data, ensure_ascii=False)}")
    lines.append("")
    lines.append("")
    return "\n".join(lines)


# ============ API 端点 ============

@router.get("/stream", summary="SSE 消息流")
async def notification_stream(
    project_id: Optional[str] = Query(None, description="只接收特定项目的消息"),
):
    """
    SSE 消息流端点
    
    客户端通过 EventSource 连接此端点，实时接收后端推送的消息。
    
    示例消息格式:
    ```
    data: {"id": "msg_xxx", "type": "character:created", "payload": {...}}
    ```
    
    支持的事件类型:
    - project:updated - 项目信息更新
    - character:created/updated/deleted - 角色变更
    - scene:updated - 场景变更
    - shot:updated - 分镜变更
    - asset:generated - 素材生成完成
    - ping - 心跳消息
    """
    
    # 注册客户端
    client = await notification_service.register_client(project_id)
    
    async def event_generator():
        try:
            # 发送连接成功消息
            yield _sse_format({
                "type": "connected",
                "client_id": client.client_id,
                "project_id": project_id,
                "message": "SSE 连接已建立",
            })
            
            # 心跳间隔（秒）
            heartbeat_interval = 30
            last_heartbeat = asyncio.get_event_loop().time()
            shutdown_event = notification_service.shutdown_event
            
            while True:
                # 检查关闭信号
                if shutdown_event.is_set():
                    yield _sse_format({"type": "shutdown", "message": "服务关闭"}, event="shutdown")
                    break
                
                try:
                    # 尝试从队列获取消息，超时 1 秒
                    message = await asyncio.wait_for(
                        client.queue.get(),
                        timeout=1.0
                    )
                    
                    # 发送消息
                    event_type = message.get("type", "message")
                    yield _sse_format(message, event=event_type)
                    
                except asyncio.TimeoutError:
                    # 检查是否需要发送心跳
                    current_time = asyncio.get_event_loop().time()
                    if current_time - last_heartbeat >= heartbeat_interval:
                        yield _sse_format({"type": "ping"}, event="ping")
                        last_heartbeat = current_time
                    continue
                    
        except asyncio.CancelledError:
            # 客户端断开连接
            pass
        except Exception as e:
            # 发送错误消息
            yield _sse_format({"type": "error", "message": str(e)}, event="error")
        finally:
            # 注销客户端
            await notification_service.unregister_client(client.client_id)
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.get("/stats", response_model=StatsResponse, summary="服务统计")
async def get_stats():
    """
    获取通知服务统计信息
    
    返回当前连接的客户端数量和详细信息（调试用）。
    """
    stats = notification_service.get_stats()
    return StatsResponse(**stats)


@router.post("/broadcast", response_model=BroadcastResponse, summary="广播消息")
async def broadcast_message(request: BroadcastRequest):
    """
    手动广播消息（调试用）
    
    向所有连接的客户端发送一条消息。
    
    示例请求:
    ```json
    {
        "event_type": "character:created",
        "payload": {"id": 1, "name": "张三"},
        "project_id": "uuid-xxx"
    }
    ```
    """
    await notification_service.broadcast(
        event_type=request.event_type,
        payload=request.payload,
        project_id=request.project_id,
    )
    
    return BroadcastResponse(
        success=True,
        message=f"消息已广播: {request.event_type}",
        client_count=notification_service.client_count,
    )


@router.get("/schema", summary="消息类型 Schema")
async def get_message_schema():
    """
    获取所有 SSE 消息类型的完整 Schema
    
    返回所有注册的消息类型、payload 结构、触发时机和前端建议行为。
    可用于：
    - 前端开发参考
    - 自动生成类型定义
    - API 文档展示
    
    响应示例:
    ```json
    {
        "version": "1.0.0",
        "categories": ["system", "project", "character", ...],
        "events": [
            {
                "type": "character:created",
                "category": "character",
                "action": "created",
                "description": "新角色创建成功",
                "payload": {...},
                "triggers": [...],
                "frontend_actions": [...],
                "example": {...}
            },
            ...
        ]
    }
    ```
    """
    return get_event_schema()


@router.get("/event-types", summary="事件类型列表")
async def get_event_type_list():
    """
    获取所有可用的事件类型列表
    
    返回简洁的事件类型字符串数组，便于快速查看。
    """
    return {
        "event_types": get_event_types(),
        "total": len(get_event_types()),
    }


@router.get("/events/{event_type}", summary="获取单个事件定义")
async def get_single_event(event_type: str):
    """
    获取单个事件类型的详细定义
    
    Args:
        event_type: 事件类型，如 "character:created"
    """
    # URL 中的 : 可能被编码，需要处理
    event_type = event_type.replace("%3A", ":")
    
    event = message_registry.get_event(event_type)
    if not event:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=404,
            detail=f"事件类型 '{event_type}' 未找到"
        )
    
    return event.to_dict()

