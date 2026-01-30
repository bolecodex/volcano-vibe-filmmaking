# -*- coding: utf-8 -*-
"""
[QUEUE] 任务队列工具

提供任务队列的增删改查操作，供 LangChain Agent 和 API 层统一调用。

工具列表:
- create_task: 创建单个任务
- create_batch: 创建批量任务
- get_task: 获取任务详情
- list_tasks: 查询任务列表
- get_batch_progress: 获取批次进度
- get_queue_stats: 获取队列统计
- update_task_status: 更新任务状态
- retry_task: 重试失败任务
- cancel_task: 取消任务
- cancel_batch: 取消批次
- delete_task: 删除任务
- recover_stale_tasks: 恢复中断的任务 (Worker 启动时使用)
- fetch_next_task: 获取待执行任务 (Worker 使用)
"""

import json
import uuid
import threading
from datetime import datetime, date
from typing import Optional, List

from langchain_core.tools import tool
from sqlalchemy import func

from backend.models.project_db import (
    get_project_database,
    TaskQueue,
    TaskBatch,
    ProjectAsset,
)

# 模块级别锁，用于 SQLite 环境下的任务获取互斥
# SQLite 不支持 FOR UPDATE (SKIP LOCKED)，需要应用层锁
_fetch_lock = threading.Lock()


def _get_session():
    """获取数据库会话"""
    return get_project_database().get_session()


def _update_batch_stats(session, batch_id: str):
    """更新批次统计（内部函数）"""
    batch = session.query(TaskBatch).filter(TaskBatch.id == batch_id).first()
    if not batch:
        return
    
    stats = session.query(
        TaskQueue.status,
        func.count(TaskQueue.id)
    ).filter(
        TaskQueue.batch_id == batch_id
    ).group_by(TaskQueue.status).all()
    
    status_counts = {s: 0 for s in ["pending", "queued", "running", "completed", "failed", "cancelled"]}
    for status, count in stats:
        status_counts[status] = count
    
    batch.pending_count = status_counts["pending"] + status_counts["queued"]
    batch.running_count = status_counts["running"]
    batch.completed_count = status_counts["completed"]
    batch.failed_count = status_counts["failed"]
    
    # 更新批次状态
    if status_counts["running"] > 0:
        batch.status = "running"
        if not batch.started_at:
            batch.started_at = datetime.utcnow()
    elif batch.pending_count == 0 and status_counts["running"] == 0:
        if batch.failed_count > 0 and batch.completed_count > 0:
            batch.status = "partial"
        elif batch.failed_count > 0 and batch.completed_count == 0:
            batch.status = "failed"
        elif status_counts["cancelled"] == batch.total_count:
            batch.status = "cancelled"
        else:
            batch.status = "completed"
        batch.completed_at = datetime.utcnow()


# ============================================================================
#                              任务创建
# ============================================================================

@tool
def create_task(
    task_type: str,
    input_params: str,
    task_subtype: str = "",
    priority: int = 5,
    project_id: str = "",
    entity_type: str = "",
    entity_id: int = 0,
    batch_id: str = "",
    batch_index: int = 0,
) -> str:
    """
    创建单个任务
    
    Args:
        task_type: 任务类型 - "image" / "video" / "audio"
        input_params: 任务参数 JSON 字符串，包含 prompt, model, aspect_ratio 等
        task_subtype: 子类型 - "txt2img" / "img2img" / "txt2video" 等
        priority: 优先级 1-10，数字越小越优先，默认5
        project_id: 关联的项目ID (可选)
        entity_type: 实体类型 - "character" / "scene" / "shot" (可选)
        entity_id: 实体ID (可选)
        batch_id: 批次ID，用于批量任务 (可选)
        batch_index: 批次内序号 (可选)
    
    Returns:
        JSON 格式结果: {"success": true, "task_id": "...", "status": "pending"}
    """
    session = _get_session()
    try:
        # 解析输入参数
        try:
            params = json.loads(input_params) if input_params else {}
        except json.JSONDecodeError:
            return json.dumps({
                "success": False,
                "error": "input_params 必须是有效的 JSON 字符串"
            }, ensure_ascii=False)
        
        task = TaskQueue(
            id=str(uuid.uuid4()),
            task_type=task_type,
            task_subtype=task_subtype or None,
            priority=max(1, min(10, priority)),
            status="pending",
            project_id=project_id or None,
            entity_type=entity_type or None,
            entity_id=entity_id if entity_id > 0 else None,
            input_params=json.dumps(params, ensure_ascii=False),
            batch_id=batch_id or None,
            batch_index=batch_index if batch_id else None,
            created_at=datetime.utcnow(),
        )
        
        session.add(task)
        session.commit()
        
        return json.dumps({
            "success": True,
            "task_id": task.id,
            "status": task.status,
            "message": f"任务已创建: {task.id}"
        }, ensure_ascii=False)
        
    except Exception as e:
        session.rollback()
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)
    finally:
        session.close()


