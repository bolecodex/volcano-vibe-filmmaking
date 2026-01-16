/**
 * TimelinePanel - 轨道面板组件（剪映风格同步版）
 * 
 * 功能：
 * - 接收外部 clips 和 currentTime（由父组件统一管理）
 * - 帧缩略图渲染（正方形帧平铺）
 * - 播放头实时跟随
 * - 丝滑拖拽交互
 */
import React, { useCallback, useRef, useEffect, useState, useMemo } from 'react';
import {
  Undo2,
  Redo2,
  Scissors,
  Trash2,
  Film,
  Image as ImageIcon,
  FolderOpen,
  Minus,
  Plus,
  Volume2,
  VolumeX,
} from 'lucide-react';
import OptimizedPlayhead from './OptimizedPlayhead';

// ========== 常量 ==========
const MICROSECONDS_PER_SECOND = 1_000_000;
const BASE_PIXELS_PER_SECOND = 100;
const MAX_ZOOM = 5;
const MIN_ZOOM_BASE = 0.2;    // 基础最小缩放（确保滚动条可见）
const MIN_TIMELINE_DURATION = 30 * MICROSECONDS_PER_SECOND;
const TRACK_PADDING_TOP = 8;  // 轨道上方留白
const TRACK_HEIGHT = 100;     // 轨道高度（包含上下留白和信息区域）
const FRAME_HEIGHT = 52;      // 帧区域高度
const INFO_HEIGHT = 16;       // 上下信息区域高度
const CLIP_GAP = 2;           // 素材之间的间隙
const RULER_HEIGHT = 20;      // 刻度尺高度

// ========== 类型定义 ==========
interface TimelineClip {
  id: string;
  assetId: string;
  assetType: 'image' | 'video';
  startTime: number;        // 微秒
  duration: number;         // 微秒
  thumbnailUrl: string;
  sourceUrl: string;
  shotId: number;
  sceneId: number;
  shotNumber: number;
  hasAudio?: boolean;       // 视频是否有音频轨道
}

interface TimelinePanelProps {
  clips: TimelineClip[];
  currentTime: number;        // 微秒
  isPlaying: boolean;
  selectedClipId: string | null;
  canUndo: boolean;
  canRedo: boolean;
  onClipSelect?: (clipId: string | null) => void;
  onSeek: (time: number) => void;  // 微秒
  onPlay: () => void;
  onPause: () => void;
  onDeleteClip?: () => void;
  onUndo?: () => void;
  onRedo?: () => void;
  onDropAsset?: (data: any, insertIndex: number) => void;
  onDropLocalFiles?: (files: File[], insertIndex: number) => void;
}

// ========== 工具函数 ==========
function formatTime(microseconds: number): string {
  const totalSeconds = Math.floor(microseconds / MICROSECONDS_PER_SECOND);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  const ms = Math.floor((microseconds % MICROSECONDS_PER_SECOND) / 10000);
  return `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}.${ms.toString().padStart(2, '0')}`;
}

function formatDuration(microseconds: number): string {
  const seconds = microseconds / MICROSECONDS_PER_SECOND;
  if (seconds < 10) {
    return `${seconds.toFixed(1)}s`;
  }
  return `${Math.round(seconds)}s`;
}

function timeToPixels(microseconds: number, pixelsPerSecond: number, scrollX: number = 0): number {
  return (microseconds / MICROSECONDS_PER_SECOND) * pixelsPerSecond - scrollX;
}

function pixelsToTime(pixels: number, pixelsPerSecond: number, scrollX: number = 0): number {
  return Math.round(((pixels + scrollX) / pixelsPerSecond) * MICROSECONDS_PER_SECOND);
}

function calculateTickInterval(pixelsPerSecond: number): number {
  const targetPixelGap = 80;
  const secondsPerTick = targetPixelGap / pixelsPerSecond;
  const standardIntervals = [0.1, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60];
  
  let bestInterval = 1;
  let minDiff = Infinity;
  
  for (const interval of standardIntervals) {
    const diff = Math.abs(interval - secondsPerTick);
    if (diff < minDiff) {
      minDiff = diff;
      bestInterval = interval;
    }
  }
  
  return Math.round(bestInterval * MICROSECONDS_PER_SECOND);
}

// ========== 子组件 ==========

