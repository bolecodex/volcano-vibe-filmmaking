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
  Maximize2,
} from 'lucide-react';
import OptimizedPlayhead from './OptimizedPlayhead';

// ========== 常量 ==========
const MICROSECONDS_PER_SECOND = 1_000_000;
const BASE_PIXELS_PER_SECOND = 100;
const MAX_ZOOM = 5;
const MIN_ZOOM_ABSOLUTE = 0.01;  // 绝对最小缩放（防止极端情况）
const MIN_TIMELINE_DURATION = 10 * MICROSECONDS_PER_SECOND;  // 空轨道时显示10秒
const FRAME_HEIGHT = 52;      // 帧区域高度
const INFO_HEIGHT = 16;       // 上下信息区域高度
const TRACK_HEIGHT = INFO_HEIGHT + FRAME_HEIGHT + INFO_HEIGHT;  // 素材轨道高度 = 卡片高度 (84px)
const CLIP_GAP = 2;           // 素材之间的间隙
const RULER_HEIGHT = 24;      // 刻度尺高度（增大以容纳文字和刻度）
const TRACK_AREA_PADDING = 16; // 轨道区域上下内边距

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
  selectedClipIds?: string[];             // 多选：所有选中的片段 ID
  canUndo: boolean;
  canRedo: boolean;
  onClipSelect?: (clipId: string | null) => void;
  onToggleClipSelection?: (clipId: string) => void;    // Ctrl/Cmd+点击
  onRangeSelectClip?: (clipId: string) => void;        // Shift+点击
  onSelectAllClips?: () => void;                        // Ctrl/Cmd+A
  onSeek: (time: number) => void;  // 微秒
  onPlay: () => void;
  onPause: () => void;
  onDeleteClip?: () => void;
  onUndo?: () => void;
  onRedo?: () => void;
  onDropAsset?: (data: any, insertIndex: number) => void;
  onDropLocalFiles?: (files: File[], insertIndex: number) => void;
  onTrackAreaClick?: () => void;   // 点击轨道区域（非片段）时触发
  onSplit?: (clipId: string, splitTime: number) => void;  // 剪切片段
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

