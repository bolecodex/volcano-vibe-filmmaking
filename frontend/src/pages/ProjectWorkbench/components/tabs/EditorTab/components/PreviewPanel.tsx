/**
 * PreviewPanel - 预览面板组件（剪映风格）
 * 
 * 功能：
 * - 资源预览模式：展示选中的素材
 * - 轨道预览模式：展示时间轴拼接效果
 * - 叠加字幕显示
 * - 播放控制
 */
import React, { useRef, useEffect, useState } from 'react';
import {
  Play,
  Pause,
  SkipBack,
  SkipForward,
  Volume2,
  VolumeX,
  Maximize2,
  Image as ImageIcon,
  Video,
  Film,
} from 'lucide-react';
import type { PreviewPanelProps, Clip } from '../types';

// 字幕叠加组件
const SubtitleOverlay = ({ subtitles }: { subtitles: Clip[] }) => {
  if (subtitles.length === 0) return null;
  
  return (
    <div className="absolute bottom-12 left-4 right-4 flex flex-col items-center gap-1 pointer-events-none">
      {subtitles.map((subtitle) => (
        <div
          key={subtitle.id}
          className={`
            px-4 py-2 rounded-lg backdrop-blur-sm max-w-[85%]
            ${subtitle.subtitleType === 'narration' ? 'bg-black/60 text-white/90 italic' : ''}
            ${subtitle.subtitleType === 'dialogue' ? 'bg-black/70 text-white' : ''}
            ${subtitle.subtitleType === 'inner' ? 'bg-violet-900/60 text-violet-100 italic' : ''}
            ${subtitle.subtitleType === 'off_screen' ? 'bg-blue-900/60 text-blue-100' : ''}
            ${!subtitle.subtitleType ? 'bg-black/70 text-white' : ''}
          `}
        >
          {subtitle.speaker && (
            <span className="text-xs text-white/60 mr-2">{subtitle.speaker}:</span>
          )}
          <span className="text-sm">{subtitle.text}</span>
        </div>
      ))}
    </div>
  );
};

// 播放速度选项
const PLAYBACK_RATES = [0.5, 0.75, 1, 1.25, 1.5, 2];

