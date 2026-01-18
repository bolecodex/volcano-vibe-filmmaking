/**
 * VideoPoolContext - 视频元素池化管理
 * 
 * 核心功能：
 * - 视频元素复用（避免重复创建）
 * - LRU 淘汰策略（限制内存占用）
 * - 智能预加载（基于播放位置）
 * - 统一的加载状态管理
 */

import React, {
  createContext,
  useContext,
  useRef,
  useCallback,
  useMemo,
  ReactNode,
  useEffect,
  useState,
} from 'react';
import type { TimelineClip } from '../context/JianyingDraftContext';

// ============================================================================
//                              常量
// ============================================================================

const MAX_POOL_SIZE = 10;           // 最大池容量
const PRELOAD_RANGE = 2;            // 预加载前后各2个片段
const LOAD_TIMEOUT_MS = 10000;      // 单个资源加载超时
const CONCURRENT_LOADS = 3;         // 并发加载数量

// ============================================================================
//                              类型定义
// ============================================================================

export type VideoLoadState = 'idle' | 'loading' | 'metadata' | 'ready' | 'error';

export interface PooledVideo {
  clipId: string;
  video: HTMLVideoElement;
  state: VideoLoadState;
  lastAccessTime: number;
  sourceUrl: string;
  error?: string;
}

export interface VideoPoolStats {
  totalCount: number;
  readyCount: number;
  loadingCount: number;
  errorCount: number;
}

interface VideoPoolContextValue {
  // 获取视频元素
  getVideo: (clipId: string) => PooledVideo | null;
  getVideoState: (clipId: string) => VideoLoadState;
  
  // 预加载
  preloadClip: (clip: TimelineClip) => Promise<PooledVideo>;
  preloadClips: (clips: TimelineClip[]) => Promise<void>;
  preloadAround: (currentClipId: string, clips: TimelineClip[], range?: number) => void;
  
  // 批量预加载（初始化用）
  preloadAll: (clips: TimelineClip[], onProgress?: (progress: number) => void) => Promise<void>;
  
  // 状态查询
  isClipReady: (clipId: string) => boolean;
  getPoolStats: () => VideoPoolStats;
  
  // 清理
  cleanup: () => void;
}

// ============================================================================
//                              VideoElementPool 类
// ============================================================================

class VideoElementPool {
  private pool: Map<string, PooledVideo> = new Map();
  private loadingPromises: Map<string, Promise<PooledVideo>> = new Map();
  
  /**
   * 获取或创建视频元素
   */
  async getOrCreate(clipId: string, sourceUrl: string): Promise<PooledVideo> {
    // 已存在直接返回
    const existing = this.pool.get(clipId);
    if (existing) {
      existing.lastAccessTime = Date.now();
      return existing;
    }
    
    // 正在加载中，等待完成
    const loadingPromise = this.loadingPromises.get(clipId);
    if (loadingPromise) {
      return loadingPromise;
    }
    
    // 淘汰旧元素
    this.evictIfNeeded();
    
    // 创建新元素
    const promise = this.createAndLoad(clipId, sourceUrl);
    this.loadingPromises.set(clipId, promise);
    
    try {
      const result = await promise;
      return result;
    } finally {
      this.loadingPromises.delete(clipId);
    }
  }
  
  /**
   * 获取已存在的视频元素（不创建）
   */
  get(clipId: string): PooledVideo | null {
    const pooled = this.pool.get(clipId);
    if (pooled) {
      pooled.lastAccessTime = Date.now();
    }
    return pooled || null;
  }
  
  /**
   * 获取加载状态
   */
  getState(clipId: string): VideoLoadState {
    const pooled = this.pool.get(clipId);
    if (pooled) return pooled.state;
    if (this.loadingPromises.has(clipId)) return 'loading';
    return 'idle';
  }
  
  /**
   * 检查是否就绪
   */
  isReady(clipId: string): boolean {
    const pooled = this.pool.get(clipId);
    return pooled?.state === 'ready';
  }
  
  /**
   * 获取统计信息
   */
  getStats(): VideoPoolStats {
    let readyCount = 0;
    let loadingCount = 0;
    let errorCount = 0;
    
    for (const pooled of this.pool.values()) {
      switch (pooled.state) {
        case 'ready':
          readyCount++;
          break;
        case 'loading':
        case 'metadata':
          loadingCount++;
          break;
        case 'error':
          errorCount++;
          break;
      }
    }
    
    loadingCount += this.loadingPromises.size;
    
    return {
      totalCount: this.pool.size,
      readyCount,
      loadingCount,
      errorCount,
    };
  }
  
