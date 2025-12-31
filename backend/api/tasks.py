"""
异步任务 API

提供任务的查询、取消和 SSE 实时进度推送
"""
import asyncio
import json
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Path as PathParam
from fastapi.responses import StreamingResponse

from ..models.schemas import (
    TaskInfo,
    TaskStatusEnum,
    TaskTypeEnum,
    TaskStatusResponse,
    TaskListResponse,
    TaskCancelResponse,
)
from ..services.task_manager import get_task_manager, TaskStatus, TaskType
from ..services.project_service import get_project_service

router = APIRouter()


def _convert_task_info(task) -> TaskInfo:
    """将 TaskManager 的 TaskInfo 转换为 API 的 TaskInfo"""
    return TaskInfo(
        task_id=task.task_id,
        task_type=task.task_type,
        project_path=task.project_path,
        status=TaskStatusEnum(task.status),
        progress=task.progress,
        current_step=task.current_step,
        result=task.result,
        error=task.error,
        created_at=task.created_at,
        started_at=task.started_at,
        completed_at=task.completed_at
    )


@router.get("/{task_id}", response_model=TaskStatusResponse, summary="获取任务状态")
async def get_task_status(
    task_id: str = PathParam(..., description="任务ID")
):
    """
    获取指定任务的状态
    
    - **task_id**: 任务唯一标识
    
    返回任务的详细状态信息，包括进度、当前步骤、结果等
    """
    manager = get_task_manager()
    task = manager.get_task(task_id)
    
    if task is None:
        raise HTTPException(
            status_code=404,
            detail=f"任务不存在: {task_id}"
        )
    
    return TaskStatusResponse(
        success=True,
        message="获取任务状态成功",
        task=_convert_task_info(task)
    )


@router.get("", response_model=TaskListResponse, summary="获取任务列表")
async def get_tasks_list(
    project_path: Optional[str] = Query(None, description="项目路径（不指定则使用当前项目）"),
    status: Optional[TaskStatusEnum] = Query(None, description="过滤状态"),
    limit: int = Query(50, ge=1, le=200, description="返回数量限制")
):
    """
    获取项目的任务列表
    
    - **project_path**: 项目路径，不指定则使用当前打开的项目
    - **status**: 过滤指定状态的任务
    - **limit**: 返回数量限制
    """
    # 如果没有指定项目路径，使用当前项目
    if project_path is None:
        service = get_project_service()
        current_project = service.get_current_project()
        
        if current_project is None:
            raise HTTPException(
                status_code=400,
                detail="没有打开的项目，请先打开项目或指定 project_path"
            )
        
        project_path = current_project["project_path"]
    
    manager = get_task_manager()
    
    # 转换状态枚举
    task_status = None
    if status:
        task_status = TaskStatus(status.value)
    
    tasks = manager.get_project_tasks(
        project_path=project_path,
        status=task_status,
        limit=limit
    )
    
    return TaskListResponse(
        success=True,
        message="获取任务列表成功",
        total_count=len(tasks),
        tasks=[_convert_task_info(t) for t in tasks]
    )


@router.post("/{task_id}/cancel", response_model=TaskCancelResponse, summary="取消任务")
async def cancel_task(
    task_id: str = PathParam(..., description="任务ID")
):
    """
    取消正在运行或等待中的任务
    
    - **task_id**: 任务唯一标识
    
    注意：已完成、已失败或已取消的任务无法再次取消
    """
    manager = get_task_manager()
    
    task = manager.get_task(task_id)
    if task is None:
        raise HTTPException(
            status_code=404,
            detail=f"任务不存在: {task_id}"
        )
    
    success = manager.cancel_task(task_id)
    
    if not success:
        raise HTTPException(
            status_code=400,
            detail=f"无法取消任务: 任务状态为 {task.status}"
        )
    
    return TaskCancelResponse(
        success=True,
        message="任务已取消",
        task_id=task_id
    )


