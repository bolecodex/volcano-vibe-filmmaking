# -*- coding: utf-8 -*-
"""
🖼️ 素材生成 API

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
- GET  /assets/tasks/{task_id}           - 查询任务状态
- GET  /assets/tasks/stream              - SSE 订阅任务进度
"""

import json
import uuid
import asyncio
from datetime import datetime
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.db_tools.queue_tools import (
    create_task,
    create_batch,
    get_task,
    list_tasks,
    get_batch_progress,
    update_task_status,
)
from backend.db_tools.asset_tools import (
    create_asset,
    get_asset,
    set_asset_status,
    query_assets,
)
from backend.db_tools.base_tools import set_project_context
from backend.services.image_worker import (
    get_image_worker,
    generate_image_sync,
    get_asset_storage_path,
    download_image_to_local,
)

router = APIRouter()


# ============================================================================
#                              请求/响应模型
# ============================================================================

class ImageGenerateRequest(BaseModel):
    """单个图片生成请求"""
    prompt: str = Field(..., description="生成提示词")
    model: str = Field("seedream-4.5", description="模型: seedream-4.5 或 seedream-4.0")
    size: str = Field("2K", description="尺寸: 2K 或 4K")
    aspect_ratio: str = Field("1:1", description="宽高比: 1:1, 16:9, 9:16, 4:3, 3:4 等")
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
    """批量图片生成请求"""
    model: str = Field("seedream-4.5", description="模型")
    size: str = Field("2K", description="尺寸")
    aspect_ratio: str = Field("16:9", description="宽高比")
    priority: int = Field(5, ge=1, le=10, description="优先级")
    concurrency: int = Field(3, ge=1, le=10, description="并发数")


class BatchCharacterRequest(BatchImageRequest):
    """批量角色生图请求"""
    character_ids: List[int] = Field(default_factory=list, description="角色 ID 列表，为空则生成所有待生成角色")
    view_type: str = Field("front", description="视角")
    pending_only: bool = Field(True, description="是否只生成待生成状态的角色")


class BatchSceneRequest(BatchImageRequest):
    """批量场景生图请求"""
    scene_ids: List[int] = Field(default_factory=list, description="场景 ID 列表")
    pending_only: bool = Field(True, description="是否只生成待生成状态的场景")


class BatchPropRequest(BatchImageRequest):
    """批量道具生图请求"""
    prop_ids: List[int] = Field(default_factory=list, description="道具 ID 列表")
    pending_only: bool = Field(True, description="是否只生成待生成状态的道具")


class BatchShotRequest(BatchImageRequest):
    """批量分镜生图请求"""
    shot_ids: List[int] = Field(default_factory=list, description="分镜 ID 列表，为空则生成所有")
    scene_ids: List[int] = Field(default_factory=list, description="按场景筛选")
    pending_only: bool = Field(True, description="是否只生成待生成状态的分镜")


class TaskResponse(BaseModel):
    """任务响应"""
    success: bool
    task_id: str = ""
    batch_id: str = ""
    message: str = ""


class ImageResultResponse(BaseModel):
    """图片生成结果响应（同步模式）"""
    success: bool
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


# ============================================================================
#                              辅助函数
# ============================================================================

def _create_image_task(
    entity_type: str,
    entity_id: int,
    prompt: str,
    model: str,
    size: str,
    aspect_ratio: str,
    priority: int,
    project_id: str = "",
    extra_params: Optional[Dict[str, Any]] = None,
    asset_id: Optional[str] = None,
) -> Dict[str, Any]:
    """创建图片生成任务"""
    input_params = {
        "prompt": prompt,
        "model": model,
        "size": size,
        "aspect_ratio": aspect_ratio,
    }
    if extra_params:
        input_params.update(extra_params)
    if asset_id:
        input_params["asset_id"] = asset_id
    
    result_str = create_task.invoke({
        "task_type": "image",
        "task_subtype": "txt2img",
        "priority": priority,
        "project_id": project_id,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "input_params": json.dumps(input_params, ensure_ascii=False),
    })
    
    return json.loads(result_str)


