# -*- coding: utf-8 -*-
"""
🎬 统一媒体生成 API

提供图片、视频等媒体生成的统一入口，与现有分散接口并行工作。

接口列表:
- POST /media/generate           - 统一生成入口
- GET  /media/models             - 列出可用模型
- GET  /media/models/{id}        - 获取模型详情
- GET  /media/providers          - 列出供应商
- GET  /media/tasks              - 列出任务列表
- GET  /media/stats              - 获取任务统计
- GET  /media/tasks/{task_id}    - 查询单个任务状态
- POST /media/tasks/{task_id}/cancel - 取消任务
- GET  /media/tasks/{task_id}/stream - SSE 订阅任务进度

与旧接口的关系:
- 旧接口 /assets/images/* 继续可用，不受影响
- 新接口面向未来，统一处理图片和视频生成
- 前端可按需逐步迁移
"""

import json
import asyncio
import uuid
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Query, Path
from fastapi.responses import StreamingResponse

logger = logging.getLogger(__name__)
from pydantic import BaseModel, Field

from backend.services.media import (
    get_media_service,
    MediaGenerationRequest,
    MediaGenerationResult,
    MediaType,
    GenerationMode,
    ExecutionMode,
    TaskStatus,
)
from backend.db_tools.base_tools import set_project_context
from backend.db_tools.queue_tools import list_tasks, get_queue_stats, cancel_task as queue_cancel_task, delete_task as queue_delete_task


router = APIRouter()


# ============================================================================
#                              请求/响应模型
# ============================================================================

class UnifiedGenerateRequest(BaseModel):
    """
    统一媒体生成请求
    
    通用模型，适用于图片和视频生成。
    相比旧的分散接口，不再区分 character/scene/shot 等实体类型。
    """
    # === 必填参数 ===
    prompt: str = Field(..., description="生成提示词")
    model: str = Field("seedream-5.0", description="模型 ID (seedream-5.0, seedream-4.5, seedream-4.0, fal-flux-pro 等)")
    
    # === 生成模式 ===
    mode: str = Field(
        default="t2i", 
        description="生成模式: t2i(文生图), i2i(图生图), t2v(文生视频), i2v(图生视频)"
    )
    
    # === 输出参数 ===
    aspect_ratio: str = Field(default="1:1", description="宽高比 (1:1, 16:9, 9:16, 4:3, 3:4)")
    size: str = Field(default="2K", description="尺寸规格 (2K, 4K)")
    
    # === 视频特定参数 ===
    duration: str = Field(default="5", description="视频时长(秒)")
    resolution: str = Field(default="720p", description="视频分辨率 (720p, 1080p)")
    camera_fixed: Optional[bool] = Field(default=None, description="是否固定摄像机位置 (Seedance 模型专用)")
    
    # === img2img / img2video 参数 ===
    input_image: Optional[str] = Field(None, description="输入图片 URL (i2i/i2v 模式)")
    input_images: List[str] = Field(default_factory=list, description="多输入图片列表")
    end_frame: Optional[str] = Field(None, description="尾帧图片路径或 URL (首尾帧模式，如 Seedance)")
    strength: float = Field(default=0.6, ge=0.0, le=1.0, description="img2img 强度 (0-1, 越高变化越大)")
    
    # === Seedance 2.0 多模态参考 ===
    reference_images: List[str] = Field(default_factory=list, description="参考图片 URL (多模态参考，最多 9 张)")
    reference_videos: List[str] = Field(default_factory=list, description="参考视频 URL (最多 3 个，总时长 ≤15s)")
    reference_audios: List[str] = Field(default_factory=list, description="参考音频 URL (最多 3 个，总时长 ≤15s)")
    web_search: bool = Field(default=False, description="启用联网搜索增强 (Seedance 2.0 文生视频)")
    watermark: bool = Field(default=False, description="是否添加水印")
    generate_audio: bool = Field(default=True, description="是否生成有声视频 (Seedance 2.0)")
    
    # === 关联信息（可选）===
    project_id: Optional[str] = Field(None, description="项目 ID")
    entity_type: Optional[str] = Field(None, description="实体类型 (character/scene/shot/prop)")
    entity_id: Optional[int] = Field(None, description="实体 ID")
    asset_id: Optional[str] = Field(None, description="素材 ID (回写时使用)")
    
    # === 执行模式 ===
    sync: bool = Field(default=False, description="是否同步执行 (True=等待结果, False=返回任务ID)")
    wait_for_result: bool = Field(default=False, description="异步 API 时是否轮询等待结果")
    priority: int = Field(default=5, ge=1, le=10, description="优先级 (1-10, 越小越优先)")
    
    # === 额外参数（供应商特定）===
    extra_params: Dict[str, Any] = Field(default_factory=dict, description="额外参数")


