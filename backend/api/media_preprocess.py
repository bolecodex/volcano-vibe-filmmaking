# -*- coding: utf-8 -*-
"""
媒体预处理 API

提供媒体文件的预处理功能：
- 本地文件导入（生成缩略图、提取元信息）
- 批量预处理
- 查询缓存状态

用于实现专业级剪辑软件的快速渲染体验。
"""

import logging
import shutil
import uuid
from pathlib import Path
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Body
from pydantic import BaseModel, Field

from backend.services.media_preprocessor import (
    get_media_preprocessor,
    MediaCacheInfo,
    CacheStatus,
    batch_ensure_thumbnails,
)
from backend.services.path_service import path_service

logger = logging.getLogger(__name__)

router = APIRouter()


# ============================================================================
#                              请求/响应模型
# ============================================================================

class PreprocessRequest(BaseModel):
    """预处理请求"""
    source_path: str = Field(..., description="源文件路径")
    media_type: str = Field(..., description="媒体类型: image / video")
    generate_frames: bool = Field(False, description="是否生成帧序列（时间轴用）")
    generate_proxy: bool = Field(False, description="是否生成代理视频（大文件用）")


class ImportLocalRequest(BaseModel):
    """本地文件导入请求"""
    source_path: str = Field(..., description="本地文件路径")
    project_id: str = Field(..., description="项目 ID")
    copy_to_project: bool = Field(True, description="是否复制到项目目录")
    generate_frames: bool = Field(False, description="是否生成帧序列")


class BatchPreprocessRequest(BaseModel):
    """批量预处理请求"""
    source_paths: List[str] = Field(..., description="源文件路径列表")
    media_type: str = Field("auto", description="媒体类型: image / video / auto")


class PreprocessResponse(BaseModel):
    """预处理响应"""
    success: bool
    cache_id: str = ""
    source_path: str = ""
    thumbnail_path: Optional[str] = None
    thumbnail_url: Optional[str] = None  # 前端可用的 URL
    thumbnail_blur: Optional[str] = None
    frame_sequence_dir: Optional[str] = None
    frame_count: int = 0
    frame_interval_ms: int = 1000
    proxy_path: Optional[str] = None
    duration_ms: Optional[int] = None
    width: Optional[int] = None
    height: Optional[int] = None
    has_audio: bool = False
    status: str = "ready"
    error_message: Optional[str] = None


class ImportLocalResponse(BaseModel):
    """本地文件导入响应"""
    success: bool
    asset_id: str = ""
    media_type: str = ""
    local_path: str = ""
    thumbnail_path: Optional[str] = None
    thumbnail_url: Optional[str] = None
    thumbnail_blur: Optional[str] = None
    frame_sequence_dir: Optional[str] = None
    frame_count: int = 0
    duration_ms: Optional[int] = None
    width: Optional[int] = None
    height: Optional[int] = None
    has_audio: bool = False
    error_message: Optional[str] = None


# ============================================================================
#                              工具函数
# ============================================================================

def path_to_serve_url(local_path: Optional[str]) -> Optional[str]:
    """将本地路径转换为前端可用的服务 URL"""
    if not local_path:
        return None
    return f"/api/files/serve?path={local_path}"


def detect_media_type(file_path: str) -> str:
    """根据文件扩展名检测媒体类型"""
    suffix = Path(file_path).suffix.lower()
    
    video_extensions = {'.mp4', '.mov', '.webm', '.avi', '.mkv', '.m4v', '.wmv', '.flv'}
    image_extensions = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp', '.tiff'}
    
    if suffix in video_extensions:
        return "video"
    elif suffix in image_extensions:
        return "image"
    else:
        return "unknown"


# ============================================================================
#                              API 端点
# ============================================================================

