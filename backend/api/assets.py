# -*- coding: utf-8 -*-
"""
统一素材中心 API

基于 docs/asset_hub_architecture.md 设计文档实现

提供素材的增删改查、关联查询、版本管理等接口
"""
import os
from pathlib import Path
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Query, Path as PathParam, Depends
from fastapi.responses import FileResponse

from ..models.asset_models import (
    AssetType, AssetSubtype, AssetStatus, RelationType,
    AssetCreate, AssetUpdate, AssetInfo, AssetQueryParams,
    AssetListResponse, AssetDetailResponse, AssetGenerateRequest, AssetGenerateResponse,
    AssetHistoryResponse, AssetDeleteResponse,
    CharacterAssetsResponse, ShotAssetsResponse,
    AssetEntityLinkCreate, AssetEntityLinkInfo,
    PromptTemplateCreate, PromptTemplateInfo, PromptTemplateListResponse,
    PromptOptimizeRequest, PromptOptimizeResponse,
)
from ..services.asset_service import get_asset_service, AssetService


router = APIRouter()


# ============ 辅助函数 ============

def get_service() -> AssetService:
    """获取 AssetService 实例"""
    return get_asset_service()


# ============ 素材列表与查询 ============

@router.get("", response_model=AssetListResponse, summary="获取素材列表")
async def list_assets(
    asset_type: Optional[AssetType] = Query(None, description="素材类型: image/video/audio"),
    asset_subtype: Optional[AssetSubtype] = Query(None, description="素材子类: character/scene/shot"),
    asset_category: Optional[str] = Query(None, description="素材类别: portrait/keyframe等"),
    owner_type: Optional[str] = Query(None, description="所有者类型"),
    owner_id: Optional[int] = Query(None, description="所有者ID"),
    analysis_id: Optional[str] = Query(None, description="分析记录UUID"),
    status: Optional[AssetStatus] = Query(None, description="素材状态"),
    is_current: Optional[bool] = Query(None, description="是否为当前版本"),
    limit: int = Query(50, ge=1, le=200, description="返回数量限制"),
    offset: int = Query(0, ge=0, description="偏移量"),
):
    """
    获取素材列表（支持多条件过滤）
    
    可选过滤条件：
    - **asset_type**: 素材大类 (image/video/audio)
    - **asset_subtype**: 素材子类 (character/scene/shot)
    - **asset_category**: 素材类别 (portrait/full_body/keyframe 等)
    - **owner_type**: 所有者类型 (character/scene/shot/dialogue)
    - **owner_id**: 所有者ID
    - **analysis_id**: 分析记录UUID
    - **status**: 状态过滤
    - **is_current**: 是否只返回当前版本
    """
    try:
        service = get_service()
        
        params = AssetQueryParams(
            asset_type=asset_type,
            asset_subtype=asset_subtype,
            asset_category=asset_category,
            owner_type=owner_type,
            owner_id=owner_id,
            analysis_id=analysis_id,
            status=status,
            is_current=is_current,
            limit=limit,
            offset=offset,
        )
        
        assets, total = service.list_assets(params)
        
        return AssetListResponse(
            success=True,
            message=f"获取到 {len(assets)} 个素材",
            total=total,
            assets=[service._asset_to_info(a) for a in assets]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取素材列表失败: {str(e)}")


@router.get("/by-entity", response_model=AssetListResponse, summary="按实体查询素材")
async def get_assets_by_entity(
    entity_type: str = Query(..., description="实体类型: character/scene/shot"),
    entity_id: int = Query(..., description="实体ID"),
    relation: Optional[str] = Query(None, description="关联类型: owner/appears_in/reference"),
):
    """
    按实体查询关联的素材
    
    - **entity_type**: 实体类型 (character/scene/shot/dialogue)
    - **entity_id**: 实体ID
    - **relation**: 可选的关联类型过滤
    """
    try:
        service = get_service()
        assets = service.get_assets_by_entity(entity_type, entity_id, relation)
        
        return AssetListResponse(
            success=True,
            message=f"获取到 {len(assets)} 个关联素材",
            total=len(assets),
            assets=[service._asset_to_info(a) for a in assets]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


# ============ 素材详情 ============

@router.get("/{asset_id}", response_model=AssetDetailResponse, summary="获取素材详情")
async def get_asset_detail(
    asset_id: str = PathParam(..., description="素材ID")
):
    """
    获取素材详情及其关联信息
    
    - **asset_id**: 素材UUID
    """
    try:
        service = get_service()
        asset, links = service.get_asset_with_links(asset_id)
        
        if not asset:
            raise HTTPException(status_code=404, detail=f"素材不存在: {asset_id}")
        
        return AssetDetailResponse(
            success=True,
            message="获取素材详情成功",
            asset=service._asset_to_info(asset),
            links=[service._link_to_info(link) for link in links]
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取素材详情失败: {str(e)}")


@router.get("/{asset_id}/file", summary="获取素材文件")
async def get_asset_file(
    asset_id: str = PathParam(..., description="素材ID")
):
    """
    获取素材文件
    
    直接返回素材的原始文件（图片/视频/音频）
    """
    try:
        service = get_service()
        asset = service.get_asset(asset_id)
        
        if not asset:
            raise HTTPException(status_code=404, detail=f"素材不存在: {asset_id}")
        
        if not asset.file_path:
            raise HTTPException(status_code=404, detail="素材无本地文件")
        
        file_path = Path(asset.file_path)
        if not file_path.exists():
            raise HTTPException(status_code=404, detail=f"文件不存在: {asset.file_path}")
        
        # 根据文件类型确定 media_type
        media_type_map = {
            '.png': 'image/png',
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.gif': 'image/gif',
            '.webp': 'image/webp',
            '.mp4': 'video/mp4',
            '.webm': 'video/webm',
            '.mp3': 'audio/mpeg',
            '.wav': 'audio/wav',
        }
        suffix = file_path.suffix.lower()
        media_type = media_type_map.get(suffix, 'application/octet-stream')
        
        return FileResponse(
            path=str(file_path),
            media_type=media_type,
            filename=file_path.name
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取文件失败: {str(e)}")


@router.get("/{asset_id}/thumbnail", summary="获取素材缩略图")
async def get_asset_thumbnail(
    asset_id: str = PathParam(..., description="素材ID")
):
    """
    获取素材缩略图
    
    如果无缩略图，返回原文件
    """
    try:
        service = get_service()
        asset = service.get_asset(asset_id)
        
        if not asset:
            raise HTTPException(status_code=404, detail=f"素材不存在: {asset_id}")
        
        # 优先使用缩略图
        file_path = asset.thumbnail_path or asset.file_path
        
        if not file_path:
            raise HTTPException(status_code=404, detail="素材无文件")
        
        path = Path(file_path)
        if not path.exists():
            raise HTTPException(status_code=404, detail="文件不存在")
        
        return FileResponse(
            path=str(path),
            media_type="image/jpeg",
            filename=path.name
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取缩略图失败: {str(e)}")


# ============ 素材版本管理 ============

@router.get("/{asset_id}/history", response_model=AssetHistoryResponse, summary="获取版本历史")
async def get_asset_history(
    asset_id: str = PathParam(..., description="素材ID")
):
    """
    获取素材的版本历史
    
    返回从最新到最旧的所有版本列表
    """
    try:
        service = get_service()
        history = service.get_version_history(asset_id)
        
        if not history:
            raise HTTPException(status_code=404, detail=f"素材不存在: {asset_id}")
        
        # 找到当前版本
        current = next((a for a in history if a.is_current), history[0])
        
        return AssetHistoryResponse(
            success=True,
            message=f"获取到 {len(history)} 个版本",
            current_version=current.version,
            total_versions=len(history),
            history=[service._asset_to_info(a) for a in history]
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取版本历史失败: {str(e)}")


@router.post("/{asset_id}/set-current", response_model=AssetDetailResponse, summary="设为当前版本")
async def set_current_version(
    asset_id: str = PathParam(..., description="素材ID")
):
    """
    将指定版本设为当前版本
    """
    try:
        service = get_service()
        asset = service.set_current_version(asset_id)
        
        if not asset:
            raise HTTPException(status_code=404, detail=f"素材不存在: {asset_id}")
        
        return AssetDetailResponse(
            success=True,
            message="已设为当前版本",
            asset=service._asset_to_info(asset),
            links=[]
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"设置失败: {str(e)}")


# ============ 素材删除 ============

@router.delete("/{asset_id}", response_model=AssetDeleteResponse, summary="删除素材")
async def delete_asset(
    asset_id: str = PathParam(..., description="素材ID"),
    delete_file: bool = Query(False, description="是否同时删除文件")
):
    """
    删除素材
    
    - **asset_id**: 素材ID
    - **delete_file**: 是否同时删除本地文件
    """
    try:
        service = get_service()
        success, deleted_files = service.delete_asset(asset_id, delete_file)
        
        if not success:
            raise HTTPException(status_code=404, detail=f"素材不存在: {asset_id}")
        
        return AssetDeleteResponse(
            success=True,
            message="素材已删除",
            deleted_id=asset_id,
            deleted_files=deleted_files
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除失败: {str(e)}")


# ============ 图片素材生成 ============

@router.post("/images/generate", response_model=AssetGenerateResponse, summary="通用图片生成")
async def generate_image(request: AssetGenerateRequest):
    """
    通用图片生成入口
    
    根据请求参数生成图片素材，支持：
    - 文生图 (txt2img)
    - 图生图 (img2img)
    - 局部重绘 (inpaint)
    
    生成为异步任务，立即返回素材ID和任务ID
    """
    try:
        service = get_service()
        
        # 创建素材记录
        asset_create = AssetCreate(
            asset_type=AssetType.IMAGE,
            asset_subtype=AssetSubtype(request.owner_type) if request.owner_type in [s.value for s in AssetSubtype] else AssetSubtype.SHOT,
            asset_category=request.category,
            owner_type=request.owner_type,
            owner_id=request.owner_id,
            analysis_id=request.analysis_id,
            generation_mode=request.mode,
            model_id=request.model_id,
            prompt_cn=request.prompt_cn,
            prompt_en=request.prompt_en,
            negative_prompt=request.negative_prompt,
            style_anchor=request.style_anchor,
        )
        
        # 设置生成参数
        gen_params = {}
        if request.size:
            gen_params['size'] = request.size
        if request.aspect_ratio:
            gen_params['aspect_ratio'] = request.aspect_ratio
        if request.seed:
            gen_params['seed'] = request.seed
        if request.reference_image_url:
            gen_params['reference_image_url'] = request.reference_image_url
        if request.extra_params:
            gen_params.update(request.extra_params)
        
        asset_create.generation_params = gen_params if gen_params else None
        
        asset = service.create_asset(asset_create)
        
        # TODO: 这里应该创建异步任务来调用图片生成服务
        # 目前只创建素材记录，实际生成逻辑需要与 ImageModelProvider 集成
        
        return AssetGenerateResponse(
            success=True,
            message="素材记录已创建，生成任务待实现",
            asset_id=asset.id,
            task_id=None,  # 异步任务ID
            status=AssetStatus.PENDING,
            asset=service._asset_to_info(asset)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建失败: {str(e)}")


@router.post("/images/character", response_model=AssetGenerateResponse, summary="角色图片生成")
async def generate_character_image(
    character_id: int = Query(..., description="角色ID"),
    category: str = Query("portrait", description="图片类别: portrait/full_body/expression等"),
    prompt_cn: Optional[str] = Query(None, description="中文提示词（可选，默认使用角色提示词）"),
    model: str = Query("seedream-4.5", description="绘图模型: seedream-4.5/seedream-4.0"),
    size: str = Query("2K", description="图像分辨率: 2K/4K"),
    aspect_ratio: str = Query("3:4", description="宽高比: 3:4(人像)/1:1(头像)"),
    analysis_id: Optional[str] = Query(None, description="分析记录ID"),
):
    """
    角色图片生成（实际生成）
    
    为指定角色生成指定类别的图片，调用绘图模型完成生成。
    - 自动创建 Asset 素材记录
    - 支持版本控制（每次生成新版本）
    - 同步更新 Character 表
    """
    try:
        from ..models.analysis_db import get_database, Character, NovelAnalysis
        
        db = get_database()
        session = db.get_session()
        
        try:
            # 获取角色信息
            character = session.query(Character).filter(Character.id == character_id).first()
            if not character:
                raise HTTPException(status_code=404, detail=f"角色不存在: {character_id}")
            
            # 确定 analysis_uuid
            if analysis_id:
                final_analysis_id = analysis_id
            else:
                # 从角色的 analysis_id 获取 uuid
                analysis = session.query(NovelAnalysis).filter(
                    NovelAnalysis.id == character.analysis_id
                ).first()
                if not analysis:
                    raise HTTPException(status_code=400, detail="无法确定分析记录ID")
                final_analysis_id = analysis.analysis_id
            
            char_name = character.name
        finally:
            session.close()
        
        # 调用素材服务生成图片
        service = get_service()
        asset, error = await service.generate_character_image_async(
            character_id=character_id,
            analysis_uuid=final_analysis_id,
            size=size,
            aspect_ratio=aspect_ratio,
            category=category,
            prompt_override=prompt_cn,
            model=model,
        )
        
        if error:
            if "不存在" in error:
                raise HTTPException(status_code=404, detail=error)
            elif "没有绘画提示词" in error:
                raise HTTPException(status_code=400, detail=error)
            else:
                return AssetGenerateResponse(
                    success=False,
                    message=error,
                    asset_id=None,
                    status=AssetStatus.FAILED,
                )
        
        return AssetGenerateResponse(
            success=True,
            message=f"角色 '{char_name}' 的 {category} 图片生成成功",
            asset_id=asset.id,
            status=AssetStatus.COMPLETED,
            asset=service._asset_to_info(asset)
        )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成失败: {str(e)}")


@router.post("/images/shot", response_model=AssetGenerateResponse, summary="分镜图片生成")
async def generate_shot_image_api(
    shot_id: int = Query(..., description="镜头ID"),
    prompt_cn: Optional[str] = Query(None, description="中文提示词（可选，默认使用镜头提示词）"),
    model: str = Query("seedream-4.5", description="绘图模型: seedream-4.5/seedream-4.0"),
    size: str = Query("2K", description="图像分辨率: 2K/4K"),
    aspect_ratio: str = Query("16:9", description="宽高比: 16:9(横屏)/9:16(竖屏)/1:1"),
    analysis_id: Optional[str] = Query(None, description="分析记录ID"),
):
    """
    分镜图片生成（实际生成）
    
    为指定镜头生成关键帧图片，调用绘图模型完成生成。
    - 自动创建 Asset 素材记录
    - 自动创建角色关联（appears_in）
    - 支持角色参考图（图生图）
    """
    try:
        from ..models.analysis_db import get_database, StoryboardShot, StoryboardScene, NovelAnalysis
        
        db = get_database()
        session = db.get_session()
        
        try:
            # 获取镜头信息
            shot = session.query(StoryboardShot).filter(StoryboardShot.id == shot_id).first()
            if not shot:
                raise HTTPException(status_code=404, detail=f"镜头不存在: {shot_id}")
            
            # 确定 analysis_uuid
            if analysis_id:
                final_analysis_id = analysis_id
            else:
                # 从镜头的场景获取 analysis_id
                scene = session.query(StoryboardScene).filter(
                    StoryboardScene.id == shot.storyboard_scene_id
                ).first()
                if scene:
                    analysis = session.query(NovelAnalysis).filter(
                        NovelAnalysis.id == scene.analysis_id
                    ).first()
                    if analysis:
                        final_analysis_id = analysis.analysis_id
                    else:
                        raise HTTPException(status_code=400, detail="无法确定分析记录ID")
                else:
                    raise HTTPException(status_code=400, detail="无法确定分析记录ID")
        finally:
            session.close()
        
        # 调用素材服务生成图片
        service = get_service()
        asset, error = await service.generate_shot_image_async(
            shot_id=shot_id,
            analysis_uuid=final_analysis_id,
            size=size,
            aspect_ratio=aspect_ratio,
            prompt_override=prompt_cn,
            model=model,
        )
        
        if error:
            if "不存在" in error:
                raise HTTPException(status_code=404, detail=error)
            elif "没有绘画提示词" in error:
                raise HTTPException(status_code=400, detail=error)
            else:
                return AssetGenerateResponse(
                    success=False,
                    message=error,
                    asset_id=None,
                    status=AssetStatus.FAILED,
                )
        
        return AssetGenerateResponse(
            success=True,
            message=f"镜头 {shot_id} 的图片生成成功",
            asset_id=asset.id,
            status=AssetStatus.COMPLETED,
            asset=service._asset_to_info(asset)
        )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成失败: {str(e)}")


@router.post("/images/scene", response_model=AssetGenerateResponse, summary="场景图片生成")
async def generate_scene_image_api(
    scene_id: int = Query(..., description="场景ID"),
    prompt_cn: Optional[str] = Query(None, description="中文提示词（可选，默认使用场景提示词）"),
    model: str = Query("seedream-4.5", description="绘图模型: seedream-4.5/seedream-4.0"),
    size: str = Query("2K", description="图像分辨率: 2K/4K"),
    aspect_ratio: str = Query("16:9", description="宽高比: 16:9(横屏)/9:16(竖屏)/1:1"),
    analysis_id: Optional[str] = Query(None, description="分析记录ID"),
):
    """
    场景图片生成（实际生成）
    
    为指定场景生成环境图片，调用绘图模型完成生成。
    - 自动创建 Asset 素材记录
    - 支持版本控制
    """
    try:
        from ..models.analysis_db import get_database, Scene, NovelAnalysis
        
        db = get_database()
        session = db.get_session()
        
        try:
            # 获取场景信息
            scene = session.query(Scene).filter(Scene.id == scene_id).first()
            if not scene:
                raise HTTPException(status_code=404, detail=f"场景不存在: {scene_id}")
            
            # 确定 analysis_uuid
            if analysis_id:
                final_analysis_id = analysis_id
            else:
                analysis = session.query(NovelAnalysis).filter(
                    NovelAnalysis.id == scene.analysis_id
                ).first()
                if analysis:
                    final_analysis_id = analysis.analysis_id
                else:
                    raise HTTPException(status_code=400, detail="无法确定分析记录ID")
        finally:
            session.close()
        
        # 调用素材服务生成图片
        service = get_service()
        asset, error = await service.generate_scene_image_async(
            scene_id=scene_id,
            analysis_uuid=final_analysis_id,
            size=size,
            aspect_ratio=aspect_ratio,
            prompt_override=prompt_cn,
            model=model,
        )
        
        if error:
            if "不存在" in error:
                raise HTTPException(status_code=404, detail=error)
            elif "没有绘画提示词" in error:
                raise HTTPException(status_code=400, detail=error)
            else:
                return AssetGenerateResponse(
                    success=False,
                    message=error,
                    asset_id=None,
                    status=AssetStatus.FAILED,
                )
        
        return AssetGenerateResponse(
            success=True,
            message=f"场景 {scene_id} 的图片生成成功",
            asset_id=asset.id,
            status=AssetStatus.COMPLETED,
            asset=service._asset_to_info(asset)
        )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成失败: {str(e)}")


# ============ 批量图片生成 ============

from pydantic import BaseModel, Field

class BatchCharacterImageRequest(BaseModel):
    """批量角色图片生成请求"""
    character_ids: Optional[List[int]] = Field(default=None, description="指定要生成的角色ID列表")
    pending_only: bool = Field(default=True, description="是否只处理未生成的角色")
    category: str = Field(default="portrait", description="图片类别")
    model: str = Field(default="seedream-4.5", description="绘图模型")
    size: str = Field(default="2K", description="图像分辨率")
    aspect_ratio: str = Field(default="3:4", description="宽高比")



class BatchSceneImageRequest(BaseModel):
    """批量场景图片生成请求"""
    scene_ids: Optional[List[int]] = Field(default=None, description="指定要生成的场景ID列表")
    pending_only: bool = Field(default=True, description="是否只处理未生成的场景")
    model: str = Field(default="seedream-4.5", description="绘图模型")
    size: str = Field(default="2K", description="图像分辨率")
    aspect_ratio: str = Field(default="16:9", description="宽高比")


class BatchShotImageRequest(BaseModel):
    """批量分镜图片生成请求"""
    shot_ids: Optional[List[int]] = Field(default=None, description="指定要生成的镜头ID列表")
    scene_ids: Optional[List[int]] = Field(default=None, description="指定场景ID，生成该场景所有镜头")
    pending_only: bool = Field(default=True, description="是否只处理未生成的镜头")
    model: str = Field(default="seedream-4.5", description="绘图模型")
    size: str = Field(default="2K", description="图像分辨率")
    aspect_ratio: str = Field(default="16:9", description="宽高比")
    concurrency: int = Field(default=3, ge=1, le=10, description="并发数")


class BatchImageTaskResponse(BaseModel):
    """批量图片生成任务响应"""
    success: bool
    message: str
    task_id: Optional[str] = None
    total: int = 0
    analysis_id: Optional[str] = None


@router.post("/images/characters/batch", response_model=BatchImageTaskResponse, summary="批量角色图片生成")
async def batch_generate_character_images(
    analysis_id: str = Query(..., description="分析记录UUID"),
    request: BatchCharacterImageRequest = None,
):
    """
    批量生成角色图片（异步任务）
    
    创建后台任务批量生成角色图片，返回任务ID用于进度查询。
    """
    import asyncio
    from ..services.task_manager import get_task_manager, TaskType
    from ..models.analysis_db import get_database, Character, NovelAnalysis
    
    try:
        db = get_database()
        session = db.get_session()
        
        try:
            # 获取 analysis_db_id
            analysis = session.query(NovelAnalysis).filter(
                NovelAnalysis.analysis_id == analysis_id
            ).first()
            if not analysis:
                raise HTTPException(status_code=404, detail=f"分析记录不存在: {analysis_id}")
            analysis_db_id = analysis.id
            
            # 获取要处理的角色列表
            if request and request.character_ids:
                char_ids = request.character_ids
            else:
                query = session.query(Character).filter(Character.analysis_id == analysis_db_id)
                if request and request.pending_only:
                    # 同时处理 pending 和 failed 状态（failed 表示之前生成失败，需要重试）
                    query = query.filter(Character.image_status.in_(['pending', 'failed', None, '']))
                chars = query.all()
                char_ids = [c.id for c in chars]
            
            if not char_ids:
                return BatchImageTaskResponse(
                    success=True,
                    message="没有需要处理的角色",
                    total=0,
                    analysis_id=analysis_id
                )
        finally:
            session.close()
        
        # 创建任务
        manager = get_task_manager()
        task_id = manager.create_task(
            task_type=TaskType.BATCH_CHARACTER_IMAGE,
            project_path=analysis_id
        )
        
        # 后台执行
        async def run_batch():
            service = get_service()
            for char_id in char_ids:
                try:
                    await service.generate_character_image_async(
                        character_id=char_id,
                        analysis_uuid=analysis_id,
                        size=request.size if request else "2K",
                        aspect_ratio=request.aspect_ratio if request else "3:4",
                        category=request.category if request else "portrait",
                        model=request.model if request else "seedream-4.5",
                    )
                except Exception as e:
                    pass  # 单个失败不影响其他
            manager.complete_task(task_id, {"completed": len(char_ids)})
        
        asyncio.create_task(run_batch())
        
        return BatchImageTaskResponse(
            success=True,
            message=f"批量生成任务已创建，共 {len(char_ids)} 个角色待处理",
            task_id=task_id,
            total=len(char_ids),
            analysis_id=analysis_id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建任务失败: {str(e)}")



@router.post("/images/scenes/batch", response_model=BatchImageTaskResponse, summary="批量场景图片生成")
async def batch_generate_scene_images_api(
    analysis_id: str = Query(..., description="分析记录UUID"),
    request: BatchSceneImageRequest = None,
):
    """
    批量生成场景图片（异步任务）
    
    创建后台任务批量生成场景图片，返回任务ID用于进度查询。
    """
    import asyncio
    from ..services.task_manager import get_task_manager, TaskType
    from ..models.analysis_db import get_database, Scene, NovelAnalysis
    
    try:
        db = get_database()
        session = db.get_session()
        
        try:
            # 获取 analysis_db_id
            analysis = session.query(NovelAnalysis).filter(
                NovelAnalysis.analysis_id == analysis_id
            ).first()
            if not analysis:
                raise HTTPException(status_code=404, detail=f"分析记录不存在: {analysis_id}")
            analysis_db_id = analysis.id
            
            # 获取要处理的场景列表
            if request and request.scene_ids:
                scene_ids = request.scene_ids
            else:
                query = session.query(Scene).filter(Scene.analysis_id == analysis_db_id)
                if request and request.pending_only:
                    # 同时处理 pending 和 failed 状态
                    query = query.filter(Scene.image_status.in_(['pending', 'failed', None, '']))
                scenes = query.all()
                scene_ids = [s.id for s in scenes]
            
            if not scene_ids:
                return BatchImageTaskResponse(
                    success=True,
                    message="没有需要处理的场景",
                    total=0,
                    analysis_id=analysis_id
                )
        finally:
            session.close()
        
        # 创建任务
        manager = get_task_manager()
        task_id = manager.create_task(
            task_type=TaskType.BATCH_SCENE_IMAGE,
            project_path=analysis_id
        )
        
        # 后台执行
        async def run_batch():
            service = get_service()
            total = len(scene_ids)
            success_count = 0
            failed_count = 0
            completed_count = 0

            for scene_id in scene_ids:
                try:
                    asset, error = await service.generate_scene_image_async(
                        scene_id=scene_id,
                        analysis_uuid=analysis_id,
                        size=request.size if request else "2K",
                        aspect_ratio=request.aspect_ratio if request else "16:9",
                        model=request.model if request else "seedream-4.5",
                    )
                    
                    completed_count += 1
                    if asset and not error:
                        success_count += 1
                        # 发送单个场景完成事件
                        manager.publish_event(task_id, "scene_completed", {
                           "scene_id": scene_id,
                           "image_url": asset.file_url,
                           "image_path": asset.file_path,
                           "success": True,
                        })
                    else:
                        failed_count += 1
                        manager.publish_event(task_id, "scene_completed", {
                            "scene_id": scene_id,
                             "success": False,
                             "error": error or "生成失败",
                        })
                except Exception as e:
                    completed_count += 1
                    failed_count += 1
                    manager.publish_event(task_id, "scene_completed", {
                        "scene_id": scene_id,
                        "success": False,
                         "error": str(e),
                    })
                
                # 更新进度
                progress = int(completed_count / total * 100) if total > 0 else 100
                manager.update_progress(
                    task_id, 
                    progress, 
                    f"已完成 {completed_count}/{total} (成功: {success_count}, 失败: {failed_count})"
                )

            manager.complete_task(task_id, {
                "total": total,
                "success_count": success_count,
                "failed_count": failed_count,
            })
        
        asyncio.create_task(run_batch())
        
        return BatchImageTaskResponse(
            success=True,
            message=f"批量生成任务已创建，共 {len(scene_ids)} 个场景待处理",
            task_id=task_id,
            total=len(scene_ids),
            analysis_id=analysis_id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建任务失败: {str(e)}")


@router.post("/images/shots/batch", response_model=BatchImageTaskResponse, summary="批量分镜图片生成")
async def batch_generate_shot_images_api(
    analysis_id: str = Query(..., description="分析记录UUID"),
    request: BatchShotImageRequest = None,
):
    """
    批量生成分镜图片（异步任务）
    
    创建后台任务批量生成分镜图片，返回任务ID用于进度查询。
    自动为每个镜头创建角色关联。
    """
    import asyncio
    from ..services.task_manager import get_task_manager, TaskType
    from ..models.analysis_db import get_database, StoryboardShot, StoryboardScene, NovelAnalysis
    
    try:
        db = get_database()
        session = db.get_session()
        
        try:
            # 获取 analysis_db_id
            analysis = session.query(NovelAnalysis).filter(
                NovelAnalysis.analysis_id == analysis_id
            ).first()
            if not analysis:
                raise HTTPException(status_code=404, detail=f"分析记录不存在: {analysis_id}")
            analysis_db_id = analysis.id
            
            # 获取要处理的镜头列表
            if request and request.shot_ids:
                # 过滤掉没有 image_prompt 的镜头
                valid_shots = session.query(StoryboardShot).filter(
                    StoryboardShot.id.in_(request.shot_ids),
                    StoryboardShot.image_prompt.isnot(None),
                    StoryboardShot.image_prompt != '',
                ).all()
                shot_ids = [s.id for s in valid_shots]
            elif request and request.scene_ids:
                # 获取指定场景的所有镜头
                scenes = session.query(StoryboardScene).filter(
                    StoryboardScene.analysis_id == analysis_db_id,
                    StoryboardScene.scene_id.in_(request.scene_ids)
                ).all()
                scene_db_ids = [s.id for s in scenes]
                
                query = session.query(StoryboardShot).filter(
                    StoryboardShot.storyboard_scene_id.in_(scene_db_ids),
                    # 必须有 image_prompt 才能生成图片
                    StoryboardShot.image_prompt.isnot(None),
                    StoryboardShot.image_prompt != '',
                )
                if request.pending_only:
                    # 同时处理 pending 和 failed 状态（failed 表示之前生成失败，需要重试）
                    query = query.filter(StoryboardShot.image_status.in_(['pending', 'failed', None, '']))
                shots = query.all()
                shot_ids = [s.id for s in shots]
            else:
                # 获取所有镜头
                scenes = session.query(StoryboardScene).filter(
                    StoryboardScene.analysis_id == analysis_db_id
                ).all()
                scene_db_ids = [s.id for s in scenes]
                
                query = session.query(StoryboardShot).filter(
                    StoryboardShot.storyboard_scene_id.in_(scene_db_ids),
                    # 必须有 image_prompt 才能生成图片
                    StoryboardShot.image_prompt.isnot(None),
                    StoryboardShot.image_prompt != '',
                )
                if request and request.pending_only:
                    # 同时处理 pending 和 failed 状态（failed 表示之前生成失败，需要重试）
                    query = query.filter(StoryboardShot.image_status.in_(['pending', 'failed', None, '']))
                shots = query.all()
                shot_ids = [s.id for s in shots]
            
            if not shot_ids:
                # 进一步诊断：检查是否有镜头但没有 image_prompt
                all_shots_count = 0
                no_prompt_count = 0
                already_completed_count = 0
                
                if scene_db_ids:
                    all_shots = session.query(StoryboardShot).filter(
                        StoryboardShot.storyboard_scene_id.in_(scene_db_ids)
                    ).all()
                    all_shots_count = len(all_shots)
                    
                    for shot in all_shots:
                        if not shot.image_prompt or shot.image_prompt.strip() == '':
                            no_prompt_count += 1
                        elif shot.image_status not in ['pending', None, '']:
                            already_completed_count += 1
                
                # 根据诊断结果返回更明确的提示
                if all_shots_count == 0:
                    message = "没有找到任何分镜头"
                elif no_prompt_count == all_shots_count:
                    message = f"共有 {all_shots_count} 个镜头，但都没有图片提示词(image_prompt)，请先生成分镜描述"
                elif no_prompt_count > 0:
                    message = f"共有 {all_shots_count} 个镜头，其中 {no_prompt_count} 个没有提示词，{already_completed_count} 个已完成"
                elif request and request.pending_only and already_completed_count > 0:
                    message = f"所有 {all_shots_count} 个镜头都已生成图片（或不在pending状态）"
                else:
                    message = "没有需要处理的镜头"
                
                return BatchImageTaskResponse(
                    success=True,
                    message=message,
                    total=0,
                    analysis_id=analysis_id
                )
            
            # 预加载 shot 的 scene_id 映射（在 session 关闭前完成）
            shot_scene_map = {}
            for shot in session.query(StoryboardShot).filter(StoryboardShot.id.in_(shot_ids)).all():
                scene = session.query(StoryboardScene).filter(
                    StoryboardScene.id == shot.storyboard_scene_id
                ).first()
                shot_scene_map[shot.id] = scene.scene_id if scene else None
        finally:
            session.close()
        
        # 创建任务
        manager = get_task_manager()
        task_id = manager.create_task(
            task_type=TaskType.BATCH_SHOT_IMAGE,
            project_path=analysis_id
        )
        
        # 后台执行（带并发控制）
        async def run_batch():
            from ..services.asset_service import AssetService
            concurrency = request.concurrency if request else 3
            semaphore = asyncio.Semaphore(concurrency)
            total = len(shot_ids)
            success_count = 0
            failed_count = 0
            completed_count = 0
            
            async def gen_one(shot_id):
                nonlocal success_count, failed_count, completed_count
                async with semaphore:
                    # 每个任务使用独立的 service 实例，避免 session 污染
                    service = AssetService()
                    try:
                        asset, error = await service.generate_shot_image_async(
                            shot_id=shot_id,
                            analysis_uuid=analysis_id,
                            size=request.size if request else "2K",
                            aspect_ratio=request.aspect_ratio if request else "16:9",
                            model=request.model if request else "seedream-4.5",
                        )
                        if asset and not error:
                            success_count += 1
                            completed_count += 1
                            # 发送单个镜头完成事件
                            manager.publish_event(task_id, "shot_completed", {
                                "shot_id": shot_id,
                                "scene_id": shot_scene_map.get(shot_id),
                                "image_url": asset.file_url,
                                "image_path": asset.file_path,
                                "success": True,
                            })
                        else:
                            failed_count += 1
                            completed_count += 1
                            manager.publish_event(task_id, "shot_completed", {
                                "shot_id": shot_id,
                                "scene_id": shot_scene_map.get(shot_id),
                                "success": False,
                                "error": error or "生成失败",
                            })
                    except Exception as e:
                        failed_count += 1
                        completed_count += 1
                        manager.publish_event(task_id, "shot_completed", {
                            "shot_id": shot_id,
                            "scene_id": shot_scene_map.get(shot_id),
                            "success": False,
                            "error": str(e),
                        })
                    finally:
                        # 关闭 service 释放 session
                        service.close()
                    
                    # 更新进度
                    progress = int(completed_count / total * 100) if total > 0 else 100
                    manager.update_progress(
                        task_id, 
                        progress, 
                        f"已完成 {completed_count}/{total} (成功: {success_count}, 失败: {failed_count})"
                    )
            
            await asyncio.gather(*[gen_one(sid) for sid in shot_ids])
            manager.complete_task(task_id, {
                "total": total,
                "success_count": success_count,
                "failed_count": failed_count,
            })
        
        asyncio.create_task(run_batch())
        
        return BatchImageTaskResponse(
            success=True,
            message=f"批量生成任务已创建，共 {len(shot_ids)} 个镜头待处理",
            task_id=task_id,
            total=len(shot_ids),
            analysis_id=analysis_id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建任务失败: {str(e)}")


# ============ 角色素材视图 ============

@router.get("/characters/{character_id}/all", response_model=CharacterAssetsResponse, summary="获取角色所有素材")
async def get_character_all_assets(
    character_id: int = PathParam(..., description="角色ID")
):
    """
    获取角色的所有素材（直属 + 出镜）
    
    返回角色自己的所有素材（头像、全身图等）以及角色出镜的所有镜头素材
    """
    try:
        service = get_service()
        view = service.get_character_asset_view(character_id)
        
        if not view:
            raise HTTPException(status_code=404, detail=f"角色不存在: {character_id}")
        
        return CharacterAssetsResponse(
            success=True,
            message="获取角色素材成功",
            data=view
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取失败: {str(e)}")


@router.get("/characters/{character_id}/own", response_model=AssetListResponse, summary="获取角色直属素材")
async def get_character_own_assets(
    character_id: int = PathParam(..., description="角色ID"),
    category: Optional[str] = Query(None, description="按类别过滤: portrait/full_body等"),
):
    """
    获取角色直属素材
    
    只返回角色自己的素材（如头像、全身图），不包括出镜的镜头素材
    """
    try:
        service = get_service()
        
        params = AssetQueryParams(
            owner_type="character",
            owner_id=character_id,
            asset_category=category,
            is_current=True,
        )
        
        assets, total = service.list_assets(params)
        
        return AssetListResponse(
            success=True,
            message=f"获取到 {len(assets)} 个素材",
            total=total,
            assets=[service._asset_to_info(a) for a in assets]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取失败: {str(e)}")


@router.get("/characters/{character_id}/appearances", response_model=AssetListResponse, summary="获取角色出镜素材")
async def get_character_appearances(
    character_id: int = PathParam(..., description="角色ID")
):
    """
    获取角色出镜的所有镜头素材
    
    返回该角色出现在其中的所有镜头图片/视频
    """
    try:
        service = get_service()
        assets = service.get_assets_by_entity(
            entity_type="character",
            entity_id=character_id,
            relation_type="appears_in"
        )
        
        return AssetListResponse(
            success=True,
            message=f"获取到 {len(assets)} 个出镜素材",
            total=len(assets),
            assets=[service._asset_to_info(a) for a in assets]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取失败: {str(e)}")


# ============ 镜头素材视图 ============

@router.get("/shots/{shot_id}/all", response_model=ShotAssetsResponse, summary="获取镜头所有素材")
async def get_shot_all_assets(
    shot_id: int = PathParam(..., description="镜头ID")
):
    """
    获取镜头的所有素材（图片 + 视频 + 音频）
    
    同时返回镜头中角色的参考图片
    """
    try:
        service = get_service()
        view = service.get_shot_asset_view(shot_id)
        
        return ShotAssetsResponse(
            success=True,
            message="获取镜头素材成功",
            data=view
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取失败: {str(e)}")


# ============ 提示词模板管理 ============

@router.get("/prompts/templates", response_model=PromptTemplateListResponse, summary="获取提示词模板列表")
async def list_prompt_templates(
    asset_type: Optional[str] = Query(None, description="素材类型过滤"),
    asset_subtype: Optional[str] = Query(None, description="素材子类过滤"),
    asset_category: Optional[str] = Query(None, description="素材类别过滤"),
):
    """
    获取提示词模板列表
    """
    try:
        service = get_service()
        templates = service.list_prompt_templates(
            asset_type=asset_type,
            asset_subtype=asset_subtype,
            asset_category=asset_category,
        )
        
        return PromptTemplateListResponse(
            success=True,
            message=f"获取到 {len(templates)} 个模板",
            total=len(templates),
            templates=[PromptTemplateInfo(**t.to_dict()) for t in templates]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取失败: {str(e)}")


@router.post("/prompts/templates", response_model=PromptTemplateInfo, summary="创建提示词模板")
async def create_prompt_template(data: PromptTemplateCreate):
    """
    创建新的提示词模板
    """
    try:
        service = get_service()
        template = service.create_prompt_template(data)
        return PromptTemplateInfo(**template.to_dict())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建失败: {str(e)}")


@router.post("/prompts/optimize", response_model=PromptOptimizeResponse, summary="提示词优化")
async def optimize_prompt(request: PromptOptimizeRequest):
    """
    优化提示词
    
    使用 AI 优化提示词，使其更适合图片生成
    
    TODO: 需要接入 LLM 服务实现
    """
    # TODO: 实现提示词优化逻辑
    return PromptOptimizeResponse(
        success=True,
        message="提示词优化功能待实现",
        original_prompt=request.prompt,
        optimized_prompt=request.prompt,
        translation=None
    )


@router.post("/prompts/translate", response_model=PromptOptimizeResponse, summary="提示词翻译")
async def translate_prompt(request: PromptOptimizeRequest):
    """
    提示词翻译（中英互译）
    
    TODO: 需要接入翻译服务实现
    """
    # TODO: 实现提示词翻译逻辑
    return PromptOptimizeResponse(
        success=True,
        message="提示词翻译功能待实现",
        original_prompt=request.prompt,
        optimized_prompt=request.prompt,
        translation=request.prompt
    )

