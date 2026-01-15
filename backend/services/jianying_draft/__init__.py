# -*- coding: utf-8 -*-
"""
🎬 剪映草稿服务

基于 pyJianYingDraft 封装的剪映本地草稿操作服务
提供创建、编辑、保存剪映草稿的功能

使用示例:
    from backend.services.jianying_draft import (
        JianyingDraftService,
        create_jianying_draft_service,
        ImageInfo,
        VideoInfo,
        AudioInfo,
        TextInfo,
    )
    
    service = create_jianying_draft_service("/path/to/JianyingPro Drafts")
    service.create_draft("我的草稿", width=1920, height=1080)
    service.add_text(TextInfo(text="Hello", start=0, duration=3000000))
    service.save_draft()
"""

from .service import (
    JianyingDraftService,
    create_jianying_draft_service,
    get_jianying_draft_service,
    set_jianying_draft_folder,
    DRAFT_PATH_PLACEHOLDER,
)

from .models import (
    MediaInfo,
    ImageInfo,
    VideoInfo,
    AudioInfo,
    TextInfo,
    EffectInfo,
    FilterInfo,
    KeyframeInfo,
    SEC,
)

__all__ = [
    # 服务
    "JianyingDraftService",
    "create_jianying_draft_service",
    "get_jianying_draft_service",
    "set_jianying_draft_folder",
    # 常量
    "DRAFT_PATH_PLACEHOLDER",
    # 数据模型
    "MediaInfo",
    "ImageInfo",
    "VideoInfo",
    "AudioInfo",
    "TextInfo",
    "EffectInfo",
    "FilterInfo",
    "KeyframeInfo",
    "SEC",
]
