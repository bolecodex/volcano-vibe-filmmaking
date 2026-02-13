# -*- coding: utf-8 -*-
"""
API 路由模块
"""
from fastapi import APIRouter

# 导入路由模块
from .projects import router as projects_router
from .llm_settings import router as llm_settings_router
from .public_library import router as public_library_router
from .novel_analyzer import router as novel_analyzer_router
from .characters import router as characters_router
from .scenes import router as scenes_router
from .shots import router as shots_router
from .novel_project import router as novel_project_router
from .queue import router as queue_router
from .assets import router as assets_router
from .notifications import router as notifications_router
from .media import router as media_router
from .settings import router as settings_router
from .character_library import router as character_library_router
from .files import router as files_router
from .drafts import router as drafts_router
from .public_character_agent import router as public_character_agent_router
from .public_library_agent import prop_agent_router, scene_agent_router
from .jianying_drafts import router as jianying_drafts_router
from .proxy import router as proxy_router
from .media_preprocess import router as media_preprocess_router
from .export import router as export_router
from .project_logs import router as project_logs_router

# TTS Agent 路由（注意：该路由已在内部定义了 /api/tts 前缀，需要特殊处理）
from backend.doubao_tts_v2.tts_router import router as tts_router

# 创建主路由
api_router = APIRouter()

# 注册子路由
api_router.include_router(projects_router, prefix="/projects", tags=["项目管理"])
api_router.include_router(llm_settings_router, prefix="/llm/settings", tags=["LLM 设置"])
api_router.include_router(public_library_router, prefix="/public-library", tags=["公共资源库"])
api_router.include_router(novel_analyzer_router, prefix="/novel-analyzer", tags=["小说分析"])
api_router.include_router(novel_project_router, prefix="/novel-project", tags=["项目助手"])
api_router.include_router(queue_router, prefix="/queue", tags=["任务队列"])
api_router.include_router(assets_router, prefix="/assets", tags=["素材生成"])
api_router.include_router(notifications_router, prefix="/notifications", tags=["消息通知"])
api_router.include_router(media_router, prefix="/media", tags=["统一媒体生成"])
api_router.include_router(settings_router, tags=["系统配置"])
api_router.include_router(character_library_router, prefix="/character-library", tags=["角色库"])
api_router.include_router(files_router, tags=["文件服务"])
api_router.include_router(drafts_router, prefix="/drafts", tags=["剪辑草稿"])
api_router.include_router(jianying_drafts_router, prefix="/jianying-drafts", tags=["剪映草稿"])
api_router.include_router(public_character_agent_router, prefix="/public-character-agent", tags=["公共角色库助手"])
api_router.include_router(prop_agent_router, prefix="/public-prop-agent", tags=["公共道具库助手"])
api_router.include_router(scene_agent_router, prefix="/public-scene-agent", tags=["公共场景库助手"])
api_router.include_router(proxy_router, prefix="/proxy", tags=["代理视频"])
api_router.include_router(media_preprocess_router, prefix="/media-preprocess", tags=["媒体预处理"])
api_router.include_router(export_router, prefix="/export", tags=["视频导出"])
api_router.include_router(project_logs_router, prefix="/projects", tags=["项目日志"])
api_router.include_router(tts_router, prefix="/tts", tags=["TTS Agent"])

# 角色、场景、分镜管理
# 注意：这些路由包含 /projects/{project_id}/... 和独立路由 /characters/..., /scenes/..., /shots/...
api_router.include_router(characters_router, prefix="/projects", tags=["角色管理"])
api_router.include_router(characters_router, tags=["角色管理"])  # 独立路由 /characters/{id}
api_router.include_router(scenes_router, prefix="/projects", tags=["场景管理"])
api_router.include_router(scenes_router, tags=["场景管理"])  # 独立路由 /scenes/{id}
api_router.include_router(shots_router, prefix="/projects", tags=["分镜管理"])
api_router.include_router(shots_router, tags=["分镜管理"])  # 独立路由 /shots/{id}

# TODO: 以下模块待实现
# from .analysis_storage import router as analysis_storage_router
# from .character_creator import router as character_creator_router

__all__ = ["api_router"]