@tool
def create_batch(
    name: str,
    batch_type: str,
    tasks_json: str,
    project_id: str = "",
    priority: int = 5,
) -> str:
    """
    创建批量任务
    
    Args:
        name: 批次名称，如 "角色立绘生成"
        batch_type: 批次类型 - "image_batch" / "video_batch"
        tasks_json: 任务列表 JSON 字符串，格式为:
            [
                {"entity_type": "character", "entity_id": 1, "input_params": {...}},
                {"entity_type": "character", "entity_id": 2, "input_params": {...}}
            ]
        project_id: 关联的项目ID (可选)
        priority: 批次任务的默认优先级，1-10
    
    Returns:
        JSON 格式结果: {"success": true, "batch_id": "...", "total_count": 10}
    """
    session = _get_session()
    try:
        # 解析任务列表
        try:
            tasks = json.loads(tasks_json)
            if not isinstance(tasks, list):
                raise ValueError("tasks_json 必须是数组")
        except (json.JSONDecodeError, ValueError) as e:
            return json.dumps({
                "success": False,
                "error": f"tasks_json 解析失败: {str(e)}"
            }, ensure_ascii=False)
        
        if not tasks:
            return json.dumps({
                "success": False,
                "error": "任务列表不能为空"
            }, ensure_ascii=False)
        
        # 确定任务类型
        task_type = "image" if "image" in batch_type else "video"
        if "audio" in batch_type:
            task_type = "audio"
        
        # 创建批次
        batch = TaskBatch(
            id=str(uuid.uuid4()),
            name=name,
            batch_type=batch_type,
            project_id=project_id or None,
            total_count=len(tasks),
            pending_count=len(tasks),
            status="pending",
            created_at=datetime.utcnow(),
        )
        session.add(batch)
        
        # 创建任务
        created_tasks = []
        for idx, task_data in enumerate(tasks):
            input_params = task_data.get("input_params", {})
            
            task = TaskQueue(
                id=str(uuid.uuid4()),
                task_type=task_type,
                task_subtype=task_data.get("task_subtype", "txt2img"),
                priority=task_data.get("priority", priority),
                status="pending",
                project_id=project_id or None,
                entity_type=task_data.get("entity_type"),
                entity_id=task_data.get("entity_id"),
                input_params=json.dumps(input_params, ensure_ascii=False),
                batch_id=batch.id,
                batch_index=idx,
                created_at=datetime.utcnow(),
            )
            session.add(task)
            created_tasks.append(task.id)
        
        session.commit()
        
        return json.dumps({
            "success": True,
            "batch_id": batch.id,
            "name": name,
            "total_count": len(tasks),
            "task_ids": created_tasks,
            "status": "pending",
            "message": f"批次已创建，共 {len(tasks)} 个任务"
        }, ensure_ascii=False)
        
    except Exception as e:
        session.rollback()
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)
    finally:
        session.close()


# ============================================================================
#                              任务查询
# ============================================================================

@tool
def get_task(task_id: str) -> str:
    """
    获取单个任务详情
    
    Args:
        task_id: 任务ID
    
    Returns:
        JSON 格式的任务详情
    """
    session = _get_session()
    try:
        task = session.query(TaskQueue).filter(TaskQueue.id == task_id).first()
        
        if not task:
            return json.dumps({
                "success": False,
                "error": f"任务不存在: {task_id}"
            }, ensure_ascii=False)
        
        return json.dumps({
            "success": True,
            "task": task.to_dict()
        }, ensure_ascii=False)
        
    finally:
        session.close()


