"""
小说分析结果存储 API 路由

提供分析结果的导入、查询、更新、删除等接口
基于 docs/novel_analysis_sqlite_design.md 设计文档实现
"""
import json
import asyncio
from typing import Optional, Dict, Any, List
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Body
from pydantic import BaseModel, Field

from backend.services.analysis_import import (
    AnalysisImportService, 
    get_import_service,
    DuplicateImportError,
    AnalysisImportError
)

# 导入图像生成工具
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from agents.image_tools import seedream_text_to_image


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


class CharacterImageGenerateRequest(BaseModel):
    """角色图片生成请求"""
    size: str = Field(default="2K", description="图像分辨率: 2K 或 4K")


class CharacterImageGenerateResponse(BaseModel):
    """角色图片生成响应"""
    success: bool
    message: str
    character_id: Optional[int] = None
    character_name: Optional[str] = None
    image_url: Optional[str] = None
    image_path: Optional[str] = None
    error: Optional[str] = None


class SceneImageGenerateRequest(BaseModel):
    """场景图片生成请求"""
    size: str = Field(default="2K", description="图像分辨率: 2K 或 4K")
    aspect_ratio: str = Field(default="16:9", description="宽高比: 16:9(横屏), 9:16(竖屏), 1:1(正方形), 4:3, 3:4")


class SceneImageGenerateResponse(BaseModel):
    """场景图片生成响应"""
    success: bool
    message: str
    scene_id: Optional[int] = None
    scene_name: Optional[str] = None
    image_url: Optional[str] = None
    image_path: Optional[str] = None
    error: Optional[str] = None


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


@router.post("/{analysis_db_id}/characters/{char_id}/generate-image", response_model=CharacterImageGenerateResponse, summary="生成角色图片")
async def generate_character_image(
    analysis_db_id: int,
    char_id: int,
    request: CharacterImageGenerateRequest = None
):
    """
    为角色生成图片
    
    使用角色的 prompt 提示词调用 seedream 即梦4.5 进行图像生成。
    生成完成后自动保存到本地并更新数据库。
    
    - **analysis_db_id**: 分析记录ID
    - **char_id**: 角色ID
    - **size**: 图像分辨率 (2K 或 4K，默认 2K)
    
    固定使用 3:4 宽高比（适合人物肖像）
    """
    service = get_import_service()
    
    try:
        # 1. 获取角色信息
        from backend.models.analysis_db import Character, get_database
        
        db = get_database()
        session = db.get_session()
        
        try:
            character = session.query(Character).filter(
                Character.id == char_id,
                Character.analysis_id == analysis_db_id
            ).first()
            
            if not character:
                raise HTTPException(status_code=404, detail=f"角色不存在: char_id={char_id}")
            
            if not character.prompt:
                raise HTTPException(status_code=400, detail=f"角色 '{character.name}' 没有绘画提示词(prompt)")
            
            char_name = character.name
            char_prompt = character.prompt
            
        finally:
            session.close()
        
        # 2. 更新状态为 generating
        service.update_character_image(
            character_id=char_id,
            image_status='generating'
        )
        
        # 3. 确定保存路径
        # 保存到 output/character_images/{analysis_db_id}/ 目录
        output_base = Path(__file__).parent.parent.parent / "output" / "character_images" / str(analysis_db_id)
        output_base.mkdir(parents=True, exist_ok=True)
        
        # 4. 调用图像生成工具
        size = "2K"
        if request and request.size:
            size = request.size
        
        # 文件名前缀使用 char_{id}_{name}_{timestamp}，避免覆盖
        safe_name = "".join(c if c.isalnum() or c in ('_', '-') else '_' for c in char_name)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename_prefix = f"char_{char_id}_{safe_name}_{timestamp}"
        
        # 在线程池中执行图像生成（因为它是同步的）
        result_json = await asyncio.to_thread(
            seedream_text_to_image.invoke,
            {
                "prompt": char_prompt,
                "size": size,
                "aspect_ratio": "3:4",
                "save_path": str(output_base),
                "filename_prefix": filename_prefix,
            }
        )
        
        # 5. 解析结果
        result = json.loads(result_json)
        
        if not result.get("success"):
            # 生成失败
            service.update_character_image(
                character_id=char_id,
                image_status='failed',
                generation_params={"error": result.get("error")}
            )
            return CharacterImageGenerateResponse(
                success=False,
                message="图片生成失败",
                character_id=char_id,
                character_name=char_name,
                error=result.get("error")
            )
        
        # 6. 获取生成结果
        urls = result.get("urls", [])
        files = result.get("files", [])
        
        image_url = urls[0] if urls else None
        image_path = files[0] if files else None
        
        # 7. 更新数据库
        service.update_character_image(
            character_id=char_id,
            image_status='completed',
            image_url=image_url,
            image_path=image_path,
            generation_params={
                "size": size,
                "aspect_ratio": "3:4",
                "prompt": char_prompt
            }
        )
        
        return CharacterImageGenerateResponse(
            success=True,
            message=f"角色 '{char_name}' 图片生成成功",
            character_id=char_id,
            character_name=char_name,
            image_url=image_url,
            image_path=image_path
        )
        
    except HTTPException:
        raise
    except Exception as e:
        # 发生错误时更新状态
        try:
            service.update_character_image(
                character_id=char_id,
                image_status='failed',
                generation_params={"error": str(e)}
            )
        except:
            pass
        raise HTTPException(status_code=500, detail=f"生成图片失败: {str(e)}")


