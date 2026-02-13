# -*- coding: utf-8 -*-
"""
[DL] 媒体下载 Worker 服务

独立的后台下载服务，支持图片、视频、音频等多种媒体类型的下载。

特性：
- 支持多种媒体类型（image/video/audio）
- 异步流式下载，避免内存溢出
- 自动重试机制（指数退避 + 抖动）
- 文件完整性验证（大小/校验和）
- 下载进度实时通知
- 支持并发下载控制
- 自动生成缩略图（图片/视频）
"""

import asyncio
import aiohttp
import aiofiles
import hashlib
import shutil
import os
import logging
import random
import threading
import queue
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List, Callable
from dataclasses import dataclass, field
from enum import Enum
from concurrent.futures import ThreadPoolExecutor

from backend.services.notification_service import broadcast_sync
from backend.services.path_service import path_service

# 数据库工具（延迟导入，避免循环依赖）
def _get_db_tools():
    from backend.db_tools.download_tools import (
        fetch_next_download,
        update_download_progress_internal,
        mark_download_failed,
        mark_download_completed,
    )
    return {
        "fetch": fetch_next_download,
        "progress": update_download_progress_internal,
        "failed": mark_download_failed,
        "completed": mark_download_completed,
    }

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DownloadStatus(str, Enum):
    """下载状态"""
    PENDING = "pending"           # 待下载
    DOWNLOADING = "downloading"   # 下载中
    VALIDATING = "validating"     # 验证中
    COMPLETED = "completed"       # 完成
    FAILED = "failed"             # 失败
    CANCELLED = "cancelled"       # 已取消


class MediaDownloadType(str, Enum):
    """媒体下载类型"""
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    OTHER = "other"


@dataclass
class DownloadConfig:
    """下载配置"""
    # 超时设置
    timeout: int = 600                  # 总超时时间（秒），10分钟，支持大文件下载
    connect_timeout: int = 30           # 连接超时
    read_timeout: int = 300             # 读取超时（秒），5分钟，支持慢速网络
    
    # 重试设置
    max_retries: int = 3                # 最大重试次数
    base_delay: float = 2.0             # 基础延迟（秒）
    max_delay: float = 60.0             # 最大延迟（秒）
    backoff_multiplier: float = 2.0     # 退避乘数
    jitter_range: float = 0.5           # 抖动范围
    
    # 下载设置
    chunk_size: int = 1024 * 1024       # 1MB 分块
    max_concurrent: int = 5             # 最大并发下载数
    max_file_size: int = 2 * 1024 * 1024 * 1024  # 2GB 文件大小限制
    
    # 目录设置
    temp_dir: str = "/tmp/novel_split_downloads"
    output_base: str = "output"
    
    # 功能开关
    verify_checksum: bool = True        # 是否验证校验和
    cleanup_on_fail: bool = True        # 失败时清理临时文件
    generate_thumbnails: bool = True    # 是否生成缩略图


@dataclass
class DownloadTask:
    """下载任务"""
    id: str                                     # 任务 ID
    url: str                                    # 远程 URL
    
    # 目标信息
    project_id: Optional[str] = None            # 项目 ID
    entity_type: Optional[str] = None           # 实体类型
    entity_id: Optional[int] = None             # 实体 ID
    asset_id: Optional[str] = None              # 素材 ID
    camera_angle_id: Optional[int] = None       # 场景角度图 ID（用于下载完成后更新角度图）
    
    # 媒体信息
    media_type: MediaDownloadType = MediaDownloadType.OTHER
    filename: Optional[str] = None              # 自定义文件名
    
    # 验证信息
    expected_size: Optional[int] = None         # 预期文件大小
    checksum: Optional[str] = None              # 校验和 (sha256:xxx)
    
    # 状态信息
    status: DownloadStatus = DownloadStatus.PENDING
    progress: float = 0.0
    downloaded_bytes: int = 0
    total_bytes: int = 0
    
    # 结果
    local_path: Optional[str] = None
    thumbnail_path: Optional[str] = None  # 兼容旧版
    # 多尺寸缩略图 (新版)
    thumbnail_blur: Optional[str] = None   # base64 模糊占位图
    thumbnail_small: Optional[str] = None  # 100px 小图路径
    thumbnail_medium: Optional[str] = None # 300px 中图路径
    thumbnail_large: Optional[str] = None  # 600px 大图路径
    error_message: Optional[str] = None
    
    # 时间戳
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # 重试计数
    retry_count: int = 0
    
    # 额外参数
    extra_params: Dict[str, Any] = field(default_factory=dict)


class DownloadError(Exception):
    """下载错误基类"""
    pass


class DownloadTimeoutError(DownloadError):
    """下载超时"""
    pass


class DownloadNetworkError(DownloadError):
    """网络错误"""
    pass


