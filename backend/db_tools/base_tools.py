# -*- coding: utf-8 -*-
"""
[TOOL] 核心基础设施

数据库连接、项目上下文管理
"""

import uuid
from typing import Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
from contextlib import contextmanager

from sqlalchemy.orm import Session

# 导入已有的数据库模型
from backend.models.project_db import (
    get_project_database,
    Project,
    ProjectMeta,
    StyleAnchor,
    Character,
    Prop,
    Scene,
    SceneCameraAngle,
    Shot,
    ShotCharacter,
    ShotProp,
    SceneCharacter,
    CharacterRelation,
    ProjectAsset,
    GenerationModel,
    StyleTemplate,
    PublicCharacter,
    PublicProp,
    PublicScene,
)


@dataclass
class ProjectContext:
    """项目上下文"""
    project_id: str       # UUID 字符串
    db_id: int            # 数据库主键 ID
    name: Optional[str] = None


# 模块级别的当前上下文
_current_context: Optional[ProjectContext] = None


def get_db_session() -> Session:
    """获取数据库会话"""
    db = get_project_database()
    return db.get_session()


@contextmanager
def db_session_scope():
    """数据库会话上下文管理器"""
    session = get_db_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def resolve_project_id(project_id: str) -> Optional[Tuple[int, str]]:
    """
    将 project_id (UUID) 解析为数据库 ID
    
    Returns:
        (db_id, name) 元组，不存在返回 None
    """
    session = get_db_session()
    try:
        project = session.query(Project).filter(
            Project.project_id == project_id
        ).first()
        return (project.id, project.name) if project else None
    finally:
        session.close()


def set_project_context(project_id: str) -> bool:
    """设置当前项目上下文"""
    global _current_context
    result = resolve_project_id(project_id)
    if result:
        db_id, name = result
        _current_context = ProjectContext(project_id=project_id, db_id=db_id, name=name)
        return True
    return False


def get_project_context() -> Optional[ProjectContext]:
    """获取当前项目上下文"""
    return _current_context


def get_current_db_id() -> Optional[int]:
    """获取当前项目的数据库 ID"""
    return _current_context.db_id if _current_context else None


def get_current_project_id() -> Optional[str]:
    """获取当前项目的 UUID"""
    return _current_context.project_id if _current_context else None


def generate_uuid() -> str:
    """生成 UUID"""
    return str(uuid.uuid4())


def now_iso() -> str:
    """当前时间 ISO 格式"""
    return datetime.now().isoformat()


def now_datetime() -> datetime:
    """当前时间"""
    return datetime.utcnow()


# 导出 ORM 模型供其他模块使用
__all__ = [
    # 上下文管理
    'ProjectContext',
    'set_project_context',
    'get_project_context',
    'get_current_db_id',
    'get_current_project_id',
    'get_db_session',
    'db_session_scope',
    'resolve_project_id',
    
    # 工具函数
    'generate_uuid',
    'now_iso',
    'now_datetime',
    
    # ORM 模型
    'Project',
    'ProjectMeta',
    'StyleAnchor',
    'Character',
    'Prop',
    'Scene',
    'Shot',
    'ShotCharacter',
    'ShotProp',
    'SceneCharacter',
    'CharacterRelation',
    'ProjectAsset',
    'GenerationModel',
    'StyleTemplate',
    'PublicCharacter',
    'PublicProp',
    'PublicScene',
]

