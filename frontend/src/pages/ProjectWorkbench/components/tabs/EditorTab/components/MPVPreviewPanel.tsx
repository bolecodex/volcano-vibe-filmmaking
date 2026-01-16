/**
 * MPVPreviewPanel - MPV 播放器预览面板
 *
 * 专业级视频预览组件：
 * - 优先使用 MPV 播放器（硬件加速、精确 seek）
 * - 自动降级到 HTML5 播放器
 * - 支持代理文件自动生成
 */
import React, { useEffect, useState, useCallback, useMemo } from 'react';
import {
  Play,
  Pause,
  Film,
  Volume2,
  VolumeX,
  AlertCircle,
  Loader2
} from 'lucide-react';
import { useMPVPlayer, TimelineClipForMPV } from '../hooks/useMPVPlayer';
import PreviewPanel from './PreviewPanel';

// ============================================================================
//                              类型定义
// ============================================================================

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

interface MPVPreviewPanelProps {
  currentTime: number; // 毫秒
  isPlaying: boolean;
  playbackRate?: number;
  duration: number; // 毫秒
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
//                              常量
// ============================================================================

const MICROSECONDS_PER_SECOND = 1_000_000;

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

// ============================================================================
//                              组件
// ============================================================================

export default function MPVPreviewPanel(props: MPVPreviewPanelProps) {
  const {
    currentTime,
    isPlaying,
    duration,
    currentClip,
    clips,
    onPlay,
    onPause,
    onSeek,
    onTimeUpdate,
    selectedAsset
  } = props;

  // MPV 播放器
  const mpv = useMPVPlayer();

  // 是否使用 MPV（加载完成且可用）
  const useMPV = !mpv.state.loading && mpv.state.available && mpv.state.ready;

  // 代理生成状态
  const [proxyStatus, setProxyStatus] = useState<'idle' | 'generating' | 'ready'>('idle');

  // 是否为素材预览模式
  const isAssetMode = !!selectedAsset;

  // ==========================================================================
  //                              MPV 时间轴同步
  // ==========================================================================

  // 当片段列表变化时，重新加载时间轴
  useEffect(() => {
    if (!useMPV || isAssetMode) return;
    if (clips.length === 0) return;

    const loadClips = async () => {
      setProxyStatus('generating');

      try {
        // 转换片段格式
        const mpvClips: TimelineClipForMPV[] = clips.map((c) => ({
          id: c.id,
          assetId: c.assetId,
          assetType: c.assetType,
          startTime: c.startTime,
          duration: c.duration,
          sourceUrl: c.sourceUrl
        }));

        // 加载时间轴（内部会自动处理代理）
        await mpv.loadTimeline(mpvClips);
        setProxyStatus('ready');
      } catch (error) {
        console.error('[MPVPreviewPanel] 加载时间轴失败:', error);
        setProxyStatus('idle');
      }
    };

    loadClips();
  }, [useMPV, clips, isAssetMode]);

  // 播放/暂停同步
  useEffect(() => {
    if (!useMPV || isAssetMode) return;

    if (isPlaying && !mpv.state.isPlaying) {
      mpv.play();
    } else if (!isPlaying && mpv.state.isPlaying) {
      mpv.pause();
    }
  }, [useMPV, isPlaying, mpv.state.isPlaying, isAssetMode]);

  // 时间同步（从 MPV 到父组件）
  useEffect(() => {
    if (!useMPV || isAssetMode) return;

    // MPV 的时间是秒，需要转换为毫秒
    const timeMs = mpv.state.currentTime * 1000;

    // 避免频繁更新
    const diff = Math.abs(timeMs - currentTime);
    if (diff > 50) {
      onTimeUpdate?.(timeMs);
    }
  }, [useMPV, mpv.state.currentTime, isAssetMode]);

  // ==========================================================================
  //                              事件处理
  // ==========================================================================

  const handlePlayPause = useCallback(async () => {
    if (useMPV && !isAssetMode) {
      await mpv.togglePlay();
      if (mpv.state.isPlaying) {
        onPause();
      } else {
        onPlay();
      }
    } else {
      if (isPlaying) {
        onPause();
      } else {
        onPlay();
      }
    }
  }, [useMPV, isAssetMode, mpv, isPlaying, onPlay, onPause]);

  const handleSeek = useCallback(
    async (timeMs: number) => {
      if (useMPV && !isAssetMode) {
        // 转换为微秒
        const timeMicros = timeMs * 1000;
        await mpv.seekTimeline(timeMicros);
      }
      onSeek(timeMs);
    },
    [useMPV, isAssetMode, mpv, onSeek]
  );

  const handleMuteToggle = useCallback(async () => {
    if (useMPV) {
      await mpv.setMute(!mpv.state.muted);
    }
  }, [useMPV, mpv]);

  // ==========================================================================
  //                              渲染
  // ==========================================================================

  // 如果 MPV 正在加载，显示加载状态
  if (mpv.state.loading) {
    return (
      <div className="flex-1 flex flex-col bg-[#0a0a10] min-h-0">
        <div className="flex-shrink-0 h-8 flex items-center justify-center bg-[#0c0c14] border-b border-white/[0.04]">
          <span className="text-[11px] text-white/50">播放器</span>
        </div>

        <div className="flex-1 flex items-center justify-center">
          <div className="text-center">
            <Loader2 className="w-8 h-8 animate-spin text-cyan-400 mx-auto mb-2" />
            <span className="text-white/50 text-sm">初始化播放器...</span>
          </div>
        </div>

        <div className="flex-shrink-0 h-12 bg-[#0c0c14] border-t border-white/[0.04]" />
      </div>
    );
  }

  // 如果 MPV 不可用，降级到 HTML5 播放器
  if (!mpv.state.available) {
    console.log('[MPVPreviewPanel] MPV 不可用，使用 HTML5 播放器');
    return <PreviewPanel {...props} />;
  }

  // 计算显示信息
  const displayTime = isAssetMode ? 0 : currentTime;
  const displayDuration = duration;
  const displayIsPlaying = isAssetMode ? false : mpv.state.isPlaying;

  // MPV 模式渲染
  return (
    <div className="flex-1 flex flex-col bg-[#0a0a10] min-h-0">
      {/* 标题栏 */}
      <div className="flex-shrink-0 h-8 flex items-center justify-center bg-[#0c0c14] border-b border-white/[0.04]">
        <span className="text-[11px] text-white/50">
          {isAssetMode ? '素材预览' : '播放器 (MPV)'}
        </span>
        {proxyStatus === 'generating' && (
          <span className="ml-2 text-[10px] text-yellow-400 flex items-center gap-1">
            <Loader2 className="w-3 h-3 animate-spin" />
            准备代理...
          </span>
        )}
      </div>

      {/* 预览区域 */}
      <div className="flex-1 flex items-center justify-center p-4 min-h-0 bg-black">
        {isAssetMode && selectedAsset ? (
          // 素材预览模式（仍使用 HTML5）
          <div className="relative max-w-full max-h-full flex items-center justify-center">
            {selectedAsset.type === 'video' ? (
              <video
                src={selectedAsset.url}
                className="max-w-full max-h-[calc(100vh-380px)] rounded-lg"
                controls
                playsInline
              />
            ) : (
              <img
                src={selectedAsset.url}
                alt="预览"
                className="max-w-full max-h-[calc(100vh-380px)] rounded-lg object-contain"
              />
            )}
          </div>
        ) : currentClip ? (
          // MPV 模式：显示状态信息（实际视频在单独窗口）
          <div className="text-center">
            <div className="w-16 h-16 rounded-2xl bg-white/[0.03] flex items-center justify-center mx-auto mb-3">
              <Film size={28} className="text-cyan-400" />
            </div>
            <span className="text-white/60 text-sm block mb-2">MPV 播放器</span>
            {currentClip.thumbnailUrl && (
              <img
                src={currentClip.thumbnailUrl}
                alt="当前帧"
                className="max-w-md max-h-64 rounded-lg mx-auto opacity-80"
              />
            )}
          </div>
        ) : (
          // 空状态
          <div className="text-center">
            <div className="w-16 h-16 rounded-2xl bg-white/[0.03] flex items-center justify-center mx-auto mb-3">
              <Film size={28} className="text-white/15" />
            </div>
            <span className="text-white/30 text-sm">添加素材到轨道开始预览</span>
          </div>
        )}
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
            onClick={handleMuteToggle}
            className="p-2 rounded-lg hover:bg-white/10 transition-colors"
            title={mpv.state.muted ? '取消静音' : '静音'}
          >
            {mpv.state.muted ? (
              <VolumeX size={16} className="text-white/50" />
            ) : (
              <Volume2 size={16} className="text-cyan-400" />
            )}
          </button>
        </div>
      </div>

      {/* 错误提示 */}
      {mpv.state.error && (
        <div className="absolute bottom-14 left-4 right-4 bg-red-500/20 border border-red-500/30 rounded-lg p-2 flex items-center gap-2">
          <AlertCircle size={14} className="text-red-400" />
          <span className="text-red-300 text-xs">{mpv.state.error}</span>
        </div>
      )}
    </div>
  );
}