@tool
def list_tasks(
    status: str = "",
    task_type: str = "",
    project_id: str = "",
    batch_id: str = "",
    limit: int = 50,
    offset: int = 0,
) -> str:
    """
    查询任务列表
    
    Args:
        status: 按状态筛选 - "pending" / "running" / "completed" / "failed" (可选)
        task_type: 按类型筛选 - "image" / "video" (可选)
        project_id: 按项目筛选 (可选)
        batch_id: 按批次筛选 (可选)
        limit: 返回数量限制，默认50
        offset: 偏移量，用于分页
    
    Returns:
        JSON 格式的任务列表
    """
    session = _get_session()
    try:
        query = session.query(TaskQueue)
        
        if status:
            query = query.filter(TaskQueue.status == status)
        if task_type:
            query = query.filter(TaskQueue.task_type == task_type)
        if project_id:
            query = query.filter(TaskQueue.project_id == project_id)
        if batch_id:
            query = query.filter(TaskQueue.batch_id == batch_id)
        
        # 按创建时间倒序排列（最新的在前面），便于监控面板查看
        query = query.order_by(TaskQueue.created_at.desc())
        
        total = query.count()
        tasks = query.offset(offset).limit(limit).all()
        
        return json.dumps({
            "success": True,
            "total": total,
            "offset": offset,
            "limit": limit,
            "tasks": [t.to_dict() for t in tasks]
        }, ensure_ascii=False)
        
    finally:
        session.close()


@tool
def get_batch(batch_id: str) -> str:
    """
    获取批次详情
    
    Args:
        batch_id: 批次ID
    
    Returns:
        JSON 格式的批次详情
    """
    session = _get_session()
    try:
        batch = session.query(TaskBatch).filter(TaskBatch.id == batch_id).first()
        
        if not batch:
            return json.dumps({
                "success": False,
                "error": f"批次不存在: {batch_id}"
            }, ensure_ascii=False)
        
        return json.dumps({
            "success": True,
            "batch": batch.to_dict()
        }, ensure_ascii=False)
        
    finally:
        session.close()


@tool
def list_batches(
    status: str = "",
    batch_type: str = "",
    project_id: str = "",
    limit: int = 20,
    offset: int = 0,
) -> str:
    """
    查询批次列表
    
    Args:
        status: 按状态筛选 - "pending" / "running" / "completed" / "partial" / "cancelled" (可选)
        batch_type: 按类型筛选 - "image_batch" / "video_batch" (可选)
        project_id: 按项目筛选 (可选)
        limit: 返回数量限制，默认20
        offset: 偏移量，用于分页
    
    Returns:
        JSON 格式的批次列表
    """
    session = _get_session()
    try:
        query = session.query(TaskBatch)
        
        if status:
            query = query.filter(TaskBatch.status == status)
        if batch_type:
            query = query.filter(TaskBatch.batch_type == batch_type)
        if project_id:
            query = query.filter(TaskBatch.project_id == project_id)
        
        # 按创建时间倒序
        query = query.order_by(TaskBatch.created_at.desc())
        
        total = query.count()
        batches = query.offset(offset).limit(limit).all()
        
        return json.dumps({
            "success": True,
            "total": total,
            "offset": offset,
            "limit": limit,
            "batches": [b.to_dict() for b in batches]
        }, ensure_ascii=False)
        
    finally:
        session.close()


@tool
def get_batch_progress(batch_id: str) -> str:
    """
    获取批次进度
    
    Args:
        batch_id: 批次ID
    
    Returns:
        JSON 格式的批次进度信息，包含完成百分比和各状态任务数
    """
    session = _get_session()
    try:
        batch = session.query(TaskBatch).filter(TaskBatch.id == batch_id).first()
        
        if not batch:
            return json.dumps({
                "success": False,
                "error": f"批次不存在: {batch_id}"
            }, ensure_ascii=False)
        
        # 实时统计任务状态
        stats = session.query(
            TaskQueue.status,
            func.count(TaskQueue.id)
        ).filter(
            TaskQueue.batch_id == batch_id
        ).group_by(TaskQueue.status).all()
        
        status_counts = {s: 0 for s in ["pending", "queued", "running", "completed", "failed", "cancelled"]}
        for status, count in stats:
            status_counts[status] = count
        
        total = sum(status_counts.values())
        completed = status_counts["completed"]
        
        return json.dumps({
            "success": True,
            "batch_id": batch_id,
            "name": batch.name,
            "status": batch.status,
            "progress": {
                "total": total,
                "pending": status_counts["pending"] + status_counts["queued"],
                "running": status_counts["running"],
                "completed": completed,
                "failed": status_counts["failed"],
                "cancelled": status_counts["cancelled"],
                "percentage": round(completed / total * 100) if total > 0 else 0,
            },
            "created_at": batch.created_at.isoformat() if batch.created_at else None,
            "started_at": batch.started_at.isoformat() if batch.started_at else None,
        }, ensure_ascii=False)
        
    finally:
        session.close()


