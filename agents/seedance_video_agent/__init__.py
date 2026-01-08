# -*- coding: utf-8 -*-
"""
🎬 Seedance Video Agent

基于字节跳动 Seedance (即舞) 模型的视频生成 Agent

功能特性:
- 文生视频 (Text-to-Video)
- 图生视频 (Image-to-Video)
- 快速版模型 (Fast Models)
- 多参考图模式 (Reference-to-Video)

主要组件:
- VideoDirectorAgent: 视频生成包工头 (DeepAgent 版本，支持子Agent)
- run_shot_video_worker: 分镜视频生成 Worker
"""


from .tools import (
    ALL_TOOLS,
    SEEDANCE_VIDEO_TOOLS,
    SEEDANCE_SYNC_TOOLS,
    IMAGE_GENERATION_TOOLS,
    IMAGE_TO_VIDEO_WORKFLOW_TOOLS,
    # 图片生成工具
    seedream_text_to_image,
    flux_pro_text_to_image,
    # 1.5 Pro (最高质量)
    seedance_text_to_video,
    seedance_image_to_video,
    seedance_text_to_video_sync,
    seedance_image_to_video_sync,
    # 1.0 Pro (标准版)
    seedance_v1_pro_text_to_video,
    seedance_v1_pro_image_to_video,
    seedance_v1_pro_text_to_video_sync,
    seedance_v1_pro_image_to_video_sync,
    # 1.0 Pro Fast (快速版)
    seedance_fast_text_to_video,
    seedance_fast_image_to_video,
    seedance_fast_text_to_video_sync,
    seedance_fast_image_to_video_sync,
    # 1.0 Lite
    seedance_lite_text_to_video,
    seedance_lite_image_to_video,
    seedance_lite_reference_to_video,
    seedance_lite_text_to_video_sync,
    seedance_lite_image_to_video_sync,
    seedance_lite_reference_to_video_sync,
    # 任务管理
    seedance_query_task,
    seedance_wait_for_task,
)

# Director + Worker (包工头-子Agent架构)
from .director import (
    VideoDirectorAgent,
    create_video_director,
    DIRECTOR_TOOLS,
    DIRECTOR_SYSTEM_PROMPT,
    WORKER_TOOLS,
    WORKER_SYSTEM_PROMPT,
)
from .worker import (
    run_shot_video_worker,
    dispatch_shot_video,
)

__all__ = [
    # 工具集合
    "ALL_TOOLS",
    "SEEDANCE_VIDEO_TOOLS",
    "SEEDANCE_SYNC_TOOLS",
    "IMAGE_GENERATION_TOOLS",
    "IMAGE_TO_VIDEO_WORKFLOW_TOOLS",
    # 图片生成工具
    "seedream_text_to_image",
    "flux_pro_text_to_image",
    # Tools - 1.5 Pro
    "seedance_text_to_video",
    "seedance_image_to_video",
    "seedance_text_to_video_sync",
    "seedance_image_to_video_sync",
    # Tools - 1.0 Pro
    "seedance_v1_pro_text_to_video",
    "seedance_v1_pro_image_to_video",
    "seedance_v1_pro_text_to_video_sync",
    "seedance_v1_pro_image_to_video_sync",
    # Tools - 1.0 Pro Fast
    "seedance_fast_text_to_video",
    "seedance_fast_image_to_video",
    "seedance_fast_text_to_video_sync",
    "seedance_fast_image_to_video_sync",
    # Tools - 1.0 Lite
    "seedance_lite_text_to_video",
    "seedance_lite_image_to_video",
    "seedance_lite_reference_to_video",
    "seedance_lite_text_to_video_sync",
    "seedance_lite_image_to_video_sync",
    "seedance_lite_reference_to_video_sync",
    # Tools - 任务管理
    "seedance_query_task",
    "seedance_wait_for_task",
    # Director + Worker (包工头-子Agent架构)
    "VideoDirectorAgent",
    "create_video_director",
    "DIRECTOR_TOOLS",
    "DIRECTOR_SYSTEM_PROMPT",
    "WORKER_TOOLS",
    "WORKER_SYSTEM_PROMPT",
    "run_shot_video_worker",
    "dispatch_shot_video",
]
