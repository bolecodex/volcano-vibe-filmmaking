# -*- coding: utf-8 -*-
"""
[IMG] 素材生成 API

提供角色/场景/道具/分镜的图片生成接口，支持单个和批量生成。

接口列表:
- POST /assets/images/character          - 单个角色生图
- POST /assets/images/characters/batch   - 批量角色生图
- POST /assets/images/scene              - 单个场景生图
- POST /assets/images/scenes/batch       - 批量场景生图
- POST /assets/images/prop               - 单个道具生图
- POST /assets/images/props/batch        - 批量道具生图
- POST /assets/images/shot               - 单个分镜生图
- POST /assets/images/shots/batch        - 批量分镜生图
- GET  /assets/images/character/{id}/history  - 角色历史图片
- GET  /assets/images/scene/{id}/history      - 场景历史图片
- GET  /assets/images/prop/{id}/history       - 道具历史图片
- GET  /assets/images/shot/{id}/history       - 分镜历史图片
- POST /assets/images/{type}/{id}/set-current - 设置当前版本
- GET  /assets/tasks/{task_id}           - 查询任务状态
- GET  /assets/tasks/stream              - SSE 订阅任务进度

重构说明 (2024-01):
- 所有 /assets/images/* 图片生成接口已重构为转发到统一媒体生成服务 (MediaService)
- 保持旧接口的请求/响应格式不变，确保向后兼容
- 内部统一使用 /api/media/generate 的实现逻辑
- 4 个单实体接口 + 4 个批量接口均已转发
"""

import json
import uuid
import asyncio
import shutil
import logging
from datetime import datetime
from pathlib import Path as FilePath
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Path, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

from backend.db_tools.queue_tools import (
    get_task,
    get_batch_progress,
)
from backend.db_tools.asset_tools import (
    get_asset,
    query_assets,
)
from backend.db_tools.base_tools import set_project_context
from backend.services.image_worker import get_image_worker

# === 统一媒体生成服务（新架构）===
from backend.services.media import (
    get_media_service,
    MediaGenerationRequest,
    MediaGenerationResult,
    GenerationMode,
    ExecutionMode,
    TaskStatus,
)

router = APIRouter()


# ============================================================================
#                              工具函数
# ============================================================================

def _get_best_image_url(asset) -> Optional[str]:
    """
    获取资产的最佳可用图片 URL。
    
    优先使用本地文件路径（不会过期），其次使用远程 URL（TOS 签名 URL 可能过期）。
    provider 层的 _process_image_urls() 已支持将本地路径自动转换为 base64 data URL。
    """
    import os
    # 优先使用本地文件（不会过期）
    if asset.file_path and os.path.isfile(asset.file_path):
        return asset.file_path
    # 回退到远程 URL
    return asset.file_url


# ============================================================================
#                              请求/响应模型
# ============================================================================

class ImageGenerateRequest(BaseModel):
    """单个图片生成请求基类"""
    prompt: str = Field(..., description="生成提示词")
    model: str = Field("seedream-5.0", description="模型: seedream-5.0, seedream-4.5 或 seedream-4.0")
    size: str = Field("2K", description="尺寸: 2K 或 4K")
    aspect_ratio: str = Field("", description="宽高比: 1:1, 16:9, 9:16, 4:3, 3:4 等（留空使用默认值）")
    sync: bool = Field(False, description="是否同步执行（直接返回结果，不走队列）")
    priority: int = Field(5, ge=1, le=10, description="优先级 1-10，越小越优先")


class CharacterImageRequest(ImageGenerateRequest):
    """角色图片生成请求"""
    character_id: int = Field(..., description="角色 ID")
    view_type: str = Field("front", description="视角: front/side/back/full_body")
    style_prompt: str = Field("", description="风格提示词（可选，会追加到 prompt）")


class SceneImageRequest(ImageGenerateRequest):
    """场景图片生成请求"""
    scene_id: int = Field(..., description="场景 ID")
    time_of_day: str = Field("", description="时间: day/night/sunset/dawn")
    weather: str = Field("", description="天气: sunny/rainy/cloudy/snowy")


class PropImageRequest(ImageGenerateRequest):
    """道具图片生成请求"""
    prop_id: int = Field(..., description="道具 ID")
    view_type: str = Field("front", description="视角: front/side/detail")


class ShotImageRequest(ImageGenerateRequest):
    """分镜图片生成请求"""
    shot_id: int = Field(..., description="分镜 ID")
    camera_angle: str = Field("", description="镜头角度（可选）")


class BatchImageRequest(BaseModel):
    """批量图片生成请求基类"""
    model: str = Field("seedream-5.0", description="模型")
    size: str = Field("2K", description="尺寸")
    aspect_ratio: str = Field("", description="宽高比（留空使用默认值）")
    priority: int = Field(5, ge=1, le=10, description="优先级")
    pending_only: bool = Field(True, description="是否只生成待生成状态的实体")


class BatchCharacterRequest(BatchImageRequest):
    """批量角色生图请求"""
    character_ids: List[int] = Field(default_factory=list, description="角色 ID 列表，为空则生成所有待生成角色")
    view_type: str = Field("front", description="视角")


class BatchSceneRequest(BatchImageRequest):
    """批量场景生图请求"""
    scene_ids: List[int] = Field(default_factory=list, description="场景 ID 列表")
    batch_type: str = Field("main_pending", description="批量类型: main_pending(生成缺失主图) | main_all(重绘所有主图) | angle_pending(生成缺失角度图) | angle_all(重绘所有角度图)")


class BatchPropRequest(BatchImageRequest):
    """批量道具生图请求"""
    prop_ids: List[int] = Field(default_factory=list, description="道具 ID 列表")


class BatchShotRequest(BatchImageRequest):
    """批量分镜生图请求"""
    shot_ids: List[int] = Field(default_factory=list, description="分镜 ID 列表，为空则生成所有")
    scene_ids: List[int] = Field(default_factory=list, description="按场景筛选（优先于 shot_ids）")


class TaskResponse(BaseModel):
    """任务响应"""
    success: bool
    task_id: str = ""
    asset_id: str = ""
    batch_id: str = ""
    message: str = ""


class ImageResultResponse(BaseModel):
    """图片生成结果响应（同步模式）"""
    success: bool
    asset_id: str = ""
    urls: List[str] = Field(default_factory=list)
    files: List[str] = Field(default_factory=list)
    model: str = ""
    model_version: str = ""
    error: str = ""


class BatchTaskResponse(BaseModel):
    """批量任务响应"""
    success: bool
    batch_id: str = ""
    total_count: int = 0
    task_ids: List[str] = Field(default_factory=list)
    message: str = ""


class ImageHistoryItem(BaseModel):
    """图片/视频历史记录项"""
    asset_id: str = Field(..., description="素材 ID")
    asset_type: Optional[str] = Field(None, description="素材类型: image/video")
    view_type: Optional[str] = Field(None, description="视角类型")
    status: str = Field(..., description="状态: pending/generating/completed/failed")
    is_current: bool = Field(False, description="是否为当前版本")
    file_path: Optional[str] = Field(None, description="本地文件路径")
    file_url: Optional[str] = Field(None, description="远程文件 URL")
    thumbnail_url: Optional[str] = Field(None, description="缩略图 URL（视频第一帧）")
    thumbnail_small: Optional[str] = Field(None, description="小缩略图路径")
    prompt_used: Optional[str] = Field(None, description="使用的提示词")
    model_id: Optional[str] = Field(None, description="使用的模型")
    generation_mode: Optional[str] = Field(None, description="生成模式")
    created_at: Optional[str] = Field(None, description="创建时间")
    updated_at: Optional[str] = Field(None, description="更新时间")


class ImageHistoryResponse(BaseModel):
    """图片历史列表响应"""
    success: bool
    entity_type: str = Field(..., description="实体类型")
    entity_id: int = Field(..., description="实体 ID")
    entity_name: Optional[str] = Field(None, description="实体名称")
    total: int = Field(0, description="总数量")
    current_count: int = Field(0, description="当前版本数量")
    completed_count: int = Field(0, description="已完成数量")
    images: List[ImageHistoryItem] = Field(default_factory=list)


# ============================================================================
#                              辅助函数
# ============================================================================

def _get_project_id_from_query(analysis_id: str = "") -> str:
    """从 analysis_id 获取 project_id"""
    return analysis_id


def _handle_single_generate_response(
    result: Dict[str, Any],
    sync: bool,
) -> Any:
    """统一处理单实体生成响应（旧 ImageService 格式）"""
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "生成失败"))
    
    if sync:
        return ImageResultResponse(
            success=True,
            asset_id=result.get("asset_id", ""),
            urls=result.get("urls", []),
            files=result.get("files", []),
            model=result.get("model", ""),
            model_version=result.get("model_version", ""),
        )
    
    return TaskResponse(
        success=True,
        task_id=result.get("task_id", ""),
        asset_id=result.get("asset_id", ""),
        message=result.get("message", "任务已创建"),
    )


