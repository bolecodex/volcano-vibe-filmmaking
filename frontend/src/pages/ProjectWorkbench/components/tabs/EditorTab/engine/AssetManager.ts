/**
 * AssetManager - 资源管理器 (专业级)
 * 
 * 核心职责：
 * 1. 管理所有素材资源（三层：缩略图/代理/原始）
 * 2. 提供统一的资源获取接口
 * 3. 支持渐进式加载（先显示缩略图，再替换为高清）
 * 4. 与后端代理服务集成
 * 
 * 设计原则：
 * - 缩略图优先：任何时候都能立即显示缩略图
 * - 渐进式加载：缩略图 → 代理 → 原始
 * - 无阻塞：立即返回已有资源，后台加载更高层级
 */

import { TimelineClip } from './TimelineController';

// ========== 常量 ==========
const THUMBNAIL_CACHE_SIZE = 100;
const PROXY_CACHE_SIZE = 20;
const SOURCE_CACHE_SIZE = 10;
const LOAD_TIMEOUT_MS = 10000;

// ========== 类型 ==========

export type AssetLevel = 'none' | 'thumbnail' | 'proxy' | 'source';

export interface AssetInfo {
  clipId: string;
  assetType: 'image' | 'video';
  
  // 三层资源 URL
  thumbnailUrl: string;
  proxyUrl: string;
  sourceUrl: string;
  
  // 加载状态
  thumbnailLoaded: boolean;
  proxyLoaded: boolean;
  sourceLoaded: boolean;
  
  // 缓存的资源
  thumbnailImage?: HTMLImageElement;  // 新增：Image 元素（立即可用）
  thumbnailBitmap?: ImageBitmap;      // ImageBitmap（异步创建）
  proxyElement?: HTMLVideoElement;
  sourceElement?: HTMLVideoElement;
  
  // 最后访问时间（用于 LRU）
  lastAccess: number;
}

export interface BestResource {
  level: AssetLevel;
  bitmap?: ImageBitmap;
  image?: HTMLImageElement;  // 新增：支持 Image 元素
  video?: HTMLVideoElement;
}

export type AssetReadyCallback = (clipId: string, level: AssetLevel) => void;
export type AssetErrorCallback = (clipId: string, error: Error) => void;

export interface AssetManagerConfig {
  proxyResolution?: '360p' | '480p' | '720p';
  onAssetReady?: AssetReadyCallback;
  onAssetError?: AssetErrorCallback;
}

// ========== AssetManager ==========

export class AssetManager {
  private assets: Map<string, AssetInfo> = new Map();
  private config: AssetManagerConfig;
  
  // 加载状态
  private thumbnailLoading: Set<string> = new Set();
  private proxyLoading: Set<string> = new Set();
  private sourceLoading: Set<string> = new Set();
  
  // 隐藏视频容器
  private videoContainer: HTMLDivElement;
  
  // 回调
  private onAssetReady?: AssetReadyCallback;
  private onAssetError?: AssetErrorCallback;
  
  // 销毁标志
  private isDestroyed: boolean = false;
  
  constructor(config: AssetManagerConfig = {}) {
    this.config = config;
    this.onAssetReady = config.onAssetReady;
    this.onAssetError = config.onAssetError;
    
    // 创建隐藏的视频容器
    this.videoContainer = document.createElement('div');
    this.videoContainer.style.cssText = `
      position: fixed;
      top: -9999px;
      left: -9999px;
      width: 1px;
      height: 1px;
      overflow: hidden;
      pointer-events: none;
      visibility: hidden;
    `;
    this.videoContainer.setAttribute('data-asset-manager', 'true');
    document.body.appendChild(this.videoContainer);
    
    console.log('[AssetManager] 初始化');
  }
  
  // ========== 资源注册 ==========
  
  /**
   * 注册素材资源
   */
  registerClip(clip: TimelineClip): void {
    if (this.isDestroyed) return;
    if (this.assets.has(clip.id)) return;
    
    const info: AssetInfo = {
      clipId: clip.id,
      assetType: clip.assetType,
      thumbnailUrl: clip.thumbnailUrl || '',
      proxyUrl: this.buildProxyUrl(clip),
      sourceUrl: clip.sourceUrl || '',
      thumbnailLoaded: false,
      proxyLoaded: false,
      sourceLoaded: false,
      lastAccess: Date.now(),
    };
    
    this.assets.set(clip.id, info);
    
    // 立即加载缩略图（不等待）
    this.loadThumbnailAsync(clip.id);
  }
  
