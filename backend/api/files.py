# -*- coding: utf-8 -*-
"""
📁 文件服务 API

提供基于绝对路径的文件访问服务。
支持直接使用数据库中存储的绝对路径访问图片、视频等文件。

使用方式:
    GET /api/files/serve?path=/absolute/path/to/file.png
    
前端使用:
    const imageUrl = `http://127.0.0.1:8765/api/files/serve?path=${encodeURIComponent(imagePath)}`;
"""

import os
import mimetypes
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, Response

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


@router.get("/files/serve", summary="文件服务", tags=["文件服务"])
async def serve_file(
    path: str = Query(..., description="文件的绝对路径"),
):
    """
    根据绝对路径提供文件访问服务
    
    - **path**: 文件的绝对路径（需要 URL 编码）
    
    安全限制:
    - 只允许访问特定扩展名的文件（图片、视频、音频）
    - 路径必须包含 output/assets/downloads/temp/data 等关键词
    - 不允许目录遍历（..）
    
    示例:
    ```
    GET /api/files/serve?path=/Users/xxx/output/project/assets/image.png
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
    
    # 返回文件
    return FileResponse(
        path=str(file_path),
        media_type=mime_type,
        filename=file_path.name,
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
    
    # 返回空响应，只有状态码
    return Response(status_code=200)
