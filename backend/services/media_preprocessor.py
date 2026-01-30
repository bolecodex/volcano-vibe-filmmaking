# -*- coding: utf-8 -*-
"""
媒体预处理服务

职责：
1. 视频/图片导入时自动生成缩略图
2. 生成帧序列（时间轴缩略图）
3. 提取媒体元信息
4. 可选：生成代理视频

参考剪映实现：
- 导入即预处理，后续访问零延迟
- 缓存到本地，持久化到数据库
"""

import asyncio
import hashlib
import logging
import base64
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum
from io import BytesIO
from datetime import datetime

logger = logging.getLogger(__name__)


class CacheStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    ERROR = "error"


@dataclass
class MediaCacheInfo:
    """媒体缓存信息"""
    id: str
    source_path: str
    status: CacheStatus
    
    # 元信息
    duration_ms: Optional[int] = None
    width: Optional[int] = None
    height: Optional[int] = None
    fps: Optional[float] = None
    has_audio: bool = False
    
    # 缩略图
    thumbnail_path: Optional[str] = None
    thumbnail_blur: Optional[str] = None  # base64 8x8 占位图
    
    # 帧序列
    frame_sequence_dir: Optional[str] = None
    frame_count: int = 0
    frame_interval_ms: int = 1000
    
    # 代理
    proxy_path: Optional[str] = None
    
    # 错误信息
    error_message: Optional[str] = None
    
    # 时间戳
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)