class GeneratedAssetResponse(BaseModel):
    """生成的素材"""
    id: str = Field(..., description="素材 ID")
    url: str = Field(..., description="远程 URL")
    local_path: Optional[str] = Field(None, description="本地路径")
    media_type: str = Field(..., description="媒体类型 (image/video)")
    width: Optional[int] = None
    height: Optional[int] = None
    duration: Optional[float] = None
    file_format: Optional[str] = None
    file_size: Optional[int] = None


class UnifiedGenerateResponse(BaseModel):
    """统一生成响应"""
    success: bool = Field(..., description="是否成功")
    
    # === 任务标识 ===
    task_id: str = Field("", description="任务 ID")
    request_id: Optional[str] = Field(None, description="供应商原始请求 ID")
    
    # === 状态 ===
    status: str = Field("pending", description="状态: pending/running/completed/failed")
    progress: Optional[float] = Field(None, description="进度百分比 (0-100)")
    
    # === 结果（同步模式或已完成时）===
    assets: List[GeneratedAssetResponse] = Field(default_factory=list, description="生成的素材列表")
    
    # === 供应商和模型 ===
    provider_id: Optional[str] = None
    provider_name: Optional[str] = None
    model_id: Optional[str] = None
    model_name: Optional[str] = None
    
    # === 耗时 ===
    elapsed_seconds: Optional[float] = None
    
    # === 错误 ===
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    message: str = Field("", description="提示信息")


class ModelInfoResponse(BaseModel):
    """模型信息"""
    model_id: str
    model_name: str
    provider_id: str
    provider_name: str
    media_type: str = "image"
    quality_tier: str = "standard"
    supports_modes: List[str] = Field(default_factory=list, description="支持的生成模式")
    default_size: str = "1024x1024"
    max_size: str = "2048x2048"
    supports_batch: bool = False


class ModelsListResponse(BaseModel):
    """模型列表响应"""
    success: bool = True
    models: List[Dict[str, Any]] = Field(default_factory=list)
    total: int = 0


class ProvidersListResponse(BaseModel):
    """供应商列表响应"""
    success: bool = True
    providers: List[Dict[str, Any]] = Field(default_factory=list)


class TaskQueryRequest(BaseModel):
    """任务查询请求"""
    model: str = Field(..., description="模型 ID (用于确定供应商)")


# ============================================================================
#                              辅助函数
# ============================================================================

def _convert_to_generation_mode(mode: str) -> GenerationMode:
    """转换生成模式字符串为枚举"""
    mode_mapping = {
        "t2i": GenerationMode.TEXT_TO_IMAGE,
        "text_to_image": GenerationMode.TEXT_TO_IMAGE,
        "i2i": GenerationMode.IMAGE_TO_IMAGE,
        "image_to_image": GenerationMode.IMAGE_TO_IMAGE,
        "t2v": GenerationMode.TEXT_TO_VIDEO,
        "text_to_video": GenerationMode.TEXT_TO_VIDEO,
        "i2v": GenerationMode.IMAGE_TO_VIDEO,
        "image_to_video": GenerationMode.IMAGE_TO_VIDEO,
        "tts": GenerationMode.TEXT_TO_SPEECH,
        "t2a": GenerationMode.TEXT_TO_AUDIO,
        "vc": GenerationMode.VOICE_CLONE,
    }
    return mode_mapping.get(mode.lower(), GenerationMode.TEXT_TO_IMAGE)


def _convert_result_to_response(result: MediaGenerationResult) -> UnifiedGenerateResponse:
    """将内部结果转换为 API 响应"""
    assets = []
    for asset in result.assets:
        assets.append(GeneratedAssetResponse(
            id=asset.id,
            url=asset.url,
            local_path=asset.local_path,
            media_type=asset.media_type if isinstance(asset.media_type, str) else asset.media_type.value,
            width=asset.width,
            height=asset.height,
            duration=asset.duration,
            file_format=asset.file_format,
            file_size=asset.file_size,
        ))
    
    return UnifiedGenerateResponse(
        success=result.success,
        task_id=result.task_id,
        request_id=result.request_id,
        status=result.status if isinstance(result.status, str) else result.status.value,
        progress=result.progress,
        assets=assets,
        provider_id=result.provider.provider_id if result.provider else None,
        provider_name=result.provider.provider_name if result.provider else None,
        model_id=result.model.model_id if result.model else None,
        model_name=result.model.model_name if result.model else None,
        elapsed_seconds=result.elapsed_seconds,
        error_code=result.error_code,
        error_message=result.error_message,
        message="生成成功" if result.success else (result.error_message or "生成失败"),
    )