// 时间刻度尺
const TimeRuler: React.FC<{
  totalDuration: number;
  pixelsPerSecond: number;
  scrollX: number;
  containerWidth: number;
}> = ({ totalDuration, pixelsPerSecond, scrollX, containerWidth }) => {
  const tickInterval = useMemo(() => calculateTickInterval(pixelsPerSecond), [pixelsPerSecond]);
  
  const visibleTicks = useMemo(() => {
    const startTime = pixelsToTime(0, pixelsPerSecond, scrollX);
    const endTime = pixelsToTime(containerWidth, pixelsPerSecond, scrollX);
    
    const ticks: number[] = [];
    let time = 0;
    while (time <= totalDuration) {
      if (time >= startTime - tickInterval && time <= endTime + tickInterval) {
        ticks.push(time);
      }
      time += tickInterval;
    }
    return ticks;
  }, [totalDuration, tickInterval, pixelsPerSecond, scrollX, containerWidth]);
  
  return (
    <div className="h-full relative overflow-hidden">
      {visibleTicks.map(time => {
        const x = timeToPixels(time, pixelsPerSecond, scrollX);
        const isMainTick = time % MICROSECONDS_PER_SECOND === 0;
        
        return (
          <div
            key={time}
            className="absolute top-0 flex flex-col items-center"
            style={{ left: x }}
          >
            <div className={`w-px ${isMainTick ? 'h-2.5 bg-white/30' : 'h-1.5 bg-white/15'}`} />
            {isMainTick && (
              <span className="text-[8px] text-white/40 whitespace-nowrap">
                {Math.floor(time / MICROSECONDS_PER_SECOND / 60).toString().padStart(2, '0')}:
                {Math.floor((time / MICROSECONDS_PER_SECOND) % 60).toString().padStart(2, '0')}
              </span>
            )}
          </div>
        );
      })}
    </div>
  );
};

// 播放头组件 - 丝滑拖拽
const Playhead: React.FC<{
  currentTime: number;
  totalDuration: number;
  pixelsPerSecond: number;
  scrollX: number;
  containerRef: React.RefObject<HTMLDivElement>;
  onSeek: (time: number) => void;
}> = ({ currentTime, totalDuration, pixelsPerSecond, scrollX, containerRef, onSeek }) => {
  const [isDragging, setIsDragging] = useState(false);
  const x = timeToPixels(currentTime, pixelsPerSecond, scrollX);
  
  const handleMouseDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  }, []);
  
  useEffect(() => {
    if (!isDragging) return;
    
    const handleMouseMove = (e: MouseEvent) => {
      if (!containerRef.current) return;
      const rect = containerRef.current.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const time = pixelsToTime(x, pixelsPerSecond, scrollX);
      const clampedTime = Math.max(0, Math.min(time, totalDuration));
      onSeek(clampedTime);
    };
    
    const handleMouseUp = () => {
      setIsDragging(false);
    };
    
    // 直接绑定事件，无节流
    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', handleMouseUp);
    
    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
    };
  }, [isDragging, containerRef, pixelsPerSecond, scrollX, totalDuration, onSeek]);
  
  if (x < -10 || x > 3000) return null;
  
  return (
    <div 
      className="absolute top-0 bottom-0 pointer-events-none z-20"
      style={{ left: x, transform: 'translateX(-50%)' }}
    >
      {/* 顶部手柄 */}
      <div 
        className={`
          w-3 h-3.5 rounded-sm mx-auto cursor-ew-resize pointer-events-auto
          ${isDragging ? 'bg-cyan-300 scale-110' : 'bg-cyan-400 hover:bg-cyan-300'}
          transition-all duration-75
        `}
        style={{ marginTop: 2 }}
        onMouseDown={handleMouseDown}
      />
      {/* 垂直线 */}
      <div 
        className={`
          w-px absolute left-1/2 -translate-x-1/2 pointer-events-auto cursor-ew-resize
          ${isDragging ? 'bg-cyan-300' : 'bg-cyan-400/70'}
        `}
        style={{ top: 14, bottom: 0 }}
        onMouseDown={handleMouseDown}
      />
    </div>
  );
};

// 视频帧缓存（全局缓存避免重复提取）
const videoFrameCache = new Map<string, string[]>();

