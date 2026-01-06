# -*- coding: utf-8 -*-
"""
🎬 Sora2 Video Agent

基于 Sora2 API 的视频生成 Agent，支持多轮对话
"""

from .agent import (
    Sora2VideoAgent,
    create_sora2_video_agent,
    run_agent,
    run_agent_stream,
)
from .tools import (
    ALL_TOOLS,
    SORA2_VIDEO_TOOLS,
    sora2_text_to_video,
    sora2_image_to_video,
    sora2_remix_video,
    sora2_storyboard_video,
    sora2_create_character,
    sora2_query_task,
    sora2_wait_for_task,
)
from .state import VideoGenState, TaskRecord, TaskStatus

__all__ = [
    # Agent
    "Sora2VideoAgent",
    "create_sora2_video_agent",
    "run_agent",
    "run_agent_stream",
    # Tools
    "ALL_TOOLS",
    "SORA2_VIDEO_TOOLS",
    "sora2_text_to_video",
    "sora2_image_to_video",
    "sora2_remix_video",
    "sora2_storyboard_video",
    "sora2_create_character",
    "sora2_query_task",
    "sora2_wait_for_task",
    # State
    "VideoGenState",
    "TaskRecord",
    "TaskStatus",
]