def _convert_media_result_to_response(
    result: MediaGenerationResult,
    sync: bool,
) -> Any:
    """
    将 MediaGenerationResult 转换为旧接口响应格式
    
    统一转发层 - 保持旧接口的响应格式兼容
    """
    if not result.success:
        raise HTTPException(
            status_code=500, 
            detail=result.error_message or "生成失败"
        )
    
    if sync:
        # 同步模式：返回图片结果
        urls = [asset.url for asset in result.assets if asset.url]
        files = [asset.local_path for asset in result.assets if asset.local_path]
        
        return ImageResultResponse(
            success=True,
            asset_id=result.assets[0].id if result.assets else "",
            urls=urls,
            files=files,
            model=result.model.model_id if result.model else "",
            model_version="",
        )
    
    # 异步模式：返回任务信息
    return TaskResponse(
        success=True,
        task_id=result.task_id,
        asset_id="",  # 异步模式下暂时不返回 asset_id
        message="任务已创建，通过 SSE 订阅进度",
    )


def _handle_batch_generate_response(result: Dict[str, Any]) -> BatchTaskResponse:
    """统一处理批量生成响应"""
    if not result.get("success") and result.get("error"):
        raise HTTPException(status_code=500, detail=result.get("error"))
    
    return BatchTaskResponse(
        success=True,
        batch_id=result.get("batch_id", ""),
        total_count=result.get("total_count", 0),
        task_ids=result.get("task_ids", []),
        message=result.get("message", ""),
    )


def _create_batch_via_media_service(
    entity_type: str,
    entity_ids: Optional[List[int]],
    pending_only: bool,
    view_type: Optional[str],
    model: str,
    size: str,
    aspect_ratio: str,
    project_id: str,
    priority: int,
) -> Dict[str, Any]:
    """
    通过 MediaService 创建批量生成任务
    
    由于 MediaService 不直接支持批量，这里通过循环调用单个生成来实现。
    每个任务都会进入队列，由 Worker 异步处理。
    
    Returns:
        Dict 格式与旧 ImageService.generate_batch() 兼容
    """
    from backend.db_tools.base_tools import get_db_session, get_current_db_id
    from backend.models.project_db import Character, Scene, Shot, Prop, ProjectAsset
    
    if project_id:
        set_project_context(project_id)
    
    session = get_db_session()
    service = get_media_service()
    
    try:
        # 获取实体模型
        entity_models = {
            "character": Character,
            "scene": Scene,
            "shot": Shot,
            "prop": Prop,
        }
        
        model_class = entity_models.get(entity_type)
        if not model_class:
            return {"success": False, "error": f"不支持的实体类型: {entity_type}"}
        
        # 构建查询
        query = session.query(model_class).filter(model_class.is_visible == True)
        
        # 【关键】按项目 ID 筛选，确保只返回当前项目的实体
        db_id = get_current_db_id()
        if db_id:
            if entity_type == "shot":
                # Shot 没有直接的 project_id，需要通过 Scene 关联
                query = query.join(Scene, Shot.scene_id == Scene.id).filter(Scene.project_id == db_id)
            else:
                # Character, Scene, Prop 直接有 project_id
                query = query.filter(model_class.project_id == db_id)
        
        if entity_ids:
            query = query.filter(model_class.id.in_(entity_ids))
        
        entities = query.all()
        
        if not entities:
            return {
                "success": True,
                "batch_id": "",
                "total_count": 0,
                "task_ids": [],
                "message": f"没有找到需要生成的{entity_type}",
            }
        
        # 如果 pending_only，过滤掉已有完成素材的实体
        if pending_only:
            entity_ids_with_completed = set()
            for entity in entities:
                has_completed = session.query(ProjectAsset).filter(
                    ProjectAsset.owner_type == entity_type,
                    ProjectAsset.owner_id == entity.id,
                    ProjectAsset.asset_type == "image",
                    ProjectAsset.status == "completed",
                ).first() is not None
                
                if has_completed:
                    entity_ids_with_completed.add(entity.id)
            
            entities = [e for e in entities if e.id not in entity_ids_with_completed]
        
        if not entities:
            return {
                "success": True,
                "batch_id": "",
                "total_count": 0,
                "task_ids": [],
                "message": f"所有{entity_type}都已生成完成",
            }
        
        # 生成批次 ID
        batch_id = str(uuid.uuid4())[:8]
        task_ids = []
        
        # 为每个实体创建生成任务
        for entity in entities:
            # 获取实体的 prompt
            prompt = getattr(entity, "prompt", None) or getattr(entity, "visual_description", None) or f"{entity_type} {entity.id}"
            
            # 构建 MediaGenerationRequest
            extra_params = {
                "priority": priority,
                "batch_id": batch_id,
            }
            if view_type:
                extra_params["view_type"] = view_type
            
            request = MediaGenerationRequest(
                prompt=prompt,
                model=model,
                mode=GenerationMode.TEXT_TO_IMAGE,
                aspect_ratio=aspect_ratio or "1:1",
                size=size,
                execution_mode=ExecutionMode.QUEUE,  # 批量总是异步
                project_id=project_id,
                entity_type=entity_type,
                entity_id=entity.id,
                extra_params=extra_params,
            )
            
            # 调用 MediaService
            result = service.generate(request)
            
            if result.success and result.task_id:
                task_ids.append(result.task_id)
        
        return {
            "success": True,
            "batch_id": batch_id,
            "total_count": len(task_ids),
            "task_ids": task_ids,
            "message": f"已创建 {len(task_ids)} 个{entity_type}图片生成任务",
        }
    
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        session.close()


def _create_scene_batch_with_angles(
    entity_ids: Optional[List[int]],
    batch_type: str,
    model: str,
    size: str,
    aspect_ratio: str,
    project_id: str,
    priority: int,
) -> Dict[str, Any]:
    """
    批量生成场景图片
    
    batch_type 参数说明:
    - main_pending: 只生成没有主图的场景主图
    - main_all: 重新生成所有场景主图
    - angle_pending: 只生成有主图但缺失角度图的任务
    - angle_all: 重新生成所有有主图场景的角度图
    """
    from backend.db_tools.base_tools import get_db_session, get_current_db_id, set_project_context as set_ctx
    from backend.db_tools.queue_tools import create_task
    from backend.db_tools.asset_tools import create_asset
    from backend.models.project_db import Scene, ProjectAsset, SceneCameraAngle
    import json
    
    # 确保项目上下文正确设置
    if not project_id:
        return {"success": False, "error": "未提供项目 ID"}
    
    # 设置项目上下文
    if not set_project_context(project_id):
        return {"success": False, "error": f"项目不存在: {project_id}"}
    
    # 验证上下文设置成功
    db_id = get_current_db_id()
    if not db_id:
        return {"success": False, "error": "项目上下文设置失败"}
    
    session = get_db_session()
    service = get_media_service()
    
    try:
        # 构建查询
        query = session.query(Scene).filter(Scene.is_visible == True)
        
        # 按项目 ID 筛选
        query = query.filter(Scene.project_id == db_id)
        
        if entity_ids:
            query = query.filter(Scene.id.in_(entity_ids))
        
        scenes = query.all()
        
        if not scenes:
            return {
                "success": True,
                "batch_id": "",
                "total_count": 0,
                "task_ids": [],
                "message": "没有找到需要生成的场景",
            }
        
        batch_id = str(uuid.uuid4())[:8]
        task_ids = []
        main_image_count = 0
        angle_image_count = 0
        
        for scene in scenes:
            # 检查场景是否有已完成的主图
            # 兼容 'wide'、'default'、'main' 三种 view_type
            main_asset = session.query(ProjectAsset).filter(
                ProjectAsset.owner_type == "scene",
                ProjectAsset.owner_id == scene.id,
                ProjectAsset.asset_type == "image",
                ProjectAsset.view_type.in_(["wide", "default", "main"]),
                ProjectAsset.status == "completed",
            ).order_by(ProjectAsset.updated_at.desc()).first()
            
            has_main_image = main_asset is not None
            main_image_url = _get_best_image_url(main_asset) if main_asset else None
            
            # 获取该场景的所有角度
            camera_angles = session.query(SceneCameraAngle).filter(
                SceneCameraAngle.scene_id == scene.id
            ).order_by(SceneCameraAngle.angle_index).all()
            
            # 检查未生成的角度
            pending_angles = [a for a in camera_angles if not a.image_url]
            
            # ========== main_pending: 只生成没有主图的场景 ==========
            if batch_type == "main_pending":
                if not has_main_image:
                    prompt = scene.prompt or f"场景背景: {scene.name}"
                    extra_params = {
                        "priority": priority,
                        "batch_id": batch_id,
                        "view_type": "wide",
                    }
                    
                    request = MediaGenerationRequest(
                        prompt=prompt,
                        model=model,
                        mode=GenerationMode.TEXT_TO_IMAGE,
                        aspect_ratio=aspect_ratio,
                        size=size,
                        execution_mode=ExecutionMode.QUEUE,
                        project_id=project_id,
                        entity_type="scene",
                        entity_id=scene.id,
                        extra_params=extra_params,
                    )
                    
                    result = service.generate(request)
                    if result.success and result.task_id:
                        task_ids.append(result.task_id)
                        main_image_count += 1
            
            # ========== main_all: 重新生成所有场景主图 ==========
            elif batch_type == "main_all":
                prompt = scene.prompt or f"场景背景: {scene.name}"
                extra_params = {
                    "priority": priority,
                    "batch_id": batch_id,
                    "view_type": "wide",
                }
                
                request = MediaGenerationRequest(
                    prompt=prompt,
                    model=model,
                    mode=GenerationMode.TEXT_TO_IMAGE,
                    aspect_ratio=aspect_ratio,
                    size=size,
                    execution_mode=ExecutionMode.QUEUE,
                    project_id=project_id,
                    entity_type="scene",
                    entity_id=scene.id,
                    extra_params=extra_params,
                )
                
                result = service.generate(request)
                if result.success and result.task_id:
                    task_ids.append(result.task_id)
                    main_image_count += 1
            
            # ========== angle_pending: 只生成有主图但缺失角度图的任务 ==========
            elif batch_type == "angle_pending":
                if has_main_image and pending_angles:
                    for angle in pending_angles:
                        if not angle.prompt:
                            continue
                        
                        count = _create_angle_task(
                            session, create_asset, create_task,
                            scene, angle, main_image_url, model, size, aspect_ratio,
                            priority, project_id, batch_id
                        )
                        if count > 0:
                            task_ids.append(f"angle_{angle.id}")
                            angle_image_count += count
            
            # ========== angle_all: 重新生成所有有主图场景的角度图 ==========
            elif batch_type == "angle_all":
                if has_main_image and camera_angles:
                    for angle in camera_angles:
                        if not angle.prompt:
                            continue
                        
                        count = _create_angle_task(
                            session, create_asset, create_task,
                            scene, angle, main_image_url, model, size, aspect_ratio,
                            priority, project_id, batch_id
                        )
                        if count > 0:
                            task_ids.append(f"angle_{angle.id}")
                            angle_image_count += count
        
        if not task_ids:
            type_names = {
                "main_pending": "待生成主图",
                "main_all": "主图",
                "angle_pending": "待生成角度图",
                "angle_all": "角度图",
            }
            return {
                "success": True,
                "batch_id": "",
                "total_count": 0,
                "task_ids": [],
                "message": f"没有需要生成的{type_names.get(batch_type, '图片')}",
            }
        
        # 构建消息
        message_parts = []
        if main_image_count > 0:
            message_parts.append(f"{main_image_count} 个主图")
        if angle_image_count > 0:
            message_parts.append(f"{angle_image_count} 个角度图")
        message = f"已创建 {' + '.join(message_parts)} 生成任务"
        
        return {
            "success": True,
            "batch_id": batch_id,
            "total_count": len(task_ids),
            "task_ids": task_ids,
            "message": message,
        }
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}
    finally:
        session.close()


