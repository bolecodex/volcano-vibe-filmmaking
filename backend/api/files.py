# -*- coding: utf-8 -*-
"""
[FILE] 文件服务 API（支持 Range 请求）

提供基于绝对路径的文件访问服务。
支持直接使用数据库中存储的绝对路径访问图片、视频等文件。

核心特性：
- 支持 Range 请求（HTTP 206 Partial Content）
- 支持 CORS
- 视频流式传输优化

使用方式:
    GET /api/files/serve?path=/absolute/path/to/file.png
    
前端使用:
    const imageUrl = `http://127.0.0.1:8765/api/files/serve?path=${encodeURIComponent(imagePath)}`;
"""

import os
import mimetypes
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response, StreamingResponse

router = APIRouter()

# 允许访问的文件扩展名（安全白名单）
ALLOWED_EXTENSIONS = {
    # 图片
    '.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.svg', '.ico',
    # 视频
    '.mp4', '.webm', '.mov', '.avi', '.mkv',
    # 音频
    '.mp3', '.wav', '.ogg', '.m4a', '.aac',
    # 其他媒体
    '.pdf',
}

# 允许访问的目录关键词（安全检查）
# 路径中必须包含这些关键词之一
ALLOWED_PATH_KEYWORDS = {'output', 'assets', 'downloads', 'temp', 'data', 'drafts', 'tts_agent'}

# 流式传输的块大小
CHUNK_SIZE = 1024 * 1024  # 1MB


def is_safe_path(file_path: str) -> bool:
    """
    检查路径是否安全
    
    安全条件:
    1. 文件扩展名在白名单中
    2. 路径不包含目录遍历（..）
    3. 路径包含允许的关键词之一
    
    Args:
        file_path: 要检查的文件路径
        
    Returns:
        是否安全
    """
    # 规范化路径
    normalized = os.path.normpath(file_path)
    
    # 检查目录遍历
    if '..' in normalized:
        return False
    
    # 检查扩展名
    ext = Path(normalized).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return False
    
    # 检查路径关键词（至少包含一个）
    path_lower = normalized.lower()
    if not any(keyword in path_lower for keyword in ALLOWED_PATH_KEYWORDS):
        return False
    
    return True


def parse_range_header(range_header: str, file_size: int) -> tuple[int, int]:
    """
    解析 Range 请求头
    
    Args:
        range_header: Range 头内容，如 "bytes=0-1023"
        file_size: 文件总大小
        
    Returns:
        (start, end) 字节范围
    """
    try:
        # 格式: bytes=start-end
        range_spec = range_header.replace("bytes=", "").strip()
        
        if range_spec.startswith("-"):
            # 格式: -500 (最后500字节)
            suffix_length = int(range_spec[1:])
            start = max(0, file_size - suffix_length)
            end = file_size - 1
        elif range_spec.endswith("-"):
            # 格式: 500- (从500到结尾)
            start = int(range_spec[:-1])
            end = file_size - 1
        else:
            # 格式: 500-1000
            parts = range_spec.split("-")
            start = int(parts[0])
            end = int(parts[1]) if len(parts) > 1 and parts[1] else file_size - 1
        
        # 边界检查
        start = max(0, min(start, file_size - 1))
        end = max(start, min(end, file_size - 1))
        
        return start, end
    except (ValueError, IndexError):
        return 0, file_size - 1


def file_iterator(file_path: str, start: int, end: int, chunk_size: int = CHUNK_SIZE):
    """
    文件块迭代器，用于流式传输
    
    Args:
        file_path: 文件路径
        start: 起始字节
        end: 结束字节
        chunk_size: 每次读取的块大小
    """
    with open(file_path, "rb") as f:
        f.seek(start)
        remaining = end - start + 1
        
        while remaining > 0:
            read_size = min(chunk_size, remaining)
            data = f.read(read_size)
            if not data:
                break
            remaining -= len(data)
            yield data


