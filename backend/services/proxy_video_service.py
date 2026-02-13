# -*- coding: utf-8 -*-
"""
代理视频服务

为剪辑预览生成优化的代理视频文件：
- 降低分辨率（1080p）
- 关键帧密集（0.5秒间隔）
- 快速编码（libx264 preset fast）
- 无 B 帧（便于精确 seek）

代理文件特点：
1. 文件更小，加载更快
2. 关键帧密集，seek 响应 < 100ms
3. 固定编码格式，兼容性好
"""

import os
import asyncio
import hashlib
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor

# 直接导入 ffmpeg_utils 模块，避免触发 processors/__init__.py 的所有导入
# （processors/__init__.py 导入了 image_processor 需要 PIL）
import subprocess
import json
import os
import shutil
from pathlib import Path


def _get_bin(name: str = "ffmpeg") -> str:
    """获取 ffmpeg/ffprobe 可执行文件路径"""
    ffmpeg_dir = os.environ.get("FFMPEG_DIR")
    if ffmpeg_dir:
        candidate = os.path.join(ffmpeg_dir, name)
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return shutil.which(name) or name


def check_ffmpeg() -> bool:
    """检查 FFmpeg 是否已安装"""
    ffmpeg_dir = os.environ.get("FFMPEG_DIR")
    if ffmpeg_dir:
        candidate = os.path.join(ffmpeg_dir, "ffmpeg")
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return True
    return shutil.which("ffmpeg") is not None

