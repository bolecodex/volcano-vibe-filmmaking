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

from fastapi import APIRouter, HTTPException, Query, Body, UploadFile, File, Form
from pydantic import BaseModel, Field
import shutil

from backend.services.analysis_import import (
    AnalysisImportService, 
    get_import_service,
    DuplicateImportError,
    AnalysisImportError
)
from backend.services.task_manager import get_task_manager, TaskType
from backend.services.asset_service import get_asset_service, AssetService

# 导入图像生成工具（保留用于向后兼容和其他用途）
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from agents.image_tools import seedream_text_to_image, seedream_image_to_image, get_available_image_models


router = APIRouter()


# ============ 辅助函数 ============

async def get_analysis_db_id(analysis_id: str) -> int:
    """
    将 analysis_id (UUID) 转换为 analysis_db_id (数据库主键)
    
    Args:
        analysis_id: 分析记录的 UUID 字符串
        
    Returns:
        数据库中的主键 ID
        
    Raises:
        HTTPException: 如果记录不存在
    """
    from backend.models.analysis_db import NovelAnalysis, get_database
    
    db = get_database()
    session = db.get_session()
    
    try:
        analysis = session.query(NovelAnalysis).filter(
            NovelAnalysis.analysis_id == analysis_id
        ).first()
        
        if not analysis:
            raise HTTPException(status_code=404, detail=f"分析记录不存在: analysis_id={analysis_id}")
        
        return analysis.id
    finally:
        session.close()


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


class CharacterInfoUpdateRequest(BaseModel):
    """角色基本信息更新请求"""
    name: Optional[str] = Field(None, description="角色名字")
    prompt: Optional[str] = Field(None, description="角色提示词")