def _get_project_id_from_query(analysis_id: str = "") -> str:
    """从 analysis_id 获取 project_id"""
    # analysis_id 通常就是 project_id
    return analysis_id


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
    
    # 设置项目上下文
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
    
    result = json.loads(result_str)
    return result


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
#                              角色图片生成
# ============================================================================

@router.post("/images/character", response_model=None, summary="单个角色生图")
async def generate_character_image(
    request: CharacterImageRequest,
    analysis_id: str = Query("", description="分析任务 ID（项目 ID）"),
):
    """
    生成单个角色的图片
    
    - sync=True: 同步执行，直接返回生成结果
    - sync=False: 异步执行，返回任务 ID，通过 SSE 订阅进度
    """
    project_id = _get_project_id_from_query(analysis_id)
    
    # 设置项目上下文
    if project_id:
        set_project_context(project_id)
    
    # 构建完整提示词
    full_prompt = request.prompt
    if request.style_prompt:
        full_prompt = f"{request.prompt}, {request.style_prompt}"
    
    # 创建 Asset 记录（无论同步还是异步都需要）
    asset_result_str = create_asset.invoke({
        "owner_type": "character",
        "owner_id": request.character_id,
        "asset_type": "image",
        "asset_category": "portrait",
        "view_type": request.view_type,
        "prompt_used": full_prompt,
        "generation_mode": "txt2img",
        "model_id": request.model,
    })
    asset_result = json.loads(asset_result_str)
    
    if not asset_result.get("success"):
        raise HTTPException(status_code=500, detail=asset_result.get("error", "创建素材记录失败"))
    
    asset_id = asset_result["asset_id"]
    
    if request.sync:
        # 同步执行
        result = generate_image_sync(
            prompt=full_prompt,
            model=request.model,
            size=request.size,
            aspect_ratio=request.aspect_ratio,
        )
        
        # 更新 Asset 状态
        if result.get("success"):
            urls = result.get("urls", [])
            files = result.get("files", [])
            
            # 同步模式下自动下载到本地
            if urls and project_id and not files:
                save_dir = get_asset_storage_path(
                    project_id=project_id,
                    owner_type="character",
                    owner_id=request.character_id,
                    asset_id=asset_id
                )
                local_files = []
                for idx, url in enumerate(urls):
                    filename = f"{asset_id[:8]}_{idx}" if len(urls) > 1 else asset_id[:8]
                    local_path = download_image_to_local(url, save_dir, filename)
                    if local_path:
                        local_files.append(local_path)
                if local_files:
                    files = local_files
                    result["files"] = files
            
            # 获取文件格式
            file_format = "png"
            if files:
                if files[0].endswith(".jpg") or files[0].endswith(".jpeg"):
                    file_format = "jpg"
                elif files[0].endswith(".webp"):
                    file_format = "webp"
            
            set_asset_status.invoke({
                "asset_id": asset_id,
                "status": "completed",
                "file_url": urls[0] if urls else "",
                "file_path": files[0] if files else "",
                "file_format": file_format,
            })
        else:
            set_asset_status.invoke({
                "asset_id": asset_id,
                "status": "failed",
                "error_message": result.get("error", "生成失败"),
            })
        
        return ImageResultResponse(**result)
    
    # 异步执行 - 创建任务
    result = _create_image_task(
        entity_type="character",
        entity_id=request.character_id,
        prompt=full_prompt,
        model=request.model,
        size=request.size,
        aspect_ratio=request.aspect_ratio,
        priority=request.priority,
        project_id=project_id,
        extra_params={"view_type": request.view_type},
        asset_id=asset_id,
    )
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "创建任务失败"))
    
    return TaskResponse(
        success=True,
        task_id=result["task_id"],
        message=result.get("message", "任务已创建")
    )