@tool
def get_queue_stats(project_id: str = "") -> str:
    """
    获取队列统计信息
    
    Args:
        project_id: 按项目筛选 (可选，为空则统计全部)
    
    Returns:
        JSON 格式的队列统计，包含各状态任务数、今日统计等
    """
    session = _get_session()
    try:
        query = session.query(TaskQueue)
        if project_id:
            query = query.filter(TaskQueue.project_id == project_id)
        
        # 按状态统计
        status_stats = query.with_entities(
            TaskQueue.status,
            func.count(TaskQueue.id)
        ).group_by(TaskQueue.status).all()
        
        status_counts = dict(status_stats)
        
        # 按类型统计
        type_stats = query.with_entities(
            TaskQueue.task_type,
            func.count(TaskQueue.id)
        ).group_by(TaskQueue.task_type).all()
        
        type_counts = dict(type_stats)
        
        # 今日统计
        today = datetime.combine(date.today(), datetime.min.time())
        today_query = query.filter(TaskQueue.created_at >= today)
        
        today_total = today_query.count()
        today_completed = today_query.filter(TaskQueue.status == "completed").count()
        today_failed = today_query.filter(TaskQueue.status == "failed").count()
        
        return json.dumps({
            "success": True,
            "queue_length": status_counts.get("pending", 0) + status_counts.get("queued", 0),
            "running_count": status_counts.get("running", 0),
            "by_status": status_counts,
            "by_type": type_counts,
            "today": {
                "submitted": today_total,
                "completed": today_completed,
                "failed": today_failed,
            }
        }, ensure_ascii=False)
        
    finally:
        session.close()


# ============================================================================
#                              任务更新
# ============================================================================

@tool
def update_task_status(
    task_id: str,
    status: str,
    error_message: str = "",
    output_result: str = "",
) -> str:
    """
    更新任务状态
    
    Args:
        task_id: 任务ID
        status: 新状态 - "queued" / "running" / "completed" / "failed" / "cancelled"
        error_message: 错误信息，状态为 failed 时使用 (可选)
        output_result: 输出结果 JSON 字符串，状态为 completed 时使用 (可选)
    
    Returns:
        JSON 格式结果
    """
    session = _get_session()
    try:
        task = session.query(TaskQueue).filter(TaskQueue.id == task_id).first()
        
        if not task:
            return json.dumps({
                "success": False,
                "error": f"任务不存在: {task_id}"
            }, ensure_ascii=False)
        
        valid_statuses = ["pending", "queued", "running", "completed", "failed", "cancelled"]
        if status not in valid_statuses:
            return json.dumps({
                "success": False,
                "error": f"无效状态: {status}，有效值: {valid_statuses}"
            }, ensure_ascii=False)
        
        old_status = task.status
        task.status = status
        
        # 更新时间戳
        now = datetime.utcnow()
        if status == "queued" and not task.queued_at:
            task.queued_at = now
        elif status == "running" and not task.started_at:
            task.started_at = now
        elif status in ["completed", "failed", "cancelled"]:
            task.completed_at = now
        
        # 更新错误信息
        if error_message:
            task.error_message = error_message
        
        # 更新输出结果
        if output_result:
            task.output_result = output_result
        
        # 先 flush 确保任务状态已写入，再更新批次统计
        session.flush()
        
        # 同步更新批次统计
        if task.batch_id:
            _update_batch_stats(session, task.batch_id)
        
        session.commit()
        
        return json.dumps({
            "success": True,
            "task_id": task_id,
            "old_status": old_status,
            "new_status": status,
            "message": f"任务状态已更新: {old_status} -> {status}"
        }, ensure_ascii=False)
        
    except Exception as e:
        session.rollback()
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)
    finally:
        session.close()


