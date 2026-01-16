/**
 * VirtualizedClipList - 虚拟化片段列表
 * 
 * 优化策略：
 * 1. 只渲染可视区域内的片段
 * 2. 使用 IntersectionObserver 延迟加载缩略图
 * 3. 缓存帧提取结果
 * 4. 批量更新减少重绘
 */

import React, { useMemo, useCallback, useRef, useState, useEffect, memo } from 'react';
import { Film, Image as ImageIcon, Volume2, VolumeX } from 'lucide-react';

// ========== 常量 ==========

const MICROSECONDS_PER_SECOND = 1_000_000;
const CLIP_GAP = 2;
const FRAME_HEIGHT = 52;
const INFO_HEIGHT = 16;
const TRACK_HEIGHT = 100;
const TRACK_PADDING_TOP = 8;

// ========== 类型定义 ==========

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
  hasAudio?: boolean;
}

interface VirtualizedClipListProps {
  clips: TimelineClip[];
  pixelsPerSecond: number;
  scrollX: number;
  viewportWidth: number;
  selectedClipId: string | null;
  onClipSelect: (clipId: string) => void;
  onClipDoubleClick: (clipId: string) => void;
}

// ========== 工具函数 ==========

function timeToPixels(timeMicros: number, pixelsPerSecond: number, scrollX: number): number {
  return (timeMicros / MICROSECONDS_PER_SECOND) * pixelsPerSecond - scrollX;
}

function formatDuration(microseconds: number): string {
  const seconds = microseconds / MICROSECONDS_PER_SECOND;
  if (seconds < 10) {
    return `${seconds.toFixed(1)}s`;
  }
  return `${Math.round(seconds)}s`;
}

// ========== 帧缓存 ==========

const videoFrameCache = new Map<string, string[]>();

function extractVideoFrames(
  videoUrl: string,
  frameCount: number,
  onFramesReady: (frames: string[]) => void
): void {
  const cacheKey = `${videoUrl}_${frameCount}`;
  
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
  
  video.onerror = () => video.remove();
  
  setTimeout(() => {
    if (frames.length < frameCount) {
      video.remove();
    }
  }, 10000);
  
  video.src = videoUrl;
}

// ========== 单个片段组件 ==========

const ClipItem = memo(function ClipItem({
  clip,
  index,
  x,
  width,
  isSelected,
  isFirst,
  onClick,
  onDoubleClick,
}: {
  clip: TimelineClip;
  index: number;
  x: number;
  width: number;
  isSelected: boolean;
  isFirst: boolean;
  onClick: () => void;
  onDoubleClick: () => void;
}) {
  const actualX = x + (isFirst ? 0 : CLIP_GAP);
  const actualWidth = width - (isFirst ? 0 : CLIP_GAP);
  
  const frameSize = FRAME_HEIGHT;
  const frameCount = Math.max(1, Math.min(Math.ceil(actualWidth / frameSize), 10));
  const isVideo = clip.assetType === 'video';
  
  const [videoFrames, setVideoFrames] = useState<string[]>([]);
  const [isVisible, setIsVisible] = useState(false);
  const clipRef = useRef<HTMLDivElement>(null);
  const frameExtractionRef = useRef(false);
  
  // 可见性检测
  useEffect(() => {
    const element = clipRef.current;
    if (!element) return;
    
    const observer = new IntersectionObserver(
      ([entry]) => {
        setIsVisible(entry.isIntersecting);
      },
      { rootMargin: '100px' }
    );
    
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  
  // 帧提取（仅在可见时）
  useEffect(() => {
    if (!isVisible || !isVideo || !clip.sourceUrl || frameExtractionRef.current) return;
    frameExtractionRef.current = true;
    
    extractVideoFrames(clip.sourceUrl, frameCount, setVideoFrames);
  }, [isVisible, isVideo, clip.sourceUrl, frameCount]);
  
  const totalClipHeight = INFO_HEIGHT + FRAME_HEIGHT + INFO_HEIGHT;
  const topOffset = TRACK_PADDING_TOP + (TRACK_HEIGHT - TRACK_PADDING_TOP * 2 - totalClipHeight) / 2;
  
  return (
    <div
      ref={clipRef}
      className={`
        absolute rounded-sm cursor-pointer flex flex-col overflow-hidden
        ${isSelected 
          ? 'ring-2 ring-cyan-400' 
          : 'ring-1 ring-white/10 hover:ring-white/30'
        }
      `}
      style={{ 
        left: actualX, 
        width: Math.max(actualWidth, 40),
        top: topOffset,
        height: totalClipHeight,
        contain: 'layout style paint',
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
      {/* 顶部信息 */}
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
      
      {/* 帧序列 */}
      <div 
        className="flex-1 flex overflow-hidden bg-[#1a1a28]"
        style={{ height: FRAME_HEIGHT }}
      >
        {isVisible ? (
          Array.from({ length: frameCount }).map((_, i) => (
            <div 
              key={i}
              className="flex-shrink-0"
              style={{ width: frameSize, height: FRAME_HEIGHT }}
            >
              {isVideo ? (
                videoFrames[i] ? (
                  <img
                    src={videoFrames[i]}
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
          ))
        ) : (
          // 占位
          <div className="w-full h-full bg-[#1a1a28]" />
        )}
      </div>
      
      {/* 底部音频信息 */}
      <div 
        className="flex-shrink-0 flex items-center px-1.5 bg-[#1e3a5f] rounded-b-sm"
        style={{ height: INFO_HEIGHT }}
      >
        {isVideo ? (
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
          <span className="text-[8px] text-white/40">静态图片</span>
        )}
      </div>
    </div>
  );
});

// ========== 虚拟化列表组件 ==========

const VirtualizedClipList = memo(function VirtualizedClipList({
  clips,
  pixelsPerSecond,
  scrollX,
  viewportWidth,
  selectedClipId,
  onClipSelect,
  onClipDoubleClick,
}: VirtualizedClipListProps) {
  // 计算可见片段
  const visibleClips = useMemo(() => {
    const buffer = 200; // 缓冲区
    const viewStart = scrollX - buffer;
    const viewEnd = scrollX + viewportWidth + buffer;
    
    return clips.map((clip, index) => {
      const x = (clip.startTime / MICROSECONDS_PER_SECOND) * pixelsPerSecond;
      const width = (clip.duration / MICROSECONDS_PER_SECOND) * pixelsPerSecond;
      const clipEnd = x + width;
      
      const isVisible = clipEnd >= viewStart && x <= viewEnd;
      
      return {
        clip,
        index,
        x: x - scrollX,
        width,
        isVisible,
      };
    }).filter(item => item.isVisible);
  }, [clips, pixelsPerSecond, scrollX, viewportWidth]);
  
  return (
    <>
      {visibleClips.map(({ clip, index, x, width }) => (
        <ClipItem
          key={clip.id}
          clip={clip}
          index={index}
          x={x}
          width={width}
          isSelected={clip.id === selectedClipId}
          isFirst={index === 0}
          onClick={() => onClipSelect(clip.id)}
          onDoubleClick={() => onClipDoubleClick(clip.id)}
        />
      ))}
    </>
  );
});

export default VirtualizedClipList;