@router.post("/images/characters/batch", response_model=BatchTaskResponse, summary="批量角色生图")
async def batch_generate_character_images(
    request: BatchCharacterRequest,
    analysis_id: str = Query(..., description="分析任务 ID（项目 ID）"),
):
    """
    批量生成角色图片
    
    - 如果 character_ids 为空，则获取所有待生成的角色
    - pending_only=True 时，只处理没有 completed 状态素材的角色
    - 返回批次 ID，通过 SSE 订阅进度
    """
    from backend.db_tools.base_tools import get_db_session
    from backend.models.project_db import Character, ProjectAsset
    from sqlalchemy import and_, exists
    
    project_id = _get_project_id_from_query(analysis_id)
    
    # 设置项目上下文
    if project_id:
        set_project_context(project_id)
    
    session = get_db_session()
    
    try:
        # 构建基础查询
        query = session.query(Character).filter(Character.is_visible == True)
        
        # 如果指定了角色 ID，添加过滤条件
        if request.character_ids:
            query = query.filter(Character.id.in_(request.character_ids))
        
        # 如果 pending_only=True，排除已有 completed 素材的角色
        if request.pending_only:
            # 子查询：查找已有 completed 状态素材的角色 ID
            completed_asset_exists = exists().where(
                and_(
                    ProjectAsset.owner_type == 'character',
                    ProjectAsset.owner_id == Character.id,
                    ProjectAsset.asset_type == 'image',
                    ProjectAsset.view_type == request.view_type,
                    ProjectAsset.status == 'completed',
                    ProjectAsset.is_current == True
                )
            )
            query = query.filter(~completed_asset_exists)
        
        # 限制数量
        characters = query.limit(500).all()
        
        if not characters:
            return BatchTaskResponse(
                success=True,
                total_count=0,
                message="没有需要生成的角色"
            )
        
        # 构建任务列表（同时创建 Asset 记录）
        tasks = []
        for char in characters:
            # 使用角色的 prompt 或基于 name + appearance 构建
            prompt = char.prompt or f"{char.name}, {char.appearance or 'high quality portrait'}"
            
            # 为每个角色创建 Asset 记录
            asset_result_str = create_asset.invoke({
                "owner_type": "character",
                "owner_id": char.id,
                "asset_type": "image",
                "asset_category": "portrait",
                "view_type": request.view_type,
                "prompt_used": prompt,
                "generation_mode": "txt2img",
                "model_id": request.model,
            })
            asset_result = json.loads(asset_result_str)
            
            if not asset_result.get("success"):
                # 创建 Asset 失败，跳过该角色
                continue
            
            asset_id = asset_result["asset_id"]
            
            tasks.append({
                "entity_type": "character",
                "entity_id": char.id,
                "task_subtype": "txt2img",
                "input_params": {
                    "prompt": prompt,
                    "model": request.model,
                    "size": request.size,
                    "aspect_ratio": request.aspect_ratio,
                    "view_type": request.view_type,
                    "asset_id": asset_id,  # 关联 Asset
                }
            })
    finally:
        session.close()
    
    if not tasks:
        return BatchTaskResponse(
            success=True,
            total_count=0,
            message="没有有效的角色任务"
        )
    
    # 创建批次
    result_str = create_batch.invoke({
        "name": f"角色批量生成 {datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "batch_type": "image_batch",
        "tasks_json": json.dumps(tasks, ensure_ascii=False),
        "project_id": project_id,
        "priority": request.priority,
    })
    
    result = json.loads(result_str)
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "创建批次失败"))
    
    return BatchTaskResponse(
        success=True,
        batch_id=result["batch_id"],
        total_count=result["total_count"],
        task_ids=result.get("task_ids", []),
        message=result.get("message", "批次任务已创建")
    )


# ============================================================================
#                              场景图片生成
# ============================================================================