@router.post("/preprocess", response_model=PreprocessResponse, summary="预处理媒体文件")
async def preprocess_media(request: PreprocessRequest):
    """
    预处理媒体文件（生成缩略图、帧序列等）
    
    用于：
    - 视频下载完成后自动预处理
    - 手动触发预处理
    """
    source = Path(request.source_path)
    
    if not source.exists():
        raise HTTPException(404, f"文件不存在: {request.source_path}")
    
    preprocessor = get_media_preprocessor()
    
    if request.media_type == "video":
        cache_info = await preprocessor.process_video(
            request.source_path,
            generate_frames=request.generate_frames,
            generate_proxy=request.generate_proxy,
        )
    elif request.media_type == "image":
        cache_info = await preprocessor.process_image(request.source_path)
    else:
        raise HTTPException(400, f"不支持的媒体类型: {request.media_type}")
    
    return PreprocessResponse(
        success=cache_info.status == CacheStatus.READY,
        cache_id=cache_info.id,
        source_path=cache_info.source_path,
        thumbnail_path=cache_info.thumbnail_path,
        thumbnail_url=path_to_serve_url(cache_info.thumbnail_path),
        thumbnail_blur=cache_info.thumbnail_blur,
        frame_sequence_dir=cache_info.frame_sequence_dir,
        frame_count=cache_info.frame_count,
        frame_interval_ms=cache_info.frame_interval_ms,
        proxy_path=cache_info.proxy_path,
        duration_ms=cache_info.duration_ms,
        width=cache_info.width,
        height=cache_info.height,
        has_audio=cache_info.has_audio,
        status=cache_info.status.value,
        error_message=cache_info.error_message,
    )


@router.post("/import-local", response_model=ImportLocalResponse, summary="导入本地文件")
async def import_local_file(request: ImportLocalRequest):
    """
    导入本地媒体文件
    
    流程：
    1. 验证文件存在
    2. 可选：复制到项目目录
    3. 使用 ffmpeg 生成缩略图
    4. 提取媒体信息
    5. 返回处理结果
    """
    source = Path(request.source_path)
    
    if not source.exists():
        raise HTTPException(404, f"文件不存在: {request.source_path}")
    
    # 检测媒体类型
    media_type = detect_media_type(request.source_path)
    if media_type == "unknown":
        raise HTTPException(400, f"不支持的文件类型: {source.suffix}")
    
    # 生成资源 ID
    asset_id = str(uuid.uuid4())[:8]
    
    # 目标路径
    if request.copy_to_project:
        target_dir = path_service.get_asset_storage_path(
            project_id=request.project_id,
            owner_type="local",
            owner_id=0,
        )
        target_dir.mkdir(parents=True, exist_ok=True)
        
        target_path = target_dir / f"{asset_id}{source.suffix}"
        
        try:
            shutil.copy2(source, target_path)
            final_path = str(target_path)
            logger.info(f"[FILE] 文件已复制到项目目录: {target_path}")
        except Exception as e:
            logger.warning(f"[WARN]️ 复制文件失败，使用原路径: {e}")
            final_path = request.source_path
    else:
        final_path = request.source_path
    
    # 预处理（生成缩略图等）
    preprocessor = get_media_preprocessor()
    
    try:
        if media_type == "video":
            cache_info = await preprocessor.process_video(
                final_path,
                generate_frames=request.generate_frames,
                generate_proxy=False,
            )
        else:
            cache_info = await preprocessor.process_image(final_path)
        
        return ImportLocalResponse(
            success=cache_info.status == CacheStatus.READY,
            asset_id=asset_id,
            media_type=media_type,
            local_path=final_path,
            thumbnail_path=cache_info.thumbnail_path,
            thumbnail_url=path_to_serve_url(cache_info.thumbnail_path),
            thumbnail_blur=cache_info.thumbnail_blur,
            frame_sequence_dir=cache_info.frame_sequence_dir,
            frame_count=cache_info.frame_count,
            duration_ms=cache_info.duration_ms,
            width=cache_info.width,
            height=cache_info.height,
            has_audio=cache_info.has_audio,
            error_message=cache_info.error_message,
        )
        
    except Exception as e:
        logger.error(f"❌ 本地文件导入失败: {e}")
        return ImportLocalResponse(
            success=False,
            asset_id=asset_id,
            media_type=media_type,
            local_path=final_path,
            error_message=str(e),
        )