class CharacterInfoUpdateResponse(BaseModel):
    """角色信息更新响应"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


class CharacterImageUploadResponse(BaseModel):
    """角色图片上传响应"""
    success: bool
    message: str
    character_id: Optional[int] = None
    character_name: Optional[str] = None
    image_url: Optional[str] = None
    image_path: Optional[str] = None
    error: Optional[str] = None


class CharacterCreateRequest(BaseModel):
    """创建角色请求"""
    name: str = Field(..., description="角色名称（必需）")
    gender: Optional[str] = Field(None, description="性别")
    age_group: Optional[str] = Field(None, description="年龄段")
    character_type: Optional[str] = Field("human", description="类型: human/non-human")
    prompt: Optional[str] = Field(None, description="角色绘画提示词")
    tone: Optional[str] = Field(None, description="语调/性格")
    style: Optional[str] = Field(None, description="绘画风格")


class CharacterCreateResponse(BaseModel):
    """创建角色响应"""
    success: bool
    message: str
    character_id: Optional[int] = None
    character: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class CharacterDeleteResponse(BaseModel):
    """删除角色响应"""
    success: bool
    message: str
    deleted_character: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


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
    model: str = Field(default="seedream-4.5", description="绘图模型: seedream-4.5(风格一致性强), seedream-4.0(速度快,真实感强)")


class CharacterImageGenerateResponse(BaseModel):
    """角色图片生成响应"""
    success: bool
    message: str
    character_id: Optional[int] = None
    character_name: Optional[str] = None
    image_url: Optional[str] = None
    image_path: Optional[str] = None
    asset_id: Optional[str] = None  # 素材ID（统一素材中心）
    error: Optional[str] = None


class SceneImageGenerateRequest(BaseModel):
    """场景图片生成请求"""
    size: str = Field(default="2K", description="图像分辨率: 2K 或 4K")
    aspect_ratio: str = Field(default="16:9", description="宽高比: 16:9(横屏), 9:16(竖屏), 1:1(正方形), 4:3, 3:4")
    model: str = Field(default="seedream-4.5", description="绘图模型: seedream-4.5(风格一致性强), seedream-4.0(速度快,真实感强)")


class SceneImageGenerateResponse(BaseModel):
    """场景图片生成响应"""
    success: bool
    message: str
    scene_id: Optional[int] = None
    scene_name: Optional[str] = None
    image_url: Optional[str] = None
    image_path: Optional[str] = None
    asset_id: Optional[str] = None  # 素材ID（统一素材中心）
    error: Optional[str] = None


class ShotImageGenerateRequest(BaseModel):
    """分镜头图片生成请求"""
    size: str = Field(default="2K", description="图像分辨率: 2K 或 4K")
    aspect_ratio: str = Field(default="16:9", description="宽高比: 16:9(横屏), 9:16(竖屏), 1:1(正方形), 4:3, 3:4")
    use_character_reference: bool = Field(default=True, description="是否使用角色图片作为参考进行图生图")
    model: str = Field(default="seedream-4.5", description="绘图模型: seedream-4.5(风格一致性强), seedream-4.0(速度快,真实感强)")


class ShotImageGenerateResponse(BaseModel):
    """分镜头图片生成响应"""
    success: bool
    message: str
    shot_id: Optional[int] = None
    scene_id: Optional[int] = None
    shot_number: Optional[int] = None
    image_url: Optional[str] = None
    image_path: Optional[str] = None
    asset_id: Optional[str] = None  # 素材ID（统一素材中心）
    reference_characters: Optional[List[str]] = None
    generation_type: Optional[str] = None  # "txt2img" 或 "img2img"
    version: Optional[int] = None  # 历史版本号
    error: Optional[str] = None


class BatchShotImageGenerateRequest(BaseModel):
    """批量分镜头图片生成请求"""
    shot_ids: Optional[List[int]] = Field(default=None, description="指定要生成的镜头ID列表，不传则根据其他条件筛选")
    scene_ids: Optional[List[int]] = Field(default=None, description="指定场景ID，生成该场景所有镜头")
    pending_only: bool = Field(default=True, description="是否只处理 pending 状态的镜头")
    size: str = Field(default="2K", description="图像分辨率: 2K 或 4K")
    aspect_ratio: str = Field(default="16:9", description="宽高比: 16:9(横屏), 9:16(竖屏), 1:1(正方形), 4:3, 3:4")
    use_character_reference: bool = Field(default=True, description="是否使用角色图片作为参考进行图生图")
    model: str = Field(default="seedream-4.5", description="绘图模型: seedream-4.5(风格一致性强), seedream-4.0(速度快,真实感强)")
    concurrency: int = Field(default=3, ge=1, le=10, description="并发数 (1-10)")


class BatchShotImageResult(BaseModel):
    """单个镜头的批量生成结果"""
    shot_id: int
    scene_id: Optional[int] = None
    shot_number: Optional[int] = None
    success: bool
    image_url: Optional[str] = None
    image_path: Optional[str] = None
    generation_type: Optional[str] = None
    reference_characters: Optional[List[str]] = None
    error: Optional[str] = None


class BatchShotImageGenerateResponse(BaseModel):
    """批量分镜头图片生成响应"""
    success: bool
    message: str
    total: int = Field(0, description="总处理数量")
    success_count: int = Field(0, description="成功数量")
    failed_count: int = Field(0, description="失败数量")
    skipped_count: int = Field(0, description="跳过数量")
    results: List[BatchShotImageResult] = Field(default_factory=list, description="详细结果")


class BatchShotImageTaskResponse(BaseModel):
    """批量分镜图片生成任务创建响应"""
    success: bool
    message: str
    task_id: Optional[str] = None
    total: int = Field(0, description="待处理的镜头总数")
    analysis_id: Optional[str] = None


# ============ 批量角色图片生成模型 ============

class BatchCharacterImageGenerateRequest(BaseModel):
    """批量角色图片生成请求"""
    character_ids: Optional[List[int]] = Field(default=None, description="指定要生成的角色ID列表，不传则根据其他条件筛选")
    pending_only: bool = Field(default=True, description="是否只处理 pending 状态的角色")
    size: str = Field(default="2K", description="图像分辨率: 2K 或 4K")
    model: str = Field(default="seedream-4.5", description="绘图模型: seedream-4.5(风格一致性强), seedream-4.0(速度快,真实感强)")
    concurrency: int = Field(default=3, ge=1, le=10, description="并发数 (1-10)")


class BatchCharacterImageResult(BaseModel):
    """单个角色的批量生成结果"""
    character_id: int
    character_name: Optional[str] = None
    success: bool
    image_url: Optional[str] = None
    image_path: Optional[str] = None
    error: Optional[str] = None


class BatchCharacterImageTaskResponse(BaseModel):
    """批量角色图片生成任务创建响应"""
    success: bool
    message: str
    task_id: Optional[str] = None
    total: int = Field(0, description="待处理的角色总数")
    analysis_id: Optional[str] = None


# ============ 分镜头图片历史记录模型 ============

class ShotImageHistoryItem(BaseModel):
    """分镜头图片历史记录项"""
    id: int
    shot_id: int
    version: int
    is_current: bool
    
    image_url: Optional[str] = None
    image_path: Optional[str] = None
    image_thumbnail: Optional[str] = None
    
    generation_type: Optional[str] = None  # txt2img / img2img
    generation_params: Optional[Dict[str, Any]] = None
    reference_characters: Optional[List[str]] = None
    prompt_used: Optional[str] = None
    
    status: str  # completed / failed / deleted
    error_message: Optional[str] = None
    file_size: Optional[int] = None
    image_width: Optional[int] = None
    image_height: Optional[int] = None
    
    created_by: str = "api"
    created_at: Optional[str] = None
    note: Optional[str] = None


class ShotImageHistoryResponse(BaseModel):
    """分镜头图片历史记录响应"""
    success: bool
    message: Optional[str] = None
    shot_id: int
    total_versions: int = 0
    current_version: Optional[int] = None
    history: List[ShotImageHistoryItem] = Field(default_factory=list)


class ShotImageVersionDetailResponse(BaseModel):
    """分镜头图片版本详情响应"""
    success: bool
    message: Optional[str] = None
    data: Optional[ShotImageHistoryItem] = None


class SetCurrentVersionRequest(BaseModel):
    """设置当前版本请求"""
    # 空模型，版本号在路径中
    pass


class UpdateVersionNoteRequest(BaseModel):
    """更新版本备注请求"""
    note: str = Field(..., description="备注内容")


# ============ 绘图模型配置模型 ============

class ImageModelInfo(BaseModel):
    """绘图模型信息"""
    id: str = Field(..., description="模型ID，用于API调用")
    name: str = Field(..., description="模型名称（中文）")
    name_en: str = Field(..., description="模型名称（英文）")
    description: str = Field(..., description="模型描述（中文）")
    description_en: str = Field(..., description="模型描述（英文）")
    provider: str = Field(..., description="供应商/提供者")
    is_default: bool = Field(..., description="是否为默认模型")
    supports: List[str] = Field(..., description="支持的功能列表")
    max_resolution: str = Field(..., description="最大分辨率")
    speed: str = Field(..., description="生成速度: fast/medium/slow")


class ImageModelsListResponse(BaseModel):
    """绘图模型列表响应"""
    success: bool
    message: str
    total: int = Field(0, description="模型总数")
    default_model: str = Field(..., description="默认模型ID")
    models: List[ImageModelInfo] = Field(default_factory=list, description="模型列表")


class VersionOperationResponse(BaseModel):
    """版本操作响应"""
    success: bool
    message: str
    shot_id: Optional[int] = None
    version: Optional[int] = None


# ============ 分镜头增删改模型 ============

class ShotDialogueInput(BaseModel):
    """对白输入"""
    type: Optional[str] = Field(None, description="对白类型: narration/inner/dialogue/off_screen")
    speaker: Optional[str] = Field(None, description="说话人")
    text: str = Field(..., description="对白内容")


class ShotUpdateRequest(BaseModel):
    """更新分镜头请求"""
    shot_type: Optional[str] = Field(None, description="景别: 远景/全景/中景/近景/特写/大特写")
    camera_angle: Optional[str] = Field(None, description="机位角度: 平视/俯视/仰视/鸟瞰/主观视角")
    camera_movement: Optional[str] = Field(None, description="镜头运动: 静止镜头/推镜/拉镜/摇镜/跟镜/移动镜头/升降镜头")
    composition: Optional[str] = Field(None, description="画面描述/构图")
    image_prompt: Optional[str] = Field(None, description="图片生成提示词")
    video_prompt: Optional[str] = Field(None, description="视频生成提示词")
    characters: Optional[List[str]] = Field(None, description="出镜角色列表")
    dialogues: Optional[List[ShotDialogueInput]] = Field(None, description="对白列表")


class ShotUpdateResponse(BaseModel):
    """更新分镜头响应"""
    success: bool
    message: str
    shot: Optional[Dict[str, Any]] = None


class ShotCreateRequest(BaseModel):
    """创建分镜头请求"""
    shot_number: Optional[int] = Field(None, description="镜头序号，不填则自动追加到末尾")
    shot_type: str = Field(default="中景", description="景别")
    camera_angle: str = Field(default="平视", description="机位角度")
    camera_movement: str = Field(default="静止镜头", description="镜头运动")
    composition: str = Field(..., description="画面描述/构图")
    image_prompt: Optional[str] = Field(None, description="图片生成提示词")
    video_prompt: Optional[str] = Field(None, description="视频生成提示词")
    characters: Optional[List[str]] = Field(default=[], description="出镜角色列表")
    dialogues: Optional[List[ShotDialogueInput]] = Field(default=[], description="对白列表")


class ShotCreateResponse(BaseModel):
    """创建分镜头响应"""
    success: bool
    message: str
    shot: Optional[Dict[str, Any]] = None
    shot_id: Optional[int] = None


class ShotDeleteResponse(BaseModel):
    """删除分镜头响应"""
    success: bool
    message: str
    deleted_shot_id: Optional[int] = None
    deleted_shot_number: Optional[int] = None


# ============ API 路由 ============

# ============ 绘图模型配置接口 ============

@router.get("/image-models", response_model=ImageModelsListResponse, summary="获取可用绘图模型列表")
async def get_image_models():
    """
    获取可用的图像生成模型列表
    
    返回所有支持的绘图模型及其详细信息，包括：
    - **id**: 模型ID（用于API调用时的 model 参数）
    - **name**: 模型名称（中文）
    - **description**: 模型特点描述
    - **provider**: 模型供应商
    - **is_default**: 是否为默认模型
    - **supports**: 支持的功能（text-to-image, image-to-image）
    - **max_resolution**: 最大分辨率
    - **speed**: 生成速度
    
    使用示例：
    在调用图片生成接口时，可以通过 model 参数指定使用的模型：
    ```json
    {
        "model": "seedream-4.5",
        "size": "2K"
    }
    ```
    """
    try:
        models_data = get_available_image_models()
        
        # 找出默认模型
        default_model = "seedream-4.5"
        for m in models_data:
            if m.get("is_default"):
                default_model = m["id"]
                break
        
        return ImageModelsListResponse(
            success=True,
            message=f"获取到 {len(models_data)} 个可用模型",
            total=len(models_data),
            default_model=default_model,
            models=[ImageModelInfo(**m) for m in models_data]
        )
    except Exception as e:
        return ImageModelsListResponse(
            success=False,
            message=f"获取模型列表失败: {str(e)}",
            total=0,
            default_model="seedream-4.5",
            models=[]
        )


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


@router.get("/{analysis_id}/detail", response_model=AnalysisDetailResponse, summary="获取分析详情")
async def get_analysis(analysis_id: str):
    """
    获取单个分析的完整详情
    
    包括概要、美术风格、亮点、角色、场景等信息
    """
    service = get_import_service()
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        data = service.get_analysis_detail(analysis_db_id)
        if not data:
            raise HTTPException(status_code=404, detail="分析记录不存在")
        
        return AnalysisDetailResponse(success=True, data=data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.delete("/{analysis_id}", response_model=UpdateResponse, summary="删除分析记录")
async def delete_analysis(analysis_id: str):
    """
    删除分析记录
    
    会级联删除所有关联数据（角色、场景、分镜等）
    """
    service = get_import_service()
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        success = service.delete_analysis(analysis_db_id)
        if not success:
            raise HTTPException(status_code=404, detail="分析记录不存在")
        
        return UpdateResponse(success=True, message="删除成功")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除失败: {str(e)}")


@router.get("/{analysis_id}/entities", response_model=AnalysisDetailResponse, summary="获取实体列表（角色+场景）")
async def get_entities(analysis_id: str):
    """
    获取分析的所有实体（角色 + 场景）
    
    通过 UUID analysis_id 查询，返回角色和场景列表
    """
    service = get_import_service()
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        data = service.get_analysis_detail(analysis_db_id)
        if not data:
            raise HTTPException(status_code=404, detail="分析记录不存在")
        
        return AnalysisDetailResponse(
            success=True, 
            data={
                'characters': data.get('characters', []),
                'scenes': data.get('scenes', [])
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.get("/{analysis_id}/characters", response_model=AnalysisDetailResponse, summary="获取角色列表")
async def get_characters(analysis_id: str):
    """
    获取分析的所有角色
    """
    service = get_import_service()
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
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


@router.get("/{analysis_id}/scenes", response_model=AnalysisDetailResponse, summary="获取场景列表")
async def get_scenes(analysis_id: str):
    """
    获取分析的所有场景
    """
    service = get_import_service()
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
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


@router.get("/{analysis_id}/storyboard", response_model=StoryboardResponse, summary="获取分镜数据")
async def get_storyboard(analysis_id: str):
    """
    获取分析的分镜数据
    
    包括场景、镜头、角色、对白等完整信息
    """
    service = get_import_service()
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        data = service.get_storyboard(analysis_db_id)
        if data is None:
            raise HTTPException(status_code=404, detail="分镜数据不存在")
        
        return StoryboardResponse(success=True, data=data)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.put("/{analysis_id}/characters/{char_id}/image", response_model=UpdateResponse, summary="更新角色图片")
async def update_character_image(
    analysis_id: str,
    char_id: int,
    request: CharacterImageUpdateRequest
):
    """
    更新角色的图片信息
    
    用于绘画任务完成后更新状态和图片路径
    """
    service = get_import_service()
    
    try:
        # 验证 analysis_id 存在
        await get_analysis_db_id(analysis_id)
        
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


@router.put("/{analysis_id}/characters/{char_id}", response_model=CharacterInfoUpdateResponse, summary="更新角色信息")
async def update_character_info(
    analysis_id: str,
    char_id: int,
    request: CharacterInfoUpdateRequest
):
    """
    更新角色的基本信息（名字、提示词）
    
    - **name**: 新的角色名（可选）
    - **prompt**: 新的角色提示词（可选）
    """
    service = get_import_service()
    
    try:
        # 验证 analysis_id 存在
        await get_analysis_db_id(analysis_id)
        
        result = service.update_character_info(
            character_id=char_id,
            name=request.name,
            prompt=request.prompt
        )
        if result is None:
            raise HTTPException(status_code=404, detail="角色不存在")
        
        return CharacterInfoUpdateResponse(
            success=True, 
            message="更新成功",
            data=result
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新失败: {str(e)}")


@router.post("/{analysis_id}/characters", response_model=CharacterCreateResponse, summary="创建角色")
async def create_character(
    analysis_id: str,
    request: CharacterCreateRequest
):
    """
    为分析记录创建新角色
    
    当自动分析遗漏了某个角色时，可以使用此接口手动添加。
    
    - **name**: 角色名称（必需）
    - **gender**: 性别（可选）
    - **age_group**: 年龄段（可选）
    - **character_type**: 类型 human/non-human（默认 human）
    - **prompt**: 角色绘画提示词（可选）
    - **tone**: 语调/性格（可选）
    - **style**: 绘画风格（可选）
    """
    service = get_import_service()
    
    try:
        # 获取 analysis_db_id
        analysis_db_id = await get_analysis_db_id(analysis_id)
        
        # 创建角色
        result = service.create_character(
            analysis_db_id=analysis_db_id,
            name=request.name,
            gender=request.gender,
            age_group=request.age_group,
            character_type=request.character_type,
            prompt=request.prompt,
            tone=request.tone,
            style=request.style
        )
        
        if not result:
            return CharacterCreateResponse(
                success=False,
                message="创建角色失败",
                error="无法创建角色"
            )
        
        return CharacterCreateResponse(
            success=True,
            message=f"成功创建角色 '{request.name}'",
            character_id=result.get("id"),
            character=result
        )
        
    except HTTPException:
        raise
    except Exception as e:
        return CharacterCreateResponse(
            success=False,
            message="创建角色失败",
            error=str(e)
        )


@router.delete("/{analysis_id}/characters/{char_id}", response_model=CharacterDeleteResponse, summary="删除角色")
async def delete_character(
    analysis_id: str,
    char_id: int
):
    """
    删除指定角色
    
    - **analysis_id**: 分析记录UUID
    - **char_id**: 角色ID
    
    注意：删除操作不可恢复
    """
    service = get_import_service()
    
    try:
        # 获取 analysis_db_id
        analysis_db_id = await get_analysis_db_id(analysis_id)
        
        # 删除角色
        result = service.delete_character(
            analysis_db_id=analysis_db_id,
            character_id=char_id
        )
        
        if not result:
            raise HTTPException(status_code=404, detail=f"角色不存在: char_id={char_id}")
        
        return CharacterDeleteResponse(
            success=True,
            message=f"成功删除角色 '{result.get('name')}'",
            deleted_character=result
        )
        
    except HTTPException:
        raise
    except Exception as e:
        return CharacterDeleteResponse(
            success=False,
            message="删除角色失败",
            error=str(e)
        )


@router.put("/{analysis_id}/shots/{shot_id}/image", response_model=UpdateResponse, summary="更新镜头图片")
async def update_shot_image(
    analysis_id: str,
    shot_id: int,
    request: ShotImageUpdateRequest
):
    """
    更新镜头的图片信息
    
    用于分镜绘画任务完成后更新状态和图片路径
    """
    service = get_import_service()
    
    try:
        # 验证 analysis_id 存在
        await get_analysis_db_id(analysis_id)
        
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


@router.put("/{analysis_id}/shots/{shot_id}", response_model=ShotUpdateResponse, summary="更新分镜头信息")
async def update_shot(
    analysis_id: str,
    shot_id: int,
    request: ShotUpdateRequest
):
    """
    更新分镜头的基本信息
    
    可更新的字段：
    - shot_type: 景别
    - camera_angle: 机位角度
    - camera_movement: 镜头运动
    - composition: 画面描述/构图
    - image_prompt: 图片生成提示词
    - video_prompt: 视频生成提示词
    - characters: 出镜角色列表
    - dialogues: 对白列表
    """
    from backend.models.analysis_db import (
        StoryboardShot, StoryboardScene, ShotCharacter, ShotDialogue, get_database
    )
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        
        db = get_database()
        session = db.get_session()
        
        try:
            # 查找镜头并验证归属
            shot = session.query(StoryboardShot).filter(StoryboardShot.id == shot_id).first()
            if not shot:
                raise HTTPException(status_code=404, detail=f"镜头不存在: shot_id={shot_id}")
            
            scene = session.query(StoryboardScene).filter(
                StoryboardScene.id == shot.storyboard_scene_id
            ).first()
            
            if not scene or scene.analysis_id != analysis_db_id:
                raise HTTPException(status_code=404, detail="镜头不属于该分析记录")
            
            # 更新基本字段
            update_data = request.model_dump(exclude_unset=True)
            
            if 'shot_type' in update_data and update_data['shot_type'] is not None:
                shot.shot_type = update_data['shot_type']
            if 'camera_angle' in update_data and update_data['camera_angle'] is not None:
                shot.camera_angle = update_data['camera_angle']
            if 'camera_movement' in update_data and update_data['camera_movement'] is not None:
                shot.camera_movement = update_data['camera_movement']
            if 'composition' in update_data and update_data['composition'] is not None:
                shot.composition = update_data['composition']
            if 'image_prompt' in update_data and update_data['image_prompt'] is not None:
                shot.image_prompt = update_data['image_prompt']
            if 'video_prompt' in update_data and update_data['video_prompt'] is not None:
                shot.video_prompt = update_data['video_prompt']
            
            # 更新角色列表
            if 'characters' in update_data and update_data['characters'] is not None:
                # 删除旧角色
                session.query(ShotCharacter).filter(ShotCharacter.shot_id == shot_id).delete()
                # 添加新角色
                for char_name in update_data['characters']:
                    char = ShotCharacter(shot_id=shot_id, character_name=char_name)
                    session.add(char)
            
            # 更新对白列表
            if 'dialogues' in update_data and update_data['dialogues'] is not None:
                # 删除旧对白
                session.query(ShotDialogue).filter(ShotDialogue.shot_id == shot_id).delete()
                # 添加新对白
                for dlg in update_data['dialogues']:
                    dialogue = ShotDialogue(
                        shot_id=shot_id,
                        dialogue_type=dlg.get('type') or dlg.get('dialogue_type'),
                        speaker=dlg.get('speaker'),
                        text=dlg.get('text')
                    )
                    session.add(dialogue)
            
            session.commit()
            
            # 重新加载返回最新数据
            session.refresh(shot)
            
            # 构造返回数据
            shot_data = {
                'id': shot.id,
                'shot_number': shot.shot_number,
                'shot_type': shot.shot_type,
                'camera_angle': shot.camera_angle,
                'camera_movement': shot.camera_movement,
                'composition': shot.composition,
                'image_prompt': shot.image_prompt,
                'video_prompt': shot.video_prompt,
                'image_status': shot.image_status,
                'image_url': shot.image_url,
                'image_path': shot.image_path,
                'characters': [c.character_name for c in shot.characters],
                'dialogues': [
                    {'type': d.dialogue_type, 'speaker': d.speaker, 'text': d.text}
                    for d in shot.dialogues
                ]
            }
            
            return ShotUpdateResponse(
                success=True,
                message=f"镜头 {shot.shot_number} 更新成功",
                shot=shot_data
            )
            
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新镜头失败: {str(e)}")


@router.delete("/{analysis_id}/shots/{shot_id}", response_model=ShotDeleteResponse, summary="删除分镜头")
async def delete_shot(
    analysis_id: str,
    shot_id: int
):
    """
    删除分镜头
    
    删除后会自动重新编号该场景中的其他镜头。
    同时会删除关联的角色、对白和图片历史记录。
    """
    from backend.models.analysis_db import (
        StoryboardShot, StoryboardScene, get_database
    )
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        
        db = get_database()
        session = db.get_session()
        
        try:
            # 查找镜头并验证归属
            shot = session.query(StoryboardShot).filter(StoryboardShot.id == shot_id).first()
            if not shot:
                raise HTTPException(status_code=404, detail=f"镜头不存在: shot_id={shot_id}")
            
            scene = session.query(StoryboardScene).filter(
                StoryboardScene.id == shot.storyboard_scene_id
            ).first()
            
            if not scene or scene.analysis_id != analysis_db_id:
                raise HTTPException(status_code=404, detail="镜头不属于该分析记录")
            
            deleted_shot_number = shot.shot_number
            scene_id = shot.storyboard_scene_id
            
            # 删除镜头（级联删除角色、对白、历史记录）
            session.delete(shot)
            
            # 重新编号后续镜头
            remaining_shots = session.query(StoryboardShot).filter(
                StoryboardShot.storyboard_scene_id == scene_id,
                StoryboardShot.shot_number > deleted_shot_number
            ).order_by(StoryboardShot.shot_number).all()
            
            for s in remaining_shots:
                s.shot_number -= 1
            
            session.commit()
            
            return ShotDeleteResponse(
                success=True,
                message=f"镜头 {deleted_shot_number} 已删除",
                deleted_shot_id=shot_id,
                deleted_shot_number=deleted_shot_number
            )
            
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除镜头失败: {str(e)}")


@router.post("/{analysis_id}/scenes/{scene_id}/shots", response_model=ShotCreateResponse, summary="添加分镜头")
async def create_shot(
    analysis_id: str,
    scene_id: int,
    request: ShotCreateRequest
):
    """
    在指定场景中添加新的分镜头
    
    - 如果不指定 shot_number，会自动追加到场景末尾
    - 如果指定 shot_number，会插入到该位置，后续镜头自动重新编号
    """
    from backend.models.analysis_db import (
        StoryboardShot, StoryboardScene, ShotCharacter, ShotDialogue, get_database
    )
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        
        db = get_database()
        session = db.get_session()
        
        try:
            # 验证场景存在且属于该分析记录
            scene = session.query(StoryboardScene).filter(
                StoryboardScene.id == scene_id,
                StoryboardScene.analysis_id == analysis_db_id
            ).first()
            
            if not scene:
                raise HTTPException(status_code=404, detail=f"场景不存在: scene_id={scene_id}")
            
            # 获取当前最大镜头号
            max_shot_number = session.query(StoryboardShot).filter(
                StoryboardShot.storyboard_scene_id == scene_id
            ).count()
            
            # 确定新镜头的序号
            if request.shot_number is None:
                new_shot_number = max_shot_number + 1
            else:
                new_shot_number = min(request.shot_number, max_shot_number + 1)
                new_shot_number = max(1, new_shot_number)
                
                # 如果是插入位置，后续镜头需要重新编号
                if new_shot_number <= max_shot_number:
                    later_shots = session.query(StoryboardShot).filter(
                        StoryboardShot.storyboard_scene_id == scene_id,
                        StoryboardShot.shot_number >= new_shot_number
                    ).order_by(StoryboardShot.shot_number.desc()).all()
                    
                    for s in later_shots:
                        s.shot_number += 1
            
            # 创建新镜头
            new_shot = StoryboardShot(
                storyboard_scene_id=scene_id,
                shot_number=new_shot_number,
                shot_type=request.shot_type,
                camera_angle=request.camera_angle,
                camera_movement=request.camera_movement,
                composition=request.composition,
                image_prompt=request.image_prompt,
                video_prompt=request.video_prompt,
                image_status='pending',
                video_status='pending'
            )
            session.add(new_shot)
            session.flush()  # 获取新镜头的 ID
            
            # 添加角色
            if request.characters:
                for char_name in request.characters:
                    char = ShotCharacter(shot_id=new_shot.id, character_name=char_name)
                    session.add(char)
            
            # 添加对白
            if request.dialogues:
                for dlg in request.dialogues:
                    dialogue = ShotDialogue(
                        shot_id=new_shot.id,
                        dialogue_type=dlg.type,
                        speaker=dlg.speaker,
                        text=dlg.text
                    )
                    session.add(dialogue)
            
            session.commit()
            session.refresh(new_shot)
            
            # 构造返回数据
            shot_data = {
                'id': new_shot.id,
                'shot_number': new_shot.shot_number,
                'shot_type': new_shot.shot_type,
                'camera_angle': new_shot.camera_angle,
                'camera_movement': new_shot.camera_movement,
                'composition': new_shot.composition,
                'image_prompt': new_shot.image_prompt,
                'video_prompt': new_shot.video_prompt,
                'image_status': new_shot.image_status,
                'video_status': new_shot.video_status,
                'characters': [c.character_name for c in new_shot.characters],
                'dialogues': [
                    {'type': d.dialogue_type, 'speaker': d.speaker, 'text': d.text}
                    for d in new_shot.dialogues
                ]
            }
            
            return ShotCreateResponse(
                success=True,
                message=f"镜头 {new_shot_number} 创建成功",
                shot=shot_data,
                shot_id=new_shot.id
            )
            
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建镜头失败: {str(e)}")


@router.post("/{analysis_id}/characters/{char_id}/upload-image", response_model=CharacterImageUploadResponse, summary="上传角色图片")
async def upload_character_image(
    analysis_id: str,
    char_id: int,
    file: UploadFile = File(..., description="上传的图片文件")
):
    """
    上传角色图片
    
    用户可以从本地选择图片上传，图片会被复制到角色图片管理目录下。
    
    - **analysis_id**: 分析记录UUID
    - **char_id**: 角色ID
    - **file**: 上传的图片文件 (支持 png, jpg, jpeg, webp)
    """
    service = get_import_service()
    
    try:
        # 1. 验证文件类型
        allowed_types = {'image/png', 'image/jpeg', 'image/jpg', 'image/webp'}
        if file.content_type not in allowed_types:
            raise HTTPException(
                status_code=400, 
                detail=f"不支持的文件类型: {file.content_type}，支持: png, jpg, jpeg, webp"
            )
        
        # 2. 获取角色信息和 analysis_db_id
        from backend.models.analysis_db import Character, NovelAnalysis, get_database
        
        db = get_database()
        session = db.get_session()
        
        try:
            # 获取 analysis_db_id
            analysis = session.query(NovelAnalysis).filter(
                NovelAnalysis.analysis_id == analysis_id
            ).first()
            
            if not analysis:
                raise HTTPException(status_code=404, detail="分析记录不存在")
            
            analysis_db_id = analysis.id
            
            # 获取角色信息
            character = session.query(Character).filter(
                Character.id == char_id,
                Character.analysis_id == analysis_db_id
            ).first()
            
            if not character:
                raise HTTPException(status_code=404, detail="角色不存在")
            
            char_name = character.name
            
        finally:
            session.close()
        
        # 3. 确定保存路径
        output_base = Path(__file__).parent.parent.parent / "output" / "character_images" / str(analysis_db_id)
        output_base.mkdir(parents=True, exist_ok=True)
        
        # 4. 生成文件名
        safe_name = "".join(c if c.isalnum() or c in ('_', '-') else '_' for c in char_name)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 获取文件扩展名
        original_ext = Path(file.filename).suffix.lower() if file.filename else '.png'
        if original_ext not in ['.png', '.jpg', '.jpeg', '.webp']:
            original_ext = '.png'
        
        filename = f"char_{char_id}_{safe_name}_{timestamp}_uploaded{original_ext}"
        file_path = output_base / filename
        
        # 5. 保存文件
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # 6. 更新数据库
        service.update_character_image(
            character_id=char_id,
            image_status='completed',
            image_url=None,  # 本地上传没有 URL
            image_path=str(file_path),
            generation_params={
                "source": "upload",
                "original_filename": file.filename
            }
        )
        
        return CharacterImageUploadResponse(
            success=True,
            message=f"角色 '{char_name}' 图片上传成功",
            character_id=char_id,
            character_name=char_name,
            image_path=str(file_path)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        return CharacterImageUploadResponse(
            success=False,
            message="图片上传失败",
            character_id=char_id,
            error=str(e)
        )


@router.post("/{analysis_id}/characters/{char_id}/generate-image", response_model=CharacterImageGenerateResponse, summary="[已过期] 生成角色图片", deprecated=True)
async def generate_character_image(
    analysis_id: str,
    char_id: int,
    request: CharacterImageGenerateRequest = None
):
    """
    ⚠️ **已过期** - 请使用新接口: `POST /api/assets/images/character`
    
    为角色生成图片（统一素材中心版本）
    
    使用角色的 prompt 提示词调用 seedream 即梦4.5 进行图像生成。
    生成完成后：
    - 保存到本地文件系统
    - 在 Asset 素材表创建记录（完整参数）
    - 同步更新 Character 表（保持兼容性）
    
    - **analysis_id**: 分析记录UUID
    - **char_id**: 角色ID
    - **size**: 图像分辨率 (2K 或 4K，默认 2K)
    
    固定使用 3:4 宽高比（适合人物肖像）
    """
    try:
        # 获取参数
        size = "2K"
        model = "seedream-4.5"
        if request:
            if request.size:
                size = request.size
            if request.model:
                model = request.model
        
        # 使用素材服务生成图片
        asset_service = get_asset_service()
        
        # 异步执行图片生成
        asset, error = await asset_service.generate_character_image_async(
            character_id=char_id,
            analysis_uuid=analysis_id,
            size=size,
            aspect_ratio="3:4",
            category="portrait",
            model=model,
        )
        
        if error:
            # 判断错误类型
            if "不存在" in error:
                raise HTTPException(status_code=404, detail=error)
            elif "没有绘画提示词" in error:
                raise HTTPException(status_code=400, detail=error)
            else:
                return CharacterImageGenerateResponse(
                    success=False,
                    message="图片生成失败",
                    character_id=char_id,
                    error=error
                )
        
        # 获取角色名（用于响应）
        from backend.models.analysis_db import Character, get_database
        db = get_database()
        session = db.get_session()
        try:
            character = session.query(Character).filter(Character.id == char_id).first()
            char_name = character.name if character else f"角色{char_id}"
        finally:
            session.close()
        
        return CharacterImageGenerateResponse(
            success=True,
            message=f"角色 '{char_name}' 图片生成成功",
            character_id=char_id,
            character_name=char_name,
            image_url=asset.file_url,
            image_path=asset.file_path,
            asset_id=asset.id  # 新增：返回素材ID
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成图片失败: {str(e)}")


@router.get("/{analysis_id}/characters/{char_id}/image-history", summary="获取角色图片历史")
async def get_character_image_history(
    analysis_id: str,
    char_id: int,
    category: Optional[str] = Query(None, description="图片类别过滤（portrait/full_body等）"),
):
    """
    获取角色的图片历史版本列表
    
    返回该角色所有生成过的图片版本，按版本号降序排列。
    
    - **analysis_id**: 分析记录UUID
    - **char_id**: 角色ID
    - **category**: 可选的图片类别过滤
    
    响应包含：
    - current_version: 当前使用的版本号
    - total_versions: 总版本数
    - history: 历史版本列表，每个版本包含图片URL、提示词、生成参数等
    """
    try:
        asset_service = get_asset_service()
        result = asset_service.get_character_image_history(char_id, category)
        
        if not result.get("success"):
            error = result.get("error", "获取历史失败")
            if "不存在" in error:
                raise HTTPException(status_code=404, detail=error)
            return {
                "success": False,
                "message": error,
                "history": []
            }
        
        return {
            "success": True,
            "message": f"获取到 {result['total_versions']} 个版本",
            "character_id": result["character_id"],
            "character_name": result["character_name"],
            "current_version": result["current_version"],
            "total_versions": result["total_versions"],
            "history": [h.model_dump() for h in result["history"]]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取图片历史失败: {str(e)}")


@router.post("/{analysis_id}/characters/{char_id}/image-history/{asset_id}/set-current", summary="设置角色图片版本为当前")
async def set_character_image_version(
    analysis_id: str,
    char_id: int,
    asset_id: str,
):
    """
    设置角色的某个历史图片版本为当前使用版本
    
    - **analysis_id**: 分析记录UUID
    - **char_id**: 角色ID
    - **asset_id**: 要设为当前的素材ID
    """
    try:
        asset_service = get_asset_service()
        asset, error = asset_service.set_character_image_version(char_id, asset_id)
        
        if error:
            if "不存在" in error:
                raise HTTPException(status_code=404, detail=error)
            elif "不属于" in error:
                raise HTTPException(status_code=400, detail=error)
            return {
                "success": False,
                "message": error
            }
        
        return {
            "success": True,
            "message": f"已将版本 {asset.version} 设为当前版本",
            "asset_id": asset.id,
            "version": asset.version,
            "image_url": asset.file_url,
            "image_path": asset.file_path
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"设置版本失败: {str(e)}")


@router.delete("/{analysis_id}/characters/{char_id}/image-history/{asset_id}", summary="删除角色图片版本")
async def delete_character_image_version(
    analysis_id: str,
    char_id: int,
    asset_id: str,
    delete_file: bool = Query(False, description="是否同时删除文件"),
):
    """
    删除角色的某个历史图片版本
    
    - **analysis_id**: 分析记录UUID
    - **char_id**: 角色ID
    - **asset_id**: 要删除的素材ID
    - **delete_file**: 是否同时删除本地文件
    
    注意：如果删除的是当前版本，会自动将最新的其他版本设为当前版本
    """
    try:
        asset_service = get_asset_service()
        success, error = asset_service.delete_character_image_version(char_id, asset_id, delete_file)
        
        if not success:
            if error and "不存在" in error:
                raise HTTPException(status_code=404, detail=error)
            elif error and "不属于" in error:
                raise HTTPException(status_code=400, detail=error)
            return {
                "success": False,
                "message": error or "删除失败"
            }
        
        return {
            "success": True,
            "message": "版本已删除"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除版本失败: {str(e)}")


@router.post("/{analysis_id}/scenes/{scene_id}/generate-image", response_model=SceneImageGenerateResponse, summary="[已过期] 生成场景图片", deprecated=True)
async def generate_scene_image(
    analysis_id: str,
    scene_id: int,
    request: SceneImageGenerateRequest = None
):
    """
    ⚠️ **已过期** - 请使用新接口: `POST /api/assets/images/scene`
    
    为场景生成图片（统一素材中心版本）
    
    使用场景的 prompt 提示词调用 seedream 即梦4.5 进行图像生成。
    生成完成后：
    - 保存到本地文件系统
    - 在 Asset 素材表创建记录（完整参数）
    - 同步更新 Scene 表（保持兼容性）
    
    - **analysis_id**: 分析记录UUID
    - **scene_id**: 场景ID
    - **size**: 图像分辨率 (2K 或 4K，默认 2K)
    - **aspect_ratio**: 宽高比 (默认 16:9 横屏，适合场景)
    """
    try:
        # 获取参数
        size = "2K"
        aspect_ratio = "16:9"
        model = "seedream-4.5"
        if request:
            if request.size:
                size = request.size
            if request.aspect_ratio:
                aspect_ratio = request.aspect_ratio
            if request.model:
                model = request.model
        
        # 使用素材服务生成图片
        asset_service = get_asset_service()
        
        # 异步执行图片生成
        asset, error = await asset_service.generate_scene_image_async(
            scene_id=scene_id,
            analysis_uuid=analysis_id,
            size=size,
            aspect_ratio=aspect_ratio,
            model=model,
        )
        
        if error:
            # 判断错误类型
            if "不存在" in error:
                raise HTTPException(status_code=404, detail=error)
            elif "没有绘画提示词" in error:
                raise HTTPException(status_code=400, detail=error)
            else:
                return SceneImageGenerateResponse(
                    success=False,
                    message="图片生成失败",
                    scene_id=scene_id,
                    error=error
                )
        
        # 获取场景名（用于响应）
        from backend.models.analysis_db import Scene, get_database
        db = get_database()
        session = db.get_session()
        try:
            scene = session.query(Scene).filter(Scene.id == scene_id).first()
            scene_name = scene.name if scene else f"场景{scene_id}"
        finally:
            session.close()
        
        return SceneImageGenerateResponse(
            success=True,
            message=f"场景 '{scene_name}' 图片生成成功",
            scene_id=scene_id,
            scene_name=scene_name,
            image_url=asset.file_url,
            image_path=asset.file_path,
            asset_id=asset.id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成图片失败: {str(e)}")


# ============ 分镜头图片生成核心函数 ============

async def _generate_single_shot_image_core(
    analysis_db_id: int,
    shot_id: int,
    size: str = "2K",
    aspect_ratio: str = "16:9",
    use_character_reference: bool = True,
    model: str = "seedream-4.5"
) -> Dict[str, Any]:
    """
    单个分镜头图片生成的核心逻辑
    
    返回 dict 而非抛出 HTTPException，便于批量调用
    
    Returns:
        {
            "success": bool,
            "shot_id": int,
            "scene_id": int,
            "shot_number": int,
            "image_url": str,
            "image_path": str,
            "generation_type": str,
            "reference_characters": List[str],
            "error": str (仅失败时)
        }
    """
    import base64
    from backend.models.analysis_db import (
        StoryboardShot, StoryboardScene, ShotCharacter, Character, get_database
    )
    
    service = get_import_service()
    
    try:
        db = get_database()
        session = db.get_session()
        
        try:
            # 查询镜头信息
            shot = session.query(StoryboardShot).filter(
                StoryboardShot.id == shot_id
            ).first()
            
            if not shot:
                return {"success": False, "shot_id": shot_id, "error": f"镜头不存在: shot_id={shot_id}"}
            
            # 获取场景信息确认 analysis_id 匹配
            storyboard_scene = session.query(StoryboardScene).filter(
                StoryboardScene.id == shot.storyboard_scene_id
            ).first()
            
            if not storyboard_scene or storyboard_scene.analysis_id != analysis_db_id:
                return {"success": False, "shot_id": shot_id, "error": "镜头不属于该分析记录"}
            
            # 检查是否有 image_prompt
            if not shot.image_prompt:
                return {"success": False, "shot_id": shot_id, "error": f"镜头 {shot_id} 没有绘画提示词(image_prompt)"}
            
            shot_image_prompt = shot.image_prompt
            shot_number = shot.shot_number
            scene_id = storyboard_scene.scene_id
            scene_name = storyboard_scene.scene_name or f"场景{scene_id}"
            
            # 查找镜头中的角色及其图片
            shot_chars = session.query(ShotCharacter).filter(
                ShotCharacter.shot_id == shot_id
            ).all()
            
            character_names = [sc.character_name for sc in shot_chars]
            reference_images = []
            matched_characters = []
            
            if use_character_reference and character_names:
                # 查找角色的已生成图片
                for char_name in character_names:
                    character = session.query(Character).filter(
                        Character.analysis_id == analysis_db_id,
                        Character.name == char_name,
                        Character.image_status == 'completed'
                    ).first()
                    
                    if character and character.front_image_path:
                        # 检查文件是否存在
                        char_image_path = Path(character.front_image_path)
                        if char_image_path.exists():
                            # 读取图片并转换为 base64 Data URL
                            try:
                                with open(char_image_path, 'rb') as img_file:
                                    img_data = img_file.read()
                                    suffix = char_image_path.suffix.lower()
                                    mime_type = "image/png" if suffix == ".png" else "image/jpeg"
                                    base64_data = base64.b64encode(img_data).decode('utf-8')
                                    data_url = f"data:{mime_type};base64,{base64_data}"
                                    reference_images.append(data_url)
                                    matched_characters.append(char_name)
                            except Exception as e:
                                print(f"读取角色图片失败 {char_name}: {e}")
                    
        finally:
            session.close()
        
        # 更新状态为 generating
        service.update_shot_image(shot_id=shot_id, image_status='generating')
        
        # 确定保存路径
        output_base = Path(__file__).parent.parent.parent / "output" / "shot_images" / str(analysis_db_id)
        output_base.mkdir(parents=True, exist_ok=True)
        
        # 文件名前缀
        safe_scene_name = "".join(c if c.isalnum() or c in ('_', '-') else '_' for c in scene_name)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename_prefix = f"shot_{scene_id}_{shot_number}_{safe_scene_name}_{timestamp}"
        
        # 调用图像生成工具
        generation_type = "txt2img"
        
        if reference_images:
            # 有参考图，使用图生图
            generation_type = "img2img"
            ref_images_str = "|".join(reference_images[:3])
            
            result_json = await asyncio.to_thread(
                seedream_image_to_image.invoke,
                {
                    "prompt": shot_image_prompt,
                    "reference_images": ref_images_str,
                    "size": size,
                    "aspect_ratio": aspect_ratio,
                    "save_path": str(output_base),
                    "filename_prefix": filename_prefix,
                    "model": model,
                }
            )
        else:
            # 没有参考图，使用文生图
            result_json = await asyncio.to_thread(
                seedream_text_to_image.invoke,
                {
                    "prompt": shot_image_prompt,
                    "size": size,
                    "aspect_ratio": aspect_ratio,
                    "save_path": str(output_base),
                    "filename_prefix": filename_prefix,
                    "model": model,
                }
            )
        
        # 解析结果
        result = json.loads(result_json)
        
        # 构建生成参数（用于历史记录）
        gen_params = {
            "size": size,
            "aspect_ratio": aspect_ratio,
            "generation_type": generation_type,
            "reference_characters": matched_characters,
        }
        
        if not result.get("success"):
            error_msg = result.get("error")
            
            # 记录失败的历史
            service.add_shot_image_history(
                shot_id=shot_id,
                generation_type=generation_type,
                generation_params=gen_params,
                reference_characters=matched_characters if matched_characters else None,
                prompt_used=shot_image_prompt,
                status='failed',
                error_message=error_msg,
                created_by='api',
                set_as_current=False  # 失败的不设置为当前版本
            )
            
            # 更新主表状态
            service.update_shot_image(
                shot_id=shot_id,
                image_status='failed',
                generation_params={"error": error_msg}
            )
            
            return {
                "success": False,
                "shot_id": shot_id,
                "scene_id": scene_id,
                "shot_number": shot_number,
                "generation_type": generation_type,
                "reference_characters": matched_characters if matched_characters else None,
                "error": error_msg
            }
        
        # 获取生成结果
        urls = result.get("urls", [])
        files = result.get("files", [])
        image_url = urls[0] if urls else None
        image_path = files[0] if files else None
        
        # 获取文件大小和图片尺寸
        file_size = None
        image_width = None
        image_height = None
        
        if image_path:
            try:
                image_file = Path(image_path)
                if image_file.exists():
                    file_size = image_file.stat().st_size
                    # 尝试获取图片尺寸
                    try:
                        from PIL import Image
                        with Image.open(image_file) as img:
                            image_width, image_height = img.size
                    except ImportError:
                        # PIL 未安装，跳过尺寸获取
                        pass
                    except Exception:
                        pass
            except Exception:
                pass
        
        # 添加完整的生成参数
        gen_params["prompt"] = shot_image_prompt
        
        # 添加成功的历史记录（这会同时更新主表）
        history_result = service.add_shot_image_history(
            shot_id=shot_id,
            image_url=image_url,
            image_path=image_path,
            generation_type=generation_type,
            generation_params=gen_params,
            reference_characters=matched_characters if matched_characters else None,
            prompt_used=shot_image_prompt,
            status='completed',
            file_size=file_size,
            image_width=image_width,
            image_height=image_height,
            created_by='api',
            set_as_current=True
        )
        
        # ========== 创建 Asset 记录和角色关联 ==========
        asset_id = None
        try:
            from backend.models.asset_db import Asset, AssetEntityLink
            from backend.models.asset_models import RelationType
            
            asset_service = get_asset_service()
            
            # 创建 Asset 记录
            asset = Asset(
                asset_type='image',
                asset_subtype='shot',
                asset_category='keyframe',
                owner_type='shot',
                owner_id=shot_id,
                analysis_id=str(analysis_db_id),
                file_path=image_path,
                file_url=image_url,
                file_format='png',
                file_size=file_size,
                width=image_width,
                height=image_height,
                aspect_ratio=aspect_ratio,
                generation_mode=generation_type,
                model_id=model,
                prompt_cn=shot_image_prompt,
                generation_params=json.dumps(gen_params, ensure_ascii=False),
                status='completed',
                is_current=True,
                created_by='api'
            )
            asset_service.session.add(asset)
            asset_service.session.commit()
            asset_service.session.refresh(asset)
            asset_id = asset.id
            
            # 为镜头中的角色创建关联（如果有）
            # 使用之前提取的 character_names 列表（避免 session 关闭后访问 ORM 对象）
            if character_names:
                db = get_database()
                session = db.get_session()
                try:
                    for char_name in character_names:
                        # 查找角色的数据库 ID
                        character = session.query(Character).filter(
                            Character.analysis_id == analysis_db_id,
                            Character.name == char_name
                        ).first()
                        
                        if character:
                            # 创建 appears_in 关联
                            link = AssetEntityLink(
                                asset_id=asset.id,
                                entity_type='character',
                                entity_id=character.id,
                                relation_type=RelationType.APPEARS_IN.value,
                            )
                            link.extra_metadata = {"character_name": char_name}
                            asset_service.session.add(link)
                    
                    asset_service.session.commit()
                finally:
                    session.close()
                    
        except Exception as asset_error:
            # Asset 创建失败不影响主流程，只记录日志
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"创建 Asset 记录或角色关联失败: {asset_error}")
        # ========== Asset 创建结束 ==========
        
        return {
            "success": True,
            "shot_id": shot_id,
            "scene_id": scene_id,
            "shot_number": shot_number,
            "image_url": image_url,
            "image_path": image_path,
            "generation_type": generation_type,
            "reference_characters": matched_characters if matched_characters else None,
            "version": history_result.get("version") if history_result else None,
            "asset_id": asset_id
        }
        
    except Exception as e:
        # 发生错误时更新状态和记录历史
        try:
            service.add_shot_image_history(
                shot_id=shot_id,
                status='failed',
                error_message=str(e),
                created_by='api',
                set_as_current=False
            )
            service.update_shot_image(
                shot_id=shot_id,
                image_status='failed',
                generation_params={"error": str(e)}
            )
        except:
            pass
        return {"success": False, "shot_id": shot_id, "error": str(e)}


@router.post("/{analysis_id}/shots/{shot_id}/generate-image", response_model=ShotImageGenerateResponse, summary="[已过期] 生成分镜头图片", deprecated=True)
async def generate_shot_image(
    analysis_id: str,
    shot_id: int,
    request: ShotImageGenerateRequest = None
):
    """
    ⚠️ **已过期** - 请使用新接口: `POST /api/assets/images/shot`
    
    为分镜头生成图片（统一素材中心版本）
    
    此接口会根据镜头中的角色信息，自动查找对应角色的已生成图片作为参考，
    使用 image_prompt 提示词调用 seedream 即梦4.5 进行图生图。
    如果没有找到角色参考图，则使用文生图。
    
    生成完成后：
    - 保存到本地文件系统
    - 在 Asset 素材表创建记录（完整参数）
    - 创建角色关联记录
    - 同步更新 StoryboardShot 表（保持兼容性）
    
    - **analysis_id**: 分析记录UUID
    - **shot_id**: 镜头ID
    - **size**: 图像分辨率 (2K 或 4K，默认 2K)
    - **aspect_ratio**: 宽高比 (默认 16:9 横屏)
    - **use_character_reference**: 是否使用角色图片作为参考 (默认 True)
    """
    import base64
    from backend.models.analysis_db import (
        StoryboardShot, StoryboardScene, ShotCharacter, Character, get_database
    )
    
    try:
        # 解析请求参数
        size = "2K"
        aspect_ratio = "16:9"
        use_character_reference = True
        model = "seedream-4.5"
        
        if request:
            if request.size:
                size = request.size
            if request.aspect_ratio:
                aspect_ratio = request.aspect_ratio
            use_character_reference = request.use_character_reference
            if request.model:
                model = request.model
        
        # 获取镜头信息以获取角色参考图
        reference_image_urls = []
        matched_characters = []
        scene_id = None
        shot_number = None
        
        if use_character_reference:
            # 转换 analysis_id 为 analysis_db_id
            analysis_db_id = await get_analysis_db_id(analysis_id)
            
            db = get_database()
            session = db.get_session()
            try:
                # 查询镜头和场景信息
                shot = session.query(StoryboardShot).filter(
                    StoryboardShot.id == shot_id
                ).first()
                
                if shot:
                    storyboard_scene = session.query(StoryboardScene).filter(
                        StoryboardScene.id == shot.storyboard_scene_id
                    ).first()
                    
                    if storyboard_scene:
                        scene_id = storyboard_scene.scene_id
                        shot_number = shot.shot_number
                        
                        # 查找镜头中的角色
                        shot_chars = session.query(ShotCharacter).filter(
                            ShotCharacter.shot_id == shot_id
                        ).all()
                        
                        for sc in shot_chars:
                            character = session.query(Character).filter(
                                Character.analysis_id == analysis_db_id,
                                Character.name == sc.character_name,
                                Character.image_status == 'completed'
                            ).first()
                            
                            if character and character.front_image_path:
                                char_image_path = Path(character.front_image_path)
                                if char_image_path.exists():
                                    try:
                                        with open(char_image_path, 'rb') as img_file:
                                            img_data = img_file.read()
                                            suffix = char_image_path.suffix.lower()
                                            mime_type = "image/png" if suffix == ".png" else "image/jpeg"
                                            base64_data = base64.b64encode(img_data).decode('utf-8')
                                            data_url = f"data:{mime_type};base64,{base64_data}"
                                            reference_image_urls.append(data_url)
                                            matched_characters.append(sc.character_name)
                                    except Exception as e:
                                        print(f"读取角色图片失败 {sc.character_name}: {e}")
            finally:
                session.close()
        
        # 使用素材服务生成图片
        asset_service = get_asset_service()
        
        # 异步执行图片生成
        asset, error = await asset_service.generate_shot_image_async(
            shot_id=shot_id,
            analysis_uuid=analysis_id,
            size=size,
            aspect_ratio=aspect_ratio,
            reference_image_urls=reference_image_urls if reference_image_urls else None,
            model=model,
        )
        
        generation_type = "img2img" if reference_image_urls else "txt2img"
        
        if error:
            # 判断错误类型
            if "不存在" in error:
                raise HTTPException(status_code=404, detail=error)
            elif "没有绘画提示词" in error:
                raise HTTPException(status_code=400, detail=error)
            else:
                return ShotImageGenerateResponse(
                    success=False,
                    message="图片生成失败",
                    shot_id=shot_id,
                    scene_id=scene_id,
                    shot_number=shot_number,
                    generation_type=generation_type,
                    reference_characters=matched_characters if matched_characters else None,
                    error=error
                )
        
        version_info = f", 版本1" if asset else ""
        return ShotImageGenerateResponse(
            success=True,
            message=f"分镜头图片生成成功 (场景{scene_id}-镜头{shot_number}{version_info})",
            shot_id=shot_id,
            scene_id=scene_id,
            shot_number=shot_number,
            image_url=asset.file_url,
            image_path=asset.file_path,
            asset_id=asset.id,
            generation_type=generation_type,
            reference_characters=matched_characters if matched_characters else None,
            version=asset.version
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成图片失败: {str(e)}")


def _get_shot_ids_to_process(
    analysis_db_id: int,
    request: BatchShotImageGenerateRequest
) -> List[int]:
    """
    获取需要处理的镜头 ID 列表（同步版本，供后台任务使用）
    """
    from backend.models.analysis_db import (
        StoryboardShot, StoryboardScene, get_database
    )
    
    db = get_database()
    session = db.get_session()
    
    try:
        shot_ids_to_process = []
        
        if request.shot_ids:
            shot_ids_to_process = list(request.shot_ids)
        elif request.scene_ids:
            for scene_id in request.scene_ids:
                sb_scene = session.query(StoryboardScene).filter(
                    StoryboardScene.analysis_id == analysis_db_id,
                    StoryboardScene.scene_id == scene_id
                ).first()
                
                if sb_scene:
                    query = session.query(StoryboardShot).filter(
                        StoryboardShot.storyboard_scene_id == sb_scene.id
                    )
                    if request.pending_only:
                        query = query.filter(StoryboardShot.image_status == 'pending')
                    
                    shots = query.order_by(StoryboardShot.shot_number).all()
                    shot_ids_to_process.extend([s.id for s in shots])
        else:
            query = session.query(StoryboardShot).join(StoryboardScene).filter(
                StoryboardScene.analysis_id == analysis_db_id
            )
            if request.pending_only:
                query = query.filter(StoryboardShot.image_status == 'pending')
            
            shots = query.order_by(StoryboardScene.scene_id, StoryboardShot.shot_number).all()
            shot_ids_to_process = [s.id for s in shots]
            
    finally:
        session.close()
    
    return shot_ids_to_process


async def _run_batch_shot_image_task(
    task_id: str,
    analysis_id: str,
    analysis_db_id: int,
    shot_ids: List[int],
    size: str,
    aspect_ratio: str,
    use_character_reference: bool,
    model: str,
    concurrency: int
):
    """
    后台运行批量分镜图片生成任务
    
    通过 TaskManager 实时推送进度到前端
    """
    import logging
    logger = logging.getLogger(__name__)
    
    manager = get_task_manager()
    total = len(shot_ids)
    completed = 0
    success_count = 0
    failed_count = 0
    results = []
    
    try:
        manager.update_progress(task_id, 0, f"开始批量生成 {total} 张分镜图片...")
        
        # 使用信号量控制并发
        semaphore = asyncio.Semaphore(concurrency)
        
        async def generate_with_progress(shot_id: int, index: int) -> Dict[str, Any]:
            nonlocal completed, success_count, failed_count
            
            async with semaphore:
                try:
                    result = await _generate_single_shot_image_core(
                        analysis_db_id=analysis_db_id,
                        shot_id=shot_id,
                        size=size,
                        aspect_ratio=aspect_ratio,
                        use_character_reference=use_character_reference,
                        model=model
                    )
                    
                    completed += 1
                    progress = int((completed / total) * 100)
                    
                    if result.get("success"):
                        success_count += 1
                        manager.update_progress(
                            task_id, 
                            progress, 
                            f"已完成 {completed}/{total} (成功: {success_count}, 失败: {failed_count})"
                        )
                        # 发送单个镜头完成事件，前端可实时更新显示
                        manager.send_shot_completed(task_id, {
                            "shot_id": shot_id,
                            "scene_id": result.get("scene_id"),
                            "shot_number": result.get("shot_number"),
                            "success": True,
                            "image_url": result.get("image_url"),
                            "image_path": result.get("image_path"),
                            "generation_type": result.get("generation_type"),
                            "version": result.get("version"),
                        })
                    else:
                        failed_count += 1
                        manager.update_progress(
                            task_id, 
                            progress, 
                            f"已完成 {completed}/{total} (成功: {success_count}, 失败: {failed_count})"
                        )
                    
                    return {"shot_id": shot_id, **result}
                    
                except Exception as e:
                    completed += 1
                    failed_count += 1
                    progress = int((completed / total) * 100)
                    manager.update_progress(
                        task_id, 
                        progress, 
                        f"已完成 {completed}/{total} (成功: {success_count}, 失败: {failed_count})"
                    )
                    logger.error(f"生成镜头 {shot_id} 失败: {e}")
                    return {"shot_id": shot_id, "success": False, "error": str(e)}
        
        # 并发执行所有任务
        tasks = [generate_with_progress(sid, i) for i, sid in enumerate(shot_ids)]
        raw_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 处理结果
        for raw_result in raw_results:
            if isinstance(raw_result, Exception):
                results.append({
                    "success": False,
                    "error": str(raw_result)
                })
            else:
                results.append(raw_result)
        
        # 完成任务
        manager.complete_task(task_id, {
            "analysis_id": analysis_id,
            "total": total,
            "success_count": success_count,
            "failed_count": failed_count,
            "results": results
        })
        
        logger.info(f"[Task {task_id}] 批量生成完成: {success_count}/{total} 成功")
        
    except Exception as e:
        logger.error(f"[Task {task_id}] 批量生成失败: {e}")
        manager.fail_task(task_id, str(e))


@router.post("/{analysis_id}/shots/batch-generate", response_model=BatchShotImageTaskResponse, summary="[已过期] 批量生成分镜头图片", deprecated=True)
async def batch_generate_shot_images(
    analysis_id: str,
    request: BatchShotImageGenerateRequest
):
    """
    ⚠️ **已过期** - 请使用新接口: `POST /api/assets/images/shots/batch`
    
    批量生成分镜头图片（异步任务模式）
    
    创建一个后台任务来批量生成分镜图片，立即返回任务 ID。
    前端可以通过 SSE 订阅进度更新。
    
    使用方式：
    1. 调用此接口获取 task_id
    2. 通过 GET /api/tasks/{task_id}/stream 订阅 SSE 实时进度
    3. 或通过 GET /api/tasks/{task_id} 轮询任务状态
    
    参数：
    - **analysis_id**: 分析记录UUID
    - **shot_ids**: 指定要生成的镜头ID列表（可选）
    - **scene_ids**: 指定场景ID，生成该场景所有镜头（可选）
    - **pending_only**: 是否只处理 pending 状态的镜头（默认 True）
    - **size**: 图像分辨率（默认 2K）
    - **aspect_ratio**: 宽高比（默认 16:9）
    - **use_character_reference**: 是否使用角色图片参考（默认 True）
    - **concurrency**: 并发数 1-10（默认 3）
    """
    # 转换 analysis_id 为 analysis_db_id
    analysis_db_id = await get_analysis_db_id(analysis_id)
    
    try:
        # 获取要处理的镜头列表
        shot_ids_to_process = _get_shot_ids_to_process(analysis_db_id, request)
        
        if not shot_ids_to_process:
            return BatchShotImageTaskResponse(
                success=True,
                message="没有需要处理的镜头",
                task_id=None,
                total=0,
                analysis_id=analysis_id
            )
        
        # 创建后台任务
        manager = get_task_manager()
        
        # 检查是否有同类型任务正在运行
        running_task = manager.get_running_task(analysis_id, TaskType.BATCH_SHOT_IMAGE)
        if running_task:
            raise HTTPException(
                status_code=409,
                detail=f"已有批量生成任务正在运行: {running_task.task_id}"
            )
        
        task_id = manager.create_task(
            task_type=TaskType.BATCH_SHOT_IMAGE,
            project_path=analysis_id  # 使用 analysis_id 作为项目标识
        )
        
        # 在后台启动任务
        task = asyncio.create_task(
            _run_batch_shot_image_task(
                task_id=task_id,
                analysis_id=analysis_id,
                analysis_db_id=analysis_db_id,
                shot_ids=shot_ids_to_process,
                size=request.size,
                aspect_ratio=request.aspect_ratio,
                use_character_reference=request.use_character_reference,
                model=request.model,
                concurrency=request.concurrency
            )
        )
        manager.register_running_task(task_id, task)
        
        return BatchShotImageTaskResponse(
            success=True,
            message=f"批量生成任务已创建，共 {len(shot_ids_to_process)} 个镜头待处理",
            task_id=task_id,
            total=len(shot_ids_to_process),
            analysis_id=analysis_id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建批量生成任务失败: {str(e)}")


# ============ 批量角色图片生成 ============

def _get_character_ids_to_process(
    analysis_db_id: int,
    request: BatchCharacterImageGenerateRequest
) -> List[int]:
    """
    获取需要处理的角色 ID 列表（同步版本，供后台任务使用）
    """
    from backend.models.analysis_db import Character, get_database
    
    db = get_database()
    session = db.get_session()
    
    try:
        character_ids_to_process = []
        
        if request.character_ids:
            # 指定了角色ID列表
            character_ids_to_process = list(request.character_ids)
        else:
            # 根据条件查询
            query = session.query(Character).filter(
                Character.analysis_id == analysis_db_id
            )
            if request.pending_only:
                # 同时处理 pending 和 failed 状态的角色（failed 状态表示之前生成失败，需要重试）
                query = query.filter(Character.image_status.in_(['pending', 'failed']))
            
            # 只处理有 prompt 的角色
            query = query.filter(Character.prompt.isnot(None))
            query = query.filter(Character.prompt != '')
            
            characters = query.order_by(Character.id).all()
            character_ids_to_process = [c.id for c in characters]
            
    finally:
        session.close()
    
    return character_ids_to_process


async def _generate_single_character_image_core(
    analysis_db_id: int,
    character_id: int,
    size: str = "2K",
    model: str = "seedream-4.5"
) -> Dict[str, Any]:
    """
    生成单个角色图片的核心逻辑（供批量生成使用）
    
    Args:
        analysis_db_id: 分析记录数据库ID
        character_id: 角色ID
        size: 图像分辨率 2K 或 4K
        model: 绘图模型 seedream-4.5 或 seedream-4.0
    
    Returns:
        {
            "success": bool,
            "character_id": int,
            "character_name": str,
            "image_url": str,
            "image_path": str,
            "error": str (可选)
        }
    """
    from backend.models.analysis_db import Character, get_database
    
    service = get_import_service()
    db = get_database()
    session = db.get_session()
    
    try:
        # 1. 获取角色信息
        character = session.query(Character).filter(
            Character.id == character_id,
            Character.analysis_id == analysis_db_id
        ).first()
        
        if not character:
            return {
                "success": False,
                "character_id": character_id,
                "character_name": None,
                "error": f"角色不存在: character_id={character_id}"
            }
        
        if not character.prompt:
            return {
                "success": False,
                "character_id": character_id,
                "character_name": character.name,
                "error": f"角色 '{character.name}' 没有绘画提示词(prompt)"
            }
        
        char_name = character.name
        char_prompt = character.prompt
        
    finally:
        session.close()
    
    # 2. 更新状态为 generating
    service.update_character_image(
        character_id=character_id,
        image_status='generating'
    )
    
    # 3. 确定保存路径
    output_base = Path(__file__).parent.parent.parent / "output" / "character_images" / str(analysis_db_id)
    output_base.mkdir(parents=True, exist_ok=True)
    
    # 4. 调用图像生成工具
    safe_name = "".join(c if c.isalnum() or c in ('_', '-') else '_' for c in char_name)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename_prefix = f"char_{character_id}_{safe_name}_{timestamp}"
    
    try:
        # 在线程池中执行图像生成
        result_json = await asyncio.to_thread(
            seedream_text_to_image.invoke,
            {
                "prompt": char_prompt,
                "size": size,
                "aspect_ratio": "3:4",
                "save_path": str(output_base),
                "filename_prefix": filename_prefix,
                "model": model,
            }
        )
        
        # 5. 解析结果
        result = json.loads(result_json)
        
        if not result.get("success"):
            # 生成失败
            service.update_character_image(
                character_id=character_id,
                image_status='failed',
                generation_params={"error": result.get("error")}
            )
            return {
                "success": False,
                "character_id": character_id,
                "character_name": char_name,
                "error": result.get("error")
            }
        
        # 6. 获取生成结果
        urls = result.get("urls", [])
        files = result.get("files", [])
        
        image_url = urls[0] if urls else None
        image_path = files[0] if files else None
        
        # 7. 更新数据库
        service.update_character_image(
            character_id=character_id,
            image_status='completed',
            image_url=image_url,
            image_path=image_path,
            generation_params={
                "size": size,
                "aspect_ratio": "3:4",
                "prompt": char_prompt
            }
        )
        
        return {
            "success": True,
            "character_id": character_id,
            "character_name": char_name,
            "image_url": image_url,
            "image_path": image_path
        }
        
    except Exception as e:
        service.update_character_image(
            character_id=character_id,
            image_status='failed',
            generation_params={"error": str(e)}
        )
        return {
            "success": False,
            "character_id": character_id,
            "character_name": char_name,
            "error": str(e)
        }


async def _run_batch_character_image_task(
    task_id: str,
    analysis_id: str,
    analysis_db_id: int,
    character_ids: List[int],
    size: str,
    model: str,
    concurrency: int
):
    """
    后台运行批量角色图片生成任务
    
    通过 TaskManager 实时推送进度到前端
    """
    import logging
    logger = logging.getLogger(__name__)
    
    manager = get_task_manager()
    total = len(character_ids)
    completed = 0
    success_count = 0
    failed_count = 0
    results = []
    
    try:
        logger.info(f"[Task {task_id}] 开始批量生成 {total} 张角色图片, 使用模型: {model}, 分辨率: {size}")
        manager.update_progress(task_id, 0, f"开始批量生成 {total} 张角色图片 (模型: {model})...")
        
        # 使用信号量控制并发
        semaphore = asyncio.Semaphore(concurrency)
        
        async def generate_with_progress(character_id: int, index: int) -> Dict[str, Any]:
            nonlocal completed, success_count, failed_count
            
            async with semaphore:
                try:
                    result = await _generate_single_character_image_core(
                        analysis_db_id=analysis_db_id,
                        character_id=character_id,
                        size=size,
                        model=model
                    )
                    
                    completed += 1
                    progress = int((completed / total) * 100)
                    
                    if result.get("success"):
                        success_count += 1
                        manager.update_progress(
                            task_id, 
                            progress, 
                            f"已完成 {completed}/{total} (成功: {success_count}, 失败: {failed_count})"
                        )
                        # 发送单个角色完成事件，前端可实时更新显示
                        manager.send_character_completed(task_id, {
                            "character_id": character_id,
                            "character_name": result.get("character_name"),
                            "success": True,
                            "image_url": result.get("image_url"),
                            "image_path": result.get("image_path"),
                        })
                    else:
                        failed_count += 1
                        manager.update_progress(
                            task_id, 
                            progress, 
                            f"已完成 {completed}/{total} (成功: {success_count}, 失败: {failed_count})"
                        )
                    
                    return {"character_id": character_id, **result}
                    
                except Exception as e:
                    completed += 1
                    failed_count += 1
                    progress = int((completed / total) * 100)
                    manager.update_progress(
                        task_id, 
                        progress, 
                        f"已完成 {completed}/{total} (成功: {success_count}, 失败: {failed_count})"
                    )
                    logger.error(f"生成角色 {character_id} 失败: {e}")
                    return {"character_id": character_id, "success": False, "error": str(e)}
        
        # 并发执行所有任务
        tasks = [generate_with_progress(cid, i) for i, cid in enumerate(character_ids)]
        raw_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 处理结果
        for raw_result in raw_results:
            if isinstance(raw_result, Exception):
                results.append({
                    "success": False,
                    "error": str(raw_result)
                })
            else:
                results.append(raw_result)
        
        # 完成任务
        manager.complete_task(task_id, {
            "analysis_id": analysis_id,
            "total": total,
            "success_count": success_count,
            "failed_count": failed_count,
            "results": results
        })
        
        logger.info(f"[Task {task_id}] 批量角色图片生成完成: {success_count}/{total} 成功, 使用模型: {model}")
        
    except Exception as e:
        logger.error(f"[Task {task_id}] 批量角色图片生成失败: {e}")
        manager.fail_task(task_id, str(e))


@router.post("/{analysis_id}/characters/batch-generate", response_model=BatchCharacterImageTaskResponse, summary="[已过期] 批量生成角色图片", deprecated=True)
async def batch_generate_character_images(
    analysis_id: str,
    request: BatchCharacterImageGenerateRequest = None
):
    """
    ⚠️ **已过期** - 请使用新接口: `POST /api/assets/images/characters/batch`
    
    批量生成角色图片（异步任务模式）
    
    创建一个后台任务来批量生成角色图片，立即返回任务 ID。
    前端可以通过 SSE 订阅进度更新。
    
    使用方式：
    1. 调用此接口获取 task_id
    2. 通过 GET /api/tasks/{task_id}/stream 订阅 SSE 实时进度
    3. 或通过 GET /api/tasks/{task_id} 轮询任务状态
    
    参数：
    - **analysis_id**: 分析记录UUID
    - **character_ids**: 指定要生成的角色ID列表（可选）
    - **pending_only**: 是否只处理 pending 状态的角色（默认 True）
    - **size**: 图像分辨率（默认 2K）
    - **concurrency**: 并发数 1-10（默认 3）
    """
    # 设置默认请求
    if request is None:
        request = BatchCharacterImageGenerateRequest()
    
    # 转换 analysis_id 为 analysis_db_id
    analysis_db_id = await get_analysis_db_id(analysis_id)
    
    try:
        # 获取要处理的角色列表
        character_ids_to_process = _get_character_ids_to_process(analysis_db_id, request)
        
        if not character_ids_to_process:
            return BatchCharacterImageTaskResponse(
                success=True,
                message="没有需要处理的角色",
                task_id=None,
                total=0,
                analysis_id=analysis_id
            )
        
        # 创建后台任务
        manager = get_task_manager()
        
        # 检查是否有同类型任务正在运行
        running_task = manager.get_running_task(analysis_id, TaskType.BATCH_CHARACTER_IMAGE)
        if running_task:
            raise HTTPException(
                status_code=409,
                detail=f"已有批量角色生成任务正在运行: {running_task.task_id}"
            )
        
        task_id = manager.create_task(
            task_type=TaskType.BATCH_CHARACTER_IMAGE,
            project_path=analysis_id  # 使用 analysis_id 作为项目标识
        )
        
        # 在后台启动任务
        task = asyncio.create_task(
            _run_batch_character_image_task(
                task_id=task_id,
                analysis_id=analysis_id,
                analysis_db_id=analysis_db_id,
                character_ids=character_ids_to_process,
                size=request.size,
                model=request.model,
                concurrency=request.concurrency
            )
        )
        manager.register_running_task(task_id, task)
        
        return BatchCharacterImageTaskResponse(
            success=True,
            message=f"批量生成任务已创建，共 {len(character_ids_to_process)} 个角色待处理",
            task_id=task_id,
            total=len(character_ids_to_process),
            analysis_id=analysis_id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建批量角色生成任务失败: {str(e)}")


@router.get("/{analysis_id}/pending/characters", response_model=PendingItemsResponse, summary="获取待绘画角色")
async def get_pending_characters(analysis_id: str):
    """
    获取待绘画的角色列表
    
    返回 image_status 为 pending 的所有角色
    """
    service = get_import_service()
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        items = service.get_pending_characters(analysis_db_id)
        return PendingItemsResponse(
            success=True,
            items=items,
            count=len(items)
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.get("/{analysis_id}/pending/scenes", response_model=PendingItemsResponse, summary="获取待绘画场景")
async def get_pending_scenes(analysis_id: str):
    """
    获取待绘画的场景列表
    
    返回 image_status 为 pending 的所有场景
    """
    service = get_import_service()
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        items = service.get_pending_scenes(analysis_db_id)
        return PendingItemsResponse(
            success=True,
            items=items,
            count=len(items)
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.get("/{analysis_id}/pending/shots", response_model=PendingItemsResponse, summary="获取待绘画镜头")
async def get_pending_shots(analysis_id: str):
    """
    获取待绘画的镜头列表
    
    返回 image_status 为 pending 的所有镜头，按场景和镜头序号排序
    """
    service = get_import_service()
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        items = service.get_pending_shots(analysis_db_id)
        return PendingItemsResponse(
            success=True,
            items=items,
            count=len(items)
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.get("/{analysis_id}/export", response_model=AnalysisDetailResponse, summary="导出完整分析数据")
async def export_analysis(analysis_id: str):
    """
    导出完整分析数据
    
    包括所有角色、场景、分镜等数据，可用于备份或迁移
    """
    service = get_import_service()
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        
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


# ============ 分镜头图片历史记录 API ============

@router.get("/{analysis_id}/shots/{shot_id}/history", response_model=ShotImageHistoryResponse, summary="获取镜头图片历史")
async def get_shot_image_history(
    analysis_id: str,
    shot_id: int,
    include_deleted: bool = Query(False, description="是否包含已删除的版本")
):
    """
    获取镜头的所有图片历史版本
    
    返回按版本号降序排列的历史记录列表，包含每个版本的详细信息。
    
    - **analysis_id**: 分析记录UUID
    - **shot_id**: 镜头ID
    - **include_deleted**: 是否包含已删除的版本（默认 False）
    """
    service = get_import_service()
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        
        # 验证镜头是否存在且属于该分析记录
        from backend.models.analysis_db import StoryboardShot, StoryboardScene, get_database
        
        db = get_database()
        session = db.get_session()
        
        try:
            shot = session.query(StoryboardShot).filter(StoryboardShot.id == shot_id).first()
            if not shot:
                raise HTTPException(status_code=404, detail=f"镜头不存在: shot_id={shot_id}")
            
            scene = session.query(StoryboardScene).filter(
                StoryboardScene.id == shot.storyboard_scene_id
            ).first()
            
            if not scene or scene.analysis_id != analysis_db_id:
                raise HTTPException(status_code=404, detail="镜头不属于该分析记录")
        finally:
            session.close()
        
        # 获取历史记录
        history = service.get_shot_image_history(shot_id, include_deleted=include_deleted)
        current_version = service.get_shot_current_version(shot_id)
        
        return ShotImageHistoryResponse(
            success=True,
            shot_id=shot_id,
            total_versions=len(history),
            current_version=current_version,
            history=[ShotImageHistoryItem(**h) for h in history]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取历史记录失败: {str(e)}")


@router.get("/{analysis_id}/shots/{shot_id}/history/{version}", response_model=ShotImageVersionDetailResponse, summary="获取指定版本详情")
async def get_shot_image_version(
    analysis_id: str,
    shot_id: int,
    version: int
):
    """
    获取镜头指定版本的详细信息
    
    - **analysis_id**: 分析记录UUID
    - **shot_id**: 镜头ID
    - **version**: 版本号
    """
    service = get_import_service()
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        
        # 验证镜头归属
        from backend.models.analysis_db import StoryboardShot, StoryboardScene, get_database
        
        db = get_database()
        session = db.get_session()
        
        try:
            shot = session.query(StoryboardShot).filter(StoryboardShot.id == shot_id).first()
            if not shot:
                raise HTTPException(status_code=404, detail=f"镜头不存在: shot_id={shot_id}")
            
            scene = session.query(StoryboardScene).filter(
                StoryboardScene.id == shot.storyboard_scene_id
            ).first()
            
            if not scene or scene.analysis_id != analysis_db_id:
                raise HTTPException(status_code=404, detail="镜头不属于该分析记录")
        finally:
            session.close()
        
        # 获取版本详情
        version_data = service.get_shot_image_history_version(shot_id, version)
        
        if not version_data:
            raise HTTPException(status_code=404, detail=f"版本不存在: version={version}")
        
        return ShotImageVersionDetailResponse(
            success=True,
            data=ShotImageHistoryItem(**version_data)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取版本详情失败: {str(e)}")


@router.post("/{analysis_id}/shots/{shot_id}/history/{version}/set-current", response_model=VersionOperationResponse, summary="设置当前版本")
async def set_shot_image_current_version(
    analysis_id: str,
    shot_id: int,
    version: int
):
    """
    将指定版本设置为当前使用的版本
    
    此操作会同时更新 storyboard_shots 表中的图片信息，
    使得前端显示和使用指定版本的图片。
    
    - **analysis_id**: 分析记录UUID
    - **shot_id**: 镜头ID
    - **version**: 要设置的版本号
    """
    service = get_import_service()
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        
        # 验证镜头归属
        from backend.models.analysis_db import StoryboardShot, StoryboardScene, get_database
        
        db = get_database()
        session = db.get_session()
        
        try:
            shot = session.query(StoryboardShot).filter(StoryboardShot.id == shot_id).first()
            if not shot:
                raise HTTPException(status_code=404, detail=f"镜头不存在: shot_id={shot_id}")
            
            scene = session.query(StoryboardScene).filter(
                StoryboardScene.id == shot.storyboard_scene_id
            ).first()
            
            if not scene or scene.analysis_id != analysis_db_id:
                raise HTTPException(status_code=404, detail="镜头不属于该分析记录")
        finally:
            session.close()
        
        # 设置当前版本
        success = service.set_shot_image_current_version(shot_id, version)
        
        if not success:
            raise HTTPException(status_code=404, detail=f"版本不存在或已被删除: version={version}")
        
        return VersionOperationResponse(
            success=True,
            message=f"已将版本 {version} 设置为当前版本",
            shot_id=shot_id,
            version=version
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"设置当前版本失败: {str(e)}")


@router.delete("/{analysis_id}/shots/{shot_id}/history/{version}", response_model=VersionOperationResponse, summary="删除指定版本")
async def delete_shot_image_version(
    analysis_id: str,
    shot_id: int,
    version: int,
    hard_delete: bool = Query(False, description="是否硬删除（从数据库完全移除）")
):
    """
    删除指定版本的历史记录
    
    默认为软删除（设置状态为 deleted），记录仍保留在数据库中。
    如果指定 hard_delete=True，则从数据库完全删除。
    
    **注意**: 不能删除当前正在使用的版本，请先切换到其他版本。
    
    - **analysis_id**: 分析记录UUID
    - **shot_id**: 镜头ID
    - **version**: 要删除的版本号
    - **hard_delete**: 是否硬删除（默认 False）
    """
    service = get_import_service()
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        
        # 验证镜头归属
        from backend.models.analysis_db import StoryboardShot, StoryboardScene, get_database
        
        db = get_database()
        session = db.get_session()
        
        try:
            shot = session.query(StoryboardShot).filter(StoryboardShot.id == shot_id).first()
            if not shot:
                raise HTTPException(status_code=404, detail=f"镜头不存在: shot_id={shot_id}")
            
            scene = session.query(StoryboardScene).filter(
                StoryboardScene.id == shot.storyboard_scene_id
            ).first()
            
            if not scene or scene.analysis_id != analysis_db_id:
                raise HTTPException(status_code=404, detail="镜头不属于该分析记录")
        finally:
            session.close()
        
        # 删除版本
        from backend.services.analysis_import import AnalysisImportError
        
        try:
            success = service.delete_shot_image_version(shot_id, version, hard_delete=hard_delete)
        except AnalysisImportError as e:
            raise HTTPException(status_code=400, detail=str(e))
        
        if not success:
            raise HTTPException(status_code=404, detail=f"版本不存在: version={version}")
        
        delete_type = "硬删除" if hard_delete else "软删除"
        return VersionOperationResponse(
            success=True,
            message=f"已{delete_type}版本 {version}",
            shot_id=shot_id,
            version=version
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除版本失败: {str(e)}")


@router.put("/{analysis_id}/shots/{shot_id}/history/{version}/note", response_model=VersionOperationResponse, summary="更新版本备注")
async def update_shot_image_version_note(
    analysis_id: str,
    shot_id: int,
    version: int,
    request: UpdateVersionNoteRequest
):
    """
    更新指定版本的备注
    
    可用于标记重要版本或添加说明。
    
    - **analysis_id**: 分析记录UUID
    - **shot_id**: 镜头ID
    - **version**: 版本号
    - **note**: 备注内容
    """
    service = get_import_service()
    
    try:
        analysis_db_id = await get_analysis_db_id(analysis_id)
        
        # 验证镜头归属
        from backend.models.analysis_db import StoryboardShot, StoryboardScene, get_database
        
        db = get_database()
        session = db.get_session()
        
        try:
            shot = session.query(StoryboardShot).filter(StoryboardShot.id == shot_id).first()
            if not shot:
                raise HTTPException(status_code=404, detail=f"镜头不存在: shot_id={shot_id}")
            
            scene = session.query(StoryboardScene).filter(
                StoryboardScene.id == shot.storyboard_scene_id
            ).first()
            
            if not scene or scene.analysis_id != analysis_db_id:
                raise HTTPException(status_code=404, detail="镜头不属于该分析记录")
        finally:
            session.close()
        
        # 更新备注
        success = service.update_shot_image_version_note(shot_id, version, request.note)
        
        if not success:
            raise HTTPException(status_code=404, detail=f"版本不存在: version={version}")
        
        return VersionOperationResponse(
            success=True,
            message=f"已更新版本 {version} 的备注",
            shot_id=shot_id,
            version=version
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新备注失败: {str(e)}")

