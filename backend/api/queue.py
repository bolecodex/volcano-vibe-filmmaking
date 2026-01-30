# -*- coding: utf-8 -*-
"""
[QUEUE] 任务队列 API

提供任务队列的 REST API 接口
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import json

from backend.db_tools.queue_tools import (
    create_task,
    create_batch,
    get_task,
    list_tasks,
    get_batch,
    list_batches,
    get_batch_progress,
    get_queue_stats,
    update_task_status,
    retry_task,
    cancel_task,
    cancel_batch,
    delete_task,
    delete_batch,
    fetch_next_task,
)

router = APIRouter()


# ============================================================================
#                              请求模型
# ============================================================================

class CreateTaskRequest(BaseModel):
    """创建任务请求"""
    task_type: str = Field(..., description="任务类型: image/video/audio")
    task_subtype: str = Field("", description="子类型: txt2img/img2img/txt2video等")
    priority: int = Field(5, ge=1, le=10, description="优先级1-10，越小越优先")
    project_id: str = Field("", description="关联的项目ID")
    entity_type: str = Field("", description="实体类型: character/scene/shot")
    entity_id: int = Field(0, description="实体ID")
    input_params: Dict[str, Any] = Field(default_factory=dict, description="任务参数")


class CreateBatchRequest(BaseModel):
    """创建批量任务请求"""
    name: str = Field(..., description="批次名称")
    batch_type: str = Field(..., description="批次类型: image_batch/video_batch")
    project_id: str = Field("", description="关联的项目ID")
    priority: int = Field(5, ge=1, le=10, description="默认优先级")
    tasks: List[Dict[str, Any]] = Field(..., description="任务列表")


class UpdateTaskStatusRequest(BaseModel):
    """更新任务状态请求"""
    status: str = Field(..., description="新状态: queued/running/completed/failed/cancelled")
    error_message: str = Field("", description="错误信息")
    output_result: Optional[Dict[str, Any]] = Field(None, description="输出结果")


# ============================================================================
#                              任务创建 API
# ============================================================================

@router.post("/tasks", summary="创建任务", description="创建单个生成任务")
async def api_create_task(request: CreateTaskRequest):
    """创建单个任务"""
    result = create_task.invoke({
        "task_type": request.task_type,
        "task_subtype": request.task_subtype,
        "priority": request.priority,
        "project_id": request.project_id,
        "entity_type": request.entity_type,
        "entity_id": request.entity_id,
        "input_params": json.dumps(request.input_params, ensure_ascii=False),
    })
    return json.loads(result)


@router.post("/batches", summary="创建批量任务", description="创建批量生成任务")
async def api_create_batch(request: CreateBatchRequest):
    """创建批量任务"""
    result = create_batch.invoke({
        "name": request.name,
        "batch_type": request.batch_type,
        "project_id": request.project_id,
        "priority": request.priority,
        "tasks_json": json.dumps(request.tasks, ensure_ascii=False),
    })
    return json.loads(result)


# ============================================================================
#                              任务查询 API
# ============================================================================

@router.get("/tasks/{task_id}", summary="获取任务详情")
async def api_get_task(task_id: str):
    """获取单个任务详情"""
    result = get_task.invoke({"task_id": task_id})
    data = json.loads(result)
    if not data.get("success"):
        raise HTTPException(status_code=404, detail=data.get("error"))
    return data


@router.get("/tasks", summary="查询任务列表")
async def api_list_tasks(
    status: str = "",
    task_type: str = "",
    project_id: str = "",
    batch_id: str = "",
    limit: int = 50,
    offset: int = 0,
):
    """查询任务列表"""
    result = list_tasks.invoke({
        "status": status,
        "task_type": task_type,
        "project_id": project_id,
        "batch_id": batch_id,
        "limit": limit,
        "offset": offset,
    })
    return json.loads(result)


@router.get("/batches/{batch_id}", summary="获取批次详情")
async def api_get_batch(batch_id: str):
    """获取批次详情"""
    result = get_batch.invoke({"batch_id": batch_id})
    data = json.loads(result)
    if not data.get("success"):
        raise HTTPException(status_code=404, detail=data.get("error"))
    return data


@router.get("/batches", summary="查询批次列表")
async def api_list_batches(
    status: str = "",
    batch_type: str = "",
    project_id: str = "",
    limit: int = 20,
    offset: int = 0,
):
    """查询批次列表"""
    result = list_batches.invoke({
        "status": status,
        "batch_type": batch_type,
        "project_id": project_id,
        "limit": limit,
        "offset": offset,
    })
    return json.loads(result)


@router.get("/batches/{batch_id}/progress", summary="获取批次进度")
async def api_get_batch_progress(batch_id: str):
    """获取批次进度"""
    result = get_batch_progress.invoke({"batch_id": batch_id})
    data = json.loads(result)
    if not data.get("success"):
        raise HTTPException(status_code=404, detail=data.get("error"))
    return data


@router.get("/stats", summary="获取队列统计")
async def api_get_queue_stats(project_id: str = ""):
    """获取队列统计信息"""
    result = get_queue_stats.invoke({"project_id": project_id})
    return json.loads(result)


# ============================================================================
#                              任务更新 API
# ============================================================================

@router.patch("/tasks/{task_id}/status", summary="更新任务状态")
async def api_update_task_status(task_id: str, request: UpdateTaskStatusRequest):
    """更新任务状态"""
    output_result = ""
    if request.output_result:
        output_result = json.dumps(request.output_result, ensure_ascii=False)
    
    result = update_task_status.invoke({
        "task_id": task_id,
        "status": request.status,
        "error_message": request.error_message,
        "output_result": output_result,
    })
    data = json.loads(result)
    if not data.get("success"):
        raise HTTPException(status_code=400, detail=data.get("error"))
    return data


@router.post("/tasks/{task_id}/retry", summary="重试失败任务")
async def api_retry_task(task_id: str):
    """重试失败的任务"""
    result = retry_task.invoke({"task_id": task_id})
    data = json.loads(result)
    if not data.get("success"):
        raise HTTPException(status_code=400, detail=data.get("error"))
    return data


# ============================================================================
#                              任务取消/删除 API
# ============================================================================

@router.post("/tasks/{task_id}/cancel", summary="取消任务")
async def api_cancel_task(task_id: str):
    """取消任务"""
    result = cancel_task.invoke({"task_id": task_id})
    data = json.loads(result)
    if not data.get("success"):
        raise HTTPException(status_code=400, detail=data.get("error"))
    return data


@router.post("/batches/{batch_id}/cancel", summary="取消批次")
async def api_cancel_batch(batch_id: str):
    """取消整个批次"""
    result = cancel_batch.invoke({"batch_id": batch_id})
    data = json.loads(result)
    if not data.get("success"):
        raise HTTPException(status_code=400, detail=data.get("error"))
    return data


@router.delete("/tasks/{task_id}", summary="删除任务")
async def api_delete_task(task_id: str):
    """删除任务（仅限已完成/已取消/已失败的任务）"""
    result = delete_task.invoke({"task_id": task_id})
    data = json.loads(result)
    if not data.get("success"):
        raise HTTPException(status_code=400, detail=data.get("error"))
    return data


@router.delete("/batches/{batch_id}", summary="删除批次")
async def api_delete_batch(batch_id: str, force: bool = False):
    """删除批次及其所有任务"""
    result = delete_batch.invoke({
        "batch_id": batch_id,
        "force": force,
    })
    data = json.loads(result)
    if not data.get("success"):
        raise HTTPException(status_code=400, detail=data.get("error"))
    return data


# ============================================================================
#                              Worker 内部 API
# ============================================================================

@router.post("/internal/fetch", summary="获取待执行任务", description="Worker 内部使用")
async def api_fetch_next_task(task_type: str = "", limit: int = 1):
    """获取下一个待执行的任务（供 Worker 调用）"""
    result = fetch_next_task.invoke({
        "task_type": task_type,
        "limit": limit,
    })
    return json.loads(result)