  /**
   * 批量注册
   */
  registerClips(clips: TimelineClip[]): void {
    for (const clip of clips) {
      this.registerClip(clip);
    }
  }
  
  /**
   * 取消注册
   */
  unregisterClip(clipId: string): void {
    const info = this.assets.get(clipId);
    if (!info) return;
    
    // 清理资源
    info.thumbnailBitmap?.close();
    info.thumbnailImage = undefined;  // 清理 Image 引用
    if (info.proxyElement) {
      info.proxyElement.pause();
      info.proxyElement.src = '';
      info.proxyElement.remove();
    }
    if (info.sourceElement) {
      info.sourceElement.pause();
      info.sourceElement.src = '';
      info.sourceElement.remove();
    }
    
    this.assets.delete(clipId);
    this.thumbnailLoading.delete(clipId);
    this.proxyLoading.delete(clipId);
    this.sourceLoading.delete(clipId);
  }
  
  // ========== 资源获取 ==========
  
  /**
   * 获取最佳可用资源（同步，立即返回）
   * 
   * 优先级：source > proxy > thumbnail (Image优先于ImageBitmap)
   */
  getBestAvailable(clipId: string): BestResource {
    const info = this.assets.get(clipId);
    if (!info) return { level: 'none' };
    
    // 更新访问时间
    info.lastAccess = Date.now();
    
    // 视频类型
    if (info.assetType === 'video') {
      // 优先返回原始视频（如果已加载且有帧可用）
      if (info.sourceLoaded && info.sourceElement && info.sourceElement.readyState >= 2) {
        return { level: 'source', video: info.sourceElement };
      }
      // 次选代理视频
      if (info.proxyLoaded && info.proxyElement && info.proxyElement.readyState >= 2) {
        return { level: 'proxy', video: info.proxyElement };
      }
      // 回退到缩略图：优先使用 Image（即使还在加载中）
      if (info.thumbnailImage) {
        return { level: 'thumbnail', image: info.thumbnailImage };
      }
      // 其次使用 ImageBitmap
      if (info.thumbnailLoaded && info.thumbnailBitmap) {
        return { level: 'thumbnail', bitmap: info.thumbnailBitmap };
      }
    }
    
    // 图片类型
    if (info.assetType === 'image') {
      // 优先使用 Image（即使还在加载中）
      if (info.thumbnailImage) {
        return { level: 'thumbnail', image: info.thumbnailImage };
      }
      // 其次使用 ImageBitmap
      if (info.thumbnailLoaded && info.thumbnailBitmap) {
        return { level: 'thumbnail', bitmap: info.thumbnailBitmap };
      }
    }
    
    return { level: 'none' };
  }
  
  /**
   * 获取视频元素（用于音频播放）
   */
  getVideoElement(clipId: string): HTMLVideoElement | null {
    const info = this.assets.get(clipId);
    if (!info || info.assetType !== 'video') return null;
    
    // 优先返回高层级
    if (info.sourceElement && info.sourceElement.readyState >= 2) {
      return info.sourceElement;
    }
    if (info.proxyElement && info.proxyElement.readyState >= 2) {
      return info.proxyElement;
    }
    
    return null;
  }
  
  /**
   * 检查资源是否已就绪
   */
  isReady(clipId: string): boolean {
    const info = this.assets.get(clipId);
    if (!info) return false;
    
    return info.thumbnailLoaded || info.proxyLoaded || info.sourceLoaded;
  }
  
  /**
   * 获取当前加载级别
   */
  getLoadLevel(clipId: string): AssetLevel {
    const info = this.assets.get(clipId);
    if (!info) return 'none';
    
    if (info.sourceLoaded) return 'source';
    if (info.proxyLoaded) return 'proxy';
    if (info.thumbnailLoaded) return 'thumbnail';
    return 'none';
  }
  
  /**
   * 检查是否正在加载
   */
  isLoading(clipId: string): boolean {
    return this.thumbnailLoading.has(clipId) || 
           this.proxyLoading.has(clipId) || 
           this.sourceLoading.has(clipId);
  }
  
  // ========== 加载控制 ==========
  
  /**
   * 请求加载到指定级别（异步，不阻塞）
   */
  requestLoad(clipId: string, targetLevel: AssetLevel): void {
    if (this.isDestroyed) return;
    
    const info = this.assets.get(clipId);
    if (!info) return;
    
    switch (targetLevel) {
      case 'thumbnail':
        this.loadThumbnailAsync(clipId);
        break;
      case 'proxy':
        this.loadThumbnailAsync(clipId);
        this.loadProxyAsync(clipId);
        break;
      case 'source':
        this.loadThumbnailAsync(clipId);
        this.loadProxyAsync(clipId);
        this.loadSourceAsync(clipId);
        break;
    }
  }
  
