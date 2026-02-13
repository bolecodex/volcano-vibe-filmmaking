# -*- coding: utf-8 -*-
"""
📋 项目日志 API

提供项目日志的持久化存储和查询接口。
日志在小说分析过程中自动保存到数据库，支持退出项目后再进入时恢复查看。
"""
from typing import Optional, List
from datetime import datetime

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from backend.db_tools.base_tools import get_db_session
from backend.models.project_db import ProjectLog

router = APIRouter()


# ============ Pydantic 模型 ============

class LogItem(BaseModel):
    """单条日志"""
    message: str = Field(..., description="日志消息内容")
    level: str = Field("info", description="日志级别: info/warning/error/success")
    timestamp: Optional[str] = Field(None, description="时间戳 ISO 格式")


class SaveLogsRequest(BaseModel):
    """批量保存日志请求"""
    logs: List[LogItem] = Field(..., description="日志列表")


# ============ API 端点 ============

@router.get("/{project_id}/logs", summary="获取项目日志")
async def get_project_logs(
    project_id: str,
    limit: int = Query(5000, ge=1, le=50000, description="返回数量限制"),
    offset: int = Query(0, ge=0, description="偏移量"),
):
    """
    获取项目的历史日志记录。
    
    - **project_id**: 项目 UUID
    - **limit**: 返回数量限制（默认5000）
    - **offset**: 偏移量（默认0）
    
    返回按时间正序排列的日志列表。
    """
    session = get_db_session()
    
    try:
        query = session.query(ProjectLog).filter(
            ProjectLog.project_id == project_id
        ).order_by(ProjectLog.created_at.asc())
        
        total = query.count()
        logs = query.offset(offset).limit(limit).all()
        
        return {
            "success": True,
            "data": {
                "logs": [log.to_dict() for log in logs],
                "total": total,
                "limit": limit,
                "offset": offset,
            }
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        session.close()


@router.delete("/{project_id}/logs", summary="清空项目日志")
async def clear_project_logs(project_id: str):
    """
    清空项目的所有日志记录。
    
    - **project_id**: 项目 UUID
    """
    session = get_db_session()
    
    try:
        deleted = session.query(ProjectLog).filter(
            ProjectLog.project_id == project_id
        ).delete()
        session.commit()
        
        return {
            "success": True,
            "data": {"deleted_count": deleted}
        }
    except Exception as e:
        session.rollback()
        return {"success": False, "error": str(e)}
    finally:
        session.close()


# ============ 工具函数（供后端内部使用） ============

def save_log_to_db(project_id: str, message: str, level: str = "info", timestamp: Optional[datetime] = None):
    """
    将单条日志保存到数据库（供 SSE 流式分析使用）。
    
    Args:
        project_id: 项目 UUID
        message: 日志消息
        level: 日志级别
        timestamp: 时间戳，默认当前时间
    """
    session = get_db_session()
    try:
        log_entry = ProjectLog(
            project_id=project_id,
            message=message,
            level=level,
            created_at=timestamp or datetime.utcnow(),
        )
        session.add(log_entry)
        session.commit()
    except Exception as e:
        session.rollback()
        # 日志保存失败不应影响主流程
        print(f"[ProjectLog] Failed to save log: {e}")
    finally:
        session.close()


def save_logs_batch_to_db(project_id: str, logs: list):
    """
    批量保存日志到数据库。
    
    Args:
        project_id: 项目 UUID
        logs: 日志列表，每项包含 message, level, timestamp
    """
    if not logs:
        return
    
    session = get_db_session()
    try:
        log_entries = []
        for log in logs:
            log_entries.append(ProjectLog(
                project_id=project_id,
                message=log.get("message", ""),
                level=log.get("level", "info"),
                created_at=datetime.fromisoformat(log["timestamp"]) if log.get("timestamp") else datetime.utcnow(),
            ))
        session.add_all(log_entries)
        session.commit()
    except Exception as e:
        session.rollback()
        print(f"[ProjectLog] Failed to batch save logs: {e}")
    finally:
        session.close()
