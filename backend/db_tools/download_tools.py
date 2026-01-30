# -*- coding: utf-8 -*-
"""
[DL] 下载任务队列工具

提供下载任务的增删改查操作，供 LangChain Agent 和 API 层统一调用。

工具列表:
- create_download_task: 创建下载任务
- create_download_batch: 批量创建下载任务
- get_download_task: 获取下载任务详情
- list_download_tasks: 查询下载任务列表
- update_download_status: 更新下载状态
- update_download_result: 更新下载结果
- fetch_next_download: 获取待执行的下载任务 (Worker 使用)
- retry_download: 重试失败的下载
- cancel_download: 取消下载任务
"""

import json
import uuid
import threading
from datetime import datetime
from typing import Optional, List, Dict, Any

from langchain_core.tools import tool
from sqlalchemy import func, and_, or_

from backend.models.project_db import (
    get_project_database,
    TaskQueue,
)

# 模块级别锁，用于 SQLite 环境下的任务获取互斥
# SQLite 不支持 FOR UPDATE SKIP LOCKED，需要应用层锁
_fetch_lock = threading.Lock()


def _get_session():
    """获取数据库会话"""
    return get_project_database().get_session()


# ============================================================================
#                              下载任务创建
# ============================================================================

@tool
def create_download_task(
    url: str,
    media_type: str = "image",
    project_id: str = "",
    entity_type: str = "",
    entity_id: int = 0,
    asset_id: str = "",
    filename: str = "",
    expected_size: int = 0,
    checksum: str = "",
    priority: int = 5,
    camera_angle_id: int = 0,
) -> str:
    """
    创建下载任务

    Args:
        url: 远程文件 URL
        media_type: 媒体类型 (image/video/audio)
        project_id: 项目 ID
        entity_type: 实体类型 (character/scene/shot)
        entity_id: 实体 ID
        asset_id: 素材 ID
        filename: 自定义文件名
        expected_size: 预期文件大小（字节）
        checksum: 校验和 (sha256:xxx)
        priority: 优先级 1-10，越小越优先
        camera_angle_id: 场景角度图 ID（用于下载完成后更新角度图）

    Returns:
        JSON 字符串，包含任务 ID
    """
    session = _get_session()
    try:
        task_id = str(uuid.uuid4())

        # 构建输入参数
        input_params = {
            "url": url,
            "media_type": media_type,
            "filename": filename if filename else None,
            "expected_size": expected_size if expected_size > 0 else None,
            "checksum": checksum if checksum else None,
            "asset_id": asset_id if asset_id else None,
            "camera_angle_id": camera_angle_id if camera_angle_id else None,
        }

        task = TaskQueue(
            id=task_id,
            task_type="download",
            task_subtype=media_type,
            priority=priority,
            status="pending",
            project_id=project_id if project_id else None,
            entity_type=entity_type if entity_type else None,
            entity_id=entity_id if entity_id > 0 else None,
            input_params=json.dumps(input_params, ensure_ascii=False),
            created_at=datetime.utcnow(),
        )

        session.add(task)
        session.commit()

        return json.dumps({
            "success": True,
            "task_id": task_id,
            "message": f"下载任务已创建: {task_id}"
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
def create_download_batch(
    downloads: str,
    batch_name: str = "",
    project_id: str = "",
    priority: int = 5,
) -> str:
    """
    批量创建下载任务

    Args:
        downloads: JSON 数组，每个元素包含 url, media_type, entity_type, entity_id, asset_id 等
        batch_name: 批次名称
        project_id: 项目 ID
        priority: 优先级

    Returns:
        JSON 字符串，包含批次 ID 和任务 ID 列表
    """
    session = _get_session()
    try:
        download_list = json.loads(downloads)
        if not download_list:
            return json.dumps({
                "success": False,
                "error": "下载列表为空"
            }, ensure_ascii=False)

        batch_id = str(uuid.uuid4())
        task_ids = []

        for idx, item in enumerate(download_list):
            task_id = str(uuid.uuid4())

            input_params = {
                "url": item.get("url"),
                "media_type": item.get("media_type", "image"),
                "filename": item.get("filename"),
                "expected_size": item.get("expected_size"),
                "checksum": item.get("checksum"),
                "asset_id": item.get("asset_id"),
            }

            task = TaskQueue(
                id=task_id,
                task_type="download",
                task_subtype=item.get("media_type", "image"),
                priority=priority,
                status="pending",
                project_id=project_id if project_id else None,
                entity_type=item.get("entity_type"),
                entity_id=item.get("entity_id"),
                input_params=json.dumps(input_params, ensure_ascii=False),
                batch_id=batch_id,
                batch_index=idx,
                created_at=datetime.utcnow(),
            )

            session.add(task)
            task_ids.append(task_id)

        session.commit()

        return json.dumps({
            "success": True,
            "batch_id": batch_id,
            "task_ids": task_ids,
            "total_count": len(task_ids),
            "message": f"已创建 {len(task_ids)} 个下载任务"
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
#                              下载任务查询
# ============================================================================

@tool
def get_download_task(task_id: str) -> str:
    """
    获取下载任务详情

    Args:
        task_id: 任务 ID

    Returns:
        JSON 字符串，包含任务详情
    """
    session = _get_session()
    try:
        task = session.query(TaskQueue).filter(
            TaskQueue.id == task_id,
            TaskQueue.task_type == "download"
        ).first()

        if not task:
            return json.dumps({
                "success": False,
                "error": f"下载任务不存在: {task_id}"
            }, ensure_ascii=False)

        result = task.to_dict()

        # 解析输入输出参数
        if task.input_params:
            result["input_params"] = json.loads(task.input_params)
        if task.output_result:
            result["output_result"] = json.loads(task.output_result)

        return json.dumps({
            "success": True,
            "task": result
        }, ensure_ascii=False)

    finally:
        session.close()


@tool
def list_download_tasks(
    project_id: str = "",
    status: str = "",
    media_type: str = "",
    batch_id: str = "",
    limit: int = 50,
    offset: int = 0,
) -> str:
    """
    查询下载任务列表

    Args:
        project_id: 按项目筛选
        status: 按状态筛选 (pending/running/completed/failed)
        media_type: 按媒体类型筛选 (image/video/audio)
        batch_id: 按批次筛选
        limit: 返回数量限制
        offset: 分页偏移

    Returns:
        JSON 字符串，包含任务列表
    """
    session = _get_session()
    try:
        query = session.query(TaskQueue).filter(
            TaskQueue.task_type == "download"
        )

        if project_id:
            query = query.filter(TaskQueue.project_id == project_id)
        if status:
            query = query.filter(TaskQueue.status == status)
        if media_type:
            query = query.filter(TaskQueue.task_subtype == media_type)
        if batch_id:
            query = query.filter(TaskQueue.batch_id == batch_id)

        total = query.count()
        tasks = query.order_by(
            TaskQueue.priority.asc(),
            TaskQueue.created_at.desc()
        ).offset(offset).limit(limit).all()

        task_list = []
        for task in tasks:
            item = task.to_dict()
            if task.input_params:
                item["input_params"] = json.loads(task.input_params)
            if task.output_result:
                item["output_result"] = json.loads(task.output_result)
            task_list.append(item)

        return json.dumps({
            "success": True,
            "tasks": task_list,
            "total": total,
            "limit": limit,
            "offset": offset
        }, ensure_ascii=False)

    finally:
        session.close()


# ============================================================================
#                              下载任务更新
# ============================================================================

@tool
def update_download_status(
    task_id: str,
    status: str,
    progress: float = 0.0,
    error_message: str = "",
) -> str:
    """
    更新下载任务状态

    Args:
        task_id: 任务 ID
        status: 新状态 (pending/running/completed/failed/cancelled)
        progress: 下载进度 (0.0-1.0)
        error_message: 错误信息（失败时）

    Returns:
        JSON 字符串
    """
    session = _get_session()
    try:
        task = session.query(TaskQueue).filter(
            TaskQueue.id == task_id,
            TaskQueue.task_type == "download"
        ).first()

        if not task:
            return json.dumps({
                "success": False,
                "error": f"下载任务不存在: {task_id}"
            }, ensure_ascii=False)

        old_status = task.status
        task.status = status

        # 更新时间戳
        if status == "running" and not task.started_at:
            task.started_at = datetime.utcnow()
        elif status in ["completed", "failed", "cancelled"]:
            task.completed_at = datetime.utcnow()

        # 更新错误信息
        if error_message:
            task.error_message = error_message

        # 更新输出结果中的进度
        output = json.loads(task.output_result) if task.output_result else {}
        output["progress"] = progress
        task.output_result = json.dumps(output, ensure_ascii=False)

        session.commit()

        return json.dumps({
            "success": True,
            "task_id": task_id,
            "old_status": old_status,
            "new_status": status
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
def update_download_result(
    task_id: str,
    local_path: str,
    thumbnail_path: str = "",
    file_size: int = 0,
    duration: float = 0.0,
    width: int = 0,
    height: int = 0,
) -> str:
    """
    更新下载结果

    Args:
        task_id: 任务 ID
        local_path: 本地文件路径
        thumbnail_path: 缩略图路径
        file_size: 文件大小（字节）
        duration: 时长（秒，视频/音频）
        width: 宽度（像素，图片/视频）
        height: 高度（像素，图片/视频）

    Returns:
        JSON 字符串
    """
    session = _get_session()
    try:
        task = session.query(TaskQueue).filter(
            TaskQueue.id == task_id,
            TaskQueue.task_type == "download"
        ).first()

        if not task:
            return json.dumps({
                "success": False,
                "error": f"下载任务不存在: {task_id}"
            }, ensure_ascii=False)

        # 构建输出结果
        output = {
            "local_path": local_path,
            "thumbnail_path": thumbnail_path if thumbnail_path else None,
            "file_size": file_size if file_size > 0 else None,
            "progress": 1.0,
        }

        if duration > 0:
            output["duration"] = duration
        if width > 0:
            output["width"] = width
        if height > 0:
            output["height"] = height

        task.output_result = json.dumps(output, ensure_ascii=False)
        task.status = "completed"
        task.completed_at = datetime.utcnow()

        session.commit()

        return json.dumps({
            "success": True,
            "task_id": task_id,
            "local_path": local_path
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
#                              Worker 专用
# ============================================================================

def fetch_next_download(media_type: str = "") -> Optional[Dict[str, Any]]:
    """
    获取下一个待执行的下载任务（非 @tool 装饰器，Worker 内部使用）
    
    使用应用层锁确保 SQLite 环境下的互斥访问，防止多个 worker 同时获取同一任务。

    Args:
        media_type: 可选，按媒体类型筛选

    Returns:
        任务字典，或 None
    """
    # 使用锁确保只有一个线程能获取任务
    # SQLite 不支持 FOR UPDATE SKIP LOCKED，必须用应用层锁
    with _fetch_lock:
        session = _get_session()
        try:
            query = session.query(TaskQueue).filter(
                TaskQueue.task_type == "download",
                TaskQueue.status.in_(["pending", "queued"])
            )

            if media_type:
                query = query.filter(TaskQueue.task_subtype == media_type)

            task = query.order_by(
                TaskQueue.priority.asc(),
                TaskQueue.created_at.asc()
            ).first()

            if not task:
                return None

            # 更新状态为 running
            task.status = "running"
            task.started_at = datetime.utcnow()
            session.commit()

            result = task.to_dict()
            if task.input_params:
                result["input_params"] = json.loads(task.input_params)

            return result

        except Exception as e:
            session.rollback()
            return None
        finally:
            session.close()


def update_download_progress_internal(
    task_id: str,
    progress: float,
    downloaded_bytes: int,
    total_bytes: int
) -> bool:
    """
    更新下载进度（内部使用，不是 @tool）

    Args:
        task_id: 任务 ID
        progress: 进度 0.0-1.0
        downloaded_bytes: 已下载字节
        total_bytes: 总字节

    Returns:
        是否成功
    """
    session = _get_session()
    try:
        task = session.query(TaskQueue).filter(
            TaskQueue.id == task_id
        ).first()

        if not task:
            return False

        output = json.loads(task.output_result) if task.output_result else {}
        output["progress"] = progress
        output["downloaded_bytes"] = downloaded_bytes
        output["total_bytes"] = total_bytes
        task.output_result = json.dumps(output, ensure_ascii=False)

        session.commit()
        return True

    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def mark_download_failed(task_id: str, error_message: str) -> bool:
    """
    标记下载失败（内部使用）

    Args:
        task_id: 任务 ID
        error_message: 错误信息

    Returns:
        是否成功
    """
    session = _get_session()
    try:
        task = session.query(TaskQueue).filter(
            TaskQueue.id == task_id
        ).first()

        if not task:
            return False

        task.status = "failed"
        task.error_message = error_message
        task.completed_at = datetime.utcnow()
        task.retry_count = (task.retry_count or 0) + 1

        session.commit()
        return True

    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


def mark_download_completed(
    task_id: str,
    local_path: str,
    thumbnail_path: Optional[str] = None,
    file_size: int = 0
) -> bool:
    """
    标记下载完成（内部使用）

    Args:
        task_id: 任务 ID
        local_path: 本地路径
        thumbnail_path: 缩略图路径
        file_size: 文件大小

    Returns:
        是否成功
    """
    session = _get_session()
    try:
        task = session.query(TaskQueue).filter(
            TaskQueue.id == task_id
        ).first()

        if not task:
            return False

        output = json.loads(task.output_result) if task.output_result else {}
        output["local_path"] = local_path
        output["thumbnail_path"] = thumbnail_path
        output["file_size"] = file_size
        output["progress"] = 1.0

        task.output_result = json.dumps(output, ensure_ascii=False)
        task.status = "completed"
        task.completed_at = datetime.utcnow()

        session.commit()
        return True

    except Exception:
        session.rollback()
        return False
    finally:
        session.close()


# ============================================================================
#                              任务操作
# ============================================================================

@tool
def retry_download(task_id: str) -> str:
    """
    重试失败的下载任务

    Args:
        task_id: 任务 ID

    Returns:
        JSON 字符串
    """
    session = _get_session()
    try:
        task = session.query(TaskQueue).filter(
            TaskQueue.id == task_id,
            TaskQueue.task_type == "download",
            TaskQueue.status == "failed"
        ).first()

        if not task:
            return json.dumps({
                "success": False,
                "error": f"未找到失败的下载任务: {task_id}"
            }, ensure_ascii=False)

        if task.retry_count >= task.max_retries:
            return json.dumps({
                "success": False,
                "error": f"已达到最大重试次数: {task.max_retries}"
            }, ensure_ascii=False)

        task.status = "pending"
        task.error_message = None
        task.started_at = None
        task.completed_at = None

        session.commit()

        return json.dumps({
            "success": True,
            "task_id": task_id,
            "retry_count": task.retry_count,
            "message": "任务已重新入队"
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
def cancel_download(task_id: str) -> str:
    """
    取消下载任务

    Args:
        task_id: 任务 ID

    Returns:
        JSON 字符串
    """
    session = _get_session()
    try:
        task = session.query(TaskQueue).filter(
            TaskQueue.id == task_id,
            TaskQueue.task_type == "download",
            TaskQueue.status.in_(["pending", "queued", "running"])
        ).first()

        if not task:
            return json.dumps({
                "success": False,
                "error": f"未找到可取消的下载任务: {task_id}"
            }, ensure_ascii=False)

        task.status = "cancelled"
        task.completed_at = datetime.utcnow()

        session.commit()

        return json.dumps({
            "success": True,
            "task_id": task_id,
            "message": "任务已取消"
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
#                              工具导出
# ============================================================================

DOWNLOAD_TOOLS = [
    create_download_task,
    create_download_batch,
    get_download_task,
    list_download_tasks,
    update_download_status,
    update_download_result,
    retry_download,
    cancel_download,
]