  /**
   * 优先加载指定片段（提高优先级）
   */
  prioritize(clipId: string): void {
    const info = this.assets.get(clipId);
    if (!info) return;
    
    // 如果还没有代理/原始，立即开始加载
    if (!info.proxyLoaded && info.assetType === 'video') {
      this.loadProxyAsync(clipId);
    }
  }
  
  /**
   * 取消加载（释放资源）
   */
  cancelLoading(clipId: string): void {
    this.thumbnailLoading.delete(clipId);
    this.proxyLoading.delete(clipId);
    this.sourceLoading.delete(clipId);
  }
  
  // ========== 视频控制 ==========
  
  /**
   * 播放视频
   */
  playVideo(clipId: string): void {
    const video = this.getVideoElement(clipId);
    if (video) {
      video.play().catch(() => {});
    }
  }
  
  /**
   * 暂停视频
   */
  pauseVideo(clipId: string): void {
    const info = this.assets.get(clipId);
    if (!info) return;
    
    info.proxyElement?.pause();
    info.sourceElement?.pause();
  }
  
  /**
   * 暂停所有视频
   */
  pauseAllVideos(): void {
    for (const info of this.assets.values()) {
      info.proxyElement?.pause();
      info.sourceElement?.pause();
    }
  }
  
  /**
   * Seek 视频（同步，不等待帧就绪）
   */
  seekVideo(clipId: string, timeSeconds: number): void {
    const video = this.getVideoElement(clipId);
    if (video && video.readyState >= 1) {
      video.currentTime = Math.max(0, Math.min(timeSeconds, video.duration || 0));
    }
  }
  
  /**
   * Seek 视频并等待帧就绪（异步）
   * 解决：video.currentTime 设置后帧数据异步更新的问题
   * @returns Promise<boolean> - seek 是否成功
   */
  seekVideoAndWait(clipId: string, timeSeconds: number): Promise<boolean> {
    const info = this.assets.get(clipId);
    if (!info) return Promise.resolve(false);
    
    // 获取可用的视频元素（优先 proxy，不严格要求 readyState >= 2）
    const video = info.proxyElement || info.sourceElement;
    if (!video || video.readyState < 1) return Promise.resolve(false);
    
    const duration = video.duration || 0;
    if (!duration || !isFinite(duration)) return Promise.resolve(false);
    
    const targetTime = Math.max(0, Math.min(timeSeconds, duration - 0.01));
    
    // 如果时间差很小，不需要 seek
    if (Math.abs(video.currentTime - targetTime) < 0.05) {
      return Promise.resolve(true);
    }
    
    return new Promise((resolve) => {
      let resolved = false;
      
      const onSeeked = () => {
        if (resolved) return;
        resolved = true;
        video.removeEventListener('seeked', onSeeked);
        resolve(true);
      };
      
      video.addEventListener('seeked', onSeeked, { once: true });
      video.currentTime = targetTime;
      
      // 超时保护（500ms）
      setTimeout(() => {
        if (!resolved) {
          resolved = true;
          video.removeEventListener('seeked', onSeeked);
          resolve(false);
        }
      }, 500);
    });
  }
  
  /**
   * 获取视频元素（宽松版，用于 seek 操作）
   * 不严格要求 readyState >= 2
   */
  getVideoElementForSeek(clipId: string): HTMLVideoElement | null {
    const info = this.assets.get(clipId);
    if (!info || info.assetType !== 'video') return null;
    
    // 优先返回高层级，但只要求 readyState >= 1
    if (info.sourceElement && info.sourceElement.readyState >= 1) {
      return info.sourceElement;
    }
    if (info.proxyElement && info.proxyElement.readyState >= 1) {
      return info.proxyElement;
    }
    
    return null;
  }
  
  /**
   * 设置音量
   */
  setVolume(volume: number): void {
    const clampedVolume = Math.max(0, Math.min(1, volume));
    
    for (const info of this.assets.values()) {
      if (info.proxyElement) info.proxyElement.volume = clampedVolume;
      if (info.sourceElement) info.sourceElement.volume = clampedVolume;
    }
  }
  
  /**
   * 设置静音
   */
  setMuted(muted: boolean): void {
    for (const info of this.assets.values()) {
      if (info.proxyElement) info.proxyElement.muted = muted;
      if (info.sourceElement) info.sourceElement.muted = muted;
    }
  }
  
  // ========== 统计 ==========
  
