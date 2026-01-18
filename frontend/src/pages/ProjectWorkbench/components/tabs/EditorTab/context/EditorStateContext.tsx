/**
 * EditorStateContext - 编辑器统一状态管理
 * 
 * 核心原则：Single Source of Truth（单一真相来源）
 * 
 * 职责：
 * - 管理播放时间状态（唯一时间源）
 * - 管理播放控制状态
 * - 自动计算当前片段（派生状态）
 * - 提供统一的操作接口
 */

import React, {
  createContext,
  useContext,
  useState,
  useCallback,
  useEffect,
  useRef,
  useMemo,
  ReactNode,
} from 'react';
import type { TimelineClip } from '../context/JianyingDraftContext';

// ============================================================================
//                              常量
// ============================================================================

const MICROSECONDS_PER_MS = 1000;
const DEFAULT_FRAME_RATE = 30;
const FRAME_DURATION_MS = 1000 / DEFAULT_FRAME_RATE;

// ============================================================================
//                              类型定义
// ============================================================================

export interface EditorState {
  // === 核心时间状态（唯一时间源）===
  currentTimeMs: number;
  
  // === 播放控制状态 ===
  isPlaying: boolean;
  playbackRate: number;
  volume: number;
  isMuted: boolean;
  
  // === 派生状态（自动计算）===
  currentClip: TimelineClip | null;
  currentClipIndex: number;
  
  // === 时长信息 ===
  totalDurationMs: number;
  
  // === 加载状态 ===
  isEditorReady: boolean;
  resourceLoadProgress: number;
}

export interface EditorActions {
  // === 时间控制 ===
  seek: (timeMs: number) => void;
  seekToClip: (clipId: string) => void;
  seekToFrame: (frame: number) => void;
  
  // === 播放控制 ===
  play: () => void;
  pause: () => void;
  stop: () => void;
  togglePlayPause: () => void;
  
  // === 帧级控制 ===
  stepForward: () => void;
  stepBackward: () => void;
  
  // === 音量控制 ===
  setVolume: (volume: number) => void;
  setMuted: (muted: boolean) => void;
  toggleMute: () => void;
  
  // === 速率控制 ===
  setPlaybackRate: (rate: number) => void;
  
  // === 加载状态 ===
  setEditorReady: (ready: boolean) => void;
  setResourceLoadProgress: (progress: number) => void;
}

interface EditorStateContextValue extends EditorState, EditorActions {
  clips: TimelineClip[];
}

// ============================================================================
//                              Context
// ============================================================================

const EditorStateContext = createContext<EditorStateContextValue | null>(null);

// ============================================================================
//                              Provider
// ============================================================================

interface EditorStateProviderProps {
  children: ReactNode;
  clips: TimelineClip[];
  initialTimeMs?: number;
}

