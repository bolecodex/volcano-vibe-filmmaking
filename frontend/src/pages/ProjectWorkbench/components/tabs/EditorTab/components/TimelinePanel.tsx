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
}> = ({ totalDuration, pixelsPerSecond, scrollX, containerWidth }) => {
  const tickInterval = useMemo(() => calculateTickInterval(pixelsPerSecond), [pixelsPerSecond]);
  
  const visibleTicks = useMemo(() => {
    const startTime = pixelsToTime(0, pixelsPerSecond, scrollX);
    const endTime = pixelsToTime(containerWidth, pixelsPerSecond, scrollX);
    
    const allTicks = generateTicks(totalDuration, tickInterval);
    return allTicks.filter(t => t >= startTime - tickInterval && t <= endTime + tickInterval);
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
            <div 
              className={`w-px ${isMainTick ? 'h-2.5 bg-white/30' : 'h-1.5 bg-white/15'}`}
            />
            {isMainTick && (
              <span className="text-[8px] text-white/40 whitespace-nowrap">
                {formatTimeSimple(time)}
              </span>
            )}
          </div>
        );
      })}
    </div>
  );
};

// 播放头 - 贯穿刻度尺和轨道（实时拖拽版本）
const Playhead: React.FC<{
  currentTime: number;
  totalDuration: number;
  pixelsPerSecond: number;
  scrollX: number;
  containerRef: React.RefObject<HTMLDivElement>;
  onSeek: (time: number) => void;
}> = ({ currentTime, totalDuration, pixelsPerSecond, scrollX, containerRef, onSeek }) => {
  const [isDragging, setIsDragging] = useState(false);
  const [dragTime, setDragTime] = useState(0); // 拖拽时的本地时间状态
  
  // 显示位置：拖拽时用本地状态，否则用 props
  const displayTime = isDragging ? dragTime : currentTime;
  const x = timeToPixels(displayTime, pixelsPerSecond, scrollX);
  
  const handleMouseDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragTime(currentTime); // 初始化拖拽位置
    setIsDragging(true);
  }, [currentTime]);
  
  // 拖拽逻辑 - 实时更新本地状态和全局状态
  useEffect(() => {
    if (!isDragging) return;
    
    const handleMouseMove = (e: MouseEvent) => {
      if (!containerRef.current) return;
      const rect = containerRef.current.getBoundingClientRect();
      const relativeX = e.clientX - rect.left;
      const time = pixelsToTime(relativeX, pixelsPerSecond, scrollX);
      const clampedTime = Math.max(0, Math.min(time, totalDuration));
      
      // 同时更新本地状态（确保视觉立即响应）和全局状态
      setDragTime(clampedTime);
      onSeek(clampedTime);
    };
    
    const handleMouseUp = () => {
      setIsDragging(false);
    };
    
    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', handleMouseUp);
    
    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
    };
  }, [isDragging, pixelsPerSecond, scrollX, totalDuration, onSeek, containerRef]);
  
  if (x < -10 || x > 3000) return null;
  
  return (
    <div
      className="absolute top-0 bottom-0 z-30 pointer-events-none"
      style={{ left: x }}
    >
      {/* 顶部手柄 */}
      <div 
        className={`
          w-2.5 h-3 rounded-sm cursor-ew-resize pointer-events-auto
          ${isDragging ? 'bg-cyan-300 shadow-lg shadow-cyan-400/50' : 'bg-cyan-400'}
        `}
        style={{ marginLeft: '-5px' }}
        onMouseDown={handleMouseDown}
      />
      {/* 垂直线 - 贯穿全部 */}
      <div 
        className={`
          w-px absolute top-0 bottom-0 pointer-events-auto cursor-ew-resize
          ${isDragging ? 'bg-cyan-300' : 'bg-cyan-400/70'}
        `}
        style={{ left: '-0.5px' }}
        onMouseDown={handleMouseDown}
      />
    </div>
  );
};

