/**
 * useTimelineSync - 时间轴同步 Hook
 * 
 * 实现播放引擎与时间轴的精确同步：
 * - 播放时由引擎驱动时间更新
 * - 暂停时允许用户操作
 * - 优化的渲染更新策略
 */

import { useState, useEffect, useCallback, useRef, useMemo } from 'react';
import { PlaybackEngine, PlaybackState, TimelineClip } from '../engine';

// ========== 常量 ==========

const MICROSECONDS_PER_MS = 1000;
const UPDATE_THROTTLE_MS = 16; // ~60fps

// ========== 类型定义 ==========

export interface TimelineSyncState {
  // 时间状态
  currentTime: number;        // 微秒
  duration: number;           // 微秒
  isPlaying: boolean;
  
  // 视图状态
  zoom: number;
  scrollX: number;
  
  // 选择状态
  selectedClipId: string | null;
  
  // 播放头拖拽
  isPlayheadDragging: boolean;
}

export interface TimelineSyncActions {
  // 时间控制
  seek: (timeMicros: number) => void;
  play: () => void;
  pause: () => void;
  
  // 视图控制
  setZoom: (zoom: number) => void;
  setScrollX: (scrollX: number) => void;
  zoomIn: () => void;
  zoomOut: () => void;
  
  // 选择控制
  selectClip: (clipId: string | null) => void;
  
  // 播放头控制
  startPlayheadDrag: () => void;
  endPlayheadDrag: () => void;
  updatePlayheadPosition: (timeMicros: number) => void;
}

export interface UseTimelineSyncOptions {
  engine?: PlaybackEngine | null;
  clips: TimelineClip[];
  initialTime?: number;
  onTimeUpdate?: (timeMicros: number) => void;
  onClipSelect?: (clipId: string | null) => void;
}

export interface UseTimelineSyncReturn {
  state: TimelineSyncState;
  actions: TimelineSyncActions;
}

// ========== Hook 实现 ==========

export function useTimelineSync(
  options: UseTimelineSyncOptions
): UseTimelineSyncReturn {
  const {
    engine,
    clips,
    initialTime = 0,
    onTimeUpdate,
    onClipSelect,
  } = options;
  
  // ========== 状态 ==========
  const [state, setState] = useState<TimelineSyncState>({
    currentTime: initialTime,
    duration: 0,
    isPlaying: false,
    zoom: 1,
    scrollX: 0,
    selectedClipId: null,
    isPlayheadDragging: false,
  });
  
  // ========== Refs ==========
  const lastUpdateRef = useRef<number>(0);
  const onTimeUpdateRef = useRef(onTimeUpdate);
  const onClipSelectRef = useRef(onClipSelect);
  
  useEffect(() => {
    onTimeUpdateRef.current = onTimeUpdate;
    onClipSelectRef.current = onClipSelect;
  }, [onTimeUpdate, onClipSelect]);
  
  // ========== 计算总时长 ==========
  useEffect(() => {
    if (clips.length === 0) {
      setState(prev => ({ ...prev, duration: 0 }));
      return;
    }
    
    const lastClip = clips[clips.length - 1];
    const duration = lastClip.startTime + lastClip.duration;
    setState(prev => ({ ...prev, duration }));
  }, [clips]);
  
  // ========== 引擎同步 ==========
  useEffect(() => {
    if (!engine) return;
    
    const unsubscribe = engine.onTimeUpdate((timeMs) => {
      const now = performance.now();
      
      // 节流更新
      if (now - lastUpdateRef.current < UPDATE_THROTTLE_MS) {
        return;
      }
      lastUpdateRef.current = now;
      
      const timeMicros = timeMs * MICROSECONDS_PER_MS;
      
      setState(prev => {
        if (prev.isPlayheadDragging) return prev;
        return { ...prev, currentTime: timeMicros };
      });
      
      onTimeUpdateRef.current?.(timeMicros);
    });
    
    const unsubscribeState = engine.onStateChange((playbackState) => {
      setState(prev => ({
        ...prev,
        isPlaying: playbackState.isPlaying,
      }));
    });
    
    return () => {
      unsubscribe();
      unsubscribeState();
    };
  }, [engine]);
  
  // ========== Actions ==========
  
  const seek = useCallback((timeMicros: number) => {
    const timeMs = timeMicros / MICROSECONDS_PER_MS;
    
    if (engine) {
      engine.seekToTime(timeMs);
    }
    
    setState(prev => ({ ...prev, currentTime: timeMicros }));
    onTimeUpdateRef.current?.(timeMicros);
  }, [engine]);
  
  const play = useCallback(() => {
    engine?.play();
    setState(prev => ({ ...prev, isPlaying: true }));
  }, [engine]);
  
  const pause = useCallback(() => {
    engine?.pause();
    setState(prev => ({ ...prev, isPlaying: false }));
  }, [engine]);
  
  const setZoom = useCallback((zoom: number) => {
    setState(prev => ({ ...prev, zoom: Math.max(0.1, Math.min(10, zoom)) }));
  }, []);
  
  const setScrollX = useCallback((scrollX: number) => {
    setState(prev => ({ ...prev, scrollX: Math.max(0, scrollX) }));
  }, []);
  
  const zoomIn = useCallback(() => {
    setState(prev => ({
      ...prev,
      zoom: Math.min(10, prev.zoom * 1.2),
    }));
  }, []);
  
  const zoomOut = useCallback(() => {
    setState(prev => ({
      ...prev,
      zoom: Math.max(0.1, prev.zoom / 1.2),
    }));
  }, []);
  
  const selectClip = useCallback((clipId: string | null) => {
    setState(prev => ({ ...prev, selectedClipId: clipId }));
    onClipSelectRef.current?.(clipId);
  }, []);
  
  const startPlayheadDrag = useCallback(() => {
    setState(prev => ({ ...prev, isPlayheadDragging: true }));
    engine?.pause();
  }, [engine]);
  
  const endPlayheadDrag = useCallback(() => {
    setState(prev => ({ ...prev, isPlayheadDragging: false }));
  }, []);
  
  const updatePlayheadPosition = useCallback((timeMicros: number) => {
    const clampedTime = Math.max(0, Math.min(timeMicros, state.duration));
    setState(prev => ({ ...prev, currentTime: clampedTime }));
    
    const timeMs = clampedTime / MICROSECONDS_PER_MS;
    engine?.seekToTime(timeMs);
    onTimeUpdateRef.current?.(clampedTime);
  }, [engine, state.duration]);
  
  // ========== 返回值 ==========
  const actions = useMemo<TimelineSyncActions>(() => ({
    seek,
    play,
    pause,
    setZoom,
    setScrollX,
    zoomIn,
    zoomOut,
    selectClip,
    startPlayheadDrag,
    endPlayheadDrag,
    updatePlayheadPosition,
  }), [
    seek, play, pause, setZoom, setScrollX, zoomIn, zoomOut,
    selectClip, startPlayheadDrag, endPlayheadDrag, updatePlayheadPosition,
  ]);
  
  return { state, actions };
}

export default useTimelineSync;