def _create_angle_task(
    session,
    create_asset,
    create_task,
    scene,
    angle,
    main_image_url: str,
    model: str,
    size: str,
    aspect_ratio: str,
    priority: int,
    project_id: str,
    batch_id: str,
) -> int:
    """
    创建单个角度图任务
    
    Returns:
        成功创建的任务数量 (0 或 1)
    """
    import json
    
    view_type = f"angle_{angle.angle_index}"
    asset_result_str = create_asset.invoke({
        "owner_type": "scene",
        "owner_id": scene.id,
        "asset_type": "image",
        "asset_category": "background",
        "view_type": view_type,
        "prompt_used": angle.prompt,
        "generation_mode": "img2img",
        "model_id": model,
    })
    
    # 检查返回值是否为有效 JSON
    if not asset_result_str or asset_result_str.startswith("❌"):
        logger.warning(f"创建角度图 Asset 失败: {asset_result_str}")
        return 0
        
    try:
        asset_result = json.loads(asset_result_str)
    except json.JSONDecodeError:
        logger.warning(f"解析 Asset 结果失败: {asset_result_str}")
        return 0
    
    if not asset_result.get("success"):
        return 0
    
    asset_id = asset_result["asset_id"]
    
    # 创建 img2img 任务
    input_params = {
        "prompt": angle.prompt,
        "model": model,
        "size": size,
        "aspect_ratio": aspect_ratio,
        "view_type": view_type,
        "task_subtype": "img2img",
        "input_image": main_image_url,
        "strength": 0.5,
        "asset_id": asset_id,
        "camera_angle_id": angle.id,
    }
    
    task_result_str = create_task.invoke({
        "task_type": "image",
        "task_subtype": "img2img",
        "priority": priority + 1,
        "project_id": project_id,
        "entity_type": "scene",
        "entity_id": scene.id,
        "batch_id": batch_id,
        "input_params": json.dumps(input_params, ensure_ascii=False),
    })
    
    # 检查返回值是否为有效 JSON
    if not task_result_str or task_result_str.startswith("❌"):
        logger.warning(f"创建角度图任务失败: {task_result_str}")
        return 0
        
    try:
        task_result = json.loads(task_result_str)
    except json.JSONDecodeError:
        logger.warning(f"解析任务结果失败: {task_result_str}")
        return 0
    
    if task_result.get("success"):
        # 更新角度状态为 generating
        angle.status = 'generating'
        session.commit()
        return 1
    
    return 0


# ============================================================================
#                              素材查询
# ============================================================================

@router.get("/query", summary="查询素材列表")
async def query_assets_api(
    analysis_id: str = Query(..., description="分析任务 ID（项目 ID）"),
    owner_type: Optional[str] = Query(None, description="实体类型: character/prop/scene/shot"),
    owner_id: Optional[int] = Query(None, description="实体 ID"),
    asset_type: Optional[str] = Query(None, description="素材类型: image/video/audio"),
    status: Optional[str] = Query(None, description="状态: pending/generating/completed/failed"),
    current_only: bool = Query(True, description="是否只返回当前版本"),
    limit: int = Query(50, ge=1, le=200, description="返回数量限制"),
):
    """
    查询素材列表
    
    - 支持按实体类型、实体ID、素材类型、状态筛选
    - 默认只返回当前版本的素材
    """
    project_id = _get_project_id_from_query(analysis_id)
    
    if project_id:
        set_project_context(project_id)
    
    result_str = query_assets.invoke({
        "owner_type": owner_type,
        "owner_id": owner_id,
        "asset_type": asset_type,
        "status": status,
        "current_only": current_only,
        "limit": limit,
    })
    
    return json.loads(result_str)


@router.get("/{asset_id}", summary="获取素材详情")
async def get_asset_api(
    asset_id: str,
    analysis_id: str = Query(..., description="分析任务 ID（项目 ID）"),
):
    """获取单个素材的详细信息"""
    project_id = _get_project_id_from_query(analysis_id)
    
    if project_id:
        set_project_context(project_id)
    
    result_str = get_asset.invoke({"asset_id": asset_id})
    result = json.loads(result_str)
    
    if not result.get("success", True):
        raise HTTPException(status_code=404, detail=result.get("error", "素材不存在"))
    
    return result


# ============================================================================
#                              实体历史图片列表
# ============================================================================