@router.post("/images/scene", response_model=None, summary="单个场景生图")
async def generate_scene_image(
    request: SceneImageRequest,
    analysis_id: str = Query("", description="分析任务 ID"),
):
    """生成单个场景的图片"""
    project_id = _get_project_id_from_query(analysis_id)
    
    # 设置项目上下文
    if project_id:
        set_project_context(project_id)
    
    # 构建完整提示词
    full_prompt = request.prompt
    if request.time_of_day:
        full_prompt = f"{full_prompt}, {request.time_of_day} time"
    if request.weather:
        full_prompt = f"{full_prompt}, {request.weather} weather"
    
    # 创建 Asset 记录（无论同步还是异步都需要）
    asset_result_str = create_asset.invoke({
        "owner_type": "scene",
        "owner_id": request.scene_id,
        "asset_type": "image",
        "asset_category": "background",
        "view_type": "wide",
        "prompt_used": full_prompt,
        "generation_mode": "txt2img",
        "model_id": request.model,
    })
    asset_result = json.loads(asset_result_str)
    
    if not asset_result.get("success"):
        raise HTTPException(status_code=500, detail=asset_result.get("error", "创建素材记录失败"))
    
    asset_id = asset_result["asset_id"]
    
    if request.sync:
        result = generate_image_sync(
            prompt=full_prompt,
            model=request.model,
            size=request.size,
            aspect_ratio=request.aspect_ratio,
        )
        
        # 更新 Asset 状态
        if result.get("success"):
            urls = result.get("urls", [])
            files = result.get("files", [])
            
            # 同步模式下自动下载到本地
            if urls and project_id and not files:
                save_dir = get_asset_storage_path(
                    project_id=project_id,
                    owner_type="scene",
                    owner_id=request.scene_id,
                    asset_id=asset_id
                )
                local_files = []
                for idx, url in enumerate(urls):
                    filename = f"{asset_id[:8]}_{idx}" if len(urls) > 1 else asset_id[:8]
                    local_path = download_image_to_local(url, save_dir, filename)
                    if local_path:
                        local_files.append(local_path)
                if local_files:
                    files = local_files
                    result["files"] = files
            
            # 获取文件格式
            file_format = "png"
            if files:
                if files[0].endswith(".jpg") or files[0].endswith(".jpeg"):
                    file_format = "jpg"
                elif files[0].endswith(".webp"):
                    file_format = "webp"
            
            set_asset_status.invoke({
                "asset_id": asset_id,
                "status": "completed",
                "file_url": urls[0] if urls else "",
                "file_path": files[0] if files else "",
                "file_format": file_format,
            })
        else:
            set_asset_status.invoke({
                "asset_id": asset_id,
                "status": "failed",
                "error_message": result.get("error", "生成失败"),
            })
        
        return ImageResultResponse(**result)
    
    result = _create_image_task(
        entity_type="scene",
        entity_id=request.scene_id,
        prompt=full_prompt,
        model=request.model,
        size=request.size,
        aspect_ratio=request.aspect_ratio,
        priority=request.priority,
        project_id=project_id,
        asset_id=asset_id,
    )
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "创建任务失败"))
    
    return TaskResponse(
        success=True,
        task_id=result["task_id"],
        message=result.get("message", "任务已创建")
    )


