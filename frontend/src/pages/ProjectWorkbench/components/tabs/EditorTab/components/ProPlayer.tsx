/**
 * ProPlayer - 专业级视频播放器
 * 
 * 核心特性：
 * 1. WebCodecs 硬件加速解码（优先）
 * 2. file:// 协议直接访问：跳过 HTTP 中转，减少延迟
 * 3. 代理文件优先：使用优化的代理文件（密集关键帧、无B帧）
 * 4. 多视频预加载池：缓存多个视频元素，实现无缝切换
 * 5. 智能预加载：根据播放位置提前加载后续片段
 * 
 * 架构：
 * - WebCodecs 模式：硬件加速解码 + Canvas 渲染
 * - HTML5 降级模式：标准 video 元素
 * - 预加载池：缓存后续多个片段
 */

import React, { useRef, useEffect, useState, useCallback, useMemo, lazy, Suspense } from 'react';
import {
  Play,
  Pause,
  Film,
  Volume2,
  VolumeX,
  Loader2,
  AlertCircle,
  Zap,
  Cpu,
} from 'lucide-react';

// 动态导入 WebCodecs 播放器（按需加载）
const WebCodecsPlayer = lazy(() => import('./WebCodecsPlayer'));

// ============================================================================
//                              类型定义
// ============================================================================

// 时间常量
const MICROSECONDS_PER_SECOND = 1_000_000;
const PRELOAD_COUNT = 4;  // 预加载数量
const PRELOAD_THRESHOLD = 2000; // 提前预加载阈值（毫秒）

// 轨道片段类型
interface TimelineClip {
  id: string;
  assetId: string;
  assetType: 'image' | 'video';
  startTime: number;      // 微秒
  duration: number;       // 微秒
  thumbnailUrl: string;
  sourceUrl: string;
  shotId: number;
  sceneId: number;
  shotNumber: number;
}

// 选中资源类型
interface SelectedAsset {
  id: string;
  type: 'image' | 'video';
  url: string;
  thumbnailUrl?: string;
  duration?: number;
  sceneName?: string;
  shotNumber?: number;
}

// 代理信息
interface ProxyInfo {
  sourcePath: string;
  proxyPath: string;
  status: 'pending' | 'generating' | 'ready' | 'error';
  progress: number;
  errorMessage?: string;
}

// 预加载状态
interface PreloadState {
  clipId: string;
  videoElement: HTMLVideoElement | null;
  ready: boolean;
  proxyPath: string;
  localPath: string;  // file:// URL
}

interface ProPlayerProps {
  currentTime: number;        // 毫秒
  isPlaying: boolean;
  playbackRate?: number;
  duration: number;           // 毫秒
  currentClip: TimelineClip | null;
  clips: TimelineClip[];      // 所有片段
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
//                              工具函数
// ============================================================================

// 格式化时间 HH:MM:SS
const formatTime = (ms: number): string => {
  if (!Number.isFinite(ms) || ms < 0) {
    return '00:00';
  }
  
  const totalSeconds = Math.floor(ms / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  
  if (hours > 0) {
    return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
  }
  return `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
};

// HTTP URL 转换为本地文件路径
const httpUrlToLocalPath = (url: string): string | null => {
  if (!url) return null;
  
  // 已经是 file:// 协议
  if (url.startsWith('file://')) {
    return url;
  }
  
  // 解析 HTTP URL 中的 path 参数
  // 格式: http://127.0.0.1:8765/api/files/serve?path=/xxx/xxx.mp4
  try {
    const urlObj = new URL(url);
    const filePath = urlObj.searchParams.get('path');
    if (filePath) {
      return `file://${filePath}`;
    }
  } catch {
    // URL 解析失败
  }
  
  return null;
};

// 检查 Electron API 是否可用
const isElectron = (): boolean => {
  return typeof window !== 'undefined' && 'electron' in window;
};