// 格式化时间
const formatTime = (ms: number): string => {
  const totalSeconds = Math.floor(ms / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  const frames = Math.floor((ms % 1000) / (1000 / 30));
  
  if (hours > 0) {
    return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
  }
  return `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}:${frames.toString().padStart(2, '0')}`;
};

// 预览模式类型
type PreviewMode = 'asset' | 'timeline';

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

export default function PreviewPanel({
  currentTime,
  isPlaying,
  playbackRate,
  duration,
  currentClip,
  subtitles,
  aspectRatio,
  onPlay,
  onPause,
  onSeek,
  onRateChange,
  // 新增 props
  previewMode = 'timeline',
  selectedAsset,
  onPreviewModeChange,
}: PreviewPanelProps & {
  previewMode?: PreviewMode;
  selectedAsset?: SelectedAsset | null;
  onPreviewModeChange?: (mode: PreviewMode) => void;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const assetVideoRef = useRef<HTMLVideoElement>(null);
  const [showRateMenu, setShowRateMenu] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [assetVideoTime, setAssetVideoTime] = useState(0);
  const [assetIsPlaying, setAssetIsPlaying] = useState(false);
  
  // 同步视频播放状态
  useEffect(() => {
    if (previewMode === 'timeline' && videoRef.current && currentClip?.assetType === 'shot_video') {
      if (isPlaying) {
        videoRef.current.play().catch(() => {});
      } else {
        videoRef.current.pause();
      }
    }
  }, [isPlaying, currentClip, previewMode]);
  
  // 同步视频时间
  useEffect(() => {
    if (previewMode === 'timeline' && videoRef.current && currentClip?.assetType === 'shot_video') {
      const clipTime = currentTime - currentClip.startTime;
      const videoTime = (currentClip.inPoint + clipTime) / 1000;
      if (Math.abs(videoRef.current.currentTime - videoTime) > 0.1) {
        videoRef.current.currentTime = videoTime;
      }
    }
  }, [currentTime, currentClip, previewMode]);
  
  // 资源视频进度更新
  useEffect(() => {
    const video = assetVideoRef.current;
    if (!video) return;

    const handleTimeUpdate = () => {
      setAssetVideoTime(video.currentTime * 1000);
    };

    video.addEventListener('timeupdate', handleTimeUpdate);
    return () => video.removeEventListener('timeupdate', handleTimeUpdate);
  }, [selectedAsset]);

  // 进度条点击
  const handleProgressClick = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const percentage = x / rect.width;
    
    if (previewMode === 'asset' && assetVideoRef.current && selectedAsset?.type === 'video') {
      assetVideoRef.current.currentTime = percentage * (assetVideoRef.current.duration || 0);
    } else {
      onSeek(percentage * duration);
    }
  };
  
  // 跳转
  const handleSkipBack = () => {
    if (previewMode === 'asset' && assetVideoRef.current) {
      assetVideoRef.current.currentTime = Math.max(0, assetVideoRef.current.currentTime - 5);
    } else {
      onSeek(Math.max(0, currentTime - 5000));
    }
  };
  
  const handleSkipForward = () => {
    if (previewMode === 'asset' && assetVideoRef.current) {
      assetVideoRef.current.currentTime = Math.min(
        assetVideoRef.current.duration || 0,
        assetVideoRef.current.currentTime + 5
      );
    } else {
      onSeek(Math.min(duration, currentTime + 5000));
    }
  };

  // 资源视频播放控制
  const handleAssetPlayPause = () => {
    if (!assetVideoRef.current) return;
    
    if (assetIsPlaying) {
      assetVideoRef.current.pause();
      setAssetIsPlaying(false);
    } else {
      assetVideoRef.current.play();
      setAssetIsPlaying(true);
    }
  };

  // 获取预览内容的尺寸
  const displayTime = previewMode === 'asset' 
    ? assetVideoTime 
    : currentTime;
  const displayDuration = previewMode === 'asset' && selectedAsset?.type === 'video' && assetVideoRef.current
    ? (assetVideoRef.current.duration || 0) * 1000
    : duration;
  const displayIsPlaying = previewMode === 'asset' ? assetIsPlaying : isPlaying;

  return (
    <div className="flex-1 flex flex-col bg-[#0a0a10] min-h-0">
      {/* 模式切换标签 */}
      <div className="flex-shrink-0 h-8 flex items-center justify-center gap-1 bg-[#0c0c14] border-b border-white/[0.04]">
        <button
          onClick={() => onPreviewModeChange?.('asset')}
          className={`px-3 py-1 rounded text-[11px] transition-colors ${
            previewMode === 'asset'
              ? 'bg-cyan-500/20 text-cyan-300'
              : 'text-white/40 hover:text-white/60'
          }`}
        >
          素材预览
        </button>
        <button
          onClick={() => onPreviewModeChange?.('timeline')}
          className={`px-3 py-1 rounded text-[11px] transition-colors ${
            previewMode === 'timeline'
              ? 'bg-cyan-500/20 text-cyan-300'
              : 'text-white/40 hover:text-white/60'
          }`}
        >
          播放器
        </button>
      </div>

      {/* 预览区域 */}
      <div 
        ref={containerRef}
        className="flex-1 flex items-center justify-center p-4 min-h-0 bg-black"
      >
        {previewMode === 'asset' ? (
          // 资源预览模式
          selectedAsset ? (
            <div className="relative max-w-full max-h-full">
              {selectedAsset.type === 'video' ? (
                <video
                  ref={assetVideoRef}
                  src={selectedAsset.url}
                  className="max-w-full max-h-[calc(100vh-420px)] rounded-lg"
                  muted={isMuted}
                  playsInline
                  onEnded={() => setAssetIsPlaying(false)}
                />
              ) : (
                <img
                  src={selectedAsset.url}
                  alt="预览"
                  className="max-w-full max-h-[calc(100vh-420px)] rounded-lg object-contain"
                />
              )}
              {/* 资源信息 */}
              {selectedAsset.sceneName && (
                <div className="absolute top-2 left-2 px-2 py-1 rounded bg-black/60 backdrop-blur-sm">
                  <span className="text-[10px] text-white/70">
                    {selectedAsset.sceneName} #{selectedAsset.shotNumber}
                  </span>
                </div>
              )}
            </div>
          ) : (
            <div className="text-center">
              <div className="w-20 h-20 rounded-2xl bg-white/[0.03] flex items-center justify-center mx-auto mb-4">
                <ImageIcon size={32} className="text-white/15" />
              </div>
              <span className="text-white/30 text-sm">选择素材进行预览</span>
            </div>
          )
        ) : (
          // 时间轴预览模式
          currentClip ? (
            <div className="relative max-w-full max-h-full">
              {currentClip.assetType === 'shot_video' && currentClip.url ? (
                <video
                  ref={videoRef}
                  src={currentClip.url}
                  className="max-w-full max-h-[calc(100vh-420px)] rounded-lg"
                  muted={isMuted}
                  playsInline
                />
              ) : currentClip.url || currentClip.thumbnailUrl ? (
                <img
                  src={currentClip.url || currentClip.thumbnailUrl}
                  alt="预览"
                  className="max-w-full max-h-[calc(100vh-420px)] rounded-lg object-contain"
                />
              ) : (
                <div className="w-full h-full flex items-center justify-center">
                  <span className="text-white/20 text-sm">无预览</span>
                </div>
              )}
              
              {/* 字幕叠加 */}
              <SubtitleOverlay subtitles={subtitles} />
            </div>
          ) : (
            <div className="text-center">
              <div className="w-20 h-20 rounded-2xl bg-white/[0.03] flex items-center justify-center mx-auto mb-4">
                <Film size={32} className="text-white/15" />
              </div>
              <span className="text-white/30 text-sm">添加素材到轨道开始预览</span>
            </div>
          )
        )}
      </div>
      
      {/* 控制栏 */}
      <div className="flex-shrink-0 bg-[#0c0c14] px-4 py-2 space-y-2">
        {/* 进度条 */}
        <div 
          className="h-1.5 bg-white/[0.08] rounded-full cursor-pointer group"
          onClick={handleProgressClick}
        >
          <div 
            className="h-full bg-gradient-to-r from-cyan-500 to-cyan-400 rounded-full relative transition-all"
            style={{ width: `${displayDuration > 0 ? (displayTime / displayDuration) * 100 : 0}%` }}
          >
            <div className="absolute right-0 top-1/2 -translate-y-1/2 translate-x-1/2 
                          w-3 h-3 rounded-full bg-white shadow-lg opacity-0 group-hover:opacity-100 
                          transition-opacity" />
          </div>
        </div>
        
        {/* 时间显示和控制按钮 */}
        <div className="flex items-center justify-between">
          {/* 时间显示 */}
          <div className="flex items-center gap-1.5 text-[11px] font-mono">
            <span className="text-cyan-400">{formatTime(displayTime)}</span>
            <span className="text-white/20">/</span>
            <span className="text-white/40">{formatTime(displayDuration)}</span>
          </div>

          {/* 控制按钮 */}
          <div className="flex items-center gap-1">
            <button
              onClick={handleSkipBack}
              className="p-1.5 rounded text-white/40 hover:text-white hover:bg-white/[0.06] transition-colors"
              title="后退 5 秒"
            >
              <SkipBack size={14} />
            </button>
            <button
              onClick={previewMode === 'asset' && selectedAsset?.type === 'video' 
                ? handleAssetPlayPause 
                : (displayIsPlaying ? onPause : onPlay)
              }
              className="p-2 rounded-lg bg-cyan-500/20 text-cyan-400 hover:bg-cyan-500/30 transition-colors"
              title={displayIsPlaying ? '暂停' : '播放'}
            >
              {displayIsPlaying ? <Pause size={16} /> : <Play size={16} className="ml-0.5" />}
            </button>
            <button
              onClick={handleSkipForward}
              className="p-1.5 rounded text-white/40 hover:text-white hover:bg-white/[0.06] transition-colors"
              title="前进 5 秒"
            >
              <SkipForward size={14} />
            </button>
            
            <div className="w-px h-4 bg-white/10 mx-1" />
            
            {/* 音量 */}
            <button
              onClick={() => setIsMuted(!isMuted)}
              className="p-1.5 rounded text-white/40 hover:text-white hover:bg-white/[0.06] transition-colors"
              title={isMuted ? '取消静音' : '静音'}
            >
              {isMuted ? <VolumeX size={14} /> : <Volume2 size={14} />}
            </button>
            
            {/* 速度 */}
            <div className="relative">
              <button
                onClick={() => setShowRateMenu(!showRateMenu)}
                className="px-2 py-1 rounded text-[10px] text-white/40 hover:text-white hover:bg-white/[0.06] transition-colors"
              >
                {playbackRate}x
              </button>
              {showRateMenu && (
                <div className="absolute bottom-full right-0 mb-1 py-1 bg-[#1a1a24] border border-white/10 rounded-lg shadow-xl z-50">
                  {PLAYBACK_RATES.map((rate) => (
                    <button
                      key={rate}
                      onClick={() => {
                        onRateChange(rate);
                        setShowRateMenu(false);
                      }}
                      className={`w-full px-3 py-1 text-[11px] text-left transition-colors ${
                        rate === playbackRate
                          ? 'text-cyan-400 bg-cyan-500/10'
                          : 'text-white/60 hover:text-white hover:bg-white/[0.06]'
                      }`}
                    >
                      {rate}x
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* 全屏 */}
            <button
              className="p-1.5 rounded text-white/40 hover:text-white hover:bg-white/[0.06] transition-colors"
              title="全屏"
            >
              <Maximize2 size={14} />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
