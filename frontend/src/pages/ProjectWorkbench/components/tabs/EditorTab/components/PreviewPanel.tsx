/**
 * PreviewPanel - 预览面板组件（专业级优化版）
 * 
 * 核心改进：
 * 1. 视频主导时间：播放时由视频 timeupdate 驱动轨道时间
 * 2. 多视频预加载：维护 2 个 video 元素，预加载相邻片段
 * 3. 无缝切换：片段边界自动切换预加载的视频
 */
import React, { useRef, useEffect, useState, useCallback } from 'react';
import {
  Play,
  Pause,
  Film,
  Volume2,
  VolumeX,
} from 'lucide-react';

// 时间常量
const MICROSECONDS_PER_SECOND = 1_000_000;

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

interface PreviewPanelProps {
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
  onTimeUpdate?: (time: number) => void;  // 新增：视频时间更新回调
  onRateChange?: (rate: number) => void;
  selectedAsset?: SelectedAsset | null;
}

// 视频缓冲状态
interface VideoBuffer {
  clipId: string;
  clip: TimelineClip | null;
  ready: boolean;
}

// 格式化时间 HH:MM:SS（带边界检查）
const formatTime = (ms: number): string => {
  // 边界检查：处理 NaN、undefined、负数等情况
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

export default function PreviewPanel({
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
}: PreviewPanelProps) {
  // ========== 双视频预加载引用 ==========
  const videoARef = useRef<HTMLVideoElement>(null);
  const videoBRef = useRef<HTMLVideoElement>(null);
  const assetVideoRef = useRef<HTMLVideoElement>(null);
  
  // ========== 当前活跃的视频 ==========
  const [activeVideo, setActiveVideo] = useState<'A' | 'B'>('A');
  
  // ========== 缓冲状态 ==========
  const [bufferA, setBufferA] = useState<VideoBuffer>({ clipId: '', clip: null, ready: false });
  const [bufferB, setBufferB] = useState<VideoBuffer>({ clipId: '', clip: null, ready: false });
  
  // ========== 素材预览状态 ==========
  const [assetVideoTime, setAssetVideoTime] = useState(0);
  const [assetVideoDuration, setAssetVideoDuration] = useState(0);
  const [assetIsPlaying, setAssetIsPlaying] = useState(false);
  
  // ========== 静音状态 ==========
  const [isMuted, setIsMuted] = useState(false);
  
  // ========== Refs 用于避免闭包问题 ==========
  const currentTimeRef = useRef(currentTime);
  const isPlayingRef = useRef(isPlaying);
  const currentClipRef = useRef(currentClip);
  const clipsRef = useRef(clips);
  
  // 同步更新 refs
  useEffect(() => { currentTimeRef.current = currentTime; }, [currentTime]);
  useEffect(() => { isPlayingRef.current = isPlaying; }, [isPlaying]);
  useEffect(() => { currentClipRef.current = currentClip; }, [currentClip]);
  useEffect(() => { clipsRef.current = clips; }, [clips]);
  
  // 判断当前模式
  const isAssetMode = !!selectedAsset;
  
  // ========== 获取当前活跃的视频和缓冲 ==========
  const getActiveVideoRef = useCallback(() => {
    return activeVideo === 'A' ? videoARef : videoBRef;
  }, [activeVideo]);
  
  const getInactiveVideoRef = useCallback(() => {
    return activeVideo === 'A' ? videoBRef : videoARef;
  }, [activeVideo]);
  
  const getActiveBuffer = useCallback(() => {
    return activeVideo === 'A' ? bufferA : bufferB;
  }, [activeVideo, bufferA, bufferB]);
  
  const getInactiveBuffer = useCallback(() => {
    return activeVideo === 'A' ? bufferB : bufferA;
  }, [activeVideo, bufferA, bufferB]);
  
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
    return trackTimeMicros / 1000;  // 返回毫秒
  }, []);
  
  // ========== 查找下一个视频片段 ==========
  const findNextVideoClip = useCallback((currentClipId: string): TimelineClip | null => {
    const currentIndex = clips.findIndex(c => c.id === currentClipId);
    if (currentIndex === -1) return null;
    
    for (let i = currentIndex + 1; i < clips.length; i++) {
      if (clips[i].assetType === 'video' && clips[i].sourceUrl) {
        return clips[i];
      }
    }
    return null;
  }, [clips]);
  
  // ========== 查找接下来的多个视频片段（用于预加载）==========
  const findUpcomingVideoClips = useCallback((currentClipId: string, count: number = 3): TimelineClip[] => {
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
  
  // ========== 视频预加载池（缓存多个视频元素）==========
  const preloadPoolRef = useRef<Map<string, HTMLVideoElement>>(new Map());
  
  // 预加载多个视频片段
  const preloadMultipleClips = useCallback((clipsToPreload: TimelineClip[]) => {
    const pool = preloadPoolRef.current;
    
    clipsToPreload.forEach(clip => {
      if (!pool.has(clip.id) && clip.sourceUrl) {
        const video = document.createElement('video');
        video.preload = 'auto';
        video.muted = true;
        video.src = clip.sourceUrl;
        video.load();
        pool.set(clip.id, video);
        console.log('[PreviewPanel] 预加载视频:', clip.id);
      }
    });
    
    // 清理不再需要的缓存（保留最近的 6 个）
    if (pool.size > 6) {
      const keys = Array.from(pool.keys());
      const toRemove = keys.slice(0, keys.length - 6);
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
  
  // 从预加载池获取视频
  const getPreloadedVideo = useCallback((clipId: string): HTMLVideoElement | null => {
    return preloadPoolRef.current.get(clipId) || null;
  }, []);
  
  // ========== 切换静音 ==========
  const toggleMute = useCallback(() => {
    setIsMuted(prev => !prev);
  }, []);
  
  // 同步静音状态
  useEffect(() => {
    if (videoARef.current) videoARef.current.muted = isMuted;
    if (videoBRef.current) videoBRef.current.muted = isMuted;
    if (assetVideoRef.current) assetVideoRef.current.muted = isMuted;
  }, [isMuted]);
  
  // ========== 视频时间更新处理（核心：视频主导时间）==========
  const handleVideoTimeUpdate = useCallback((video: HTMLVideoElement, buffer: VideoBuffer) => {
    if (!isPlayingRef.current) return;
    if (!buffer.clip) return;
    
    // 计算轨道时间
    const trackTime = calculateTrackTime(buffer.clip, video.currentTime);
    
    // 通知父组件更新时间（视频主导）
    onTimeUpdate?.(trackTime);
    
    // 检查是否接近片段结尾，准备切换
    const clipEndTime = buffer.clip.duration / MICROSECONDS_PER_SECOND;
    const timeToEnd = clipEndTime - video.currentTime;
    
    if (timeToEnd < 0.1 && timeToEnd > 0) {
      // 接近结尾，检查是否有下一个片段
      const nextClip = findNextVideoClip(buffer.clip.id);
      if (nextClip) {
        // 预加载应该已经完成，准备切换
        const inactiveBuffer = getInactiveBuffer();
        if (inactiveBuffer.clipId === nextClip.id && inactiveBuffer.ready) {
          console.log('[PreviewPanel] 准备切换到下一个片段');
        }
      }
    }
  }, [calculateTrackTime, onTimeUpdate, findNextVideoClip, getInactiveBuffer]);
  
  // ========== 视频结束处理 ==========
  const handleVideoEnded = useCallback((buffer: VideoBuffer) => {
    if (!buffer.clip) return;
    
    const nextClip = findNextVideoClip(buffer.clip.id);
    if (nextClip) {
      const inactiveBuffer = getInactiveBuffer();
      const inactiveVideo = getInactiveVideoRef().current;
      
      if (inactiveBuffer.clipId === nextClip.id && inactiveBuffer.ready && inactiveVideo) {
        console.log('[PreviewPanel] 切换到预加载的下一个片段:', nextClip.id);
        
        // 切换活跃视频
        setActiveVideo(prev => prev === 'A' ? 'B' : 'A');
        
        // 开始播放
        inactiveVideo.currentTime = 0;
        inactiveVideo.play().catch(() => {});
        
        // 暂停当前视频
        const activeVideo = getActiveVideoRef().current;
        if (activeVideo) {
          activeVideo.pause();
        }
        
        // 预加载下下个片段
        const nextNextClip = findNextVideoClip(nextClip.id);
        if (nextNextClip) {
          preloadClip(nextNextClip, activeVideo === 'A' ? 'A' : 'B');
        }
      } else {
        // 没有下一个视频片段了，暂停播放
        onPause();
      }
    } else {
      // 没有下一个片段，暂停
      onPause();
    }
  }, [findNextVideoClip, getInactiveBuffer, getInactiveVideoRef, getActiveVideoRef, onPause]);
  
  // ========== 预加载片段 ==========
  const preloadClip = useCallback((clip: TimelineClip, target: 'A' | 'B') => {
    const videoRef = target === 'A' ? videoARef : videoBRef;
    const setBuffer = target === 'A' ? setBufferA : setBufferB;
    const video = videoRef.current;
    
    if (!video) return;
    
    console.log('[PreviewPanel] 预加载片段:', clip.id, '到', target);
    
    setBuffer({ clipId: clip.id, clip, ready: false });
    video.src = clip.sourceUrl;
    video.load();
  }, []);
  
  // ========== 视频 A 就绪 ==========
  const handleVideoACanPlay = useCallback(() => {
    console.log('[PreviewPanel] Video A 就绪');
    setBufferA(prev => ({ ...prev, ready: true }));
    
    // 如果是当前活跃视频，设置时间并播放
    if (activeVideo === 'A') {
      const video = videoARef.current;
      const clip = currentClipRef.current;
      
      if (video && clip && clip.id === bufferA.clipId) {
        const videoTime = calculateVideoTime(clip, currentTimeRef.current);
        video.currentTime = videoTime;
        
        if (isPlayingRef.current) {
          video.play().catch(() => {});
        }
      }
    }
  }, [activeVideo, bufferA.clipId, calculateVideoTime]);
  
  // ========== 视频 B 就绪 ==========
  const handleVideoBCanPlay = useCallback(() => {
    console.log('[PreviewPanel] Video B 就绪');
    setBufferB(prev => ({ ...prev, ready: true }));
    
    // 如果是当前活跃视频，设置时间并播放
    if (activeVideo === 'B') {
      const video = videoBRef.current;
      const clip = currentClipRef.current;
      
      if (video && clip && clip.id === bufferB.clipId) {
        const videoTime = calculateVideoTime(clip, currentTimeRef.current);
        video.currentTime = videoTime;
        
        if (isPlayingRef.current) {
          video.play().catch(() => {});
        }
      }
    }
  }, [activeVideo, bufferB.clipId, calculateVideoTime]);
  
  // ========== 核心：加载当前片段和预加载多个后续片段 ==========
  useEffect(() => {
    if (isAssetMode) return;
    if (!currentClip) return;
    if (currentClip.assetType !== 'video') return;
    if (!currentClip.sourceUrl) return;
    
    const activeBuffer = getActiveBuffer();
    const inactiveBuffer = getInactiveBuffer();
    
    // 预加载接下来的多个视频片段（提前加载到预加载池）
    const upcomingClips = findUpcomingVideoClips(currentClip.id, 3);
    if (upcomingClips.length > 0) {
      preloadMultipleClips(upcomingClips);
    }
    
    // 检查当前片段是否已在某个 buffer 中
    if (activeBuffer.clipId === currentClip.id) {
      // 当前活跃 buffer 已经是这个片段
      if (activeBuffer.ready) {
        // 已就绪，确保时间正确
        const video = getActiveVideoRef().current;
        if (video && !isPlaying) {
          const videoTime = calculateVideoTime(currentClip, currentTime);
          const timeDiff = Math.abs(video.currentTime - videoTime);
          if (timeDiff > 0.1) {
            video.currentTime = videoTime;
          }
        }
      }
      
      // 预加载下一个片段到 inactive buffer
      const nextClip = findNextVideoClip(currentClip.id);
      if (nextClip && inactiveBuffer.clipId !== nextClip.id) {
        preloadClip(nextClip, activeVideo === 'A' ? 'B' : 'A');
      }
    } else if (inactiveBuffer.clipId === currentClip.id && inactiveBuffer.ready) {
      // 目标片段在 inactive buffer 中且已就绪，切换
      console.log('[PreviewPanel] 切换到已预加载的片段:', currentClip.id);
      
      const video = getInactiveVideoRef().current;
      if (video) {
        const videoTime = calculateVideoTime(currentClip, currentTime);
        video.currentTime = videoTime;
        
        if (isPlaying) {
          video.play().catch(() => {});
        }
      }
      
      // 暂停当前视频
      const activeVideo = getActiveVideoRef().current;
      if (activeVideo) {
        activeVideo.pause();
      }
      
      // 切换活跃状态
      setActiveVideo(prev => prev === 'A' ? 'B' : 'A');
      
      // 预加载下一个到原来的 active
      const nextClip = findNextVideoClip(currentClip.id);
      if (nextClip) {
        preloadClip(nextClip, activeVideo === 'A' ? 'A' : 'B');
      }
    } else {
      // 需要加载新片段 - 先检查预加载池
      const preloadedVideo = getPreloadedVideo(currentClip.id);
      
      if (preloadedVideo && preloadedVideo.readyState >= 3) {
        // 预加载池中有可用的视频，直接使用
        console.log('[PreviewPanel] 使用预加载池中的视频:', currentClip.id);
        
        const video = getActiveVideoRef().current;
        const setBuffer = activeVideo === 'A' ? setBufferA : setBufferB;
        
        if (video) {
          setBuffer({ clipId: currentClip.id, clip: currentClip, ready: false });
          video.src = currentClip.sourceUrl;
          video.load();
        }
      } else {
        // 需要加载新片段
        console.log('[PreviewPanel] 加载新片段:', currentClip.id);
        
        // 加载到当前活跃的 video
        const video = getActiveVideoRef().current;
        const setBuffer = activeVideo === 'A' ? setBufferA : setBufferB;
        
        if (video) {
          setBuffer({ clipId: currentClip.id, clip: currentClip, ready: false });
          video.src = currentClip.sourceUrl;
          video.load();
        }
      }
      
      // 同时预加载下一个到 inactive buffer
      const nextClip = findNextVideoClip(currentClip.id);
      if (nextClip) {
        preloadClip(nextClip, activeVideo === 'A' ? 'B' : 'A');
      }
    }
  }, [currentClip?.id, isAssetMode, findUpcomingVideoClips, preloadMultipleClips, getPreloadedVideo]);
  
  // ========== 暂停时的时间同步 ==========
  useEffect(() => {
    if (isAssetMode) return;
    if (isPlaying) return;  // 播放时由 timeupdate 驱动
    if (!currentClip || currentClip.assetType !== 'video') return;
    
    const activeBuffer = getActiveBuffer();
    if (!activeBuffer.ready || activeBuffer.clipId !== currentClip.id) return;
    
    const video = getActiveVideoRef().current;
    if (!video) return;
    
    // 暂停时精确同步时间
    const videoTime = calculateVideoTime(currentClip, currentTime);
    const timeDiff = Math.abs(video.currentTime - videoTime);
    
    if (timeDiff > 0.05) {
      video.currentTime = videoTime;
    }
  }, [currentTime, currentClip, isAssetMode, isPlaying, calculateVideoTime, getActiveBuffer, getActiveVideoRef]);
  
  // ========== 播放/暂停控制 ==========
  useEffect(() => {
    if (isAssetMode) return;
    if (!currentClip || currentClip.assetType !== 'video') return;
    
    const activeBuffer = getActiveBuffer();
    if (!activeBuffer.ready || activeBuffer.clipId !== currentClip.id) return;
    
    const video = getActiveVideoRef().current;
    if (!video) return;
    
    if (isPlaying) {
      // 开始播放前确保时间正确
      const videoTime = calculateVideoTime(currentClip, currentTime);
      const timeDiff = Math.abs(video.currentTime - videoTime);
      if (timeDiff > 0.1) {
        video.currentTime = videoTime;
      }
      video.play().catch(() => {});
    } else {
      video.pause();
    }
  }, [isPlaying, currentClip, isAssetMode, calculateVideoTime, getActiveBuffer, getActiveVideoRef, currentTime]);
  
  // ========== 视频事件绑定 ==========
  useEffect(() => {
    const videoA = videoARef.current;
    const videoB = videoBRef.current;
    
    if (!videoA || !videoB) return;
    
    const handleTimeUpdateA = () => handleVideoTimeUpdate(videoA, bufferA);
    const handleTimeUpdateB = () => handleVideoTimeUpdate(videoB, bufferB);
    const handleEndedA = () => handleVideoEnded(bufferA);
    const handleEndedB = () => handleVideoEnded(bufferB);
    
    videoA.addEventListener('timeupdate', handleTimeUpdateA);
    videoB.addEventListener('timeupdate', handleTimeUpdateB);
    videoA.addEventListener('ended', handleEndedA);
    videoB.addEventListener('ended', handleEndedB);
    
    return () => {
      videoA.removeEventListener('timeupdate', handleTimeUpdateA);
      videoB.removeEventListener('timeupdate', handleTimeUpdateB);
      videoA.removeEventListener('ended', handleEndedA);
      videoB.removeEventListener('ended', handleEndedB);
    };
  }, [bufferA, bufferB, handleVideoTimeUpdate, handleVideoEnded]);
  
  // ========== 素材模式事件 ==========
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

  // 计算显示信息
  const displayTime = isAssetMode ? assetVideoTime : currentTime;
  const displayDuration = isAssetMode 
    ? (selectedAsset?.type === 'video' ? assetVideoDuration : 5000)
    : duration;
  const displayIsPlaying = isAssetMode ? assetIsPlaying : isPlaying;

  // ========== 渲染视频内容 ==========
  const renderVideoContent = () => {
    if (!currentClip || currentClip.assetType !== 'video') return null;
    
    // 判断哪个视频应该显示
    const showVideoA = activeVideo === 'A' && bufferA.clipId === currentClip.id && bufferA.ready;
    const showVideoB = activeVideo === 'B' && bufferB.clipId === currentClip.id && bufferB.ready;
    const showThumbnail = !showVideoA && !showVideoB;
    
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
        {showThumbnail && !currentClip.thumbnailUrl && (
          <div className="flex items-center justify-center">
            <div className="animate-pulse text-white/30 text-sm">加载视频中...</div>
          </div>
        )}
        
        {/* Video A */}
        <video
          ref={videoARef}
          className="absolute inset-0 w-full h-full object-contain rounded-lg"
          style={{
            opacity: showVideoA ? 1 : 0,
            zIndex: showVideoA ? 10 : 1,
            pointerEvents: showVideoA ? 'auto' : 'none',
            transition: 'opacity 0.1s ease-out',
          }}
          muted={isMuted}
          playsInline
          preload="auto"
          onCanPlay={handleVideoACanPlay}
        />
        
        {/* Video B */}
        <video
          ref={videoBRef}
          className="absolute inset-0 w-full h-full object-contain rounded-lg"
          style={{
            opacity: showVideoB ? 1 : 0,
            zIndex: showVideoB ? 10 : 1,
            pointerEvents: showVideoB ? 'auto' : 'none',
            transition: 'opacity 0.1s ease-out',
          }}
          muted={isMuted}
          playsInline
          preload="auto"
          onCanPlay={handleVideoBCanPlay}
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

  return (
    <div className="flex-1 flex flex-col bg-[#0a0a10] min-h-0">
      <div className="flex-shrink-0 h-8 flex items-center justify-center bg-[#0c0c14] border-b border-white/[0.04]">
        <span className="text-[11px] text-white/50">
          {isAssetMode ? '素材预览' : '播放器'}
        </span>
      </div>

      <div className="flex-1 flex items-center justify-center p-4 min-h-0 bg-black">
        {renderPreviewContent()}
      </div>
      
      <div className="flex-shrink-0 h-12 bg-[#0c0c14] border-t border-white/[0.04] flex items-center justify-between px-4">
        <div className="flex items-center gap-1.5 text-[11px] font-mono min-w-[100px]">
          <span className="text-cyan-400">{formatTime(displayTime)}</span>
          <span className="text-white/20">/</span>
          <span className="text-white/40">{formatTime(displayDuration)}</span>
        </div>

        <button
          onClick={handlePlayPause}
          className="w-9 h-9 rounded-full bg-white/10 hover:bg-white/15 
                   flex items-center justify-center transition-colors"
          title={displayIsPlaying ? '暂停' : '播放'}
        >
          {displayIsPlaying ? (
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