class MediaPreprocessor:
    """
    媒体预处理器
    
    核心功能：
    - 视频：提取封面缩略图、帧序列、元信息
    - 图片：生成缩略图、模糊占位图
    
    使用方式：
        preprocessor = MediaPreprocessor(Path("output/.media_cache"))
        info = await preprocessor.process_video("/path/to/video.mp4")
        print(info.thumbnail_path)  # 缩略图路径
    """
    
    # 配置
    THUMBNAIL_SIZE = 256          # 封面缩略图宽度
    FRAME_THUMBNAIL_SIZE = 160    # 帧序列缩略图宽度
    FRAME_INTERVAL_MS = 1000      # 帧序列间隔（1秒1帧）
    PROXY_MAX_WIDTH = 960         # 代理视频最大宽度
    PROXY_THRESHOLD_MB = 100      # 超过此大小才生成代理
    
    def __init__(self, cache_dir: Optional[Path] = None):
        """
        Args:
            cache_dir: 缓存根目录，默认为 output/.media_cache/
        """
        if cache_dir is None:
            cache_dir = Path("output/.media_cache")
        
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # 子目录
        self.thumbnails_dir = cache_dir / "thumbnails"
        self.frames_dir = cache_dir / "frames"
        self.proxy_dir = cache_dir / "proxy"
        
        for d in [self.thumbnails_dir, self.frames_dir, self.proxy_dir]:
            d.mkdir(exist_ok=True)
        
        logger.info(f"[FILE] MediaPreprocessor 初始化，缓存目录: {cache_dir}")
    
    def get_cache_id(self, source_path: str) -> str:
        """生成缓存 ID（基于路径 hash）"""
        return hashlib.md5(source_path.encode()).hexdigest()[:16]
    
    async def process_video(
        self,
        source_path: str,
        generate_frames: bool = False,  # 默认不生成帧序列，节省时间
        generate_proxy: bool = False,
    ) -> MediaCacheInfo:
        """
        处理视频文件
        
        Args:
            source_path: 视频文件路径
            generate_frames: 是否生成帧序列（时间轴用）
            generate_proxy: 是否生成代理视频（大文件用）
        
        Returns:
            MediaCacheInfo 缓存信息
        """
        cache_id = self.get_cache_id(source_path)
        source = Path(source_path)
        
        if not source.exists():
            return MediaCacheInfo(
                id=cache_id,
                source_path=source_path,
                status=CacheStatus.ERROR,
                error_message=f"视频文件不存在: {source_path}",
            )
        
        try:
            # 1. 获取视频信息
            video_info = await self._get_video_info(source_path)
            
            # 2. 生成封面缩略图
            thumbnail_path = await self._generate_video_thumbnail(
                source_path, cache_id, video_info
            )
            
            # 3. 生成模糊占位图
            thumbnail_blur = None
            if thumbnail_path:
                thumbnail_blur = await self._generate_blur_placeholder(Path(thumbnail_path))
            
            # 4. 生成帧序列（时间轴用）
            frame_info = None
            if generate_frames and video_info.get("duration"):
                frame_info = await self._generate_frame_sequence(
                    source_path, cache_id, video_info
                )
            
            # 5. 可选：生成代理视频
            proxy_path = None
            if generate_proxy:
                file_size_mb = source.stat().st_size / (1024 * 1024)
                if file_size_mb > self.PROXY_THRESHOLD_MB:
                    proxy_path = await self._generate_proxy(
                        source_path, cache_id, video_info
                    )
            
            logger.info(f"[OK] 视频预处理完成: {source.name}")
            
            return MediaCacheInfo(
                id=cache_id,
                source_path=source_path,
                status=CacheStatus.READY,
                duration_ms=int(video_info.get("duration", 0) * 1000) if video_info.get("duration") else None,
                width=video_info.get("width"),
                height=video_info.get("height"),
                fps=video_info.get("fps"),
                has_audio=video_info.get("has_audio", False),
                thumbnail_path=thumbnail_path,
                thumbnail_blur=thumbnail_blur,
                frame_sequence_dir=str(frame_info["dir"]) if frame_info else None,
                frame_count=frame_info["count"] if frame_info else 0,
                frame_interval_ms=self.FRAME_INTERVAL_MS,
                proxy_path=str(proxy_path) if proxy_path else None,
            )
            
        except Exception as e:
            logger.error(f"❌ 视频预处理失败: {source_path} - {e}")
            return MediaCacheInfo(
                id=cache_id,
                source_path=source_path,
                status=CacheStatus.ERROR,
                error_message=str(e),
            )
    
    async def process_image(self, source_path: str) -> MediaCacheInfo:
        """处理图片文件"""
        cache_id = self.get_cache_id(source_path)
        source = Path(source_path)
        
        if not source.exists():
            return MediaCacheInfo(
                id=cache_id,
                source_path=source_path,
                status=CacheStatus.ERROR,
                error_message=f"图片文件不存在: {source_path}",
            )
        
        try:
            # 1. 生成缩略图
            thumbnail_path = await self._generate_image_thumbnail(
                source_path, cache_id
            )
            
            # 2. 生成模糊占位图
            thumbnail_blur = None
            if thumbnail_path:
                thumbnail_blur = await self._generate_blur_placeholder(Path(thumbnail_path))
            
            # 3. 获取图片尺寸
            image_info = await self._get_image_info(source_path)
            
            logger.info(f"[OK] 图片预处理完成: {source.name}")
            
            return MediaCacheInfo(
                id=cache_id,
                source_path=source_path,
                status=CacheStatus.READY,
                width=image_info.get("width"),
                height=image_info.get("height"),
                thumbnail_path=thumbnail_path,
                thumbnail_blur=thumbnail_blur,
            )
            
        except Exception as e:
            logger.error(f"❌ 图片预处理失败: {source_path} - {e}")
            return MediaCacheInfo(
                id=cache_id,
                source_path=source_path,
                status=CacheStatus.ERROR,
                error_message=str(e),
            )
    
    async def _get_video_info(self, source_path: str) -> Dict[str, Any]:
        """使用 ffprobe 获取视频信息"""
        try:
            from backend.services.media.processors.ffmpeg_utils import get_video_info
            return get_video_info(source_path) or {}
        except Exception as e:
            logger.warning(f"获取视频信息失败: {e}")
            return {}
    
    async def _get_image_info(self, source_path: str) -> Dict[str, Any]:
        """获取图片信息"""
        try:
            from PIL import Image
            
            def get_info():
                with Image.open(source_path) as img:
                    return {"width": img.width, "height": img.height}
            
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, get_info)
        except Exception as e:
            logger.warning(f"获取图片信息失败: {e}")
            return {}
    
    async def _generate_video_thumbnail(
        self,
        source_path: str,
        cache_id: str,
        video_info: Dict[str, Any],
    ) -> Optional[str]:
        """
        生成视频封面缩略图
        
        ffmpeg 参数说明：
        -ss 0.1        : 跳到 0.1 秒（避免黑帧）
        -vframes 1     : 只提取 1 帧
        -vf scale=W:-1 : 缩放到指定宽度，高度自适应
        -q:v 2         : JPEG 质量 (1-31, 越小越好)
        """
        output_path = self.thumbnails_dir / f"{cache_id}.jpg"
        
        # 如果缩略图已存在，直接返回
        if output_path.exists():
            logger.debug(f"缩略图已存在: {output_path}")
            return str(output_path)
        
        # 计算跳转时间（取视频前 10% 或 0.5 秒，取较小值）
        duration = video_info.get("duration", 1)
        seek_time = min(0.5, duration * 0.1) if duration > 0 else 0.1
        
        cmd = [
            "ffmpeg", "-y",
            "-ss", str(seek_time),
            "-i", source_path,
            "-vframes", "1",
            "-vf", f"scale={self.THUMBNAIL_SIZE}:-1",
            "-q:v", "2",
            str(output_path)
        ]
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            _, stderr = await process.communicate()
            
            if process.returncode == 0 and output_path.exists():
                logger.debug(f"[OK] 视频缩略图已生成: {output_path}")
                return str(output_path)
            else:
                logger.warning(f"[WARN]️ 视频缩略图生成失败: {stderr.decode()[:200]}")
                return None
                
        except FileNotFoundError:
            logger.warning("[WARN]️ ffmpeg 未安装，跳过视频缩略图生成")
            return None
        except Exception as e:
            logger.warning(f"[WARN]️ 视频缩略图生成异常: {e}")
            return None
    
    async def _generate_image_thumbnail(
        self,
        source_path: str,
        cache_id: str,
    ) -> Optional[str]:
        """生成图片缩略图"""
        output_path = self.thumbnails_dir / f"{cache_id}.jpg"
        
        # 如果缩略图已存在，直接返回
        if output_path.exists():
            logger.debug(f"缩略图已存在: {output_path}")
            return str(output_path)
        
        try:
            from PIL import Image
            
            def create():
                with Image.open(source_path) as img:
                    # 转换为 RGB
                    if img.mode in ('RGBA', 'LA', 'P'):
                        bg = Image.new('RGB', img.size, (255, 255, 255))
                        if img.mode == 'P':
                            img = img.convert('RGBA')
                        if img.mode == 'RGBA':
                            bg.paste(img, mask=img.split()[-1])
                        else:
                            bg.paste(img)
                        img = bg
                    elif img.mode != 'RGB':
                        img = img.convert('RGB')
                    
                    # 缩放
                    if img.width > self.THUMBNAIL_SIZE:
                        ratio = self.THUMBNAIL_SIZE / img.width
                        new_size = (self.THUMBNAIL_SIZE, int(img.height * ratio))
                        img = img.resize(new_size, Image.Resampling.LANCZOS)
                    
                    img.save(output_path, "JPEG", quality=85)
            
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, create)
            
            if output_path.exists():
                logger.debug(f"[OK] 图片缩略图已生成: {output_path}")
                return str(output_path)
            return None
            
        except ImportError:
            logger.warning("[WARN]️ PIL 未安装，跳过图片缩略图生成")
            return None
        except Exception as e:
            logger.warning(f"[WARN]️ 图片缩略图生成失败: {e}")
            return None
    
    async def _generate_blur_placeholder(
        self,
        thumbnail_path: Path,
    ) -> Optional[str]:
        """生成 8x8 模糊占位图（base64）"""
        if not thumbnail_path or not thumbnail_path.exists():
            return None
        
        try:
            from PIL import Image
            
            def create():
                with Image.open(thumbnail_path) as img:
                    # 转换为 RGB
                    if img.mode != 'RGB':
                        img = img.convert('RGB')
                    
                    # 缩放到 8x8
                    tiny = img.resize((8, 8), Image.Resampling.LANCZOS)
                    
                    # 转为 base64
                    buffer = BytesIO()
                    tiny.save(buffer, format="JPEG", quality=60)
                    b64 = base64.b64encode(buffer.getvalue()).decode()
                    return f"data:image/jpeg;base64,{b64}"
            
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, create)
            
        except Exception as e:
            logger.warning(f"[WARN]️ 模糊占位图生成失败: {e}")
            return None
    
    async def _generate_frame_sequence(
        self,
        source_path: str,
        cache_id: str,
        video_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        生成帧序列（时间轴缩略图）
        
        每秒 1 帧，用于时间轴显示
        """
        frames_subdir = self.frames_dir / cache_id
        frames_subdir.mkdir(exist_ok=True)
        
        # 如果已存在帧序列，直接返回
        existing_frames = list(frames_subdir.glob("*.jpg"))
        if existing_frames:
            logger.debug(f"帧序列已存在: {cache_id}")
            return {
                "dir": frames_subdir,
                "count": len(existing_frames),
            }
        
        fps = 1.0 / (self.FRAME_INTERVAL_MS / 1000)  # 每秒几帧
        
        cmd = [
            "ffmpeg", "-y",
            "-i", source_path,
            "-vf", f"fps={fps},scale={self.FRAME_THUMBNAIL_SIZE}:-1",
            "-q:v", "5",
            str(frames_subdir / "%04d.jpg")
        ]
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            await process.communicate()
            
            # 统计生成的帧数
            frame_files = list(frames_subdir.glob("*.jpg"))
            frame_count = len(frame_files)
            
            logger.debug(f"[OK] 帧序列已生成: {cache_id}, 共 {frame_count} 帧")
            
            return {
                "dir": frames_subdir,
                "count": frame_count,
            }
            
        except FileNotFoundError:
            logger.warning("[WARN]️ ffmpeg 未安装，跳过帧序列生成")
            return {"dir": frames_subdir, "count": 0}
        except Exception as e:
            logger.warning(f"[WARN]️ 帧序列生成失败: {e}")
            return {"dir": frames_subdir, "count": 0}
    
    async def _generate_proxy(
        self,
        source_path: str,
        cache_id: str,
        video_info: Dict[str, Any],
    ) -> Optional[Path]:
        """
        生成代理视频（低分辨率，快速解码）
        
        用于大文件的流畅预览
        """
        output_path = self.proxy_dir / f"{cache_id}_proxy.mp4"
        
        # 如果代理已存在，直接返回
        if output_path.exists():
            logger.debug(f"代理视频已存在: {output_path}")
            return output_path
        
        src_width = video_info.get("width", 1920)
        src_height = video_info.get("height", 1080)
        
        # 计算目标尺寸
        if src_width > self.PROXY_MAX_WIDTH:
            ratio = self.PROXY_MAX_WIDTH / src_width
            target_w = self.PROXY_MAX_WIDTH
            target_h = int(src_height * ratio)
            # 确保是偶数
            target_h = target_h if target_h % 2 == 0 else target_h - 1
        else:
            target_w = src_width if src_width % 2 == 0 else src_width - 1
            target_h = src_height if src_height % 2 == 0 else src_height - 1
        
        cmd = [
            "ffmpeg", "-y",
            "-i", source_path,
            "-vf", f"scale={target_w}:{target_h}",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "28",
            "-c:a", "aac",
            "-b:a", "128k",
            "-movflags", "+faststart",
            str(output_path)
        ]
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            await process.communicate()
            
            if process.returncode == 0 and output_path.exists():
                logger.info(f"[OK] 代理视频已生成: {output_path}")
                return output_path
            
            return None
            
        except Exception as e:
            logger.warning(f"[WARN]️ 代理视频生成失败: {e}")
            return None
    
    def get_frame_path(self, cache_id: str, frame_index: int) -> Optional[Path]:
        """获取指定帧的路径"""
        frame_path = self.frames_dir / cache_id / f"{frame_index:04d}.jpg"
        return frame_path if frame_path.exists() else None
    
    def get_frames_for_range(
        self,
        cache_id: str,
        start_ms: int,
        end_ms: int,
    ) -> List[Path]:
        """获取时间范围内的所有帧路径"""
        frames_dir = self.frames_dir / cache_id
        if not frames_dir.exists():
            return []
        
        start_frame = start_ms // self.FRAME_INTERVAL_MS + 1
        end_frame = end_ms // self.FRAME_INTERVAL_MS + 1
        
        result = []
        for i in range(start_frame, end_frame + 1):
            frame_path = frames_dir / f"{i:04d}.jpg"
            if frame_path.exists():
                result.append(frame_path)
        
        return result
    
    def get_thumbnail_path(self, source_path: str) -> Optional[str]:
        """获取缩略图路径（如果存在）"""
        cache_id = self.get_cache_id(source_path)
        thumb_path = self.thumbnails_dir / f"{cache_id}.jpg"
        return str(thumb_path) if thumb_path.exists() else None
    
    def cleanup_cache(self, older_than_days: int = 30) -> int:
        """清理过期的缓存文件"""
        import time
        
        now = time.time()
        cutoff = now - (older_than_days * 24 * 60 * 60)
        deleted = 0
        
        for subdir in [self.thumbnails_dir, self.frames_dir, self.proxy_dir]:
            for file in subdir.rglob("*"):
                if file.is_file() and file.stat().st_mtime < cutoff:
                    file.unlink()
                    deleted += 1
        
        logger.info(f"🧹 已清理 {deleted} 个过期缓存文件")
        return deleted


# 全局实例（单例）
_preprocessor: Optional[MediaPreprocessor] = None


def get_media_preprocessor() -> MediaPreprocessor:
    """获取全局预处理器实例"""
    global _preprocessor
    if _preprocessor is None:
        _preprocessor = MediaPreprocessor()
    return _preprocessor


async def batch_ensure_thumbnails(
    clips: List[Dict[str, Any]],
    concurrent_limit: int = 5,
) -> Dict[str, Any]:
    """
    批量确保所有 clips 的缩略图存在
    
    Args:
        clips: clips 列表，每个 clip 需包含:
               - id: clip ID
               - source_url: 源文件路径
               - asset_type: 'video' 或 'image'
               - thumbnail_url: 现有缩略图（可为空）
        concurrent_limit: 并发处理数量
    
    Returns:
        {
            "processed": 处理数量,
            "failed": 失败数量,
            "results": {clip_id: thumbnail_path}
        }
    """
    preprocessor = get_media_preprocessor()
    
    results: Dict[str, Optional[str]] = {}
    processed = 0
    failed = 0
    
    # 筛选需要处理的 clips（没有缩略图的）
    clips_to_process = []
    for clip in clips:
        clip_id = clip.get("id")
        thumbnail_url = clip.get("thumbnail_url") or clip.get("thumbnailUrl")
        source_url = clip.get("source_url") or clip.get("sourceUrl")
        
        if not clip_id or not source_url:
            continue
        
        # 检查缩略图是否已存在
        if thumbnail_url:
            # 如果是相对路径或已有缩略图，检查文件是否存在
            if thumbnail_url.startswith("http") or Path(thumbnail_url).exists():
                results[clip_id] = thumbnail_url
                continue
        
        # 检查缓存中是否已有缩略图
        existing_thumb = preprocessor.get_thumbnail_path(source_url)
        if existing_thumb:
            results[clip_id] = existing_thumb
            continue
        
        clips_to_process.append(clip)
    
    logger.info(f"📦 批量预处理: 共 {len(clips)} 个 clips, "
                f"需处理 {len(clips_to_process)} 个")
    
    # 批量处理
    async def process_clip(clip: Dict[str, Any]) -> tuple:
        clip_id = clip.get("id")
        source_url = clip.get("source_url") or clip.get("sourceUrl")
        asset_type = clip.get("asset_type") or clip.get("assetType")
        
        try:
            if asset_type == "video":
                info = await preprocessor.process_video(source_url, generate_frames=False)
            else:
                info = await preprocessor.process_image(source_url)
            
            return (clip_id, info.thumbnail_path, None)
        except Exception as e:
            return (clip_id, None, str(e))
    
    # 并发处理
    semaphore = asyncio.Semaphore(concurrent_limit)
    
    async def limited_process(clip: Dict[str, Any]) -> tuple:
        async with semaphore:
            return await process_clip(clip)
    
    if clips_to_process:
        tasks = [limited_process(clip) for clip in clips_to_process]
        task_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in task_results:
            if isinstance(result, Exception):
                failed += 1
                continue
            
            clip_id, thumb_path, error = result
            if error:
                failed += 1
                logger.warning(f"[WARN]️ 处理失败 {clip_id}: {error}")
            else:
                processed += 1
                results[clip_id] = thumb_path
    
    logger.info(f"[OK] 批量预处理完成: 成功 {processed}, 失败 {failed}")
    
    return {
        "processed": processed,
        "failed": failed,
        "skipped": len(clips) - len(clips_to_process),
        "results": results,
    }
