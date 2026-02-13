# -*- coding: utf-8 -*-
"""
FFmpeg 工具封装

提供 FFmpeg 命令的 Python 封装，用于：
- 检测 FFmpeg 是否安装
- 使用 ffprobe 获取媒体信息
- 执行 FFmpeg 命令

系统要求：
    brew install ffmpeg  (macOS)
    apt install ffmpeg   (Ubuntu/Debian)
"""

import subprocess
import json
import os
import shutil
from typing import Optional, Dict, Any, List
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


# ============================================================================
#                              FFmpeg 路径解析
# ============================================================================


def get_ffmpeg_bin(name: str = "ffmpeg") -> Optional[str]:
    """
    获取 FFmpeg/ffprobe 可执行文件的完整路径。
    
    查找优先级:
    1. FFMPEG_DIR 环境变量指定的目录
    2. 系统 PATH (shutil.which)
    
    Args:
        name: 可执行文件名，如 "ffmpeg" 或 "ffprobe"
    
    Returns:
        可执行文件完整路径，未找到返回 None
    """
    # 1. 优先从 FFMPEG_DIR 环境变量查找（打包环境）
    ffmpeg_dir = os.environ.get("FFMPEG_DIR")
    if ffmpeg_dir:
        candidate = os.path.join(ffmpeg_dir, name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    
    # 2. 从系统 PATH 查找
    return shutil.which(name)


# ============================================================================
#                              FFmpeg 检测
# ============================================================================


def check_ffmpeg() -> bool:
    """
    检查 FFmpeg 是否可用
    
    Returns:
        bool: FFmpeg 是否可用
    """
    return get_ffmpeg_bin("ffmpeg") is not None


def check_ffprobe() -> bool:
    """
    检查 ffprobe 是否可用
    
    Returns:
        bool: ffprobe 是否可用
    """
    return get_ffmpeg_bin("ffprobe") is not None


def get_ffmpeg_version() -> Optional[str]:
    """
    获取 FFmpeg 版本号
    
    Returns:
        版本号字符串，如果未安装返回 None
    """
    ffmpeg_bin = get_ffmpeg_bin("ffmpeg")
    if not ffmpeg_bin:
        return None
    
    try:
        result = subprocess.run(
            [ffmpeg_bin, "-version"],
            capture_output=True,
            text=True,
            timeout=10
        )
        # 解析第一行获取版本
        first_line = result.stdout.split("\n")[0]
        # 格式: "ffmpeg version X.X.X ..."
        parts = first_line.split()
        if len(parts) >= 3:
            return parts[2]
        return first_line
    except Exception as e:
        logger.warning(f"获取 FFmpeg 版本失败: {e}")
        return None


def ensure_ffmpeg() -> None:
    """
    确保 FFmpeg 已安装，否则抛出异常
    
    Raises:
        RuntimeError: FFmpeg 未安装
    """
    if not check_ffmpeg():
        raise RuntimeError(
            "FFmpeg 未安装。请安装后重试:\n"
            "  macOS: brew install ffmpeg\n"
            "  Ubuntu: apt install ffmpeg\n"
            "  Windows: 从 https://ffmpeg.org 下载"
        )


# ============================================================================
#                              媒体信息获取
# ============================================================================


def get_media_info(input_path: str) -> Optional[Dict[str, Any]]:
    """
    使用 ffprobe 获取媒体文件信息
    
    Args:
        input_path: 媒体文件路径
        
    Returns:
        包含媒体信息的字典，失败返回 None
        
    Example:
        info = get_media_info("video.mp4")
        print(info["format"]["duration"])  # 时长
        print(info["streams"][0]["width"])  # 宽度
    """
    ffprobe_bin = get_ffmpeg_bin("ffprobe")
    if not ffprobe_bin:
        logger.error("ffprobe 未安装")
        return None
    
    if not Path(input_path).exists():
        logger.error(f"文件不存在: {input_path}")
        return None
    
    try:
        cmd = [
            ffprobe_bin,
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            input_path
        ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode != 0:
            logger.error(f"ffprobe 执行失败: {result.stderr}")
            return None
        
        return json.loads(result.stdout)
    
    except subprocess.TimeoutExpired:
        logger.error("ffprobe 执行超时")
        return None
    except json.JSONDecodeError as e:
        logger.error(f"解析 ffprobe 输出失败: {e}")
        return None
    except Exception as e:
        logger.error(f"获取媒体信息失败: {e}")
        return None


def get_video_info(input_path: str) -> Optional[Dict[str, Any]]:
    """
    获取视频文件的关键信息
    
    Args:
        input_path: 视频文件路径
        
    Returns:
        视频信息字典，包含:
        - duration: 时长(秒)
        - width: 宽度
        - height: 高度
        - fps: 帧率
        - bitrate: 比特率
        - video_codec: 视频编码
        - audio_codec: 音频编码
        - has_audio: 是否有音频
    """
    raw_info = get_media_info(input_path)
    if not raw_info:
        return None
    
    result = {
        "duration": None,
        "width": None,
        "height": None,
        "fps": None,
        "bitrate": None,
        "video_codec": None,
        "audio_codec": None,
        "has_audio": False,
        "frame_count": None,
    }
    
    # 解析 format 信息
    format_info = raw_info.get("format", {})
    if "duration" in format_info:
        result["duration"] = float(format_info["duration"])
    if "bit_rate" in format_info:
        result["bitrate"] = int(format_info["bit_rate"])
    
    # 解析 streams 信息
    streams = raw_info.get("streams", [])
    for stream in streams:
        codec_type = stream.get("codec_type")
        
        if codec_type == "video":
            result["width"] = stream.get("width")
            result["height"] = stream.get("height")
            result["video_codec"] = stream.get("codec_name")
            
            # 解析帧率 (格式: "30/1" 或 "29.97")
            fps_str = stream.get("r_frame_rate", "")
            if "/" in fps_str:
                num, den = fps_str.split("/")
                if int(den) != 0:
                    result["fps"] = round(int(num) / int(den), 2)
            elif fps_str:
                try:
                    result["fps"] = float(fps_str)
                except ValueError:
                    pass
            
            # 帧数
            if "nb_frames" in stream:
                result["frame_count"] = int(stream["nb_frames"])
        
        elif codec_type == "audio":
            result["has_audio"] = True
            result["audio_codec"] = stream.get("codec_name")
    
    return result


def get_image_info(input_path: str) -> Optional[Dict[str, Any]]:
    """
    获取图片文件的关键信息
    
    Args:
        input_path: 图片文件路径
        
    Returns:
        图片信息字典，包含:
        - width: 宽度
        - height: 高度
        - format: 格式
    """
    raw_info = get_media_info(input_path)
    if not raw_info:
        return None
    
    result = {
        "width": None,
        "height": None,
        "format": None,
    }
    
    # 解析 format 信息
    format_info = raw_info.get("format", {})
    result["format"] = format_info.get("format_name")
    
    # 解析 streams 信息
    streams = raw_info.get("streams", [])
    for stream in streams:
        if stream.get("codec_type") == "video":
            result["width"] = stream.get("width")
            result["height"] = stream.get("height")
            break
    
    return result


# ============================================================================
#                              FFmpeg 命令执行
# ============================================================================


def run_ffmpeg(
    args: List[str],
    timeout: int = 600,
    capture_output: bool = True
) -> subprocess.CompletedProcess:
    """
    执行 FFmpeg 命令
    
    Args:
        args: FFmpeg 参数列表 (不含 'ffmpeg' 本身)
        timeout: 超时时间(秒)
        capture_output: 是否捕获输出
        
    Returns:
        subprocess.CompletedProcess 对象
        
    Raises:
        RuntimeError: FFmpeg 未安装或执行失败
        
    Example:
        # 转换格式
        run_ffmpeg(["-i", "input.mp4", "-c:v", "libx264", "output.mp4"])
    """
    ensure_ffmpeg()
    
    ffmpeg_bin = get_ffmpeg_bin("ffmpeg")
    cmd = [ffmpeg_bin, "-y"] + args  # -y 覆盖已存在文件
    
    logger.debug(f"执行 FFmpeg: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=capture_output,
            text=True,
            timeout=timeout
        )
        
        if result.returncode != 0:
            error_msg = result.stderr if result.stderr else "未知错误"
            raise RuntimeError(f"FFmpeg 执行失败: {error_msg}")
        
        return result
    
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"FFmpeg 执行超时 ({timeout}秒)")


def run_ffmpeg_simple(
    input_path: str,
    output_path: str,
    extra_args: Optional[List[str]] = None,
    timeout: int = 600
) -> bool:
    """
    简化的 FFmpeg 执行（输入 -> 输出）
    
    Args:
        input_path: 输入文件路径
        output_path: 输出文件路径
        extra_args: 额外参数
        timeout: 超时时间(秒)
        
    Returns:
        是否成功
    """
    args = ["-i", input_path]
    
    if extra_args:
        args.extend(extra_args)
    
    args.append(output_path)
    
    try:
        run_ffmpeg(args, timeout=timeout)
        return True
    except Exception as e:
        logger.error(f"FFmpeg 执行失败: {e}")
        return False


# ============================================================================
#                              常用 FFmpeg 操作
# ============================================================================


def transcode_video(
    input_path: str,
    output_path: str,
    video_codec: str = "libx264",
    audio_codec: str = "aac",
    crf: int = 23,
    preset: str = "medium"
) -> bool:
    """
    视频转码
    
    Args:
        input_path: 输入文件
        output_path: 输出文件
        video_codec: 视频编码器
        audio_codec: 音频编码器
        crf: 质量参数 (越小质量越高，默认23)
        preset: 编码速度预设
        
    Returns:
        是否成功
    """
    extra_args = [
        "-c:v", video_codec,
        "-crf", str(crf),
        "-preset", preset,
        "-c:a", audio_codec,
    ]
    
    return run_ffmpeg_simple(input_path, output_path, extra_args)


def extract_audio(
    input_path: str,
    output_path: str,
    audio_codec: str = "aac"
) -> bool:
    """
    提取音频
    
    Args:
        input_path: 视频文件
        output_path: 音频输出文件
        audio_codec: 音频编码器
        
    Returns:
        是否成功
    """
    extra_args = [
        "-vn",  # 不要视频
        "-c:a", audio_codec,
    ]
    
    return run_ffmpeg_simple(input_path, output_path, extra_args)
