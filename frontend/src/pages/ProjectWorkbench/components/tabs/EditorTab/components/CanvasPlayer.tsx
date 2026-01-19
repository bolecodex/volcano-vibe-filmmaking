/**
 * CanvasPlayer - Canvas 播放器组件 (专业级 v2)
 * 
 * 核心特性：
 * 1. Canvas 始终存在于 DOM 中
 * 2. 立即可用：无全屏加载遮罩
 * 3. 缩略图作为即时占位
 * 4. 小型缓冲指示器（播放时）
 * 5. 支持素材预览模式
 */

import React, { useRef, useEffect, useState, useCallback } from 'react';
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
import { useCanvasPlayback } from '../context/CanvasPlaybackContext';

// ========== 类型定义 ==========

interface SelectedAsset {
  id: string;
  type: 'image' | 'video';
  url: string;
  thumbnailUrl?: string;
  duration?: number;
}

interface CanvasPlayerProps {
  selectedAsset?: SelectedAsset | null;
}

// ========== 工具函数 ==========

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

// ========== 尺寸更新函数 ==========

function updateCanvasSize(
  container: HTMLElement,
  canvas: HTMLCanvasElement,
  resizeCanvas: (width: number, height: number) => void
): void {
  const rect = container.getBoundingClientRect();
  const width = Math.floor(rect.width);
  const height = Math.floor(rect.height);
  
  if (width > 0 && height > 0) {
    // 保持 16:9 比例
    const aspectRatio = 16 / 9;
    let canvasWidth = width;
    let canvasHeight = width / aspectRatio;
    
    if (canvasHeight > height) {
      canvasHeight = height;
      canvasWidth = height * aspectRatio;
    }
    
    // 只有尺寸变化时才更新
    if (canvas.width !== canvasWidth || canvas.height !== canvasHeight) {
      canvas.width = canvasWidth;
      canvas.height = canvasHeight;
      canvas.style.width = `${canvasWidth}px`;
      canvas.style.height = `${canvasHeight}px`;
      
      resizeCanvas(canvasWidth, canvasHeight);
    }
  }
}

// ========== 组件 ==========

