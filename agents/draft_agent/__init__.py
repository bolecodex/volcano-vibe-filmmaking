# -*- coding: utf-8 -*-
"""
🎬 DraftAgent - 剪映草稿编辑 Agent

功能:
- 创建空白剪映草稿
- 添加图片到草稿（支持动画、转场）
- 添加视频到草稿（支持遮罩、变速曲线、转场）
- 添加音频到草稿（支持音效、音量调节）
- 添加字幕到草稿（支持字体、颜色、描边、阴影、花字特效、动画）
- 添加特效和滤镜
- 添加关键帧动画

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
    ALL_TOOLS,
    # 草稿管理
    create_draft,
    load_draft,
    save_draft_to_tos,
    # 素材添加
    add_images_to_draft,
    add_videos_to_draft,
    add_audios_to_draft,
    add_captions_to_draft,
    add_effects_to_draft,
    add_filters_to_draft,
    add_keyframes_to_segment,
    # 辅助构建
    build_image_infos,
    build_video_infos,
    build_audio_infos,
    build_caption_infos,
    build_effect_infos,
    build_filter_infos,
)

from .prompts import SYSTEM_PROMPT

# 兼容旧名称
DRAFT_TOOLS = ALL_TOOLS

__all__ = [
    # Agent
    "DraftAgent",
    "create_draft_agent",
    "run_agent",
    "run_agent_stream",
    # Tools
    "ALL_TOOLS",
    "DRAFT_TOOLS",
    "create_draft",
    "load_draft",
    "save_draft_to_tos",
    "add_images_to_draft",
    "add_videos_to_draft",
    "add_audios_to_draft",
    "add_captions_to_draft",
    "add_effects_to_draft",
    "add_filters_to_draft",
    "add_keyframes_to_segment",
    "build_image_infos",
    "build_video_infos",
    "build_audio_infos",
    "build_caption_infos",
    "build_effect_infos",
    "build_filter_infos",
    # Prompts
    "SYSTEM_PROMPT",
]
