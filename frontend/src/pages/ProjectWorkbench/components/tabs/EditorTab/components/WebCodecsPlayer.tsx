/**
 * WebCodecsPlayer - WebCodecs 硬件加速播放器
 * 
 * 核心特性：
 * 1. WebCodecs API 硬件加速解码
 * 2. Canvas 渲染（GPU 加速）
 * 3. 精确帧级控制
 * 4. 自动降级到 HTML5 Video
 * 
 * 工作流程：
 * 1. 检测 WebCodecs 支持
 * 2. 通过 IPC 获取视频元数据和编解码器配置
 * 3. 提取编码数据块并解码
 * 4. 将 VideoFrame 渲染到 Canvas
 */

import React, { useRef, useEffect, useState, useCallback, useMemo } from 'react';
import {
  Play,
  Pause,
  Film,
  Volume2,
  VolumeX,
  Loader2,
  Cpu,
  Zap,
} from 'lucide-react';
import { useWebCodecs } from '../hooks/useWebCodecs';

// ============================================================================
//                              类型定义
// ============================================================================

const MICROSECONDS_PER_SECOND = 1_000_000;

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

interface WebCodecsPlayerProps {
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

const httpUrlToLocalPath = (url: string): string | null => {
  if (!url) return null;
  if (url.startsWith('file://')) return url.replace('file://', '');
  
  try {
    const urlObj = new URL(url);
    return urlObj.searchParams.get('path');
  } catch {
    return null;
  }
};

const isElectron = (): boolean => {
  return typeof window !== 'undefined' && 'electron' in window;
};

// ============================================================================
//                              WebCodecsPlayer 组件
// ============================================================================

export default function WebCodecsPlayer({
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
}: WebCodecsPlayerProps) {
  // ========== WebCodecs Hook ==========
  const webCodecs = useWebCodecs();
  
  // ========== Refs ==========
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const fallbackVideoRef = useRef<HTMLVideoElement>(null);
  const assetVideoRef = useRef<HTMLVideoElement>(null);
  const animationRef = useRef<number>(0);
  const lastRenderTimeRef = useRef<number>(0);
  
  // ========== 状态 ==========
  const [useFallback, setUseFallback] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [currentFilePath, setCurrentFilePath] = useState<string>('');
  
  // ========== 素材预览状态 ==========
  const [assetVideoTime, setAssetVideoTime] = useState(0);
  const [assetVideoDuration, setAssetVideoDuration] = useState(0);
  const [assetIsPlaying, setAssetIsPlaying] = useState(false);
  
  // ========== Refs 避免闭包问题 ==========
  const currentTimeRef = useRef(currentTime);
  const isPlayingRef = useRef(isPlaying);
  const currentClipRef = useRef(currentClip);
  
  useEffect(() => { currentTimeRef.current = currentTime; }, [currentTime]);
  useEffect(() => { isPlayingRef.current = isPlaying; }, [isPlaying]);
  useEffect(() => { currentClipRef.current = currentClip; }, [currentClip]);
  
  // ========== 判断模式 ==========
  const isAssetMode = !!selectedAsset;
  
  // ========== 设置 Canvas ==========
  useEffect(() => {
    if (canvasRef.current && !useFallback) {
      webCodecs.setCanvas(canvasRef.current);
    }
  }, [webCodecs, useFallback]);
  
  // ========== 初始化和降级检测 ==========
  useEffect(() => {
    if (!webCodecs.state.loading && !webCodecs.state.supported) {
      console.log('[WebCodecsPlayer] WebCodecs 不支持，使用降级模式');
      setUseFallback(true);
    }
  }, [webCodecs.state.loading, webCodecs.state.supported]);
  
  // ========== 计算视频内播放位置 ==========
  const calculateVideoTime = useCallback((clip: TimelineClip, timeMs: number): number => {
    const timeMicros = timeMs * 1000;
    const clipOffset = timeMicros - clip.startTime;
    return Math.max(0, clipOffset / MICROSECONDS_PER_SECOND);
  }, []);
  
  // ========== 加载视频并配置解码器 ==========
  const loadVideo = useCallback(async (clip: TimelineClip) => {
    if (!isElectron() || useFallback) return;
    
    const filePath = httpUrlToLocalPath(clip.sourceUrl);
    if (!filePath || filePath === currentFilePath) return;
    
    setIsLoading(true);
    setCurrentFilePath(filePath);
    
    try {
      // @ts-ignore - Electron API
      const config = await window.electron.demuxer.getCodecConfig(filePath);
      
      console.log('[WebCodecsPlayer] 编解码器配置:', config);
      
      const success = await webCodecs.configure(config);
      if (!success) {
        console.warn('[WebCodecsPlayer] 配置失败，使用降级模式');
        setUseFallback(true);
      }
    } catch (error) {
      console.error('[WebCodecsPlayer] 加载视频失败:', error);
      setUseFallback(true);
    } finally {
      setIsLoading(false);
    }
  }, [useFallback, currentFilePath, webCodecs]);
  
  // ========== 解码指定时间范围 ==========
  const decodeRange = useCallback(async (startSec: number, endSec: number) => {
    if (!currentFilePath || useFallback) return;
    
    try {
      // @ts-ignore - Electron API
      const chunks = await window.electron.demuxer.extractChunks(
        currentFilePath,
        startSec,
        endSec,
        { maxChunks: 60 }
      );
      
      if (chunks.length > 0) {
        await webCodecs.decode(chunks);
      }
    } catch (error) {
      console.error('[WebCodecsPlayer] 解码范围失败:', error);
    }
  }, [currentFilePath, useFallback, webCodecs]);
  
  // ========== 渲染循环 ==========
  useEffect(() => {
    if (useFallback || !isPlaying || isAssetMode) return;
    if (!currentClip || currentClip.assetType !== 'video') return;
    
    const render = () => {
      const now = performance.now();
      const elapsed = now - lastRenderTimeRef.current;
      
      if (elapsed >= 16.67) { // ~60fps
        lastRenderTimeRef.current = now;
        
        // 计算当前帧时间戳
        const clip = currentClipRef.current;
        if (clip) {
          const videoTime = calculateVideoTime(clip, currentTimeRef.current);
          const timestamp = Math.floor(videoTime * MICROSECONDS_PER_SECOND);
          
          // 尝试渲染帧
          webCodecs.renderFrame(timestamp);
        }
      }
      
      animationRef.current = requestAnimationFrame(render);
    };
    
    animationRef.current = requestAnimationFrame(render);
    
    return () => {
      cancelAnimationFrame(animationRef.current);
    };
  }, [isPlaying, useFallback, isAssetMode, currentClip, webCodecs, calculateVideoTime]);
  
  // ========== 片段变化时加载视频 ==========
  useEffect(() => {
    if (isAssetMode || useFallback) return;
    if (!currentClip || currentClip.assetType !== 'video') return;
    
    loadVideo(currentClip);
  }, [currentClip?.id, isAssetMode, useFallback, loadVideo]);
  
  // ========== 时间变化时预解码 ==========
  useEffect(() => {
    if (isAssetMode || useFallback) return;
    if (!currentClip || currentClip.assetType !== 'video') return;
    if (!webCodecs.decoderState.configured) return;
    
    const videoTime = calculateVideoTime(currentClip, currentTime);
    
    // 预解码接下来 2 秒的帧
    decodeRange(videoTime, videoTime + 2);
  }, [currentTime, currentClip, isAssetMode, useFallback, webCodecs.decoderState.configured, calculateVideoTime, decodeRange]);
  
  // ========== 降级模式：HTML5 Video 同步 ==========
  useEffect(() => {
    if (!useFallback || isAssetMode) return;
    if (!currentClip || currentClip.assetType !== 'video') return;
    
    const video = fallbackVideoRef.current;
    if (!video) return;
    
    if (video.src !== currentClip.sourceUrl) {
      video.src = currentClip.sourceUrl;
      video.load();
    }
    
    const videoTime = calculateVideoTime(currentClip, currentTime);
    const diff = Math.abs(video.currentTime - videoTime);
    
    if (diff > 0.1) {
      video.currentTime = videoTime;
    }
    
    if (isPlaying && video.paused) {
      video.play().catch(() => {});
    } else if (!isPlaying && !video.paused) {
      video.pause();
    }
  }, [useFallback, isAssetMode, currentClip, currentTime, isPlaying, calculateVideoTime]);
  
  // ========== 降级模式：时间更新 ==========
  useEffect(() => {
    if (!useFallback) return;
    
    const video = fallbackVideoRef.current;
    if (!video) return;
    
    const handleTimeUpdate = () => {
      if (!isPlayingRef.current) return;
      
      const clip = currentClipRef.current;
      if (!clip) return;
      
      const clipOffset = video.currentTime * MICROSECONDS_PER_SECOND;
      const trackTime = (clip.startTime + clipOffset) / 1000;
      onTimeUpdate?.(trackTime);
    };
    
    video.addEventListener('timeupdate', handleTimeUpdate);
    return () => video.removeEventListener('timeupdate', handleTimeUpdate);
  }, [useFallback, onTimeUpdate]);
  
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

  // ========== 静音控制 ==========
  const toggleMute = useCallback(() => {
    setIsMuted(prev => !prev);
  }, []);
  
  useEffect(() => {
    if (fallbackVideoRef.current) fallbackVideoRef.current.muted = isMuted;
    if (assetVideoRef.current) assetVideoRef.current.muted = isMuted;
  }, [isMuted]);

  // ========== 播放控制 ==========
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
        {isLoading && currentClip.thumbnailUrl && (
          <img
            src={currentClip.thumbnailUrl}
            alt=""
            className="max-w-full max-h-full rounded-lg object-contain opacity-50"
          />
        )}
        
        {/* 加载指示 */}
        {isLoading && (
          <div className="absolute inset-0 flex items-center justify-center bg-black/50">
            <div className="flex flex-col items-center gap-2">
              <Loader2 className="w-8 h-8 animate-spin text-cyan-400" />
              <span className="text-white/60 text-sm">
                {webCodecs.state.hardwareAcceleration ? '硬件解码初始化...' : '软件解码初始化...'}
              </span>
            </div>
          </div>
        )}
        
        {/* WebCodecs Canvas */}
        {!useFallback && (
          <canvas
            ref={canvasRef}
            className="max-w-full max-h-full rounded-lg"
            style={{
              display: isLoading ? 'none' : 'block',
            }}
          />
        )}
        
        {/* 降级模式：HTML5 Video */}
        {useFallback && (
          <video
            ref={fallbackVideoRef}
            className="max-w-full max-h-full rounded-lg object-contain"
            muted={isMuted}
            playsInline
            preload="auto"
          />
        )}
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
      {/* 标题栏 */}
      <div className="flex-shrink-0 h-8 flex items-center justify-center bg-[#0c0c14] border-b border-white/[0.04] relative">
        <span className="text-[11px] text-white/50">
          {isAssetMode ? '素材预览' : 'WebCodecs 播放器'}
        </span>
        
        {/* 状态指示 */}
        {!isAssetMode && (
          <div className="absolute right-3 flex items-center gap-2">
            {webCodecs.state.supported && !useFallback && (
              <>
                {webCodecs.state.hardwareAcceleration ? (
                  <span className="text-[9px] text-green-400/60 bg-green-400/10 px-1.5 py-0.5 rounded flex items-center gap-1">
                    <Zap size={10} />
                    硬件加速
                  </span>
                ) : (
                  <span className="text-[9px] text-yellow-400/60 bg-yellow-400/10 px-1.5 py-0.5 rounded flex items-center gap-1">
                    <Cpu size={10} />
                    软件解码
                  </span>
                )}
              </>
            )}
            {useFallback && (
              <span className="text-[9px] text-orange-400/60 bg-orange-400/10 px-1.5 py-0.5 rounded">
                降级模式
              </span>
            )}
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
