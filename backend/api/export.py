# -*- coding: utf-8 -*-
"""
[EXPORT] 视频导出 API

提供视频导出功能端点：
    POST /api/export/video       - 提交导出任务
    GET  /api/export/video/{task_id}/status  - 查询任务状态
"""

from typing import List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.services.video_export_service import video_export_service, ExportStatus

router = APIRouter()


# ============ 请求/响应模型 ============


class ExportClipRequest(BaseModel):
    """单个导出片段"""
    source_path: str = Field(..., description="源文件路径或 URL")
    asset_type: str = Field("video", description="类型: image 或 video")
    duration_seconds: float = Field(5.0, description="片段时长（秒）")


class ExportVideoRequest(BaseModel):
    """导出视频请求"""
    project_id: str = Field(..., description="项目 ID")
    clips: List[ExportClipRequest] = Field(..., description="片段列表", min_length=1)
    resolution: str = Field("1920x1080", description="输出分辨率，如 1920x1080")
    fps: int = Field(30, description="输出帧率", ge=1, le=120)


class ExportVideoResponse(BaseModel):
    """导出视频响应"""
    success: bool
    task_id: str
    message: str


class ExportStatusResponse(BaseModel):
    """导出状态响应"""
    task_id: str
    status: str
    progress: int
    output_path: Optional[str] = None
    error_message: Optional[str] = None


# ============ API 端点 ============


@router.post("/video", response_model=ExportVideoResponse, summary="提交视频导出任务")
async def export_video(request: ExportVideoRequest):
    """
    提交视频导出任务
    
    将时间轴上的片段（图片/视频）拼接为一个完整的 MP4 文件。
    任务在后台异步执行，通过 SSE 广播进度（export:progress）和完成（export:completed）事件。
    
    请求示例:
    ```json
    {
        "project_id": "abc123",
        "clips": [
            {"source_path": "/path/to/image.png", "asset_type": "image", "duration_seconds": 5},
            {"source_path": "/path/to/video.mp4", "asset_type": "video", "duration_seconds": 4.2}
        ],
        "resolution": "1920x1080",
        "fps": 30
    }
    ```
    """
    clips_data = [clip.model_dump() for clip in request.clips]
    
    task = video_export_service.create_task(
        project_id=request.project_id,
        clips=clips_data,
        resolution=request.resolution,
        fps=request.fps,
    )
    
    if task.status == ExportStatus.FAILED:
        raise HTTPException(
            status_code=400,
            detail=task.error_message or "导出任务创建失败",
        )
    
    return ExportVideoResponse(
        success=True,
        task_id=task.task_id,
        message=f"导出任务已创建，共 {len(request.clips)} 个片段",
    )


@router.get(
    "/video/{task_id}/status",
    response_model=ExportStatusResponse,
    summary="查询导出任务状态",
)
async def get_export_status(task_id: str):
    """
    查询导出任务状态
    
    返回任务的当前状态、进度百分比以及（完成时的）输出路径。
    """
    task = video_export_service.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    return ExportStatusResponse(
        task_id=task.task_id,
        status=task.status.value,
        progress=task.progress,
        output_path=task.output_path,
        error_message=task.error_message,
    )
