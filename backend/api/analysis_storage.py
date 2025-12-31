"""
小说分析结果存储 API 路由

提供分析结果的导入、查询、更新、删除等接口
基于 docs/novel_analysis_sqlite_design.md 设计文档实现
"""
from typing import Optional, Dict, Any, List
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Body
from pydantic import BaseModel, Field

from backend.services.analysis_import import (
    AnalysisImportService, 
    get_import_service,
    DuplicateImportError,
    AnalysisImportError
)


router = APIRouter()


# ============ 请求/响应模型 ============

class ImportRequest(BaseModel):
    """简化的导入请求 - 只需要 analysis_id"""
    analysis_id: str = Field(..., description="分析任务唯一ID (UUID)，会自动从检查点目录查找对应文件")


class ImportManualRequest(BaseModel):
    """手动导入请求 - 需要提供完整 JSON 数据"""
    analysis_id: str = Field(..., description="分析任务唯一ID (UUID)")
    result_json: Dict[str, Any] = Field(..., description="full_result.json 的内容")
    novel_content: Optional[str] = Field(None, description="小说原文内容")
    source_file: Optional[str] = Field(None, description="源文件路径")


class ImportResponse(BaseModel):
    """导入响应"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


class AnalysisListItem(BaseModel):
    """分析列表项"""
    id: int
    analysis_id: str
    title: Optional[str]
    source_file: Optional[str]
    content_length: int
    import_status: str
    character_count: int
    scene_count: int
    storyboard_scene_count: int
    created_at: Optional[str]
    updated_at: Optional[str]


class AnalysisListResponse(BaseModel):
    """分析列表响应"""
    success: bool
    total: int
    items: List[AnalysisListItem]


class AnalysisDetailResponse(BaseModel):
    """分析详情响应"""
    success: bool
    data: Optional[Dict[str, Any]] = None
    message: Optional[str] = None


class StoryboardResponse(BaseModel):
    """分镜响应"""
    success: bool
    data: Optional[Dict[str, Any]] = None
    message: Optional[str] = None


class CharacterImageUpdateRequest(BaseModel):
    """角色图片更新请求"""
    image_status: str = Field(..., description="图片状态: pending/generating/completed/failed")
    image_url: Optional[str] = Field(None, description="图片URL")
    image_path: Optional[str] = Field(None, description="本地图片路径")
    generation_params: Optional[Dict[str, Any]] = Field(None, description="生成参数")


class ShotImageUpdateRequest(BaseModel):
    """镜头图片更新请求"""
    image_status: str = Field(..., description="图片状态: pending/generating/completed/failed")
    image_url: Optional[str] = Field(None, description="图片URL")
    image_path: Optional[str] = Field(None, description="本地图片路径")
    generation_params: Optional[Dict[str, Any]] = Field(None, description="生成参数")


class UpdateResponse(BaseModel):
    """更新响应"""
    success: bool
    message: str


class PendingItemsResponse(BaseModel):
    """待处理项响应"""
    success: bool
    items: List[Dict[str, Any]]
    count: int


# ============ API 路由 ============

@router.post("/import", response_model=ImportResponse, summary="导入分析结果")
async def import_analysis(request: ImportRequest):
    """
    导入推理分析结果到数据库（简化版）
    
    只需要提供 analysis_id，系统会自动查找对应的分析结果文件并导入。
    
    - **analysis_id**: 分析任务唯一ID (UUID)
    
    查找顺序:
    1. ./output/novel_analysis/{analysis_id}/full_result.json (UUID 目录)
    2. ./output/novel_analysis/.checkpoints/{analysis_id}.checkpoint.json (检查点目录)
    3. 检查点中 task_output_dir 指向的 full_result.json
    
    注意：同一个 analysis_id 只能导入一次，重复导入会返回错误
    """
    service = get_import_service()
    
    try:
        result = service.import_by_analysis_id(
            analysis_id=request.analysis_id
        )
        
        return ImportResponse(
            success=True,
            message="导入成功",
            data=result
        )
    
    except DuplicateImportError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except AnalysisImportError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"导入失败: {str(e)}")


@router.post("/import-manual", response_model=ImportResponse, summary="手动导入分析结果")
async def import_analysis_manual(request: ImportManualRequest):
    """
    手动导入分析结果到数据库
    
    当自动导入无法找到检查点文件时，可以使用此接口手动提供完整的 JSON 数据。
    
    - **analysis_id**: 分析任务唯一ID (UUID)
    - **result_json**: novel_analyzer 输出的 full_result.json 内容
    - **novel_content**: 小说原文（可选，用于内容去重）
    - **source_file**: 源文件路径（可选）
    
    注意：同一个 analysis_id 只能导入一次，重复导入会返回错误
    """
    service = get_import_service()
    
    try:
        result = service.import_from_json(
            analysis_id=request.analysis_id,
            result_json=request.result_json,
            novel_content=request.novel_content,
            source_file=request.source_file
        )
        
        return ImportResponse(
            success=True,
            message="导入成功",
            data=result
        )
    
    except DuplicateImportError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except AnalysisImportError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"导入失败: {str(e)}")


@router.get("/list", response_model=AnalysisListResponse, summary="获取分析记录列表")
async def list_analyses(
    limit: int = Query(50, ge=1, le=100, description="每页数量"),
    offset: int = Query(0, ge=0, description="偏移量"),
    status: Optional[str] = Query(None, description="筛选状态: imported/failed")
):
    """
    获取所有分析记录列表
    
    支持分页和状态筛选
    """
    service = get_import_service()
    
    try:
        items, total = service.get_analysis_list(limit=limit, offset=offset, status=status)
        return AnalysisListResponse(
            success=True,
            total=total,
            items=[AnalysisListItem(**item) for item in items]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.get("/{analysis_db_id}", response_model=AnalysisDetailResponse, summary="获取分析详情")
async def get_analysis(analysis_db_id: int):
    """
    获取单个分析的完整详情
    
    包括概要、美术风格、亮点、角色、场景等信息
    """
    service = get_import_service()
    
    try:
        data = service.get_analysis_detail(analysis_db_id)
        if not data:
            raise HTTPException(status_code=404, detail="分析记录不存在")
        
        return AnalysisDetailResponse(success=True, data=data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.delete("/{analysis_db_id}", response_model=UpdateResponse, summary="删除分析记录")
async def delete_analysis(analysis_db_id: int):
    """
    删除分析记录
    
    会级联删除所有关联数据（角色、场景、分镜等）
    """
    service = get_import_service()
    
    try:
        success = service.delete_analysis(analysis_db_id)
        if not success:
            raise HTTPException(status_code=404, detail="分析记录不存在")
        
        return UpdateResponse(success=True, message="删除成功")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除失败: {str(e)}")


@router.get("/{analysis_db_id}/characters", response_model=AnalysisDetailResponse, summary="获取角色列表")
async def get_characters(analysis_db_id: int):
    """
    获取分析的所有角色
    """
    service = get_import_service()
    
    try:
        data = service.get_analysis_detail(analysis_db_id)
        if not data:
            raise HTTPException(status_code=404, detail="分析记录不存在")
        
        return AnalysisDetailResponse(
            success=True, 
            data={'characters': data.get('characters', [])}
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.get("/{analysis_db_id}/scenes", response_model=AnalysisDetailResponse, summary="获取场景列表")
async def get_scenes(analysis_db_id: int):
    """
    获取分析的所有场景
    """
    service = get_import_service()
    
    try:
        data = service.get_analysis_detail(analysis_db_id)
        if not data:
            raise HTTPException(status_code=404, detail="分析记录不存在")
        
        return AnalysisDetailResponse(
            success=True,
            data={'scenes': data.get('scenes', [])}
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.get("/{analysis_db_id}/storyboard", response_model=StoryboardResponse, summary="获取分镜数据")
async def get_storyboard(analysis_db_id: int):
    """
    获取分析的分镜数据
    
    包括场景、镜头、角色、对白等完整信息
    """
    service = get_import_service()
    
    try:
        data = service.get_storyboard(analysis_db_id)
        if data is None:
            raise HTTPException(status_code=404, detail="分镜数据不存在")
        
        return StoryboardResponse(success=True, data=data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.put("/{analysis_db_id}/characters/{char_id}/image", response_model=UpdateResponse, summary="更新角色图片")
async def update_character_image(
    analysis_db_id: int,
    char_id: int,
    request: CharacterImageUpdateRequest
):
    """
    更新角色的图片信息
    
    用于绘画任务完成后更新状态和图片路径
    """
    service = get_import_service()
    
    try:
        success = service.update_character_image(
            character_id=char_id,
            image_status=request.image_status,
            image_url=request.image_url,
            image_path=request.image_path,
            generation_params=request.generation_params
        )
        if not success:
            raise HTTPException(status_code=404, detail="角色不存在")
        
        return UpdateResponse(success=True, message="更新成功")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新失败: {str(e)}")


@router.put("/{analysis_db_id}/shots/{shot_id}/image", response_model=UpdateResponse, summary="更新镜头图片")
async def update_shot_image(
    analysis_db_id: int,
    shot_id: int,
    request: ShotImageUpdateRequest
):
    """
    更新镜头的图片信息
    
    用于分镜绘画任务完成后更新状态和图片路径
    """
    service = get_import_service()
    
    try:
        success = service.update_shot_image(
            shot_id=shot_id,
            image_status=request.image_status,
            image_url=request.image_url,
            image_path=request.image_path,
            generation_params=request.generation_params
        )
        if not success:
            raise HTTPException(status_code=404, detail="镜头不存在")
        
        return UpdateResponse(success=True, message="更新成功")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新失败: {str(e)}")


@router.get("/{analysis_db_id}/pending/characters", response_model=PendingItemsResponse, summary="获取待绘画角色")
async def get_pending_characters(analysis_db_id: int):
    """
    获取待绘画的角色列表
    
    返回 image_status 为 pending 的所有角色
    """
    service = get_import_service()
    
    try:
        items = service.get_pending_characters(analysis_db_id)
        return PendingItemsResponse(
            success=True,
            items=items,
            count=len(items)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.get("/{analysis_db_id}/pending/shots", response_model=PendingItemsResponse, summary="获取待绘画镜头")
async def get_pending_shots(analysis_db_id: int):
    """
    获取待绘画的镜头列表
    
    返回 image_status 为 pending 的所有镜头，按场景和镜头序号排序
    """
    service = get_import_service()
    
    try:
        items = service.get_pending_shots(analysis_db_id)
        return PendingItemsResponse(
            success=True,
            items=items,
            count=len(items)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.get("/{analysis_db_id}/export", response_model=AnalysisDetailResponse, summary="导出完整分析数据")
async def export_analysis(analysis_db_id: int):
    """
    导出完整分析数据
    
    包括所有角色、场景、分镜等数据，可用于备份或迁移
    """
    service = get_import_service()
    
    try:
        # 获取基础信息
        data = service.get_analysis_detail(analysis_db_id)
        if not data:
            raise HTTPException(status_code=404, detail="分析记录不存在")
        
        # 获取分镜
        storyboard = service.get_storyboard(analysis_db_id)
        if storyboard:
            data['storyboard'] = storyboard
        
        return AnalysisDetailResponse(success=True, data=data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"导出失败: {str(e)}")

