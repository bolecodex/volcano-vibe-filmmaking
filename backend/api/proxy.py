# -*- coding: utf-8 -*-
"""
代理视频 API

提供视频代理文件的生成和管理接口：
- POST /proxy/generate - 生成代理文件
- POST /proxy/batch - 批量生成代理
- GET /proxy/status - 获取代理状态
"""

from typing import List, Optional
from pathlib import Path
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from backend.services.proxy_video_service import get_proxy_service, ProxyVideoInfo

router = APIRouter()


# ============================================================================
#                              请求/响应模型
# ============================================================================

class ProxyGenerateRequest(BaseModel):
    """生成代理请求"""
    source_path: str
    force: bool = False


class ProxyBatchRequest(BaseModel):
    """批量生成请求"""
    source_paths: List[str]


class ProxyStatusResponse(BaseModel):
    """代理状态响应"""
    source_path: str
    proxy_path: str
    status: str
    progress: float = 0.0
    error_message: Optional[str] = None
    source_duration: Optional[float] = None
    source_size: Optional[int] = None
    proxy_size: Optional[int] = None


class ApiResponse(BaseModel):
    """通用响应"""
    success: bool
    data: Optional[dict] = None
    error: Optional[str] = None


# ============================================================================
#                              API 路由
# ============================================================================

@router.post("/generate")
async def generate_proxy(request: ProxyGenerateRequest) -> ApiResponse:
    """
    生成视频代理文件
    
    Args:
        request: 包含 source_path 和可选的 force 参数
        
    Returns:
        代理文件信息
    """
    try:
        # 验证源文件存在
        if not Path(request.source_path).exists():
            return ApiResponse(
                success=False,
                error=f"源文件不存在: {request.source_path}"
            )
        
        # 获取服务
        service = get_proxy_service()
        
        # 生成代理
        info = await service.get_or_create_proxy(
            request.source_path,
            force=request.force
        )
        
        return ApiResponse(
            success=True,
            data=info.to_dict()
        )
        
    except Exception as e:
        return ApiResponse(
            success=False,
            error=str(e)
        )


@router.post("/batch")
async def generate_batch(request: ProxyBatchRequest) -> ApiResponse:
    """
    批量生成视频代理文件
    
    Args:
        request: 包含 source_paths 列表
        
    Returns:
        各文件的代理信息字典
    """
    try:
        # 过滤不存在的文件
        valid_paths = [p for p in request.source_paths if Path(p).exists()]
        
        if not valid_paths:
            return ApiResponse(
                success=False,
                error="没有有效的源文件"
            )
        
        # 获取服务
        service = get_proxy_service()
        
        # 批量生成
        results = await service.generate_proxies_batch(valid_paths)
        
        # 转换为可序列化格式
        data = {
            path: info.to_dict()
            for path, info in results.items()
        }
        
        return ApiResponse(
            success=True,
            data=data
        )
        
    except Exception as e:
        return ApiResponse(
            success=False,
            error=str(e)
        )


@router.get("/status")
async def get_proxy_status(path: str) -> ApiResponse:
    """
    获取代理文件状态
    
    Args:
        path: 源文件路径（查询参数）
        
    Returns:
        代理状态信息
    """
    try:
        # 获取服务
        service = get_proxy_service()
        
        # 获取状态
        info = await service.get_proxy_status(path)
        
        return ApiResponse(
            success=True,
            data=info.to_dict()
        )
        
    except Exception as e:
        return ApiResponse(
            success=False,
            error=str(e)
        )


@router.post("/clear-cache")
async def clear_cache(max_age_days: int = 7) -> ApiResponse:
    """
    清理过期的代理缓存
    
    Args:
        max_age_days: 最大保留天数
        
    Returns:
        删除的文件数量
    """
    try:
        service = get_proxy_service()
        deleted = service.clear_cache(max_age_days)
        
        return ApiResponse(
            success=True,
            data={"deleted_count": deleted}
        )
        
    except Exception as e:
        return ApiResponse(
            success=False,
            error=str(e)
        )


@router.get("/video")
async def get_proxy_video(path: str, request: Request = None):
    """
    获取代理视频文件（支持 Range 请求流式播放）
    
    如果代理不存在，返回原始视频
    
    Args:
        path: 源文件路径（查询参数）
    """
    from fastapi.responses import FileResponse, StreamingResponse
    from ..api.files import file_iterator, parse_range_header
    from fastapi import Request as FastAPIRequest
    import mimetypes
    
    try:
        service = get_proxy_service()
        info = await service.get_proxy_status(path)
        
        # 确定要返回的文件路径
        if info.status == "ready" and info.proxy_path and Path(info.proxy_path).exists():
            file_path = Path(info.proxy_path)
            is_proxy = True
        elif Path(path).exists():
            file_path = Path(path)
            is_proxy = False
        else:
            raise HTTPException(status_code=404, detail="文件不存在")
        
        file_size = file_path.stat().st_size
        mime_type = "video/mp4"
        
        # 公共响应头
        headers = {
            "Accept-Ranges": "bytes",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Expose-Headers": "Content-Length, Content-Range, Accept-Ranges, X-Proxy-Status",
            "Cache-Control": "public, max-age=3600",
            "X-Proxy-Status": "ready" if is_proxy else "pending",
        }
        
        # 支持 Range 请求
        range_header = request.headers.get("range") if request else None
        
        if range_header:
            start, end = parse_range_header(range_header, file_size)
            content_length = end - start + 1
            
            headers["Content-Range"] = f"bytes {start}-{end}/{file_size}"
            headers["Content-Length"] = str(content_length)
            
            return StreamingResponse(
                file_iterator(str(file_path), start, end),
                status_code=206,
                media_type=mime_type,
                headers=headers,
            )
        
        headers["Content-Length"] = str(file_size)
        return FileResponse(
            path=str(file_path),
            media_type=mime_type,
            headers=headers,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/cache-size")
async def get_cache_size() -> ApiResponse:
    """
    获取缓存目录大小
    
    Returns:
        缓存大小（字节）
    """
    try:
        service = get_proxy_service()
        size = service.get_cache_size()
        
        return ApiResponse(
            success=True,
            data={
                "size_bytes": size,
                "size_mb": round(size / 1024 / 1024, 2)
            }
        )
        
    except Exception as e:
        return ApiResponse(
            success=False,
            error=str(e)
        )
