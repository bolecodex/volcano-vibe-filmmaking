# -*- coding: utf-8 -*-
"""
视频导出服务

将编辑器时间轴上的片段（图片/视频）拼接为一个完整的 MP4 文件。
使用 FFmpeg 命令行实现，支持：
- 图片转视频（静态图转指定时长视频）
- 视频标准化（统一分辨率、帧率）
- 多片段拼接（concat demuxer）
- 音频保留（视频自带音频时保留）
- 后台异步执行 + SSE 进度通知
"""

import os
import uuid
import time
import shutil
import subprocess
import threading
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum
from urllib.parse import unquote, urlparse, parse_qs

from backend.services.path_service import path_service
from backend.services.notification_service import broadcast_sync

logger = logging.getLogger(__name__)


# ============================================================================
#                              数据模型
# ============================================================================


class ExportStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class ExportClip:
    """导出片段"""
    source_path: str          # 本地文件路径
    asset_type: str           # "image" 或 "video"
    duration_seconds: float   # 时长（秒）


@dataclass
class ExportTask:
    """导出任务"""
    task_id: str
    project_id: str
    status: ExportStatus = ExportStatus.PENDING
    progress: int = 0          # 0-100
    output_path: Optional[str] = None
    error_message: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    finished_at: Optional[float] = None


# ============================================================================
#                              FFmpeg 工具
# ============================================================================


def _get_ffmpeg_bin() -> Optional[str]:
    """获取 FFmpeg 可执行文件路径"""
    # 优先从 FFMPEG_DIR 环境变量查找（打包环境）
    ffmpeg_dir = os.environ.get("FFMPEG_DIR")
    if ffmpeg_dir:
        candidate = os.path.join(ffmpeg_dir, "ffmpeg")
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    # 从系统 PATH 查找
    result = shutil.which("ffmpeg")
    return result


def _check_ffmpeg() -> bool:
    """检查 FFmpeg 是否可用"""
    return _get_ffmpeg_bin() is not None


def _run_ffmpeg(args: List[str], desc: str = "") -> bool:
    """
    执行 FFmpeg 命令
    
    Returns:
        是否成功
    """
    ffmpeg_bin = _get_ffmpeg_bin() or "ffmpeg"
    cmd = [ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error"] + args
    logger.info(f"[导出] FFmpeg {desc}: {' '.join(cmd[:10])}...")
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,  # 5 分钟超时
        )
        if result.returncode != 0:
            logger.error(f"[导出] FFmpeg 失败 ({desc}): {result.stderr[:500]}")
            return False
        return True
    except subprocess.TimeoutExpired:
        logger.error(f"[导出] FFmpeg 超时 ({desc})")
        return False
    except Exception as e:
        logger.error(f"[导出] FFmpeg 异常 ({desc}): {e}")
        return False


def _image_to_video(
    image_path: str,
    output_path: str,
    duration: float,
    width: int,
    height: int,
    fps: int,
) -> bool:
    """将静态图片转为指定时长的视频"""
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black"
    )
    args = [
        "-loop", "1",
        "-i", image_path,
        "-c:v", "libx264",
        "-t", str(duration),
        "-pix_fmt", "yuv420p",
        "-r", str(fps),
        "-vf", vf,
        "-an",  # 图片无音频
        output_path,
    ]
    return _run_ffmpeg(args, f"图片转视频 {Path(image_path).name}")


def _normalize_video(
    video_path: str,
    output_path: str,
    duration: float,
    width: int,
    height: int,
    fps: int,
) -> bool:
    """标准化视频（统一分辨率、帧率），保留音频"""
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black"
    )
    args = [
        "-i", video_path,
        "-t", str(duration),
        "-vf", vf,
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-r", str(fps),
        "-c:a", "aac",
        "-b:a", "128k",
        "-ar", "44100",
        "-ac", "2",
        "-preset", "fast",
        output_path,
    ]
    return _run_ffmpeg(args, f"标准化视频 {Path(video_path).name}")


def _concat_videos(file_list_path: str, output_path: str) -> bool:
    """使用 concat demuxer 拼接视频"""
    args = [
        "-f", "concat",
        "-safe", "0",
        "-i", file_list_path,
        "-c", "copy",
        output_path,
    ]
    return _run_ffmpeg(args, "拼接视频")


