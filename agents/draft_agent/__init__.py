# -*- coding: utf-8 -*-
"""
🎬 DraftAgent - 剪映草稿编辑 Agent

基于 pyJianYingDraft 实现，支持本地草稿编辑

使用示例:
    from agents.draft_agent import DraftAgent

    agent = DraftAgent(draft_folder="/path/to/JianyingPro Drafts")
    response = agent.chat("创建一个竖屏草稿，名字叫测试")
    response = agent.chat("添加3张图片，每张显示3秒")
"""

from .agent import (
    DraftAgent,
    create_draft_agent,
    run_agent,
    run_agent_stream,
)

from .tools import ALL_TOOLS, set_draft_folder
from .prompts import SYSTEM_PROMPT

# 草稿服务抽象层
from .draft_service import (
    BaseDraftService,
    PyJianYingDraftService,
    create_draft_service,
    # 数据类
    ImageInfo,
    VideoInfo,
    AudioInfo,
    TextInfo,
    EffectInfo,
    FilterInfo,
    KeyframeInfo,
)

__all__ = [
    # Agent
    "DraftAgent",
    "create_draft_agent",
    "run_agent",
    "run_agent_stream",
    "ALL_TOOLS",
    "SYSTEM_PROMPT",
    "set_draft_folder",
    # 草稿服务
    "BaseDraftService",
    "PyJianYingDraftService",
    "create_draft_service",
    # 数据类
    "ImageInfo",
    "VideoInfo",
    "AudioInfo",
    "TextInfo",
    "EffectInfo",
    "FilterInfo",
    "KeyframeInfo",
]