  /**
   * 获取已加载的片段数量
   */
  getLoadedCount(): { thumbnail: number; proxy: number; source: number; total: number } {
    let thumbnail = 0, proxy = 0, source = 0;
    
    for (const info of this.assets.values()) {
      if (info.thumbnailLoaded) thumbnail++;
      if (info.proxyLoaded) proxy++;
      if (info.sourceLoaded) source++;
    }
    
    return { thumbnail, proxy, source, total: this.assets.size };
  }
  
  // ========== 清理 ==========
  
  /**
   * LRU 驱逐（释放内存）
   */
  private evictLRU(cacheType: 'proxy' | 'source'): void {
    const maxSize = cacheType === 'proxy' ? PROXY_CACHE_SIZE : SOURCE_CACHE_SIZE;
    
    // 统计当前数量
    let count = 0;
    for (const info of this.assets.values()) {
      if (cacheType === 'proxy' && info.proxyLoaded) count++;
      if (cacheType === 'source' && info.sourceLoaded) count++;
    }
    
    if (count <= maxSize) return;
    
    // 按访问时间排序
    const sorted = Array.from(this.assets.entries())
      .filter(([_, info]) => {
        if (cacheType === 'proxy') return info.proxyLoaded;
        if (cacheType === 'source') return info.sourceLoaded;
        return false;
      })
      .sort((a, b) => a[1].lastAccess - b[1].lastAccess);
    
    // 驱逐最老的
    const toEvict = sorted.slice(0, count - maxSize);
    for (const [clipId, info] of toEvict) {
      if (cacheType === 'proxy' && info.proxyElement) {
        info.proxyElement.pause();
        info.proxyElement.src = '';
        info.proxyElement.remove();
        info.proxyElement = undefined;
        info.proxyLoaded = false;
        console.log('[AssetManager] 驱逐代理:', clipId);
      }
      if (cacheType === 'source' && info.sourceElement) {
        info.sourceElement.pause();
        info.sourceElement.src = '';
        info.sourceElement.remove();
        info.sourceElement = undefined;
        info.sourceLoaded = false;
        console.log('[AssetManager] 驱逐原始:', clipId);
      }
    }
  }
  
  /**
   * 销毁
   */
  destroy(): void {
    if (this.isDestroyed) return;
    this.isDestroyed = true;
    
    // 清理所有资源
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
    
    // 移除容器
    try {
      if (this.videoContainer.parentNode) {
        this.videoContainer.parentNode.removeChild(this.videoContainer);
      }
    } catch (e) {
      // ignore
    }
    
    // 清理回调
    this.onAssetReady = undefined;
    this.onAssetError = undefined;
    
    console.log('[AssetManager] 销毁');
  }
  
  // ========== 私有方法 ==========
  
  /**
   * 构建代理视频 URL
   */
  private buildProxyUrl(clip: TimelineClip): string {
    if (clip.assetType !== 'video') return '';
    if (!clip.sourceUrl) return '';
    
    // 从 sourceUrl 提取本地路径
    // 格式：/api/files/serve?path=xxx
    const match = clip.sourceUrl.match(/path=([^&]+)/);
    if (!match) return clip.sourceUrl;
    
    const localPath = decodeURIComponent(match[1]);
    const resolution = this.config.proxyResolution || '480p';
    
    return `/api/proxy/video?path=${encodeURIComponent(localPath)}&resolution=${resolution}`;
  }
  
  /**
   * 异步加载缩略图
   * 
   * 策略：立即保存 Image 引用，允许同步渲染
   * ImageBitmap 异步创建，完成后替换（可选）
   */
  private loadThumbnailAsync(clipId: string): void {
    const info = this.assets.get(clipId);
    if (!info || this.thumbnailLoading.has(clipId)) return;
    if (!info.thumbnailUrl) return;
    
    // 如果已经有 Image，不需要重新加载
    if (info.thumbnailImage) return;
    
    this.thumbnailLoading.add(clipId);
    
    const img = new Image();
    img.crossOrigin = 'anonymous';
    
    // 立即保存 Image 引用，允许立即渲染（即使还在加载中）
    const currentInfo = this.assets.get(clipId);
    if (currentInfo) {
      currentInfo.thumbnailImage = img;
      // 标记为已加载（Image 对象已创建，可以立即使用）
      currentInfo.thumbnailLoaded = true;
      // 立即通知（允许渲染器使用 Image）
      this.onAssetReady?.(clipId, 'thumbnail');
    }
    
    img.onload = async () => {
      if (this.isDestroyed) return;
      this.thumbnailLoading.delete(clipId);
      
      // Image 已加载完成，现在可以创建 ImageBitmap（可选优化）
      try {
        const bitmap = await createImageBitmap(img);
        const currentInfo = this.assets.get(clipId);
        if (currentInfo) {
          // 保存 ImageBitmap（用于高性能渲染）
          currentInfo.thumbnailBitmap = bitmap;
          // 再次通知（ImageBitmap 已就绪）
          this.onAssetReady?.(clipId, 'thumbnail');
        }
      } catch (e) {
        console.warn('[AssetManager] 创建 ImageBitmap 失败:', clipId, e);
        // ImageBitmap 创建失败不影响，Image 对象仍然可用
      }
    };
    
    img.onerror = () => {
      this.thumbnailLoading.delete(clipId);
      const currentInfo = this.assets.get(clipId);
      if (currentInfo) {
        // 加载失败，清除引用
        currentInfo.thumbnailImage = undefined;
        currentInfo.thumbnailLoaded = false;
      }
      // 不报错，缩略图失败不是致命错误
    };
    
    // 开始加载
    img.src = info.thumbnailUrl;
  }
  