export function EditorStateProvider({
  children,
  clips,
  initialTimeMs = 0,
}: EditorStateProviderProps) {
  // ========== 核心状态 ==========
  const [currentTimeMs, setCurrentTimeMs] = useState(initialTimeMs);
  const [isPlaying, setIsPlaying] = useState(false);
  const [playbackRate, setPlaybackRateState] = useState(1.0);
  const [volume, setVolumeState] = useState(1.0);
  const [isMuted, setIsMuted] = useState(false);
  const [isEditorReady, setIsEditorReady] = useState(false);
  const [resourceLoadProgress, setResourceLoadProgress] = useState(0);
  
  // ========== Refs（避免闭包问题）==========
  const currentTimeMsRef = useRef(currentTimeMs);
  const isPlayingRef = useRef(isPlaying);
  const playbackRateRef = useRef(playbackRate);
  const clipsRef = useRef(clips);
  
  useEffect(() => { currentTimeMsRef.current = currentTimeMs; }, [currentTimeMs]);
  useEffect(() => { isPlayingRef.current = isPlaying; }, [isPlaying]);
  useEffect(() => { playbackRateRef.current = playbackRate; }, [playbackRate]);
  useEffect(() => { clipsRef.current = clips; }, [clips]);
  
  // ========== 计算总时长 ==========
  const totalDurationMs = useMemo(() => {
    if (clips.length === 0) return 30000; // 默认30秒
    const lastClip = clips[clips.length - 1];
    const endMicros = lastClip.startTime + lastClip.duration;
    return Math.max(endMicros / MICROSECONDS_PER_MS, 30000);
  }, [clips]);
  
  // ========== 派生状态：当前片段（自动计算）==========
  const { currentClip, currentClipIndex } = useMemo(() => {
    const timeMicros = currentTimeMs * MICROSECONDS_PER_MS;
    
    for (let i = 0; i < clips.length; i++) {
      const clip = clips[i];
      const clipEnd = clip.startTime + clip.duration;
      
      if (timeMicros >= clip.startTime && timeMicros < clipEnd) {
        return { currentClip: clip, currentClipIndex: i };
      }
    }
    
    // 时间超出范围时返回最后一个片段
    if (clips.length > 0 && timeMicros >= clips[clips.length - 1].startTime) {
      return { currentClip: clips[clips.length - 1], currentClipIndex: clips.length - 1 };
    }
    
    return { currentClip: null, currentClipIndex: -1 };
  }, [clips, currentTimeMs]);
  
  // ========== 播放循环（已禁用：改为由视频 timeupdate 驱动）==========
  // 原来的 requestAnimationFrame 循环会和视频 timeupdate 冲突，导致时间混乱
  // 现在播放时由 UnifiedPlayer 的 video.timeupdate 事件调用 seek() 来更新时间
  // 这样时间始终由视频元素驱动，保持同步
  //
  // 但为了支持纯图片轨道（没有视频元素驱动时间），保留一个备用循环
  // 仅当当前片段是图片时才启用
  useEffect(() => {
    if (!isPlaying) return;
    
    // 检查当前片段类型 - 如果是视频，由视频驱动，不启动循环
    const timeMicros = currentTimeMsRef.current * MICROSECONDS_PER_MS;
    let currentIsVideo = false;
    for (const clip of clipsRef.current) {
      const clipEnd = clip.startTime + clip.duration;
      if (timeMicros >= clip.startTime && timeMicros < clipEnd) {
        currentIsVideo = clip.assetType === 'video';
        break;
      }
    }
    
    // 如果当前是视频片段，不启动循环（由视频驱动）
    if (currentIsVideo) {
      console.log('[EditorState] 当前是视频片段，时间由视频驱动');
      return;
    }
    
    // 图片片段：启动时间循环
    console.log('[EditorState] 当前是图片片段，启动时间循环');
    let animationFrameId: number;
    let lastTimestamp: number | null = null;
    
    const tick = (timestamp: number) => {
      if (lastTimestamp === null) {
        lastTimestamp = timestamp;
      }
      
      const deltaMs = (timestamp - lastTimestamp) * playbackRateRef.current;
      lastTimestamp = timestamp;
      
      setCurrentTimeMs(prev => {
        const next = prev + deltaMs;
        
        // 到达末尾自动暂停
        if (next >= totalDurationMs) {
          setIsPlaying(false);
          return totalDurationMs;
        }
        
        return next;
      });
      
      animationFrameId = requestAnimationFrame(tick);
    };
    
    animationFrameId = requestAnimationFrame(tick);
    
    return () => {
      if (animationFrameId) {
        cancelAnimationFrame(animationFrameId);
      }
    };
  }, [isPlaying, totalDurationMs]);
  
  // ========== 时间控制 ==========
  const seek = useCallback((timeMs: number) => {
    const clampedTime = Math.max(0, Math.min(timeMs, totalDurationMs));
    setCurrentTimeMs(clampedTime);
  }, [totalDurationMs]);
  
  const seekToClip = useCallback((clipId: string) => {
    const clip = clipsRef.current.find(c => c.id === clipId);
    if (clip) {
      const timeMs = clip.startTime / MICROSECONDS_PER_MS;
      setCurrentTimeMs(timeMs);
    }
  }, []);
  
  const seekToFrame = useCallback((frame: number) => {
    const timeMs = frame * FRAME_DURATION_MS;
    seek(timeMs);
  }, [seek]);
  
  // ========== 播放控制 ==========
  const play = useCallback(() => {
    // 如果在末尾，从头开始播放
    if (currentTimeMsRef.current >= totalDurationMs - 100) {
      setCurrentTimeMs(0);
    }
    setIsPlaying(true);
  }, [totalDurationMs]);
  
  const pause = useCallback(() => {
    setIsPlaying(false);
  }, []);
  
  const stop = useCallback(() => {
    setIsPlaying(false);
    setCurrentTimeMs(0);
  }, []);
  
  const togglePlayPause = useCallback(() => {
    if (isPlayingRef.current) {
      pause();
    } else {
      play();
    }
  }, [play, pause]);
  
  // ========== 帧级控制 ==========
  const stepForward = useCallback(() => {
    setCurrentTimeMs(prev => {
      const next = prev + FRAME_DURATION_MS;
      return Math.min(next, totalDurationMs);
    });
  }, [totalDurationMs]);
  
  const stepBackward = useCallback(() => {
    setCurrentTimeMs(prev => {
      const next = prev - FRAME_DURATION_MS;
      return Math.max(0, next);
    });
  }, []);
  
  // ========== 音量控制 ==========
  const setVolume = useCallback((vol: number) => {
    setVolumeState(Math.max(0, Math.min(1, vol)));
  }, []);
  
  const setMuted = useCallback((muted: boolean) => {
    setIsMuted(muted);
  }, []);
  
  const toggleMute = useCallback(() => {
    setIsMuted(prev => !prev);
  }, []);
  
  // ========== 速率控制 ==========
  const setPlaybackRate = useCallback((rate: number) => {
    setPlaybackRateState(Math.max(0.25, Math.min(4, rate)));
  }, []);
  
  // ========== 加载状态控制 ==========
  const setEditorReadyCallback = useCallback((ready: boolean) => {
    setIsEditorReady(ready);
  }, []);
  
  const setResourceLoadProgressCallback = useCallback((progress: number) => {
    setResourceLoadProgress(progress);
  }, []);
  
  // ========== Context 值 ==========
  const value: EditorStateContextValue = useMemo(() => ({
    // 状态
    currentTimeMs,
    isPlaying,
    playbackRate,
    volume,
    isMuted,
    currentClip,
    currentClipIndex,
    totalDurationMs,
    isEditorReady,
    resourceLoadProgress,
    clips,
    
    // 方法
    seek,
    seekToClip,
    seekToFrame,
    play,
    pause,
    stop,
    togglePlayPause,
    stepForward,
    stepBackward,
    setVolume,
    setMuted,
    toggleMute,
    setPlaybackRate,
    setEditorReady: setEditorReadyCallback,
    setResourceLoadProgress: setResourceLoadProgressCallback,
  }), [
    currentTimeMs,
    isPlaying,
    playbackRate,
    volume,
    isMuted,
    currentClip,
    currentClipIndex,
    totalDurationMs,
    isEditorReady,
    resourceLoadProgress,
    clips,
    seek,
    seekToClip,
    seekToFrame,
    play,
    pause,
    stop,
    togglePlayPause,
    stepForward,
    stepBackward,
    setVolume,
    setMuted,
    toggleMute,
    setPlaybackRate,
    setEditorReadyCallback,
    setResourceLoadProgressCallback,
  ]);
  
  return (
    <EditorStateContext.Provider value={value}>
      {children}
    </EditorStateContext.Provider>
  );
}

// ============================================================================
//                              Hook
// ============================================================================

export function useEditorPlayback(): EditorStateContextValue {
  const context = useContext(EditorStateContext);
  
  if (!context) {
    throw new Error('useEditorPlayback must be used within EditorStateProvider');
  }
  
  return context;
}

// 便捷 hooks
export function useCurrentTime() {
  const { currentTimeMs, seek } = useEditorPlayback();
  return { currentTimeMs, seek };
}

export function usePlaybackControl() {
  const { isPlaying, play, pause, togglePlayPause, stop } = useEditorPlayback();
  return { isPlaying, play, pause, togglePlayPause, stop };
}

export function useCurrentClip() {
  const { currentClip, currentClipIndex, clips } = useEditorPlayback();
  return { currentClip, currentClipIndex, clips };
}

export default EditorStateContext;