@router.post("/{analysis_db_id}/scenes/{scene_id}/generate-image", response_model=SceneImageGenerateResponse, summary="生成场景图片")
async def generate_scene_image(
    analysis_db_id: int,
    scene_id: int,
    request: SceneImageGenerateRequest = None
):
    """
    为场景生成图片
    
    使用场景的 prompt 提示词调用 seedream 即梦4.5 进行图像生成。
    生成完成后自动保存到本地并更新数据库。
    
    - **analysis_db_id**: 分析记录ID
    - **scene_id**: 场景ID
    - **size**: 图像分辨率 (2K 或 4K，默认 2K)
    - **aspect_ratio**: 宽高比 (默认 16:9 横屏，适合场景)
    """
    service = get_import_service()
    
    try:
        # 1. 获取场景信息
        from backend.models.analysis_db import Scene, get_database
        
        db = get_database()
        session = db.get_session()
        
        try:
            scene = session.query(Scene).filter(
                Scene.id == scene_id,
                Scene.analysis_id == analysis_db_id
            ).first()
            
            if not scene:
                raise HTTPException(status_code=404, detail=f"场景不存在: scene_id={scene_id}")
            
            if not scene.prompt:
                raise HTTPException(status_code=400, detail=f"场景 '{scene.name}' 没有绘画提示词(prompt)")
            
            scene_name = scene.name
            scene_prompt = scene.prompt
            
        finally:
            session.close()
        
        # 2. 更新状态为 generating
        service.update_scene_image(
            scene_id=scene_id,
            image_status='generating'
        )
        
        # 3. 确定保存路径
        # 保存到 output/scene_images/{analysis_db_id}/ 目录
        output_base = Path(__file__).parent.parent.parent / "output" / "scene_images" / str(analysis_db_id)
        output_base.mkdir(parents=True, exist_ok=True)
        
        # 4. 调用图像生成工具
        size = "2K"
        aspect_ratio = "16:9"
        if request:
            if request.size:
                size = request.size
            if request.aspect_ratio:
                aspect_ratio = request.aspect_ratio
        
        # 文件名前缀使用 scene_{id}_{name}_{timestamp}，避免覆盖
        safe_name = "".join(c if c.isalnum() or c in ('_', '-') else '_' for c in scene_name)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename_prefix = f"scene_{scene_id}_{safe_name}_{timestamp}"
        
        # 在线程池中执行图像生成（因为它是同步的）
        result_json = await asyncio.to_thread(
            seedream_text_to_image.invoke,
            {
                "prompt": scene_prompt,
                "size": size,
                "aspect_ratio": aspect_ratio,
                "save_path": str(output_base),
                "filename_prefix": filename_prefix,
            }
        )
        
        # 5. 解析结果
        result = json.loads(result_json)
        
        if not result.get("success"):
            # 生成失败
            service.update_scene_image(
                scene_id=scene_id,
                image_status='failed',
                generation_params={"error": result.get("error")}
            )
            return SceneImageGenerateResponse(
                success=False,
                message="图片生成失败",
                scene_id=scene_id,
                scene_name=scene_name,
                error=result.get("error")
            )
        
        # 6. 获取生成结果
        urls = result.get("urls", [])
        files = result.get("files", [])
        
        image_url = urls[0] if urls else None
        image_path = files[0] if files else None
        
        # 7. 更新数据库
        service.update_scene_image(
            scene_id=scene_id,
            image_status='completed',
            image_url=image_url,
            image_path=image_path,
            generation_params={
                "size": size,
                "aspect_ratio": aspect_ratio,
                "prompt": scene_prompt
            }
        )
        
        return SceneImageGenerateResponse(
            success=True,
            message=f"场景 '{scene_name}' 图片生成成功",
            scene_id=scene_id,
            scene_name=scene_name,
            image_url=image_url,
            image_path=image_path
        )
        
    except HTTPException:
        raise
    except Exception as e:
        # 发生错误时更新状态
        try:
            service.update_scene_image(
                scene_id=scene_id,
                image_status='failed',
                generation_params={"error": str(e)}
            )
        except:
            pass
        raise HTTPException(status_code=500, detail=f"生成图片失败: {str(e)}")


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


@router.get("/{analysis_db_id}/pending/scenes", response_model=PendingItemsResponse, summary="获取待绘画场景")
async def get_pending_scenes(analysis_db_id: int):
    """
    获取待绘画的场景列表
    
    返回 image_status 为 pending 的所有场景
    """
    service = get_import_service()
    
    try:
        items = service.get_pending_scenes(analysis_db_id)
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