def _get_entity_image_history(
    entity_type: str,
    entity_id: int,
    project_id: str,
    view_type: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
) -> ImageHistoryResponse:
    """
    获取实体的历史图片/视频列表（通用函数）
    
    Args:
        entity_type: 实体类型 character/scene/shot/prop
        entity_id: 实体 ID
        project_id: 项目 ID
        view_type: 视角筛选（可选）- 当 view_type='video' 时查询视频类型
        status: 状态筛选（可选）
        limit: 返回数量限制
    """
    from backend.db_tools.base_tools import get_db_session
    from backend.models.project_db import ProjectAsset, Character, Scene, Shot, Prop
    
    if project_id:
        set_project_context(project_id)
    
    session = get_db_session()
    
    try:
        # 获取实体名称
        entity_name = None
        entity_models = {
            "character": Character,
            "scene": Scene,
            "shot": Shot,
            "prop": Prop,
        }
        
        if entity_type in entity_models:
            model_class = entity_models[entity_type]
            entity = session.query(model_class).filter(model_class.id == entity_id).first()
            if entity:
                entity_name = getattr(entity, 'name', None) or f"{entity_type}#{entity_id}"
        
        # 根据 view_type 判断素材类型
        # 当 view_type='video' 时，查询视频类型；否则查询图片类型
        asset_type_filter = "video" if view_type == "video" else "image"
        
        # 构建查询
        query = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == entity_type,
            ProjectAsset.owner_id == entity_id,
            ProjectAsset.asset_type == asset_type_filter,
        )
        
        # 对于视频类型，不需要再按 view_type 过滤（因为已经用它来判断类型了）
        # 对于图片类型，如果指定了 view_type，则按 view_type 过滤
        # 兼容 'wide' 和 'main' 作为场景/分镜主图的 view_type（历史数据可能不一致）
        if view_type and view_type != "video":
            if view_type in ("wide", "main"):
                query = query.filter(ProjectAsset.view_type.in_(["wide", "main"]))
            else:
                query = query.filter(ProjectAsset.view_type == view_type)
        if status:
            query = query.filter(ProjectAsset.status == status)
        
        # 按创建时间倒序
        query = query.order_by(ProjectAsset.created_at.desc()).limit(limit)
        assets = query.all()
        
        # 统计
        current_count = sum(1 for a in assets if a.is_current)
        completed_count = sum(1 for a in assets if a.status == "completed")
        
        # 构建响应
        images = []
        for asset in assets:
            # 处理缩略图 URL（优先使用 small，其次使用 thumbnail_path）
            thumbnail_url = None
            if asset.thumbnail_small:
                thumbnail_url = asset.thumbnail_small
            elif asset.thumbnail_path:
                thumbnail_url = asset.thumbnail_path
            
            images.append(ImageHistoryItem(
                asset_id=asset.id,
                asset_type=asset.asset_type,
                view_type=asset.view_type,
                status=asset.status,
                is_current=asset.is_current or False,
                file_path=asset.file_path,
                file_url=asset.file_url,
                thumbnail_url=thumbnail_url,
                thumbnail_small=asset.thumbnail_small,
                prompt_used=asset.prompt_used,
                model_id=asset.model_id,
                generation_mode=asset.generation_mode,
                created_at=asset.created_at.isoformat() if asset.created_at else None,
                updated_at=asset.updated_at.isoformat() if asset.updated_at else None,
            ))
        
        return ImageHistoryResponse(
            success=True,
            entity_type=entity_type,
            entity_id=entity_id,
            entity_name=entity_name,
            total=len(images),
            current_count=current_count,
            completed_count=completed_count,
            images=images,
        )
    except Exception as e:
        return ImageHistoryResponse(
            success=False,
            entity_type=entity_type,
            entity_id=entity_id,
            total=0,
            current_count=0,
            completed_count=0,
            images=[],
        )
    finally:
        session.close()


@router.get("/images/character/{character_id}/history", response_model=ImageHistoryResponse, summary="获取角色历史图片")
async def get_character_image_history(
    character_id: int = Path(..., description="角色 ID"),
    analysis_id: str = Query(..., description="分析任务 ID（项目 ID）"),
    view_type: Optional[str] = Query(None, description="视角筛选: front/side/back/full_body"),
    status: Optional[str] = Query(None, description="状态筛选: pending/generating/completed/failed"),
    limit: int = Query(50, ge=1, le=200, description="返回数量限制"),
):
    """
    获取角色的历史图片列表
    
    返回该角色的所有生成过的图片，包括当前版本和历史版本。
    可用于查看历史图片并选择回滚到某个版本。
    """
    return _get_entity_image_history(
        entity_type="character",
        entity_id=character_id,
        project_id=analysis_id,
        view_type=view_type,
        status=status,
        limit=limit,
    )


@router.get("/images/scene/{scene_id}/history", response_model=ImageHistoryResponse, summary="获取场景历史图片")
async def get_scene_image_history(
    scene_id: int = Path(..., description="场景 ID"),
    analysis_id: str = Query(..., description="分析任务 ID（项目 ID）"),
    view_type: Optional[str] = Query(None, description="视角/时间筛选"),
    status: Optional[str] = Query(None, description="状态筛选: pending/generating/completed/failed"),
    limit: int = Query(50, ge=1, le=200, description="返回数量限制"),
):
    """
    获取场景的历史图片列表
    
    返回该场景的所有生成过的图片，包括不同时间、天气的版本。
    """
    return _get_entity_image_history(
        entity_type="scene",
        entity_id=scene_id,
        project_id=analysis_id,
        view_type=view_type,
        status=status,
        limit=limit,
    )


@router.get("/images/prop/{prop_id}/history", response_model=ImageHistoryResponse, summary="获取道具历史图片")
async def get_prop_image_history(
    prop_id: int = Path(..., description="道具 ID"),
    analysis_id: str = Query(..., description="分析任务 ID（项目 ID）"),
    view_type: Optional[str] = Query(None, description="视角筛选: front/side/detail"),
    status: Optional[str] = Query(None, description="状态筛选: pending/generating/completed/failed"),
    limit: int = Query(50, ge=1, le=200, description="返回数量限制"),
):
    """
    获取道具的历史图片列表
    
    返回该道具的所有生成过的图片。
    """
    return _get_entity_image_history(
        entity_type="prop",
        entity_id=prop_id,
        project_id=analysis_id,
        view_type=view_type,
        status=status,
        limit=limit,
    )


@router.get("/images/shot/{shot_id}/history", response_model=ImageHistoryResponse, summary="获取分镜历史图片")
async def get_shot_image_history(
    shot_id: int = Path(..., description="分镜 ID"),
    analysis_id: str = Query(..., description="分析任务 ID（项目 ID）"),
    view_type: Optional[str] = Query(None, description="视角筛选"),
    status: Optional[str] = Query(None, description="状态筛选: pending/generating/completed/failed"),
    limit: int = Query(50, ge=1, le=200, description="返回数量限制"),
):
    """
    获取分镜的历史图片列表
    
    返回该分镜的所有生成过的关键帧图片。
    """
    return _get_entity_image_history(
        entity_type="shot",
        entity_id=shot_id,
        project_id=analysis_id,
        view_type=view_type,
        status=status,
        limit=limit,
    )


class SetCurrentAssetRequest(BaseModel):
    """设置当前版本请求"""
    asset_id: str = Field(..., description="要设为当前版本的素材 ID")


class UploadAssetResponse(BaseModel):
    """上传素材响应"""
    success: bool
    asset_id: str = ""
    file_path: Optional[str] = None
    file_url: Optional[str] = None
    is_current: bool = False
    message: str = ""


class AddLocalAssetRequest(BaseModel):
    """添加本地文件请求"""
    file_path: str = Field(..., description="本地文件的绝对路径")
    entity_type: str = Field(..., description="实体类型: character/scene/shot/prop")
    entity_id: int = Field(..., description="实体 ID")
    asset_type: str = Field(..., description="素材类型: image/video")
    set_as_current: bool = Field(False, description="是否设为当前版本")


# ============================================================================
#                              文件上传
# ============================================================================

# 允许上传的文件类型
ALLOWED_IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp'}
ALLOWED_VIDEO_EXTENSIONS = {'.mp4', '.mov', '.webm', '.avi', '.mkv'}
MAX_IMAGE_SIZE = 20 * 1024 * 1024  # 20MB
MAX_VIDEO_SIZE = 500 * 1024 * 1024  # 500MB