@router.get("/{task_id}/stream", summary="SSE 实时进度流")
async def stream_task_progress(
    task_id: str = PathParam(..., description="任务ID")
):
    """
    Server-Sent Events (SSE) 实时进度流
    
    - **task_id**: 任务唯一标识
    
    返回格式:
    ```
    event: progress
    data: {"task_id": "xxx", "progress": 50, "current_step": "正在分析..."}
    
    event: log
    data: {"task_id": "xxx", "message": "日志内容", "level": "info", "timestamp": "..."}
    
    event: completed
    data: {"task_id": "xxx", "result": {...}}
    
    event: error
    data: {"task_id": "xxx", "error": "错误信息"}
    
    event: cancelled
    data: {"task_id": "xxx"}
    ```
    
    事件类型说明:
    - progress: 任务进度更新，包含进度百分比和当前步骤
    - log: 日志输出，用于显示 Agent 的流式输出内容。level 可以是 info/debug/warning/error/stream
    - completed: 任务完成，包含最终结果
    - error: 任务失败，包含错误信息
    - cancelled: 任务被取消
    - heartbeat: 心跳保活，每30秒发送一次
    """
    manager = get_task_manager()
    
    task = manager.get_task(task_id)
    if task is None:
        raise HTTPException(
            status_code=404,
            detail=f"任务不存在: {task_id}"
        )
    
    # 如果任务已结束，直接返回最终状态
    if task.status in [TaskStatus.COMPLETED.value, TaskStatus.FAILED.value, TaskStatus.CANCELLED.value]:
        async def send_final_status():
            if task.status == TaskStatus.COMPLETED.value:
                event = "completed"
                data = {"task_id": task_id, "result": task.result}
            elif task.status == TaskStatus.FAILED.value:
                event = "error"
                data = {"task_id": task_id, "error": task.error}
            else:
                event = "cancelled"
                data = {"task_id": task_id}
            
            yield f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
        
        return StreamingResponse(
            send_final_status(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no"
            }
        )
    
    # 订阅任务事件
    queue = manager.subscribe(task_id)
    
    async def event_generator():
        """SSE 事件生成器"""
        try:
            # 先发送当前状态
            current_task = manager.get_task(task_id)
            if current_task:
                initial_data = {
                    "task_id": task_id,
                    "progress": current_task.progress,
                    "current_step": current_task.current_step,
                    "status": current_task.status
                }
                yield f"event: status\ndata: {json.dumps(initial_data, ensure_ascii=False)}\n\n"
            
            # 监听事件队列
            while True:
                try:
                    # 等待新事件（超时 30 秒发送心跳）
                    message = await asyncio.wait_for(queue.get(), timeout=30.0)
                    
                    if message is None:
                        # 结束信号
                        break
                    
                    event = message.get("event", "message")
                    data = message.get("data", {})
                    
                    yield f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
                    
                    # 终态事件，结束流
                    if event in ["completed", "error", "cancelled"]:
                        break
                        
                except asyncio.TimeoutError:
                    # 发送心跳保持连接
                    yield f"event: heartbeat\ndata: {json.dumps({'task_id': task_id})}\n\n"
                    
                    # 检查任务是否已结束
                    current_task = manager.get_task(task_id)
                    if current_task and current_task.status in [
                        TaskStatus.COMPLETED.value,
                        TaskStatus.FAILED.value,
                        TaskStatus.CANCELLED.value
                    ]:
                        # 发送最终状态事件后再退出
                        if current_task.status == TaskStatus.COMPLETED.value:
                            final_event = "completed"
                            final_data = {"task_id": task_id, "result": current_task.result}
                        elif current_task.status == TaskStatus.FAILED.value:
                            final_event = "error"
                            final_data = {"task_id": task_id, "error": current_task.error}
                        else:
                            final_event = "cancelled"
                            final_data = {"task_id": task_id}
                        
                        yield f"event: {final_event}\ndata: {json.dumps(final_data, ensure_ascii=False)}\n\n"
                        break
                        
        except asyncio.CancelledError:
            pass
        finally:
            manager.unsubscribe(task_id, queue)
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@router.get("/running/{task_type}", response_model=TaskStatusResponse, summary="获取运行中的任务")
async def get_running_task(
    task_type: TaskTypeEnum = PathParam(..., description="任务类型"),
    project_path: Optional[str] = Query(None, description="项目路径")
):
    """
    获取项目中指定类型的运行中任务
    
    用于检查是否有同类型任务正在运行，避免重复提交
    """
    # 如果没有指定项目路径，使用当前项目
    if project_path is None:
        service = get_project_service()
        current_project = service.get_current_project()
        
        if current_project is None:
            raise HTTPException(
                status_code=400,
                detail="没有打开的项目，请先打开项目或指定 project_path"
            )
        
        project_path = current_project["project_path"]
    
    manager = get_task_manager()
    task = manager.get_running_task(
        project_path=project_path,
        task_type=TaskType(task_type.value)
    )
    
    if task is None:
        return TaskStatusResponse(
            success=True,
            message="没有运行中的任务",
            task=None
        )
    
    return TaskStatusResponse(
        success=True,
        message="获取运行中任务成功",
        task=_convert_task_info(task)
    )


