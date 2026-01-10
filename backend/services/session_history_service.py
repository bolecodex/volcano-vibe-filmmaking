# -*- coding: utf-8 -*-
"""
会话历史服务

提供项目助手会话历史的持久化存储和查询功能。
会话记录保存为本地 JSON 文件。

存储结构:
- sessions/novel_project/{session_id}.json - 项目助手会话
"""

import os
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from pathlib import Path
from pydantic import BaseModel

# 会话存储目录
SESSIONS_BASE_DIR = Path(__file__).parent.parent.parent / "sessions"
NOVEL_PROJECT_SESSIONS_DIR = SESSIONS_BASE_DIR / "novel_project"


class ChatMessage(BaseModel):
    """聊天消息"""
    id: str
    role: str  # "user" | "assistant"
    content: str
    timestamp: str


class SessionInfo(BaseModel):
    """会话信息"""
    session_id: str
    analysis_id: str
    project_title: Optional[str] = None
    session_title: Optional[str] = None  # 会话标题，从首条用户消息生成
    created_at: str
    updated_at: str
    message_count: int
    last_message: Optional[str] = None
    is_active: bool = True


class SessionHistory(BaseModel):
    """完整会话历史"""
    session_id: str
    analysis_id: str
    project_title: Optional[str] = None
    session_title: Optional[str] = None  # 会话标题
    created_at: str
    updated_at: str
    messages: List[ChatMessage]
    is_active: bool = True


def _ensure_dir():
    """确保存储目录存在"""
    NOVEL_PROJECT_SESSIONS_DIR.mkdir(parents=True, exist_ok=True)


def _get_session_path(session_id: str) -> Path:
    """获取会话文件路径"""
    return NOVEL_PROJECT_SESSIONS_DIR / f"{session_id}.json"


def _load_session(session_id: str) -> Optional[Dict[str, Any]]:
    """加载会话数据"""
    path = _get_session_path(session_id)
    if not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _save_session(session_id: str, data: Dict[str, Any]):
    """保存会话数据"""
    _ensure_dir()
    path = _get_session_path(session_id)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ========== 公开接口 ==========

def create_session_history(
    session_id: str,
    analysis_id: str,
    project_title: Optional[str] = None,
    session_title: Optional[str] = None,
) -> SessionHistory:
    """
    创建新会话历史记录
    
    Args:
        session_id: 会话 ID
        analysis_id: 项目 UUID
        project_title: 项目标题
        session_title: 会话标题（可选，会自动从首条用户消息生成）
        
    Returns:
        SessionHistory 对象
    """
    now = datetime.now().isoformat()
    data = {
        "session_id": session_id,
        "analysis_id": analysis_id,
        "project_title": project_title,
        "session_title": session_title,
        "created_at": now,
        "updated_at": now,
        "messages": [],
        "is_active": True,
    }
    _save_session(session_id, data)
    return SessionHistory(**data)


def _generate_session_title(content: str) -> str:
    """
    从用户消息内容生成会话标题
    
    Args:
        content: 用户消息内容
        
    Returns:
        生成的会话标题（最多30个字符）
    """
    # 清理内容：去掉换行符和多余空格
    cleaned = " ".join(content.strip().split())
    
    # 截取前30个字符
    if len(cleaned) > 30:
        return cleaned[:30] + "..."
    return cleaned


def add_message(
    session_id: str,
    role: str,
    content: str,
    message_id: Optional[str] = None,
) -> Optional[ChatMessage]:
    """
    添加聊天消息到会话历史
    
    Args:
        session_id: 会话 ID
        role: 角色 (user/assistant)
        content: 消息内容
        message_id: 消息 ID（可选，自动生成）
        
    Returns:
        ChatMessage 对象，如果会话不存在返回 None
    """
    data = _load_session(session_id)
    if not data:
        return None
    
    now = datetime.now().isoformat()
    msg_id = message_id or f"{role}-{datetime.now().timestamp()}"
    
    message = {
        "id": msg_id,
        "role": role,
        "content": content,
        "timestamp": now,
    }
    
    # 如果是用户消息且没有会话标题，自动生成
    if role == "user" and not data.get("session_title"):
        data["session_title"] = _generate_session_title(content)
    
    data["messages"].append(message)
    data["updated_at"] = now
    
    _save_session(session_id, data)
    return ChatMessage(**message)


