/**
 * TimelinePanel - 轨道面板组件（重构版）
 * 
 * 功能：
 * - 时间刻度尺
 * - 播放头（点击跳转+拖拽）
 * - 媒体轨道（片段展示）
 * - 滑动条缩放 + Ctrl+滚轮缩放
 * - 自动适配初始缩放
 */
import React, { useCallback, useRef, useEffect, useState, useMemo } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Undo2,
  Redo2,
  Scissors,
  Trash2,
  Play,
  Pause,
  Film,
  Image as ImageIcon,
  FolderOpen,
  Minus,
  Plus,
} from 'lucide-react';
import {
  MICROSECONDS_PER_SECOND,
  formatTime,
  formatTimeSimple,
  formatDuration,
  timeToPixels,
  pixelsToTime,
  calculateTickInterval,
  generateTicks,
  DEFAULT_IMAGE_DURATION,
  DEFAULT_VIDEO_DURATION,
  secondsToMicroseconds,
  BUFFER_DURATION,
  MIN_TIMELINE_DURATION,
} from '../utils/timeUtils';

// ========== 类型定义 ==========

// 资源数据类型（从后端接口返回）
interface ShotAssetData {
  asset_id: string;
  shot_id: number;
  scene_id: number;
  shot_number: number;
  asset_type: 'image' | 'video';
  file_url: string | null;
  file_path: string | null;
  thumbnail_url: string | null;
  duration_seconds: number | null;
  is_current: boolean;
  created_at: string | null;
}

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

interface TimelinePanelProps {
  shotAssets: ShotAssetData[];
  onClipSelect?: (clip: TimelineClip | null) => void;
  onTimeChange?: (time: number) => void;
}

// ========== 常量 ==========
const BASE_PIXELS_PER_SECOND = 100;
const MIN_ZOOM = 0.1;
const MAX_ZOOM = 5;