class FileSizeLimitExceeded(DownloadError):
    """文件大小超限"""
    pass


class FileSizeMismatchError(DownloadError):
    """文件大小不匹配"""
    pass


class ChecksumMismatchError(DownloadError):
    """校验和不匹配"""
    pass


class DownloadWorker:
    """
    媒体下载 Worker
    
    负责消费下载队列中的任务，执行异步下载，并更新任务状态。
    
    支持两种模式：
    1. 内存队列模式（默认）：使用 enqueue() 添加任务
    2. 数据库队列模式：从数据库 TaskQueue 表获取任务
    
    使用方式：
    ```python
    # 模式1：内存队列
    worker = DownloadWorker()
    worker.start()
    task = DownloadTask(id="task_123", url="...", ...)
    worker.enqueue(task)
    
    # 模式2：数据库队列
    worker = DownloadWorker(use_db_queue=True)
    worker.start()
    # 任务通过 create_download_task 工具创建
    
    # 停止
    worker.stop()
    ```
    """
    
    def __init__(
        self,
        config: Optional[DownloadConfig] = None,
        use_db_queue: bool = False,
        poll_interval: float = 2.0,
        on_progress: Optional[Callable[[str, float, int, int], None]] = None,
        on_complete: Optional[Callable[[DownloadTask], None]] = None,
        on_error: Optional[Callable[[DownloadTask, Exception], None]] = None,
    ):
        self.config = config or DownloadConfig()
        self.use_db_queue = use_db_queue
        self.poll_interval = poll_interval
        self.on_progress = on_progress
        self.on_complete = on_complete
        self.on_error = on_error
        
        # 任务队列（内存模式）
        self._queue: queue.Queue[DownloadTask] = queue.Queue()
        self._running = False
        self._workers: List[threading.Thread] = []
        
        # 并发控制
        self._semaphore = asyncio.Semaphore(self.config.max_concurrent)
        
        # 确保临时目录存在
        Path(self.config.temp_dir).mkdir(parents=True, exist_ok=True)
    
    def start(self, worker_count: int = 3) -> None:
        """启动 Worker"""
        if self._running:
            logger.warning("[WARN]️ DownloadWorker 已经在运行")
            return
        
        # ⭐ 恢复被中断的下载任务（必须在启动 worker 线程之前）
        self._recover_interrupted_downloads()
        
        self._running = True
        
        for i in range(worker_count):
            worker = threading.Thread(
                target=self._worker_loop,
                name=f"DownloadWorker-{i}",
                daemon=True
            )
            worker.start()
            self._workers.append(worker)
        
        logger.info(f"[START] DownloadWorker 已启动，{worker_count} 个工作线程")
    
    def _recover_interrupted_downloads(self) -> None:
        """
        恢复服务重启前被中断的下载任务
        
        流程：
        1. 查找所有 running 状态的下载任务
        2. 将它们重置为 pending 状态，以便重新下载
        
        注意：下载任务不像云端生成任务那样有 request_id 可以恢复查询，
        所以只能简单地重新下载。
        """
        from datetime import timedelta
        
        logger.info("[RECOVER] 检查被中断的下载任务...")
        
        try:
            from backend.models.project_db import get_project_database, TaskQueue
            
            session = get_project_database().get_session()
            try:
                # 查找所有 running 状态的下载任务
                # 这些任务在服务重启时被中断，需要重置为 pending
                stale_tasks = session.query(TaskQueue).filter(
                    TaskQueue.task_type == "download",
                    TaskQueue.status == "running"
                ).all()
                
                if not stale_tasks:
                    logger.info("   [OK] 没有被中断的下载任务")
                    return
                
                logger.info(f"   [WARN]️ 发现 {len(stale_tasks)} 个被中断的下载任务，正在恢复...")
                
                recovered_count = 0
                for task in stale_tasks:
                    task_id_short = task.id[:8] if task.id else "unknown"
                    
                    # 重置任务状态
                    task.status = "pending"
                    task.started_at = None
                    task.completed_at = None
                    task.error_message = None
                    
                    # 清空进度（保留 URL 等输入参数）
                    if task.output_result:
                        try:
                            import json
                            output = json.loads(task.output_result)
                            output["progress"] = 0.0
                            output["downloaded_bytes"] = 0
                            output["total_bytes"] = 0
                            output["recovered"] = True
                            task.output_result = json.dumps(output, ensure_ascii=False)
                        except:
                            pass
                    
                    recovered_count += 1
                    logger.info(f"   [DL] [{task_id_short}] 已重置为 pending")
                
                session.commit()
                logger.info(f"[RECOVER] 下载任务恢复完成: 共恢复 {recovered_count} 个任务")
                
            finally:
                session.close()
                
        except Exception as e:
            logger.error(f"❌ 恢复下载任务失败: {e}")
    
    def stop(self, wait: bool = True) -> None:
        """停止 Worker"""
        logger.info("[STOP] 正在停止 DownloadWorker...")
        self._running = False
        
        if wait:
            for worker in self._workers:
                worker.join(timeout=5.0)
        
        self._workers.clear()
        logger.info("[OK] DownloadWorker 已停止")
    
    def enqueue(self, task: DownloadTask) -> None:
        """添加下载任务到队列"""
        self._queue.put(task)
        logger.info(f"[DL] 下载任务入队: {task.id} ({task.media_type.value})")
    
    def _worker_loop(self) -> None:
        """Worker 主循环"""
        # 每个线程创建自己的事件循环
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            while self._running:
                try:
                    if self.use_db_queue:
                        # 数据库队列模式
                        task = self._fetch_from_db()
                        if task is None:
                            time.sleep(self.poll_interval)
                            continue
                    else:
                        # 内存队列模式
                        task = self._queue.get(timeout=1.0)
                    
                    # 执行下载
                    loop.run_until_complete(self._process_task(task))
                    
                except queue.Empty:
                    continue
                except Exception as e:
                    logger.error(f"❌ Worker 异常: {e}")
        finally:
            loop.close()
    
    def _fetch_from_db(self) -> Optional[DownloadTask]:
        """从数据库获取下载任务"""
        try:
            db_tools = _get_db_tools()
            task_data = db_tools["fetch"]()
            
            if not task_data:
                return None
            
            # 解析输入参数
            input_params = task_data.get("input_params", {})
            
            # 转换为 DownloadTask
            media_type_map = {
                "image": MediaDownloadType.IMAGE,
                "video": MediaDownloadType.VIDEO,
                "audio": MediaDownloadType.AUDIO,
            }
            
            task = DownloadTask(
                id=task_data["id"],
                url=input_params.get("url", ""),
                media_type=media_type_map.get(
                    input_params.get("media_type", "image"),
                    MediaDownloadType.OTHER
                ),
                project_id=task_data.get("project_id"),
                entity_type=task_data.get("entity_type"),
                entity_id=task_data.get("entity_id"),
                asset_id=input_params.get("asset_id"),
                camera_angle_id=input_params.get("camera_angle_id"),
                filename=input_params.get("filename"),
                expected_size=input_params.get("expected_size"),
                checksum=input_params.get("checksum"),
            )
            
            return task
            
        except Exception as e:
            logger.error(f"❌ 从数据库获取任务失败: {e}")
            return None
    
    async def _process_task(self, task: DownloadTask) -> None:
        """处理单个下载任务"""
        try:
            task.status = DownloadStatus.DOWNLOADING
            task.started_at = datetime.now()
            self._emit_progress(task)
            
            logger.info(f"⬇️ 开始下载: {task.id} - {task.url[:80]}...")
            
            # 执行下载（带重试）
            local_path = await self._download_with_retry(task)
            
            # 验证文件
            task.status = DownloadStatus.VALIDATING
            self._emit_progress(task)
            await self._validate_file(task, local_path)
            
            # 生成多尺寸缩略图（如果需要）
            if self.config.generate_thumbnails:
                await self._generate_multi_thumbnails(
                    local_path, task.media_type, task
                )
            
            # 完成
            task.status = DownloadStatus.COMPLETED
            task.local_path = str(local_path)
            task.completed_at = datetime.now()
            task.progress = 1.0
            
            logger.info(f"[OK] 下载完成: {task.id} -> {local_path}")
            
            self._emit_complete(task)
            
        except Exception as e:
            task.status = DownloadStatus.FAILED
            task.error_message = str(e)
            task.completed_at = datetime.now()
            
            logger.error(f"❌ 下载失败: {task.id} - {e}")
            
            self._emit_error(task, e)
    
    async def _download_with_retry(self, task: DownloadTask) -> Path:
        """带重试的下载"""
        last_error = None
        
        for attempt in range(self.config.max_retries + 1):
            try:
                return await self._do_download(task)
            except Exception as e:
                last_error = e
                task.retry_count = attempt + 1
                
                if attempt < self.config.max_retries:
                    delay = self._calculate_delay(attempt)
                    logger.warning(
                        f"[WARN]️ 下载失败，第 {attempt + 1} 次重试，"
                        f"等待 {delay:.1f}s: {task.id}"
                    )
                    await asyncio.sleep(delay)
        
        raise DownloadError(f"下载失败，已重试 {self.config.max_retries} 次: {last_error}")
    
    async def _do_download(self, task: DownloadTask) -> Path:
        """执行下载"""
        # 1. 准备路径
        target_dir = self._build_target_dir(task)
        target_dir.mkdir(parents=True, exist_ok=True)
        
        filename = task.filename or self._extract_filename(task.url, task.media_type)
        temp_path = Path(self.config.temp_dir) / f"{task.id}_{filename}"
        final_path = target_dir / filename
        
        # 2. 配置超时
        timeout = aiohttp.ClientTimeout(
            total=self.config.timeout,
            connect=self.config.connect_timeout,
            sock_read=self.config.read_timeout
        )
        
        # 3. 流式下载
        async with aiohttp.ClientSession(timeout=timeout) as session:
            try:
                async with session.get(task.url) as response:
                    response.raise_for_status()
                    
                    # 获取文件大小
                    total_size = int(response.headers.get('content-length', 0))
                    task.total_bytes = total_size
                    
                    # 检查大小限制
                    if total_size > self.config.max_file_size:
                        raise FileSizeLimitExceeded(
                            f"文件大小 {total_size / 1024 / 1024:.1f}MB "
                            f"超过限制 {self.config.max_file_size / 1024 / 1024:.1f}MB"
                        )
                    
                    # 流式写入
                    downloaded = 0
                    async with aiofiles.open(temp_path, 'wb') as f:
                        async for chunk in response.content.iter_chunked(
                            self.config.chunk_size
                        ):
                            await f.write(chunk)
                            downloaded += len(chunk)
                            task.downloaded_bytes = downloaded
                            
                            # 更新进度
                            if total_size > 0:
                                task.progress = downloaded / total_size
                                self._emit_progress(task)
                    
            except asyncio.TimeoutError:
                if temp_path.exists():
                    temp_path.unlink()
                raise DownloadTimeoutError(f"下载超时: {task.url}")
            
            except aiohttp.ClientError as e:
                if temp_path.exists():
                    temp_path.unlink()
                raise DownloadNetworkError(f"网络错误: {e}")
        
        # 4. 移动到最终位置
        shutil.move(str(temp_path), str(final_path))
        
        return final_path
    
    async def _validate_file(self, task: DownloadTask, file_path: Path) -> None:
        """验证文件完整性"""
        actual_size = file_path.stat().st_size
        
        # 验证文件大小
        if task.expected_size and actual_size != task.expected_size:
            if self.config.cleanup_on_fail:
                file_path.unlink()
            raise FileSizeMismatchError(
                f"文件大小不匹配: 预期 {task.expected_size}, 实际 {actual_size}"
            )
        
        # 验证校验和
        if task.checksum and self.config.verify_checksum:
            actual_checksum = await self._calculate_checksum(file_path)
            expected = task.checksum.replace("sha256:", "")
            
            if actual_checksum != expected:
                if self.config.cleanup_on_fail:
                    file_path.unlink()
                raise ChecksumMismatchError(
                    f"校验和不匹配: 预期 {expected[:16]}..., 实际 {actual_checksum[:16]}..."
                )
    
    async def _calculate_checksum(self, file_path: Path) -> str:
        """计算文件 SHA256 校验和"""
        sha256 = hashlib.sha256()
        
        async with aiofiles.open(file_path, 'rb') as f:
            while True:
                chunk = await f.read(self.config.chunk_size)
                if not chunk:
                    break
                sha256.update(chunk)
        
        return sha256.hexdigest()
    
    async def _generate_thumbnail(
        self,
        file_path: Path,
        media_type: MediaDownloadType
    ) -> Optional[str]:
        """生成缩略图 (兼容旧版，返回单个路径)"""
        try:
            if media_type == MediaDownloadType.IMAGE:
                return await self._generate_image_thumbnail(file_path)
            elif media_type == MediaDownloadType.VIDEO:
                return await self._generate_video_thumbnail(file_path)
            return None
        except Exception as e:
            logger.warning(f"[WARN]️ 生成缩略图失败: {e}")
            return None
    
    async def _generate_multi_thumbnails(
        self,
        file_path: Path,
        media_type: MediaDownloadType,
        task: DownloadTask
    ) -> None:
        """
        生成多尺寸缩略图 (新版 - 使用 MediaPreprocessor)
        
        结果直接设置到 task 的 thumbnail_* 字段
        """
        try:
            # 优先使用 MediaPreprocessor（统一的缩略图生成服务）
            from backend.services.media_preprocessor import get_media_preprocessor
            
            preprocessor = get_media_preprocessor()
            
            if media_type == MediaDownloadType.VIDEO:
                cache_info = await preprocessor.process_video(str(file_path))
                if cache_info.thumbnail_path:
                    task.thumbnail_path = cache_info.thumbnail_path
                    task.thumbnail_blur = cache_info.thumbnail_blur
                    logger.debug(f"[OK] 视频缩略图已生成（预处理器）: {file_path.name}")
                    
                    # ⭐ 对视频缩略图生成多尺寸版本，保持与图片一致的处理方式
                    try:
                        from backend.services.thumbnail_service import ThumbnailService
                        
                        def create_video_thumbnails():
                            return ThumbnailService.generate_all(Path(cache_info.thumbnail_path))
                        
                        loop = asyncio.get_event_loop()
                        result = await loop.run_in_executor(None, create_video_thumbnails)
                        
                        task.thumbnail_small = result.small
                        task.thumbnail_medium = result.medium
                        task.thumbnail_large = result.large
                        # 如果 blur 生成成功，优先使用新生成的
                        if result.blur:
                            task.thumbnail_blur = result.blur
                        logger.debug(f"[OK] 视频多尺寸缩略图已生成: {file_path.name}")
                    except Exception as e:
                        logger.warning(f"[WARN]️ 生成视频多尺寸缩略图失败: {e}")
                else:
                    # 回退到旧方法
                    task.thumbnail_path = await self._generate_video_thumbnail(file_path)
                    
            elif media_type == MediaDownloadType.IMAGE:
                cache_info = await preprocessor.process_image(str(file_path))
                if cache_info.thumbnail_path:
                    task.thumbnail_path = cache_info.thumbnail_path
                    task.thumbnail_blur = cache_info.thumbnail_blur
                    logger.debug(f"[OK] 图片缩略图已生成（预处理器）: {file_path.name}")
                else:
                    # 回退到旧方法
                    await self._generate_image_thumbnails(file_path, task)
                    
        except ImportError:
            # MediaPreprocessor 不可用，回退到旧方法
            logger.debug("MediaPreprocessor 不可用，使用旧方法生成缩略图")
            if media_type == MediaDownloadType.IMAGE:
                await self._generate_image_thumbnails(file_path, task)
            elif media_type == MediaDownloadType.VIDEO:
                task.thumbnail_path = await self._generate_video_thumbnail(file_path)
        except Exception as e:
            logger.warning(f"[WARN]️ 生成多尺寸缩略图失败: {e}")
    
    async def _generate_image_thumbnails(self, file_path: Path, task: DownloadTask) -> None:
        """生成多尺寸图片缩略图"""
        try:
            from backend.services.thumbnail_service import ThumbnailService
            
            def create_thumbnails():
                return ThumbnailService.generate_all(file_path)
            
            # 在线程池中执行
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(None, create_thumbnails)
            
            # 设置结果到 task
            task.thumbnail_blur = result.blur
            task.thumbnail_small = result.small
            task.thumbnail_medium = result.medium
            task.thumbnail_large = result.large
            # 兼容旧版：使用 medium 作为默认缩略图
            task.thumbnail_path = result.medium or result.small or result.large
            
            logger.debug(f"[OK] 多尺寸缩略图已生成: {file_path.stem}")
            
        except ImportError as e:
            logger.warning(f"[WARN]️ ThumbnailService 导入失败: {e}，回退到旧版")
            task.thumbnail_path = await self._generate_image_thumbnail_legacy(file_path)
        except Exception as e:
            logger.warning(f"[WARN]️ 生成多尺寸缩略图失败: {e}")
    
    async def _generate_image_thumbnail(self, file_path: Path) -> Optional[str]:
        """生成图片缩略图 (兼容旧版调用)"""
        return await self._generate_image_thumbnail_legacy(file_path)
    
    async def _generate_image_thumbnail_legacy(self, file_path: Path) -> Optional[str]:
        """生成图片缩略图 (旧版实现)"""
        try:
            from PIL import Image
            
            thumb_path = file_path.parent / f"{file_path.stem}_thumb.jpg"
            
            def create_thumb():
                with Image.open(file_path) as img:
                    # 转换为 RGB（处理 PNG 透明度）
                    if img.mode in ('RGBA', 'LA', 'P'):
                        background = Image.new('RGB', img.size, (255, 255, 255))
                        if img.mode == 'P':
                            img = img.convert('RGBA')
                        background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                        img = background
                    elif img.mode != 'RGB':
                        img = img.convert('RGB')
                    
                    # 缩放
                    img.thumbnail((256, 256), Image.Resampling.LANCZOS)
                    img.save(thumb_path, "JPEG", quality=80)
            
            # 在线程池中执行
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, create_thumb)
            
            return str(thumb_path)
            
        except ImportError:
            logger.warning("[WARN]️ PIL 未安装，跳过缩略图生成")
            return None
    
    async def _generate_video_thumbnail(self, file_path: Path) -> Optional[str]:
        """生成视频缩略图（使用 ffmpeg）"""
        try:
            thumb_path = file_path.parent / f"{file_path.stem}_thumb.jpg"
            
            # 使用 ffmpeg 提取第一帧
            cmd = [
                "ffmpeg", "-y",
                "-i", str(file_path),
                "-vframes", "1",
                "-vf", "scale=256:-1",
                "-q:v", "2",
                str(thumb_path)
            ]
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            _, stderr = await process.communicate()
            
            if process.returncode == 0 and thumb_path.exists():
                return str(thumb_path)
            else:
                logger.warning(f"[WARN]️ ffmpeg 缩略图生成失败: {stderr.decode()[:200]}")
                return None
                
        except FileNotFoundError:
            logger.warning("[WARN]️ ffmpeg 未安装，跳过视频缩略图生成")
            return None
    
    def _build_target_dir(self, task: DownloadTask) -> Path:
        """构建目标目录（使用统一路径服务）"""
        if task.project_id:
            if task.entity_type and task.entity_id:
                # 使用素材存储路径
                return path_service.get_asset_storage_path(
                    project_id=task.project_id,
                    owner_type=task.entity_type,
                    owner_id=task.entity_id
                )
            else:
                # 使用项目下载目录
                return path_service.get_downloads_dir(task.project_id)
        else:
            # 使用全局下载目录
            return path_service.get_downloads_dir()
    
    def _extract_filename(self, url: str, media_type: MediaDownloadType) -> str:
        """从 URL 提取文件名"""
        from urllib.parse import urlparse, unquote
        
        path = urlparse(url).path
        filename = Path(unquote(path)).name
        
        if not filename or '.' not in filename:
            # 根据媒体类型生成默认文件名
            ext_map = {
                MediaDownloadType.IMAGE: ".jpg",
                MediaDownloadType.VIDEO: ".mp4",
                MediaDownloadType.AUDIO: ".mp3",
                MediaDownloadType.OTHER: ".bin",
            }
            ext = ext_map.get(media_type, ".bin")
            filename = f"download_{datetime.now().strftime('%Y%m%d_%H%M%S')}{ext}"
        
        return filename
    
    def _calculate_delay(self, attempt: int) -> float:
        """计算重试延迟（指数退避 + 抖动）"""
        delay = min(
            self.config.base_delay * (self.config.backoff_multiplier ** attempt),
            self.config.max_delay
        )
        jitter = random.uniform(-self.config.jitter_range, self.config.jitter_range)
        return max(0.1, delay + jitter)
    
    def _emit_progress(self, task: DownloadTask) -> None:
        """发送进度更新"""
        if self.on_progress:
            self.on_progress(
                task.id,
                task.progress,
                task.downloaded_bytes,
                task.total_bytes
            )
        
        # 更新数据库（数据库模式）
        if self.use_db_queue:
            try:
                db_tools = _get_db_tools()
                db_tools["progress"](
                    task.id,
                    task.progress,
                    task.downloaded_bytes,
                    task.total_bytes
                )
            except Exception:
                pass
        
        # 广播 SSE 事件
        try:
            broadcast_sync("download_progress", {
                "task_id": task.id,
                "status": task.status.value,
                "progress": task.progress,
                "downloaded_bytes": task.downloaded_bytes,
                "total_bytes": task.total_bytes,
            })
        except Exception:
            pass
    
    def _emit_complete(self, task: DownloadTask) -> None:
        """发送完成事件"""
        if self.on_complete:
            self.on_complete(task)
        
        # 更新数据库（数据库模式）
        if self.use_db_queue:
            try:
                db_tools = _get_db_tools()
                file_size = 0
                if task.local_path:
                    try:
                        file_size = Path(task.local_path).stat().st_size
                    except Exception:
                        pass
                db_tools["completed"](
                    task.id,
                    task.local_path or "",
                    task.thumbnail_path,
                    file_size
                )
            except Exception as e:
                logger.error(f"❌ 更新数据库失败: {e}")
        
        # ⭐ 更新关联的 Asset 状态为 completed
        if task.asset_id:
            try:
                from backend.db_tools.asset_tools import set_asset_status
                
                # 推断文件格式
                file_format = "png"
                if task.local_path:
                    path_lower = task.local_path.lower()
                    if path_lower.endswith((".jpg", ".jpeg")):
                        file_format = "jpg"
                    elif path_lower.endswith(".webp"):
                        file_format = "webp"
                    elif path_lower.endswith(".mp4"):
                        file_format = "mp4"
                    elif path_lower.endswith(".mp3"):
                        file_format = "mp3"
                
                set_asset_status.invoke({
                    "asset_id": task.asset_id,
                    "status": "completed",
                    "file_path": task.local_path or "",
                    "file_format": file_format,
                    "thumbnail_path": task.thumbnail_path or "",
                    "thumbnail_blur": task.thumbnail_blur or "",
                    "thumbnail_small": task.thumbnail_small or "",
                    "thumbnail_medium": task.thumbnail_medium or "",
                    "thumbnail_large": task.thumbnail_large or "",
                })
                logger.info(f"[OK] Asset 状态已更新为 completed: {task.asset_id[:8]}")
            except Exception as e:
                logger.error(f"❌ 更新 Asset 状态失败: {e}")
        
        # ⭐ 如果是场景角度图，更新 scene_camera_angles 表的 image_url 为本地路径
        if task.camera_angle_id and task.local_path:
            try:
                from backend.db_tools.base_tools import get_db_session
                from backend.models.project_db import SceneCameraAngle
                
                session = get_db_session()
                try:
                    angle = session.query(SceneCameraAngle).filter(
                        SceneCameraAngle.id == task.camera_angle_id
                    ).first()
                    
                    if angle:
                        # 更新为本地路径
                        angle.image_url = task.local_path
                        session.commit()
                        logger.info(f"[OK] 角度图本地路径已更新: {angle.angle_name}")
                        
                        # 发送 SSE 通知前端（使用转换后的静态 URL）
                        static_url = path_service.path_to_static_url(task.local_path)
                        broadcast_sync(
                            "scene:angle_completed",
                            {
                                "scene_id": angle.scene_id,
                                "angle_id": angle.id,
                                "angle_index": angle.angle_index,
                                "angle_name": angle.angle_name,
                                "image_url": static_url,
                                "image_path": task.local_path,
                            },
                            project_id=task.project_id or ""
                        )
                finally:
                    session.close()
            except Exception as e:
                logger.error(f"❌ 更新角度图本地路径失败: {e}")
        
        # 广播 SSE 事件
        try:
            broadcast_sync("download_complete", {
                "task_id": task.id,
                "asset_id": task.asset_id,
                "local_path": task.local_path,
                "thumbnail_path": task.thumbnail_path,
                "thumbnails": {
                    "blur": task.thumbnail_blur,
                    "small": task.thumbnail_small,
                    "medium": task.thumbnail_medium,
                    "large": task.thumbnail_large,
                },
            })
        except Exception:
            pass
        
        # ⭐ 广播 asset:generated 事件（视频/图片下载完成后通知前端更新）
        if task.entity_type and task.entity_id:
            try:
                # 根据媒体类型确定 asset_type
                asset_type = "image"
                if task.media_type == MediaDownloadType.VIDEO:
                    asset_type = "video"
                elif task.media_type == MediaDownloadType.AUDIO:
                    asset_type = "audio"
                
                # 构建静态 URL
                static_url = path_service.path_to_static_url(task.local_path) if task.local_path else None
                thumbnail_url = path_service.path_to_static_url(task.thumbnail_path) if task.thumbnail_path else None
                
                # 确定 view_type：角度图用 "angle_*"，主图从 ProjectAsset 获取
                dl_view_type = None
                if task.camera_angle_id:
                    dl_view_type = f"angle_{task.camera_angle_id}"
                elif task.asset_id:
                    try:
                        from backend.db_tools.base_tools import get_db_session as _get_dl_session
                        from backend.models.project_db import ProjectAsset as PA
                        _dl_session = _get_dl_session()
                        _dl_asset = _dl_session.query(PA).filter(PA.id == task.asset_id).first()
                        if _dl_asset:
                            dl_view_type = _dl_asset.view_type
                        _dl_session.close()
                    except Exception:
                        pass
                
                broadcast_sync(
                    "asset:generated",
                    {
                        "entity_type": task.entity_type,
                        "entity_id": task.entity_id,
                        "asset_id": task.asset_id,
                        "asset_type": asset_type,
                        "image_url": static_url if asset_type == "image" else None,
                        "image_path": task.local_path if asset_type == "image" else None,
                        "video_url": static_url if asset_type == "video" else None,
                        "video_path": task.local_path if asset_type == "video" else None,
                        "view_type": dl_view_type,
                        "thumbnail_url": thumbnail_url,
                        "thumbnail_small": path_service.path_to_static_url(task.thumbnail_small) if task.thumbnail_small else None,
                    },
                    project_id=task.project_id or ""
                )
                logger.info(f"[SSE] 已广播 asset:generated 事件: {task.entity_type}#{task.entity_id} ({asset_type})")
            except Exception as e:
                logger.error(f"❌ 广播 asset:generated 事件失败: {e}")
    
    def _emit_error(self, task: DownloadTask, error: Exception) -> None:
        """发送错误事件"""
        if self.on_error:
            self.on_error(task, error)
        
        # 更新数据库（数据库模式）
        if self.use_db_queue:
            try:
                db_tools = _get_db_tools()
                db_tools["failed"](task.id, str(error))
            except Exception:
                pass
        
        # ⭐ 更新关联的 Asset 状态为 failed
        if task.asset_id:
            try:
                from backend.db_tools.asset_tools import set_asset_status
                set_asset_status.invoke({
                    "asset_id": task.asset_id,
                    "status": "failed",
                    "error_message": f"下载失败: {str(error)}",
                })
                logger.warning(f"[WARN]️ Asset 状态已更新为 failed: {task.asset_id[:8]}")
            except Exception as e:
                logger.error(f"❌ 更新 Asset 状态失败: {e}")
        
        # 广播 SSE 事件
        try:
            broadcast_sync("download_error", {
                "task_id": task.id,
                "asset_id": task.asset_id,
                "error": str(error),
            })
        except Exception:
            pass