# ============================================================================
#                           路径解析工具
# ============================================================================


def _resolve_source_path(source_url: str) -> Optional[str]:
    """
    将前端 sourceUrl 解析为本地文件路径
    
    支持格式：
    - 绝对路径: /Users/.../output/...
    - file:// 协议: file:///Users/.../output/...
    - HTTP API: http://127.0.0.1:8765/api/files/serve?path=/Users/.../file.mp4
    - blob: URL（不支持，返回 None）
    """
    if not source_url:
        return None
    
    # 已经是绝对路径
    if os.path.isabs(source_url) and os.path.exists(source_url):
        return source_url
    
    # file:// 协议
    if source_url.startswith("file://"):
        file_path = unquote(urlparse(source_url).path)
        if os.path.exists(file_path):
            return file_path
        return None
    
    # HTTP API URL -> 提取 path 参数
    if "/api/files/serve" in source_url:
        parsed = urlparse(source_url)
        params = parse_qs(parsed.query)
        if "path" in params:
            file_path = unquote(params["path"][0])
            if os.path.exists(file_path):
                return file_path
        return None
    
    # blob: URL 不支持
    if source_url.startswith("blob:"):
        return None
    
    # 尝试当作路径
    if os.path.exists(source_url):
        return source_url
    
    return None


# ============================================================================
#                           导出服务
# ============================================================================