@tool
def retry_task(task_id: str) -> str:
    """
    重试失败的任务
    
    Args:
        task_id: 任务ID
    
    Returns:
        JSON 格式结果
    """
    session = _get_session()
    try:
        task = session.query(TaskQueue).filter(TaskQueue.id == task_id).first()
        
        if not task:
            return json.dumps({
                "success": False,
                "error": f"任务不存在: {task_id}"
            }, ensure_ascii=False)
        
        if task.status != "failed":
            return json.dumps({
                "success": False,
                "error": f"只能重试失败的任务，当前状态: {task.status}"
            }, ensure_ascii=False)
        
        if task.retry_count >= task.max_retries:
            return json.dumps({
                "success": False,
                "error": f"已达到最大重试次数: {task.max_retries}"
            }, ensure_ascii=False)
        
        task.status = "pending"
        task.retry_count += 1
        task.error_message = None
        task.started_at = None
        task.completed_at = None
        
        if task.batch_id:
            _update_batch_stats(session, task.batch_id)
        
        session.commit()
        
        return json.dumps({
            "success": True,
            "task_id": task_id,
            "retry_count": task.retry_count,
            "message": f"任务已重新入队，第 {task.retry_count} 次重试"
        }, ensure_ascii=False)
        
    except Exception as e:
        session.rollback()
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)
    finally:
        session.close()


# ============================================================================
#                              任务取消/删除
# ============================================================================

@tool
def cancel_task(task_id: str) -> str:
    """
    取消任务
    
    同时会更新关联的素材（ProjectAsset）状态为 failed，
    并标注错误信息为"任务已取消"。
    
    Args:
        task_id: 任务ID
    
    Returns:
        JSON 格式结果
    """
    session = _get_session()
    try:
        task = session.query(TaskQueue).filter(TaskQueue.id == task_id).first()
        
        if not task:
            return json.dumps({
                "success": False,
                "error": f"任务不存在: {task_id}"
            }, ensure_ascii=False)
        
        if task.status in ["completed", "cancelled"]:
            return json.dumps({
                "success": False,
                "error": f"任务状态为 {task.status}，无法取消"
            }, ensure_ascii=False)
        
        old_status = task.status
        task.status = "cancelled"
        task.completed_at = datetime.utcnow()
        
        # 同步更新关联的素材状态
        asset_id = None
        asset_updated = False
        if task.input_params:
            try:
                input_params = json.loads(task.input_params)
                asset_id = input_params.get("asset_id")
            except json.JSONDecodeError:
                pass
        
        if asset_id:
            # 更新关联的 ProjectAsset 状态为 failed（cancelled 不在支持列表中）
            asset = session.query(ProjectAsset).filter(
                ProjectAsset.id == asset_id
            ).first()
            if asset and asset.status in ["pending", "generating"]:
                asset.status = "failed"
                asset.error_message = "任务已取消"
                asset_updated = True
        
        if task.batch_id:
            _update_batch_stats(session, task.batch_id)
        
        session.commit()
        
        result = {
            "success": True,
            "task_id": task_id,
            "old_status": old_status,
            "message": "任务已取消"
        }
        if asset_updated:
            result["asset_id"] = asset_id
            result["asset_status"] = "failed"
        
        return json.dumps(result, ensure_ascii=False)
        
    except Exception as e:
        session.rollback()
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)
    finally:
        session.close()


