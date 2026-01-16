/**
 * EnginePlayer - 基于 PlaybackEngine 的专业播放器
 * 
 * 核心特性：
 * 1. 统一时钟控制：使用 ClockSource 确保播放器与时间轴精确同步
 * 2. 帧精确控制：支持逐帧前进/后退
 * 3. 音视频同步：AudioEngine 与视频自动同步
 * 4. 快速 Seek：优化的跳转响应
 * 5. 预加载：智能预加载后续片段
 */

import React, { 
  useRef, 
  useEffect, 
  useState, 
  useCallback, 
  useMemo,
  forwardRef,
  useImperativeHandle,
} from 'react';
import {
  Play,
  Pause,
  SkipBack,
  SkipForward,
  Volume2,
  VolumeX,
  Loader2,
  Film,
  ChevronLeft,
  ChevronRight,
  Maximize2,
} from 'lucide-react';
import { usePlaybackEngine } from '../hooks/usePlaybackEngine';
import { TimelineClip } from '../engine';

// ========== 常量 ==========

const MICROSECONDS_PER_MS = 1000;

// ========== 类型定义 ==========

interface SelectedAsset {
  id: string;
  type: 'image' | 'video';
  url: string;
  thumbnailUrl?: string;
  duration?: number;
  sceneName?: string;
  shotNumber?: number;
}

interface EnginePlayerProps {
  // 外部状态（由父组件控制）
  currentTime: number;        // 毫秒
  isPlaying: boolean;
  duration: number;           // 毫秒
  
  // 数据
  currentClip: TimelineClip | null;
  clips: TimelineClip[];
  
  // 可选：素材预览
  selectedAsset?: SelectedAsset | null;
  
  // 回调
  onPlay: () => void;
  onPause: () => void;
  onSeek: (timeMs: number) => void;
  onTimeUpdate?: (timeMs: number) => void;
}

export interface EnginePlayerHandle {
  play: () => Promise<void>;
  pause: () => void;
  seekToTime: (timeMs: number) => Promise<void>;
  stepForward: () => Promise<void>;
  stepBackward: () => Promise<void>;
  toggleMute: () => void;
}

// ========== 工具函数 ==========

