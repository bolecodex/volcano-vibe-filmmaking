/**
 * SimplePlayer - 简单稳定的播放器组件
 * 
 * 核心原则：
 * - 最小化 useEffect 数量
 * - 使用 ref 而不是 state 来避免不必要的重渲染
 * - 视频播放由 video 元素自身驱动，不频繁 seek
 */

import React, { useRef, useEffect, useState, useCallback, useMemo } from 'react';
import {
  Play,
  Pause,
  Volume2,
  VolumeX,
  Loader2,
  Film,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import type { TimelineClip } from '../context/JianyingDraftContext';

// ============================================================================
//                              常量
// ============================================================================

const MICROSECONDS_PER_MS = 1000;

// ============================================================================
//                              类型定义
// ============================================================================

interface SelectedAsset {
  id: string;
  type: 'image' | 'video';
  url: string;
  thumbnailUrl?: string;
  duration?: number;
}

interface SimplePlayerProps {
  // 时间状态
  currentTimeMs: number;
  isPlaying: boolean;
  totalDurationMs: number;
  
  // 片段数据
  clips: TimelineClip[];
  
  // 可选：素材预览模式
  selectedAsset?: SelectedAsset | null;
  
  // 回调
  onPlay: () => void;
  onPause: () => void;
  onSeek: (timeMs: number) => void;
  onTimeUpdate?: (timeMs: number) => void;
}

// ============================================================================
//                              工具函数
// ============================================================================

function formatTime(ms: number): string {
  if (!Number.isFinite(ms) || ms < 0) return '00:00:00';
  
  const totalSeconds = Math.floor(ms / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  const frames = Math.floor((ms % 1000) / 33.33);
  
  if (hours > 0) {
    return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
  }
  return `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}:${frames.toString().padStart(2, '0')}`;
}

// 计算当前片段
function getClipAtTime(clips: TimelineClip[], timeMs: number): TimelineClip | null {
  const timeMicros = timeMs * MICROSECONDS_PER_MS;
  
  for (const clip of clips) {
    const clipEnd = clip.startTime + clip.duration;
    if (timeMicros >= clip.startTime && timeMicros < clipEnd) {
      return clip;
    }
  }
  
  // 超出范围返回最后一个
  if (clips.length > 0) {
    return clips[clips.length - 1];
  }
  
  return null;
}

// ============================================================================
//                              组件
// ============================================================================

export default function SimplePlayer({
  currentTimeMs,
  isPlaying,
  totalDurationMs,
  clips,
  selectedAsset,
  onPlay,
  onPause,
  onSeek,
  onTimeUpdate,
}: SimplePlayerProps) {
  // ========== Refs ==========
  const videoRef = useRef<HTMLVideoElement>(null);
  const assetVideoRef = useRef<HTMLVideoElement>(null);
  const currentClipIdRef = useRef<string | null>(null);
  const isSeekingRef = useRef(false);
  const lastSyncTimeRef = useRef(0);
  
  // ========== 本地状态（最小化）==========
  const [isMuted, setIsMuted] = useState(false);
  const [isVideoLoading, setIsVideoLoading] = useState(false);
  
  // 素材预览状态
  const [assetVideoTime, setAssetVideoTime] = useState(0);
  const [assetVideoDuration, setAssetVideoDuration] = useState(0);
  const [assetIsPlaying, setAssetIsPlaying] = useState(false);
  
  // ========== 计算当前片段 ==========
  const currentClip = useMemo(() => {
    return getClipAtTime(clips, currentTimeMs);
  }, [clips, currentTimeMs]);
  
  // ========== 判断模式 ==========
  const isAssetMode = !!selectedAsset;
  
  // ========== 核心：视频源切换（仅在片段 ID 变化时）==========
  useEffect(() => {
    if (isAssetMode) return;
    if (!currentClip) return;
    if (currentClip.assetType !== 'video') return;
    
    const video = videoRef.current;
    if (!video) return;
    
    // 只在片段真正切换时才更新视频源
    if (currentClip.id !== currentClipIdRef.current) {
      console.log('[SimplePlayer] 切换视频:', currentClipIdRef.current, '->', currentClip.id);
      currentClipIdRef.current = currentClip.id;
      
      // 检查是否需要切换源
      const currentSrc = video.src;
      const targetSrc = currentClip.sourceUrl;
      
      // 简单的源比较（避免 URL 编码问题）
      if (!currentSrc || !currentSrc.includes(targetSrc.split('/').pop() || '')) {
        setIsVideoLoading(true);
        video.src = targetSrc;
        video.load();
      }
      
      // 跳转到片段内正确位置
      const clipStartMs = currentClip.startTime / MICROSECONDS_PER_MS;
      const offsetSeconds = (currentTimeMs - clipStartMs) / 1000;
      
      video.onloadeddata = () => {
        setIsVideoLoading(false);
        video.currentTime = Math.max(0, offsetSeconds);
        if (isPlaying) {
          video.play().catch(() => {});
        }
      };
    }
  }, [currentClip?.id]); // 只依赖 id，不依赖整个对象
  
  // ========== 播放/暂停控制 ==========
  useEffect(() => {
    if (isAssetMode) return;
    
    const video = videoRef.current;
    if (!video) return;
    if (video.readyState < 2) return; // 还没准备好
    
    if (isPlaying && video.paused) {
      video.play().catch(() => {});
    } else if (!isPlaying && !video.paused) {
      video.pause();
    }
  }, [isPlaying, isAssetMode]);
  
  // ========== Seek 控制（仅在暂停时从外部同步）==========
  useEffect(() => {
    if (isAssetMode) return;
    if (isPlaying) return; // 播放时不从外部同步
    if (!currentClip || currentClip.assetType !== 'video') return;
    
    const video = videoRef.current;
    if (!video || video.readyState < 1) return;
    
    // 防抖：100ms 内不重复 seek
    const now = Date.now();
    if (now - lastSyncTimeRef.current < 100) return;
    
    const clipStartMs = currentClip.startTime / MICROSECONDS_PER_MS;
    const targetVideoTime = (currentTimeMs - clipStartMs) / 1000;
    
    // 只有偏差超过阈值才调整
    if (Math.abs(video.currentTime - targetVideoTime) > 0.1) {
      lastSyncTimeRef.current = now;
      video.currentTime = Math.max(0, targetVideoTime);
    }
  }, [currentTimeMs, isPlaying, isAssetMode]);
  
  // ========== 视频事件：同步时间到外部 ==========
  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;
    
    const handleTimeUpdate = () => {
      if (isAssetMode) return;
      if (!currentClip) return;
      if (!isPlaying) return;
      
      // 计算时间轴时间
      const clipStartMs = currentClip.startTime / MICROSECONDS_PER_MS;
      const timelineMs = clipStartMs + video.currentTime * 1000;
      
      onTimeUpdate?.(timelineMs);
    };
    
    const handleEnded = () => {
      onPause();
    };
    
    const handleCanPlay = () => {
      setIsVideoLoading(false);
    };
    
    const handleWaiting = () => {
      setIsVideoLoading(true);
    };
    
    const handlePlaying = () => {
      setIsVideoLoading(false);
    };
    
    video.addEventListener('timeupdate', handleTimeUpdate);
    video.addEventListener('ended', handleEnded);
    video.addEventListener('canplay', handleCanPlay);
    video.addEventListener('waiting', handleWaiting);
    video.addEventListener('playing', handlePlaying);
    
    return () => {
      video.removeEventListener('timeupdate', handleTimeUpdate);
      video.removeEventListener('ended', handleEnded);
      video.removeEventListener('canplay', handleCanPlay);
      video.removeEventListener('waiting', handleWaiting);
      video.removeEventListener('playing', handlePlaying);
    };
  }, [currentClip, isPlaying, isAssetMode, onTimeUpdate, onPause]);
  
  // ========== 音量同步 ==========
  useEffect(() => {
    const video = videoRef.current;
    if (video) {
      video.muted = isMuted;
    }
    const assetVideo = assetVideoRef.current;
    if (assetVideo) {
      assetVideo.muted = isMuted;
    }
  }, [isMuted]);
  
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
  
  // 重置素材预览状态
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
  
  const handleStepForward = useCallback(() => {
    if (!isAssetMode) {
      onSeek(currentTimeMs + 33.33);
    }
  }, [isAssetMode, currentTimeMs, onSeek]);
  
  const handleStepBackward = useCallback(() => {
    if (!isAssetMode) {
      onSeek(Math.max(0, currentTimeMs - 33.33));
    }
  }, [isAssetMode, currentTimeMs, onSeek]);
  
  const toggleMute = useCallback(() => {
    setIsMuted(prev => !prev);
  }, []);
  
  // ========== 显示信息 ==========
  const displayTime = isAssetMode ? assetVideoTime : currentTimeMs;
  const displayDuration = isAssetMode 
    ? (selectedAsset?.type === 'video' ? assetVideoDuration : 5000)
    : totalDurationMs;
  const displayIsPlaying = isAssetMode ? assetIsPlaying : isPlaying;
  
  // ========== 渲染视频内容 ==========
  const renderVideoContent = () => {
    if (!currentClip) return null;
    
    if (currentClip.assetType === 'video') {
      return (
        <div className="relative w-full h-full flex items-center justify-center">
          {/* 缩略图占位 */}
          {isVideoLoading && currentClip.thumbnailUrl && (
            <img
              src={currentClip.thumbnailUrl}
              alt=""
              className="absolute inset-0 w-full h-full object-contain"
            />
          )}
          
          {/* 主视频 */}
          <video
            ref={videoRef}
            className="w-full h-full object-contain"
            style={{ 
              opacity: isVideoLoading ? 0 : 1,
              transition: 'opacity 0.15s ease-out',
            }}
            muted={isMuted}
            playsInline
            preload="auto"
          />
          
          {/* 加载指示 */}
          {isVideoLoading && (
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
      <div className="flex-shrink-0 h-8 flex items-center justify-center px-3 bg-[#0c0c14] border-b border-white/[0.04]">
        <span className="text-[11px] text-white/50">
          {isAssetMode ? '素材预览' : '播放器'}
        </span>
      </div>
      
      {/* 预览区域 */}
      <div className="flex-1 flex items-center justify-center p-4 min-h-0 bg-black">
        {renderPreviewContent()}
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
          <button
            onClick={handleStepBackward}
            disabled={isAssetMode}
            className="w-8 h-8 rounded-lg hover:bg-white/10 flex items-center justify-center
                     transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
            title="后退一帧"
          >
            <ChevronLeft size={16} className="text-white/60" />
          </button>
          
          <button
            onClick={handlePlayPause}
            className="w-10 h-10 rounded-full bg-white/10 hover:bg-white/15 
                     flex items-center justify-center transition-colors"
            title={displayIsPlaying ? '暂停' : '播放'}
          >
            {isVideoLoading && !isAssetMode ? (
              <Loader2 size={18} className="text-white/80 animate-spin" />
            ) : displayIsPlaying ? (
              <Pause size={18} className="text-white/80" />
            ) : (
              <Play size={18} className="text-white/80 ml-0.5" />
            )}
          </button>
          
          <button
            onClick={handleStepForward}
            disabled={isAssetMode}
            className="w-8 h-8 rounded-lg hover:bg-white/10 flex items-center justify-center
                     transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
            title="前进一帧"
          >
            <ChevronRight size={16} className="text-white/60" />
          </button>
        </div>
        
        {/* 右侧：音量 */}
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
