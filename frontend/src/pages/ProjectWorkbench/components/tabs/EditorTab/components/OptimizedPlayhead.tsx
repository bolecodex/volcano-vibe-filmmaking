/**
 * OptimizedPlayhead - 高性能播放头组件
 * 
 * 优化策略：
 * 1. 使用 CSS transform 而非 left 定位，触发 GPU 加速
 * 2. 独立渲染层，避免触发父组件重绘
 * 3. 使用 will-change 提示浏览器预优化
 * 4. 直接操作 DOM 减少 React 渲染开销
 */

import React, { useRef, useEffect, useCallback, useState, memo } from 'react';

// ========== 常量 ==========

const MICROSECONDS_PER_SECOND = 1_000_000;

// ========== 类型定义 ==========

interface OptimizedPlayheadProps {
  currentTime: number;          // 微秒
  totalDuration: number;        // 微秒
  pixelsPerSecond: number;
  scrollX: number;
  containerRef: React.RefObject<HTMLDivElement>;
  isPlaying: boolean;
  
  // 回调
  onSeek: (timeMicros: number) => void;
  onDragStart?: () => void;
  onDragEnd?: () => void;
}

// ========== 工具函数 ==========

function timeToPixels(timeMicros: number, pixelsPerSecond: number, scrollX: number): number {
  return (timeMicros / MICROSECONDS_PER_SECOND) * pixelsPerSecond - scrollX;
}

function pixelsToTime(pixels: number, pixelsPerSecond: number, scrollX: number): number {
  return ((pixels + scrollX) / pixelsPerSecond) * MICROSECONDS_PER_SECOND;
}

// ========== 组件实现 ==========

const OptimizedPlayhead = memo(function OptimizedPlayhead({
  currentTime,
  totalDuration,
  pixelsPerSecond,
  scrollX,
  containerRef,
  isPlaying,
  onSeek,
  onDragStart,
  onDragEnd,
}: OptimizedPlayheadProps) {
  // ========== Refs ==========
  const playheadRef = useRef<HTMLDivElement>(null);
  const isDraggingRef = useRef(false);
  const rafIdRef = useRef<number>(0);
  
  // ========== 状态 ==========
  const [isDragging, setIsDragging] = useState(false);
  
  // ========== 直接更新 DOM（跳过 React 渲染） ==========
  const updatePosition = useCallback((timeMicros: number) => {
    if (!playheadRef.current) return;
    
    const x = timeToPixels(timeMicros, pixelsPerSecond, scrollX);
    playheadRef.current.style.transform = `translateX(${x}px)`;
  }, [pixelsPerSecond, scrollX]);
  
  // ========== 同步时间到位置 ==========
  useEffect(() => {
    // 使用 RAF 批量更新，避免频繁重绘
    if (rafIdRef.current) {
      cancelAnimationFrame(rafIdRef.current);
    }
    
    rafIdRef.current = requestAnimationFrame(() => {
      updatePosition(currentTime);
    });
    
    return () => {
      if (rafIdRef.current) {
        cancelAnimationFrame(rafIdRef.current);
      }
    };
  }, [currentTime, updatePosition]);
  
  // ========== 拖拽处理 ==========
  const handleMouseDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    
    isDraggingRef.current = true;
    setIsDragging(true);
    onDragStart?.();
  }, [onDragStart]);
  
  useEffect(() => {
    if (!isDragging) return;
    
    const handleMouseMove = (e: MouseEvent) => {
      if (!isDraggingRef.current || !containerRef.current) return;
      
      const rect = containerRef.current.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const timeMicros = pixelsToTime(x, pixelsPerSecond, scrollX);
      const clampedTime = Math.max(0, Math.min(timeMicros, totalDuration));
      
      // 立即更新 DOM 位置（无需等待 React）
      updatePosition(clampedTime);
      
      // 通知父组件
      onSeek(clampedTime);
    };
    
    const handleMouseUp = () => {
      isDraggingRef.current = false;
      setIsDragging(false);
      onDragEnd?.();
    };
    
    // 使用 passive: false 确保可以 preventDefault
    window.addEventListener('mousemove', handleMouseMove, { passive: true });
    window.addEventListener('mouseup', handleMouseUp);
    
    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
    };
  }, [isDragging, containerRef, pixelsPerSecond, scrollX, totalDuration, onSeek, updatePosition, onDragEnd]);
  
  // ========== 边界检查 ==========
  const x = timeToPixels(currentTime, pixelsPerSecond, scrollX);
  const isVisible = x > -20 && x < 5000;
  
  if (!isVisible) return null;
  
  // ========== 渲染 ==========
  return (
    <div
      ref={playheadRef}
      className="absolute top-0 bottom-0 pointer-events-none z-30"
      style={{
        left: 0,
        transform: `translateX(${x}px)`,
        willChange: 'transform',
      }}
    >
      {/* 播放头手柄 */}
      <div
        className={`
          relative w-4 h-4 -ml-2 cursor-ew-resize pointer-events-auto
          transition-transform duration-75
          ${isDragging ? 'scale-110' : 'hover:scale-105'}
        `}
        style={{ marginTop: 2 }}
        onMouseDown={handleMouseDown}
      >
        {/* 三角形指示器 */}
        <div
          className={`
            absolute inset-0
            ${isDragging ? 'opacity-100' : 'opacity-90'}
          `}
          style={{
            background: isDragging ? '#67e8f9' : '#22d3ee',
            clipPath: 'polygon(50% 100%, 0 0, 100% 0)',
          }}
        />
      </div>
      
      {/* 垂直线 */}
      <div
        className={`
          absolute w-px left-1/2 -translate-x-1/2 cursor-ew-resize pointer-events-auto
          ${isDragging ? 'bg-cyan-300' : 'bg-cyan-400/80'}
        `}
        style={{
          top: 16,
          bottom: 0,
        }}
        onMouseDown={handleMouseDown}
      />
      
      {/* 播放时的发光效果 */}
      {isPlaying && (
        <div
          className="absolute w-3 left-1/2 -translate-x-1/2 pointer-events-none"
          style={{
            top: 16,
            bottom: 0,
            background: 'linear-gradient(to right, transparent, rgba(34, 211, 238, 0.1), transparent)',
          }}
        />
      )}
    </div>
  );
});

export default OptimizedPlayhead;