# ============================================================================
#                              统一生成入口
# ============================================================================

@router.post("/generate", response_model=UnifiedGenerateResponse, summary="统一媒体生成")
async def unified_generate(request: UnifiedGenerateRequest):
    """
    🎬 统一媒体生成入口
    
    支持图片和视频生成，根据 model 自动路由到对应供应商。
    
    **生成模式:**
    - `t2i`: 文字生成图片 (默认)
    - `i2i`: 图片生成图片 (需要 input_image)
    - `t2v`: 文字生成视频
    - `i2v`: 图片生成视频 (需要 input_image)
    
    **执行模式:**
    - `sync=False` (默认): 异步执行，立即返回 task_id，通过 /tasks/{task_id} 查询结果
    - `sync=True`: 同步执行，阻塞等待结果返回
    
    **示例请求:**
    ```json
    {
        "prompt": "一只可爱的猫咪在阳光下打盹",
        "model": "seedream-5.0",
        "mode": "t2i",
        "aspect_ratio": "1:1",
        "size": "2K",
        "sync": false
    }
    ```
    """
    # 设置项目上下文
    if request.project_id:
        set_project_context(request.project_id)
    
    # 构建内部请求
    extra_params = request.extra_params.copy()
    
    # strength 参数只对支持 img2img 的模型有效，Sora2 不使用
    if not request.model.startswith("sora2"):
        extra_params["strength"] = request.strength
    
    # priority 用于队列调度
    extra_params["priority"] = request.priority
    
    # camera_fixed 参数 (Seedance 模型专用)
    if request.camera_fixed is not None:
        extra_params["camera_fixed"] = request.camera_fixed
    
    # ⭐ end_frame 尾帧参数 (首尾帧模式：Seedance, Veo3.1)
    if request.end_frame:
        logger.info(f"📍 收到尾帧参数: {request.end_frame[:100] if len(request.end_frame) > 100 else request.end_frame}")
        extra_params["end_image_url"] = request.end_frame
    else:
        logger.debug(f"📍 无尾帧参数 (end_frame={request.end_frame})")
    
    # ⭐ Seedance 2.0 多模态参考参数
    if request.reference_images:
        extra_params["reference_images"] = request.reference_images
    if request.reference_videos:
        extra_params["reference_videos"] = request.reference_videos
    if request.reference_audios:
        extra_params["reference_audios"] = request.reference_audios
    if request.web_search:
        extra_params["web_search"] = True
    if request.watermark:
        extra_params["watermark"] = True
    
    # generate_audio 直接传到 extra_params（Seedance 2.0 使用）
    extra_params["generate_audio"] = request.generate_audio
    
    media_request = MediaGenerationRequest(
        prompt=request.prompt,
        model=request.model,
        mode=_convert_to_generation_mode(request.mode),
        input_image=request.input_image,
        input_images=request.input_images,
        aspect_ratio=request.aspect_ratio,
        size=request.size,
        duration=request.duration,
        resolution=request.resolution,
        generate_audio=request.generate_audio,
        reference_videos=request.reference_videos,
        reference_images=request.reference_images,
        reference_audios=request.reference_audios,
        web_search=request.web_search,
        watermark=request.watermark,
        execution_mode=ExecutionMode.SYNC if request.sync else ExecutionMode.QUEUE,
        wait_for_result=request.wait_for_result,
        project_id=request.project_id,
        entity_type=request.entity_type,
        entity_id=request.entity_id,
        asset_id=request.asset_id,
        extra_params=extra_params,
    )
    
    # 调用服务
    # 注意：使用 asyncio.to_thread 避免阻塞事件循环
    # service.generate() 是同步方法，在 sync 模式下可能耗时较长
    service = get_media_service()
    
    try:
        result = await asyncio.to_thread(service.generate, media_request)
        return _convert_result_to_response(result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成失败: {str(e)}")


# ============================================================================
#                              模型管理
# ============================================================================

@router.get("/models", response_model=ModelsListResponse, summary="列出可用模型")
async def list_models(
    media_type: Optional[str] = Query(None, description="媒体类型筛选: image/video/audio"),
):
    """
    列出所有可用的生成模型
    
    可通过 media_type 筛选特定类型的模型。
    
    **示例响应:**
    ```json
    {
        "success": true,
        "models": [
            {
                "model_id": "seedream-5.0",
                "model_name": "SeedDream 5.0",
                "provider_id": "jimeng",
                "media_type": "image",
                "quality_tier": "premium"
            }
        ],
        "total": 1
    }
    ```
    """
    service = get_media_service()
    result = service.list_models(media_type=media_type)
    return ModelsListResponse(**result)


@router.get("/models/{model_id}", summary="获取模型详情")
async def get_model_info(
    model_id: str = Path(..., description="模型 ID"),
):
    """
    获取单个模型的详细信息
    
    包括模型支持的生成模式、尺寸限制、质量等级等。
    """
    service = get_media_service()
    result = service.get_model_info(model_id)
    
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error", "模型不存在"))
    
    return result


@router.get("/providers", response_model=ProvidersListResponse, summary="列出供应商")
async def list_providers():
    """
    列出所有可用的媒体生成供应商
    
    **示例响应:**
    ```json
    {
        "success": true,
        "providers": [
            {
                "provider_id": "jimeng",
                "provider_name": "即梦 AI",
                "api_type": "sync",
                "models_count": 2
            }
        ]
    }
    ```
    """
    service = get_media_service()
    result = service.list_providers()
    return ProvidersListResponse(**result)


# ============================================================================
#                              任务列表和统计
# ============================================================================

class TasksListResponse(BaseModel):
    """任务列表响应"""
    success: bool = True
    total: int = 0
    offset: int = 0
    limit: int = 50
    tasks: List[Dict[str, Any]] = Field(default_factory=list)


class TasksStatsResponse(BaseModel):
    """任务统计响应"""
    success: bool = True
    queue_length: int = 0
    running_count: int = 0
    by_status: Dict[str, int] = Field(default_factory=dict)
    by_type: Dict[str, int] = Field(default_factory=dict)
    today: Dict[str, int] = Field(default_factory=dict)


@router.get("/tasks", response_model=TasksListResponse, summary="列出媒体生成任务")
async def list_media_tasks(
    status: Optional[str] = Query(None, description="状态筛选: pending/queued/running/completed/failed/cancelled"),
    media_type: Optional[str] = Query(None, description="媒体类型: image/video/audio"),
    project_id: Optional[str] = Query(None, description="项目 ID"),
    limit: int = Query(50, ge=1, le=200, description="返回数量"),
    offset: int = Query(0, ge=0, description="偏移量"),
):
    """
    列出媒体生成任务
    
    获取媒体生成任务列表，支持按状态、类型、项目筛选。
    
    **状态说明:**
    - `pending`: 等待入队
    - `queued`: 已入队
    - `running`: 执行中
    - `completed`: 已完成
    - `failed`: 失败
    - `cancelled`: 已取消
    
    **示例响应:**
    ```json
    {
        "success": true,
        "total": 100,
        "offset": 0,
        "limit": 50,
        "tasks": [
            {
                "id": "task-uuid",
                "task_type": "image",
                "status": "completed",
                "created_at": "2025-01-08T10:00:00Z",
                "completed_at": "2025-01-08T10:01:00Z"
            }
        ]
    }
    ```
    """
    # 如果指定了 media_type，映射到 task_type
    # 媒体任务类型: image, video, audio
    task_type = ""
    if media_type:
        if media_type in ["image", "video", "audio"]:
            task_type = media_type
    
    result = list_tasks.invoke({
        "status": status or "",
        "task_type": task_type,
        "project_id": project_id or "",
        "batch_id": "",
        "limit": limit,
        "offset": offset,
    })
    
    return json.loads(result)


@router.get("/stats", response_model=TasksStatsResponse, summary="获取媒体任务统计")
async def get_media_stats(
    project_id: Optional[str] = Query(None, description="项目 ID (可选)"),
):
    """
    获取媒体生成任务统计
    
    返回队列长度、运行中任务数、各状态/类型的任务统计、今日统计等。
    
    **示例响应:**
    ```json
    {
        "success": true,
        "queue_length": 5,
        "running_count": 2,
        "by_status": {
            "pending": 3,
            "queued": 2,
            "running": 2,
            "completed": 100,
            "failed": 5
        },
        "by_type": {
            "image": 80,
            "video": 30
        },
        "today": {
            "submitted": 20,
            "completed": 15,
            "failed": 1
        }
    }
    ```
    """
    result = get_queue_stats.invoke({
        "project_id": project_id or "",
    })
    
    return json.loads(result)


# ============================================================================
#                              任务查询（单个）
# ============================================================================

@router.get("/tasks/{task_id}", summary="查询任务状态")
async def get_task_status(
    task_id: str = Path(..., description="任务 ID"),
    model: str = Query(..., description="模型 ID (用于确定供应商)"),
):
    """
    查询生成任务的当前状态
    
    对于异步生成任务，使用此接口轮询结果。
    
    **状态说明:**
    - `pending`: 等待处理
    - `running`: 生成中
    - `generated`: 已生成 (远程 URL 可用)
    - `downloading`: 下载中
    - `completed`: 已完成 (本地路径可用)
    - `failed`: 失败
    - `cancelled`: 已取消
    """
    service = get_media_service()
    
    try:
        # query_task 可能触发 provider 的同步 HTTP 轮询/查询（requests），必须放到线程池里
        # 否则会阻塞事件循环，导致整个 FastAPI worker 的其他接口都进入等待
        result = await asyncio.to_thread(service.query_task, task_id=task_id, model=model)
        return _convert_result_to_response(result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.post("/tasks/{task_id}/cancel", summary="取消任务")
async def cancel_media_task(
    task_id: str = Path(..., description="任务 ID"),
):
    """
    取消正在执行的生成任务
    
    将任务状态更新为 cancelled，对于尚未开始执行的任务会生效。
    对于已经在供应商端执行中的任务，取消可能不会立即生效。
    """
    result = queue_cancel_task.invoke({"task_id": task_id})
    data = json.loads(result)
    
    if not data.get("success"):
        raise HTTPException(status_code=400, detail=data.get("error"))
    
    return data


@router.delete("/tasks/{task_id}", summary="删除任务")
async def delete_media_task(
    task_id: str = Path(..., description="任务 ID"),
):
    """
    删除已完成/已取消/已失败的任务
    
    仅限状态为 completed、cancelled、failed 的任务可以删除。
    """
    result = queue_delete_task.invoke({"task_id": task_id})
    data = json.loads(result)
    
    if not data.get("success"):
        raise HTTPException(status_code=400, detail=data.get("error"))
    
    return data


# ============================================================================
#                              SSE 流式进度
# ============================================================================

@router.get("/tasks/{task_id}/stream", summary="SSE 订阅任务进度")
async def stream_task_progress(
    task_id: str = Path(..., description="任务 ID"),
    model: str = Query(..., description="模型 ID"),
):
    """
    通过 SSE 订阅单个任务的进度
    
    **事件类型:**
    - `progress`: 进度更新
    - `completed`: 任务完成
    - `failed`: 任务失败
    
    **示例事件:**
    ```
    data: {"status": "running", "progress": 50}
    
    data: {"status": "completed", "assets": [...]}
    ```
    """
    service = get_media_service()
    
    async def event_generator():
        yield ": stream-start\n\n"
        
        max_polls = 120  # 最多轮询 120 次（10分钟）
        poll_interval = 5  # 每 5 秒轮询一次
        
        for _ in range(max_polls):
            try:
                # query_task 可能触发同步网络请求（requests），放到线程池避免阻塞事件循环
                result = await asyncio.to_thread(service.query_task, task_id=task_id, model=model)
                response = _convert_result_to_response(result)
                
                # 发送进度事件
                event_data = {
                    "status": response.status,
                    "progress": response.progress,
                    "success": response.success,
                }
                
                if result.status in [TaskStatus.COMPLETED, TaskStatus.GENERATED]:
                    event_data["assets"] = [a.dict() for a in response.assets]
                    yield f"event: completed\ndata: {json.dumps(event_data, ensure_ascii=False)}\n\n"
                    break
                elif result.status == TaskStatus.FAILED:
                    event_data["error_code"] = response.error_code
                    event_data["error_message"] = response.error_message
                    yield f"event: failed\ndata: {json.dumps(event_data, ensure_ascii=False)}\n\n"
                    break
                else:
                    yield f"event: progress\ndata: {json.dumps(event_data, ensure_ascii=False)}\n\n"
                
                await asyncio.sleep(poll_interval)
                
            except Exception as e:
                yield f"event: error\ndata: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"
                break
        
        yield ": stream-end\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


# ============================================================================
#                              辅助接口
# ============================================================================

@router.get("/health", summary="媒体服务健康检查")
async def media_health():
    """
    检查媒体生成服务的健康状态
    """
    service = get_media_service()
    
    try:
        models = service.list_models()
        providers = service.list_providers()
        
        return {
            "success": True,
            "status": "healthy",
            "models_count": models.get("total", 0),
            "providers_count": len(providers.get("providers", [])),
        }
    except Exception as e:
        return {
            "success": False,
            "status": "unhealthy",
            "error": str(e),
        }
