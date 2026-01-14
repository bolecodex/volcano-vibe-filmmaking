/**
 * PreviewPanel - 预览面板组件（剪映风格同步版）
 * 
 * 功能：
 * - 轨道与预览完全同步：播放头位置 = 预览画面
 * - 选中素材时切换为素材预览
 * - 视频实时 seek 到对应帧
 * - 极简播放控制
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

// 轨道片段类型（与 EditorTab 一致）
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
  subtitles: any[];
  aspectRatio?: string;
  onPlay: () => void;
  onPause: () => void;
  onSeek: (time: number) => void;
  onRateChange?: (rate: number) => void;
  selectedAsset?: SelectedAsset | null;
}

// 格式化时间 HH:MM:SS
const formatTime = (ms: number): string => {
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
  onPlay,
  onPause,
  selectedAsset,
}: PreviewPanelProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const assetVideoRef = useRef<HTMLVideoElement>(null);
  const [assetVideoTime, setAssetVideoTime] = useState(0);
  const [assetVideoDuration, setAssetVideoDuration] = useState(0);
  const [assetIsPlaying, setAssetIsPlaying] = useState(false);
  const [isMuted, setIsMuted] = useState(false); // 默认不静音
  const lastSeekTimeRef = useRef<number>(0);
  
  // 判断当前模式：有选中素材则显示素材，否则显示轨道
  const isAssetMode = !!selectedAsset;
  
  // 切换静音状态
  const toggleMute = useCallback(() => {
    setIsMuted(prev => !prev);
  }, []);
  
  // 同步视频静音状态
  useEffect(() => {
    if (videoRef.current) {
      videoRef.current.muted = isMuted;
    }
    if (assetVideoRef.current) {
      assetVideoRef.current.muted = isMuted;
    }
  }, [isMuted]);
  
  // ========== 轨道模式：视频实时 seek 同步 ==========
  // 播放时让视频自然播放，仅在暂停时或跳转时 seek
  useEffect(() => {
    if (isAssetMode) return;
    if (!currentClip) return;
    if (currentClip.assetType !== 'video') return;
    if (!videoRef.current) return;
    
    const video = videoRef.current;
    
    // 计算相对于 clip 开始的偏移时间
    const currentTimeInMicros = currentTime * 1000; // 毫秒转微秒
    const clipOffset = currentTimeInMicros - currentClip.startTime; // 微秒
    const videoTimeSeconds = Math.max(0, clipOffset / MICROSECONDS_PER_SECOND);
    
    // 播放时：只在视频时间与期望时间差距过大时 seek（避免卡顿）
    if (isPlaying) {
      const timeDiff = Math.abs(video.currentTime - videoTimeSeconds);
      // 只在差距超过 0.5 秒时才 seek（说明用户跳转了）
      if (timeDiff > 0.5 && Date.now() - lastSeekTimeRef.current > 200) {
        video.currentTime = videoTimeSeconds;
        lastSeekTimeRef.current = Date.now();
      }
    } else {
      // 暂停时：实时同步（用户拖动播放头时）
      const timeDiff = Math.abs(video.currentTime - videoTimeSeconds);
      if (timeDiff > 0.03 && Date.now() - lastSeekTimeRef.current > 50) {
        video.currentTime = videoTimeSeconds;
        lastSeekTimeRef.current = Date.now();
      }
    }
  }, [currentTime, currentClip, isAssetMode, isPlaying]);
  
  // 轨道模式：播放/暂停同步
  useEffect(() => {
    if (isAssetMode) return;
    if (!currentClip || currentClip.assetType !== 'video') return;
    if (!videoRef.current) return;
    
    if (isPlaying) {
      videoRef.current.play().catch(() => {});
    } else {
      videoRef.current.pause();
    }
  }, [isPlaying, currentClip, isAssetMode]);
  
  // ========== 素材模式：独立播放控制 ==========
  useEffect(() => {
    const video = assetVideoRef.current;
    if (!video) return;

    const handleTimeUpdate = () => {
      setAssetVideoTime(video.currentTime * 1000);
    };
    
    const handleLoadedMetadata = () => {
      setAssetVideoDuration(video.duration * 1000);
    };
    
    const handleEnded = () => {
      setAssetIsPlaying(false);
    };

    video.addEventListener('timeupdate', handleTimeUpdate);
    video.addEventListener('loadedmetadata', handleLoadedMetadata);
    video.addEventListener('ended', handleEnded);
    
    return () => {
      video.removeEventListener('timeupdate', handleTimeUpdate);
      video.removeEventListener('loadedmetadata', handleLoadedMetadata);
      video.removeEventListener('ended', handleEnded);
    };
  }, [selectedAsset]);

  // 切换素材时重置状态
  useEffect(() => {
    setAssetVideoTime(0);
    setAssetVideoDuration(0);
    setAssetIsPlaying(false);
  }, [selectedAsset?.id]);

  // 资源视频播放控制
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

  // 播放/暂停控制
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

  // 计算显示的时间和时长
  const displayTime = isAssetMode ? assetVideoTime : currentTime;
  const displayDuration = isAssetMode 
    ? (selectedAsset?.type === 'video' ? assetVideoDuration : 5000)
    : duration;
  const displayIsPlaying = isAssetMode ? assetIsPlaying : isPlaying;

  // ========== 渲染预览内容 ==========
  const renderPreviewContent = () => {
    if (isAssetMode && selectedAsset) {
      // 素材预览模式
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
    
    // 轨道预览模式
    if (currentClip) {
      return (
        <div className="relative max-w-full max-h-full flex items-center justify-center">
          {currentClip.assetType === 'video' && currentClip.sourceUrl ? (
            <video
              key={currentClip.id}
              ref={videoRef}
              src={currentClip.sourceUrl}
              className="max-w-full max-h-[calc(100vh-380px)] rounded-lg"
              muted={isMuted}
              playsInline
              preload="auto"
              onCanPlayThrough={() => {
                // 视频准备好播放时，如果正在播放状态则开始播放
                if (isPlaying && videoRef.current) {
                  videoRef.current.play().catch(() => {});
                }
              }}
            />
          ) : currentClip.thumbnailUrl || currentClip.sourceUrl ? (
            <img
              key={currentClip.id}
              src={currentClip.sourceUrl || currentClip.thumbnailUrl}
              alt="预览"
              className="max-w-full max-h-[calc(100vh-380px)] rounded-lg object-contain"
            />
          ) : (
            <div className="flex items-center justify-center">
              <span className="text-white/20 text-sm">无预览</span>
            </div>
          )}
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

  return (
    <div className="flex-1 flex flex-col bg-[#0a0a10] min-h-0">
      {/* 顶部标题栏 */}
      <div className="flex-shrink-0 h-8 flex items-center justify-center bg-[#0c0c14] border-b border-white/[0.04]">
        <span className="text-[11px] text-white/50">
          {isAssetMode ? '素材预览' : '播放器'}
        </span>
      </div>

      {/* 预览区域 */}
      <div className="flex-1 flex items-center justify-center p-4 min-h-0 bg-black">
        {renderPreviewContent()}
      </div>
      
      {/* 底部控制栏 - 极简设计 */}
      <div className="flex-shrink-0 h-12 bg-[#0c0c14] border-t border-white/[0.04] flex items-center justify-between px-4">
        {/* 左侧：时间显示 */}
        <div className="flex items-center gap-1.5 text-[11px] font-mono min-w-[100px]">
          <span className="text-cyan-400">{formatTime(displayTime)}</span>
          <span className="text-white/20">/</span>
          <span className="text-white/40">{formatTime(displayDuration)}</span>
        </div>

        {/* 中间：播放按钮 */}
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

        {/* 右侧：音量控制 */}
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