@tool
def cancel_batch(batch_id: str) -> str:
    """
    取消整个批次的所有待执行任务
    
    同时会更新关联的素材（ProjectAsset）状态为 failed，
    并标注错误信息为"任务已取消"。
    
    Args:
        batch_id: 批次ID
    
    Returns:
        JSON 格式结果，包含取消的任务数
    """
    session = _get_session()
    try:
        batch = session.query(TaskBatch).filter(TaskBatch.id == batch_id).first()
        
        if not batch:
            return json.dumps({
                "success": False,
                "error": f"批次不存在: {batch_id}"
            }, ensure_ascii=False)
        
        # 获取待取消的任务列表，用于更新关联的素材
        tasks_to_cancel = session.query(TaskQueue).filter(
            TaskQueue.batch_id == batch_id,
            TaskQueue.status.in_(["pending", "queued"])
        ).all()
        
        # 收集需要更新的 asset_id
        asset_ids = []
        for task in tasks_to_cancel:
            if task.input_params:
                try:
                    input_params = json.loads(task.input_params)
                    asset_id = input_params.get("asset_id")
                    if asset_id:
                        asset_ids.append(asset_id)
                except json.JSONDecodeError:
                    pass
            # 更新任务状态
            task.status = "cancelled"
            task.completed_at = datetime.utcnow()
        
        cancelled_count = len(tasks_to_cancel)
        
        # 批量更新关联的素材状态
        assets_updated = 0
        if asset_ids:
            assets_updated = session.query(ProjectAsset).filter(
                ProjectAsset.id.in_(asset_ids),
                ProjectAsset.status.in_(["pending", "generating"])
            ).update(
                {"status": "failed", "error_message": "任务已取消"},
                synchronize_session=False
            )
        
        # 更新批次状态
        batch.status = "cancelled"
        batch.completed_at = datetime.utcnow()
        _update_batch_stats(session, batch_id)
        
        session.commit()
        
        return json.dumps({
            "success": True,
            "batch_id": batch_id,
            "cancelled_count": cancelled_count,
            "assets_updated": assets_updated,
            "message": f"批次已取消，共取消 {cancelled_count} 个任务，更新 {assets_updated} 个素材状态"
        }, ensure_ascii=False)
        
    except Exception as e:
        session.rollback()
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)
    finally:
        session.close()


@tool
def delete_task(task_id: str) -> str:
    """
    删除任务（仅限已完成/已取消/已失败的任务）
    
    Args:
        task_id: 任务ID
    
    Returns:
        JSON 格式结果
    """
    session = _get_session()
    try:
        task = session.query(TaskQueue).filter(TaskQueue.id == task_id).first()
        
        if not task:
            return json.dumps({
                "success": False,
                "error": f"任务不存在: {task_id}"
            }, ensure_ascii=False)
        
        if task.status not in ["completed", "cancelled", "failed"]:
            return json.dumps({
                "success": False,
                "error": f"只能删除已完成/已取消/已失败的任务，当前状态: {task.status}"
            }, ensure_ascii=False)
        
        session.delete(task)
        session.commit()
        
        return json.dumps({
            "success": True,
            "task_id": task_id,
            "message": "任务已删除"
        }, ensure_ascii=False)
        
    except Exception as e:
        session.rollback()
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)
    finally:
        session.close()


@tool
def delete_batch(batch_id: str, force: bool = False) -> str:
    """
    删除批次及其所有任务
    
    Args:
        batch_id: 批次ID
        force: 是否强制删除（包括未完成的任务）
    
    Returns:
        JSON 格式结果
    """
    session = _get_session()
    try:
        batch = session.query(TaskBatch).filter(TaskBatch.id == batch_id).first()
        
        if not batch:
            return json.dumps({
                "success": False,
                "error": f"批次不存在: {batch_id}"
            }, ensure_ascii=False)
        
        # 检查是否有运行中的任务
        if not force:
            running_count = session.query(TaskQueue).filter(
                TaskQueue.batch_id == batch_id,
                TaskQueue.status.in_(["pending", "queued", "running"])
            ).count()
            
            if running_count > 0:
                return json.dumps({
                    "success": False,
                    "error": f"批次中还有 {running_count} 个未完成的任务，使用 force=True 强制删除"
                }, ensure_ascii=False)
        
        # 删除所有任务
        deleted_count = session.query(TaskQueue).filter(
            TaskQueue.batch_id == batch_id
        ).delete(synchronize_session=False)
        
        # 删除批次
        session.delete(batch)
        session.commit()
        
        return json.dumps({
            "success": True,
            "batch_id": batch_id,
            "deleted_tasks": deleted_count,
            "message": f"批次已删除，共删除 {deleted_count} 个任务"
        }, ensure_ascii=False)
        
    except Exception as e:
        session.rollback()
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)
    finally:
        session.close()


# ============================================================================
#                              任务恢复 (Worker 启动时使用)
# ============================================================================