// 检查 WebCodecs 是否可用
const isWebCodecsSupported = (): boolean => {
  return typeof VideoDecoder !== 'undefined' && 
         typeof VideoFrame !== 'undefined' &&
         typeof EncodedVideoChunk !== 'undefined';
};

// 播放器模式
type PlayerMode = 'auto' | 'webcodecs' | 'html5';

// ============================================================================
//                              ProPlayer 组件
// ============================================================================

export default function ProPlayer({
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
}: ProPlayerProps) {
  // ========== 视频元素引用 ==========
  const mainVideoRef = useRef<HTMLVideoElement>(null);
  const standbyVideoRef = useRef<HTMLVideoElement>(null);
  const assetVideoRef = useRef<HTMLVideoElement>(null);
  
  // ========== 播放器模式 ==========
  const [playerMode, setPlayerMode] = useState<PlayerMode>('auto');
  const [useWebCodecs, setUseWebCodecs] = useState<boolean | null>(null);
  
  // 检测 WebCodecs 支持
  useEffect(() => {
    if (playerMode === 'html5') {
      setUseWebCodecs(false);
      return;
    }
    
    if (playerMode === 'webcodecs') {
      setUseWebCodecs(isWebCodecsSupported() && isElectron());
      return;
    }
    
    // auto 模式：检测支持情况
    const checkWebCodecs = async () => {
      if (!isWebCodecsSupported() || !isElectron()) {
        setUseWebCodecs(false);
        return;
      }
      
      try {
        // 测试硬件加速
        const testConfig: VideoDecoderConfig = {
          codec: 'avc1.640028',
          codedWidth: 1920,
          codedHeight: 1080,
          hardwareAcceleration: 'prefer-hardware',
        };
        
        const support = await VideoDecoder.isConfigSupported(testConfig);
        console.log('[ProPlayer] WebCodecs 硬件加速:', support.supported);
        setUseWebCodecs(support.supported === true);
      } catch (error) {
        console.warn('[ProPlayer] WebCodecs 检测失败:', error);
        setUseWebCodecs(false);
      }
    };
    
    checkWebCodecs();
  }, [playerMode]);
  
  // ========== 状态 ==========
  const [activeVideo, setActiveVideo] = useState<'main' | 'standby'>('main');
  const [mainClipId, setMainClipId] = useState<string>('');
  const [standbyClipId, setStandbyClipId] = useState<string>('');
  const [mainReady, setMainReady] = useState(false);
  const [standbyReady, setStandbyReady] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [proxyStatus, setProxyStatus] = useState<Map<string, ProxyInfo>>(new Map());
  
  // ========== 素材预览状态 ==========
  const [assetVideoTime, setAssetVideoTime] = useState(0);
  const [assetVideoDuration, setAssetVideoDuration] = useState(0);
  const [assetIsPlaying, setAssetIsPlaying] = useState(false);
  
  // ========== 预加载池 ==========
  const preloadPoolRef = useRef<Map<string, HTMLVideoElement>>(new Map());
  
  // ========== Refs 避免闭包问题 ==========
  const currentTimeRef = useRef(currentTime);
  const isPlayingRef = useRef(isPlaying);
  const currentClipRef = useRef(currentClip);
  const clipsRef = useRef(clips);
  
  useEffect(() => { currentTimeRef.current = currentTime; }, [currentTime]);
  useEffect(() => { isPlayingRef.current = isPlaying; }, [isPlaying]);
  useEffect(() => { currentClipRef.current = currentClip; }, [currentClip]);
  useEffect(() => { clipsRef.current = clips; }, [clips]);
  
  // ========== 判断模式 ==========
  const isAssetMode = !!selectedAsset;
  
  // ========== 获取活跃视频 ==========
  const getActiveVideoRef = useCallback(() => {
    return activeVideo === 'main' ? mainVideoRef : standbyVideoRef;
  }, [activeVideo]);
  
  const getStandbyVideoRef = useCallback(() => {
    return activeVideo === 'main' ? standbyVideoRef : mainVideoRef;
  }, [activeVideo]);
  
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
  
  // ========== 查找后续视频片段 ==========
  const findUpcomingVideoClips = useCallback((fromClipId: string, count: number): TimelineClip[] => {
    const currentIndex = clips.findIndex(c => c.id === fromClipId);
    if (currentIndex === -1) return [];
    
    const result: TimelineClip[] = [];
    for (let i = currentIndex + 1; i < clips.length && result.length < count; i++) {
      if (clips[i].assetType === 'video' && clips[i].sourceUrl) {
        result.push(clips[i]);
      }
    }
    return result;
  }, [clips]);
  
  // ========== 获取代理文件路径 ==========
  const getProxyPath = useCallback(async (clip: TimelineClip): Promise<string> => {
    if (!isElectron()) {
      return clip.sourceUrl;
    }
    
    // 从 HTTP URL 提取本地路径
    const localPath = httpUrlToLocalPath(clip.sourceUrl);
    if (!localPath) {
      return clip.sourceUrl;
    }
    
    const sourcePath = localPath.replace('file://', '');
    
    try {
      // @ts-ignore - Electron API
      const proxyInfo: ProxyInfo = await window.electron.proxy.getOrCreate(sourcePath);
      
      setProxyStatus(prev => {
        const next = new Map(prev);
        next.set(clip.id, proxyInfo);
        return next;
      });
      
      if (proxyInfo.status === 'ready' && proxyInfo.proxyPath) {
        console.log('[ProPlayer] 使用代理文件:', proxyInfo.proxyPath);
        return `file://${proxyInfo.proxyPath}`;
      }
      
      // 代理不可用，使用原文件
      return localPath;
    } catch (error) {
      console.warn('[ProPlayer] 代理获取失败，使用原文件:', error);
      return localPath;
    }
  }, []);
  
  // ========== 加载视频到指定元素 ==========
  const loadVideoToElement = useCallback(async (
    video: HTMLVideoElement,
    clip: TimelineClip,
    onReady: () => void
  ) => {
    console.log('[ProPlayer] 加载视频:', clip.id);
    
    // 获取最优路径（代理 > file:// > HTTP）
    let videoUrl = clip.sourceUrl;
    
    if (isElectron()) {
      videoUrl = await getProxyPath(clip);
    }
    
    // 设置事件监听
    const handleCanPlay = () => {
      console.log('[ProPlayer] 视频就绪:', clip.id);
      video.removeEventListener('canplay', handleCanPlay);
      onReady();
    };
    
    const handleError = (e: Event) => {
      console.error('[ProPlayer] 视频加载错误:', clip.id, e);
      video.removeEventListener('error', handleError);
      
      // 降级到 HTTP URL
      if (videoUrl.startsWith('file://') && clip.sourceUrl.startsWith('http')) {
        console.log('[ProPlayer] 降级到 HTTP URL');
        video.src = clip.sourceUrl;
        video.load();
      }
    };
    
    video.addEventListener('canplay', handleCanPlay);
    video.addEventListener('error', handleError);
    
    video.src = videoUrl;
    video.load();
  }, [getProxyPath]);
  
  // ========== 预加载片段到池中 ==========
  const preloadToPool = useCallback(async (clip: TimelineClip) => {
    const pool = preloadPoolRef.current;
    
    if (pool.has(clip.id)) {
      return; // 已经在池中
    }
    
    console.log('[ProPlayer] 预加载到池:', clip.id);
    
    const video = document.createElement('video');
    video.preload = 'auto';
    video.muted = true;
    video.playsInline = true;
    
    pool.set(clip.id, video);
    
    await loadVideoToElement(video, clip, () => {
      console.log('[ProPlayer] 池中视频就绪:', clip.id);
    });
    
    // 限制池大小
    if (pool.size > PRELOAD_COUNT + 2) {
      const keys = Array.from(pool.keys());
      const toRemove = keys.slice(0, keys.length - PRELOAD_COUNT - 2);
      toRemove.forEach(key => {
        const v = pool.get(key);
        if (v) {
          v.src = '';
          v.load();
        }
        pool.delete(key);
      });
    }
  }, [loadVideoToElement]);
  
  // ========== 批量预加载 ==========
  const batchPreload = useCallback(async (clipsToPreload: TimelineClip[]) => {
    // 异步批量生成代理
    if (isElectron() && clipsToPreload.length > 0) {
      const paths = clipsToPreload
        .map(c => httpUrlToLocalPath(c.sourceUrl)?.replace('file://', ''))
        .filter(Boolean) as string[];
      
      if (paths.length > 0) {
        try {
          // @ts-ignore - Electron API
          await window.electron.proxy.batch(paths);
        } catch (error) {
          console.warn('[ProPlayer] 批量代理生成失败:', error);
        }
      }
    }
    
    // 预加载视频
    for (const clip of clipsToPreload) {
      preloadToPool(clip);
    }
  }, [preloadToPool]);
  
  // ========== 视频时间更新 ==========
  const handleVideoTimeUpdate = useCallback((video: HTMLVideoElement) => {
    if (!isPlayingRef.current) return;
    
    const clip = currentClipRef.current;
    if (!clip) return;
    
    const trackTime = calculateTrackTime(clip, video.currentTime);
    onTimeUpdate?.(trackTime);
    
    // 检查是否需要预加载下一个
    const clipEndTimeMs = (clip.startTime + clip.duration) / 1000;
    const timeToEnd = clipEndTimeMs - trackTime;
    
    if (timeToEnd < PRELOAD_THRESHOLD && timeToEnd > 0) {
      const upcoming = findUpcomingVideoClips(clip.id, PRELOAD_COUNT);
      if (upcoming.length > 0) {
        batchPreload(upcoming);
      }
    }
  }, [calculateTrackTime, onTimeUpdate, findUpcomingVideoClips, batchPreload]);
  
  // ========== 视频结束处理 ==========
  const handleVideoEnded = useCallback(() => {
    const clip = currentClipRef.current;
    if (!clip) {
      onPause();
      return;
    }
    
    const upcoming = findUpcomingVideoClips(clip.id, 1);
    if (upcoming.length === 0) {
      onPause();
      return;
    }
    
    const nextClip = upcoming[0];
    const nextClipStartMs = nextClip.startTime / 1000;
    
    // 跳转到下一个片段
    onSeek(nextClipStartMs);
  }, [findUpcomingVideoClips, onPause, onSeek]);
  
  // ========== 切换静音 ==========
  const toggleMute = useCallback(() => {
    setIsMuted(prev => !prev);
  }, []);
  
  // ========== 同步静音状态 ==========
  useEffect(() => {
    if (mainVideoRef.current) mainVideoRef.current.muted = isMuted;
    if (standbyVideoRef.current) standbyVideoRef.current.muted = isMuted;
    if (assetVideoRef.current) assetVideoRef.current.muted = isMuted;
  }, [isMuted]);
  
  // ========== 核心：加载当前片段 ==========
  useEffect(() => {
    if (isAssetMode) return;
    if (!currentClip) return;
    if (currentClip.assetType !== 'video') return;
    if (!currentClip.sourceUrl) return;
    
    const activeClipId = activeVideo === 'main' ? mainClipId : standbyClipId;
    const activeReady = activeVideo === 'main' ? mainReady : standbyReady;
    
    // 如果当前片段已加载且就绪
    if (activeClipId === currentClip.id && activeReady) {
      // 确保时间正确
      if (!isPlaying) {
        const video = getActiveVideoRef().current;
        if (video) {
          const videoTime = calculateVideoTime(currentClip, currentTime);
          const diff = Math.abs(video.currentTime - videoTime);
          if (diff > 0.1) {
            video.currentTime = videoTime;
          }
        }
      }
      
      // 预加载后续片段
      const upcoming = findUpcomingVideoClips(currentClip.id, PRELOAD_COUNT);
      if (upcoming.length > 0) {
        batchPreload(upcoming);
      }
      
      return;
    }
    
    // 检查是否在备用视频中
    const standbyClipIdCurrent = activeVideo === 'main' ? standbyClipId : mainClipId;
    const standbyReadyCurrent = activeVideo === 'main' ? standbyReady : mainReady;
    
    if (standbyClipIdCurrent === currentClip.id && standbyReadyCurrent) {
      console.log('[ProPlayer] 切换到备用视频:', currentClip.id);
      
      // 切换活跃视频
      setActiveVideo(prev => prev === 'main' ? 'standby' : 'main');
      
      const video = getStandbyVideoRef().current;
      if (video) {
        const videoTime = calculateVideoTime(currentClip, currentTime);
        video.currentTime = videoTime;
        
        if (isPlaying) {
          video.play().catch(() => {});
        }
      }
      
      return;
    }
    
    // 检查预加载池
    const poolVideo = preloadPoolRef.current.get(currentClip.id);
    if (poolVideo && poolVideo.readyState >= 3) {
      console.log('[ProPlayer] 使用预加载池中的视频:', currentClip.id);
      
      const video = getActiveVideoRef().current;
      if (video) {
        video.src = poolVideo.src;
        video.load();
        
        if (activeVideo === 'main') {
          setMainClipId(currentClip.id);
          setMainReady(false);
        } else {
          setStandbyClipId(currentClip.id);
          setStandbyReady(false);
        }
      }
      
      return;
    }
    
    // 需要加载新片段
    console.log('[ProPlayer] 加载新片段:', currentClip.id);
    setIsLoading(true);
    
    const video = getActiveVideoRef().current;
    if (!video) return;
    
    if (activeVideo === 'main') {
      setMainClipId(currentClip.id);
      setMainReady(false);
    } else {
      setStandbyClipId(currentClip.id);
      setStandbyReady(false);
    }
    
    loadVideoToElement(video, currentClip, () => {
      setIsLoading(false);
      
      if (activeVideo === 'main') {
        setMainReady(true);
      } else {
        setStandbyReady(true);
      }
      
      const videoTime = calculateVideoTime(currentClip, currentTimeRef.current);
      video.currentTime = videoTime;
      
      if (isPlayingRef.current) {
        video.play().catch(() => {});
      }
    });
    
    // 预加载后续片段
    const upcoming = findUpcomingVideoClips(currentClip.id, PRELOAD_COUNT);
    if (upcoming.length > 0) {
      batchPreload(upcoming);
    }
  }, [currentClip?.id, isAssetMode]);
  
  // ========== 暂停时同步时间 ==========
  useEffect(() => {
    if (isAssetMode) return;
    if (isPlaying) return;
    if (!currentClip || currentClip.assetType !== 'video') return;
    
    const activeClipId = activeVideo === 'main' ? mainClipId : standbyClipId;
    const activeReady = activeVideo === 'main' ? mainReady : standbyReady;
    
    if (activeClipId !== currentClip.id || !activeReady) return;
    
    const video = getActiveVideoRef().current;
    if (!video) return;
    
    const videoTime = calculateVideoTime(currentClip, currentTime);
    const diff = Math.abs(video.currentTime - videoTime);
    
    if (diff > 0.05) {
      video.currentTime = videoTime;
    }
  }, [currentTime, currentClip, isAssetMode, isPlaying]);
  
  // ========== 播放/暂停控制 ==========
  useEffect(() => {
    if (isAssetMode) return;
    if (!currentClip || currentClip.assetType !== 'video') return;
    
    const activeClipId = activeVideo === 'main' ? mainClipId : standbyClipId;
    const activeReady = activeVideo === 'main' ? mainReady : standbyReady;
    
    if (activeClipId !== currentClip.id || !activeReady) return;
    
    const video = getActiveVideoRef().current;
    if (!video) return;
    
    if (isPlaying) {
      const videoTime = calculateVideoTime(currentClip, currentTime);
      const diff = Math.abs(video.currentTime - videoTime);
      if (diff > 0.1) {
        video.currentTime = videoTime;
      }
      video.play().catch(() => {});
    } else {
      video.pause();
    }
  }, [isPlaying, currentClip, isAssetMode]);
  
  // ========== 视频事件绑定 ==========
  useEffect(() => {
    const mainVideo = mainVideoRef.current;
    const standbyVideo = standbyVideoRef.current;
    
    if (!mainVideo || !standbyVideo) return;
    
    const handleMainTimeUpdate = () => {
      if (activeVideo === 'main') {
        handleVideoTimeUpdate(mainVideo);
      }
    };
    
    const handleStandbyTimeUpdate = () => {
      if (activeVideo === 'standby') {
        handleVideoTimeUpdate(standbyVideo);
      }
    };
    
    const handleMainEnded = () => {
      if (activeVideo === 'main') {
        handleVideoEnded();
      }
    };
    
    const handleStandbyEnded = () => {
      if (activeVideo === 'standby') {
        handleVideoEnded();
      }
    };
    
    mainVideo.addEventListener('timeupdate', handleMainTimeUpdate);
    standbyVideo.addEventListener('timeupdate', handleStandbyTimeUpdate);
    mainVideo.addEventListener('ended', handleMainEnded);
    standbyVideo.addEventListener('ended', handleStandbyEnded);
    
    return () => {
      mainVideo.removeEventListener('timeupdate', handleMainTimeUpdate);
      standbyVideo.removeEventListener('timeupdate', handleStandbyTimeUpdate);
      mainVideo.removeEventListener('ended', handleMainEnded);
      standbyVideo.removeEventListener('ended', handleStandbyEnded);
    };
  }, [activeVideo, handleVideoTimeUpdate, handleVideoEnded]);
  
  // ========== 素材预览事件 ==========
  useEffect(() => {
    const video = assetVideoRef.current;
    if (!video) return;

    const handleTimeUpdate = () => setAssetVideoTime(video.currentTime * 1000);
    const handleLoadedMetadata = () => setAssetVideoDuration(video.duration * 1000);
    const handleEnded = () => setAssetIsPlaying(false);

    video.addEventListener('timeupdate', handleTimeUpdate);
    video.addEventListener('loadedmetadata', handleLoadedMetadata);
    video.addEventListener('ended', handleEnded);
    
    return () => {
      video.removeEventListener('timeupdate', handleTimeUpdate);
      video.removeEventListener('loadedmetadata', handleLoadedMetadata);
      video.removeEventListener('ended', handleEnded);
    };
  }, [selectedAsset]);

  useEffect(() => {
    setAssetVideoTime(0);
    setAssetVideoDuration(0);
    setAssetIsPlaying(false);
  }, [selectedAsset?.id]);

  const handleAssetPlayPause = useCallback(() => {
    if (!assetVideoRef.current) return;
    
    if (assetIsPlaying) {
      assetVideoRef.current.pause();
      setAssetIsPlaying(false);
    } else {
      assetVideoRef.current.play();
      setAssetIsPlaying(true);
    }
  }, [assetIsPlaying]);

  const handlePlayPause = useCallback(() => {
    if (isAssetMode && selectedAsset?.type === 'video') {
      handleAssetPlayPause();
    } else {
      if (isPlaying) {
        onPause();
      } else {
        onPlay();
      }
    }
  }, [isAssetMode, selectedAsset, handleAssetPlayPause, isPlaying, onPause, onPlay]);

  // ========== 显示信息 ==========
  const displayTime = isAssetMode ? assetVideoTime : currentTime;
  const displayDuration = isAssetMode 
    ? (selectedAsset?.type === 'video' ? assetVideoDuration : 5000)
    : duration;
  const displayIsPlaying = isAssetMode ? assetIsPlaying : isPlaying;

  // ========== 当前代理状态 ==========
  const currentProxyInfo = currentClip ? proxyStatus.get(currentClip.id) : null;
  const isGeneratingProxy = currentProxyInfo?.status === 'generating';

  // ========== 渲染视频内容 ==========
  const renderVideoContent = () => {
    if (!currentClip || currentClip.assetType !== 'video') return null;
    
    const activeClipId = activeVideo === 'main' ? mainClipId : standbyClipId;
    const activeReady = activeVideo === 'main' ? mainReady : standbyReady;
    const showVideo = activeClipId === currentClip.id && activeReady;
    const showThumbnail = !showVideo;
    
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
        {showThumbnail && currentClip.thumbnailUrl && (
          <img
            src={currentClip.thumbnailUrl}
            alt=""
            className="max-w-full max-h-full rounded-lg object-contain"
          />
        )}
        
        {/* 加载指示 */}
        {isLoading && (
          <div className="absolute inset-0 flex items-center justify-center bg-black/50">
            <div className="flex flex-col items-center gap-2">
              <Loader2 className="w-8 h-8 animate-spin text-cyan-400" />
              <span className="text-white/60 text-sm">
                {isGeneratingProxy ? '生成代理文件...' : '加载视频...'}
              </span>
              {isGeneratingProxy && currentProxyInfo && (
                <div className="w-32 h-1 bg-white/10 rounded-full overflow-hidden">
                  <div 
                    className="h-full bg-cyan-400 transition-all"
                    style={{ width: `${currentProxyInfo.progress}%` }}
                  />
                </div>
              )}
            </div>
          </div>
        )}
        
        {/* 主视频 */}
        <video
          ref={mainVideoRef}
          className="absolute inset-0 w-full h-full object-contain rounded-lg"
          style={{
            opacity: activeVideo === 'main' && mainClipId === currentClip.id && mainReady ? 1 : 0,
            zIndex: activeVideo === 'main' ? 10 : 1,
            pointerEvents: activeVideo === 'main' ? 'auto' : 'none',
            transition: 'opacity 0.05s ease-out',
          }}
          muted={isMuted}
          playsInline
          preload="auto"
        />
        
        {/* 备用视频 */}
        <video
          ref={standbyVideoRef}
          className="absolute inset-0 w-full h-full object-contain rounded-lg"
          style={{
            opacity: activeVideo === 'standby' && standbyClipId === currentClip.id && standbyReady ? 1 : 0,
            zIndex: activeVideo === 'standby' ? 10 : 1,
            pointerEvents: activeVideo === 'standby' ? 'auto' : 'none',
            transition: 'opacity 0.05s ease-out',
          }}
          muted={isMuted}
          playsInline
          preload="auto"
        />
      </div>
    );
  };

  // ========== 渲染预览内容 ==========
  const renderPreviewContent = () => {
    if (isAssetMode && selectedAsset) {
      return (
        <div className="relative max-w-full max-h-full flex items-center justify-center">
          {selectedAsset.type === 'video' ? (
            <video
              ref={assetVideoRef}
              src={selectedAsset.url}
              className="max-w-full max-h-[calc(100vh-380px)] rounded-lg"
              muted={isMuted}
              playsInline
              preload="auto"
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
    
    if (currentClip) {
      if (currentClip.assetType === 'video' && currentClip.sourceUrl) {
        return renderVideoContent();
      }
      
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
    
    return (
      <div className="text-center">
        <div className="w-16 h-16 rounded-2xl bg-white/[0.03] flex items-center justify-center mx-auto mb-3">
          <Film size={28} className="text-white/15" />
        </div>
        <span className="text-white/30 text-sm">添加素材到轨道开始预览</span>
      </div>
    );
  };

  // ========== 模式检测中 ==========
  if (useWebCodecs === null) {
    return (
      <div className="flex-1 flex flex-col bg-[#0a0a10] min-h-0">
        <div className="flex-shrink-0 h-8 flex items-center justify-center bg-[#0c0c14] border-b border-white/[0.04]">
          <span className="text-[11px] text-white/50">初始化播放器...</span>
        </div>
        <div className="flex-1 flex items-center justify-center bg-black">
          <div className="flex flex-col items-center gap-2">
            <Loader2 className="w-8 h-8 animate-spin text-cyan-400" />
            <span className="text-white/40 text-sm">检测硬件加速支持...</span>
          </div>
        </div>
        <div className="flex-shrink-0 h-12 bg-[#0c0c14] border-t border-white/[0.04]" />
      </div>
    );
  }
  
  // ========== WebCodecs 模式 ==========
  if (useWebCodecs) {
    return (
      <Suspense fallback={
        <div className="flex-1 flex items-center justify-center bg-black">
          <Loader2 className="w-8 h-8 animate-spin text-cyan-400" />
        </div>
      }>
        <WebCodecsPlayer
          currentTime={currentTime}
          isPlaying={isPlaying}
          duration={duration}
          currentClip={currentClip}
          clips={clips}
          subtitles={[]}
          onPlay={onPlay}
          onPause={onPause}
          onSeek={onSeek}
          onTimeUpdate={onTimeUpdate}
          selectedAsset={selectedAsset}
        />
      </Suspense>
    );
  }
  
  // ========== HTML5 降级模式 ==========
  return (
    <div className="flex-1 flex flex-col bg-[#0a0a10] min-h-0">
      {/* 标题栏 */}
      <div className="flex-shrink-0 h-8 flex items-center justify-center bg-[#0c0c14] border-b border-white/[0.04] relative">
        <span className="text-[11px] text-white/50">
          {isAssetMode ? '素材预览' : '专业播放器'}
        </span>
        {/* 状态指示 */}
        {!isAssetMode && (
          <div className="absolute right-3 flex items-center gap-2">
            {isElectron() && (
              <span className="text-[9px] text-green-400/60 bg-green-400/10 px-1.5 py-0.5 rounded">
                file://
              </span>
            )}
            {currentProxyInfo?.status === 'ready' && (
              <span className="text-[9px] text-cyan-400/60 bg-cyan-400/10 px-1.5 py-0.5 rounded">
                代理
              </span>
            )}
            <span className="text-[9px] text-white/40 bg-white/5 px-1.5 py-0.5 rounded">
              HTML5
            </span>
          </div>
        )}
      </div>

      {/* 预览区域 */}
      <div className="flex-1 flex items-center justify-center p-4 min-h-0 bg-black">
        {renderPreviewContent()}
      </div>
      
      {/* 控制栏 */}
      <div className="flex-shrink-0 h-12 bg-[#0c0c14] border-t border-white/[0.04] flex items-center justify-between px-4">
        <div className="flex items-center gap-1.5 text-[11px] font-mono min-w-[100px]">
          <span className="text-cyan-400">{formatTime(displayTime)}</span>
          <span className="text-white/20">/</span>
          <span className="text-white/40">{formatTime(displayDuration)}</span>
        </div>

        <button
          onClick={handlePlayPause}
          disabled={isLoading}
          className="w-9 h-9 rounded-full bg-white/10 hover:bg-white/15 
                   flex items-center justify-center transition-colors
                   disabled:opacity-50 disabled:cursor-not-allowed"
          title={displayIsPlaying ? '暂停' : '播放'}
        >
          {isLoading ? (
            <Loader2 size={16} className="text-white/80 animate-spin" />
          ) : displayIsPlaying ? (
            <Pause size={16} className="text-white/80" />
          ) : (
            <Play size={16} className="text-white/80 ml-0.5" />
          )}
        </button>

        <div className="min-w-[100px] flex justify-end">
          <button
            onClick={toggleMute}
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