  /**
   * 异步加载代理视频
   */
  private loadProxyAsync(clipId: string): void {
    const info = this.assets.get(clipId);
    if (!info || info.assetType !== 'video' || info.proxyLoaded) return;
    if (this.proxyLoading.has(clipId)) return;
    if (!info.proxyUrl) return;
    
    // LRU 驱逐
    this.evictLRU('proxy');
    
    this.proxyLoading.add(clipId);
    
    const video = document.createElement('video');
    video.preload = 'auto';
    video.muted = true;
    video.playsInline = true;
    video.crossOrigin = 'anonymous';
    video.src = info.proxyUrl;
    
    this.videoContainer.appendChild(video);
    
    const cleanup = () => {
      this.proxyLoading.delete(clipId);
    };
    
    const onCanPlay = () => {
      cleanup();
      if (this.isDestroyed) return;
      
      const currentInfo = this.assets.get(clipId);
      if (currentInfo) {
        currentInfo.proxyElement = video;
        currentInfo.proxyLoaded = true;
        console.log('[AssetManager] 代理加载完成:', clipId);
        this.onAssetReady?.(clipId, 'proxy');
      }
    };
    
    const onError = () => {
      cleanup();
      video.remove();
      console.warn('[AssetManager] 代理加载失败:', clipId);
      // 代理失败不是致命错误，可以使用原始视频
    };
    
    video.addEventListener('canplay', onCanPlay, { once: true });
    video.addEventListener('error', onError, { once: true });
    
    // 超时
    setTimeout(() => {
      if (this.proxyLoading.has(clipId)) {
        cleanup();
        // 超时但不移除视频，可能仍在加载
      }
    }, LOAD_TIMEOUT_MS);
    
    video.load();
  }
  
  /**
   * 异步加载原始视频
   */
  private loadSourceAsync(clipId: string): void {
    const info = this.assets.get(clipId);
    if (!info || info.assetType !== 'video' || info.sourceLoaded) return;
    if (this.sourceLoading.has(clipId)) return;
    if (!info.sourceUrl) return;
    
    // LRU 驱逐
    this.evictLRU('source');
    
    this.sourceLoading.add(clipId);
    
    const video = document.createElement('video');
    video.preload = 'auto';
    video.muted = true;
    video.playsInline = true;
    video.crossOrigin = 'anonymous';
    video.src = info.sourceUrl;
    
    this.videoContainer.appendChild(video);
    
    const cleanup = () => {
      this.sourceLoading.delete(clipId);
    };
    
    const onCanPlay = () => {
      cleanup();
      if (this.isDestroyed) return;
      
      const currentInfo = this.assets.get(clipId);
      if (currentInfo) {
        currentInfo.sourceElement = video;
        currentInfo.sourceLoaded = true;
        console.log('[AssetManager] 原始视频加载完成:', clipId);
        this.onAssetReady?.(clipId, 'source');
      }
    };
    
    const onError = () => {
      cleanup();
      video.remove();
      this.onAssetError?.(clipId, new Error('原始视频加载失败'));
    };
    
    video.addEventListener('canplay', onCanPlay, { once: true });
    video.addEventListener('error', onError, { once: true });
    
    // 超时
    setTimeout(() => {
      if (this.sourceLoading.has(clipId)) {
        cleanup();
      }
    }, LOAD_TIMEOUT_MS * 3); // 原始视频超时更长
    
    video.load();
  }
}

/**
 * 工厂函数
 */
export function createAssetManager(config?: AssetManagerConfig): AssetManager {
  return new AssetManager(config);
}