// 提取视频帧（异步，返回 dataURL 数组）
function extractVideoFrames(
  videoUrl: string,
  frameCount: number,
  onFramesReady: (frames: string[]) => void
): void {
  const cacheKey = `${videoUrl}_${frameCount}`;
  
  // 检查缓存
  if (videoFrameCache.has(cacheKey)) {
    onFramesReady(videoFrameCache.get(cacheKey)!);
    return;
  }
  
  const video = document.createElement('video');
  video.crossOrigin = 'anonymous';
  video.preload = 'metadata';
  video.muted = true;
  
  const frames: string[] = [];
  let currentFrame = 0;
  
  const canvas = document.createElement('canvas');
  canvas.width = 80;
  canvas.height = 52;
  const ctx = canvas.getContext('2d');
  
  video.onloadedmetadata = () => {
    if (!video.duration || !isFinite(video.duration)) {
      video.remove();
      return;
    }
    
    const captureFrame = () => {
      if (currentFrame >= frameCount) {
        videoFrameCache.set(cacheKey, frames);
        onFramesReady(frames);
        video.remove();
        return;
      }
      
      const time = (currentFrame / Math.max(frameCount - 1, 1)) * video.duration;
      video.currentTime = Math.min(time, video.duration - 0.1);
    };
    
    video.onseeked = () => {
      if (ctx) {
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        frames.push(canvas.toDataURL('image/jpeg', 0.6));
      }
      currentFrame++;
      captureFrame();
    };
    
    captureFrame();
  };
  
  video.onerror = () => {
    video.remove();
  };
  
  // 超时处理
  setTimeout(() => {
    if (frames.length < frameCount) {
      video.remove();
    }
  }, 10000);
  
  video.src = videoUrl;
}

// 片段项 - 帧缩略图渲染（参考剪映：上下留空间展示文字）
const ClipItem: React.FC<{
  clip: TimelineClip;
  index: number;
  pixelsPerSecond: number;
  scrollX: number;
  isSelected: boolean;
  isFirst: boolean;
  onClick: () => void;
  onDoubleClick: () => void;
}> = ({ clip, index, pixelsPerSecond, scrollX, isSelected, isFirst, onClick, onDoubleClick }) => {
  const x = timeToPixels(clip.startTime, pixelsPerSecond, scrollX);
  const rawWidth = (clip.duration / MICROSECONDS_PER_SECOND) * pixelsPerSecond;
  // 素材之间留出间隙
  const width = rawWidth - (isFirst ? 0 : CLIP_GAP);
  const actualX = x + (isFirst ? 0 : CLIP_GAP);
  
  // 虚拟化：不在视口内则不渲染
  if (actualX + width < -100 || actualX > 3000) return null;
  
  // 计算需要显示的帧数（基于帧高度，因为是正方形）
  const frameSize = FRAME_HEIGHT;
  const frameCount = Math.max(1, Math.min(Math.ceil(width / frameSize), 10)); // 限制最大帧数
  const isVideo = clip.assetType === 'video';
  
  // 视频帧提取状态
  const [videoFrames, setVideoFrames] = useState<string[]>([]);
  const frameExtractionRef = useRef(false);
  
  // 提取视频帧（只在组件首次渲染时执行）
  useEffect(() => {
    if (!isVideo || !clip.sourceUrl || frameExtractionRef.current) return;
    frameExtractionRef.current = true;
    
    extractVideoFrames(clip.sourceUrl, frameCount, (frames) => {
      setVideoFrames(frames);
    });
  }, [isVideo, clip.sourceUrl, frameCount]);
  
  // 垂直位置：轨道上方留白 + 居中计算
  const totalClipHeight = INFO_HEIGHT + FRAME_HEIGHT + INFO_HEIGHT;
  const topOffset = TRACK_PADDING_TOP + (TRACK_HEIGHT - TRACK_PADDING_TOP * 2 - totalClipHeight) / 2;
  
  return (
    <div
      className={`
        absolute rounded-sm cursor-pointer flex flex-col overflow-hidden
        ${isSelected 
          ? 'ring-2 ring-cyan-400' 
          : 'ring-1 ring-white/10 hover:ring-white/30'
        }
      `}
      style={{ 
        left: actualX, 
        width: Math.max(width, 40),
        top: topOffset,
        height: totalClipHeight,
      }}
      onClick={(e) => {
        e.stopPropagation();
        onClick();
      }}
      onDoubleClick={(e) => {
        e.stopPropagation();
        onDoubleClick();
      }}
    >
      {/* 顶部信息区域：左侧场景信息，右侧格式和时长 */}
      <div 
        className="flex-shrink-0 flex items-center justify-between px-1.5 bg-[#1e3a5f] rounded-t-sm"
        style={{ height: INFO_HEIGHT }}
      >
        <span className="text-[9px] text-white/90 font-medium truncate">
          {clip.sceneId > 0 && clip.shotNumber > 0 
            ? `S${clip.sceneId}#${clip.shotNumber}`
            : `片段${index + 1}`}
        </span>
        <div className="flex items-center gap-1">
          <span className="text-[8px] text-cyan-300 font-medium">
            {isVideo ? 'mp4' : 'jpg'}
          </span>
          <span className="text-[8px] text-white/70">
            {formatDuration(clip.duration)}
          </span>
        </div>
      </div>
      
      {/* 帧缩略图序列 */}
      <div 
        className="flex-1 flex overflow-hidden bg-[#1a1a28]"
        style={{ height: FRAME_HEIGHT }}
      >
        {Array.from({ length: frameCount }).map((_, index) => (
          <div 
            key={index}
            className="flex-shrink-0"
            style={{ width: frameSize, height: FRAME_HEIGHT }}
          >
            {isVideo ? (
              // 视频：使用提取的帧或缩略图
              videoFrames[index] ? (
                <img
                  src={videoFrames[index]}
                  alt=""
                  className="w-full h-full object-cover"
                  draggable={false}
                />
              ) : clip.thumbnailUrl ? (
                <img
                  src={clip.thumbnailUrl}
                  alt=""
                  className="w-full h-full object-cover"
                  draggable={false}
                />
              ) : (
                <div className="w-full h-full bg-[#252530] flex items-center justify-center">
                  <Film size={12} className="text-white/20" />
                </div>
              )
            ) : clip.thumbnailUrl ? (
              <img
                src={clip.thumbnailUrl}
                alt=""
                className="w-full h-full object-cover"
                loading="lazy"
                draggable={false}
              />
            ) : (
              <div className="w-full h-full bg-[#252530] flex items-center justify-center">
                <ImageIcon size={12} className="text-white/20" />
              </div>
            )}
          </div>
        ))}
      </div>
      
      {/* 底部音频信息区域 */}
      <div 
        className="flex-shrink-0 flex items-center px-1.5 bg-[#1e3a5f] rounded-b-sm overflow-hidden"
        style={{ height: INFO_HEIGHT }}
      >
        {isVideo ? (
          // 视频：显示音频图标
          <div className="flex items-center gap-1">
            {clip.hasAudio !== false ? (
              <Volume2 size={10} className="text-cyan-400/80" />
            ) : (
              <VolumeX size={10} className="text-white/30" />
            )}
            <span className="text-[8px] text-white/40">
              {clip.hasAudio !== false ? '有音频' : '无音频'}
            </span>
          </div>
        ) : (
          // 图片：显示静态标识
          <span className="text-[8px] text-white/40">静态图片</span>
        )}
      </div>
    </div>
  );
};