def get_session_history(session_id: str) -> Optional[SessionHistory]:
    """
    获取会话完整历史
    
    Args:
        session_id: 会话 ID
        
    Returns:
        SessionHistory 对象，如果不存在返回 None
    """
    data = _load_session(session_id)
    if not data:
        return None
    return SessionHistory(**data)


def list_sessions(
    analysis_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    include_empty: bool = False,
) -> List[SessionInfo]:
    """
    列出会话列表
    
    Args:
        analysis_id: 可选，按项目 UUID 过滤
        limit: 返回数量限制
        offset: 偏移量
        include_empty: 是否包含空会话（默认不包含）
        
    Returns:
        SessionInfo 列表（按更新时间倒序）
    """
    _ensure_dir()
    sessions = []
    
    for file in NOVEL_PROJECT_SESSIONS_DIR.glob("*.json"):
        try:
            with open(file, "r", encoding="utf-8") as f:
                data = json.load(f)
                
            # 过滤项目
            if analysis_id and data.get("analysis_id") != analysis_id:
                continue
            
            messages = data.get("messages", [])
            
            # 过滤空会话（没有消息的会话不返回）
            if not include_empty and len(messages) == 0:
                continue
                
            last_msg = messages[-1]["content"][:50] if messages else None
            
            sessions.append(SessionInfo(
                session_id=data["session_id"],
                analysis_id=data.get("analysis_id", ""),
                project_title=data.get("project_title"),
                session_title=data.get("session_title"),  # 会话标题
                created_at=data["created_at"],
                updated_at=data["updated_at"],
                message_count=len(messages),
                last_message=last_msg,
                is_active=data.get("is_active", True),
            ))
        except Exception:
            continue
    
    # 按更新时间倒序
    sessions.sort(key=lambda x: x.updated_at, reverse=True)
    
    # 分页
    return sessions[offset:offset + limit]


def delete_session_history(session_id: str) -> bool:
    """
    删除会话历史
    
    Args:
        session_id: 会话 ID
        
    Returns:
        是否删除成功
    """
    path = _get_session_path(session_id)
    if path.exists():
        try:
            path.unlink()
            return True
        except Exception:
            return False
    return False


def mark_session_inactive(session_id: str) -> bool:
    """
    标记会话为非活跃（不删除历史）
    
    Args:
        session_id: 会话 ID
        
    Returns:
        是否成功
    """
    data = _load_session(session_id)
    if not data:
        return False
    
    data["is_active"] = False
    data["updated_at"] = datetime.now().isoformat()
    _save_session(session_id, data)
    return True


def get_sessions_count(analysis_id: Optional[str] = None, include_empty: bool = False) -> int:
    """
    获取会话数量
    
    Args:
        analysis_id: 可选，按项目过滤
        include_empty: 是否包含空会话
        
    Returns:
        会话数量
    """
    return len(list_sessions(analysis_id=analysis_id, limit=10000, include_empty=include_empty))


def update_session_title(session_id: str, title: str) -> bool:
    """
    更新会话标题
    
    Args:
        session_id: 会话 ID
        title: 新标题
        
    Returns:
        是否成功
    """
    data = _load_session(session_id)
    if not data:
        return False
    
    data["session_title"] = title
    data["updated_at"] = datetime.now().isoformat()
    _save_session(session_id, data)
    return True


def reactivate_session(session_id: str) -> bool:
    """
    重新激活会话（允许继续对话）
    
    Args:
        session_id: 会话 ID
        
    Returns:
        是否成功
    """
    data = _load_session(session_id)
    if not data:
        return False
    
    data["is_active"] = True
    data["updated_at"] = datetime.now().isoformat()
    _save_session(session_id, data)
    return True


def cleanup_empty_sessions(analysis_id: Optional[str] = None) -> int:
    """
    清理空会话（删除没有消息的会话文件）
    
    Args:
        analysis_id: 可选，按项目过滤
        
    Returns:
        删除的会话数量
    """
    _ensure_dir()
    deleted_count = 0
    
    for file in NOVEL_PROJECT_SESSIONS_DIR.glob("*.json"):
        try:
            with open(file, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            # 过滤项目
            if analysis_id and data.get("analysis_id") != analysis_id:
                continue
            
            messages = data.get("messages", [])
            
            # 删除空会话
            if len(messages) == 0:
                file.unlink()
                deleted_count += 1
        except Exception:
            continue
    
    return deleted_count
