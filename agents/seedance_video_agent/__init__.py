# -*- coding: utf-8 -*-
"""
🎬 Seedance Video Agent

基于字节跳动 Seedance (即舞) 模型的视频生成 Agent，支持多轮对话
"""

from .agent import (
    SeedanceVideoAgent,
    create_seedance_video_agent,
    run_agent,
    run_agent_stream,
)
from .tools import (
    ALL_TOOLS,
    SEEDANCE_VIDEO_TOOLS,
    seedance_text_to_video,
    seedance_image_to_video,
    seedance_fast_text_to_video,
    seedance_fast_image_to_video,
    seedance_query_task,
    seedance_wait_for_task,
)
from .state import VideoGenState, TaskRecord, TaskStatus

__all__ = [
    # Agent
    "SeedanceVideoAgent",
    "create_seedance_video_agent",
    "run_agent",
    "run_agent_stream",
    # Tools
    "ALL_TOOLS",
    "SEEDANCE_VIDEO_TOOLS",
    "seedance_text_to_video",
    "seedance_image_to_video",
    "seedance_fast_text_to_video",
    "seedance_fast_image_to_video",
    "seedance_query_task",
    "seedance_wait_for_task",
    # State
    "VideoGenState",
    "TaskRecord",
    "TaskStatus",
]
