/**
 * PreviewPanel - 预览面板组件（剪映风格简化版）
 * 
 * 功能：
 * - 自动模式切换：选中素材显示素材，否则显示轨道
 * - 极简播放控制
 * - 叠加字幕显示
 */
import React, { useRef, useEffect, useState } from 'react';
import {
  Play,
  Pause,
  Image as ImageIcon,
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
  duration,
  currentClip,
  subtitles,
  onPlay,
  onPause,
  onSeek,
  // 新增 props
  selectedAsset,
}: PreviewPanelProps & {
  selectedAsset?: SelectedAsset | null;
}) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const assetVideoRef = useRef<HTMLVideoElement>(null);
  const [isMuted] = useState(false);
  const [assetVideoTime, setAssetVideoTime] = useState(0);
  const [assetVideoDuration, setAssetVideoDuration] = useState(0);
  const [assetIsPlaying, setAssetIsPlaying] = useState(false);
  
  // 判断当前模式：有选中素材则显示素材，否则显示轨道
  const isAssetMode = !!selectedAsset;
  
  // 同步视频播放状态（轨道模式）
  useEffect(() => {
    if (!isAssetMode && videoRef.current && currentClip?.assetType === 'shot_video') {
      if (isPlaying) {
        videoRef.current.play().catch(() => {});
      } else {
        videoRef.current.pause();
      }
    }
  }, [isPlaying, currentClip, isAssetMode]);
  
  // 同步视频时间（轨道模式）
  useEffect(() => {
    if (!isAssetMode && videoRef.current && currentClip?.assetType === 'shot_video') {
      const clipTime = currentTime - currentClip.startTime;
      const videoTime = (currentClip.inPoint + clipTime) / 1000;
      if (Math.abs(videoRef.current.currentTime - videoTime) > 0.1) {
        videoRef.current.currentTime = videoTime;
      }
    }
  }, [currentTime, currentClip, isAssetMode]);
  
  // 资源视频进度和时长更新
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

  // 播放/暂停控制
  const handlePlayPause = () => {
    if (isAssetMode && selectedAsset?.type === 'video') {
      handleAssetPlayPause();
    } else {
      if (isPlaying) {
        onPause();
      } else {
        onPlay();
      }
    }
  };

  // 计算显示的时间和时长
  const displayTime = isAssetMode ? assetVideoTime : currentTime;
  const displayDuration = isAssetMode 
    ? (selectedAsset?.type === 'video' ? assetVideoDuration : 5000) // 图片默认5秒
    : duration;
  const displayIsPlaying = isAssetMode ? assetIsPlaying : isPlaying;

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
        {isAssetMode ? (
          // 资源预览模式
          selectedAsset ? (
            <div className="relative max-w-full max-h-full flex items-center justify-center">
              {selectedAsset.type === 'video' ? (
                <video
                  ref={assetVideoRef}
                  src={selectedAsset.url}
                  className="max-w-full max-h-[calc(100vh-380px)] rounded-lg"
                  muted={isMuted}
                  playsInline
                />
              ) : (
                <img
                  src={selectedAsset.url}
                  alt="预览"
                  className="max-w-full max-h-[calc(100vh-380px)] rounded-lg object-contain"
                />
              )}
              {/* 资源信息标签 */}
              {selectedAsset.sceneName && (
                <div className="absolute top-2 left-2 px-2 py-1 rounded bg-black/60 backdrop-blur-sm">
                  <span className="text-[10px] text-white/70">
                    {selectedAsset.sceneName} #{selectedAsset.shotNumber}
                  </span>
                </div>
              )}
            </div>
          ) : null
        ) : (
          // 轨道预览模式
          currentClip ? (
            <div className="relative max-w-full max-h-full flex items-center justify-center">
              {currentClip.assetType === 'shot_video' && currentClip.url ? (
                <video
                  ref={videoRef}
                  src={currentClip.url}
                  className="max-w-full max-h-[calc(100vh-380px)] rounded-lg"
                  muted={isMuted}
                  playsInline
                />
              ) : currentClip.url || currentClip.thumbnailUrl ? (
                <img
                  src={currentClip.url || currentClip.thumbnailUrl}
                  alt="预览"
                  className="max-w-full max-h-[calc(100vh-380px)] rounded-lg object-contain"
                />
              ) : (
                <div className="flex items-center justify-center">
                  <span className="text-white/20 text-sm">无预览</span>
                </div>
              )}
              
              {/* 字幕叠加 */}
              <SubtitleOverlay subtitles={subtitles} />
            </div>
          ) : (
            <div className="text-center">
              <div className="w-16 h-16 rounded-2xl bg-white/[0.03] flex items-center justify-center mx-auto mb-3">
                <Film size={28} className="text-white/15" />
              </div>
              <span className="text-white/30 text-sm">添加素材到轨道开始预览</span>
            </div>
          )
        )}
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

        {/* 右侧：占位保持对称 */}
        <div className="min-w-[100px]" />
      </div>
    </div>
  );
}