// 空状态
const EmptyState: React.FC = () => (
  <div className="flex-1 flex flex-col items-center justify-center text-white/30">
    <FolderOpen size={48} className="mb-4 opacity-50" />
    <p className="text-base mb-2">素材拖拽到这里，开始你的大作吧~</p>
    <p className="text-sm text-white/20">或从左侧素材库拖拽添加</p>
  </div>
);

// 工具栏
const Toolbar: React.FC<{
  currentTime: number;
  zoom: number;
  minZoom: number;
  maxZoom: number;
  hasSelection: boolean;
  canUndo: boolean;
  canRedo: boolean;
  onSplit: () => void;
  onDelete: () => void;
  onUndo: () => void;
  onRedo: () => void;
  onZoomChange: (zoom: number) => void;
}> = ({
  currentTime,
  zoom,
  minZoom,
  maxZoom,
  hasSelection,
  canUndo,
  canRedo,
  onSplit,
  onDelete,
  onUndo,
  onRedo,
  onZoomChange,
}) => {
  const sliderValue = Math.log(zoom / minZoom) / Math.log(maxZoom / minZoom) * 100;
  
  const handleSliderChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = parseFloat(e.target.value);
    const newZoom = minZoom * Math.pow(maxZoom / minZoom, value / 100);
    onZoomChange(newZoom);
  };
  
  return (
    <div className="h-8 flex items-center justify-between px-3 border-b border-white/[0.06] bg-[#0d0d14]">
      {/* 左侧：操作按钮 */}
      <div className="flex items-center gap-1">
        <button
          onClick={onUndo}
          disabled={!canUndo}
          className="p-1.5 rounded hover:bg-white/[0.06] disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
          title="撤销 (Ctrl+Z)"
        >
          <Undo2 size={14} className={canUndo ? "text-white/60" : "text-white/30"} />
        </button>
        <button
          onClick={onRedo}
          disabled={!canRedo}
          className="p-1.5 rounded hover:bg-white/[0.06] disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
          title="重做 (Ctrl+Shift+Z)"
        >
          <Redo2 size={14} className={canRedo ? "text-white/60" : "text-white/30"} />
        </button>
        
        <div className="w-px h-4 bg-white/10 mx-1" />
        
        <button
          onClick={onSplit}
          disabled={!hasSelection}
          className="p-1.5 rounded hover:bg-white/[0.06] disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
          title="分割"
        >
          <Scissors size={14} className="text-white/60" />
        </button>
        <button
          onClick={onDelete}
          disabled={!hasSelection}
          className="p-1.5 rounded hover:bg-white/[0.06] disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
          title="删除 (Delete)"
        >
          <Trash2 size={14} className="text-white/60" />
        </button>
      </div>
      
      {/* 中间：当前时间 */}
      <span className="text-xs font-mono text-white/70">
        {formatTime(currentTime)}
      </span>
      
      {/* 右侧：缩放滑动条 */}
      <div className="flex items-center gap-2">
        <Minus size={12} className="text-white/40" />
        <input
          type="range"
          min="0"
          max="100"
          value={sliderValue}
          onChange={handleSliderChange}
          className="w-24 h-1 bg-white/10 rounded-full appearance-none cursor-pointer
                     [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-3 [&::-webkit-slider-thumb]:h-3
                     [&::-webkit-slider-thumb]:bg-cyan-400 [&::-webkit-slider-thumb]:rounded-full
                     [&::-webkit-slider-thumb]:cursor-pointer [&::-webkit-slider-thumb]:shadow-md"
        />
        <Plus size={12} className="text-white/40" />
        <span className="text-[10px] text-white/40 min-w-[35px] text-right">
          {(zoom * 100).toFixed(0)}%
        </span>
      </div>
    </div>
  );
};