@router.post("/images/scenes/batch", response_model=BatchTaskResponse, summary="批量场景生图")
async def batch_generate_scene_images(
    request: BatchSceneRequest,
    analysis_id: str = Query(..., description="分析任务 ID"),
):
    """
    批量生成场景图片
    
    - pending_only=True 时，只处理没有 completed 状态素材的场景
    """
    from backend.db_tools.base_tools import get_db_session
    from backend.models.project_db import Scene, ProjectAsset
    from sqlalchemy import and_, exists
    
    project_id = _get_project_id_from_query(analysis_id)
    
    # 设置项目上下文
    if project_id:
        set_project_context(project_id)
    
    session = get_db_session()
    
    try:
        # 构建基础查询
        query = session.query(Scene).filter(Scene.is_visible == True)
        
        # 如果指定了场景 ID，添加过滤条件
        if request.scene_ids:
            query = query.filter(Scene.id.in_(request.scene_ids))
        
        # 如果 pending_only=True，排除已有 completed 素材的场景
        if request.pending_only:
            completed_asset_exists = exists().where(
                and_(
                    ProjectAsset.owner_type == 'scene',
                    ProjectAsset.owner_id == Scene.id,
                    ProjectAsset.asset_type == 'image',
                    ProjectAsset.status == 'completed',
                    ProjectAsset.is_current == True
                )
            )
            query = query.filter(~completed_asset_exists)
        
        # 限制数量
        scenes = query.limit(500).all()
        
        if not scenes:
            return BatchTaskResponse(
                success=True,
                total_count=0,
                message="没有需要生成的场景"
            )
        
        # 构建任务列表（同时创建 Asset 记录）
        tasks = []
        for scene in scenes:
            # 使用场景的 prompt 或基于 name + description 构建
            prompt = scene.prompt or f"{scene.name}, {scene.description or 'high quality background'}"
            
            # 为每个场景创建 Asset 记录
            asset_result_str = create_asset.invoke({
                "owner_type": "scene",
                "owner_id": scene.id,
                "asset_type": "image",
                "asset_category": "background",
                "view_type": "wide",
                "prompt_used": prompt,
                "generation_mode": "txt2img",
                "model_id": request.model,
            })
            asset_result = json.loads(asset_result_str)
            
            if not asset_result.get("success"):
                # 创建 Asset 失败，跳过该场景
                continue
            
            asset_id = asset_result["asset_id"]
            
            tasks.append({
                "entity_type": "scene",
                "entity_id": scene.id,
                "task_subtype": "txt2img",
                "input_params": {
                    "prompt": prompt,
                    "model": request.model,
                    "size": request.size,
                    "aspect_ratio": request.aspect_ratio,
                    "asset_id": asset_id,  # 关联 Asset
                }
            })
    finally:
        session.close()
    
    if not tasks:
        return BatchTaskResponse(
            success=True,
            total_count=0,
            message="没有有效的场景任务"
        )
    
    result_str = create_batch.invoke({
        "name": f"场景批量生成 {datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "batch_type": "image_batch",
        "tasks_json": json.dumps(tasks, ensure_ascii=False),
        "project_id": project_id,
        "priority": request.priority,
    })
    
    result = json.loads(result_str)
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "创建批次失败"))
    
    return BatchTaskResponse(
        success=True,
        batch_id=result["batch_id"],
        total_count=result["total_count"],
        task_ids=result.get("task_ids", []),
        message=result.get("message", "批次任务已创建")
    )


# ============================================================================
#                              道具图片生成
# ============================================================================

@router.post("/images/prop", response_model=None, summary="单个道具生图")
async def generate_prop_image(
    request: PropImageRequest,
    analysis_id: str = Query("", description="分析任务 ID"),
):
    """生成单个道具的图片"""
    project_id = _get_project_id_from_query(analysis_id)
    
    # 设置项目上下文
    if project_id:
        set_project_context(project_id)
    
    # 创建 Asset 记录（无论同步还是异步都需要）
    asset_result_str = create_asset.invoke({
        "owner_type": "prop",
        "owner_id": request.prop_id,
        "asset_type": "image",
        "asset_category": "item",
        "view_type": request.view_type,
        "prompt_used": request.prompt,
        "generation_mode": "txt2img",
        "model_id": request.model,
    })
    asset_result = json.loads(asset_result_str)
    
    if not asset_result.get("success"):
        raise HTTPException(status_code=500, detail=asset_result.get("error", "创建素材记录失败"))
    
    asset_id = asset_result["asset_id"]
    
    if request.sync:
        result = generate_image_sync(
            prompt=request.prompt,
            model=request.model,
            size=request.size,
            aspect_ratio=request.aspect_ratio,
        )
        
        # 更新 Asset 状态
        if result.get("success"):
            urls = result.get("urls", [])
            files = result.get("files", [])
            
            # 同步模式下自动下载到本地
            if urls and project_id and not files:
                save_dir = get_asset_storage_path(
                    project_id=project_id,
                    owner_type="prop",
                    owner_id=request.prop_id,
                    asset_id=asset_id
                )
                local_files = []
                for idx, url in enumerate(urls):
                    filename = f"{asset_id[:8]}_{idx}" if len(urls) > 1 else asset_id[:8]
                    local_path = download_image_to_local(url, save_dir, filename)
                    if local_path:
                        local_files.append(local_path)
                if local_files:
                    files = local_files
                    result["files"] = files
            
            # 获取文件格式
            file_format = "png"
            if files:
                if files[0].endswith(".jpg") or files[0].endswith(".jpeg"):
                    file_format = "jpg"
                elif files[0].endswith(".webp"):
                    file_format = "webp"
            
            set_asset_status.invoke({
                "asset_id": asset_id,
                "status": "completed",
                "file_url": urls[0] if urls else "",
                "file_path": files[0] if files else "",
                "file_format": file_format,
            })
        else:
            set_asset_status.invoke({
                "asset_id": asset_id,
                "status": "failed",
                "error_message": result.get("error", "生成失败"),
            })
        
        return ImageResultResponse(**result)
    
    result = _create_image_task(
        entity_type="prop",
        entity_id=request.prop_id,
        prompt=request.prompt,
        model=request.model,
        size=request.size,
        aspect_ratio=request.aspect_ratio,
        priority=request.priority,
        project_id=project_id,
        extra_params={"view_type": request.view_type},
        asset_id=asset_id,
    )
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "创建任务失败"))
    
    return TaskResponse(
        success=True,
        task_id=result["task_id"],
        message=result.get("message", "任务已创建")
    )