export default function CanvasPlayer({ selectedAsset }: CanvasPlayerProps) {
  // ========== Context ==========
  const {
    isPlaying,
    currentTimeMs,
    totalDurationMs,
    // 显示相关（使用 displayClip 而非 currentClip）
    displayClip,
    displayMode,
    isMuted,
    isBuffering,
    error,
    play,
    pause,
    togglePlayPause,
    stepForward,
    stepBackward,
    toggleMute,
    setCanvasElement,
    resizeCanvas,
    // 资源状态
    currentResourceLevel,
    loadedThumbnails,
    loadedProxies,
    totalClips,
  } = useCanvasPlayback();
  
  // ========== Refs ==========
  const containerRef = useRef<HTMLDivElement>(null);
  const assetVideoRef = useRef<HTMLVideoElement>(null);
  const internalCanvasRef = useRef<HTMLCanvasElement>(null);
  const canvasInitializedRef = useRef(false);
  
  // ========== 素材预览状态 ==========
  const [assetVideoTime, setAssetVideoTime] = useState(0);
  const [assetVideoDuration, setAssetVideoDuration] = useState(0);
  const [assetIsPlaying, setAssetIsPlaying] = useState(false);
  
  // ========== 判断模式 ==========
  const isAssetMode = !!selectedAsset;
  
  // ========== Canvas 初始化（只执行一次）==========
  useEffect(() => {
    const canvas = internalCanvasRef.current;
    if (!canvas || canvasInitializedRef.current) return;
    
    // 设置 Canvas 到 Engine
    setCanvasElement(canvas);
    canvasInitializedRef.current = true;
    
    console.log('[CanvasPlayer] Canvas 初始化完成');
  }, [setCanvasElement]);
  
  // ========== Canvas 尺寸响应 ==========
  useEffect(() => {
    const container = containerRef.current;
    const canvas = internalCanvasRef.current;
    if (!container || !canvas) return;
    
    // 初始尺寸设置
    updateCanvasSize(container, canvas, resizeCanvas);
    
    // 监听容器尺寸变化
    const resizeObserver = new ResizeObserver(() => {
      updateCanvasSize(container, canvas, resizeCanvas);
    });
    resizeObserver.observe(container);
    
    return () => {
      resizeObserver.disconnect();
    };
  }, [resizeCanvas]);
  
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
  
  // ========== 播放控制 ==========
  const handlePlayPause = useCallback(() => {
    if (isAssetMode && selectedAsset?.type === 'video') {
      const video = assetVideoRef.current;
      if (!video) return;
      
      if (assetIsPlaying) {
        video.pause();
        setAssetIsPlaying(false);
      } else {
        video.play().catch(() => {});
        setAssetIsPlaying(true);
      }
      return;
    }
    
    // 轨道播放模式
    togglePlayPause();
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
  const displayIsBuffering = isAssetMode ? false : isBuffering;
  
  // ========== 计算显示状态 ==========
  // 只要有片段或总时长 > 0，就显示 Canvas（即使 currentClip 为 null，也会显示最近片段）
  const showCanvas = !isAssetMode && totalDurationMs > 0;
  const showEmpty = !isAssetMode && totalDurationMs <= 0;
  
  // ========== 渲染 ==========
  return (
    <div className="flex-1 flex flex-col bg-[#0a0a10] min-h-0">
      {/* 标题栏 */}
      <div className="flex-shrink-0 h-8 flex items-center justify-between px-3 bg-[#0c0c14] border-b border-white/[0.04]">
        <span className="text-[11px] text-white/50">
          {isAssetMode ? '素材预览' : '统一播放器'}
        </span>
        {/* 资源加载状态指示器 */}
        {!isAssetMode && totalClips > 0 && (
          <div className="flex items-center gap-2 text-[10px]">
            {/* 显示模式指示 */}
            {displayMode === 'nearest' && (
              <span className="text-amber-400/70">空白区域</span>
            )}
            {currentResourceLevel === 'thumbnail' && (
              <span className="text-blue-400/70">缩略图</span>
            )}
            {currentResourceLevel === 'proxy' && (
              <span className="text-cyan-400/70">代理</span>
            )}
            {currentResourceLevel === 'source' && (
              <span className="text-green-400/70">原始</span>
            )}
            <span className="text-white/30">
              {loadedProxies}/{totalClips}
            </span>
          </div>
        )}
      </div>
      
      {/* 预览区域 */}
      <div 
        ref={containerRef}
        className="flex-1 flex items-center justify-center p-4 min-h-0 bg-black relative"
      >
        {/* Canvas 始终存在 */}
        <canvas
          ref={internalCanvasRef}
          className="rounded-lg"
          style={{
            background: '#000',
            visibility: showCanvas ? 'visible' : 'hidden',
            position: showCanvas ? 'relative' : 'absolute',
          }}
        />
        
        {/* 素材预览叠加层 */}
        {isAssetMode && selectedAsset && (
          <div className="absolute inset-0 flex items-center justify-center p-4">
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
        )}
        
        {/* 空状态 */}
        {showEmpty && (
          <div className="absolute inset-0 flex items-center justify-center">
            <div className="text-center">
              <div className="w-16 h-16 rounded-2xl bg-white/[0.03] flex items-center justify-center mx-auto mb-3">
                <Film size={28} className="text-white/15" />
              </div>
              <span className="text-white/30 text-sm">添加素材到轨道开始预览</span>
            </div>
          </div>
        )}
        
        {/* 播放时缓冲指示器（小型，不遮挡画面）*/}
        {!isAssetMode && displayIsBuffering && displayIsPlaying && (
          <div className="absolute bottom-6 left-1/2 -translate-x-1/2 flex items-center gap-2 px-3 py-1.5 bg-black/70 rounded-full">
            <Loader2 className="w-4 h-4 animate-spin text-cyan-400" />
            <span className="text-white/70 text-xs">缓冲中...</span>
          </div>
        )}
        
        {/* 错误提示 */}
        {!isAssetMode && error && (
          <div className="absolute bottom-6 left-1/2 -translate-x-1/2 px-4 py-2 bg-red-500/20 border border-red-500/30 rounded-lg">
            <span className="text-red-400 text-sm">{error}</span>
          </div>
        )}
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
            title="后退一帧 (←)"
          >
            <ChevronLeft size={16} className="text-white/60" />
          </button>
          
          <button
            onClick={handlePlayPause}
            className="w-10 h-10 rounded-full bg-white/10 hover:bg-white/15 
                     flex items-center justify-center transition-colors"
            title={displayIsPlaying ? '暂停 (Space)' : '播放 (Space)'}
          >
            {displayIsPlaying ? (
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