@router.post("/upload", response_model=UploadAssetResponse, summary="上传本地文件到版本列表")
async def upload_asset(
    file: UploadFile = File(..., description="要上传的文件"),
    analysis_id: str = Form(..., description="分析任务 ID（项目 ID）"),
    entity_type: str = Form(..., description="实体类型: character/scene/shot/prop"),
    entity_id: int = Form(..., description="实体 ID"),
    asset_type: str = Form(..., description="素材类型: image/video"),
    set_as_current: bool = Form(False, description="是否设为当前版本"),
):
    """
    上传本地图片或视频到素材版本列表
    
    - 支持图片格式: png, jpg, jpeg, webp, gif, bmp
    - 支持视频格式: mp4, mov, webm, avi, mkv
    - 文件会被复制到项目的 output 目录
    - 自动创建 ProjectAsset 记录
    
    文件大小限制:
    - 图片: 20MB
    - 视频: 500MB
    """
    from backend.db_tools.base_tools import get_db_session
    from backend.services.path_service import get_project_output_dir
    from backend.models.project_db import ProjectAsset
    
    # 验证实体类型
    if entity_type not in ("character", "scene", "shot", "prop"):
        raise HTTPException(status_code=400, detail=f"不支持的实体类型: {entity_type}")
    
    # 验证素材类型
    if asset_type not in ("image", "video"):
        raise HTTPException(status_code=400, detail=f"不支持的素材类型: {asset_type}")
    
    # 设置项目上下文
    if not set_project_context(analysis_id):
        raise HTTPException(status_code=404, detail=f"项目不存在: {analysis_id}")
    
    # 获取文件扩展名
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名不能为空")
    
    file_ext = FilePath(file.filename).suffix.lower()
    
    # 验证文件扩展名
    if asset_type == "image":
        if file_ext not in ALLOWED_IMAGE_EXTENSIONS:
            raise HTTPException(
                status_code=400, 
                detail=f"不支持的图片格式: {file_ext}，支持: {', '.join(ALLOWED_IMAGE_EXTENSIONS)}"
            )
    else:
        if file_ext not in ALLOWED_VIDEO_EXTENSIONS:
            raise HTTPException(
                status_code=400, 
                detail=f"不支持的视频格式: {file_ext}，支持: {', '.join(ALLOWED_VIDEO_EXTENSIONS)}"
            )
    
    # 读取文件内容（用于检查大小和保存）
    file_content = await file.read()
    file_size = len(file_content)
    
    # 检查文件大小
    max_size = MAX_IMAGE_SIZE if asset_type == "image" else MAX_VIDEO_SIZE
    if file_size > max_size:
        max_mb = max_size / (1024 * 1024)
        raise HTTPException(
            status_code=400, 
            detail=f"文件过大: {file_size / (1024 * 1024):.1f}MB，最大允许: {max_mb:.0f}MB"
        )
    
    session = get_db_session()
    
    try:
        # 获取输出目录
        output_dir = get_project_output_dir(analysis_id)
        if not output_dir:
            raise HTTPException(status_code=500, detail="无法获取项目输出目录")
        
        # 创建子目录
        if asset_type == "image":
            sub_dir = f"{entity_type}_images"
        else:
            sub_dir = f"{entity_type}_videos"
        
        target_dir = FilePath(output_dir) / sub_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        
        # 生成唯一文件名
        timestamp = int(datetime.now().timestamp())
        new_filename = f"{entity_type}_{entity_id}_{timestamp}{file_ext}"
        target_path = target_dir / new_filename
        
        # 保存文件
        with open(target_path, 'wb') as f:
            f.write(file_content)
        
        logger.info(f"[FILE] 文件已保存: {target_path}")
        
        # 创建 ProjectAsset 记录
        asset_id = str(uuid.uuid4())
        
        # 如果设为当前版本，先将其他同类型素材设为非当前
        if set_as_current:
            session.query(ProjectAsset).filter(
                ProjectAsset.owner_type == entity_type,
                ProjectAsset.owner_id == entity_id,
                ProjectAsset.asset_type == asset_type,
            ).update({"is_current": False})
        
        # 根据实体类型确定 view_type（与系统其他部分保持一致）
        _upload_view_type_map = {
            "character": "front",
            "scene": "wide",
            "shot": "wide",
            "prop": "front",
        }
        upload_view_type = _upload_view_type_map.get(entity_type, "main") if asset_type == "image" else "video"
        
        new_asset = ProjectAsset(
            id=asset_id,
            owner_type=entity_type,
            owner_id=entity_id,
            asset_type=asset_type,
            asset_category="uploaded",  # 标记为上传的素材
            view_type=upload_view_type,
            status="completed",
            is_current=set_as_current,
            file_path=str(target_path),
            file_url=None,  # 本地上传不需要远程 URL
            prompt_used=None,
            model_id="uploaded",  # 标记为上传而非生成
            generation_mode="upload",
        )
        
        session.add(new_asset)
        session.commit()
        
        logger.info(f"[OK] 素材记录已创建: {asset_id}")
        
        return UploadAssetResponse(
            success=True,
            asset_id=asset_id,
            file_path=str(target_path),
            file_url=None,
            is_current=set_as_current,
            message="上传成功",
        )
    
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        logger.error(f"❌ 上传失败: {e}")
        raise HTTPException(status_code=500, detail=f"上传失败: {str(e)}")
    finally:
        session.close()


@router.post("/add-local", response_model=UploadAssetResponse, summary="添加本地文件到版本列表")
async def add_local_asset(
    request: AddLocalAssetRequest,
    analysis_id: str = Query(..., description="分析任务 ID（项目 ID）"),
):
    """
    添加本地图片或视频到素材版本列表（桌面应用专用）
    
    - 直接使用本地文件路径，无需上传
    - 文件会被复制到项目的 output 目录备份
    - 自动创建 ProjectAsset 记录
    
    支持格式：
    - 图片: png, jpg, jpeg, webp, gif, bmp
    - 视频: mp4, mov, webm, avi, mkv
    """
    from backend.db_tools.base_tools import get_db_session
    from backend.services.path_service import get_project_output_dir
    from backend.models.project_db import ProjectAsset
    
    entity_type = request.entity_type
    entity_id = request.entity_id
    asset_type = request.asset_type
    source_path = FilePath(request.file_path)
    
    # 验证实体类型
    if entity_type not in ("character", "scene", "shot", "prop"):
        raise HTTPException(status_code=400, detail=f"不支持的实体类型: {entity_type}")
    
    # 验证素材类型
    if asset_type not in ("image", "video"):
        raise HTTPException(status_code=400, detail=f"不支持的素材类型: {asset_type}")
    
    # 检查源文件是否存在
    if not source_path.exists():
        raise HTTPException(status_code=404, detail=f"文件不存在: {request.file_path}")
    
    if not source_path.is_file():
        raise HTTPException(status_code=400, detail=f"路径不是文件: {request.file_path}")
    
    # 验证文件扩展名
    file_ext = source_path.suffix.lower()
    if asset_type == "image":
        if file_ext not in ALLOWED_IMAGE_EXTENSIONS:
            raise HTTPException(
                status_code=400, 
                detail=f"不支持的图片格式: {file_ext}，支持: {', '.join(ALLOWED_IMAGE_EXTENSIONS)}"
            )
    else:
        if file_ext not in ALLOWED_VIDEO_EXTENSIONS:
            raise HTTPException(
                status_code=400, 
                detail=f"不支持的视频格式: {file_ext}，支持: {', '.join(ALLOWED_VIDEO_EXTENSIONS)}"
            )
    
    # 设置项目上下文
    if not set_project_context(analysis_id):
        raise HTTPException(status_code=404, detail=f"项目不存在: {analysis_id}")
    
    session = get_db_session()
    
    try:
        # 获取输出目录
        output_dir = get_project_output_dir(analysis_id)
        if not output_dir:
            raise HTTPException(status_code=500, detail="无法获取项目输出目录")
        
        # 创建子目录
        if asset_type == "image":
            sub_dir = f"{entity_type}_images"
        else:
            sub_dir = f"{entity_type}_videos"
        
        target_dir = FilePath(output_dir) / sub_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        
        # 生成唯一文件名
        timestamp = int(datetime.now().timestamp())
        new_filename = f"{entity_type}_{entity_id}_{timestamp}{file_ext}"
        target_path = target_dir / new_filename
        
        # 复制文件到目标目录
        shutil.copy2(str(source_path), str(target_path))
        
        logger.info(f"[FILE] 文件已复制: {source_path} -> {target_path}")
        
        # 创建 ProjectAsset 记录
        asset_id = str(uuid.uuid4())
        
        # 如果设为当前版本，先将其他同类型素材设为非当前
        if request.set_as_current:
            session.query(ProjectAsset).filter(
                ProjectAsset.owner_type == entity_type,
                ProjectAsset.owner_id == entity_id,
                ProjectAsset.asset_type == asset_type,
            ).update({"is_current": False})
        
        # 根据实体类型确定 view_type（与系统其他部分保持一致）
        _local_view_type_map = {
            "character": "front",
            "scene": "wide",
            "shot": "wide",
            "prop": "front",
        }
        local_view_type = _local_view_type_map.get(entity_type, "main") if asset_type == "image" else "video"
        
        new_asset = ProjectAsset(
            id=asset_id,
            owner_type=entity_type,
            owner_id=entity_id,
            asset_type=asset_type,
            asset_category="uploaded",
            view_type=local_view_type,
            status="completed",
            is_current=request.set_as_current,
            file_path=str(target_path),
            file_url=None,
            prompt_used=None,
            model_id="local",  # 标记为本地添加
            generation_mode="local",
        )
        
        session.add(new_asset)
        session.commit()
        
        logger.info(f"[OK] 素材记录已创建: {asset_id}")
        
        return UploadAssetResponse(
            success=True,
            asset_id=asset_id,
            file_path=str(target_path),
            file_url=None,
            is_current=request.set_as_current,
            message="添加成功",
        )
    
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        logger.error(f"❌ 添加本地文件失败: {e}")
        raise HTTPException(status_code=500, detail=f"添加失败: {str(e)}")
    finally:
        session.close()


@router.post("/images/{entity_type}/{entity_id}/set-current", summary="设置当前版本图片")
async def set_current_image(
    entity_type: str = Path(..., description="实体类型: character/scene/shot/prop"),
    entity_id: int = Path(..., description="实体 ID"),
    request: SetCurrentAssetRequest = ...,
    analysis_id: str = Query(..., description="分析任务 ID（项目 ID）"),
):
    """
    设置某个历史图片为当前版本
    
    用于从历史图片中选择一个作为当前展示的版本（回滚功能）。
    会将同实体、同视角类型的其他图片的 is_current 设为 False。
    """
    from backend.db_tools.base_tools import get_db_session
    from backend.models.project_db import ProjectAsset
    
    if entity_type not in ("character", "scene", "shot", "prop"):
        raise HTTPException(status_code=400, detail=f"不支持的实体类型: {entity_type}")
    
    if analysis_id:
        set_project_context(analysis_id)
    
    session = get_db_session()
    
    try:
        # 查找目标素材
        target_asset = session.query(ProjectAsset).filter(
            ProjectAsset.id == request.asset_id,
            ProjectAsset.owner_type == entity_type,
            ProjectAsset.owner_id == entity_id,
        ).first()
        
        if not target_asset:
            raise HTTPException(status_code=404, detail=f"素材不存在: {request.asset_id}")
        
        if target_asset.status != "completed":
            raise HTTPException(status_code=400, detail=f"只能将已完成的图片设为当前版本")
        
        # 将同实体、同视角的其他素材设为非当前
        # 兼容 'wide' 和 'main' 作为同一类型的主图
        compatible_view_types = [target_asset.view_type]
        if target_asset.view_type in ("wide", "main"):
            compatible_view_types = ["wide", "main"]
        
        session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == entity_type,
            ProjectAsset.owner_id == entity_id,
            ProjectAsset.asset_type == "image",
            ProjectAsset.view_type.in_(compatible_view_types),
            ProjectAsset.id != request.asset_id,
        ).update({"is_current": False}, synchronize_session='fetch')
        
        # 设置目标为当前版本
        target_asset.is_current = True
        session.commit()
        
        return {
            "success": True,
            "message": f"已将素材 {request.asset_id} 设为当前版本",
            "asset_id": request.asset_id,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "view_type": target_asset.view_type,
        }
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============================================================================
#                              通用设置当前版本接口
# ============================================================================