@router.post("/images/props/batch", response_model=BatchTaskResponse, summary="批量道具生图")
async def batch_generate_prop_images(
    request: BatchPropRequest,
    analysis_id: str = Query(..., description="分析任务 ID"),
):
    """
    批量生成道具图片
    
    - pending_only=True 时，只处理没有 completed 状态素材的道具
    """
    from backend.db_tools.base_tools import get_db_session
    from backend.models.project_db import Prop, ProjectAsset
    from sqlalchemy import and_, exists
    
    project_id = _get_project_id_from_query(analysis_id)
    
    # 设置项目上下文
    if project_id:
        set_project_context(project_id)
    
    session = get_db_session()
    
    try:
        # 构建基础查询
        query = session.query(Prop).filter(Prop.is_visible == True)
        
        # 如果指定了道具 ID，添加过滤条件
        if request.prop_ids:
            query = query.filter(Prop.id.in_(request.prop_ids))
        
        # 如果 pending_only=True，排除已有 completed 素材的道具
        if request.pending_only:
            completed_asset_exists = exists().where(
                and_(
                    ProjectAsset.owner_type == 'prop',
                    ProjectAsset.owner_id == Prop.id,
                    ProjectAsset.asset_type == 'image',
                    ProjectAsset.status == 'completed',
                    ProjectAsset.is_current == True
                )
            )
            query = query.filter(~completed_asset_exists)
        
        # 限制数量
        props = query.limit(500).all()
        
        if not props:
            return BatchTaskResponse(
                success=True,
                total_count=0,
                message="没有需要生成的道具"
            )
        
        # 构建任务列表（同时创建 Asset 记录）
        tasks = []
        for prop in props:
            # 使用道具的 prompt 或基于 name + description 构建
            prompt = prop.prompt or f"{prop.name}, {prop.description or 'high quality item'}"
            
            # 为每个道具创建 Asset 记录
            asset_result_str = create_asset.invoke({
                "owner_type": "prop",
                "owner_id": prop.id,
                "asset_type": "image",
                "asset_category": "item",
                "view_type": "front",
                "prompt_used": prompt,
                "generation_mode": "txt2img",
                "model_id": request.model,
            })
            asset_result = json.loads(asset_result_str)
            
            if not asset_result.get("success"):
                # 创建 Asset 失败，跳过该道具
                continue
            
            asset_id = asset_result["asset_id"]
            
            tasks.append({
                "entity_type": "prop",
                "entity_id": prop.id,
                "task_subtype": "txt2img",
                "input_params": {
                    "prompt": prompt,
                    "model": request.model,
                    "size": request.size,
                    "aspect_ratio": request.aspect_ratio,
                    "asset_id": asset_id,  # 关联 Asset
                }
            })
    finally:
        session.close()
    
    if not tasks:
        return BatchTaskResponse(
            success=True,
            total_count=0,
            message="没有有效的道具任务"
        )
    
    result_str = create_batch.invoke({
        "name": f"道具批量生成 {datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "batch_type": "image_batch",
        "tasks_json": json.dumps(tasks, ensure_ascii=False),
        "project_id": project_id,
        "priority": request.priority,
    })
    
    result = json.loads(result_str)
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "创建批次失败"))
    
    return BatchTaskResponse(
        success=True,
        batch_id=result["batch_id"],
        total_count=result["total_count"],
        task_ids=result.get("task_ids", []),
        message=result.get("message", "批次任务已创建")
    )