// 水平滚动条
const HorizontalScrollbar: React.FC<{
  scrollX: number;
  maxScrollX: number;
  containerWidth: number;
  contentWidth: number;
  onScroll: (x: number) => void;
}> = ({ scrollX, maxScrollX, containerWidth, contentWidth, onScroll }) => {
  const [isDragging, setIsDragging] = useState(false);
  const trackRef = useRef<HTMLDivElement>(null);
  const dragStartRef = useRef<{ mouseX: number; scrollX: number } | null>(null);
  
  const trackWidth = containerWidth - 8;
  const thumbWidth = Math.max(30, (containerWidth / contentWidth) * trackWidth);
  const availableTrack = trackWidth - thumbWidth;
  const thumbPosition = maxScrollX > 0 ? (scrollX / maxScrollX) * availableTrack : 0;
  
  const handleTrackClick = useCallback((e: React.MouseEvent) => {
    if (!trackRef.current) return;
    const rect = trackRef.current.getBoundingClientRect();
    const clickX = e.clientX - rect.left - 4;
    const targetCenter = clickX - thumbWidth / 2;
    const ratio = targetCenter / availableTrack;
    onScroll(Math.max(0, Math.min(ratio * maxScrollX, maxScrollX)));
  }, [availableTrack, thumbWidth, maxScrollX, onScroll]);
  
  const handleThumbMouseDown = useCallback((e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();
    setIsDragging(true);
    dragStartRef.current = { mouseX: e.clientX, scrollX: scrollX };
  }, [scrollX]);
  
  useEffect(() => {
    if (!isDragging || !dragStartRef.current) return;
    
    const handleMouseMove = (e: MouseEvent) => {
      if (!dragStartRef.current) return;
      const deltaX = e.clientX - dragStartRef.current.mouseX;
      const scrollDelta = (deltaX / availableTrack) * maxScrollX;
      const newScrollX = dragStartRef.current.scrollX + scrollDelta;
      onScroll(Math.max(0, Math.min(newScrollX, maxScrollX)));
    };
    
    const handleMouseUp = () => {
      setIsDragging(false);
      dragStartRef.current = null;
    };
    
    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', handleMouseUp);
    
    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
    };
  }, [isDragging, availableTrack, maxScrollX, onScroll]);
  
  if (maxScrollX <= 0) return null;
  
  return (
    <div 
      ref={trackRef}
      className="h-3 bg-[#0a0a10] cursor-pointer relative flex-shrink-0"
      onClick={handleTrackClick}
    >
      <div className="absolute inset-x-1 top-1 h-1.5 bg-white/5 rounded-full" />
      <div
        className={`absolute top-1 h-1.5 rounded-full transition-colors ${
          isDragging ? 'bg-cyan-400' : 'bg-white/20 hover:bg-white/30'
        }`}
        style={{ width: thumbWidth, left: thumbPosition + 4 }}
        onMouseDown={handleThumbMouseDown}
      />
    </div>
  );
};