class SetCurrentAssetRequestV2(BaseModel):
    """设置当前版本请求（通用版）"""
    asset_id: str = Field(..., description="素材 ID")
    asset_type: str = Field(..., description="素材类型: image/video")


@router.post("/{entity_type}/{entity_id}/set-current", summary="设置当前版本素材（通用）")
async def set_current_asset(
    entity_type: str = Path(..., description="实体类型: character/scene/shot/prop"),
    entity_id: int = Path(..., description="实体 ID"),
    request: SetCurrentAssetRequestV2 = ...,
    analysis_id: str = Query(..., description="分析任务 ID（项目 ID）"),
):
    """
    设置某个历史素材为当前版本（支持图片和视频）
    
    用于从历史版本中选择一个作为当前展示的版本。
    会将同实体、同类型的其他素材的 is_current 设为 False。
    
    - **entity_type**: character/scene/shot/prop
    - **entity_id**: 实体 ID
    - **asset_id**: 要设为当前版本的素材 ID
    - **asset_type**: image 或 video
    """
    from backend.db_tools.base_tools import get_db_session
    from backend.models.project_db import ProjectAsset
    
    if entity_type not in ("character", "scene", "shot", "prop"):
        raise HTTPException(status_code=400, detail=f"不支持的实体类型: {entity_type}")
    
    if request.asset_type not in ("image", "video"):
        raise HTTPException(status_code=400, detail=f"不支持的素材类型: {request.asset_type}")
    
    if analysis_id:
        set_project_context(analysis_id)
    
    session = get_db_session()
    
    try:
        # 查找目标素材
        target_asset = session.query(ProjectAsset).filter(
            ProjectAsset.id == request.asset_id,
            ProjectAsset.owner_type == entity_type,
            ProjectAsset.owner_id == entity_id,
            ProjectAsset.asset_type == request.asset_type,
        ).first()
        
        if not target_asset:
            raise HTTPException(status_code=404, detail=f"素材不存在: {request.asset_id}")
        
        if target_asset.status != "completed":
            raise HTTPException(status_code=400, detail=f"只能将已完成的素材设为当前版本")
        
        # 将同实体、同类型的其他素材设为非当前
        session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == entity_type,
            ProjectAsset.owner_id == entity_id,
            ProjectAsset.asset_type == request.asset_type,
            ProjectAsset.id != request.asset_id,
        ).update({"is_current": False})
        
        # 设置目标为当前版本
        target_asset.is_current = True
        session.commit()
        
        return {
            "success": True,
            "message": f"已将素材 {request.asset_id} 设为当前版本",
            "asset_id": request.asset_id,
            "asset_type": request.asset_type,
            "entity_type": entity_type,
            "entity_id": entity_id,
        }
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============================================================================
#                              单实体图片生成（转发到统一 MediaService）
# ============================================================================

@router.post("/images/character", response_model=None, summary="单个角色生图", deprecated=True)
async def generate_character_image(
    request: CharacterImageRequest,
    analysis_id: str = Query("", description="分析任务 ID（项目 ID）"),
):
    """
    生成单个角色的图片
    
    - sync=True: 同步执行，直接返回生成结果
    - sync=False: 异步执行，返回任务 ID，通过 SSE 订阅进度
    
    **重构说明:** 此接口已转发到统一媒体生成服务 (MediaService)
    """
    project_id = _get_project_id_from_query(analysis_id)
    
    # 构建额外参数
    extra_params = {
        "priority": request.priority,
        "view_type": request.view_type,
    }
    if request.style_prompt:
        extra_params["style_prompt"] = request.style_prompt
    
    # 构建统一请求
    media_request = MediaGenerationRequest(
        prompt=request.prompt,
        model=request.model,
        mode=GenerationMode.TEXT_TO_IMAGE,
        aspect_ratio=request.aspect_ratio or "1:1",
        size=request.size,
        execution_mode=ExecutionMode.SYNC if request.sync else ExecutionMode.QUEUE,
        project_id=project_id,
        entity_type="character",
        entity_id=request.character_id,
        extra_params=extra_params,
    )
    
    # 调用统一媒体服务
    # 使用 asyncio.to_thread 避免阻塞事件循环
    service = get_media_service()
    result = await asyncio.to_thread(service.generate, media_request)
    
    return _convert_media_result_to_response(result, request.sync)


@router.post("/images/scene", response_model=None, summary="单个场景生图", deprecated=True)
async def generate_scene_image(
    request: SceneImageRequest,
    analysis_id: str = Query("", description="分析任务 ID"),
):
    """
    生成单个场景的图片
    
    **重构说明:** 此接口已转发到统一媒体生成服务 (MediaService)
    """
    project_id = _get_project_id_from_query(analysis_id)
    
    # 构建额外参数
    extra_params = {
        "priority": request.priority,
    }
    if request.time_of_day:
        extra_params["time_of_day"] = request.time_of_day
    if request.weather:
        extra_params["weather"] = request.weather
    
    # 构建统一请求
    media_request = MediaGenerationRequest(
        prompt=request.prompt,
        model=request.model,
        mode=GenerationMode.TEXT_TO_IMAGE,
        aspect_ratio=request.aspect_ratio or "16:9",  # 场景默认使用 16:9
        size=request.size,
        execution_mode=ExecutionMode.SYNC if request.sync else ExecutionMode.QUEUE,
        project_id=project_id,
        entity_type="scene",
        entity_id=request.scene_id,
        extra_params=extra_params,
    )
    
    # 调用统一媒体服务
    # 使用 asyncio.to_thread 避免阻塞事件循环
    service = get_media_service()
    result = await asyncio.to_thread(service.generate, media_request)
    
    return _convert_media_result_to_response(result, request.sync)


@router.post("/images/prop", response_model=None, summary="单个道具生图", deprecated=True)
async def generate_prop_image(
    request: PropImageRequest,
    analysis_id: str = Query("", description="分析任务 ID"),
):
    """
    生成单个道具的图片
    
    **重构说明:** 此接口已转发到统一媒体生成服务 (MediaService)
    """
    project_id = _get_project_id_from_query(analysis_id)
    
    # 构建额外参数
    extra_params = {
        "priority": request.priority,
        "view_type": request.view_type,
    }
    
    # 构建统一请求
    media_request = MediaGenerationRequest(
        prompt=request.prompt,
        model=request.model,
        mode=GenerationMode.TEXT_TO_IMAGE,
        aspect_ratio=request.aspect_ratio or "1:1",
        size=request.size,
        execution_mode=ExecutionMode.SYNC if request.sync else ExecutionMode.QUEUE,
        project_id=project_id,
        entity_type="prop",
        entity_id=request.prop_id,
        extra_params=extra_params,
    )
    
    # 调用统一媒体服务
    # 使用 asyncio.to_thread 避免阻塞事件循环
    service = get_media_service()
    result = await asyncio.to_thread(service.generate, media_request)
    
    return _convert_media_result_to_response(result, request.sync)


@router.post("/images/shot", response_model=None, summary="单个分镜生图", deprecated=True)
async def generate_shot_image(
    request: ShotImageRequest,
    analysis_id: str = Query("", description="分析任务 ID"),
):
    """
    生成单个分镜的图片
    
    **重构说明:** 此接口已转发到统一媒体生成服务 (MediaService)
    """
    project_id = _get_project_id_from_query(analysis_id)
    
    # 构建额外参数
    extra_params = {
        "priority": request.priority,
    }
    if request.camera_angle:
        extra_params["camera_angle"] = request.camera_angle
    
    # 构建统一请求
    media_request = MediaGenerationRequest(
        prompt=request.prompt,
        model=request.model,
        mode=GenerationMode.TEXT_TO_IMAGE,
        aspect_ratio=request.aspect_ratio or "16:9",  # 分镜默认使用 16:9
        size=request.size,
        execution_mode=ExecutionMode.SYNC if request.sync else ExecutionMode.QUEUE,
        project_id=project_id,
        entity_type="shot",
        entity_id=request.shot_id,
        extra_params=extra_params,
    )
    
    # 调用统一媒体服务
    # 使用 asyncio.to_thread 避免阻塞事件循环
    service = get_media_service()
    result = await asyncio.to_thread(service.generate, media_request)
    
    return _convert_media_result_to_response(result, request.sync)


