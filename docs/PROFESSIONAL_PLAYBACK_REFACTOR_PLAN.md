# 专业级播放引擎重构方案

## 目录
1. [问题总结](#一问题总结)
2. [架构设计](#二架构设计)
3. [后端改造](#三后端改造)
4. [前端改造](#四前端改造)
5. [详细改动点](#五详细改动点)
6. [实施计划](#六实施计划)

---

## 一、问题总结

### 当前问题
1. 预加载时机过晚（进入页面后才开始）
2. 预加载是阻塞式的（等待前5个片段全部完成）
3. 视频加载判定过严（依赖 canplaythrough）
4. 缺乏代理/缩略图回退机制
5. 单线程阻塞加载
6. 没有帧级缓存
7. 没有智能预加载优先级
8. 没有加载取消机制

### 目标
达到专业级剪辑软件水准：
- 进入页面**立即可用**，无明显加载等待
- 播放流畅无卡顿
- 切换片段无延迟
- 内存占用可控

---

## 二、架构设计

### 2.1 整体架构

```
┌────────────────────────────────────────────────────────────────────┐
│                           前端架构                                  │
├────────────────────────────────────────────────────────────────────┤
│                                                                    │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐         │
│  │ AssetManager │───▶│ FrameCache   │───▶│ CanvasRender │         │
│  │  (资源管理)   │    │  (帧缓存)     │    │  (渲染层)     │         │
│  └──────────────┘    └──────────────┘    └──────────────┘         │
│         │                   ▲                                      │
│         ▼                   │                                      │
│  ┌──────────────┐    ┌──────────────┐                             │
│  │ ProxyLoader  │    │ FrameDecoder │ ◀─── Web Worker             │
│  │  (代理加载)   │    │  (帧解码器)   │                             │
│  └──────────────┘    └──────────────┘                             │
│         │                   ▲                                      │
│         ▼                   │                                      │
│  ┌──────────────────────────────────┐                             │
│  │        PreloadScheduler          │                             │
│  │    (智能预加载调度器)              │                             │
│  └──────────────────────────────────┘                             │
│                                                                    │
└────────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌────────────────────────────────────────────────────────────────────┐
│                           后端架构                                  │
├────────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐         │
│  │ ProxyService │    │ ThumbnailSvc │    │ FileServer   │         │
│  │  (代理生成)   │    │  (缩略图服务) │    │ (文件服务)    │         │
│  └──────────────┘    └──────────────┘    └──────────────┘         │
│         │                   │                   │                  │
│         └───────────────────┴───────────────────┘                  │
│                             │                                      │
│                    ┌────────▼────────┐                            │
│                    │  FFmpeg 处理器   │                            │
│                    └─────────────────┘                            │
└────────────────────────────────────────────────────────────────────┘
```

### 2.2 核心设计原则

1. **缩略图优先**：任何时候都能立即显示缩略图
2. **渐进式加载**：缩略图 → 低分辨率帧 → 高分辨率帧
3. **后台解码**：使用 Web Worker 避免阻塞主线程
4. **智能预加载**：基于播放方向和优先级
5. **帧级缓存**：缓存已解码的 ImageBitmap
6. **可取消加载**：seek 时取消旧请求

### 2.3 资源层级

```
层级1: 缩略图 (thumbnail) - 最快，项目打开时就有
       └── 来源: 后端已生成的缩略图
       └── 用途: 即时占位显示

层级2: 代理帧 (proxy frame) - 较快，低分辨率
       └── 来源: 后端生成的 360p/480p 代理视频
       └── 用途: 编辑时预览

层级3: 原始帧 (source frame) - 最慢，高分辨率
       └── 来源: 原始视频文件
       └── 用途: 导出时使用
```

---

## 三、后端改造

### 3.1 新增代理视频生成服务

#### 文件：`backend/services/proxy_generator.py`

```python
"""
代理视频生成服务

功能：
1. 为视频生成低分辨率代理文件
2. 为视频生成缩略图序列
3. 支持批量处理
"""

import os
import asyncio
import subprocess
from pathlib import Path
from typing import Optional, List
from dataclasses import dataclass

@dataclass
class ProxyConfig:
    """代理配置"""
    resolution: str = "480p"  # 360p, 480p, 720p
    quality: int = 23         # CRF 值，越小质量越高
    format: str = "mp4"       # 输出格式
    
RESOLUTION_MAP = {
    "360p": (640, 360),
    "480p": (854, 480),
    "720p": (1280, 720),
}

class ProxyGenerator:
    """代理视频生成器"""
    
    def __init__(self, output_dir: str):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    async def generate_proxy(
        self,
        source_path: str,
        config: Optional[ProxyConfig] = None
    ) -> Optional[str]:
        """
        生成代理视频
        
        Args:
            source_path: 原始视频路径
            config: 代理配置
            
        Returns:
            代理文件路径，失败返回 None
        """
        config = config or ProxyConfig()
        source = Path(source_path)
        
        if not source.exists():
            return None
        
        # 代理文件路径
        proxy_name = f"{source.stem}_proxy_{config.resolution}.mp4"
        proxy_path = self.output_dir / proxy_name
        
        # 如果已存在，直接返回
        if proxy_path.exists():
            return str(proxy_path)
        
        # FFmpeg 命令
        width, height = RESOLUTION_MAP.get(config.resolution, (854, 480))
        
        cmd = [
            "ffmpeg", "-y",
            "-i", str(source),
            "-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", str(config.quality),
            "-c:a", "aac",
            "-b:a", "128k",
            "-movflags", "+faststart",  # 关键：支持流式播放
            str(proxy_path)
        ]
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE
            )
            _, stderr = await process.communicate()
            
            if process.returncode == 0:
                return str(proxy_path)
            else:
                print(f"代理生成失败: {stderr.decode()}")
                return None
        except Exception as e:
            print(f"代理生成异常: {e}")
            return None
    
    async def generate_thumbnail_sequence(
        self,
        source_path: str,
        interval_seconds: float = 1.0,
        width: int = 160
    ) -> List[str]:
        """
        生成缩略图序列（用于时间轴悬浮预览）
        
        Args:
            source_path: 原始视频路径
            interval_seconds: 缩略图间隔（秒）
            width: 缩略图宽度
            
        Returns:
            缩略图路径列表
        """
        source = Path(source_path)
        if not source.exists():
            return []
        
        # 缩略图目录
        thumb_dir = self.output_dir / f"{source.stem}_thumbs"
        thumb_dir.mkdir(parents=True, exist_ok=True)
        
        # FFmpeg 命令
        cmd = [
            "ffmpeg", "-y",
            "-i", str(source),
            "-vf", f"fps=1/{interval_seconds},scale={width}:-1",
            "-q:v", "5",
            str(thumb_dir / "thumb_%04d.jpg")
        ]
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE
            )
            await process.communicate()
            
            if process.returncode == 0:
                return sorted([str(p) for p in thumb_dir.glob("thumb_*.jpg")])
            return []
        except Exception:
            return []

    async def get_or_create_proxy(
        self,
        source_path: str,
        config: Optional[ProxyConfig] = None
    ) -> dict:
        """
        获取或创建代理文件
        
        Returns:
            {
                "source": 原始路径,
                "proxy": 代理路径（可能为 None）,
                "thumbnail": 缩略图路径,
                "status": "ready" | "generating" | "failed"
            }
        """
        source = Path(source_path)
        
        # 检查是否已有代理
        config = config or ProxyConfig()
        proxy_name = f"{source.stem}_proxy_{config.resolution}.mp4"
        proxy_path = self.output_dir / proxy_name
        
        result = {
            "source": str(source),
            "proxy": None,
            "thumbnail": None,
            "status": "ready"
        }
        
        if proxy_path.exists():
            result["proxy"] = str(proxy_path)
        else:
            # 后台生成
            result["status"] = "generating"
            asyncio.create_task(self.generate_proxy(source_path, config))
        
        return result
```

### 3.2 新增代理 API 端点

#### 文件：`backend/api/proxy.py`

```python
"""
代理视频 API

端点：
- GET /api/proxy/video?path=xxx - 获取代理视频
- POST /api/proxy/generate - 批量生成代理
- GET /api/proxy/status?path=xxx - 查询生成状态
"""

from fastapi import APIRouter, Query, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse
from pathlib import Path
import os

from ..services.proxy_generator import ProxyGenerator, ProxyConfig

router = APIRouter(prefix="/proxy", tags=["代理服务"])

# 代理生成器实例
_proxy_generator: ProxyGenerator | None = None

def get_proxy_generator() -> ProxyGenerator:
    global _proxy_generator
    if _proxy_generator is None:
        output_dir = os.environ.get("PROXY_OUTPUT_DIR", "./output/proxies")
        _proxy_generator = ProxyGenerator(output_dir)
    return _proxy_generator


@router.get("/video", summary="获取代理视频")
async def get_proxy_video(
    path: str = Query(..., description="原始视频路径"),
    resolution: str = Query("480p", description="代理分辨率"),
):
    """
    获取代理视频
    
    如果代理不存在，返回原始视频并在后台生成代理
    """
    generator = get_proxy_generator()
    config = ProxyConfig(resolution=resolution)
    
    result = await generator.get_or_create_proxy(path, config)
    
    if result["proxy"] and Path(result["proxy"]).exists():
        return FileResponse(
            result["proxy"],
            media_type="video/mp4",
            headers={
                "Accept-Ranges": "bytes",
                "Cache-Control": "public, max-age=86400",
                "X-Proxy-Status": "ready",
            }
        )
    else:
        # 返回原始视频
        if Path(path).exists():
            return FileResponse(
                path,
                headers={
                    "Accept-Ranges": "bytes",
                    "X-Proxy-Status": result["status"],
                }
            )
        return JSONResponse(
            status_code=404,
            content={"error": "视频不存在"}
        )


@router.post("/generate", summary="批量生成代理")
async def batch_generate_proxies(
    paths: list[str],
    resolution: str = "480p",
    background_tasks: BackgroundTasks = None,
):
    """
    批量生成代理视频（后台执行）
    """
    generator = get_proxy_generator()
    config = ProxyConfig(resolution=resolution)
    
    async def generate_all():
        for path in paths:
            await generator.generate_proxy(path, config)
    
    background_tasks.add_task(generate_all)
    
    return {
        "success": True,
        "message": f"开始生成 {len(paths)} 个代理视频",
        "count": len(paths)
    }


@router.get("/status", summary="查询代理状态")
async def get_proxy_status(
    path: str = Query(..., description="原始视频路径"),
    resolution: str = Query("480p", description="代理分辨率"),
):
    """
    查询代理视频生成状态
    """
    generator = get_proxy_generator()
    config = ProxyConfig(resolution=resolution)
    result = await generator.get_or_create_proxy(path, config)
    
    return {
        "source": result["source"],
        "proxy": result["proxy"],
        "status": result["status"],
        "ready": result["proxy"] is not None
    }
```

### 3.3 优化文件服务（已完成）

`backend/api/files.py` 已添加 Range 请求支持。

---

## 四、前端改造

### 4.1 新增资源管理器

#### 文件：`frontend/src/pages/.../EditorTab/engine/AssetManager.ts`

```typescript
/**
 * AssetManager - 资源管理器
 * 
 * 职责：
 * 1. 管理所有素材资源
 * 2. 协调缩略图、代理、原始资源的加载
 * 3. 提供统一的资源获取接口
 */

import { TimelineClip } from './TimelineController';

// ========== 常量 ==========
const THUMBNAIL_CACHE_SIZE = 100;
const PROXY_CACHE_SIZE = 20;

// ========== 类型 ==========

export interface AssetInfo {
  clipId: string;
  assetType: 'image' | 'video';
  
  // 三层资源
  thumbnailUrl: string;         // 缩略图（立即可用）
  proxyUrl?: string;            // 代理视频（快速加载）
  sourceUrl: string;            // 原始资源
  
  // 加载状态
  thumbnailLoaded: boolean;
  proxyLoaded: boolean;
  sourceLoaded: boolean;
  
  // 缓存的资源
  thumbnailBitmap?: ImageBitmap;
  proxyElement?: HTMLVideoElement;
  sourceElement?: HTMLVideoElement;
}

export type AssetLoadCallback = (clipId: string, level: 'thumbnail' | 'proxy' | 'source') => void;

export interface AssetManagerConfig {
  proxyResolution?: '360p' | '480p' | '720p';
  onAssetReady?: AssetLoadCallback;
  onAssetError?: (clipId: string, error: Error) => void;
}

// ========== AssetManager ==========

export class AssetManager {
  private assets: Map<string, AssetInfo> = new Map();
  private config: AssetManagerConfig;
  
  // 加载队列
  private loadingQueue: Set<string> = new Set();
  private proxyLoadingQueue: Set<string> = new Set();
  
  // 回调
  private onAssetReady?: AssetLoadCallback;
  private onAssetError?: (clipId: string, error: Error) => void;
  
  constructor(config: AssetManagerConfig = {}) {
    this.config = config;
    this.onAssetReady = config.onAssetReady;
    this.onAssetError = config.onAssetError;
  }
  
  // ========== 资源注册 ==========
  
  /**
   * 注册素材资源
   */
  registerClip(clip: TimelineClip): void {
    if (this.assets.has(clip.id)) return;
    
    const info: AssetInfo = {
      clipId: clip.id,
      assetType: clip.assetType,
      thumbnailUrl: clip.thumbnailUrl,
      proxyUrl: this.buildProxyUrl(clip),
      sourceUrl: clip.sourceUrl,
      thumbnailLoaded: false,
      proxyLoaded: false,
      sourceLoaded: false,
    };
    
    this.assets.set(clip.id, info);
    
    // 立即加载缩略图（最高优先级）
    this.loadThumbnail(clip.id);
  }
  
  /**
   * 批量注册
   */
  registerClips(clips: TimelineClip[]): void {
    clips.forEach(clip => this.registerClip(clip));
  }
  
  // ========== 资源获取 ==========
  
  /**
   * 获取可用的最佳资源
   * 
   * 返回优先级：source > proxy > thumbnail
   * 但会立即返回已加载的最佳资源
   */
  getBestAvailable(clipId: string): {
    type: 'thumbnail' | 'proxy' | 'source' | 'none';
    bitmap?: ImageBitmap;
    video?: HTMLVideoElement;
  } {
    const info = this.assets.get(clipId);
    if (!info) return { type: 'none' };
    
    // 视频：优先返回高层级
    if (info.assetType === 'video') {
      if (info.sourceLoaded && info.sourceElement) {
        return { type: 'source', video: info.sourceElement };
      }
      if (info.proxyLoaded && info.proxyElement) {
        return { type: 'proxy', video: info.proxyElement };
      }
      if (info.thumbnailLoaded && info.thumbnailBitmap) {
        return { type: 'thumbnail', bitmap: info.thumbnailBitmap };
      }
    }
    
    // 图片：直接返回
    if (info.assetType === 'image') {
      if (info.thumbnailLoaded && info.thumbnailBitmap) {
        return { type: 'thumbnail', bitmap: info.thumbnailBitmap };
      }
    }
    
    return { type: 'none' };
  }
  
  /**
   * 检查资源是否已就绪
   */
  isReady(clipId: string): boolean {
    const info = this.assets.get(clipId);
    if (!info) return false;
    
    // 有任何一层就绪即可
    return info.thumbnailLoaded || info.proxyLoaded || info.sourceLoaded;
  }
  
  /**
   * 获取加载级别
   */
  getLoadLevel(clipId: string): 'none' | 'thumbnail' | 'proxy' | 'source' {
    const info = this.assets.get(clipId);
    if (!info) return 'none';
    
    if (info.sourceLoaded) return 'source';
    if (info.proxyLoaded) return 'proxy';
    if (info.thumbnailLoaded) return 'thumbnail';
    return 'none';
  }
  
  // ========== 加载控制 ==========
  
  /**
   * 预加载到指定级别
   */
  async preloadToLevel(
    clipId: string,
    level: 'thumbnail' | 'proxy' | 'source'
  ): Promise<boolean> {
    const info = this.assets.get(clipId);
    if (!info) return false;
    
    switch (level) {
      case 'thumbnail':
        return this.loadThumbnail(clipId);
      case 'proxy':
        await this.loadThumbnail(clipId);
        return this.loadProxy(clipId);
      case 'source':
        await this.loadThumbnail(clipId);
        await this.loadProxy(clipId);
        return this.loadSource(clipId);
    }
  }
  
  /**
   * 优先加载指定片段
   */
  prioritize(clipId: string): void {
    // 将片段移到队列最前面
    // 具体实现依赖队列结构
  }
  
  /**
   * 取消加载（用于 seek 时取消旧请求）
   */
  cancelLoading(clipId: string): void {
    this.loadingQueue.delete(clipId);
    this.proxyLoadingQueue.delete(clipId);
  }
  
  // ========== 私有方法 ==========
  
  private buildProxyUrl(clip: TimelineClip): string | undefined {
    if (clip.assetType !== 'video') return undefined;
    
    const resolution = this.config.proxyResolution || '480p';
    const encodedPath = encodeURIComponent(clip.sourceUrl.replace(/.*path=/, ''));
    return `/api/proxy/video?path=${encodedPath}&resolution=${resolution}`;
  }
  
  private async loadThumbnail(clipId: string): Promise<boolean> {
    const info = this.assets.get(clipId);
    if (!info || info.thumbnailLoaded) return true;
    if (this.loadingQueue.has(`thumb:${clipId}`)) return false;
    
    this.loadingQueue.add(`thumb:${clipId}`);
    
    try {
      const response = await fetch(info.thumbnailUrl);
      const blob = await response.blob();
      const bitmap = await createImageBitmap(blob);
      
      info.thumbnailBitmap = bitmap;
      info.thumbnailLoaded = true;
      
      this.onAssetReady?.(clipId, 'thumbnail');
      return true;
    } catch (error) {
      console.warn('[AssetManager] 缩略图加载失败:', clipId, error);
      return false;
    } finally {
      this.loadingQueue.delete(`thumb:${clipId}`);
    }
  }
  
  private async loadProxy(clipId: string): Promise<boolean> {
    const info = this.assets.get(clipId);
    if (!info || !info.proxyUrl || info.proxyLoaded) return true;
    if (info.assetType !== 'video') return true;
    if (this.proxyLoadingQueue.has(clipId)) return false;
    
    this.proxyLoadingQueue.add(clipId);
    
    try {
      const video = document.createElement('video');
      video.preload = 'auto';
      video.muted = true;
      video.playsInline = true;
      video.crossOrigin = 'anonymous';
      video.src = info.proxyUrl;
      
      await new Promise<void>((resolve, reject) => {
        const timeout = setTimeout(() => reject(new Error('超时')), 10000);
        
        video.addEventListener('canplay', () => {
          clearTimeout(timeout);
          resolve();
        }, { once: true });
        
        video.addEventListener('error', () => {
          clearTimeout(timeout);
          reject(new Error('加载失败'));
        }, { once: true });
        
        video.load();
      });
      
      info.proxyElement = video;
      info.proxyLoaded = true;
      
      this.onAssetReady?.(clipId, 'proxy');
      return true;
    } catch (error) {
      console.warn('[AssetManager] 代理加载失败:', clipId, error);
      return false;
    } finally {
      this.proxyLoadingQueue.delete(clipId);
    }
  }
  
  private async loadSource(clipId: string): Promise<boolean> {
    const info = this.assets.get(clipId);
    if (!info || info.sourceLoaded) return true;
    if (info.assetType !== 'video') return true;
    
    try {
      const video = document.createElement('video');
      video.preload = 'auto';
      video.muted = true;
      video.playsInline = true;
      video.crossOrigin = 'anonymous';
      video.src = info.sourceUrl;
      
      await new Promise<void>((resolve, reject) => {
        const timeout = setTimeout(() => reject(new Error('超时')), 30000);
        
        video.addEventListener('canplay', () => {
          clearTimeout(timeout);
          resolve();
        }, { once: true });
        
        video.addEventListener('error', () => {
          clearTimeout(timeout);
          reject(new Error('加载失败'));
        }, { once: true });
        
        video.load();
      });
      
      info.sourceElement = video;
      info.sourceLoaded = true;
      
      this.onAssetReady?.(clipId, 'source');
      return true;
    } catch (error) {
      console.warn('[AssetManager] 原始资源加载失败:', clipId, error);
      return false;
    }
  }
  
  // ========== 清理 ==========
  
  destroy(): void {
    for (const info of this.assets.values()) {
      info.thumbnailBitmap?.close();
      if (info.proxyElement) {
        info.proxyElement.pause();
        info.proxyElement.src = '';
      }
      if (info.sourceElement) {
        info.sourceElement.pause();
        info.sourceElement.src = '';
      }
    }
    this.assets.clear();
    this.loadingQueue.clear();
    this.proxyLoadingQueue.clear();
  }
}

export function createAssetManager(config?: AssetManagerConfig): AssetManager {
  return new AssetManager(config);
}
```

### 4.2 新增智能预加载调度器

#### 文件：`frontend/src/pages/.../EditorTab/engine/PreloadScheduler.ts`

```typescript
/**
 * PreloadScheduler - 智能预加载调度器
 * 
 * 职责：
 * 1. 根据播放状态和位置智能预加载
 * 2. 管理优先级队列
 * 3. 控制并发数量
 * 4. 支持取消和重新调度
 */

import { TimelineClip } from './TimelineController';
import { AssetManager } from './AssetManager';

// ========== 常量 ==========

// 优先级（数字越小优先级越高）
const PRIORITY = {
  CURRENT: 0,         // 当前播放的片段
  NEXT: 1,            // 下一个片段
  VISIBLE: 2,         // 时间轴可见区域的片段
  NEARBY: 3,          // 附近的片段
  BACKGROUND: 4,      // 后台预加载
} as const;

// 预加载配置
const CONFIG = {
  MAX_CONCURRENT: 3,           // 最大并发数
  LOOK_AHEAD_COUNT: 5,         // 向前预加载数量
  LOOK_BEHIND_COUNT: 2,        // 向后预加载数量
  VISIBLE_BUFFER_MS: 30000,    // 可见区域缓冲（30秒）
};

// ========== 类型 ==========

interface PreloadTask {
  clipId: string;
  priority: number;
  targetLevel: 'thumbnail' | 'proxy' | 'source';
  status: 'pending' | 'loading' | 'done' | 'failed' | 'cancelled';
  abortController?: AbortController;
}

interface SchedulerState {
  currentClipId: string | null;
  currentTimeMs: number;
  isPlaying: boolean;
  playDirection: 1 | -1;  // 1=正向, -1=倒放
  visibleStartMs: number;
  visibleEndMs: number;
}

// ========== PreloadScheduler ==========

export class PreloadScheduler {
  private assetManager: AssetManager;
  private clips: TimelineClip[] = [];
  private state: SchedulerState = {
    currentClipId: null,
    currentTimeMs: 0,
    isPlaying: false,
    playDirection: 1,
    visibleStartMs: 0,
    visibleEndMs: 30000,
  };
  
  private taskQueue: Map<string, PreloadTask> = new Map();
  private activeLoads: Set<string> = new Set();
  private isProcessing: boolean = false;
  
  constructor(assetManager: AssetManager) {
    this.assetManager = assetManager;
  }
  
  // ========== 状态更新 ==========
  
  /**
   * 设置片段列表
   */
  setClips(clips: TimelineClip[]): void {
    this.clips = clips;
    
    // 注册到 AssetManager
    this.assetManager.registerClips(clips);
    
    // 重新调度
    this.reschedule();
  }
  
  /**
   * 更新播放状态
   */
  updatePlaybackState(
    currentTimeMs: number,
    isPlaying: boolean,
    currentClipId?: string
  ): void {
    const prevClipId = this.state.currentClipId;
    
    this.state.currentTimeMs = currentTimeMs;
    this.state.isPlaying = isPlaying;
    this.state.currentClipId = currentClipId || null;
    
    // 如果切换了片段，重新调度
    if (currentClipId !== prevClipId) {
      this.reschedule();
    }
  }
  
  /**
   * 更新可见区域
   */
  updateVisibleRange(startMs: number, endMs: number): void {
    this.state.visibleStartMs = startMs;
    this.state.visibleEndMs = endMs;
    
    // 重新调度可见区域
    this.scheduleVisibleClips();
  }
  
  /**
   * Seek 时调用
   */
  onSeek(timeMs: number): void {
    // 取消当前加载（除了缩略图）
    this.cancelNonEssentialLoads();
    
    // 更新状态
    this.state.currentTimeMs = timeMs;
    
    // 立即调度新位置
    this.reschedule();
  }
  
  // ========== 调度逻辑 ==========
  
  /**
   * 重新调度所有预加载任务
   */
  private reschedule(): void {
    // 清除低优先级任务
    this.clearLowPriorityTasks();
    
    const currentIndex = this.findClipIndexAtTime(this.state.currentTimeMs);
    if (currentIndex === -1) return;
    
    // 1. 当前片段 - 最高优先级
    const currentClip = this.clips[currentIndex];
    this.addTask(currentClip.id, PRIORITY.CURRENT, 'proxy');
    
    // 2. 下一个片段
    if (currentIndex + 1 < this.clips.length) {
      const nextClip = this.clips[currentIndex + 1];
      this.addTask(nextClip.id, PRIORITY.NEXT, 'proxy');
    }
    
    // 3. 向前预加载（基于播放方向）
    const direction = this.state.playDirection;
    for (let i = 1; i <= CONFIG.LOOK_AHEAD_COUNT; i++) {
      const index = currentIndex + (i * direction);
      if (index >= 0 && index < this.clips.length) {
        this.addTask(this.clips[index].id, PRIORITY.NEARBY, 'thumbnail');
      }
    }
    
    // 4. 向后预加载
    for (let i = 1; i <= CONFIG.LOOK_BEHIND_COUNT; i++) {
      const index = currentIndex - (i * direction);
      if (index >= 0 && index < this.clips.length) {
        this.addTask(this.clips[index].id, PRIORITY.NEARBY, 'thumbnail');
      }
    }
    
    // 开始处理
    this.processQueue();
  }
  
  /**
   * 调度可见区域的片段
   */
  private scheduleVisibleClips(): void {
    const { visibleStartMs, visibleEndMs } = this.state;
    
    for (const clip of this.clips) {
      const clipStartMs = clip.startTime / 1000;
      const clipEndMs = (clip.startTime + clip.duration) / 1000;
      
      // 检查是否在可见范围内
      if (clipEndMs >= visibleStartMs && clipStartMs <= visibleEndMs) {
        this.addTask(clip.id, PRIORITY.VISIBLE, 'thumbnail');
      }
    }
    
    this.processQueue();
  }
  
  // ========== 任务管理 ==========
  
  private addTask(
    clipId: string,
    priority: number,
    targetLevel: 'thumbnail' | 'proxy' | 'source'
  ): void {
    // 检查是否已加载到目标级别
    const currentLevel = this.assetManager.getLoadLevel(clipId);
    const levelOrder = ['none', 'thumbnail', 'proxy', 'source'];
    if (levelOrder.indexOf(currentLevel) >= levelOrder.indexOf(targetLevel)) {
      return;
    }
    
    const existing = this.taskQueue.get(clipId);
    if (existing) {
      // 更新到更高优先级
      if (priority < existing.priority) {
        existing.priority = priority;
      }
      // 更新到更高层级
      if (levelOrder.indexOf(targetLevel) > levelOrder.indexOf(existing.targetLevel)) {
        existing.targetLevel = targetLevel;
      }
      return;
    }
    
    this.taskQueue.set(clipId, {
      clipId,
      priority,
      targetLevel,
      status: 'pending',
    });
  }
  
  private async processQueue(): Promise<void> {
    if (this.isProcessing) return;
    this.isProcessing = true;
    
    try {
      while (this.taskQueue.size > 0 && this.activeLoads.size < CONFIG.MAX_CONCURRENT) {
        // 获取最高优先级任务
        const task = this.getHighestPriorityTask();
        if (!task) break;
        
        // 标记为加载中
        task.status = 'loading';
        this.activeLoads.add(task.clipId);
        
        // 异步加载
        this.loadTask(task).finally(() => {
          this.activeLoads.delete(task.clipId);
          this.taskQueue.delete(task.clipId);
          
          // 继续处理队列
          if (this.taskQueue.size > 0) {
            this.processQueue();
          }
        });
      }
    } finally {
      this.isProcessing = false;
    }
  }
  
  private getHighestPriorityTask(): PreloadTask | null {
    let highest: PreloadTask | null = null;
    
    for (const task of this.taskQueue.values()) {
      if (task.status !== 'pending') continue;
      if (!highest || task.priority < highest.priority) {
        highest = task;
      }
    }
    
    return highest;
  }
  
  private async loadTask(task: PreloadTask): Promise<void> {
    try {
      await this.assetManager.preloadToLevel(task.clipId, task.targetLevel);
      task.status = 'done';
    } catch (error) {
      task.status = 'failed';
      console.warn('[PreloadScheduler] 加载失败:', task.clipId, error);
    }
  }
  
  private clearLowPriorityTasks(): void {
    for (const [clipId, task] of this.taskQueue) {
      if (task.status === 'pending' && task.priority >= PRIORITY.BACKGROUND) {
        this.taskQueue.delete(clipId);
      }
    }
  }
  
  private cancelNonEssentialLoads(): void {
    for (const task of this.taskQueue.values()) {
      if (task.priority > PRIORITY.NEXT && task.abortController) {
        task.abortController.abort();
        task.status = 'cancelled';
      }
    }
  }
  
  // ========== 工具方法 ==========
  
  private findClipIndexAtTime(timeMs: number): number {
    const timeMicros = timeMs * 1000;
    
    for (let i = 0; i < this.clips.length; i++) {
      const clip = this.clips[i];
      const clipEnd = clip.startTime + clip.duration;
      
      if (timeMicros >= clip.startTime && timeMicros < clipEnd) {
        return i;
      }
    }
    
    return this.clips.length > 0 ? 0 : -1;
  }
  
  // ========== 清理 ==========
  
  destroy(): void {
    this.taskQueue.clear();
    this.activeLoads.clear();
    this.clips = [];
  }
}

export function createPreloadScheduler(assetManager: AssetManager): PreloadScheduler {
  return new PreloadScheduler(assetManager);
}
```

### 4.3 新增帧缓存

#### 文件：`frontend/src/pages/.../EditorTab/engine/FrameCache.ts`

```typescript
/**
 * FrameCache - 帧级缓存
 * 
 * 职责：
 * 1. 缓存已解码的视频帧（ImageBitmap）
 * 2. 基于时间和空间的 LRU 淘汰
 * 3. 提供快速帧查找
 */

// ========== 常量 ==========
const DEFAULT_MAX_FRAMES = 300;  // 约 10 秒 @ 30fps
const FRAME_DURATION_MS = 1000 / 30;

// ========== 类型 ==========

interface CachedFrame {
  clipId: string;
  frameIndex: number;      // 帧在片段内的索引
  timeMs: number;          // 时间轴时间
  bitmap: ImageBitmap;
  lastAccess: number;
}

// ========== FrameCache ==========

export class FrameCache {
  private cache: Map<string, CachedFrame> = new Map();
  private maxFrames: number;
  
  constructor(maxFrames: number = DEFAULT_MAX_FRAMES) {
    this.maxFrames = maxFrames;
  }
  
  // ========== 缓存操作 ==========
  
  /**
   * 生成缓存 key
   */
  private makeKey(clipId: string, frameIndex: number): string {
    return `${clipId}:${frameIndex}`;
  }
  
  /**
   * 添加帧到缓存
   */
  put(clipId: string, frameIndex: number, timeMs: number, bitmap: ImageBitmap): void {
    const key = this.makeKey(clipId, frameIndex);
    
    // 淘汰旧帧
    while (this.cache.size >= this.maxFrames) {
      this.evictLRU();
    }
    
    this.cache.set(key, {
      clipId,
      frameIndex,
      timeMs,
      bitmap,
      lastAccess: Date.now(),
    });
  }
  
  /**
   * 获取缓存的帧
   */
  get(clipId: string, frameIndex: number): ImageBitmap | null {
    const key = this.makeKey(clipId, frameIndex);
    const frame = this.cache.get(key);
    
    if (frame) {
      frame.lastAccess = Date.now();
      return frame.bitmap;
    }
    
    return null;
  }
  
  /**
   * 检查帧是否已缓存
   */
  has(clipId: string, frameIndex: number): boolean {
    return this.cache.has(this.makeKey(clipId, frameIndex));
  }
  
  /**
   * 获取时间附近的缓存帧
   * 用于快速回退到最近的缓存帧
   */
  getNearest(clipId: string, targetFrameIndex: number): CachedFrame | null {
    let nearest: CachedFrame | null = null;
    let minDistance = Infinity;
    
    for (const frame of this.cache.values()) {
      if (frame.clipId !== clipId) continue;
      
      const distance = Math.abs(frame.frameIndex - targetFrameIndex);
      if (distance < minDistance) {
        minDistance = distance;
        nearest = frame;
      }
    }
    
    return nearest;
  }
  
  /**
   * 获取片段的所有缓存帧索引
   */
  getFrameIndices(clipId: string): number[] {
    const indices: number[] = [];
    
    for (const frame of this.cache.values()) {
      if (frame.clipId === clipId) {
        indices.push(frame.frameIndex);
      }
    }
    
    return indices.sort((a, b) => a - b);
  }
  
  // ========== 清理 ==========
  
  /**
   * 清除指定片段的缓存
   */
  clearClip(clipId: string): void {
    for (const [key, frame] of this.cache) {
      if (frame.clipId === clipId) {
        frame.bitmap.close();
        this.cache.delete(key);
      }
    }
  }
  
  /**
   * 淘汰最少使用的帧
   */
  private evictLRU(): void {
    let oldest: string | null = null;
    let oldestTime = Infinity;
    
    for (const [key, frame] of this.cache) {
      if (frame.lastAccess < oldestTime) {
        oldestTime = frame.lastAccess;
        oldest = key;
      }
    }
    
    if (oldest) {
      const frame = this.cache.get(oldest);
      frame?.bitmap.close();
      this.cache.delete(oldest);
    }
  }
  
  /**
   * 清空所有缓存
   */
  clear(): void {
    for (const frame of this.cache.values()) {
      frame.bitmap.close();
    }
    this.cache.clear();
  }
  
  /**
   * 销毁
   */
  destroy(): void {
    this.clear();
  }
  
  // ========== 统计 ==========
  
  get size(): number {
    return this.cache.size;
  }
  
  getStats(): { total: number; byClip: Map<string, number> } {
    const byClip = new Map<string, number>();
    
    for (const frame of this.cache.values()) {
      const count = byClip.get(frame.clipId) || 0;
      byClip.set(frame.clipId, count + 1);
    }
    
    return { total: this.cache.size, byClip };
  }
}

export function createFrameCache(maxFrames?: number): FrameCache {
  return new FrameCache(maxFrames);
}
```

### 4.4 重构 CanvasPlaybackEngine

#### 文件修改：`CanvasPlaybackEngine.ts`

**关键改动：**

```typescript
// 导入新模块
import { AssetManager, createAssetManager } from './AssetManager';
import { PreloadScheduler, createPreloadScheduler } from './PreloadScheduler';
import { FrameCache, createFrameCache } from './FrameCache';

export class CanvasPlaybackEngine {
  // 新增组件
  private assetManager: AssetManager;
  private scheduler: PreloadScheduler;
  private frameCache: FrameCache;
  
  constructor(config?: CanvasPlaybackEngineConfig) {
    // ... 现有代码 ...
    
    // 创建资源管理器
    this.assetManager = createAssetManager({
      onAssetReady: this.onAssetReady.bind(this),
      onAssetError: this.onAssetError.bind(this),
    });
    
    // 创建调度器
    this.scheduler = createPreloadScheduler(this.assetManager);
    
    // 创建帧缓存
    this.frameCache = createFrameCache(300);
    
    // 如果有初始 clips，立即注册
    if (config?.clips) {
      this.loadClips(config.clips);
    }
  }
  
  loadClips(clips: TimelineClip[]): void {
    this.clips = clips;
    this.timeline.setClips(clips);
    
    // 注册到调度器（会自动开始预加载）
    this.scheduler.setClips(clips);
    
    // 更新状态 - 不再阻塞等待
    this.state.isInitializing = false;  // 立即可用
    this.state.totalClipsCount = clips.length;
    
    // 渲染首帧（使用缩略图）
    this.updateCurrentClip();
    this.renderCurrentFrame();
  }
  
  private renderCurrentFrame(): void {
    const currentClip = this.state.currentClip;
    if (!currentClip) {
      this.renderer.renderEmpty('添加素材到轨道开始预览');
      return;
    }
    
    // 获取最佳可用资源
    const resource = this.assetManager.getBestAvailable(currentClip.id);
    
    switch (resource.type) {
      case 'source':
      case 'proxy':
        // 视频帧
        if (resource.video) {
          this.renderer.renderVideoFrame(resource.video);
          this.state.isBuffering = false;
        }
        break;
        
      case 'thumbnail':
        // 缩略图（回退方案）
        if (resource.bitmap) {
          this.renderer.renderImage(resource.bitmap);
          // 仍然标记为 buffering（等待更高层级）
          this.state.isBuffering = this.state.isPlaying;
        }
        break;
        
      case 'none':
        // 什么都没有
        this.renderer.renderLoading();
        this.state.isBuffering = true;
        break;
    }
  }
  
  private onAssetReady(clipId: string, level: 'thumbnail' | 'proxy' | 'source'): void {
    // 如果是当前片段，立即渲染
    if (clipId === this.state.currentClip?.id) {
      this.renderCurrentFrame();
      this.notifyStateChange();
    }
    
    // 更新加载进度
    this.updateLoadProgress();
  }
}
```

---

## 五、详细改动点

### 5.1 后端改动清单

| 序号 | 文件 | 改动类型 | 描述 |
|------|------|---------|------|
| B1 | `backend/services/proxy_generator.py` | 新增 | 代理视频生成服务 |
| B2 | `backend/api/proxy.py` | 新增 | 代理视频 API |
| B3 | `backend/api/__init__.py` | 修改 | 注册 proxy 路由 |
| B4 | `backend/api/files.py` | 已完成 | Range 请求支持 |
| B5 | `backend/services/jianying_draft_adapter.py` | 修改 | 返回代理 URL |

### 5.2 前端改动清单

| 序号 | 文件 | 改动类型 | 描述 |
|------|------|---------|------|
| F1 | `engine/AssetManager.ts` | 新增 | 资源管理器 |
| F2 | `engine/PreloadScheduler.ts` | 新增 | 智能预加载调度器 |
| F3 | `engine/FrameCache.ts` | 新增 | 帧级缓存 |
| F4 | `engine/CanvasPlaybackEngine.ts` | 重构 | 集成新架构 |
| F5 | `engine/VideoDecoderPool.ts` | 删除 | 被 AssetManager 替代 |
| F6 | `engine/ImageLoaderPool.ts` | 删除 | 被 AssetManager 替代 |
| F7 | `context/CanvasPlaybackContext.tsx` | 修改 | 简化，移除加载等待 |
| F8 | `components/CanvasPlayer.tsx` | 修改 | 移除加载状态阻塞 |
| F9 | `engine/index.ts` | 修改 | 更新导出 |

### 5.3 关键改动详情

#### F4: CanvasPlaybackEngine.ts 改动

```diff
// 移除的代码
- private videoPool: VideoDecoderPool;
- private imagePool: ImageLoaderPool;
- private preloadQueue: PreloadTask[] = [];
- private isPreloading: boolean = false;
- private loadedClipIds: Set<string> = new Set();

// 新增的代码
+ private assetManager: AssetManager;
+ private scheduler: PreloadScheduler;
+ private frameCache: FrameCache;

// loadClips 改动
loadClips(clips: TimelineClip[]): void {
-   // 重置加载状态
-   this.loadedClipIds.clear();
-   this.initialLoadComplete = false;
-   this.state.isInitializing = true;
-   
-   // 开始预加载（同步等待首屏）
-   this.startPreloading();
    
+   // 注册到调度器（会自动开始预加载）
+   this.scheduler.setClips(clips);
+   
+   // 不再阻塞 - 立即可用
+   this.state.isInitializing = false;
}

// renderCurrentFrame 改动
private renderCurrentFrame(): void {
-   const video = this.videoPool.getVideoElement(currentClip.id);
-   if (video && video.readyState >= 2) {
-     this.renderer.renderVideoFrame(video);
-   } else {
-     this.renderer.renderLoading();
-   }

+   const resource = this.assetManager.getBestAvailable(currentClip.id);
+   switch (resource.type) {
+     case 'source':
+     case 'proxy':
+       this.renderer.renderVideoFrame(resource.video!);
+       break;
+     case 'thumbnail':
+       this.renderer.renderImage(resource.bitmap!);  // 回退到缩略图
+       break;
+     default:
+       this.renderer.renderLoading();
+   }
}
```

#### F7: CanvasPlaybackContext.tsx 改动

```diff
export function CanvasPlaybackProvider({ children, clips, initialTimeMs = 0 }: Props) {
  // 移除初始化等待逻辑
- const [state, setState] = useState<CanvasPlaybackState>({
-   ...initialState,
-   isInitializing: true,  // 不再需要
- });
  
+ const [state, setState] = useState<CanvasPlaybackState>(initialState);
  
  // Engine 创建后立即可用
  useEffect(() => {
    const engine = createCanvasPlaybackEngine({ clips, initialTimeMs });
    engineRef.current = engine;
    
    // 订阅状态变化
    const unsubscribe = engine.onStateChange(setState);
    
    return () => {
      unsubscribe();
      engine.destroy();
    };
  }, []);  // 只在挂载时创建
}
```

#### F8: CanvasPlayer.tsx 改动

```diff
export default function CanvasPlayer({ selectedAsset }: CanvasPlayerProps) {
  // 移除初始化加载界面
- {!isAssetMode && isInitializing && totalClipsCount > 0 && (
-   <div className="absolute inset-0 flex flex-col items-center justify-center bg-black/80">
-     <Loader2 className="w-10 h-10 animate-spin text-cyan-400 mb-4" />
-     <p className="text-white/70 text-sm mb-2">正在加载素材...</p>
-   </div>
- )}

  // Canvas 始终显示，缩略图作为即时占位
+ // 不再有全屏加载遮罩
+ // 仅在播放时显示小型 buffering 指示器
}
```

---

## 六、实施计划

### 阶段 1：后端代理服务（1-2 天）

1. 实现 `proxy_generator.py`
2. 实现 `api/proxy.py`
3. 注册路由
4. 测试代理生成

### 阶段 2：前端资源管理（2-3 天）

1. 实现 `AssetManager.ts`
2. 实现 `PreloadScheduler.ts`
3. 实现 `FrameCache.ts`
4. 单元测试

### 阶段 3：引擎重构（2 天）

1. 重构 `CanvasPlaybackEngine.ts`
2. 删除 `VideoDecoderPool.ts` 和 `ImageLoaderPool.ts`
3. 更新 `CanvasPlaybackContext.tsx`
4. 更新 `CanvasPlayer.tsx`

### 阶段 4：集成测试（1 天）

1. 端到端测试
2. 性能测试
3. 边界情况测试

### 阶段 5：优化（持续）

1. Web Worker 解码
2. WebCodecs API 支持
3. 内存优化

---

## 附录：专业软件对比

| 功能 | 重构前 | 重构后 | Premiere Pro |
|------|--------|--------|--------------|
| 进入页面时间 | 5-15秒 | <1秒 | <1秒 |
| 缩略图显示 | 需等待 | 立即 | 立即 |
| 播放启动 | 可能卡顿 | 流畅 | 流畅 |
| 切换片段 | 可能卡顿 | 流畅 | 流畅 |
| Seek 响应 | 慢 | 快 | 即时 |
| 内存占用 | 不可控 | 可控 | 可控 |
| 代理支持 | ❌ | ✅ | ✅ |
| 帧缓存 | ❌ | ✅ | ✅ |
| 智能预加载 | ❌ | ✅ | ✅ |

---

是否需要我开始按照这个方案进行实施？