# ============================================================================
#                              分镜图片生成
# ============================================================================

@router.post("/images/shot", response_model=None, summary="单个分镜生图")
async def generate_shot_image(
    request: ShotImageRequest,
    analysis_id: str = Query("", description="分析任务 ID"),
):
    """生成单个分镜的图片"""
    project_id = _get_project_id_from_query(analysis_id)
    
    # 设置项目上下文
    if project_id:
        set_project_context(project_id)
    
    full_prompt = request.prompt
    if request.camera_angle:
        full_prompt = f"{full_prompt}, {request.camera_angle} shot"
    
    # 创建 Asset 记录（无论同步还是异步都需要）
    asset_result_str = create_asset.invoke({
        "owner_type": "shot",
        "owner_id": request.shot_id,
        "asset_type": "image",
        "asset_category": "keyframe",
        "view_type": request.camera_angle or "wide",
        "prompt_used": full_prompt,
        "generation_mode": "txt2img",
        "model_id": request.model,
    })
    asset_result = json.loads(asset_result_str)
    
    if not asset_result.get("success"):
        raise HTTPException(status_code=500, detail=asset_result.get("error", "创建素材记录失败"))
    
    asset_id = asset_result["asset_id"]
    
    if request.sync:
        result = generate_image_sync(
            prompt=full_prompt,
            model=request.model,
            size=request.size,
            aspect_ratio=request.aspect_ratio,
        )
        
        # 更新 Asset 状态
        if result.get("success"):
            urls = result.get("urls", [])
            files = result.get("files", [])
            
            # 同步模式下自动下载到本地
            if urls and project_id and not files:
                save_dir = get_asset_storage_path(
                    project_id=project_id,
                    owner_type="shot",
                    owner_id=request.shot_id,
                    asset_id=asset_id
                )
                local_files = []
                for idx, url in enumerate(urls):
                    filename = f"{asset_id[:8]}_{idx}" if len(urls) > 1 else asset_id[:8]
                    local_path = download_image_to_local(url, save_dir, filename)
                    if local_path:
                        local_files.append(local_path)
                if local_files:
                    files = local_files
                    result["files"] = files
            
            # 获取文件格式
            file_format = "png"
            if files:
                if files[0].endswith(".jpg") or files[0].endswith(".jpeg"):
                    file_format = "jpg"
                elif files[0].endswith(".webp"):
                    file_format = "webp"
            
            set_asset_status.invoke({
                "asset_id": asset_id,
                "status": "completed",
                "file_url": urls[0] if urls else "",
                "file_path": files[0] if files else "",
                "file_format": file_format,
            })
        else:
            set_asset_status.invoke({
                "asset_id": asset_id,
                "status": "failed",
                "error_message": result.get("error", "生成失败"),
            })
        
        return ImageResultResponse(**result)
    
    result = _create_image_task(
        entity_type="shot",
        entity_id=request.shot_id,
        prompt=full_prompt,
        model=request.model,
        size=request.size,
        aspect_ratio=request.aspect_ratio,
        priority=request.priority,
        project_id=project_id,
        extra_params={"camera_angle": request.camera_angle},
        asset_id=asset_id,
    )
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "创建任务失败"))
    
    return TaskResponse(
        success=True,
        task_id=result["task_id"],
        message=result.get("message", "任务已创建")
    )