# 全局单例
_download_worker: Optional[DownloadWorker] = None
_db_download_worker: Optional[DownloadWorker] = None


def get_download_worker(use_db_queue: bool = False) -> DownloadWorker:
    """获取下载 Worker 单例"""
    global _download_worker, _db_download_worker
    
    if use_db_queue:
        if _db_download_worker is None:
            _db_download_worker = DownloadWorker(use_db_queue=True)
            _db_download_worker.start()
        return _db_download_worker
    else:
        if _download_worker is None:
            _download_worker = DownloadWorker()
            _download_worker.start()
        return _download_worker


def start_db_download_worker(worker_count: int = 3) -> DownloadWorker:
    """
    启动数据库队列模式的下载 Worker
    
    该函数用于启动独立的下载服务，从数据库 TaskQueue 表获取下载任务。
    
    Args:
        worker_count: 工作线程数量
    
    Returns:
        DownloadWorker 实例
    """
    global _db_download_worker
    
    if _db_download_worker is not None:
        logger.warning("[WARN]️ 数据库下载 Worker 已在运行")
        return _db_download_worker
    
    _db_download_worker = DownloadWorker(use_db_queue=True)
    _db_download_worker.start(worker_count=worker_count)
    
    logger.info(f"[START] 数据库下载 Worker 已启动，{worker_count} 个工作线程")
    return _db_download_worker


