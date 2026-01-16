/**
 * OptimizedPreviewPanel - 优化版预览面板
 *
 * 核心优化：
 * 1. 使用代理文件（关键帧密集，seek 更快）
 * 2. 使用 file:// 协议直接访问本地文件（减少 HTTP 开销）
 * 3. 多视频预加载池
 * 4. 视频主导时间同步
 */
import React, { useRef, useEffect, useState, useCallback, useMemo } from 'react';
import {
  Play,
  Pause,
  Film,
  Volume2,
  VolumeX,
  Loader2,
} from 'lucide-react';

// ============================================================================
//                              类型定义
// ============================================================================

interface TimelineClip {
  id: string;
  assetId: string;
  assetType: 'image' | 'video';
  startTime: number;
  duration: number;
  thumbnailUrl: string;
  sourceUrl: string;
  shotId: number;
  sceneId: number;
  shotNumber: number;
}

interface SelectedAsset {
  id: string;
  type: 'image' | 'video';
  url: string;
  thumbnailUrl?: string;
  duration?: number;
  sceneName?: string;
  shotNumber?: number;
}

interface OptimizedPreviewPanelProps {
  currentTime: number;
  isPlaying: boolean;
  playbackRate?: number;
  duration: number;
  currentClip: TimelineClip | null;
  clips: TimelineClip[];
  subtitles: any[];
  aspectRatio?: string;
  onPlay: () => void;
  onPause: () => void;
  onSeek: (time: number) => void;
  onTimeUpdate?: (time: number) => void;
  onRateChange?: (rate: number) => void;
  selectedAsset?: SelectedAsset | null;
}

// ============================================================================
//                              常量
// ============================================================================

const MICROSECONDS_PER_SECOND = 1_000_000;
const PRELOAD_POOL_SIZE = 5;

// ============================================================================
//                              工具函数
// ============================================================================

const formatTime = (ms: number): string => {
  if (!Number.isFinite(ms) || ms < 0) return '00:00';
  const totalSeconds = Math.floor(ms / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  if (hours > 0) {
    return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
  }
  return `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
};

/**
 * 从 HTTP URL 提取本地文件路径
 */
function extractLocalPath(url: string): string | null {
  if (!url) return null;
  
  try {
    // 如果已经是 file:// 协议，直接返回路径
    if (url.startsWith('file://')) {
      return url.replace('file://', '');
    }
    
    // 从 HTTP URL 提取 path 参数
    // 格式: http://127.0.0.1:8765/api/files/serve?path=/xxx/xxx.mp4
    if (url.includes('/api/files/serve')) {
      const urlObj = new URL(url);
      const path = urlObj.searchParams.get('path');
      if (path) {
        return decodeURIComponent(path);
      }
    }
  } catch {
    // 忽略解析错误
  }
  
  return null;
}

/**
 * 获取视频源 URL（优先使用 file:// 协议）
 */
function getVideoSource(sourceUrl: string): string {
  // 在 Electron 环境中，尝试使用 file:// 协议
  if (typeof window !== 'undefined' && window.electron) {
    const localPath = extractLocalPath(sourceUrl);
    if (localPath) {
      // 直接使用 file:// 协议访问本地文件
      return `file://${localPath}`;
    }
  }
  
  // 降级使用原 URL
  return sourceUrl;
}

// ============================================================================
//                              组件
// ============================================================================