  /**
   * 清理所有资源
   */
  cleanup(): void {
    for (const pooled of this.pool.values()) {
      pooled.video.pause();
      pooled.video.src = '';
      pooled.video.load();
    }
    this.pool.clear();
    this.loadingPromises.clear();
  }
  
  /**
   * 创建并加载视频
   */
  private async createAndLoad(clipId: string, sourceUrl: string): Promise<PooledVideo> {
    const video = document.createElement('video');
    video.preload = 'metadata';
    video.playsInline = true;
    video.muted = true;  // 初始静音避免自动播放限制
    video.crossOrigin = 'anonymous';
    
    const pooled: PooledVideo = {
      clipId,
      video,
      state: 'loading',
      lastAccessTime: Date.now(),
      sourceUrl,
    };
    
    this.pool.set(clipId, pooled);
    
    return new Promise<PooledVideo>((resolve) => {
      let resolved = false;
      
      const finish = (state: VideoLoadState, error?: string) => {
        if (resolved) return;
        resolved = true;
        pooled.state = state;
        if (error) pooled.error = error;
        resolve(pooled);
      };
      
      // 超时处理
      const timeout = setTimeout(() => {
        console.warn('[VideoPool] 加载超时:', clipId);
        finish('error', 'timeout');
      }, LOAD_TIMEOUT_MS);
      
      video.onloadedmetadata = () => {
        pooled.state = 'metadata';
      };
      
      video.oncanplay = () => {
        clearTimeout(timeout);
        finish('ready');
      };
      
      video.oncanplaythrough = () => {
        clearTimeout(timeout);
        finish('ready');
      };
      
      video.onerror = () => {
        clearTimeout(timeout);
        // 获取详细的 MediaError 信息
        const error = video.error;
        const errorCode = error?.code;
        const errorMessage = error?.message || '';
        
        // MediaError.code 含义：
        // 1 = MEDIA_ERR_ABORTED - 用户中止
        // 2 = MEDIA_ERR_NETWORK - 网络错误
        // 3 = MEDIA_ERR_DECODE - 解码错误
        // 4 = MEDIA_ERR_SRC_NOT_SUPPORTED - 格式不支持或资源不存在
        const errorDescriptions: Record<number, string> = {
          1: '加载被中止',
          2: '网络错误',
          3: '解码错误',
          4: '资源不存在或格式不支持',
        };
        
        const description = errorCode ? (errorDescriptions[errorCode] || `未知错误码: ${errorCode}`) : '未知错误';
        console.error(`[VideoPool] 加载错误: ${clipId}`, {
          sourceUrl,
          errorCode,
          errorMessage,
          description,
        });
        finish('error', `${description}${errorMessage ? `: ${errorMessage}` : ''}`);
      };
      
      video.src = sourceUrl;
      video.load();
    });
  }
  
  /**
   * LRU 淘汰
   */
  private evictIfNeeded(): void {
    if (this.pool.size < MAX_POOL_SIZE) return;
    
    // 找到最久未使用的
    let oldest: PooledVideo | null = null;
    for (const pooled of this.pool.values()) {
      if (!oldest || pooled.lastAccessTime < oldest.lastAccessTime) {
        oldest = pooled;
      }
    }
    
    if (oldest) {
      console.log('[VideoPool] 淘汰:', oldest.clipId);
      oldest.video.pause();
      oldest.video.src = '';
      oldest.video.load();
      this.pool.delete(oldest.clipId);
    }
  }
}

// ============================================================================
//                              Context
// ============================================================================

const VideoPoolContext = createContext<VideoPoolContextValue | null>(null);

// ============================================================================
//                              Provider
// ============================================================================

interface VideoPoolProviderProps {
  children: ReactNode;
}