// ========== 工具函数 ==========
function generateClipId(): string {
  return `clip-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}

// ========== 子组件 ==========

// 时间刻度尺
const TimeRuler: React.FC<{
  totalDuration: number;
  pixelsPerSecond: number;
  scrollX: number;
  containerWidth: number;
  onTimeClick: (time: number) => void;
}> = ({ totalDuration, pixelsPerSecond, scrollX, containerWidth, onTimeClick }) => {
  const tickInterval = useMemo(() => calculateTickInterval(pixelsPerSecond), [pixelsPerSecond]);
  
  const visibleTicks = useMemo(() => {
    const startTime = pixelsToTime(0, pixelsPerSecond, scrollX);
    const endTime = pixelsToTime(containerWidth, pixelsPerSecond, scrollX);
    
    const allTicks = generateTicks(totalDuration, tickInterval);
    return allTicks.filter(t => t >= startTime - tickInterval && t <= endTime + tickInterval);
  }, [totalDuration, tickInterval, pixelsPerSecond, scrollX, containerWidth]);
  
  const handleClick = useCallback((e: React.MouseEvent) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const time = pixelsToTime(x, pixelsPerSecond, scrollX);
    onTimeClick(time);
  }, [pixelsPerSecond, scrollX, onTimeClick]);
  
  return (
    <div 
      className="h-6 bg-[#0a0a10] border-b border-white/[0.06] cursor-pointer select-none relative overflow-hidden"
      onClick={handleClick}
    >
      {visibleTicks.map(time => {
        const x = timeToPixels(time, pixelsPerSecond, scrollX);
        const isMainTick = time % MICROSECONDS_PER_SECOND === 0;
        
        return (
          <div
            key={time}
            className="absolute top-0 flex flex-col items-center"
            style={{ left: x }}
          >
            <div 
              className={`w-px ${isMainTick ? 'h-3 bg-white/30' : 'h-2 bg-white/15'}`}
            />
            {isMainTick && (
              <span className="text-[9px] text-white/40 mt-0.5 whitespace-nowrap">
                {formatTimeSimple(time)}
              </span>
            )}
          </div>
        );
      })}
    </div>
  );
};

// 播放头
const Playhead: React.FC<{
  currentTime: number;
  totalDuration: number;
  pixelsPerSecond: number;
  scrollX: number;
  trackHeight: number;
  onDrag: (time: number) => void;
  onDragEnd: () => void;
}> = ({ currentTime, totalDuration, pixelsPerSecond, scrollX, trackHeight, onDrag, onDragEnd }) => {
  const [isDragging, setIsDragging] = useState(false);
  const rafRef = useRef<number | null>(null);
  
  const x = timeToPixels(currentTime, pixelsPerSecond, scrollX);
  
  const handleMouseDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  }, []);
  
  useEffect(() => {
    if (!isDragging) return;
    
    const handleMouseMove = (e: MouseEvent) => {
      if (rafRef.current) return;
      
      rafRef.current = requestAnimationFrame(() => {
        const container = document.querySelector('[data-timeline-track]');
        if (!container) {
          rafRef.current = null;
          return;
        }
        
        const rect = container.getBoundingClientRect();
        const relativeX = e.clientX - rect.left;
        const time = pixelsToTime(relativeX, pixelsPerSecond, scrollX);
        onDrag(Math.max(0, Math.min(time, totalDuration)));
        rafRef.current = null;
      });
    };
    
    const handleMouseUp = () => {
      setIsDragging(false);
      onDragEnd();
      if (rafRef.current) {
        cancelAnimationFrame(rafRef.current);
        rafRef.current = null;
      }
    };
    
    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', handleMouseUp);
    
    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
    };
  }, [isDragging, pixelsPerSecond, scrollX, totalDuration, onDrag, onDragEnd]);
  
  if (x < -10 || x > 3000) return null;
  
  return (
    <div
      className="absolute top-0 z-30 pointer-events-none"
      style={{ left: x, transform: 'translateX(-50%)' }}
    >
      <div 
        className="w-3 h-3 bg-red-500 pointer-events-auto cursor-ew-resize"
        style={{
          clipPath: 'polygon(50% 100%, 0 0, 100% 0)',
          marginLeft: '-1.5px',
        }}
        onMouseDown={handleMouseDown}
      />
      <div 
        className="w-0.5 bg-red-500 pointer-events-auto cursor-ew-resize"
        style={{ height: trackHeight, marginLeft: '5px' }}
        onMouseDown={handleMouseDown}
      />
    </div>
  );
};

// 片段项
const ClipItem: React.FC<{
  clip: TimelineClip;
  pixelsPerSecond: number;
  scrollX: number;
  isSelected: boolean;
  onClick: () => void;
  onDoubleClick: () => void;
}> = ({ clip, pixelsPerSecond, scrollX, isSelected, onClick, onDoubleClick }) => {
  const x = timeToPixels(clip.startTime, pixelsPerSecond, scrollX);
  const width = (clip.duration / MICROSECONDS_PER_SECOND) * pixelsPerSecond;
  
  if (x + width < -100 || x > 3000) return null;
  
  const isVideo = clip.assetType === 'video';
  
  return (
    <motion.div
      layout
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.95 }}
      className={`
        absolute top-1 bottom-1 rounded overflow-hidden cursor-pointer
        ${isSelected 
          ? 'ring-2 ring-cyan-400 ring-offset-1 ring-offset-[#12121a]' 
          : 'hover:ring-1 hover:ring-white/30'
        }
      `}
      style={{ 
        left: x, 
        width: Math.max(width, 20),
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
      <div className="absolute inset-0 bg-[#1a1a28]">
        {clip.thumbnailUrl && (
          <img
            src={clip.thumbnailUrl}
            alt=""
            className="w-full h-full object-cover opacity-80"
            loading="lazy"
          />
        )}
      </div>
      
      <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent" />
      
      <div className="absolute top-1 left-1">
        {isVideo ? (
          <Film size={10} className="text-cyan-400" />
        ) : (
          <ImageIcon size={10} className="text-amber-400" />
        )}
      </div>
      
      <div className="absolute bottom-0.5 left-1 right-1 flex items-center justify-between">
        <span className="text-[8px] text-white/70 truncate">
          S{clip.sceneId}#{clip.shotNumber}
        </span>
        <span className="text-[8px] text-white/50">
          {formatDuration(clip.duration)}
        </span>
      </div>
      
      {isSelected && (
        <div className="absolute inset-0 border-2 border-cyan-400 rounded pointer-events-none" />
      )}
    </motion.div>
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

// 工具栏（带滑动条缩放）
const Toolbar: React.FC<{
  currentTime: number;
  isPlaying: boolean;
  zoom: number;
  minZoom: number;
  maxZoom: number;
  canUndo: boolean;
  canRedo: boolean;
  hasSelection: boolean;
  onUndo: () => void;
  onRedo: () => void;
  onSplit: () => void;
  onDelete: () => void;
  onZoomChange: (zoom: number) => void;
  onTogglePlay: () => void;
}> = ({
  currentTime,
  isPlaying,
  zoom,
  minZoom,
  maxZoom,
  canUndo,
  canRedo,
  hasSelection,
  onUndo,
  onRedo,
  onSplit,
  onDelete,
  onZoomChange,
  onTogglePlay,
}) => {
  // 滑动条值转换（对数缩放更自然）
  const sliderValue = Math.log(zoom / minZoom) / Math.log(maxZoom / minZoom) * 100;
  
  const handleSliderChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = parseFloat(e.target.value);
    const newZoom = minZoom * Math.pow(maxZoom / minZoom, value / 100);
    onZoomChange(newZoom);
  };
  
  return (
    <div className="h-10 flex items-center justify-between px-3 border-b border-white/[0.06] bg-[#0d0d14]">
      {/* 左侧：操作按钮 */}
      <div className="flex items-center gap-1">
        <button
          onClick={onUndo}
          disabled={!canUndo}
          className="p-1.5 rounded hover:bg-white/[0.06] disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
          title="撤销"
        >
          <Undo2 size={14} className="text-white/60" />
        </button>
        <button
          onClick={onRedo}
          disabled={!canRedo}
          className="p-1.5 rounded hover:bg-white/[0.06] disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
          title="重做"
        >
          <Redo2 size={14} className="text-white/60" />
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
          title="删除"
        >
          <Trash2 size={14} className="text-white/60" />
        </button>
      </div>
      
      {/* 中间：播放控制 + 时间 */}
      <div className="flex items-center gap-3">
        <button
          onClick={onTogglePlay}
          className="p-1.5 rounded bg-cyan-500/20 hover:bg-cyan-500/30 transition-colors"
        >
          {isPlaying ? (
            <Pause size={14} className="text-cyan-400" />
          ) : (
            <Play size={14} className="text-cyan-400" />
          )}
        </button>
        <span className="text-xs font-mono text-white/70 min-w-[70px]">
          {formatTime(currentTime)}
        </span>
      </div>
      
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
  
  const thumbWidth = Math.max(40, (containerWidth / contentWidth) * containerWidth);
  const thumbPosition = maxScrollX > 0 
    ? (scrollX / maxScrollX) * (containerWidth - thumbWidth)
    : 0;
  
  const handleTrackClick = useCallback((e: React.MouseEvent) => {
    if (!trackRef.current) return;
    const rect = trackRef.current.getBoundingClientRect();
    const clickX = e.clientX - rect.left;
    const ratio = clickX / containerWidth;
    onScroll(ratio * maxScrollX);
  }, [containerWidth, maxScrollX, onScroll]);
  
  const handleThumbMouseDown = useCallback((e: React.MouseEvent) => {
    e.stopPropagation();
    setIsDragging(true);
  }, []);
  
  useEffect(() => {
    if (!isDragging) return;
    
    const handleMouseMove = (e: MouseEvent) => {
      if (!trackRef.current) return;
      const rect = trackRef.current.getBoundingClientRect();
      const x = e.clientX - rect.left - thumbWidth / 2;
      const ratio = x / (containerWidth - thumbWidth);
      onScroll(Math.max(0, Math.min(ratio * maxScrollX, maxScrollX)));
    };
    
    const handleMouseUp = () => setIsDragging(false);
    
    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', handleMouseUp);
    
    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
    };
  }, [isDragging, thumbWidth, containerWidth, maxScrollX, onScroll]);
  
  if (maxScrollX <= 0) return <div className="h-3 bg-[#08080c]" />;
  
  return (
    <div 
      ref={trackRef}
      className="h-3 bg-[#08080c] cursor-pointer"
      onClick={handleTrackClick}
    >
      <div
        className={`h-full rounded-full transition-colors ${
          isDragging ? 'bg-cyan-500/50' : 'bg-white/20 hover:bg-white/30'
        }`}
        style={{
          width: thumbWidth,
          marginLeft: thumbPosition,
        }}
        onMouseDown={handleThumbMouseDown}
      />
    </div>
  );
};

// ========== 主组件 ==========

export default function TimelinePanel({
  shotAssets,
  onClipSelect,
  onTimeChange,
}: TimelinePanelProps) {
  // 状态
  const [clips, setClips] = useState<TimelineClip[]>([]);
  const [currentTime, setCurrentTime] = useState(0);
  const [zoom, setZoom] = useState(1);
  const [scrollX, setScrollX] = useState(0);
  const [selectedClipId, setSelectedClipId] = useState<string | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  
  // 容器引用
  const containerRef = useRef<HTMLDivElement>(null);
  const [containerWidth, setContainerWidth] = useState(800);
  
  // 轨道高度
  const trackHeight = 80;
  
  // 计算每秒像素数
  const pixelsPerSecond = useMemo(() => {
    return BASE_PIXELS_PER_SECOND * zoom;
  }, [zoom]);
  
  // 计算总时长
  const totalDuration = useMemo(() => {
    if (clips.length === 0) {
      return MIN_TIMELINE_DURATION;
    }
    
    const maxEndTime = clips.reduce((max, clip) => {
      const endTime = clip.startTime + clip.duration;
      return Math.max(max, endTime);
    }, 0);
    
    return Math.max(maxEndTime + BUFFER_DURATION, MIN_TIMELINE_DURATION);
  }, [clips]);
  
  // 计算内容总宽度
  const contentWidth = useMemo(() => {
    const seconds = totalDuration / MICROSECONDS_PER_SECOND;
    return seconds * pixelsPerSecond;
  }, [totalDuration, pixelsPerSecond]);
  
  // 最大滚动位置
  const maxScrollX = useMemo(() => {
    return Math.max(0, contentWidth - containerWidth);
  }, [contentWidth, containerWidth]);
  
  // 初始化轨道
  useEffect(() => {
    if (shotAssets.length === 0) {
      setClips([]);
      return;
    }
    
    // 按镜头分组，每个镜头只取一个 is_current 的素材（优先视频）
    const shotMap = new Map<number, ShotAssetData>();
    
    shotAssets.forEach(asset => {
      if (!asset.is_current) return;
      if (!asset.file_url && !asset.file_path) return;
      
      const existing = shotMap.get(asset.shot_id);
      if (!existing) {
        shotMap.set(asset.shot_id, asset);
      } else {
        if (asset.asset_type === 'video' && existing.asset_type === 'image') {
          shotMap.set(asset.shot_id, asset);
        }
      }
    });
    
    // 排序
    const sortedAssets = Array.from(shotMap.values()).sort((a, b) => {
      if (a.scene_id !== b.scene_id) return a.scene_id - b.scene_id;
      return a.shot_number - b.shot_number;
    });
    
    // 生成片段
    let currentStartTime = 0;
    const newClips: TimelineClip[] = [];
    
    sortedAssets.forEach(asset => {
      let duration: number;
      if (asset.asset_type === 'video' && asset.duration_seconds) {
        duration = secondsToMicroseconds(asset.duration_seconds);
      } else if (asset.asset_type === 'video') {
        duration = DEFAULT_VIDEO_DURATION;
      } else {
        duration = DEFAULT_IMAGE_DURATION;
      }
      
      const clip: TimelineClip = {
        id: generateClipId(),
        assetId: asset.asset_id,
        assetType: asset.asset_type,
        startTime: currentStartTime,
        duration,
        thumbnailUrl: asset.thumbnail_url || asset.file_url || '',
        sourceUrl: asset.file_url || asset.file_path || '',
        shotId: asset.shot_id,
        sceneId: asset.scene_id,
        shotNumber: asset.shot_number,
      };
      
      newClips.push(clip);
      currentStartTime += duration;
    });
    
    setClips(newClips);
    setCurrentTime(0);
    setScrollX(0);
    setSelectedClipId(null);
  }, [shotAssets]);
  
  // 监听容器尺寸并自动计算初始缩放
  useEffect(() => {
    if (!containerRef.current) return;
    
    const observer = new ResizeObserver(entries => {
      for (const entry of entries) {
        const width = entry.contentRect.width;
        setContainerWidth(width);
        
        // 首次加载时自动计算缩放，让所有素材可见
        if (clips.length > 0 && width > 0) {
          const totalSeconds = totalDuration / MICROSECONDS_PER_SECOND;
          const idealPixelsPerSecond = (width - 40) / totalSeconds; // 留一些边距
          const idealZoom = idealPixelsPerSecond / BASE_PIXELS_PER_SECOND;
          
          // 限制缩放范围
          const clampedZoom = Math.max(MIN_ZOOM, Math.min(idealZoom, 1));
          setZoom(clampedZoom);
          setScrollX(0);
        }
      }
    });
    
    observer.observe(containerRef.current);
    return () => observer.disconnect();
  }, [clips.length, totalDuration]);
  
  // 播放控制
  const seekTo = useCallback((time: number) => {
    const targetTime = Math.max(0, Math.min(time, totalDuration));
    setCurrentTime(targetTime);
    onTimeChange?.(targetTime);
  }, [totalDuration, onTimeChange]);
  
  const togglePlay = useCallback(() => {
    setIsPlaying(prev => !prev);
  }, []);
  
  // 缩放控制
  const handleZoomChange = useCallback((newZoom: number) => {
    setZoom(Math.max(MIN_ZOOM, Math.min(newZoom, MAX_ZOOM)));
  }, []);
  
  // 滚动控制
  const scrollTo = useCallback((x: number) => {
    setScrollX(Math.max(0, Math.min(x, maxScrollX)));
  }, [maxScrollX]);
  
  // 片段选择
  const selectClip = useCallback((clipId: string | null) => {
    setSelectedClipId(clipId);
    if (clipId) {
      const clip = clips.find(c => c.id === clipId);
      if (clip) {
        onClipSelect?.(clip);
      }
    } else {
      onClipSelect?.(null);
    }
  }, [clips, onClipSelect]);
  
  // 删除片段
  const deleteSelectedClip = useCallback(() => {
    if (selectedClipId) {
      setClips(prev => prev.filter(c => c.id !== selectedClipId));
      setSelectedClipId(null);
      onClipSelect?.(null);
    }
  }, [selectedClipId, onClipSelect]);
  
  // 分割片段
  const splitClipAtCurrentTime = useCallback(() => {
    const clipToSplit = clips.find(clip => 
      currentTime > clip.startTime && currentTime < clip.startTime + clip.duration
    );
    
    if (!clipToSplit) return;
    
    const splitPoint = currentTime - clipToSplit.startTime;
    
    const firstHalf: TimelineClip = {
      ...clipToSplit,
      id: generateClipId(),
      duration: splitPoint,
    };
    
    const secondHalf: TimelineClip = {
      ...clipToSplit,
      id: generateClipId(),
      startTime: currentTime,
      duration: clipToSplit.duration - splitPoint,
    };
    
    setClips(prev => {
      const newClips = prev.filter(c => c.id !== clipToSplit.id);
      newClips.push(firstHalf, secondHalf);
      return newClips.sort((a, b) => a.startTime - b.startTime);
    });
  }, [clips, currentTime]);
  
  // 点击轨道
  const handleTrackClick = useCallback((e: React.MouseEvent) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const time = pixelsToTime(x, pixelsPerSecond, scrollX);
    seekTo(time);
    selectClip(null);
  }, [pixelsPerSecond, scrollX, seekTo, selectClip]);
  
  // 播放头拖拽
  const handlePlayheadDrag = useCallback((time: number) => {
    seekTo(time);
  }, [seekTo]);
  
  // Ctrl + 滚轮缩放
  const handleWheel = useCallback((e: React.WheelEvent) => {
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault();
      const delta = e.deltaY > 0 ? 0.9 : 1.1;
      handleZoomChange(zoom * delta);
    } else {
      // 水平滚动
      scrollTo(scrollX + e.deltaX + e.deltaY);
    }
  }, [zoom, scrollX, handleZoomChange, scrollTo]);
  
  // 键盘快捷键
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement) return;
      
      switch (e.key) {
        case ' ':
          e.preventDefault();
          togglePlay();
          break;
        case 'Delete':
        case 'Backspace':
          if (selectedClipId) {
            e.preventDefault();
            deleteSelectedClip();
          }
          break;
      }
    };
    
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [togglePlay, selectedClipId, deleteSelectedClip]);
  
  const isEmpty = clips.length === 0;
  
  return (
    <div className="h-full flex flex-col bg-[#0a0a10]">
      {/* 工具栏 */}
      <Toolbar
        currentTime={currentTime}
        isPlaying={isPlaying}
        zoom={zoom}
        minZoom={MIN_ZOOM}
        maxZoom={MAX_ZOOM}
        canUndo={false}
        canRedo={false}
        hasSelection={selectedClipId !== null}
        onUndo={() => {}}
        onRedo={() => {}}
        onSplit={splitClipAtCurrentTime}
        onDelete={deleteSelectedClip}
        onZoomChange={handleZoomChange}
        onTogglePlay={togglePlay}
      />
      
      {isEmpty ? (
        <EmptyState />
      ) : (
        <div className="flex-1 flex flex-col min-h-0">
          {/* 时间刻度尺 */}
          <TimeRuler
            totalDuration={totalDuration}
            pixelsPerSecond={pixelsPerSecond}
            scrollX={scrollX}
            containerWidth={containerWidth}
            onTimeClick={seekTo}
          />
          
          {/* 轨道区域 */}
          <div 
            ref={containerRef}
            data-timeline-track
            className="flex-1 relative bg-[#12121a] overflow-hidden cursor-crosshair"
            style={{ minHeight: trackHeight }}
            onClick={handleTrackClick}
            onWheel={handleWheel}
          >
            {/* 播放头 */}
            <Playhead
              currentTime={currentTime}
              totalDuration={totalDuration}
              pixelsPerSecond={pixelsPerSecond}
              scrollX={scrollX}
              trackHeight={trackHeight}
              onDrag={handlePlayheadDrag}
              onDragEnd={() => {}}
            />
            
            {/* 片段 */}
            <AnimatePresence>
              {clips.map(clip => (
                <ClipItem
                  key={clip.id}
                  clip={clip}
                  pixelsPerSecond={pixelsPerSecond}
                  scrollX={scrollX}
                  isSelected={clip.id === selectedClipId}
                  onClick={() => selectClip(clip.id)}
                  onDoubleClick={() => seekTo(clip.startTime)}
                />
              ))}
            </AnimatePresence>
          </div>
          
          {/* 水平滚动条 */}
          <HorizontalScrollbar
            scrollX={scrollX}
            maxScrollX={maxScrollX}
            containerWidth={containerWidth}
            contentWidth={contentWidth}
            onScroll={scrollTo}
          />
        </div>
      )}
    </div>
  );
}