function formatTime(ms: number): string {
  if (!Number.isFinite(ms) || ms < 0) return '00:00';
  
  const totalSeconds = Math.floor(ms / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  const frames = Math.floor((ms % 1000) / 33.33); // 30fps
  
  if (hours > 0) {
    return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
  }
  return `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}:${frames.toString().padStart(2, '0')}`;
}

function formatTimecode(ms: number, frameRate: number = 30): string {
  if (!Number.isFinite(ms) || ms < 0) return '00:00:00:00';
  
  const totalSeconds = Math.floor(ms / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  const frames = Math.floor((ms % 1000) / (1000 / frameRate));
  
  return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}:${frames.toString().padStart(2, '0')}`;
}

// ========== EnginePlayer 组件 ==========

const EnginePlayer = forwardRef<EnginePlayerHandle, EnginePlayerProps>((props, ref) => {
  const {
    currentTime,
    isPlaying,
    duration,
    currentClip,
    clips,
    selectedAsset,
    onPlay,
    onPause,
    onSeek,
    onTimeUpdate,
  } = props;
  
  // ========== Refs ==========
  const videoContainerRef = useRef<HTMLDivElement>(null);
  const mainVideoRef = useRef<HTMLVideoElement>(null);
  const assetVideoRef = useRef<HTMLVideoElement>(null);
  
  // ========== 播放引擎 ==========
  const {
    isPlaying: engineIsPlaying,
    currentTime: engineTime,
    duration: engineDuration,
    volume,
    isMuted,
    currentClip: engineCurrentClip,
    isReady,
    play: enginePlay,
    pause: enginePause,
    seekToTime: engineSeekToTime,
    stepForward: engineStepForward,
    stepBackward: engineStepBackward,
    setVolume,
    setMute,
    toggleMute,
    setPlaybackRate,
  } = usePlaybackEngine({
    clips,
    initialTime: currentTime,
    autoPreload: true,
    onTimeUpdate: (timeMs) => {
      onTimeUpdate?.(timeMs);
    },
    onClipChange: (clip) => {
      console.log('[EnginePlayer] 片段切换:', clip?.id);
    },
    onPlayStateChange: (playing) => {
      if (playing && !isPlaying) {
        onPlay();
      } else if (!playing && isPlaying) {
        onPause();
      }
    },
  });
  
  // ========== 状态 ==========
  const [isLoading, setIsLoading] = useState(false);
  const [videoReady, setVideoReady] = useState(false);
  
  // ========== 素材预览状态 ==========
  const [assetVideoTime, setAssetVideoTime] = useState(0);
  const [assetVideoDuration, setAssetVideoDuration] = useState(0);
  const [assetIsPlaying, setAssetIsPlaying] = useState(false);
  
  // ========== 判断模式 ==========
  const isAssetMode = !!selectedAsset;
  
  // ========== 暴露方法 ==========
  useImperativeHandle(ref, () => ({
    play: enginePlay,
    pause: enginePause,
    seekToTime: engineSeekToTime,
    stepForward: engineStepForward,
    stepBackward: engineStepBackward,
    toggleMute,
  }), [enginePlay, enginePause, engineSeekToTime, engineStepForward, engineStepBackward, toggleMute]);
  
  // ========== 同步外部播放状态 ==========
  useEffect(() => {
    if (isAssetMode) return;
    
    if (isPlaying && !engineIsPlaying) {
      enginePlay();
    } else if (!isPlaying && engineIsPlaying) {
      enginePause();
    }
  }, [isPlaying, engineIsPlaying, isAssetMode, enginePlay, enginePause]);
  
  // ========== 同步外部时间（仅在暂停时） ==========
  useEffect(() => {
    if (isAssetMode) return;
    if (isPlaying) return;
    
    const diff = Math.abs(currentTime - engineTime);
    if (diff > 100) {
      engineSeekToTime(currentTime);
    }
  }, [currentTime, engineTime, isPlaying, isAssetMode, engineSeekToTime]);
  
  // ========== 加载视频 ==========
  useEffect(() => {
    if (isAssetMode) return;
    if (!currentClip) return;
    if (currentClip.assetType !== 'video') return;
    
    const video = mainVideoRef.current;
    if (!video) return;
    
    // 检查是否需要切换源
    const currentSrc = video.currentSrc || video.src;
    if (currentSrc !== currentClip.sourceUrl) {
      setIsLoading(true);
      setVideoReady(false);
      video.src = currentClip.sourceUrl;
      video.load();
    }
  }, [currentClip?.id, currentClip?.sourceUrl, isAssetMode]);
  
  // ========== 视频事件处理 ==========
  useEffect(() => {
    const video = mainVideoRef.current;
    if (!video) return;
    
    const handleCanPlay = () => {
      setIsLoading(false);
      setVideoReady(true);
    };
    
    const handleWaiting = () => {
      setIsLoading(true);
    };
    
    const handlePlaying = () => {
      setIsLoading(false);
    };
    
    const handleTimeUpdate = () => {
      // 由引擎控制，这里不处理
    };
    
    const handleError = (e: Event) => {
      console.error('[EnginePlayer] 视频错误:', e);
      setIsLoading(false);
    };
    
    video.addEventListener('canplay', handleCanPlay);
    video.addEventListener('waiting', handleWaiting);
    video.addEventListener('playing', handlePlaying);
    video.addEventListener('timeupdate', handleTimeUpdate);
    video.addEventListener('error', handleError);
    
    return () => {
      video.removeEventListener('canplay', handleCanPlay);
      video.removeEventListener('waiting', handleWaiting);
      video.removeEventListener('playing', handlePlaying);
      video.removeEventListener('timeupdate', handleTimeUpdate);
      video.removeEventListener('error', handleError);
    };
  }, []);
  
  // ========== 同步视频播放状态 ==========
  useEffect(() => {
    if (isAssetMode) return;
    
    const video = mainVideoRef.current;
    if (!video || !videoReady) return;
    
    if (isPlaying) {
      video.play().catch(() => {});
    } else {
      video.pause();
    }
  }, [isPlaying, videoReady, isAssetMode]);
  
  // ========== 同步视频时间 ==========
  useEffect(() => {
    if (isAssetMode) return;
    if (!currentClip || currentClip.assetType !== 'video') return;
    
    const video = mainVideoRef.current;
    if (!video || !videoReady) return;
    
    // 计算视频内时间
    const clipStartMs = currentClip.startTime / MICROSECONDS_PER_MS;
    const offsetInClip = currentTime - clipStartMs;
    const videoTimeSeconds = Math.max(0, offsetInClip / 1000);
    
    // 只在暂停时或偏差较大时同步
    if (!isPlaying || Math.abs(video.currentTime - videoTimeSeconds) > 0.1) {
      video.currentTime = videoTimeSeconds;
    }
  }, [currentTime, currentClip, isPlaying, videoReady, isAssetMode]);
  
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
  
  // ========== 控制处理 ==========
  
  const handlePlayPause = useCallback(() => {
    if (isAssetMode && selectedAsset?.type === 'video') {
      const video = assetVideoRef.current;
      if (!video) return;
      
      if (assetIsPlaying) {
        video.pause();
        setAssetIsPlaying(false);
      } else {
        video.play();
        setAssetIsPlaying(true);
      }
    } else {
      if (isPlaying) {
        onPause();
      } else {
        onPlay();
      }
    }
  }, [isAssetMode, selectedAsset, assetIsPlaying, isPlaying, onPlay, onPause]);
  
  const handleStepForward = useCallback(async () => {
    if (isAssetMode) return;
    await engineStepForward();
    onSeek(engineTime + 33.33); // 一帧
  }, [isAssetMode, engineStepForward, engineTime, onSeek]);
  
  const handleStepBackward = useCallback(async () => {
    if (isAssetMode) return;
    await engineStepBackward();
    onSeek(Math.max(0, engineTime - 33.33));
  }, [isAssetMode, engineStepBackward, engineTime, onSeek]);
  
  const handleVolumeToggle = useCallback(() => {
    toggleMute();
    
    // 同步到视频元素
    if (mainVideoRef.current) {
      mainVideoRef.current.muted = !isMuted;
    }
    if (assetVideoRef.current) {
      assetVideoRef.current.muted = !isMuted;
    }
  }, [toggleMute, isMuted]);
  
  // ========== 显示信息 ==========
  const displayTime = isAssetMode ? assetVideoTime : currentTime;
  const displayDuration = isAssetMode 
    ? (selectedAsset?.type === 'video' ? assetVideoDuration : 5000)
    : duration;
  const displayIsPlaying = isAssetMode ? assetIsPlaying : isPlaying;
  
  // ========== 渲染视频内容 ==========
  const renderVideoContent = () => {
    if (!currentClip) return null;
    
    if (currentClip.assetType === 'video') {
      return (
        <div className="relative w-full h-full flex items-center justify-center">
          {/* 缩略图占位（加载时显示） */}
          {(isLoading || !videoReady) && currentClip.thumbnailUrl && (
            <img
              src={currentClip.thumbnailUrl}
              alt=""
              className="absolute inset-0 w-full h-full object-contain"
            />
          )}
          
          {/* 主视频 */}
          <video
            ref={mainVideoRef}
            className="w-full h-full object-contain"
            style={{ 
              opacity: videoReady ? 1 : 0,
              transition: 'opacity 0.1s ease-out',
            }}
            muted={isMuted}
            playsInline
            preload="auto"
          />
          
          {/* 加载指示 */}
          {isLoading && (
            <div className="absolute inset-0 flex items-center justify-center bg-black/30">
              <Loader2 className="w-8 h-8 animate-spin text-cyan-400" />
            </div>
          )}
        </div>
      );
    }
    
    // 图片
    if (currentClip.thumbnailUrl || currentClip.sourceUrl) {
      return (
        <img
          src={currentClip.sourceUrl || currentClip.thumbnailUrl}
          alt=""
          className="max-w-full max-h-full object-contain rounded-lg"
        />
      );
    }
    
    return null;
  };
  
  // ========== 渲染预览内容 ==========
  const renderPreviewContent = () => {
    // 素材预览模式
    if (isAssetMode && selectedAsset) {
      return (
        <div className="relative w-full h-full flex items-center justify-center">
          {selectedAsset.type === 'video' ? (
            <video
              ref={assetVideoRef}
              src={selectedAsset.url}
              className="max-w-full max-h-full rounded-lg"
              muted={isMuted}
              playsInline
              preload="auto"
            />
          ) : (
            <img
              src={selectedAsset.url}
              alt=""
              className="max-w-full max-h-full object-contain rounded-lg"
            />
          )}
        </div>
      );
    }
    
    // 时间轴预览模式
    if (currentClip) {
      return renderVideoContent();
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
      <div className="flex-shrink-0 h-8 flex items-center justify-between px-3 bg-[#0c0c14] border-b border-white/[0.04]">
        <span className="text-[11px] text-white/50">
          {isAssetMode ? '素材预览' : '专业播放器'}
        </span>
        
        <div className="flex items-center gap-2">
          {/* 状态标签 */}
          <span className="text-[9px] text-green-400/60 bg-green-400/10 px-1.5 py-0.5 rounded">
            Engine
          </span>
          {isReady && (
            <span className="text-[9px] text-cyan-400/60 bg-cyan-400/10 px-1.5 py-0.5 rounded">
              Ready
            </span>
          )}
        </div>
      </div>
      
      {/* 预览区域 */}
      <div 
        ref={videoContainerRef}
        className="flex-1 flex items-center justify-center p-4 min-h-0 bg-black"
      >
        {renderPreviewContent()}
      </div>
      
      {/* 时间码显示 */}
      <div className="flex-shrink-0 h-6 flex items-center justify-center bg-[#0c0c14] border-t border-white/[0.04]">
        <span className="text-[10px] font-mono text-cyan-400">
          {formatTimecode(displayTime)}
        </span>
        <span className="text-[10px] font-mono text-white/20 mx-2">/</span>
        <span className="text-[10px] font-mono text-white/40">
          {formatTimecode(displayDuration)}
        </span>
      </div>
      
      {/* 控制栏 */}
      <div className="flex-shrink-0 h-12 bg-[#0c0c14] border-t border-white/[0.04] flex items-center justify-between px-4">
        {/* 左侧：时间 */}
        <div className="flex items-center gap-1.5 text-[11px] font-mono min-w-[100px]">
          <span className="text-cyan-400">{formatTime(displayTime)}</span>
          <span className="text-white/20">/</span>
          <span className="text-white/40">{formatTime(displayDuration)}</span>
        </div>
        
        {/* 中间：播放控制 */}
        <div className="flex items-center gap-1">
          {/* 后退一帧 */}
          <button
            onClick={handleStepBackward}
            disabled={isAssetMode}
            className="w-8 h-8 rounded-lg hover:bg-white/10 flex items-center justify-center
                     transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
            title="后退一帧 (←)"
          >
            <ChevronLeft size={16} className="text-white/60" />
          </button>
          
          {/* 播放/暂停 */}
          <button
            onClick={handlePlayPause}
            className="w-10 h-10 rounded-full bg-white/10 hover:bg-white/15 
                     flex items-center justify-center transition-colors"
            title={displayIsPlaying ? '暂停 (Space)' : '播放 (Space)'}
          >
            {isLoading ? (
              <Loader2 size={18} className="text-white/80 animate-spin" />
            ) : displayIsPlaying ? (
              <Pause size={18} className="text-white/80" />
            ) : (
              <Play size={18} className="text-white/80 ml-0.5" />
            )}
          </button>
          
          {/* 前进一帧 */}
          <button
            onClick={handleStepForward}
            disabled={isAssetMode}
            className="w-8 h-8 rounded-lg hover:bg-white/10 flex items-center justify-center
                     transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
            title="前进一帧 (→)"
          >
            <ChevronRight size={16} className="text-white/60" />
          </button>
        </div>
        
        {/* 右侧：音量 */}
        <div className="min-w-[100px] flex justify-end">
          <button
            onClick={handleVolumeToggle}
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
});

EnginePlayer.displayName = 'EnginePlayer';

export default EnginePlayer;