@router.get("/files/serve", summary="文件服务（支持Range）", tags=["文件服务"])
async def serve_file(
    request: Request,
    path: str = Query(..., description="文件的绝对路径"),
):
    """
    根据绝对路径提供文件访问服务，支持 Range 请求
    
    - **path**: 文件的绝对路径（需要 URL 编码）
    
    特性:
    - 支持 Range 请求（HTTP 206 Partial Content）
    - 支持视频流式播放
    - 支持 seek 操作
    
    安全限制:
    - 只允许访问特定扩展名的文件（图片、视频、音频）
    - 路径必须包含 output/assets/downloads/temp/data 等关键词
    - 不允许目录遍历（..）
    
    示例:
    ```
    GET /api/files/serve?path=/Users/xxx/output/project/assets/video.mp4
    ```
    """
    # 安全检查
    if not is_safe_path(path):
        raise HTTPException(
            status_code=403, 
            detail="访问被拒绝：路径不在允许范围内"
        )
    
    # 检查文件是否存在
    file_path = Path(path)
    if not file_path.exists():
        raise HTTPException(
            status_code=404, 
            detail=f"文件不存在: {path}"
        )
    
    if not file_path.is_file():
        raise HTTPException(
            status_code=400, 
            detail="路径不是文件"
        )
    
    # 获取文件信息
    file_size = file_path.stat().st_size
    
    # 获取 MIME 类型
    mime_type, _ = mimetypes.guess_type(str(file_path))
    if mime_type is None:
        mime_type = 'application/octet-stream'
    
    # 公共响应头
    headers = {
        "Accept-Ranges": "bytes",
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Expose-Headers": "Content-Length, Content-Range, Accept-Ranges",
        "Cache-Control": "public, max-age=3600",
    }
    
    # 检查是否有 Range 请求
    range_header = request.headers.get("range")
    
    if range_header:
        # Range 请求 - 返回部分内容
        start, end = parse_range_header(range_header, file_size)
        content_length = end - start + 1
        
        headers["Content-Range"] = f"bytes {start}-{end}/{file_size}"
        headers["Content-Length"] = str(content_length)
        
        return StreamingResponse(
            file_iterator(str(file_path), start, end),
            status_code=206,  # Partial Content
            media_type=mime_type,
            headers=headers,
        )
    else:
        # 普通请求 - 返回完整文件
        # 对于小文件或图片，直接返回
        if file_size < 10 * 1024 * 1024 or not mime_type.startswith("video"):  # 小于10MB或非视频
            headers["Content-Length"] = str(file_size)
            return FileResponse(
                path=str(file_path),
                media_type=mime_type,
                filename=file_path.name,
                headers=headers,
            )
        else:
            # 大视频文件，使用流式传输
            headers["Content-Length"] = str(file_size)
            return StreamingResponse(
                file_iterator(str(file_path), 0, file_size - 1),
                media_type=mime_type,
                headers=headers,
            )


@router.get("/files/download", summary="文件下载", tags=["文件服务"])
async def download_file(
    path: str = Query(..., description="文件的绝对路径"),
    filename: Optional[str] = Query(None, description="自定义下载文件名"),
):
    """
    下载文件，支持自定义文件名
    
    - **path**: 文件的绝对路径（需要 URL 编码）
    - **filename**: 可选的自定义下载文件名
    
    与 /files/serve 不同，此端点强制浏览器下载而不是预览。
    
    示例:
    ```
    GET /api/files/download?path=/path/to/audio.mp3&filename=my_audio_20260116.mp3
    ```
    """
    # 安全检查
    if not is_safe_path(path):
        raise HTTPException(
            status_code=403, 
            detail="访问被拒绝：路径不在允许范围内"
        )
    
    # 检查文件是否存在
    file_path = Path(path)
    if not file_path.exists():
        raise HTTPException(
            status_code=404, 
            detail=f"文件不存在: {path}"
        )
    
    if not file_path.is_file():
        raise HTTPException(
            status_code=400, 
            detail="路径不是文件"
        )
    
    # 获取 MIME 类型
    mime_type, _ = mimetypes.guess_type(str(file_path))
    if mime_type is None:
        mime_type = 'application/octet-stream'
    
    # 使用自定义文件名或原文件名
    download_filename = filename if filename else file_path.name
    
    # 返回文件，设置 Content-Disposition 为 attachment 强制下载
    return FileResponse(
        path=str(file_path),
        media_type=mime_type,
        filename=download_filename,
        headers={
            "Content-Disposition": f'attachment; filename="{download_filename}"',
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Expose-Headers": "Content-Disposition",
        }
    )


@router.head("/files/serve", summary="检查文件是否存在", tags=["文件服务"])
async def check_file_exists(
    path: str = Query(..., description="文件的绝对路径"),
):
    """
    检查文件是否存在（HEAD 请求，不返回文件内容）
    
    返回:
    - 200: 文件存在
    - 404: 文件不存在
    - 403: 路径不允许访问
    """
    # 安全检查
    if not is_safe_path(path):
        raise HTTPException(status_code=403, detail="访问被拒绝")
    
    # 检查文件是否存在
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    
    # 获取文件大小
    file_size = file_path.stat().st_size
    
    # 返回响应头
    return Response(
        status_code=200,
        headers={
            "Accept-Ranges": "bytes",
            "Content-Length": str(file_size),
            "Access-Control-Allow-Origin": "*",
        }
    )


@router.options("/files/serve", summary="CORS 预检", tags=["文件服务"])
async def options_serve():
    """
    处理 CORS 预检请求
    """
    return Response(
        status_code=200,
        headers={
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
            "Access-Control-Allow-Headers": "Range, Content-Type",
            "Access-Control-Expose-Headers": "Content-Length, Content-Range, Accept-Ranges",
            "Access-Control-Max-Age": "86400",
        }
    )
