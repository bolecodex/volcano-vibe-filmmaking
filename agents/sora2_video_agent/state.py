# -*- coding: utf-8 -*-
"""
Sora2 Video Agent 状态定义
"""

from enum import Enum
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from datetime import datetime


class TaskStatus(str, Enum):
    """任务状态"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class TaskRecord:
    """任务记录"""
    task_id: str
    task_type: str  # text_to_video, image_to_video, remix, storyboard, character
    prompt: str
    status: TaskStatus = TaskStatus.PENDING
    model: str = "sora2-portrait-10s"
    style: Optional[str] = None
    result_url: Optional[str] = None
    error: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    extra_params: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "task_type": self.task_type,
            "prompt": self.prompt,
            "status": self.status.value,
            "model": self.model,
            "style": self.style,
            "result_url": self.result_url,
            "error": self.error,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "extra_params": self.extra_params,
        }


@dataclass
class VideoGenState:
    """视频生成状态"""
    session_id: str
    tasks: List[TaskRecord] = field(default_factory=list)
    current_task_id: Optional[str] = None
    last_video_url: Optional[str] = None
    last_remix_id: Optional[str] = None
    characters: Dict[str, str] = field(default_factory=dict)  # name -> char_id
    
    def add_task(self, task: TaskRecord):
        self.tasks.append(task)
        self.current_task_id = task.task_id
    
    def get_task(self, task_id: str) -> Optional[TaskRecord]:
        for task in self.tasks:
            if task.task_id == task_id:
                return task
        return None
    
    def update_task(self, task_id: str, **kwargs):
        task = self.get_task(task_id)
        if task:
            for key, value in kwargs.items():
                if hasattr(task, key):
                    setattr(task, key, value)
    
    def get_recent_tasks(self, limit: int = 5) -> List[TaskRecord]:
        return self.tasks[-limit:]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "tasks": [t.to_dict() for t in self.tasks],
            "current_task_id": self.current_task_id,
            "last_video_url": self.last_video_url,
            "last_remix_id": self.last_remix_id,
            "characters": self.characters,
        }
