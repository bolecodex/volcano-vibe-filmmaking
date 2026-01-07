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
    # 1.5 Pro (最高质量)
    seedance_text_to_video,
    seedance_image_to_video,
    # 1.0 Pro (标准版)
    seedance_v1_pro_text_to_video,
    seedance_v1_pro_image_to_video,
    # 1.0 Pro Fast (快速版)
    seedance_fast_text_to_video,
    seedance_fast_image_to_video,
    # 1.0 Lite (参考图生视频)
    seedance_lite_reference_to_video,
    # 任务管理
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
    # Tools - 1.5 Pro
    "ALL_TOOLS",
    "SEEDANCE_VIDEO_TOOLS",
    "seedance_text_to_video",
    "seedance_image_to_video",
    # Tools - 1.0 Pro
    "seedance_v1_pro_text_to_video",
    "seedance_v1_pro_image_to_video",
    # Tools - 1.0 Pro Fast
    "seedance_fast_text_to_video",
    "seedance_fast_image_to_video",
    # Tools - 1.0 Lite
    "seedance_lite_reference_to_video",
    # Tools - 任务管理
    "seedance_query_task",
    "seedance_wait_for_task",
    # State
    "VideoGenState",
    "TaskRecord",
    "TaskStatus",
]