# ============================================================================
#                              批量图片生成（转发到统一 MediaService）
# ============================================================================

@router.post("/images/characters/batch", response_model=BatchTaskResponse, summary="批量角色生图", deprecated=True)
async def batch_generate_character_images(
    request: BatchCharacterRequest,
    analysis_id: str = Query(..., description="分析任务 ID（项目 ID）"),
):
    """
    批量生成角色图片
    
    - 如果 character_ids 为空，则获取所有待生成的角色
    - pending_only=True 时，只处理没有 completed 状态素材的角色
    - 返回批次 ID，通过 SSE 订阅进度
    
    **重构说明:** 此接口已转发到统一媒体生成服务 (MediaService)
    """
    # 使用 asyncio.to_thread 避免阻塞事件循环
    result = await asyncio.to_thread(
        _create_batch_via_media_service,
        entity_type="character",
        entity_ids=request.character_ids or None,
        pending_only=request.pending_only,
        view_type=request.view_type,
        model=request.model,
        size=request.size,
        aspect_ratio=request.aspect_ratio,
        project_id=_get_project_id_from_query(analysis_id),
        priority=request.priority,
    )
    
    return _handle_batch_generate_response(result)


@router.post("/images/scenes/batch", response_model=BatchTaskResponse, summary="批量场景生图", deprecated=True)
async def batch_generate_scene_images(
    request: BatchSceneRequest,
    analysis_id: str = Query(..., description="分析任务 ID"),
):
    """
    批量生成场景图片
    
    batch_type 参数说明:
    - main_pending: 只生成没有主图的场景主图
    - main_all: 重新生成所有场景主图
    - angle_pending: 只生成有主图但缺失角度图的任务
    - angle_all: 重新生成所有有主图场景的角度图
    
    **重构说明:** 此接口已转发到统一媒体生成服务 (MediaService)
    """
    project_id = _get_project_id_from_query(analysis_id)
    
    # 使用 asyncio.to_thread 避免阻塞事件循环
    result = await asyncio.to_thread(
        _create_scene_batch_with_angles,
        entity_ids=request.scene_ids or None,
        batch_type=request.batch_type,
        model=request.model,
        size=request.size,
        aspect_ratio=request.aspect_ratio or "16:9",
        project_id=project_id,
        priority=request.priority,
    )
    
    return _handle_batch_generate_response(result)


@router.post("/images/props/batch", response_model=BatchTaskResponse, summary="批量道具生图", deprecated=True)
async def batch_generate_prop_images(
    request: BatchPropRequest,
    analysis_id: str = Query(..., description="分析任务 ID"),
):
    """
    批量生成道具图片
    
    - pending_only=True 时，只处理没有 completed 状态素材的道具
    
    **重构说明:** 此接口已转发到统一媒体生成服务 (MediaService)
    """
    # 使用 asyncio.to_thread 避免阻塞事件循环
    result = await asyncio.to_thread(
        _create_batch_via_media_service,
        entity_type="prop",
        entity_ids=request.prop_ids or None,
        pending_only=request.pending_only,
        view_type=None,  # 道具暂不支持 view_type 批量
        model=request.model,
        size=request.size,
        aspect_ratio=request.aspect_ratio,
        project_id=_get_project_id_from_query(analysis_id),
        priority=request.priority,
    )
    
    return _handle_batch_generate_response(result)


@router.post("/images/shots/batch", response_model=BatchTaskResponse, summary="批量分镜生图", deprecated=True)
async def batch_generate_shot_images(
    request: BatchShotRequest,
    analysis_id: str = Query(..., description="分析任务 ID"),
):
    """
    批量生成分镜图片
    
    - shot_ids: 指定分镜 ID 列表
    - scene_ids: 按场景筛选分镜（优先于 shot_ids）
    - pending_only: 只生成待生成状态的分镜
    
    **重构说明:** 此接口已转发到统一媒体生成服务 (MediaService)
    """
    # 如果指定了 scene_ids，需要先获取这些场景下的分镜 IDs
    entity_ids = None
    if request.scene_ids:
        from backend.db_tools.base_tools import get_db_session
        from backend.models.project_db import Shot
        
        project_id = _get_project_id_from_query(analysis_id)
        if project_id:
            set_project_context(project_id)
        
        session = get_db_session()
        try:
            shots = session.query(Shot.id).filter(
                Shot.scene_id.in_(request.scene_ids),
                Shot.is_visible == True
            ).all()
            entity_ids = [s.id for s in shots]
        finally:
            session.close()
    elif request.shot_ids:
        entity_ids = request.shot_ids
    
    # 使用 asyncio.to_thread 避免阻塞事件循环
    result = await asyncio.to_thread(
        _create_batch_via_media_service,
        entity_type="shot",
        entity_ids=entity_ids,
        pending_only=request.pending_only,
        view_type=None,
        model=request.model,
        size=request.size,
        aspect_ratio=request.aspect_ratio or "16:9",  # 分镜默认 16:9
        project_id=_get_project_id_from_query(analysis_id),
        priority=request.priority,
    )
    
    return _handle_batch_generate_response(result)


# ============================================================================
#                         场景多角度图片 API
# ============================================================================

SCENE_ALL_VIEWS = ["wide", "left_view", "right_view", "top_view", "depth_focus"]
SCENE_ANGLE_VIEWS = ["left_view", "right_view", "top_view", "depth_focus"]

ANGLE_PROMPTS = {
    "left_view": "same scene from left side view, slight left angle perspective, maintaining exact same style and atmosphere, consistent lighting",
    "right_view": "same scene from right side view, slight right angle perspective, maintaining exact same style and atmosphere, consistent lighting", 
    "top_view": "same scene from elevated aerial top-down view, bird's eye perspective, maintaining exact same style and atmosphere, consistent lighting",
    "depth_focus": "same scene with enhanced depth of field, shallow focus on foreground with bokeh background blur, maintaining exact same style and atmosphere",
}


class SceneAngleImageResponse(BaseModel):
    """单个角度图片"""
    angle: str
    url: Optional[str] = None
    path: Optional[str] = None
    status: str = "none"  # none: 从未生成, pending: 队列等待中, generating: 生成中, completed: 已完成, failed: 失败


class SceneAngleImagesResponse(BaseModel):
    """场景多角度图片响应"""
    success: bool
    scene_id: int
    message: str = ""
    images: List[SceneAngleImageResponse] = []


class GenerateAngleRequest(BaseModel):
    """生成多角度图片请求"""
    model: str = Field("seedream-5.0", description="模型")
    size: str = Field("2K", description="尺寸")
    aspect_ratio: str = Field("16:9", description="宽高比")
    strength: float = Field(0.6, ge=0.1, le=1.0, description="img2img 强度，越高变化越大")


@router.get("/images/scene/{scene_id}/angles", response_model=SceneAngleImagesResponse, summary="获取场景多角度图片")
async def get_scene_angle_images(
    scene_id: int = Path(..., description="场景 ID"),
    analysis_id: str = Query(..., description="分析任务 ID"),
):
    """
    获取场景的多角度图片列表
    
    返回场景的所有角度图片：主图、左视图、右视图、俯视图、景深
    """
    from backend.db_tools.base_tools import get_db_session
    from backend.models.project_db import ProjectAsset
    
    project_id = _get_project_id_from_query(analysis_id)
    if project_id:
        set_project_context(project_id)
    
    session = get_db_session()
    
    try:
        assets = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'scene',
            ProjectAsset.owner_id == scene_id,
            ProjectAsset.asset_type == 'image',
            ProjectAsset.is_current == True
        ).all()
        
        images = []
        for view_type in SCENE_ALL_VIEWS:
            asset = next((a for a in assets if a.view_type == view_type), None)
            if asset:
                images.append(SceneAngleImageResponse(
                    angle=view_type,
                    url=asset.file_url,
                    path=asset.file_path,
                    status=asset.status or "none"  # 如果 status 为空，默认为 none
                ))
            else:
                images.append(SceneAngleImageResponse(
                    angle=view_type,
                    status="none"  # 从未生成过
                ))
        
        return SceneAngleImagesResponse(
            success=True,
            scene_id=scene_id,
            message="查询成功",
            images=images
        )
    except Exception as e:
        return SceneAngleImagesResponse(
            success=False,
            scene_id=scene_id,
            message=f"查询失败: {str(e)}",
            images=[]
        )
    finally:
        session.close()