def get_video_info(input_path: str) -> dict:
    """获取视频信息"""
    try:
        cmd = [
            _get_bin("ffprobe"),
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            input_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode != 0:
            return {}
        
        data = json.loads(result.stdout)
        format_info = data.get("format", {})
        
        info = {
            "duration": float(format_info.get("duration", 0)),
            "width": None,
            "height": None,
        }
        
        for stream in data.get("streams", []):
            if stream.get("codec_type") == "video":
                info["width"] = stream.get("width")
                info["height"] = stream.get("height")
                info["video_codec"] = stream.get("codec_name")
                break
        
        return info
    except Exception:
        return {}

def run_ffmpeg(args: list, timeout: int = 600):
    """执行 FFmpeg 命令"""
    cmd = [_get_bin("ffmpeg"), "-y"] + args
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg 失败: {result.stderr}")
    return result

logger = logging.getLogger(__name__)


# ============================================================================
#                              配置
# ============================================================================

# 代理文件配置
PROXY_CONFIG = {
    "max_width": 1920,           # 最大宽度
    "max_height": 1080,          # 最大高度
    "video_codec": "libx264",    # 视频编码
    "audio_codec": "aac",        # 音频编码
    "audio_bitrate": "192k",     # 音频码率
    "preset": "fast",            # 编码速度（fast 平衡速度和质量）
    "crf": 23,                   # 质量（18-28，越小越好）
    "keyint": 15,                # 关键帧间隔（帧数，30fps 约 0.5 秒）
    "bframes": 0,                # B 帧数量（0 便于精确 seek）
}


# ============================================================================
#                              数据模型
# ============================================================================

@dataclass
class ProxyVideoInfo:
    """代理视频信息"""
    source_path: str              # 原始文件路径
    proxy_path: str               # 代理文件路径
    status: str                   # 状态: pending, generating, ready, error
    progress: float = 0.0         # 生成进度 (0-100)
    error_message: Optional[str] = None
    source_duration: Optional[float] = None
    source_size: Optional[int] = None
    proxy_size: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ============================================================================
#                              代理视频服务
# ============================================================================

class ProxyVideoService:
    """
    代理视频服务
    
    管理视频代理文件的生成和缓存：
    1. 按需生成代理文件
    2. 缓存已生成的代理
    3. 提供代理状态查询
    
    Example:
        service = ProxyVideoService("/path/to/proxy/cache")
        
        # 获取代理（如果不存在则生成）
        proxy_info = await service.get_or_create_proxy("/video.mp4")
        
        # 播放时使用 proxy_info.proxy_path
    """
    
    def __init__(self, cache_dir: str):
        """
        初始化代理视频服务
        
        Args:
            cache_dir: 代理文件缓存目录
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # 代理状态缓存
        self._proxy_cache: Dict[str, ProxyVideoInfo] = {}
        
        # 生成任务队列
        self._generating: Dict[str, asyncio.Task] = {}
        
        # 线程池（用于 FFmpeg 命令执行）
        self._executor = ThreadPoolExecutor(max_workers=2)
        
        # 检查 FFmpeg
        if not check_ffmpeg():
            logger.warning("FFmpeg 未安装，代理视频功能不可用")
    
    def _get_proxy_path(self, source_path: str) -> Path:
        """
        根据源文件路径计算代理文件路径
        
        使用源文件路径的 MD5 作为代理文件名，
        确保相同源文件映射到相同的代理文件。
        """
        # 计算源文件的唯一标识
        source_hash = hashlib.md5(source_path.encode()).hexdigest()[:16]
        source_name = Path(source_path).stem
        
        # 代理文件名: {原始名}_{hash}_proxy.mp4
        proxy_name = f"{source_name}_{source_hash}_proxy.mp4"
        return self.cache_dir / proxy_name
    
    def _needs_proxy(self, source_path: str) -> bool:
        """
        判断是否需要生成代理
        
        不需要代理的情况：
        1. 已经是小文件（< 50MB）
        2. 分辨率已经很低（<= 1080p）
        3. 已经是优化格式（H.264 + 密集关键帧）
        """
        # 获取视频信息
        info = get_video_info(source_path)
        if not info:
            return True  # 无法获取信息，生成代理以确保兼容
        
        # 检查文件大小
        file_size = os.path.getsize(source_path) if os.path.exists(source_path) else 0
        if file_size < 50 * 1024 * 1024:  # < 50MB
            # 小文件可能不需要代理
            width = info.get("width", 0)
            height = info.get("height", 0)
            
            # 如果分辨率也小，不需要代理
            if width <= 1920 and height <= 1080:
                codec = info.get("video_codec", "")
                # 如果是 H.264，可能不需要代理
                if codec in ["h264", "avc", "avc1"]:
                    return False
        
        return True
    
    async def get_proxy_status(self, source_path: str) -> ProxyVideoInfo:
        """
        获取代理文件状态
        
        Returns:
            ProxyVideoInfo 包含代理状态
        """
        proxy_path = self._get_proxy_path(source_path)
        
        # 检查缓存
        if source_path in self._proxy_cache:
            return self._proxy_cache[source_path]
        
        # 检查代理文件是否已存在
        if proxy_path.exists():
            info = ProxyVideoInfo(
                source_path=source_path,
                proxy_path=str(proxy_path),
                status="ready",
                progress=100.0,
                proxy_size=proxy_path.stat().st_size,
            )
            self._proxy_cache[source_path] = info
            return info
        
        # 代理不存在
        return ProxyVideoInfo(
            source_path=source_path,
            proxy_path=str(proxy_path),
            status="pending",
            progress=0.0,
        )
    
    async def get_or_create_proxy(
        self, 
        source_path: str,
        force: bool = False
    ) -> ProxyVideoInfo:
        """
        获取或创建代理文件
        
        Args:
            source_path: 源视频路径
            force: 是否强制重新生成
            
        Returns:
            ProxyVideoInfo
        """
        proxy_path = self._get_proxy_path(source_path)
        
        # 检查是否已经存在且有效
        if not force and proxy_path.exists():
            logger.info(f"使用已存在的代理: {proxy_path}")
            info = ProxyVideoInfo(
                source_path=source_path,
                proxy_path=str(proxy_path),
                status="ready",
                progress=100.0,
                proxy_size=proxy_path.stat().st_size,
            )
            self._proxy_cache[source_path] = info
            return info
        
        # 检查是否需要代理
        if not force and not self._needs_proxy(source_path):
            logger.info(f"视频不需要代理，直接使用原文件: {source_path}")
            info = ProxyVideoInfo(
                source_path=source_path,
                proxy_path=source_path,  # 直接使用原文件
                status="ready",
                progress=100.0,
            )
            self._proxy_cache[source_path] = info
            return info
        
        # 检查是否正在生成
        if source_path in self._generating:
            task = self._generating[source_path]
            if not task.done():
                logger.info(f"代理正在生成中: {source_path}")
                return await task
        
        # 开始生成
        logger.info(f"开始生成代理: {source_path} -> {proxy_path}")
        task = asyncio.create_task(self._generate_proxy(source_path, proxy_path))
        self._generating[source_path] = task
        
        try:
            result = await task
            return result
        finally:
            # 清理任务
            if source_path in self._generating:
                del self._generating[source_path]
    
    async def _generate_proxy(
        self, 
        source_path: str, 
        proxy_path: Path
    ) -> ProxyVideoInfo:
        """
        生成代理文件
        """
        # 更新状态
        info = ProxyVideoInfo(
            source_path=source_path,
            proxy_path=str(proxy_path),
            status="generating",
            progress=0.0,
        )
        self._proxy_cache[source_path] = info
        
        try:
            # 获取源视频信息
            video_info = get_video_info(source_path)
            if video_info:
                info.source_duration = video_info.get("duration")
                info.source_size = os.path.getsize(source_path)
            
            # 计算目标分辨率
            target_width = PROXY_CONFIG["max_width"]
            target_height = PROXY_CONFIG["max_height"]
            
            if video_info:
                src_width = video_info.get("width", 1920)
                src_height = video_info.get("height", 1080)
                
                # 保持宽高比
                if src_width > target_width or src_height > target_height:
                    ratio_w = target_width / src_width
                    ratio_h = target_height / src_height
                    ratio = min(ratio_w, ratio_h)
                    
                    target_width = int(src_width * ratio)
                    target_height = int(src_height * ratio)
                else:
                    # 不需要缩放
                    target_width = src_width
                    target_height = src_height
                
                # 确保是偶数
                target_width = target_width if target_width % 2 == 0 else target_width - 1
                target_height = target_height if target_height % 2 == 0 else target_height - 1
            
            # 构建 FFmpeg 参数
            # 关键优化参数：
            # -g 15: 关键帧间隔（30fps 约 0.5 秒）
            # -bf 0: 无 B 帧，便于精确 seek
            # -movflags +faststart: MP4 优化，便于流式播放
            args = [
                "-i", source_path,
                "-vf", f"scale={target_width}:{target_height}",
                "-c:v", PROXY_CONFIG["video_codec"],
                "-preset", PROXY_CONFIG["preset"],
                "-crf", str(PROXY_CONFIG["crf"]),
                "-g", str(PROXY_CONFIG["keyint"]),
                "-bf", str(PROXY_CONFIG["bframes"]),
                "-c:a", PROXY_CONFIG["audio_codec"],
                "-b:a", PROXY_CONFIG["audio_bitrate"],
                "-movflags", "+faststart",
                str(proxy_path),
            ]
            
            # 在线程池中执行 FFmpeg
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                self._executor,
                lambda: run_ffmpeg(args, timeout=3600)  # 1 小时超时
            )
            
            # 更新状态
            info.status = "ready"
            info.progress = 100.0
            info.proxy_size = proxy_path.stat().st_size
            
            logger.info(f"代理生成完成: {proxy_path} ({info.proxy_size / 1024 / 1024:.1f}MB)")
            
            return info
            
        except Exception as e:
            logger.error(f"代理生成失败: {e}")
            info.status = "error"
            info.error_message = str(e)
            return info
    
    async def generate_proxies_batch(
        self, 
        source_paths: List[str]
    ) -> Dict[str, ProxyVideoInfo]:
        """
        批量生成代理文件
        
        Args:
            source_paths: 源视频路径列表
            
        Returns:
            {source_path: ProxyVideoInfo} 字典
        """
        tasks = []
        for path in source_paths:
            task = self.get_or_create_proxy(path)
            tasks.append((path, task))
        
        results = {}
        for path, task in tasks:
            try:
                info = await task
                results[path] = info
            except Exception as e:
                logger.error(f"生成代理失败 {path}: {e}")
                results[path] = ProxyVideoInfo(
                    source_path=path,
                    proxy_path="",
                    status="error",
                    error_message=str(e),
                )
        
        return results
    
    def clear_cache(self, max_age_days: int = 7) -> int:
        """
        清理过期的代理缓存
        
        Args:
            max_age_days: 最大保留天数
            
        Returns:
            删除的文件数量
        """
        import time
        
        max_age_seconds = max_age_days * 24 * 3600
        current_time = time.time()
        deleted = 0
        
        for proxy_file in self.cache_dir.glob("*_proxy.mp4"):
            file_age = current_time - proxy_file.stat().st_mtime
            if file_age > max_age_seconds:
                try:
                    proxy_file.unlink()
                    deleted += 1
                    logger.info(f"删除过期代理: {proxy_file}")
                except Exception as e:
                    logger.warning(f"删除代理失败: {e}")
        
        # 清理内存缓存
        self._proxy_cache.clear()
        
        return deleted
    
    def get_cache_size(self) -> int:
        """
        获取缓存目录大小（字节）
        """
        total = 0
        for proxy_file in self.cache_dir.glob("*_proxy.mp4"):
            total += proxy_file.stat().st_size
        return total


# ============================================================================
#                              全局实例
# ============================================================================

_proxy_service: Optional[ProxyVideoService] = None


def get_proxy_service(cache_dir: Optional[str] = None) -> ProxyVideoService:
    """
    获取代理视频服务单例
    """
    global _proxy_service
    
    if _proxy_service is None:
        if cache_dir is None:
            cache_dir = "output/proxy_cache"
        _proxy_service = ProxyVideoService(cache_dir)
    
    return _proxy_service
