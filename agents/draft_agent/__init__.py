# -*- coding: utf-8 -*-
"""
🎬 DraftAgent - 剪映草稿编辑 Agent

功能:
- 创建空白剪映草稿
- 添加图片到草稿（支持动画、转场）
- 添加视频到草稿（支持遮罩、变速曲线、转场）
- 添加音频到草稿（支持音效、音量调节）
- 添加字幕到草稿（支持字体、颜色、描边、阴影、花字特效、动画）

使用示例:
    from agents.draft_agent import DraftAgent
    
    # 创建 Agent
    agent = DraftAgent()
    
    # 对话式交互
    response = agent.chat("创建一个 1080x1920 的草稿")
    response = agent.chat("添加3张图片，时间分别是0-3秒、3-6秒、6-9秒")
"""

from .agent import (
    DraftAgent,
    create_draft_agent,
    run_agent,
    run_agent_stream,
)

from .tools import (
    DRAFT_TOOLS,
    create_draft,
    save_draft_to_tos,
    generate_timelines,
    build_image_infos,
    add_images_to_draft,
    build_video_infos,
    add_videos_to_draft,
    build_audio_infos,
    add_audios_to_draft,
    get_audio_timelines,
    build_caption_infos,
    add_captions_to_draft,
    build_effect_infos,
    add_effects_to_draft,
    build_keyframe_infos,
    add_keyframes_to_draft,
)

from .prompts import SYSTEM_PROMPT

__all__ = [
    # Agent
    "DraftAgent",
    "create_draft_agent",
    "run_agent",
    "run_agent_stream",
    # Tools
    "DRAFT_TOOLS",
    "create_draft",
    "save_draft_to_tos",
    "generate_timelines",
    "build_image_infos",
    "add_images_to_draft",
    "build_video_infos",
    "add_videos_to_draft",
    "build_audio_infos",
    "add_audios_to_draft",
    "get_audio_timelines",
    "build_caption_infos",
    "add_captions_to_draft",
    "build_effect_infos",
    "add_effects_to_draft",
    "build_keyframe_infos",
    "add_keyframes_to_draft",
    # Prompts
    "SYSTEM_PROMPT",
]