export function VideoPoolProvider({ children }: VideoPoolProviderProps) {
  const poolRef = useRef<VideoElementPool>(new VideoElementPool());
  const [, forceUpdate] = useState(0);
  
  // 清理
  useEffect(() => {
    return () => {
      poolRef.current.cleanup();
    };
  }, []);
  
  // 获取视频
  const getVideo = useCallback((clipId: string) => {
    return poolRef.current.get(clipId);
  }, []);
  
  // 获取加载状态
  const getVideoState = useCallback((clipId: string) => {
    return poolRef.current.getState(clipId);
  }, []);
  
  // 预加载单个片段
  const preloadClip = useCallback(async (clip: TimelineClip): Promise<PooledVideo> => {
    if (clip.assetType !== 'video' || !clip.sourceUrl) {
      return {
        clipId: clip.id,
        video: document.createElement('video'),
        state: 'error',
        lastAccessTime: Date.now(),
        sourceUrl: '',
        error: 'not_video',
      };
    }
    
    const result = await poolRef.current.getOrCreate(clip.id, clip.sourceUrl);
    forceUpdate(v => v + 1);
    return result;
  }, []);
  
  // 批量预加载
  const preloadClips = useCallback(async (clips: TimelineClip[]): Promise<void> => {
    const videoClips = clips.filter(c => c.assetType === 'video' && c.sourceUrl);
    
    // 分批并发加载
    for (let i = 0; i < videoClips.length; i += CONCURRENT_LOADS) {
      const batch = videoClips.slice(i, i + CONCURRENT_LOADS);
      await Promise.all(batch.map(clip => 
        poolRef.current.getOrCreate(clip.id, clip.sourceUrl)
      ));
    }
    
    forceUpdate(v => v + 1);
  }, []);
  
  // 智能预加载（基于当前位置）
  const preloadAround = useCallback((
    currentClipId: string, 
    clips: TimelineClip[], 
    range: number = PRELOAD_RANGE
  ) => {
    const currentIndex = clips.findIndex(c => c.id === currentClipId);
    if (currentIndex === -1) return;
    
    const toPreload: TimelineClip[] = [];
    
    // 后面的片段（优先级高）
    for (let i = 1; i <= range && currentIndex + i < clips.length; i++) {
      const clip = clips[currentIndex + i];
      if (clip.assetType === 'video' && clip.sourceUrl) {
        toPreload.push(clip);
      }
    }
    
    // 前面的片段
    for (let i = 1; i <= range && currentIndex - i >= 0; i++) {
      const clip = clips[currentIndex - i];
      if (clip.assetType === 'video' && clip.sourceUrl) {
        toPreload.push(clip);
      }
    }
    
    // 异步预加载（不阻塞）
    toPreload.forEach(clip => {
      if (poolRef.current.getState(clip.id) === 'idle') {
        poolRef.current.getOrCreate(clip.id, clip.sourceUrl).catch(() => {});
      }
    });
  }, []);
  
  // 全量预加载（初始化用）
  const preloadAll = useCallback(async (
    clips: TimelineClip[],
    onProgress?: (progress: number) => void
  ): Promise<void> => {
    const videoClips = clips.filter(c => c.assetType === 'video' && c.sourceUrl);
    const total = videoClips.length;
    let loaded = 0;
    
    for (let i = 0; i < videoClips.length; i += CONCURRENT_LOADS) {
      const batch = videoClips.slice(i, i + CONCURRENT_LOADS);
      await Promise.all(batch.map(async clip => {
        await poolRef.current.getOrCreate(clip.id, clip.sourceUrl);
        loaded++;
        onProgress?.(Math.floor((loaded / total) * 100));
      }));
    }
    
    forceUpdate(v => v + 1);
  }, []);
  
  // 检查是否就绪
  const isClipReady = useCallback((clipId: string) => {
    return poolRef.current.isReady(clipId);
  }, []);
  
  // 获取统计
  const getPoolStats = useCallback(() => {
    return poolRef.current.getStats();
  }, []);
  
  // 清理
  const cleanup = useCallback(() => {
    poolRef.current.cleanup();
    forceUpdate(v => v + 1);
  }, []);
  
  const value: VideoPoolContextValue = useMemo(() => ({
    getVideo,
    getVideoState,
    preloadClip,
    preloadClips,
    preloadAround,
    preloadAll,
    isClipReady,
    getPoolStats,
    cleanup,
  }), [
    getVideo,
    getVideoState,
    preloadClip,
    preloadClips,
    preloadAround,
    preloadAll,
    isClipReady,
    getPoolStats,
    cleanup,
  ]);
  
  return (
    <VideoPoolContext.Provider value={value}>
      {children}
    </VideoPoolContext.Provider>
  );
}

// ============================================================================
//                              Hook
// ============================================================================

export function useVideoPool(): VideoPoolContextValue {
  const context = useContext(VideoPoolContext);
  
  if (!context) {
    throw new Error('useVideoPool must be used within VideoPoolProvider');
  }
  
  return context;
}

export default VideoPoolContext;