def stop_download_workers() -> None:
    """停止所有下载 Worker"""
    global _download_worker, _db_download_worker
    
    if _download_worker is not None:
        _download_worker.stop()
        _download_worker = None
    
    if _db_download_worker is not None:
        _db_download_worker.stop()
        _db_download_worker = None


def download_media(
    url: str,
    media_type: str = "image",
    project_id: Optional[str] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
    asset_id: Optional[str] = None,
    filename: Optional[str] = None,
) -> str:
    """
    便捷函数：添加下载任务
    
    Args:
        url: 远程 URL
        media_type: 媒体类型 (image/video/audio)
        project_id: 项目 ID
        entity_type: 实体类型
        entity_id: 实体 ID
        asset_id: 素材 ID
        filename: 自定义文件名
    
    Returns:
        任务 ID
    """
    import uuid
    
    type_map = {
        "image": MediaDownloadType.IMAGE,
        "video": MediaDownloadType.VIDEO,
        "audio": MediaDownloadType.AUDIO,
    }
    
    task = DownloadTask(
        id=asset_id or str(uuid.uuid4()),
        url=url,
        media_type=type_map.get(media_type, MediaDownloadType.OTHER),
        project_id=project_id,
        entity_type=entity_type,
        entity_id=entity_id,
        asset_id=asset_id,
        filename=filename,
    )
    
    worker = get_download_worker()
    worker.enqueue(task)
    
    return task.id