@router.post("/batch-preprocess", summary="批量预处理")
async def batch_preprocess(request: BatchPreprocessRequest):
    """批量预处理多个媒体文件"""
    preprocessor = get_media_preprocessor()
    results = []
    
    for source_path in request.source_paths:
        source = Path(source_path)
        
        if not source.exists():
            results.append({
                "source_path": source_path,
                "success": False,
                "error": "文件不存在",
            })
            continue
        
        # 检测媒体类型
        if request.media_type == "auto":
            media_type = detect_media_type(source_path)
        else:
            media_type = request.media_type
        
        try:
            if media_type == "video":
                cache_info = await preprocessor.process_video(source_path)
            elif media_type == "image":
                cache_info = await preprocessor.process_image(source_path)
            else:
                results.append({
                    "source_path": source_path,
                    "success": False,
                    "error": f"不支持的媒体类型: {media_type}",
                })
                continue
            
            results.append({
                "source_path": source_path,
                "success": cache_info.status == CacheStatus.READY,
                "cache_id": cache_info.id,
                "thumbnail_path": cache_info.thumbnail_path,
                "thumbnail_url": path_to_serve_url(cache_info.thumbnail_path),
            })
            
        except Exception as e:
            results.append({
                "source_path": source_path,
                "success": False,
                "error": str(e),
            })
    
    return {
        "success": True,
        "total": len(request.source_paths),
        "processed": len([r for r in results if r.get("success")]),
        "results": results,
    }


@router.get("/thumbnail", summary="获取缩略图路径")
async def get_thumbnail(source_path: str):
    """获取指定文件的缩略图路径"""
    preprocessor = get_media_preprocessor()
    
    thumbnail_path = preprocessor.get_thumbnail_path(source_path)
    
    if thumbnail_path:
        return {
            "success": True,
            "thumbnail_path": thumbnail_path,
            "thumbnail_url": path_to_serve_url(thumbnail_path),
        }
    else:
        # 缩略图不存在，尝试生成
        media_type = detect_media_type(source_path)
        
        if media_type == "video":
            cache_info = await preprocessor.process_video(source_path)
        elif media_type == "image":
            cache_info = await preprocessor.process_image(source_path)
        else:
            raise HTTPException(400, f"不支持的文件类型")
        
        return {
            "success": cache_info.status == CacheStatus.READY,
            "thumbnail_path": cache_info.thumbnail_path,
            "thumbnail_url": path_to_serve_url(cache_info.thumbnail_path),
        }


@router.post("/cleanup", summary="清理过期缓存")
async def cleanup_cache(older_than_days: int = Body(30)):
    """清理过期的缓存文件"""
    preprocessor = get_media_preprocessor()
    deleted = preprocessor.cleanup_cache(older_than_days)
    
    return {
        "success": True,
        "deleted_count": deleted,
    }


class EnsureThumbnailsRequest(BaseModel):
    """确保缩略图请求"""
    clips: List[dict] = Field(..., description="clips 列表")


@router.post("/ensure-thumbnails", summary="批量确保缩略图存在")
async def ensure_thumbnails(request: EnsureThumbnailsRequest):
    """
    批量确保所有 clips 的缩略图存在
    
    用于草稿加载时的资源预处理：
    - 检查每个 clip 的缩略图是否存在
    - 不存在则自动生成
    - 返回所有 clip 的缩略图路径映射
    
    这是实现"零等待编辑体验"的核心 API。
    """
    try:
        result = await batch_ensure_thumbnails(request.clips)
        
        # 将本地路径转换为前端可用的 URL
        thumbnail_urls = {}
        for clip_id, thumb_path in result["results"].items():
            if thumb_path:
                thumbnail_urls[clip_id] = path_to_serve_url(thumb_path)
            else:
                thumbnail_urls[clip_id] = None
        
        return {
            "success": True,
            "processed": result["processed"],
            "failed": result["failed"],
            "skipped": result["skipped"],
            "thumbnails": thumbnail_urls,
        }
        
    except Exception as e:
        logger.error(f"❌ 批量确保缩略图失败: {e}")
        return {
            "success": False,
            "error": str(e),
            "thumbnails": {},
        }