@router.post("/images/shots/batch", response_model=BatchTaskResponse, summary="批量分镜生图")
async def batch_generate_shot_images(
    request: BatchShotRequest,
    analysis_id: str = Query(..., description="分析任务 ID"),
):
    """
    批量生成分镜图片
    
    - shot_ids: 指定分镜 ID 列表
    - scene_ids: 按场景筛选分镜
    - pending_only: 只生成待生成状态的分镜
    """
    from backend.db_tools.base_tools import get_db_session
    from backend.models.project_db import Shot, ProjectAsset
    from sqlalchemy import and_, exists
    
    project_id = _get_project_id_from_query(analysis_id)
    
    # 设置项目上下文
    if project_id:
        set_project_context(project_id)
    
    session = get_db_session()
    
    try:
        # 构建基础查询
        shots_query = session.query(Shot).filter(Shot.is_visible == True)
        
        # 如果指定了分镜 ID，添加过滤条件
        if request.shot_ids:
            shots_query = shots_query.filter(Shot.id.in_(request.shot_ids))
        elif request.scene_ids:
            # 按场景筛选
            shots_query = shots_query.filter(Shot.scene_id.in_(request.scene_ids))
        
        # 如果 pending_only=True，排除已有 completed 素材的分镜
        if request.pending_only:
            completed_asset_exists = exists().where(
                and_(
                    ProjectAsset.owner_type == 'shot',
                    ProjectAsset.owner_id == Shot.id,
                    ProjectAsset.asset_type == 'image',
                    ProjectAsset.status == 'completed',
                    ProjectAsset.is_current == True
                )
            )
            shots_query = shots_query.filter(~completed_asset_exists)
        
        shots_query = shots_query.order_by(Shot.scene_id, Shot.shot_number).limit(1000)
        shots = shots_query.all()
        
        if not shots:
            return BatchTaskResponse(
                success=True,
                total_count=0,
                message="没有需要生成的分镜"
            )
        
        # 构建任务（同时创建 Asset 记录）
        tasks = []
        for shot in shots:
            # 使用分镜的 image_prompt 或 action_description 作为 prompt
            prompt = shot.image_prompt or shot.action_description or "A cinematic shot scene"
            
            # 为每个分镜创建 Asset 记录
            asset_result_str = create_asset.invoke({
                "owner_type": "shot",
                "owner_id": shot.id,
                "asset_type": "image",
                "asset_category": "keyframe",
                "view_type": shot.camera_movement or "wide",
                "prompt_used": prompt,
                "generation_mode": "txt2img",
                "model_id": request.model,
            })
            asset_result = json.loads(asset_result_str)
            
            if not asset_result.get("success"):
                # 创建 Asset 失败，跳过该分镜
                continue
            
            asset_id = asset_result["asset_id"]
            
            tasks.append({
                "entity_type": "shot",
                "entity_id": shot.id,
                "task_subtype": "txt2img",
                "input_params": {
                    "prompt": prompt,
                    "model": request.model,
                    "size": request.size,
                    "aspect_ratio": request.aspect_ratio,
                    "asset_id": asset_id,  # 关联 Asset
                }
            })
    finally:
        session.close()
    
    if not tasks:
        return BatchTaskResponse(
            success=True,
            total_count=0,
            message="没有有效的分镜任务"
        )
    
    result_str = create_batch.invoke({
        "name": f"分镜批量生成 {datetime.now().strftime('%Y%m%d_%H%M%S')}",
        "batch_type": "image_batch",
        "tasks_json": json.dumps(tasks, ensure_ascii=False),
        "project_id": project_id,
        "priority": request.priority,
    })
    
    result = json.loads(result_str)
    
    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "创建批次失败"))
    
    return BatchTaskResponse(
        success=True,
        batch_id=result["batch_id"],
        total_count=result["total_count"],
        task_ids=result.get("task_ids", []),
        message=result.get("message", "批次任务已创建")
    )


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
                    # 非阻塞获取事件
                    event = event_queue.get_nowait()
                    
                    # 如果指定了 batch_id，只发送该批次的事件
                    if batch_id:
                        task_batch_id = event.get("batch_id", "")
                        if task_batch_id and task_batch_id != batch_id:
                            continue
                    
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                    
                except Exception:
                    # 队列为空，等待
                    await asyncio.sleep(0.5)
                    
                    # 发送心跳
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

