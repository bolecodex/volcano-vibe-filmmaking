# -*- coding: utf-8 -*-
"""
视频处理器

基于 MoviePy 实现视频处理功能：
- trim: 时间裁剪
- concat: 视频拼接
- resize: 调整分辨率
- get_info: 获取视频信息

依赖：
    pip install moviepy>=1.0.3
    
系统要求：
    需要安装 FFmpeg
"""

from typing import List, Optional
from pathlib import Path
import time
import logging

# MoviePy 是可选依赖，不可用时使用占位
MOVIEPY_AVAILABLE = False
MOVIEPY_V2 = False
VideoFileClip = None
concatenate_videoclips = None

try:
    # MoviePy 2.x
    from moviepy import VideoFileClip, concatenate_videoclips
    MOVIEPY_V2 = True
    MOVIEPY_AVAILABLE = True
except ImportError:
    try:
        # MoviePy 1.x
        from moviepy.editor import VideoFileClip, concatenate_videoclips
        MOVIEPY_V2 = False
        MOVIEPY_AVAILABLE = True
    except ImportError:
        # MoviePy 不可用
        logging.warning("⚠️ moviepy 未安装，视频处理功能将使用 FFmpeg 替代")

from .base_processor import (
    BaseProcessor,
    ProcessingResult,
    VideoInfo
)
from . import ffmpeg_utils

logger = logging.getLogger(__name__)


def _subclip(video: VideoFileClip, start: float, end: float):
    """兼容 MoviePy 1.x 和 2.x 的 subclip"""
    if MOVIEPY_V2:
        return video.subclipped(start, end)
    else:
        return video.subclip(start, end)


def _resize(video: VideoFileClip, new_size):
    """兼容 MoviePy 1.x 和 2.x 的 resize"""
    if MOVIEPY_V2:
        return video.resized(new_size)
    else:
        return video.resize(new_size)


