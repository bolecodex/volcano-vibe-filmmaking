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
    model_id: Optional[str] = Query(None, description="模型ID"),
    analysis_id: Optional[str] = Query(None, description="分析记录ID"),
):
    """
    角色图片生成（简化入口）
    
    为指定角色生成指定类别的图片
    """
    try:
        from ..models.analysis_db import get_database, Character
        
        db = get_database()
        session = db.get_session()
        
        try:
            # 获取角色信息
            character = session.query(Character).filter(Character.id == character_id).first()
            if not character:
                raise HTTPException(status_code=404, detail=f"角色不存在: {character_id}")
            
            # 使用角色的提示词（如果未提供）
            final_prompt = prompt_cn or character.prompt
            
            service = get_service()
            
            asset_create = AssetCreate(
                asset_type=AssetType.IMAGE,
                asset_subtype=AssetSubtype.CHARACTER,
                asset_category=category,
                owner_type="character",
                owner_id=character_id,
                analysis_id=analysis_id or str(character.analysis_id) if hasattr(character, 'analysis_id') else None,
                generation_mode="txt2img",
                model_id=model_id,
                prompt_cn=final_prompt,
            )
            
            asset = service.create_asset(asset_create)
            
            return AssetGenerateResponse(
                success=True,
                message=f"角色 {character.name} 的 {category} 图片生成任务已创建",
                asset_id=asset.id,
                status=AssetStatus.PENDING,
                asset=service._asset_to_info(asset)
            )
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建失败: {str(e)}")


@router.post("/images/shot", response_model=AssetGenerateResponse, summary="分镜图片生成")
async def generate_shot_image(
    shot_id: int = Query(..., description="镜头ID"),
    prompt_cn: Optional[str] = Query(None, description="中文提示词（可选，默认使用镜头提示词）"),
    model_id: Optional[str] = Query(None, description="模型ID"),
    analysis_id: Optional[str] = Query(None, description="分析记录ID"),
):
    """
    分镜图片生成
    
    为指定镜头生成关键帧图片，并自动记录角色关联
    """
    try:
        from ..models.analysis_db import get_database, StoryboardShot, ShotCharacter
        
        db = get_database()
        session = db.get_session()
        
        try:
            # 获取镜头信息
            shot = session.query(StoryboardShot).filter(StoryboardShot.id == shot_id).first()
            if not shot:
                raise HTTPException(status_code=404, detail=f"镜头不存在: {shot_id}")
            
            # 使用镜头的提示词（如果未提供）
            final_prompt = prompt_cn or shot.image_prompt
            
            # 获取镜头中的角色
            shot_chars = session.query(ShotCharacter).filter(
                ShotCharacter.shot_id == shot_id
            ).all()
            
            service = get_service()
            
            asset_create = AssetCreate(
                asset_type=AssetType.IMAGE,
                asset_subtype=AssetSubtype.SHOT,
                asset_category="keyframe",
                owner_type="shot",
                owner_id=shot_id,
                analysis_id=analysis_id,
                generation_mode="txt2img",
                model_id=model_id,
                prompt_cn=final_prompt,
            )
            
            asset = service.create_asset(asset_create)
            
            # 创建角色关联
            for sc in shot_chars:
                if sc.character_id:
                    link_data = AssetEntityLinkCreate(
                        asset_id=asset.id,
                        entity_type="character",
                        entity_id=sc.character_id,
                        relation_type=RelationType.APPEARS_IN,
                        metadata={"character_name": sc.character_name}
                    )
                    service.create_entity_link(link_data)
            
            return AssetGenerateResponse(
                success=True,
                message=f"镜头 {shot_id} 的图片生成任务已创建",
                asset_id=asset.id,
                status=AssetStatus.PENDING,
                asset=service._asset_to_info(asset)
            )
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建失败: {str(e)}")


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