@router.delete("/cleanup", summary="清理过期任务")
async def cleanup_old_tasks(
    days: int = Query(7, ge=1, le=90, description="清理多少天前的任务")
):
    """
    清理过期任务记录
    
    - **days**: 清理多少天前已完成的任务
    """
    manager = get_task_manager()
    manager.cleanup_old_tasks(days=days)
    
    return {
        "success": True,
        "message": f"已清理 {days} 天前的任务记录"
    }


@router.get("/stale/list", response_model=TaskListResponse, summary="获取僵尸任务列表")
async def get_stale_tasks(
    timeout_seconds: int = Query(300, ge=60, le=3600, description="超时时间（秒），默认5分钟")
):
    """
    获取所有僵尸任务（超过指定时间没有心跳更新的运行中任务）
    
    这些任务可能是因为后端异常重启或其他原因导致的
    
    - **timeout_seconds**: 超时判断阈值，默认300秒（5分钟）
    """
    manager = get_task_manager()
    stale_tasks = manager.get_stale_tasks(timeout_seconds=timeout_seconds)
    
    return TaskListResponse(
        success=True,
        message=f"找到 {len(stale_tasks)} 个僵尸任务",
        total_count=len(stale_tasks),
        tasks=[_convert_task_info(t) for t in stale_tasks]
    )


@router.post("/stale/recover", summary="恢复僵尸任务")
async def recover_stale_tasks(
    timeout_seconds: int = Query(300, ge=60, le=3600, description="超时时间（秒），默认5分钟")
):
    """
    将所有僵尸任务标记为失败
    
    后端启动时会自动执行此操作，但也可以手动调用
    
    - **timeout_seconds**: 超时判断阈值，默认300秒（5分钟）
    
    返回处理的任务数量
    """
    manager = get_task_manager()
    recovered_count = manager.mark_stale_tasks_failed(timeout_seconds=timeout_seconds)
    
    return {
        "success": True,
        "message": f"已恢复 {recovered_count} 个僵尸任务",
        "recovered_count": recovered_count
    }


@router.post("/{task_id}/retry", response_model=TaskStatusResponse, summary="重试失败的任务")
async def retry_failed_task(
    task_id: str = PathParam(..., description="任务ID")
):
    """
    重试失败的任务
    
    注意：此端点仅清除失败状态，实际重新执行需要调用对应的任务启动 API
    
    返回任务的原始信息，供前端决定如何重新启动
    """
    manager = get_task_manager()
    
    task = manager.get_task(task_id)
    if task is None:
        raise HTTPException(
            status_code=404,
            detail=f"任务不存在: {task_id}"
        )
    
    if task.status != TaskStatus.FAILED.value:
        raise HTTPException(
            status_code=400,
            detail=f"只能重试失败的任务，当前状态: {task.status}"
        )
    
    # 返回任务信息，前端可以根据 task_type 和 project_path 重新启动任务
    return TaskStatusResponse(
        success=True,
        message="可以重试此任务，请调用对应的任务启动 API",
        task=_convert_task_info(task)
    )