// 片段项 - 无动画版本，视频直接显示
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
    <div
      className={`
        absolute top-3 bottom-3 rounded-md overflow-hidden cursor-pointer
        ${isSelected 
          ? 'border-2 border-cyan-400' 
          : 'border border-transparent hover:border-white/20'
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
      {/* 媒体内容 */}
      <div className="absolute inset-0 bg-[#1a1a28]">
        {isVideo && clip.sourceUrl ? (
          <video
            src={clip.sourceUrl}
            className="w-full h-full object-cover"
            muted
            preload="metadata"
          />
        ) : clip.thumbnailUrl ? (
          <img
            src={clip.thumbnailUrl}
            alt=""
            className="w-full h-full object-cover"
            loading="lazy"
          />
        ) : null}
      </div>
      
      {/* 渐变遮罩 */}
      <div className="absolute inset-0 bg-gradient-to-t from-black/50 via-transparent to-transparent" />
      
      {/* 左上角类型图标 */}
      <div className="absolute top-1 left-1">
        {isVideo ? (
          <Film size={10} className="text-cyan-400" />
        ) : (
          <ImageIcon size={10} className="text-amber-400" />
        )}
      </div>
      
      {/* 底部信息 */}
      <div className="absolute bottom-0.5 left-1 right-1 flex items-center justify-between">
        <span className="text-[8px] text-white/70 truncate">
          S{clip.sceneId}#{clip.shotNumber}
        </span>
        <span className="text-[8px] text-white/50">
          {formatDuration(clip.duration)}
        </span>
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

// 工具栏（简化版 - 无播放按钮）
const Toolbar: React.FC<{
  currentTime: number;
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
}> = ({
  currentTime,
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
}) => {
  // 滑动条值转换（对数缩放更自然）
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

// 水平滚动条 - 精致版
const HorizontalScrollbar: React.FC<{
  scrollX: number;
  maxScrollX: number;
  containerWidth: number;
  contentWidth: number;
  onScroll: (x: number) => void;
}> = ({ scrollX, maxScrollX, containerWidth, contentWidth, onScroll }) => {
  const [isDragging, setIsDragging] = useState(false);
  const [isHovered, setIsHovered] = useState(false);
  const trackRef = useRef<HTMLDivElement>(null);
  const dragStartRef = useRef<{ mouseX: number; scrollX: number } | null>(null);
  
  // 计算滑块宽度和位置
  const trackWidth = containerWidth - 8; // 左右各留4px边距
  const thumbWidth = Math.max(30, (containerWidth / contentWidth) * trackWidth);
  const availableTrack = trackWidth - thumbWidth;
  const thumbPosition = maxScrollX > 0 
    ? (scrollX / maxScrollX) * availableTrack
    : 0;
  
  const handleTrackClick = useCallback((e: React.MouseEvent) => {
    if (!trackRef.current) return;
    const rect = trackRef.current.getBoundingClientRect();
    const clickX = e.clientX - rect.left - 4; // 减去左边距
    const targetCenter = clickX - thumbWidth / 2;
    const ratio = targetCenter / availableTrack;
    onScroll(Math.max(0, Math.min(ratio * maxScrollX, maxScrollX)));
  }, [availableTrack, thumbWidth, maxScrollX, onScroll]);
  
  const handleThumbMouseDown = useCallback((e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();
    setIsDragging(true);
    dragStartRef.current = {
      mouseX: e.clientX,
      scrollX: scrollX,
    };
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
  
  // 没有需要滚动的内容时隐藏
  if (maxScrollX <= 0) return null;
  
  return (
    <div 
      ref={trackRef}
      className="h-2 bg-transparent cursor-pointer relative flex items-center px-1"
      onClick={handleTrackClick}
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
    >
      {/* 轨道背景 */}
      <div className="absolute inset-x-1 top-1/2 -translate-y-1/2 h-[3px] rounded-full bg-white/[0.06]" />
      
      {/* 滑块 */}
      <div
        className={`
          absolute top-1/2 -translate-y-1/2 rounded-full transition-all duration-150
          ${isDragging 
            ? 'h-[5px] bg-cyan-400/80' 
            : isHovered 
              ? 'h-[4px] bg-white/40' 
              : 'h-[3px] bg-white/20'
          }
        `}
        style={{
          width: thumbWidth,
          left: thumbPosition + 4, // 加上左边距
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
  
  // 容器引用
  const containerRef = useRef<HTMLDivElement>(null);
  const [containerWidth, setContainerWidth] = useState(800);
  
  // 计算每秒像素数
  const pixelsPerSecond = useMemo(() => {
    return BASE_PIXELS_PER_SECOND * zoom;
  }, [zoom]);
  
  // 计算总时长 - 无缓冲，直接使用素材实际时长
  const totalDuration = useMemo(() => {
    if (clips.length === 0) {
      return MIN_TIMELINE_DURATION;
    }
    
    const maxEndTime = clips.reduce((max, clip) => {
      const endTime = clip.startTime + clip.duration;
      return Math.max(max, endTime);
    }, 0);
    
    // 只保留最小时长约束，去掉缓冲
    return Math.max(maxEndTime, MIN_TIMELINE_DURATION);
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
    
    // 按镜头分组，收集每个镜头的所有 is_current 素材
    const shotAssetsMap = new Map<number, { videos: ShotAssetData[]; images: ShotAssetData[]; meta: { scene_id: number; shot_number: number } }>();
    
    shotAssets.forEach(asset => {
      if (!asset.is_current) return;
      if (!asset.file_url && !asset.file_path) return;
      
      let group = shotAssetsMap.get(asset.shot_id);
      if (!group) {
        group = {
          videos: [],
          images: [],
          meta: { scene_id: asset.scene_id, shot_number: asset.shot_number }
        };
        shotAssetsMap.set(asset.shot_id, group);
      }
      
      if (asset.asset_type === 'video') {
        group.videos.push(asset);
      } else {
        group.images.push(asset);
      }
    });
    
    // 每个镜头选择最佳素材：优先视频，其次图片
    const selectedAssets: ShotAssetData[] = [];
    
    shotAssetsMap.forEach((group, shotId) => {
      let selected: ShotAssetData | null = null;
      
      if (group.videos.length > 0) {
        // 优先选择有真实时长的视频
        const videoWithDuration = group.videos.find(v => v.duration_seconds && v.duration_seconds > 0);
        selected = videoWithDuration || group.videos[0];
      } else if (group.images.length > 0) {
        // 没有视频则选择图片
        selected = group.images[0];
      }
      
      if (selected) {
        selectedAssets.push(selected);
      }
    });
    
    // 排序：按场景ID和镜头号
    selectedAssets.sort((a, b) => {
      if (a.scene_id !== b.scene_id) return a.scene_id - b.scene_id;
      return a.shot_number - b.shot_number;
    });
    
    // 生成片段
    let currentStartTime = 0;
    const newClips: TimelineClip[] = [];
    
    selectedAssets.forEach(asset => {
      let duration: number;
      
      if (asset.asset_type === 'video') {
        // 视频：使用真实时长，没有则默认5秒
        if (asset.duration_seconds && asset.duration_seconds > 0) {
          duration = secondsToMicroseconds(asset.duration_seconds);
        } else {
          duration = DEFAULT_VIDEO_DURATION;
        }
      } else {
        // 图片：固定5秒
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
  
  // 点击轨道/刻度尺
  const handleTrackClick = useCallback((e: React.MouseEvent) => {
    const rect = (containerRef.current || e.currentTarget).getBoundingClientRect();
    const x = e.clientX - rect.left;
    const time = pixelsToTime(x, pixelsPerSecond, scrollX);
    seekTo(time);
    selectClip(null);
  }, [pixelsPerSecond, scrollX, seekTo, selectClip]);
  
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
  }, [selectedClipId, deleteSelectedClip]);
  
  const isEmpty = clips.length === 0;
  
  return (
    <div className="h-full flex flex-col bg-[#0a0a10]">
      {/* 工具栏 */}
      <Toolbar
        currentTime={currentTime}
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
      />
      
      {isEmpty ? (
        <EmptyState />
      ) : (
        <div className="flex-1 flex flex-col min-h-0">
          {/* 刻度尺 + 轨道容器（播放头贯穿） */}
          <div 
            ref={containerRef}
            data-timeline-container
            className="flex-1 relative overflow-hidden"
            onWheel={handleWheel}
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
                onTimeClick={seekTo}
              />
            </div>
            
            {/* 轨道区域 */}
            <div 
              data-timeline-track
              className="absolute left-0 right-0 bottom-0 bg-[#12121a] cursor-crosshair"
              style={{ top: 20 }}
              onClick={handleTrackClick}
            >
              {/* 片段 */}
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
            </div>
            
            {/* 播放头 - 贯穿刻度尺和轨道 */}
            <Playhead
              currentTime={currentTime}
              totalDuration={totalDuration}
              pixelsPerSecond={pixelsPerSecond}
              scrollX={scrollX}
              containerRef={containerRef as React.RefObject<HTMLDivElement>}
              onSeek={seekTo}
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
        </div>
      )}
    </div>
  );
}