class VideoProcessor(BaseProcessor):
    """
    视频处理器
    
    提供常用的视频处理功能，所有方法返回 ProcessingResult。
    
    Example:
        processor = VideoProcessor()
        
        # 时间裁剪
        result = processor.trim("input.mp4", start=10.0, end=30.0)
        
        # 视频拼接
        result = processor.concat(["clip1.mp4", "clip2.mp4", "clip3.mp4"])
        
        # 调整分辨率
        result = processor.resize("input.mp4", width=1280, height=720)
    """
    
    # 支持的视频格式
    SUPPORTED_FORMATS = [
        "mp4", "mov", "avi", "mkv", "webm", "flv", "wmv", "m4v"
    ]
    
    # 默认编码参数
    DEFAULT_VIDEO_CODEC = "libx264"
    DEFAULT_AUDIO_CODEC = "aac"
    DEFAULT_PRESET = "medium"
    DEFAULT_BITRATE = "5000k"
    
    def __init__(
        self,
        output_dir: str = "output/processed/videos",
        temp_dir: str = "output/temp"
    ):
        super().__init__(output_dir, temp_dir)
        
        # 检查 FFmpeg
        if not ffmpeg_utils.check_ffmpeg():
            logger.warning(
                "FFmpeg 未安装，部分功能可能无法使用。"
                "请安装: brew install ffmpeg (macOS) 或 apt install ffmpeg (Linux)"
            )
    
    @property
    def supported_formats(self) -> List[str]:
        return self.SUPPORTED_FORMATS
    
    # ========================================================================
    #                           获取信息
    # ========================================================================
    
    def get_info(self, input_path: str) -> ProcessingResult:
        """
        获取视频文件信息
        
        Args:
            input_path: 视频文件路径
            
        Returns:
            ProcessingResult，metadata 中包含 VideoInfo
        """
        # 验证输入
        error = self._validate_input(input_path)
        if error:
            return ProcessingResult.error(error, "INPUT_ERROR")
        
        try:
            # 使用 ffprobe 获取详细信息
            ffprobe_info = ffmpeg_utils.get_video_info(input_path)
            
            if ffprobe_info:
                info = VideoInfo(
                    path=input_path,
                    format=self._get_file_ext(input_path),
                    size_bytes=self._get_file_size(input_path),
                    width=ffprobe_info.get("width"),
                    height=ffprobe_info.get("height"),
                    duration_seconds=ffprobe_info.get("duration"),
                    fps=ffprobe_info.get("fps"),
                    bitrate=ffprobe_info.get("bitrate"),
                    has_audio=ffprobe_info.get("has_audio", False),
                    video_codec=ffprobe_info.get("video_codec"),
                    audio_codec=ffprobe_info.get("audio_codec"),
                    frame_count=ffprobe_info.get("frame_count")
                )
            else:
                # 回退到 MoviePy
                with VideoFileClip(input_path) as video:
                    info = VideoInfo(
                        path=input_path,
                        format=self._get_file_ext(input_path),
                        size_bytes=self._get_file_size(input_path),
                        width=video.w,
                        height=video.h,
                        duration_seconds=video.duration,
                        fps=video.fps,
                        has_audio=video.audio is not None
                    )
            
            return ProcessingResult.ok(
                output_path=input_path,
                metadata=info.model_dump()
            )
        
        except Exception as e:
            return ProcessingResult.error(f"读取视频信息失败: {e}", "READ_ERROR")
    
    # ========================================================================
    #                           时间裁剪
    # ========================================================================
    
    def trim(
        self,
        input_path: str,
        start: float,
        end: float,
        output_format: str = "mp4"
    ) -> ProcessingResult:
        """
        裁剪视频时间片段
        
        Args:
            input_path: 输入视频路径
            start: 开始时间（秒）
            end: 结束时间（秒）
            output_format: 输出格式
            
        Returns:
            ProcessingResult
        """
        # 验证输入
        error = self._validate_input(input_path)
        if error:
            return ProcessingResult.error(error, "INPUT_ERROR")
        
        # 验证时间参数
        if start < 0:
            return ProcessingResult.error("开始时间不能为负数", "INVALID_PARAMS")
        if end <= start:
            return ProcessingResult.error("结束时间必须大于开始时间", "INVALID_PARAMS")
        
        start_time = time.time()
        video = None
        trimmed = None
        
        try:
            video = VideoFileClip(input_path)
            
            # 验证时间范围
            if end > video.duration:
                end = video.duration
                logger.warning(f"结束时间超出视频时长，已调整为 {end:.2f}秒")
            
            # 裁剪
            trimmed = _subclip(video, start, end)
            
            # 生成输出路径
            output_path = self._generate_output_path("trimmed", output_format)
            
            # 写入文件
            trimmed.write_videofile(
                str(output_path),
                codec=self.DEFAULT_VIDEO_CODEC,
                audio_codec=self.DEFAULT_AUDIO_CODEC,
                preset=self.DEFAULT_PRESET,
                logger=None  # 禁用 MoviePy 的进度条
            )
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            return ProcessingResult.ok(
                output_path=str(output_path),
                metadata={
                    "original_duration": video.duration,
                    "trim_start": start,
                    "trim_end": end,
                    "new_duration": end - start,
                    "width": video.w,
                    "height": video.h
                },
                elapsed_ms=round(elapsed_ms, 2)
            )
        
        except Exception as e:
            return ProcessingResult.error(f"视频裁剪失败: {e}", "TRIM_ERROR")
        
        finally:
            # 清理资源
            if trimmed:
                try:
                    trimmed.close()
                except:
                    pass
            if video:
                try:
                    video.close()
                except:
                    pass
    
    # ========================================================================
    #                           视频拼接
    # ========================================================================
    
    def concat(
        self,
        video_paths: List[str],
        output_format: str = "mp4",
        method: str = "compose"
    ) -> ProcessingResult:
        """
        拼接多个视频
        
        Args:
            video_paths: 视频文件路径列表（按顺序拼接）
            output_format: 输出格式
            method: 拼接方法 ("compose" 或 "chain")
                - compose: 适用于不同尺寸的视频
                - chain: 适用于相同尺寸的视频（更快）
            
        Returns:
            ProcessingResult
        """
        # 验证输入
        if not video_paths or len(video_paths) < 2:
            return ProcessingResult.error(
                "至少需要2个视频文件", "INVALID_PARAMS"
            )
        
        for path in video_paths:
            error = self._validate_input(path)
            if error:
                return ProcessingResult.error(error, "INPUT_ERROR")
        
        start_time = time.time()
        clips = []
        final = None
        
        try:
            # 加载所有视频
            for path in video_paths:
                clip = VideoFileClip(path)
                clips.append(clip)
            
            # 记录信息
            clip_info = []
            total_duration = 0
            for i, clip in enumerate(clips):
                clip_info.append({
                    "index": i,
                    "path": video_paths[i],
                    "duration": clip.duration,
                    "size": f"{clip.w}x{clip.h}"
                })
                total_duration += clip.duration
            
            # 拼接
            final = concatenate_videoclips(clips, method=method)
            
            # 生成输出路径
            output_path = self._generate_output_path("concat", output_format)
            
            # 写入文件
            final.write_videofile(
                str(output_path),
                codec=self.DEFAULT_VIDEO_CODEC,
                audio_codec=self.DEFAULT_AUDIO_CODEC,
                preset=self.DEFAULT_PRESET,
                logger=None
            )
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            return ProcessingResult.ok(
                output_path=str(output_path),
                metadata={
                    "clip_count": len(clips),
                    "clips": clip_info,
                    "total_duration": total_duration,
                    "output_duration": final.duration,
                    "width": final.w,
                    "height": final.h
                },
                elapsed_ms=round(elapsed_ms, 2)
            )
        
        except Exception as e:
            return ProcessingResult.error(f"视频拼接失败: {e}", "CONCAT_ERROR")
        
        finally:
            # 清理资源
            if final:
                try:
                    final.close()
                except:
                    pass
            for clip in clips:
                try:
                    clip.close()
                except:
                    pass
    
    # ========================================================================
    #                           调整分辨率
    # ========================================================================
    
    def resize(
        self,
        input_path: str,
        width: Optional[int] = None,
        height: Optional[int] = None,
        output_format: str = "mp4"
    ) -> ProcessingResult:
        """
        调整视频分辨率
        
        Args:
            input_path: 输入视频路径
            width: 目标宽度（None 则按比例计算）
            height: 目标高度（None 则按比例计算）
            output_format: 输出格式
            
        Returns:
            ProcessingResult
            
        Note:
            width 和 height 至少需要指定一个。
            如果只指定一个，另一个会按原始比例自动计算。
        """
        # 验证输入
        error = self._validate_input(input_path)
        if error:
            return ProcessingResult.error(error, "INPUT_ERROR")
        
        if width is None and height is None:
            return ProcessingResult.error(
                "width 和 height 至少需要指定一个", "INVALID_PARAMS"
            )
        
        start_time = time.time()
        video = None
        resized = None
        
        try:
            video = VideoFileClip(input_path)
            original_size = (video.w, video.h)
            
            # 计算目标尺寸
            if width is None:
                # 按高度计算宽度，保持比例
                ratio = height / video.h
                width = int(video.w * ratio)
            elif height is None:
                # 按宽度计算高度，保持比例
                ratio = width / video.w
                height = int(video.h * ratio)
            
            # 确保尺寸是偶数（某些编码器要求）
            width = width if width % 2 == 0 else width + 1
            height = height if height % 2 == 0 else height + 1
            
            # 调整尺寸
            resized = _resize(video, (width, height))
            
            # 生成输出路径
            output_path = self._generate_output_path("resized", output_format)
            
            # 写入文件
            resized.write_videofile(
                str(output_path),
                codec=self.DEFAULT_VIDEO_CODEC,
                audio_codec=self.DEFAULT_AUDIO_CODEC,
                preset=self.DEFAULT_PRESET,
                logger=None
            )
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            return ProcessingResult.ok(
                output_path=str(output_path),
                metadata={
                    "original_size": original_size,
                    "new_size": (width, height),
                    "duration": video.duration
                },
                elapsed_ms=round(elapsed_ms, 2)
            )
        
        except Exception as e:
            return ProcessingResult.error(f"调整分辨率失败: {e}", "RESIZE_ERROR")
        
        finally:
            # 清理资源
            if resized:
                try:
                    resized.close()
                except:
                    pass
            if video:
                try:
                    video.close()
                except:
                    pass
