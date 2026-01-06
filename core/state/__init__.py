# -*- coding: utf-8 -*-
"""
状态管理模块

TODO: 实现 OutputManager 等状态管理功能
"""

from enum import Enum
from typing import Any, Dict, Optional


class ArtifactType(Enum):
    """产物类型"""
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    TEXT = "text"
    JSON = "json"


class OutputPhase(Enum):
    """输出阶段"""
    PENDING = "pending"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


class ReviewStatus(Enum):
    """审核状态"""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class OutputManager:
    """输出管理器（占位实现）"""
    
    def __init__(self):
        self.outputs: Dict[str, Any] = {}
    
    def add_output(self, key: str, value: Any):
        self.outputs[key] = value
    
    def get_output(self, key: str) -> Optional[Any]:
        return self.outputs.get(key)


__all__ = [
    "OutputManager",
    "ArtifactType",
    "OutputPhase",
    "ReviewStatus",
]