@router.post("/images/scene/{scene_id}/angles", response_model=TaskResponse, summary="生成场景多角度图片")
async def generate_scene_angle_images(
    scene_id: int = Path(..., description="场景 ID"),
    analysis_id: str = Query(..., description="分析任务 ID"),
    request: GenerateAngleRequest = GenerateAngleRequest(),
):
    """
    生成场景的多角度图片
    
    基于场景的主图 (wide view)，使用 img2img 生成 4 个不同角度的图片
    """
    from backend.db_tools.base_tools import get_db_session
    from backend.models.project_db import ProjectAsset, Scene
    
    project_id = _get_project_id_from_query(analysis_id)
    if project_id:
        set_project_context(project_id)
    
    session = get_db_session()
    service = get_media_service()
    
    try:
        # 获取场景信息
        scene = session.query(Scene).filter(Scene.id == scene_id).first()
        if not scene:
            raise HTTPException(status_code=404, detail=f"场景 {scene_id} 不存在")
        
        # 获取场景主图（兼容 'wide' 和 'main' 两种 view_type）
        main_asset = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'scene',
            ProjectAsset.owner_id == scene_id,
            ProjectAsset.asset_type == 'image',
            ProjectAsset.view_type.in_(['wide', 'main']),
            ProjectAsset.status == 'completed',
            ProjectAsset.is_current == True
        ).order_by(ProjectAsset.updated_at.desc()).first()
        
        main_image_url = _get_best_image_url(main_asset) if main_asset else None
        if not main_asset or not main_image_url:
            raise HTTPException(
                status_code=400, 
                detail="场景没有主图，请先生成场景图片"
            )
        
        main_prompt = main_asset.prompt_used or scene.prompt or ""
        
        # 创建多角度生成任务
        task_ids = []
        
        for view_type in SCENE_ANGLE_VIEWS:
            # 标记旧版本为非当前
            existing = session.query(ProjectAsset).filter(
                ProjectAsset.owner_type == 'scene',
                ProjectAsset.owner_id == scene_id,
                ProjectAsset.view_type == view_type,
                ProjectAsset.status == 'completed',
                ProjectAsset.is_current == True
            ).first()
            
            if existing:
                existing.is_current = False
                session.commit()
            
            # 构建角度提示词
            angle_prompt = ANGLE_PROMPTS.get(view_type, "")
            combined_prompt = f"{main_prompt}, {angle_prompt}"
            
            # 使用 MediaGenerationService 生成（img2img 模式）
            media_request = MediaGenerationRequest(
                prompt=combined_prompt,
                model=request.model,
                mode=GenerationMode.IMAGE_TO_IMAGE,
                aspect_ratio=request.aspect_ratio,
                size=request.size,
                execution_mode=ExecutionMode.QUEUE,
                project_id=project_id,
                entity_type="scene",
                entity_id=scene_id,
                input_image=main_image_url,
                extra_params={
                    "view_type": view_type,
                    "priority": 5,
                    "strength": request.strength,
                },
            )
            result = service.generate(media_request)
            
            if result.success and result.task_id:
                task_ids.append(result.task_id)
        
        if not task_ids:
            raise HTTPException(status_code=500, detail="创建多角度生成任务失败")
        
        return TaskResponse(
            success=True,
            task_id=",".join(task_ids),
            message=f"已创建 {len(task_ids)} 个多角度图片生成任务"
        )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成失败: {str(e)}")
    finally:
        session.close()


class GenerateSingleAngleRequest(BaseModel):
    """单个角度图片生成请求"""
    model: str = "seedream-5.0"
    size: str = "2K"
    aspect_ratio: str = "16:9"
    strength: float = 0.4  # 参考图权重（0-1，越小越接近原图）


@router.post("/images/scene/{scene_id}/angle/{angle_id}", response_model=TaskResponse, summary="生成单个角度图片")
async def generate_single_angle_image(
    scene_id: int = Path(..., description="场景 ID"),
    angle_id: int = Path(..., description="角度 ID"),
    analysis_id: str = Query(..., description="项目 UUID"),
    request: GenerateSingleAngleRequest = GenerateSingleAngleRequest(),
):
    """
    生成单个角度的场景图片
    
    使用场景主图作为参考图，结合角度的 prompt 生成新视角图片
    """
    from backend.db_tools.base_tools import get_db_session
    from backend.models.project_db import ProjectAsset, Scene, SceneCameraAngle
    
    project_id = _get_project_id_from_query(analysis_id)
    if project_id:
        set_project_context(project_id)
    
    session = get_db_session()
    service = get_media_service()
    
    try:
        # 获取场景信息
        scene = session.query(Scene).filter(Scene.id == scene_id).first()
        if not scene:
            raise HTTPException(status_code=404, detail=f"场景 {scene_id} 不存在")
        
        # 获取角度信息
        angle = session.query(SceneCameraAngle).filter(
            SceneCameraAngle.id == angle_id,
            SceneCameraAngle.scene_id == scene_id
        ).first()
        if not angle:
            raise HTTPException(status_code=404, detail=f"角度 {angle_id} 不存在")
        
        # 获取场景主图
        main_asset = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'scene',
            ProjectAsset.owner_id == scene_id,
            ProjectAsset.asset_type == 'image',
            ProjectAsset.status == 'completed',
            ProjectAsset.is_current == True
        ).order_by(ProjectAsset.updated_at.desc()).first()
        
        main_image_url = _get_best_image_url(main_asset) if main_asset else None
        if not main_asset or not main_image_url:
            raise HTTPException(
                status_code=400, 
                detail="场景没有主图，请先生成场景主图"
            )
        
        
        # 使用角度的 prompt（优先）或基于主图 prompt 构建
        angle_prompt = angle.prompt or scene.prompt or ""
        
        # 使用 MediaGenerationService 生成（img2img 模式）
        media_request = MediaGenerationRequest(
            prompt=angle_prompt,
            model=request.model,
            mode=GenerationMode.IMAGE_TO_IMAGE,
            aspect_ratio=request.aspect_ratio,
            size=request.size,
            execution_mode=ExecutionMode.QUEUE,
            project_id=project_id,
            entity_type="scene",
            entity_id=scene_id,
            input_image=main_image_url,
            extra_params={
                "view_type": f"angle_{angle.angle_index}",
                "priority": 5,
                "strength": request.strength,
                "camera_angle_id": angle_id,  # 传递角度ID，用于下载完成后更新本地路径
            },
        )
        result = service.generate(media_request)
        
        if not result.success:
            raise HTTPException(status_code=500, detail=result.error_message or "生成失败")
        
        return TaskResponse(
            success=True,
            task_id=result.task_id,
            message=f"已创建角度 '{angle.angle_name}' 的图片生成任务"
        )
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成失败: {str(e)}")
    finally:
        session.close()


# ============================================================================
#                              任务查询与进度订阅
# ============================================================================

@router.get("/tasks/{task_id}", summary="查询任务状态")
async def get_task_status(task_id: str):
    """获取单个任务的状态"""
    result_str = get_task.invoke({"task_id": task_id})
    result = json.loads(result_str)
    
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "任务不存在"))
    
    return result


@router.get("/batches/{batch_id}/progress", summary="查询批次进度")
async def get_batch_progress_api(batch_id: str):
    """获取批次进度"""
    result_str = get_batch_progress.invoke({"batch_id": batch_id})
    result = json.loads(result_str)
    
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "批次不存在"))
    
    return result


@router.get("/tasks/stream", summary="SSE 订阅任务进度")
async def stream_task_progress(
    batch_id: str = Query("", description="批次 ID（可选，为空则订阅所有任务）"),
):
    """
    通过 SSE 订阅任务进度
    
    事件类型:
    - task_started: 任务开始
    - task_completed: 任务完成
    - task_failed: 任务失败
    - batch_completed: 批次完成
    """
    subscriber_id = str(uuid.uuid4())
    worker = get_image_worker()
    
    async def event_generator():
        event_queue = worker.subscribe(subscriber_id)
        
        try:
            yield ": stream-start\n\n"
            
            while True:
                try:
                    event = event_queue.get_nowait()
                    
                    if batch_id:
                        task_batch_id = event.get("batch_id", "")
                        if task_batch_id and task_batch_id != batch_id:
                            continue
                    
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                    
                except Exception:
                    await asyncio.sleep(0.5)
                    yield ": heartbeat\n\n"
                    
        except asyncio.CancelledError:
            pass
        finally:
            worker.unsubscribe(subscriber_id)
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


@router.get("/worker/status", summary="获取 Worker 状态")
async def get_worker_status():
    """获取图片生成 Worker 的运行状态"""
    worker = get_image_worker()
    
    return {
        "running": worker.is_running(),
        "active_tasks": worker.get_active_tasks(),
        "active_count": len(worker.get_active_tasks()),
    }


@router.post("/worker/start", summary="启动 Worker")
async def start_worker(max_workers: int = Query(3, ge=1, le=10)):
    """启动图片生成 Worker"""
    from backend.services.image_worker import start_image_worker
    
    worker = start_image_worker(max_workers=max_workers)
    
    return {
        "success": True,
        "running": worker.is_running(),
        "message": "Worker 已启动"
    }


@router.post("/worker/stop", summary="停止 Worker")
async def stop_worker():
    """停止图片生成 Worker"""
    from backend.services.image_worker import stop_image_worker
    
    stop_image_worker()
    
    return {
        "success": True,
        "message": "Worker 已停止"
    }