// 时间刻度尺（参考专业剪辑软件设计）
const TimeRuler: React.FC<{
  totalDuration: number;
  pixelsPerSecond: number;
  scrollX: number;
  containerWidth: number;
}> = ({ totalDuration, pixelsPerSecond, scrollX, containerWidth }) => {
  // 计算主刻度间隔（秒）
  const mainTickInterval = useMemo(() => {
    // 根据缩放级别动态调整主刻度间隔
    const targetPixelGap = 100; // 主刻度之间的目标像素间距
    const secondsPerTick = targetPixelGap / pixelsPerSecond;
    
    // 标准间隔选项
    const intervals = [1, 2, 5, 10, 15, 30, 60, 120, 300];
    let bestInterval = 10;
    
    for (const interval of intervals) {
      if (interval >= secondsPerTick) {
        bestInterval = interval;
        break;
      }
    }
    
    return bestInterval;
  }, [pixelsPerSecond]);
  
  // 计算副刻度数量
  const subTickCount = useMemo(() => {
    if (mainTickInterval <= 2) return 10;
    if (mainTickInterval <= 10) return 10;
    if (mainTickInterval <= 30) return 6;
    return 10;
  }, [mainTickInterval]);
  
  // 生成可见的刻度
  const ticks = useMemo(() => {
    const startTime = pixelsToTime(0, pixelsPerSecond, scrollX) / MICROSECONDS_PER_SECOND;
    const endTime = pixelsToTime(containerWidth, pixelsPerSecond, scrollX) / MICROSECONDS_PER_SECOND;
    
    const result: Array<{ time: number; isMain: boolean; label?: string }> = [];
    const subInterval = mainTickInterval / subTickCount;
    
    // 从第一个可见的主刻度开始
    const firstMainTick = Math.floor(startTime / mainTickInterval) * mainTickInterval;
    
    for (let t = firstMainTick; t <= endTime + mainTickInterval; t += subInterval) {
      if (t < 0) continue;
      
      const isMain = Math.abs(t % mainTickInterval) < 0.001 || Math.abs(t % mainTickInterval - mainTickInterval) < 0.001;
      
      if (isMain) {
        const minutes = Math.floor(t / 60);
        const seconds = Math.floor(t % 60);
        result.push({
          time: t,
          isMain: true,
          label: `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`,
        });
      } else {
        result.push({ time: t, isMain: false });
      }
    }
    
    return result;
  }, [mainTickInterval, subTickCount, pixelsPerSecond, scrollX, containerWidth]);
  
  return (
    <div className="h-full relative overflow-hidden bg-[#1a1a24]">
      {/* 底部边线 */}
      <div className="absolute bottom-0 left-0 right-0 h-px bg-white/10" />
      
      {ticks.map((tick, index) => {
        const x = timeToPixels(tick.time * MICROSECONDS_PER_SECOND, pixelsPerSecond, scrollX);
        
        return (
          <div
            key={index}
            className="absolute bottom-0"
            style={{ left: x }}
          >
            {/* 刻度线（从底部向上） */}
            <div 
              className={`w-px ${tick.isMain ? 'bg-white/40' : 'bg-white/20'}`}
              style={{ 
                height: tick.isMain ? 8 : 4,
                position: 'absolute',
                bottom: 0,
              }}
            />
            {/* 时间标签 */}
            {tick.isMain && tick.label && (
              <span 
                className="absolute text-[10px] text-white/50 whitespace-nowrap select-none"
                style={{ 
                  bottom: 10,
                  left: 4,
                }}
              >
                {tick.label}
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

// ClipItem Props 类型
interface ClipItemProps {
  clip: TimelineClip;
  index: number;
  pixelsPerSecond: number;
  scrollX: number;
  isSelected: boolean;
  isFirst: boolean;
  isLast: boolean;
  nextClipStartTime: number | null;  // 下一个片段的开始时间（用于防止重叠）
  onClick: (e: React.MouseEvent) => void;
  onDoubleClick: () => void;
}

// 片段项 - 帧缩略图渲染（参考剪映：上下留空间展示文字）
// 使用 React.memo 防止不必要的重渲染
const ClipItem = React.memo(function ClipItem({ 
  clip, 
  index, 
  pixelsPerSecond, 
  scrollX, 
  isSelected, 
  isFirst,
  isLast,
  nextClipStartTime,
  onClick, 
  onDoubleClick 
}: ClipItemProps) {
  const x = timeToPixels(clip.startTime, pixelsPerSecond, scrollX);
  const rawWidth = (clip.duration / MICROSECONDS_PER_SECOND) * pixelsPerSecond;
  // 素材之间留出间隙：位置精确对齐刻度，宽度减少产生视觉间隙
  const actualX = x;  // 位置精确对齐时间刻度
  
  // 计算最大允许宽度（防止与下一个片段重叠）
  let maxAllowedWidth = rawWidth - CLIP_GAP;
  if (nextClipStartTime !== null) {
    const nextClipX = timeToPixels(nextClipStartTime, pixelsPerSecond, scrollX);
    // 最大宽度 = 下一个片段的开始位置 - 当前位置 - 间隙
    maxAllowedWidth = Math.max(4, nextClipX - actualX - CLIP_GAP);
  }
  
  // 宽度 = 计算宽度，但不超过最大允许宽度，且至少 4px 保证可见
  const width = Math.min(Math.max(rawWidth - CLIP_GAP, 4), maxAllowedWidth);
  
  // 虚拟化：不在视口内用 CSS 隐藏（而非条件返回 null）
  // 这样避免 React 18 并发渲染时的 Fiber 节点标记问题
  const isOutOfView = actualX + width < -100 || actualX > 3000;
  
  // 计算需要显示的帧数（基于帧高度，因为是正方形）
  const frameSize = FRAME_HEIGHT;
  const frameCount = Math.max(1, Math.min(Math.ceil(width / frameSize), 10)); // 限制最大帧数
  const isVideo = clip.assetType === 'video';
  
  // 视频帧提取状态 - Hooks 必须在 early return 之前调用
  const [videoFrames, setVideoFrames] = useState<string[]>([]);
  const frameExtractionRef = useRef(false);
  
  // 提取视频帧（防止内存泄漏）
  useEffect(() => {
    // 不在视口内时跳过提取
    if (isOutOfView || !isVideo || !clip.sourceUrl || frameExtractionRef.current) return;
    frameExtractionRef.current = true;
    
    // 组件卸载标志
    let isMounted = true;
    
    extractVideoFrames(clip.sourceUrl, frameCount, (frames) => {
      // 只在组件仍然挂载时更新状态
      if (isMounted) {
        setVideoFrames(frames);
      }
    });
    
    return () => {
      isMounted = false;
    };
  }, [isOutOfView, isVideo, clip.sourceUrl, frameCount]);
  
  // 垂直位置：在轨道内垂直居中
  const totalClipHeight = INFO_HEIGHT + FRAME_HEIGHT + INFO_HEIGHT;
  const topOffset = (TRACK_HEIGHT - totalClipHeight) / 2;
  
  // 使用 useCallback 稳定事件处理函数（传递事件对象以支持修饰键检测）
  const handleClick = useCallback((e: React.MouseEvent) => {
    e.stopPropagation();
    onClick(e);
  }, [onClick]);
  
  const handleDoubleClick = useCallback((e: React.MouseEvent) => {
    e.stopPropagation();
    onDoubleClick();
  }, [onDoubleClick]);
  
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
        width: width,  // 使用已计算好的宽度（已包含最小值和最大值限制）
        top: topOffset,
        height: totalClipHeight,
        // 用 visibility 控制可见性，避免条件返回 null
        visibility: isOutOfView ? 'hidden' : 'visible',
        pointerEvents: isOutOfView ? 'none' : 'auto',
      }}
      onClick={handleClick}
      onDoubleClick={handleDoubleClick}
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
        {Array.from({ length: frameCount }).map((_, frameIdx) => (
          <div 
            key={frameIdx}
            className="flex-shrink-0"
            style={{ width: frameSize, height: FRAME_HEIGHT }}
          >
            {isVideo ? (
              // 视频：使用提取的帧或缩略图
              videoFrames[frameIdx] ? (
                <img
                  src={videoFrames[frameIdx]}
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
}, (prevProps, nextProps) => {
  // 自定义比较函数：只在关键 props 变化时重渲染
  return (
    prevProps.clip.id === nextProps.clip.id &&
    prevProps.clip.startTime === nextProps.clip.startTime &&
    prevProps.clip.duration === nextProps.clip.duration &&
    prevProps.isSelected === nextProps.isSelected &&
    prevProps.pixelsPerSecond === nextProps.pixelsPerSecond &&
    prevProps.scrollX === nextProps.scrollX &&
    prevProps.index === nextProps.index
  );
});

// 空状态
const EmptyState: React.FC = () => (
  <div className="flex-1 flex flex-col items-center justify-center text-white/30">
    <FolderOpen size={48} className="mb-4 opacity-50" />
    <p className="text-base mb-2">素材拖拽到这里，开始你的大作吧~</p>
    <p className="text-sm text-white/20">或从左侧素材库拖拽添加</p>
  </div>
);

// 格式化缩放级别显示（每格时间）
const formatZoomLevel = (pixelsPerSecond: number, fps: number = 30): string => {
  const secondsPerTick = 100 / pixelsPerSecond; // 100px 对应的秒数
  
  if (secondsPerTick >= 60) {
    return `${Math.round(secondsPerTick / 60)}min`;
  } else if (secondsPerTick >= 1) {
    return `${secondsPerTick.toFixed(secondsPerTick < 10 ? 1 : 0)}s`;
  } else {
    const frames = Math.round(secondsPerTick * fps);
    return `${frames}f`;
  }
};

// 工具栏
const Toolbar: React.FC<{
  currentTime: number;
  zoom: number;
  minZoom: number;
  maxZoom: number;
  pixelsPerSecond: number;
  hasSelection: boolean;
  selectionCount: number;
  canUndo: boolean;
  canRedo: boolean;
  onSplit: () => void;
  onDelete: () => void;
  onUndo: () => void;
  onRedo: () => void;
  onZoomChange: (zoom: number) => void;
  onFitToContent: () => void;
}> = ({
  currentTime,
  zoom,
  minZoom,
  maxZoom,
  pixelsPerSecond,
  hasSelection,
  selectionCount,
  canUndo,
  canRedo,
  onSplit,
  onDelete,
  onUndo,
  onRedo,
  onZoomChange,
  onFitToContent,
}) => {
  // 长按状态
  const longPressTimerRef = useRef<number | null>(null);
  
  // 缩放步进因子
  const ZOOM_IN_FACTOR = 1.4;
  const ZOOM_OUT_FACTOR = 0.714;
  
  // 计算滑块值（对数刻度）
  const sliderValue = Math.log(zoom / minZoom) / Math.log(maxZoom / minZoom) * 100;
  
  // 是否可以缩小/放大
  const canZoomOut = zoom > minZoom * 1.01;
  const canZoomIn = zoom < maxZoom * 0.99;
  
  // 缩小
  const handleZoomOut = useCallback(() => {
    if (!canZoomOut) return;
    const newZoom = Math.max(minZoom, zoom * ZOOM_OUT_FACTOR);
    onZoomChange(newZoom);
  }, [zoom, minZoom, canZoomOut, onZoomChange]);
  
  // 放大
  const handleZoomIn = useCallback(() => {
    if (!canZoomIn) return;
    const newZoom = Math.min(maxZoom, zoom * ZOOM_IN_FACTOR);
    onZoomChange(newZoom);
  }, [zoom, maxZoom, canZoomIn, onZoomChange]);
  
  // 滑块变化
  const handleSliderChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = parseFloat(e.target.value);
    const newZoom = minZoom * Math.pow(maxZoom / minZoom, value / 100);
    onZoomChange(newZoom);
  };
  
  // 双击滑块重置到默认
  const handleSliderDoubleClick = () => {
    onZoomChange(1);
  };
  
  // 长按开始
  const startLongPress = (action: () => void) => {
    action(); // 立即执行一次
    longPressTimerRef.current = window.setInterval(action, 120);
  };
  
  // 长按结束
  const stopLongPress = () => {
    if (longPressTimerRef.current) {
      clearInterval(longPressTimerRef.current);
      longPressTimerRef.current = null;
    }
  };
  
  // 清理定时器
  useEffect(() => {
    return () => {
      if (longPressTimerRef.current) {
        clearInterval(longPressTimerRef.current);
      }
    };
  }, []);
  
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
          disabled={true}
          className="p-1.5 rounded hover:bg-white/[0.06] disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
          title="功能火速研发中..."
        >
          <Scissors size={14} className="text-white/30" />
        </button>
        
        <div className="w-px h-4 bg-white/10 mx-1" />
        
        <button
          onClick={onDelete}
          disabled={!hasSelection}
          className="p-1.5 rounded hover:bg-red-500/20 disabled:opacity-30 disabled:cursor-not-allowed transition-colors group"
          title={selectionCount > 1 ? `删除选中的 ${selectionCount} 个片段 (Delete)` : '删除选中片段 (Delete)'}
        >
          <Trash2 size={14} className={hasSelection ? "text-red-400 group-hover:text-red-300" : "text-white/30"} />
        </button>
        
        {/* 多选计数提示 */}
        {selectionCount > 1 && (
          <span className="text-[10px] text-cyan-400 font-medium ml-0.5">
            已选 {selectionCount}
          </span>
        )}
      </div>
      
      {/* 右侧：缩放控件 */}
      <div className="flex items-center gap-1">
        
        {/* 缩小按钮 */}
        <button
          onClick={handleZoomOut}
          onMouseDown={() => canZoomOut && startLongPress(handleZoomOut)}
          onMouseUp={stopLongPress}
          onMouseLeave={stopLongPress}
          disabled={!canZoomOut}
          className={`p-1.5 rounded transition-colors
                      ${canZoomOut 
                        ? 'hover:bg-white/[0.08] cursor-pointer' 
                        : 'opacity-30 cursor-not-allowed'}`}
          title="缩小 (Ctrl+-)"
        >
          <Minus size={14} className={canZoomOut ? "text-white/50" : "text-white/20"} />
        </button>
        
        {/* 滑块 */}
        <input
          type="range"
          min="0"
          max="100"
          step="0.5"
          value={sliderValue}
          onChange={handleSliderChange}
          onDoubleClick={handleSliderDoubleClick}
          className="w-24 h-1 bg-white/10 rounded-full appearance-none cursor-pointer
                     [&::-webkit-slider-thumb]:appearance-none 
                     [&::-webkit-slider-thumb]:w-3 
                     [&::-webkit-slider-thumb]:h-3
                     [&::-webkit-slider-thumb]:bg-cyan-400 
                     [&::-webkit-slider-thumb]:rounded-full
                     [&::-webkit-slider-thumb]:cursor-pointer 
                     [&::-webkit-slider-thumb]:shadow-md
                     [&::-webkit-slider-thumb]:hover:bg-cyan-300
                     [&::-webkit-slider-thumb]:transition-colors"
          title="双击重置到默认缩放"
        />
        
        {/* 放大按钮 */}
        <button
          onClick={handleZoomIn}
          onMouseDown={() => canZoomIn && startLongPress(handleZoomIn)}
          onMouseUp={stopLongPress}
          onMouseLeave={stopLongPress}
          disabled={!canZoomIn}
          className={`p-1.5 rounded transition-colors
                      ${canZoomIn 
                        ? 'hover:bg-white/[0.08] cursor-pointer' 
                        : 'opacity-30 cursor-not-allowed'}`}
          title="放大 (Ctrl+=)"
        >
          <Plus size={14} className={canZoomIn ? "text-white/50" : "text-white/20"} />
        </button>
        
        {/* 缩放级别显示 */}
        <span className="text-[11px] font-medium text-cyan-400 min-w-[50px] text-right">
          {formatZoomLevel(pixelsPerSecond)}/格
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
  selectedClipIds: selectedClipIdsProp,
  canUndo,
  canRedo,
  onClipSelect,
  onToggleClipSelection,
  onRangeSelectClip,
  onSelectAllClips,
  onSeek,
  onPlay,
  onPause,
  onDeleteClip,
  onUndo,
  onRedo,
  onDropAsset,
  onDropLocalFiles,
  onTrackAreaClick,
  onSplit,
}: TimelinePanelProps) {
  // 兼容：如果没有传入 selectedClipIds，则从 selectedClipId 推导
  const selectedClipIds = selectedClipIdsProp ?? (selectedClipId ? [selectedClipId] : []);
  const selectedClipIdSet = useMemo(() => new Set(selectedClipIds), [selectedClipIds]);
  const hasSelection = selectedClipIds.length > 0;
  const multiSelectionCount = selectedClipIds.length;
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
  
  // 计算总时长（基于实际素材）
  const totalDuration = useMemo(() => {
    if (clips.length === 0) return MIN_TIMELINE_DURATION;
    
    // 计算实际内容时长
    const maxEndTime = clips.reduce((max, clip) => {
      const endTime = clip.startTime + clip.duration;
      if (!Number.isFinite(endTime) || endTime < 0) {
        console.warn('[TimelinePanel] 无效的片段时间:', clip.id, clip.startTime, clip.duration);
        return max;
      }
      return Math.max(max, endTime);
    }, 0);
    
    // 添加 10% 的尾部缓冲（方便用户在末尾操作），最少2秒
    const bufferDuration = Math.max(maxEndTime * 0.1, 2 * MICROSECONDS_PER_SECOND);
    return maxEndTime + bufferDuration;
  }, [clips]);
  
  // 实际素材时长（不含缓冲，用于播放控制）
  const actualContentDuration = useMemo(() => {
    if (clips.length === 0) return 0;
    return clips.reduce((max, clip) => {
      const endTime = clip.startTime + clip.duration;
      return Number.isFinite(endTime) ? Math.max(max, endTime) : max;
    }, 0);
  }, [clips]);
  
  // 动态计算最小缩放值（确保最小缩放时能完全显示所有内容）
  const minZoom = useMemo(() => {
    if (containerWidth <= 0) return MIN_ZOOM_ABSOLUTE;
    const totalSeconds = totalDuration / MICROSECONDS_PER_SECOND;
    if (totalSeconds <= 0) return MIN_ZOOM_ABSOLUTE;
    
    // 计算能让所有内容完全显示的缩放值（留一点边距）
    const padding = 40; // 左右边距
    const availableWidth = containerWidth - padding;
    const fitZoom = availableWidth / (totalSeconds * BASE_PIXELS_PER_SECOND);
    
    // 确保不低于绝对最小值
    return Math.max(MIN_ZOOM_ABSOLUTE, fitZoom);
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
  
  // 适配内容到视口
  const fitToContent = useCallback(() => {
    if (containerWidth <= 0 || totalDuration <= 0) return;
    
    const padding = 50; // 左右留边距
    const targetContentWidth = containerWidth - padding * 2;
    const targetPixelsPerSecond = targetContentWidth / (totalDuration / MICROSECONDS_PER_SECOND);
    const targetZoom = targetPixelsPerSecond / BASE_PIXELS_PER_SECOND;
    
    const clampedZoom = Math.max(minZoom, Math.min(targetZoom, MAX_ZOOM));
    setZoom(clampedZoom);
    setScrollX(0);
  }, [containerWidth, totalDuration, minZoom]);
  
  // 滚动控制
  const scrollTo = useCallback((x: number) => {
    setScrollX(Math.max(0, Math.min(x, maxScrollX)));
  }, [maxScrollX]);
  
  // 片段选择（单选）
  const selectClip = useCallback((clipId: string | null) => {
    onClipSelect?.(clipId);
  }, [onClipSelect]);

  // 片段点击处理（支持多选修饰键）
  const handleClipClick = useCallback((clipId: string, e: React.MouseEvent) => {
    if (e.ctrlKey || e.metaKey) {
      // Ctrl/Cmd+点击：切换选中状态
      onToggleClipSelection?.(clipId);
    } else if (e.shiftKey) {
      // Shift+点击：范围选择
      onRangeSelectClip?.(clipId);
    } else {
      // 普通点击：单选
      selectClip(clipId);
    }
  }, [selectClip, onToggleClipSelection, onRangeSelectClip]);
  
  // 点击轨道（参考剪映：点击时暂停并跳转到点击位置，切换到轨道播放模式）
  const handleTrackClick = useCallback((e: React.MouseEvent) => {
    const rect = (containerRef.current || e.currentTarget).getBoundingClientRect();
    const x = e.clientX - rect.left;
    const time = pixelsToTime(x, pixelsPerSecond, scrollX);
    const clampedTime = Math.max(0, Math.min(time, totalDuration));
    
    // 先暂停播放，再跳转到点击位置
    onPause();
    onSeek(clampedTime);
    // 点击空白区域清除所有选择
    selectClip(null);
    
    // 通知父组件切换到轨道播放模式
    onTrackAreaClick?.();
  }, [pixelsPerSecond, scrollX, totalDuration, onSeek, selectClip, onPause, onTrackAreaClick]);
  
  // Ctrl + 滚轮缩放（以鼠标位置为中心）
  const handleWheel = useCallback((e: React.WheelEvent) => {
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault();
      
      // 获取鼠标在容器中的位置
      const rect = containerRef.current?.getBoundingClientRect();
      if (!rect) return;
      const mouseX = e.clientX - rect.left;
      
      // 计算鼠标位置对应的时间点
      const mouseTime = pixelsToTime(mouseX, pixelsPerSecond, scrollX);
      
      // 计算新的缩放级别
      const zoomDelta = e.deltaY > 0 ? 0.85 : 1.18;
      const newZoom = Math.max(minZoom, Math.min(MAX_ZOOM, zoom * zoomDelta));
      const newPixelsPerSecond = BASE_PIXELS_PER_SECOND * newZoom;
      
      // 计算新的滚动位置（保持鼠标下的时间点不变）
      const newMousePixelX = timeToPixels(mouseTime, newPixelsPerSecond, 0);
      const newScrollX = Math.max(0, newMousePixelX - mouseX);
      
      setZoom(newZoom);
      setScrollX(newScrollX);
    } else {
      scrollTo(scrollX + e.deltaX + e.deltaY);
    }
  }, [zoom, minZoom, pixelsPerSecond, scrollX, scrollTo]);
  
  // 键盘快捷键（缩放）
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // 只处理 Ctrl/Cmd 组合键
      if (!e.ctrlKey && !e.metaKey) return;
      
      // 避免在输入框中触发
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      
      switch (e.key) {
        case '=':
        case '+':
          e.preventDefault();
          handleZoomChange(zoom * 1.4);
          break;
        case '-':
          e.preventDefault();
          handleZoomChange(zoom * 0.714);
          break;
        case '0':
          e.preventDefault();
          fitToContent();
          break;
        case '1':
          e.preventDefault();
          handleZoomChange(1); // 重置到默认
          break;
      }
    };
    
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [zoom, handleZoomChange, fitToContent]);
  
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
      
      // Delete/Backspace：删除所有选中素材
      if ((e.key === 'Delete' || e.key === 'Backspace') && hasSelection) {
        e.preventDefault();
        onDeleteClip?.();
        return;
      }
      
      // Ctrl/Cmd+A：全选
      if ((e.ctrlKey || e.metaKey) && e.key === 'a') {
        e.preventDefault();
        onSelectAllClips?.();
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
  }, [hasSelection, isPlaying, onPlay, onPause, onDeleteClip, onUndo, onRedo, onSelectAllClips]);
  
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
        pixelsPerSecond={pixelsPerSecond}
        hasSelection={hasSelection}
        selectionCount={multiSelectionCount}
        canUndo={canUndo}
        canRedo={canRedo}
        onSplit={() => {
          if (selectedClipId && onSplit) {
            onSplit(selectedClipId, currentTime);
          }
        }}
        onDelete={() => onDeleteClip?.()}
        onUndo={() => onUndo?.()}
        onRedo={() => onRedo?.()}
        onZoomChange={handleZoomChange}
        onFitToContent={fitToContent}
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
        {/* 刻度尺 + 轨道容器（始终显示） */}
        <div 
          ref={containerRef}
          data-timeline-container
          className="flex-1 flex flex-col relative overflow-hidden cursor-pointer"
          onWheel={handleWheel}
          onClick={handleTrackClick}
        >
          {/* 时间刻度尺 */}
          <div 
            className="flex-shrink-0 cursor-pointer select-none relative"
            style={{ height: RULER_HEIGHT }}
            onClick={handleTrackClick}
          >
            <TimeRuler
              totalDuration={totalDuration}
              pixelsPerSecond={pixelsPerSecond}
              scrollX={scrollX}
              containerWidth={containerWidth}
            />
          </div>
          
          {/* 轨道容器区域（用于垂直居中轨道） */}
          <div 
            className={`flex-1 relative flex items-center transition-colors ${
              isDragOver ? 'bg-[#1a2a3a]' : 'bg-[#18181f]'
            }`}
            onClick={handleTrackClick}
          >
            {/* 素材轨道（固定高度，垂直居中） */}
            <div 
              ref={trackRef}
              data-timeline-track
              className="absolute left-0 right-0 cursor-crosshair bg-[#12121a]"
              style={{ 
                height: TRACK_HEIGHT,
                top: '50%',
                transform: 'translateY(-50%)',
              }}
              onClick={handleTrackClick}
            >
              {/* 空状态提示（在轨道内居中显示） */}
              {isEmpty && !isDragOver && (
                <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
                  <div className="flex items-center gap-3 text-white/20">
                    <FolderOpen size={20} className="opacity-50" />
                    <span className="text-sm">素材拖拽到这里，开始你的大作吧~</span>
                  </div>
                </div>
              )}
              
              {/* 片段 */}
              {clips.map((clip, index) => (
                <ClipItem
                  key={clip.id}
                  clip={clip}
                  index={index}
                  pixelsPerSecond={pixelsPerSecond}
                  scrollX={scrollX}
                  isSelected={selectedClipIdSet.has(clip.id)}
                  isFirst={index === 0}
                  isLast={index === clips.length - 1}
                  nextClipStartTime={index < clips.length - 1 ? clips[index + 1].startTime : null}
                  onClick={(e) => handleClipClick(clip.id, e)}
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
          </div>
          
          {/* 播放头 - 使用优化版本，贯穿整个时间轴区域 */}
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