@tool
def recover_stale_tasks(
    stale_minutes: int = 5,
    task_type: str = "",
) -> str:
    """
    恢复服务重启前被中断的任务
    
    将 running/queued 状态超过指定时间的任务重置为 pending，
    以便 Worker 重新处理。
    
    Args:
        stale_minutes: 判定为"过期"的时间阈值（分钟），默认5分钟
        task_type: 任务类型筛选 - "image" / "video" (可选)
    
    Returns:
        JSON 格式结果: {"success": true, "recovered_count": 3}
    """
    from datetime import timedelta
    
    session = _get_session()
    try:
        stale_threshold = datetime.utcnow() - timedelta(minutes=stale_minutes)
        
        query = session.query(TaskQueue).filter(
            TaskQueue.status.in_(["running", "queued"]),
        )
        
        # 只恢复有时间戳且超时的任务，或者没有时间戳的任务（异常情况）
        query = query.filter(
            (TaskQueue.queued_at < stale_threshold) | 
            (TaskQueue.started_at < stale_threshold) |
            ((TaskQueue.queued_at.is_(None)) & (TaskQueue.started_at.is_(None)))
        )
        
        if task_type:
            query = query.filter(TaskQueue.task_type == task_type)
        
        # 获取要恢复的任务 ID 列表（用于日志）
        stale_tasks = query.all()
        task_ids = [t.id for t in stale_tasks]
        
        # 重置任务状态
        recovered_count = 0
        for task in stale_tasks:
            task.status = "pending"
            task.queued_at = None
            task.started_at = None
            task.error_message = None
            recovered_count += 1
            
            # 同步更新批次统计
            if task.batch_id:
                _update_batch_stats(session, task.batch_id)
        
        session.commit()
        
        return json.dumps({
            "success": True,
            "recovered_count": recovered_count,
            "task_ids": task_ids[:10],  # 最多返回10个ID
            "message": f"已恢复 {recovered_count} 个中断的任务"
        }, ensure_ascii=False)
        
    except Exception as e:
        session.rollback()
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)
    finally:
        session.close()


# ============================================================================
#                              获取待执行任务 (Worker 使用)
# ============================================================================

@tool
def fetch_next_task(task_type: str = "", limit: int = 1) -> str:
    """
    获取下一个待执行的任务（供 Worker 调用）
    
    自动将任务状态更新为 queued，防止重复获取。
    使用应用层锁确保 SQLite 环境下的互斥访问。
    
    Args:
        task_type: 任务类型筛选 - "image" / "video" (可选)
        limit: 获取数量，默认1
    
    Returns:
        JSON 格式的任务列表
    """
    # 使用锁确保只有一个线程能获取任务
    # SQLite 不支持 FOR UPDATE，必须用应用层锁
    with _fetch_lock:
        session = _get_session()
        try:
            query = session.query(TaskQueue).filter(
                TaskQueue.status == "pending"
            )
            
            if task_type:
                query = query.filter(TaskQueue.task_type == task_type)
            
            # 按优先级和创建时间排序
            tasks = query.order_by(
                TaskQueue.priority.asc(),
                TaskQueue.created_at.asc()
            ).limit(limit).all()
            
            if not tasks:
                return json.dumps({
                    "success": True,
                    "tasks": [],
                    "message": "没有待执行的任务"
                }, ensure_ascii=False)
            
            # 更新状态为 queued
            result_tasks = []
            for task in tasks:
                task.status = "queued"
                task.queued_at = datetime.utcnow()
                result_tasks.append(task.to_dict())
            
            session.commit()
            
            return json.dumps({
                "success": True,
                "count": len(result_tasks),
                "tasks": result_tasks
            }, ensure_ascii=False)
            
        except Exception as e:
            session.rollback()
            return json.dumps({
                "success": False,
                "error": str(e)
            }, ensure_ascii=False)
        finally:
            session.close()


# ============================================================================
#                              工具列表导出
# ============================================================================

QUEUE_TOOLS = [
    # 创建
    create_task,
    create_batch,
    # 查询
    get_task,
    list_tasks,
    get_batch,
    list_batches,
    get_batch_progress,
    get_queue_stats,
    # 更新
    update_task_status,
    retry_task,
    # 取消/删除
    cancel_task,
    cancel_batch,
    delete_task,
    delete_batch,
    # Worker 专用
    recover_stale_tasks,
    fetch_next_task,
]


# ============================================================================
#                      Worker 专用纯函数（不被 Phoenix 追踪）
# ============================================================================
# 这些函数供后台 Worker 直接调用，不带 @tool 装饰器，
# 避免被 Phoenix/OpenTelemetry 追踪，减少噪音日志