async def download_media_async(
    url: str,
    target_dir: Optional[Path] = None,
    filename: Optional[str] = None,
    media_type: str = "image",
    expected_size: Optional[int] = None,
    checksum: Optional[str] = None,
    timeout: int = 300,
) -> str:
    """
    异步直接下载（不使用队列）
    
    Args:
        url: 远程 URL
        target_dir: 目标目录
        filename: 文件名
        media_type: 媒体类型
        expected_size: 预期大小
        checksum: 校验和
        timeout: 超时时间
    
    Returns:
        本地文件路径
    """
    config = DownloadConfig(timeout=timeout)
    
    type_map = {
        "image": MediaDownloadType.IMAGE,
        "video": MediaDownloadType.VIDEO,
        "audio": MediaDownloadType.AUDIO,
    }
    
    task = DownloadTask(
        id=str(datetime.now().timestamp()),
        url=url,
        media_type=type_map.get(media_type, MediaDownloadType.OTHER),
        filename=filename,
        expected_size=expected_size,
        checksum=checksum,
    )
    
    worker = DownloadWorker(config)
    
    # 直接调用下载方法
    local_path = await worker._download_with_retry(task)
    
    # 如果指定了目标目录，移动文件
    if target_dir:
        target_dir = Path(target_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        final_path = target_dir / local_path.name
        shutil.move(str(local_path), str(final_path))
        return str(final_path)
    
    return str(local_path)