class VideoExportService:
    """视频导出服务"""
    
    def __init__(self):
        self._tasks: Dict[str, ExportTask] = {}
        self._lock = threading.Lock()
    
    def create_task(
        self,
        project_id: str,
        clips: List[Dict[str, Any]],
        resolution: str = "1920x1080",
        fps: int = 30,
    ) -> ExportTask:
        """
        创建导出任务并在后台执行
        
        Args:
            project_id: 项目 ID
            clips: 片段列表 [{"source_path": ..., "asset_type": ..., "duration_seconds": ...}]
            resolution: 分辨率，如 "1920x1080"
            fps: 帧率
            
        Returns:
            ExportTask
        """
        if not _check_ffmpeg():
            task = ExportTask(
                task_id=uuid.uuid4().hex[:12],
                project_id=project_id,
                status=ExportStatus.FAILED,
                error_message="FFmpeg 未安装，无法导出视频",
            )
            return task
        
        task_id = uuid.uuid4().hex[:12]
        task = ExportTask(
            task_id=task_id,
            project_id=project_id,
            status=ExportStatus.PENDING,
        )
        
        with self._lock:
            self._tasks[task_id] = task
        
        # 解析分辨率
        try:
            w, h = resolution.split("x")
            width, height = int(w), int(h)
        except (ValueError, AttributeError):
            width, height = 1920, 1080
        
        # 解析片段
        export_clips = []
        for clip_data in clips:
            source_path = clip_data.get("source_path", "")
            resolved = _resolve_source_path(source_path)
            if not resolved:
                logger.warning(f"[导出] 无法解析路径: {source_path}")
                continue
            
            export_clips.append(ExportClip(
                source_path=resolved,
                asset_type=clip_data.get("asset_type", "video"),
                duration_seconds=float(clip_data.get("duration_seconds", 5.0)),
            ))
        
        if not export_clips:
            task.status = ExportStatus.FAILED
            task.error_message = "没有可导出的有效片段"
            return task
        
        # 在后台线程中执行
        thread = threading.Thread(
            target=self._execute_export,
            args=(task_id, project_id, export_clips, width, height, fps),
            daemon=True,
        )
        thread.start()
        
        logger.info(f"[导出] 任务已创建: {task_id}, {len(export_clips)} 个片段, {resolution}@{fps}fps")
        return task
    
    def get_task(self, task_id: str) -> Optional[ExportTask]:
        """获取任务状态"""
        with self._lock:
            return self._tasks.get(task_id)
    
    def _update_progress(self, task_id: str, progress: int, project_id: str):
        """更新任务进度并广播"""
        with self._lock:
            task = self._tasks.get(task_id)
            if task:
                task.progress = progress
                task.status = ExportStatus.PROCESSING
        
        broadcast_sync(
            "export:progress",
            {"task_id": task_id, "progress": progress},
            project_id=project_id,
        )
    
    def _execute_export(
        self,
        task_id: str,
        project_id: str,
        clips: List[ExportClip],
        width: int,
        height: int,
        fps: int,
    ):
        """在后台线程中执行导出"""
        start_time = time.time()
        temp_dir = None
        
        try:
            # 准备输出目录
            export_dir = path_service.get_project_output_dir(project_id) / "exports"
            export_dir.mkdir(parents=True, exist_ok=True)
            
            # 临时目录
            temp_dir = export_dir / f"_temp_{task_id}"
            temp_dir.mkdir(parents=True, exist_ok=True)
            
            self._update_progress(task_id, 5, project_id)
            
            total_clips = len(clips)
            normalized_paths = []
            
            # === 阶段 1：标准化每个片段 (5% ~ 80%) ===
            for i, clip in enumerate(clips):
                clip_output = str(temp_dir / f"clip_{i:04d}.mp4")
                
                if clip.asset_type == "image":
                    success = _image_to_video(
                        clip.source_path, clip_output,
                        clip.duration_seconds, width, height, fps,
                    )
                else:
                    success = _normalize_video(
                        clip.source_path, clip_output,
                        clip.duration_seconds, width, height, fps,
                    )
                
                if not success:
                    raise RuntimeError(f"片段 {i + 1} 处理失败: {clip.source_path}")
                
                normalized_paths.append(clip_output)
                
                # 更新进度: 5% + (i+1)/total * 75%
                progress = 5 + int((i + 1) / total_clips * 75)
                self._update_progress(task_id, progress, project_id)
            
            # === 阶段 2：拼接 (80% ~ 95%) ===
            self._update_progress(task_id, 82, project_id)
            
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            output_filename = f"export_{timestamp}.mp4"
            output_path = str(export_dir / output_filename)
            
            if len(normalized_paths) == 1:
                # 只有一个片段，直接复制
                shutil.copy2(normalized_paths[0], output_path)
            else:
                # 写入 concat 文件列表
                concat_list = str(temp_dir / "concat_list.txt")
                with open(concat_list, "w") as f:
                    for p in normalized_paths:
                        # 转义单引号
                        safe_path = p.replace("'", "'\\''")
                        f.write(f"file '{safe_path}'\n")
                
                success = _concat_videos(concat_list, output_path)
                if not success:
                    raise RuntimeError("视频拼接失败")
            
            self._update_progress(task_id, 95, project_id)
            
            # === 阶段 3：完成 ===
            elapsed = time.time() - start_time
            
            with self._lock:
                task = self._tasks.get(task_id)
                if task:
                    task.status = ExportStatus.COMPLETED
                    task.progress = 100
                    task.output_path = output_path
                    task.finished_at = time.time()
            
            broadcast_sync(
                "export:completed",
                {
                    "task_id": task_id,
                    "output_path": output_path,
                    "elapsed_seconds": round(elapsed, 1),
                    "clip_count": total_clips,
                },
                project_id=project_id,
            )
            
            logger.info(
                f"[导出] 任务完成: {task_id}, "
                f"{total_clips} 个片段, 耗时 {elapsed:.1f}s, "
                f"输出: {output_path}"
            )
        
        except Exception as e:
            logger.error(f"[导出] 任务失败: {task_id}, 错误: {e}")
            
            with self._lock:
                task = self._tasks.get(task_id)
                if task:
                    task.status = ExportStatus.FAILED
                    task.error_message = str(e)
                    task.finished_at = time.time()
            
            broadcast_sync(
                "export:failed",
                {"task_id": task_id, "error": str(e)},
                project_id=project_id,
            )
        
        finally:
            # 清理临时文件
            if temp_dir and temp_dir.exists():
                try:
                    shutil.rmtree(temp_dir)
                    logger.info(f"[导出] 已清理临时目录: {temp_dir}")
                except Exception as e:
                    logger.warning(f"[导出] 清理临时目录失败: {e}")


# 全局单例
video_export_service = VideoExportService()