def fetch_next_task_raw(task_type: str = "", limit: int = 1) -> dict:
    """
    获取下一个待执行的任务（纯函数版本，不被追踪）
    
    返回 dict 而不是 JSON 字符串，供 Worker 直接使用
    """
    with _fetch_lock:
        session = _get_session()
        try:
            query = session.query(TaskQueue).filter(
                TaskQueue.status == "pending"
            )
            
            if task_type:
                query = query.filter(TaskQueue.task_type == task_type)
            
            tasks = query.order_by(
                TaskQueue.priority.asc(),
                TaskQueue.created_at.asc()
            ).limit(limit).all()
            
            if not tasks:
                return {"success": True, "tasks": [], "message": "没有待执行的任务"}
            
            result_tasks = []
            for task in tasks:
                task.status = "queued"
                task.queued_at = datetime.utcnow()
                result_tasks.append(task.to_dict())
            
            session.commit()
            return {"success": True, "count": len(result_tasks), "tasks": result_tasks}
            
        except Exception as e:
            session.rollback()
            return {"success": False, "error": str(e)}
        finally:
            session.close()


def list_tasks_raw(
    status: str = "",
    task_type: str = "",
    project_id: str = "",
    batch_id: str = "",
    limit: int = 50,
    offset: int = 0,
) -> dict:
    """
    查询任务列表（纯函数版本，不被追踪）
    
    返回 dict 而不是 JSON 字符串，供 Worker 直接使用
    """
    session = _get_session()
    try:
        query = session.query(TaskQueue)
        
        if status:
            query = query.filter(TaskQueue.status == status)
        if task_type:
            query = query.filter(TaskQueue.task_type == task_type)
        if project_id:
            query = query.filter(TaskQueue.project_id == project_id)
        if batch_id:
            query = query.filter(TaskQueue.batch_id == batch_id)
        
        query = query.order_by(TaskQueue.created_at.desc())
        
        total = query.count()
        tasks = query.offset(offset).limit(limit).all()
        
        return {
            "success": True,
            "total": total,
            "offset": offset,
            "limit": limit,
            "tasks": [t.to_dict() for t in tasks]
        }
        
    finally:
        session.close()


def update_task_status_raw(
    task_id: str,
    status: str,
    error_message: str = "",
    output_result: str = "",
) -> dict:
    """
    更新任务状态（纯函数版本，不被追踪）
    
    参数与 @tool 版本相同，返回 dict 而不是 JSON 字符串
    """
    session = _get_session()
    try:
        task = session.query(TaskQueue).filter(TaskQueue.id == task_id).first()
        
        if not task:
            return {"success": False, "error": f"任务不存在: {task_id}"}
        
        old_status = task.status
        task.status = status
        
        # 更新时间戳
        if status == "running" and old_status != "running":
            task.started_at = datetime.utcnow()
        elif status in ["completed", "failed", "cancelled"]:
            task.completed_at = datetime.utcnow()
        
        # 更新错误信息
        if error_message:
            task.error_message = error_message
        
        # 更新输出结果
        if output_result:
            try:
                task.output_result = json.loads(output_result) if isinstance(output_result, str) else output_result
            except:
                task.output_result = output_result
        
        session.commit()
        
        return {
            "success": True,
            "message": f"任务状态已更新: {old_status} -> {status}",
            "task": task.to_dict()
        }
        
    except Exception as e:
        session.rollback()
        return {"success": False, "error": str(e)}
    finally:
        session.close()


__all__ = [
    # 创建
    "create_task",
    "create_batch",
    # 查询
    "get_task",
    "list_tasks",
    "get_batch",
    "list_batches",
    "get_batch_progress",
    "get_queue_stats",
    # 更新
    "update_task_status",
    "retry_task",
    # 取消/删除
    "cancel_task",
    "cancel_batch",
    "delete_task",
    "delete_batch",
    # Worker 专用（带 @tool）
    "recover_stale_tasks",
    "fetch_next_task",
    # Worker 专用（纯函数，不被追踪）
    "fetch_next_task_raw",
    "list_tasks_raw",
    "update_task_status_raw",
    # 工具列表
    "QUEUE_TOOLS",
]

