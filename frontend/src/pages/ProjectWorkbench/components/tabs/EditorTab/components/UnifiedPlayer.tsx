/**
 * UnifiedPlayer - 统一播放器（纯展示组件）
 * 
 * 核心原则：
 * - 完全由 Context 驱动，不维护内部时间状态
 * - 从 VideoPool 获取视频元素
 * - 职责单一：只负责渲染和同步视频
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
  SkipBack,
  SkipForward,
} from 'lucide-react';
import { useEditorPlayback } from '../context/EditorStateContext';
import { useVideoPool } from '../context/VideoPoolContext';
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

interface UnifiedPlayerProps {
  // 可选：素材预览模式
  selectedAsset?: SelectedAsset | null;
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

// ============================================================================
//                              组件
// ============================================================================

export default function UnifiedPlayer({ selectedAsset }: UnifiedPlayerProps) {
  // ========== Context ==========
  const {
    currentTimeMs,
    isPlaying,
    currentClip,
    clips,
    totalDurationMs,
    volume,
    isMuted,
    play,
    pause,
    togglePlayPause,
    stepForward,
    stepBackward,
    toggleMute,
    seek,
  } = useEditorPlayback();
  
  const { getVideo, getVideoState, preloadAround, isClipReady } = useVideoPool();
  
  // ========== Refs ==========
  const videoRef = useRef<HTMLVideoElement>(null);
  const assetVideoRef = useRef<HTMLVideoElement>(null);
  const lastClipIdRef = useRef<string | null>(null);
  
  // ========== 本地状态 ==========
  const [isVideoLoading, setIsVideoLoading] = useState(false);
  const [videoError, setVideoError] = useState<string | null>(null);
  
  // 素材预览状态
  const [assetVideoTime, setAssetVideoTime] = useState(0);
  const [assetVideoDuration, setAssetVideoDuration] = useState(0);
  const [assetIsPlaying, setAssetIsPlaying] = useState(false);
  
  // ========== 判断模式 ==========
  const isAssetMode = !!selectedAsset;
  
  // ========== 切换片段时更新视频源 ==========
  useEffect(() => {
    if (isAssetMode) return;
    if (!currentClip) return;
    if (currentClip.assetType !== 'video') {
      // 图片片段：清空视频源
      lastClipIdRef.current = currentClip.id;
      const video = videoRef.current;
      if (video && video.src) {
        video.pause();
        video.src = '';
      }
      return;
    }
    
    const video = videoRef.current;
    if (!video) return;
    
    // 片段切换时
    if (currentClip.id !== lastClipIdRef.current) {
      console.log('[UnifiedPlayer] 切换片段:', lastClipIdRef.current, '->', currentClip.id);
      lastClipIdRef.current = currentClip.id;
      
      // 暂停当前视频
      video.pause();
      
      // 获取视频源
      const pooledVideo = getVideo(currentClip.id);
      const sourceUrl = pooledVideo?.sourceUrl || currentClip.sourceUrl;
      
      // 检查是否需要更换源（避免重复加载同一视频）
      const currentSrc = video.src;
      const needsNewSource = !currentSrc || !currentSrc.endsWith(sourceUrl.split('/').pop() || '');
      
      if (needsNewSource) {
        setIsVideoLoading(true);
        setVideoError(null);
        video.src = sourceUrl;
        
        // 加载完成后定位到正确时间并恢复播放
        video.onloadeddata = () => {
          const clipStartMs = currentClip.startTime / MICROSECONDS_PER_MS;
          const targetTime = Math.max(0, (currentTimeMs - clipStartMs) / 1000);
          video.currentTime = targetTime;
          setIsVideoLoading(false);
          
          if (isPlaying) {
            video.play().catch(() => {});
          }
        };
        
        video.load();
      } else {
        // 同一视频，只需要跳转时间
        const clipStartMs = currentClip.startTime / MICROSECONDS_PER_MS;
        const targetTime = Math.max(0, (currentTimeMs - clipStartMs) / 1000);
        video.currentTime = targetTime;
        
        if (isPlaying) {
          video.play().catch(() => {});
        }
      }
      
      // 触发预加载周围片段
      preloadAround(currentClip.id, clips);
    }
  }, [currentClip?.id, isAssetMode, getVideo, isPlaying, currentTimeMs, clips, preloadAround]);
  
  // ========== 同步视频时间（关键：只在暂停时同步）==========
  // 播放时让视频自己走，不要干预！否则会导致不断 seek 和缓冲
  useEffect(() => {
    if (isAssetMode) return;
    if (isPlaying) return; // 播放时不干预，让视频自己走
    if (!currentClip || currentClip.assetType !== 'video') return;
    
    const video = videoRef.current;
    if (!video || video.readyState < 1) return;
    
    // 计算视频内的目标时间
    const clipStartMs = currentClip.startTime / MICROSECONDS_PER_MS;
    const targetVideoTime = (currentTimeMs - clipStartMs) / 1000;
    
    // 只有偏差超过阈值才调整（避免频繁 seek）
    if (Math.abs(video.currentTime - targetVideoTime) > 0.1) {
      console.log('[UnifiedPlayer] 暂停时同步时间:', video.currentTime, '->', targetVideoTime);
      video.currentTime = Math.max(0, targetVideoTime);
    }
  }, [currentTimeMs, currentClip, isAssetMode, isPlaying]);
  
  // ========== 同步播放状态 ==========
  useEffect(() => {
    if (isAssetMode) return;
    if (!currentClip || currentClip.assetType !== 'video') return;
    
    const video = videoRef.current;
    if (!video || video.readyState < 3) return;
    
    if (isPlaying && video.paused) {
      video.play().catch(() => {});
    } else if (!isPlaying && !video.paused) {
      video.pause();
    }
  }, [isPlaying, currentClip, isAssetMode]);
  
  // ========== 同步音量 ==========
  useEffect(() => {
    const video = videoRef.current;
    if (video) {
      video.volume = volume;
      video.muted = isMuted;
    }
  }, [volume, isMuted]);
  
  // ========== 视频事件处理 ==========
  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;
    
    const handleCanPlay = () => {
      setIsVideoLoading(false);
      setVideoError(null);
    };
    
    const handleWaiting = () => {
      // 只有缓冲时间较长才显示加载状态（避免闪烁）
      const waitTimer = setTimeout(() => {
        setIsVideoLoading(true);
      }, 200);
      video.addEventListener('canplay', () => clearTimeout(waitTimer), { once: true });
    };
    
    const handlePlaying = () => {
      setIsVideoLoading(false);
    };
    
    const handleError = () => {
      setIsVideoLoading(false);
      setVideoError('视频加载失败');
    };
    
    // 关键：播放时，视频的 timeupdate 反向更新 Context 时间
    const handleTimeUpdate = () => {
      if (isAssetMode) return;
      if (!isPlaying) return;
      if (!currentClip) return;
      
      // 计算时间轴时间
      const clipStartMs = currentClip.startTime / MICROSECONDS_PER_MS;
      const timelineMs = clipStartMs + video.currentTime * 1000;
      
      // 更新 Context 时间（这样播放时时间由视频驱动）
      seek(timelineMs);
    };
    
    video.addEventListener('canplay', handleCanPlay);
    video.addEventListener('waiting', handleWaiting);
    video.addEventListener('playing', handlePlaying);
    video.addEventListener('error', handleError);
    video.addEventListener('timeupdate', handleTimeUpdate);
    
    return () => {
      video.removeEventListener('canplay', handleCanPlay);
      video.removeEventListener('waiting', handleWaiting);
      video.removeEventListener('playing', handlePlaying);
      video.removeEventListener('error', handleError);
      video.removeEventListener('timeupdate', handleTimeUpdate);
    };
  }, [isAssetMode, isPlaying, currentClip, seek]);
  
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
      togglePlayPause();
    }
  }, [isAssetMode, selectedAsset, assetIsPlaying, togglePlayPause]);
  
  const handleStepForward = useCallback(() => {
    if (!isAssetMode) {
      stepForward();
    }
  }, [isAssetMode, stepForward]);
  
  const handleStepBackward = useCallback(() => {
    if (!isAssetMode) {
      stepBackward();
    }
  }, [isAssetMode, stepBackward]);
  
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
          {/* 缩略图占位（加载时显示）*/}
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
              transition: 'opacity 0.1s ease-out',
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
          
          {/* 错误提示 */}
          {videoError && (
            <div className="absolute inset-0 flex items-center justify-center bg-black/50">
              <span className="text-red-400 text-sm">{videoError}</span>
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
          {isAssetMode ? '素材预览' : '统一播放器'}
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
            {isVideoLoading && !isAssetMode ? (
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
