# -*- coding: utf-8 -*-
"""
Backend 数据模型模块

包含：
- project_db.py: 项目数据库 SQLAlchemy 模型 (v2.0)
- jianying_draft_models.py: 剪映草稿数据模型
"""

# 项目数据库模型 (v2.0)
from .project_db import (
    ProjectBase,
    StyleTemplate,
    PublicCharacter,
    PublicProp,
    PublicScene,
    Project,
    ProjectMeta,
    StyleAnchor,
    Character,
    Prop,
    Scene,
    Shot,
    ShotCharacter,
    ShotProp,
    SceneCharacter,
    CharacterRelation,
    ProjectAsset,
    GenerationModel,
    ProjectDatabase,
    get_project_database,
    get_project_db_session,
)

__all__ = [
    # 项目数据库模型 (v2.0)
    "ProjectBase",
    "StyleTemplate",
    "PublicCharacter",
    "PublicProp",
    "PublicScene",
    "Project",
    "ProjectMeta",
    "StyleAnchor",
    "Character",
    "Prop",
    "Scene",
    "Shot",
    "ShotCharacter",
    "ShotProp",
    "SceneCharacter",
    "CharacterRelation",
    "ProjectAsset",
    "GenerationModel",
    "ProjectDatabase",
    "get_project_database",
    "get_project_db_session",
]