// ========== 主组件 ==========
export default function TimelinePanel({
  clips,
  currentTime,
  isPlaying,
  selectedClipId,
  canUndo,
  canRedo,
  onClipSelect,
  onSeek,
  onPlay,
  onPause,
  onDeleteClip,
  onUndo,
  onRedo,
  onDropAsset,
  onDropLocalFiles,
}: TimelinePanelProps) {
  // 本地状态
  const [zoom, setZoom] = useState(1);
  const [scrollX, setScrollX] = useState(0);
  const [hasInitialized, setHasInitialized] = useState(false);
  const [isDragOver, setIsDragOver] = useState(false);
  const [dropInsertIndex, setDropInsertIndex] = useState<number>(-1);
  
  // 容器引用
  const containerRef = useRef<HTMLDivElement>(null);
  const trackRef = useRef<HTMLDivElement>(null);
  const [containerWidth, setContainerWidth] = useState(800);
  
  // 计算总时长
  const totalDuration = useMemo(() => {
    if (clips.length === 0) return MIN_TIMELINE_DURATION;
    
    // 计算实际内容时长
    const maxEndTime = clips.reduce((max, clip) => {
      // 校验每个片段的数据
      const endTime = clip.startTime + clip.duration;
      if (!Number.isFinite(endTime) || endTime < 0) {
        console.warn('[TimelinePanel] 无效的片段时间:', clip.id, clip.startTime, clip.duration);
        return max;
      }
      return Math.max(max, endTime);
    }, 0);
    
    // 添加 10% 的尾部缓冲（方便用户在末尾操作）
    const bufferDuration = Math.max(maxEndTime * 0.1, 5 * MICROSECONDS_PER_SECOND);
    const calculatedDuration = maxEndTime + bufferDuration;
    
    // 确保至少 30 秒，无上限
    return Math.max(MIN_TIMELINE_DURATION, calculatedDuration);
  }, [clips]);
  
  // 动态计算最小缩放值
  const minZoom = useMemo(() => {
    if (containerWidth <= 0) return MIN_ZOOM_BASE;
    const totalSeconds = totalDuration / MICROSECONDS_PER_SECOND;
    const fitZoom = containerWidth / (totalSeconds * BASE_PIXELS_PER_SECOND);
    return Math.max(MIN_ZOOM_BASE, fitZoom);
  }, [containerWidth, totalDuration]);
  
  // 计算每秒像素数
  const pixelsPerSecond = useMemo(() => BASE_PIXELS_PER_SECOND * zoom, [zoom]);
  
  // 计算内容总宽度
  const contentWidth = useMemo(() => {
    return (totalDuration / MICROSECONDS_PER_SECOND) * pixelsPerSecond;
  }, [totalDuration, pixelsPerSecond]);
  
  // 最大滚动位置
  const maxScrollX = useMemo(() => {
    return Math.max(0, contentWidth - containerWidth);
  }, [contentWidth, containerWidth]);
  
  // 监听容器尺寸
  useEffect(() => {
    if (!containerRef.current) return;
    
    const observer = new ResizeObserver(entries => {
      for (const entry of entries) {
        const width = entry.contentRect.width;
        setContainerWidth(width);
      }
    });
    
    observer.observe(containerRef.current);
    return () => observer.disconnect();
  }, []);
  
  // 首次加载时自动计算缩放
  useEffect(() => {
    if (hasInitialized) return;
    if (clips.length === 0) return;
    if (containerWidth <= 0) return;
    
    setZoom(minZoom);
    setScrollX(0);
    setHasInitialized(true);
  }, [clips.length, containerWidth, minZoom, hasInitialized]);
  
  // 缩放控制
  const handleZoomChange = useCallback((newZoom: number) => {
    setZoom(Math.max(minZoom, Math.min(newZoom, MAX_ZOOM)));
  }, [minZoom]);
  
  // 滚动控制
  const scrollTo = useCallback((x: number) => {
    setScrollX(Math.max(0, Math.min(x, maxScrollX)));
  }, [maxScrollX]);
  
  // 片段选择
  const selectClip = useCallback((clipId: string | null) => {
    onClipSelect?.(clipId);
  }, [onClipSelect]);
  
  // 点击轨道（参考剪映：点击时暂停并跳转到点击位置）
  const handleTrackClick = useCallback((e: React.MouseEvent) => {
    const rect = (containerRef.current || e.currentTarget).getBoundingClientRect();
    const x = e.clientX - rect.left;
    const time = pixelsToTime(x, pixelsPerSecond, scrollX);
    const clampedTime = Math.max(0, Math.min(time, totalDuration));
    
    // 先暂停播放，再跳转到点击位置
    onPause();
    onSeek(clampedTime);
    selectClip(null);
  }, [pixelsPerSecond, scrollX, totalDuration, onSeek, selectClip, onPause]);
  
  // Ctrl + 滚轮缩放
  const handleWheel = useCallback((e: React.WheelEvent) => {
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault();
      const delta = e.deltaY > 0 ? 0.9 : 1.1;
      handleZoomChange(zoom * delta);
    } else {
      scrollTo(scrollX + e.deltaX + e.deltaY);
    }
  }, [zoom, scrollX, handleZoomChange, scrollTo]);
  
  // 计算插入位置（基于鼠标X坐标）
  const calculateInsertIndex = useCallback((clientX: number): number => {
    if (!trackRef.current) return clips.length;
    
    const rect = trackRef.current.getBoundingClientRect();
    const x = clientX - rect.left;
    const time = pixelsToTime(x, pixelsPerSecond, scrollX);
    
    // 找到应该插入的位置
    for (let i = 0; i < clips.length; i++) {
      const clipMidTime = clips[i].startTime + clips[i].duration / 2;
      if (time < clipMidTime) {
        return i;
      }
    }
    return clips.length;
  }, [clips, pixelsPerSecond, scrollX]);
  
  // ========== 拖拽处理 ==========
  
  const handleDragEnter = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(true);
  }, []);
  
  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    e.dataTransfer.dropEffect = 'copy';
    
    // 计算插入位置
    const insertIndex = calculateInsertIndex(e.clientX);
    setDropInsertIndex(insertIndex);
  }, [calculateInsertIndex]);
  
  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    
    // 检查是否真的离开了轨道区域
    const rect = trackRef.current?.getBoundingClientRect();
    if (rect) {
      const { clientX, clientY } = e;
      if (clientX < rect.left || clientX > rect.right || 
          clientY < rect.top || clientY > rect.bottom) {
        setIsDragOver(false);
        setDropInsertIndex(-1);
      }
    }
  }, []);
  
  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);
    
    const insertIndex = calculateInsertIndex(e.clientX);
    setDropInsertIndex(-1);
    
    // 检查是否是本地文件
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      const files: File[] = [];
      for (let i = 0; i < e.dataTransfer.files.length; i++) {
        const file = e.dataTransfer.files[i];
        if (file.type.startsWith('image/') || file.type.startsWith('video/')) {
          files.push(file);
        }
      }
      if (files.length > 0) {
        onDropLocalFiles?.(files, insertIndex);
        return;
      }
    }
    
    // 检查是否是素材库素材
    try {
      const jsonData = e.dataTransfer.getData('application/json');
      if (jsonData) {
        const data = JSON.parse(jsonData);
        onDropAsset?.(data, insertIndex);
      }
    } catch (err) {
      console.error('Failed to parse drop data:', err);
    }
  }, [calculateInsertIndex, onDropAsset, onDropLocalFiles]);
  
  // ========== 键盘快捷键 ==========
  
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      
      // 空格：播放/暂停
      if (e.key === ' ') {
        e.preventDefault();
        if (isPlaying) {
          onPause();
        } else {
          onPlay();
        }
        return;
      }
      
      // Delete/Backspace：删除选中素材
      if ((e.key === 'Delete' || e.key === 'Backspace') && selectedClipId) {
        e.preventDefault();
        onDeleteClip?.();
        return;
      }
      
      // Ctrl+Z：撤回
      if ((e.ctrlKey || e.metaKey) && e.key === 'z' && !e.shiftKey) {
        e.preventDefault();
        onUndo?.();
        return;
      }
      
      // Ctrl+Shift+Z 或 Ctrl+Y：重做
      if ((e.ctrlKey || e.metaKey) && (e.key === 'y' || (e.key === 'z' && e.shiftKey))) {
        e.preventDefault();
        onRedo?.();
        return;
      }
    };
    
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [selectedClipId, isPlaying, onPlay, onPause, onDeleteClip, onUndo, onRedo]);
  
  const isEmpty = clips.length === 0;
  
  // 计算插入指示器位置
  const dropIndicatorX = useMemo(() => {
    if (dropInsertIndex < 0) return -1;
    if (dropInsertIndex === 0) return 0;
    if (dropInsertIndex >= clips.length) {
      const lastClip = clips[clips.length - 1];
      return timeToPixels(lastClip.startTime + lastClip.duration, pixelsPerSecond, scrollX);
    }
    return timeToPixels(clips[dropInsertIndex].startTime, pixelsPerSecond, scrollX);
  }, [dropInsertIndex, clips, pixelsPerSecond, scrollX]);
  
  return (
    <div className="h-full flex flex-col bg-[#0a0a10]">
      {/* 工具栏 */}
      <Toolbar
        currentTime={currentTime}
        zoom={zoom}
        minZoom={minZoom}
        maxZoom={MAX_ZOOM}
        hasSelection={selectedClipId !== null}
        canUndo={canUndo}
        canRedo={canRedo}
        onSplit={() => {}}
        onDelete={() => onDeleteClip?.()}
        onUndo={() => onUndo?.()}
        onRedo={() => onRedo?.()}
        onZoomChange={handleZoomChange}
      />
      
      {/* 拖拽区域（空状态和有内容状态共用） */}
      <div 
        className={`flex-1 flex flex-col min-h-0 relative ${
          isDragOver ? 'ring-2 ring-inset ring-cyan-400/50' : ''
        }`}
        onDragEnter={handleDragEnter}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
      >
        {isEmpty && !isDragOver ? (
          <EmptyState />
        ) : (
          <>
            {/* 刻度尺 + 轨道容器 */}
            <div 
              ref={containerRef}
              data-timeline-container
              className="flex-1 relative overflow-hidden cursor-pointer"
              onWheel={handleWheel}
              onClick={handleTrackClick}
            >
              {/* 时间刻度尺 */}
              <div 
                className="h-5 bg-[#0a0a10] border-b border-white/[0.06] cursor-pointer select-none relative"
                onClick={handleTrackClick}
              >
                <TimeRuler
                  totalDuration={totalDuration}
                  pixelsPerSecond={pixelsPerSecond}
                  scrollX={scrollX}
                  containerWidth={containerWidth}
                />
              </div>
              
              {/* 轨道区域 */}
              <div 
                ref={trackRef}
                data-timeline-track
                className={`absolute left-0 right-0 cursor-crosshair transition-colors ${
                  isDragOver ? 'bg-[#1a2a3a]' : 'bg-[#12121a]'
                }`}
                style={{ top: RULER_HEIGHT, height: TRACK_HEIGHT }}
                onClick={handleTrackClick}
              >
                {/* 片段 */}
                {clips.map((clip, index) => (
                  <ClipItem
                    key={clip.id}
                    clip={clip}
                    index={index}
                    pixelsPerSecond={pixelsPerSecond}
                    scrollX={scrollX}
                    isSelected={clip.id === selectedClipId}
                    isFirst={index === 0}
                    onClick={() => selectClip(clip.id)}
                    onDoubleClick={() => onSeek(clip.startTime)}
                  />
                ))}
                
                {/* 拖拽插入指示器 */}
                {isDragOver && dropIndicatorX >= 0 && (
                  <div 
                    className="absolute top-0 bottom-0 w-0.5 bg-cyan-400 z-30 pointer-events-none"
                    style={{ left: dropIndicatorX }}
                  >
                    <div className="absolute -top-1 left-1/2 -translate-x-1/2 w-2 h-2 bg-cyan-400 rounded-full" />
                  </div>
                )}
              </div>
              
              {/* 播放头 - 使用优化版本 */}
              <OptimizedPlayhead
                currentTime={currentTime}
                totalDuration={totalDuration}
                pixelsPerSecond={pixelsPerSecond}
                scrollX={scrollX}
                containerRef={containerRef as React.RefObject<HTMLDivElement>}
                isPlaying={isPlaying}
                onSeek={onSeek}
              />
            </div>
            
            {/* 水平滚动条 */}
            <HorizontalScrollbar
              scrollX={scrollX}
              maxScrollX={maxScrollX}
              containerWidth={containerWidth}
              contentWidth={contentWidth}
              onScroll={scrollTo}
            />
          </>
        )}
        
        {/* 拖拽时的遮罩提示 */}
        {isDragOver && isEmpty && (
          <div className="absolute inset-0 flex items-center justify-center bg-[#0a0a10]/80 pointer-events-none">
            <div className="text-center">
              <div className="w-16 h-16 rounded-2xl bg-cyan-500/20 flex items-center justify-center mx-auto mb-3">
                <FolderOpen size={28} className="text-cyan-400" />
              </div>
              <span className="text-cyan-400 text-sm font-medium">释放以添加到轨道</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