export default function OptimizedPreviewPanel({
  currentTime,
  isPlaying,
  duration,
  currentClip,
  clips,
  onPlay,
  onPause,
  onSeek,
  onTimeUpdate,
  selectedAsset,
}: OptimizedPreviewPanelProps) {
  // ========== 视频引用 ==========
  const mainVideoRef = useRef<HTMLVideoElement>(null);
  const preloadPoolRef = useRef<Map<string, HTMLVideoElement>>(new Map());
  
  // ========== 状态 ==========
  const [videoReady, setVideoReady] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [currentVideoClip, setCurrentVideoClip] = useState<TimelineClip | null>(null);
  
  // ========== Refs ==========
  const isPlayingRef = useRef(isPlaying);
  const currentTimeRef = useRef(currentTime);
  
  useEffect(() => { isPlayingRef.current = isPlaying; }, [isPlaying]);
  useEffect(() => { currentTimeRef.current = currentTime; }, [currentTime]);
  
  // 判断当前模式
  const isAssetMode = !!selectedAsset;
  
  // ========== 计算视频内播放位置 ==========
  const calculateVideoTime = useCallback((clip: TimelineClip, timeMs: number): number => {
    const timeMicros = timeMs * 1000;
    const clipOffset = timeMicros - clip.startTime;
    return Math.max(0, clipOffset / MICROSECONDS_PER_SECOND);
  }, []);
  
  // ========== 计算轨道时间 ==========
  const calculateTrackTime = useCallback((clip: TimelineClip, videoTime: number): number => {
    const clipOffsetMicros = videoTime * MICROSECONDS_PER_SECOND;
    const trackTimeMicros = clip.startTime + clipOffsetMicros;
    return trackTimeMicros / 1000;
  }, []);
  
  // ========== 查找接下来的视频片段 ==========
  const findUpcomingVideoClips = useCallback((currentClipId: string, count: number = PRELOAD_POOL_SIZE): TimelineClip[] => {
    const currentIndex = clips.findIndex(c => c.id === currentClipId);
    if (currentIndex === -1) return [];
    
    const result: TimelineClip[] = [];
    for (let i = currentIndex + 1; i < clips.length && result.length < count; i++) {
      if (clips[i].assetType === 'video' && clips[i].sourceUrl) {
        result.push(clips[i]);
      }
    }
    return result;
  }, [clips]);
  
  // ========== 预加载多个片段 ==========
  const preloadClips = useCallback((clipsToPreload: TimelineClip[]) => {
    const pool = preloadPoolRef.current;
    
    clipsToPreload.forEach(clip => {
      if (!pool.has(clip.id) && clip.sourceUrl) {
        const video = document.createElement('video');
        video.preload = 'auto';
        video.muted = true;
        video.playsInline = true;
        
        // 使用优化的视频源
        video.src = getVideoSource(clip.sourceUrl);
        video.load();
        
        pool.set(clip.id, video);
        console.log('[OptimizedPreview] 预加载:', clip.id);
      }
    });
    
    // 清理超出限制的缓存
    if (pool.size > PRELOAD_POOL_SIZE * 2) {
      const keys = Array.from(pool.keys());
      const toRemove = keys.slice(0, pool.size - PRELOAD_POOL_SIZE);
      toRemove.forEach(key => {
        const video = pool.get(key);
        if (video) {
          video.src = '';
          video.load();
        }
        pool.delete(key);
      });
    }
  }, []);
  
  // ========== 从预加载池获取视频 ==========
  const getPreloadedVideo = useCallback((clipId: string): HTMLVideoElement | null => {
    return preloadPoolRef.current.get(clipId) || null;
  }, []);
  
  // ========== 加载当前片段 ==========
  useEffect(() => {
    if (isAssetMode) return;
    if (!currentClip) return;
    if (currentClip.assetType !== 'video') return;
    if (!currentClip.sourceUrl) return;
    
    const video = mainVideoRef.current;
    if (!video) return;
    
    // 如果是同一个片段，不需要重新加载
    if (currentVideoClip?.id === currentClip.id) {
      // 只需要同步时间
      if (!isPlaying) {
        const videoTime = calculateVideoTime(currentClip, currentTime);
        const timeDiff = Math.abs(video.currentTime - videoTime);
        if (timeDiff > 0.1) {
          video.currentTime = videoTime;
        }
      }
      return;
    }
    
    // 预加载后续片段
    const upcomingClips = findUpcomingVideoClips(currentClip.id, PRELOAD_POOL_SIZE);
    if (upcomingClips.length > 0) {
      preloadClips(upcomingClips);
    }
    
    // 检查预加载池
    const preloadedVideo = getPreloadedVideo(currentClip.id);
    
    setIsLoading(true);
    setVideoReady(false);
    setCurrentVideoClip(currentClip);
    
    // 使用优化的视频源
    const videoSrc = getVideoSource(currentClip.sourceUrl);
    console.log('[OptimizedPreview] 加载视频:', videoSrc);
    
    video.src = videoSrc;
    video.load();
  }, [currentClip?.id, isAssetMode, calculateVideoTime, findUpcomingVideoClips, preloadClips, getPreloadedVideo]);
  
  // ========== 视频就绪处理 ==========
  const handleCanPlay = useCallback(() => {
    console.log('[OptimizedPreview] 视频就绪');
    setVideoReady(true);
    setIsLoading(false);
    
    const video = mainVideoRef.current;
    if (!video || !currentClip) return;
    
    // 设置正确的播放位置
    const videoTime = calculateVideoTime(currentClip, currentTimeRef.current);
    video.currentTime = videoTime;
    
    // 如果正在播放，开始播放
    if (isPlayingRef.current) {
      video.play().catch(() => {});
    }
  }, [currentClip, calculateVideoTime]);
  
  // ========== 时间更新处理 ==========
  const handleTimeUpdate = useCallback(() => {
    if (!isPlayingRef.current) return;
    if (!currentClip) return;
    
    const video = mainVideoRef.current;
    if (!video) return;
    
    // 计算轨道时间
    const trackTime = calculateTrackTime(currentClip, video.currentTime);
    onTimeUpdate?.(trackTime);
  }, [currentClip, calculateTrackTime, onTimeUpdate]);
  
  // ========== 视频结束处理 ==========
  const handleEnded = useCallback(() => {
    console.log('[OptimizedPreview] 视频结束');
    onPause();
  }, [onPause]);
  
  // ========== 播放/暂停控制 ==========
  useEffect(() => {
    if (isAssetMode) return;
    if (!currentClip || currentClip.assetType !== 'video') return;
    if (!videoReady) return;
    
    const video = mainVideoRef.current;
    if (!video) return;
    
    if (isPlaying) {
      // 确保时间正确
      const videoTime = calculateVideoTime(currentClip, currentTime);
      const timeDiff = Math.abs(video.currentTime - videoTime);
      if (timeDiff > 0.1) {
        video.currentTime = videoTime;
      }
      video.play().catch(() => {});
    } else {
      video.pause();
    }
  }, [isPlaying, currentClip, videoReady, isAssetMode, calculateVideoTime, currentTime]);
  
  // ========== 暂停时的时间同步 ==========
  useEffect(() => {
    if (isAssetMode) return;
    if (isPlaying) return;
    if (!currentClip || currentClip.assetType !== 'video') return;
    if (!videoReady) return;
    
    const video = mainVideoRef.current;
    if (!video) return;
    
    const videoTime = calculateVideoTime(currentClip, currentTime);
    const timeDiff = Math.abs(video.currentTime - videoTime);
    if (timeDiff > 0.05) {
      video.currentTime = videoTime;
    }
  }, [currentTime, currentClip, isAssetMode, isPlaying, videoReady, calculateVideoTime]);
  
  // ========== 静音控制 ==========
  useEffect(() => {
    const video = mainVideoRef.current;
    if (video) {
      video.muted = isMuted;
    }
  }, [isMuted]);
  
  // ========== 播放/暂停按钮 ==========
  const handlePlayPause = useCallback(() => {
    if (isPlaying) {
      onPause();
    } else {
      onPlay();
    }
  }, [isPlaying, onPlay, onPause]);
  
  // ========== 渲染视频内容 ==========
  const renderVideoContent = () => {
    if (!currentClip || currentClip.assetType !== 'video') return null;
    
    return (
      <div 
        className="relative flex items-center justify-center"
        style={{ 
          width: '100%',
          height: 'calc(100vh - 380px)',
          maxHeight: 'calc(100vh - 380px)',
        }}
      >
        {/* 缩略图占位 */}
        {!videoReady && currentClip.thumbnailUrl && (
          <img
            src={currentClip.thumbnailUrl}
            alt=""
            className="max-w-full max-h-full rounded-lg object-contain absolute inset-0 m-auto"
          />
        )}
        
        {/* 加载指示 */}
        {isLoading && (
          <div className="absolute inset-0 flex items-center justify-center bg-black/50 z-20">
            <div className="flex flex-col items-center gap-2">
              <Loader2 className="w-8 h-8 animate-spin text-cyan-400" />
              <span className="text-white/60 text-sm">加载中...</span>
            </div>
          </div>
        )}
        
        {/* 主视频 */}
        <video
          ref={mainVideoRef}
          className="max-w-full max-h-full rounded-lg object-contain"
          style={{
            opacity: videoReady ? 1 : 0,
            transition: 'opacity 0.15s ease-out',
          }}
          muted={isMuted}
          playsInline
          preload="auto"
          onCanPlay={handleCanPlay}
          onTimeUpdate={handleTimeUpdate}
          onEnded={handleEnded}
        />
      </div>
    );
  };
  
  // ========== 渲染预览内容 ==========
  const renderPreviewContent = () => {
    // 素材预览模式
    if (isAssetMode && selectedAsset) {
      return (
        <div className="relative max-w-full max-h-full flex items-center justify-center">
          {selectedAsset.type === 'video' ? (
            <video
              src={getVideoSource(selectedAsset.url)}
              className="max-w-full max-h-[calc(100vh-380px)] rounded-lg"
              muted={isMuted}
              playsInline
              preload="auto"
              controls
            />
          ) : (
            <img
              src={selectedAsset.url}
              alt="预览"
              className="max-w-full max-h-[calc(100vh-380px)] rounded-lg object-contain"
            />
          )}
        </div>
      );
    }
    
    // 时间轴片段预览
    if (currentClip) {
      if (currentClip.assetType === 'video' && currentClip.sourceUrl) {
        return renderVideoContent();
      }
      
      // 图片片段
      if (currentClip.thumbnailUrl || currentClip.sourceUrl) {
        return (
          <div className="relative max-w-full max-h-full flex items-center justify-center">
            <img
              src={currentClip.sourceUrl || currentClip.thumbnailUrl}
              alt="预览"
              className="max-w-full max-h-[calc(100vh-380px)] rounded-lg object-contain"
            />
          </div>
        );
      }
      
      return (
        <div className="flex items-center justify-center">
          <span className="text-white/20 text-sm">无预览</span>
        </div>
      );
    }
    
    // 空状态
    return (
      <div className="text-center">
        <div className="w-16 h-16 rounded-2xl bg-white/[0.03] flex items-center justify-center mx-auto mb-3">
          <Film size={28} className="text-white/15" />
        </div>
        <span className="text-white/30 text-sm">添加素材到轨道开始预览</span>
      </div>
    );
  };
  
  // ========== 渲染 ==========
  return (
    <div className="flex-1 flex flex-col bg-[#0a0a10] min-h-0">
      {/* 标题栏 */}
      <div className="flex-shrink-0 h-8 flex items-center justify-center bg-[#0c0c14] border-b border-white/[0.04]">
        <span className="text-[11px] text-white/50">
          {isAssetMode ? '素材预览' : '播放器'}
        </span>
      </div>
      
      {/* 预览区 */}
      <div className="flex-1 flex items-center justify-center p-4 min-h-0 bg-black">
        {renderPreviewContent()}
      </div>
      
      {/* 控制栏 */}
      <div className="flex-shrink-0 h-12 bg-[#0c0c14] border-t border-white/[0.04] flex items-center justify-between px-4">
        <div className="flex items-center gap-1.5 text-[11px] font-mono min-w-[100px]">
          <span className="text-cyan-400">{formatTime(currentTime)}</span>
          <span className="text-white/20">/</span>
          <span className="text-white/40">{formatTime(duration)}</span>
        </div>
        
        <button
          onClick={handlePlayPause}
          className="w-9 h-9 rounded-full bg-white/10 hover:bg-white/15 
                   flex items-center justify-center transition-colors"
          title={isPlaying ? '暂停' : '播放'}
        >
          {isPlaying ? (
            <Pause size={16} className="text-white/80" />
          ) : (
            <Play size={16} className="text-white/80 ml-0.5" />
          )}
        </button>
        
        <div className="min-w-[100px] flex justify-end">
          <button
            onClick={() => setIsMuted(prev => !prev)}
            className="p-2 rounded-lg hover:bg-white/10 transition-colors"
            title={isMuted ? '取消静音' : '静音'}
          >
            {isMuted ? (
              <VolumeX size={16} className="text-white/50" />
            ) : (
              <Volume2 size={16} className="text-cyan-400" />
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
