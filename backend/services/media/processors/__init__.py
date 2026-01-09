# -*- coding: utf-8 -*-
"""
媒体处理器模块

提供图片和视频的本地处理能力：
- ImageProcessor: 图片处理（resize, crop, convert）
- VideoProcessor: 视频处理（trim, concat, resize）

依赖安装：
    pip install Pillow>=10.0.0 moviepy>=1.0.3 ffmpeg-python>=0.2.0

系统要求：
    需要安装 FFmpeg:
    - macOS: brew install ffmpeg
    - Ubuntu: apt install ffmpeg

使用示例：

    from backend.services.media.processors import (
        ImageProcessor,
        VideoProcessor,
        ProcessingResult
    )
    
    # 图片处理
    img_processor = ImageProcessor()
    result = img_processor.resize("input.jpg", 800, 600)
    if result.success:
        print(f"输出: {result.output_path}")
    
    # 视频处理
    video_processor = VideoProcessor()
    result = video_processor.trim("input.mp4", start=10.0, end=30.0)

快捷函数：

    from backend.services.media.processors import (
        get_image_info,
        get_video_info,
        check_ffmpeg
    )
    
    # 获取媒体信息
    info = get_video_info("video.mp4")
    print(info["duration"], info["width"], info["height"])
"""

# 基础模型
from .base_processor import (
    ProcessingResult,
    MediaInfo,
    ImageInfo,
    VideoInfo,
    BaseProcessor,
)

# 处理器
from .image_processor import ImageProcessor
from .video_processor import VideoProcessor

# FFmpeg 工具
from .ffmpeg_utils import (
    check_ffmpeg,
    check_ffprobe,
    get_ffmpeg_version,
    ensure_ffmpeg,
    get_media_info,
    get_video_info as ffmpeg_get_video_info,
    get_image_info as ffmpeg_get_image_info,
    run_ffmpeg,
    run_ffmpeg_simple,
    transcode_video,
    extract_audio,
)


# ============================================================================
#                              快捷函数
# ============================================================================


def get_image_info(input_path: str) -> dict:
    """
    获取图片信息（快捷函数）
    
    Args:
        input_path: 图片文件路径
        
    Returns:
        图片信息字典
    """
    processor = ImageProcessor()
    result = processor.get_info(input_path)
    
    if result.success:
        return result.metadata
    else:
        return {"error": result.error_message}


def get_video_info(input_path: str) -> dict:
    """
    获取视频信息（快捷函数）
    
    Args:
        input_path: 视频文件路径
        
    Returns:
        视频信息字典
    """
    processor = VideoProcessor()
    result = processor.get_info(input_path)
    
    if result.success:
        return result.metadata
    else:
        return {"error": result.error_message}


# ============================================================================
#                              导出列表
# ============================================================================


__all__ = [
    # 基础模型
    "ProcessingResult",
    "MediaInfo",
    "ImageInfo",
    "VideoInfo",
    "BaseProcessor",
    
    # 处理器
    "ImageProcessor",
    "VideoProcessor",
    
    # FFmpeg 工具
    "check_ffmpeg",
    "check_ffprobe",
    "get_ffmpeg_version",
    "ensure_ffmpeg",
    "get_media_info",
    "run_ffmpeg",
    "run_ffmpeg_simple",
    "transcode_video",
    "extract_audio",
    
    # 快捷函数
    "get_image_info",
    "get_video_info",
]
