/**
 * usePlaybackEngine - 播放引擎 React Hook
 * 
 * 将 PlaybackEngine 封装为 React Hook，提供：
 * - 自动生命周期管理
 * - 状态同步到 React
 * - 简化的 API
 */

import { useRef, useState, useEffect, useCallback, useMemo } from 'react';
import { 
  PlaybackEngine, 
  createPlaybackEngine,
  PlaybackState,
  TimelineClip,
} from '../engine';

// ========== 类型定义 ==========

export interface UsePlaybackEngineOptions {
  clips: TimelineClip[];
  initialTime?: number;
  autoPreload?: boolean;
  onTimeUpdate?: (timeMs: number) => void;
  onClipChange?: (clip: TimelineClip | null) => void;
  onPlayStateChange?: (isPlaying: boolean) => void;
}

export interface UsePlaybackEngineReturn {
  // 状态
  isPlaying: boolean;
  currentTime: number;
  duration: number;
  playbackRate: number;
  volume: number;
  isMuted: boolean;
  currentClip: TimelineClip | null;
  isReady: boolean;
  
  // 控制方法
  play: () => Promise<void>;
  pause: () => void;
  stop: () => void;
  togglePlayPause: () => Promise<void>;
  seekToTime: (timeMs: number) => Promise<void>;
  seekToFrame: (frameNumber: number) => Promise<void>;
  stepForward: () => Promise<void>;
  stepBackward: () => Promise<void>;
  
  // 音量控制
  setVolume: (volume: number) => void;
  setMute: (muted: boolean) => void;
  toggleMute: () => void;
  
  // 速率控制
  setPlaybackRate: (rate: number) => void;
  
  // 引擎引用
  engine: PlaybackEngine | null;
}

// ========== Hook 实现 ==========

export function usePlaybackEngine(
  options: UsePlaybackEngineOptions
): UsePlaybackEngineReturn {
  const {
    clips,
    initialTime = 0,
    autoPreload = true,
    onTimeUpdate,
    onClipChange,
    onPlayStateChange,
  } = options;
  
  // ========== 引擎引用 ==========
  const engineRef = useRef<PlaybackEngine | null>(null);
  
  // ========== 状态 ==========
  const [state, setState] = useState<PlaybackState>({
    isPlaying: false,
    currentTime: initialTime,
    duration: 0,
    playbackRate: 1.0,
    volume: 1.0,
    isMuted: false,
    currentClip: null,
    bufferedPercent: 0,
  });
  const [isReady, setIsReady] = useState(false);
  
  // ========== 回调引用 ==========
  const onTimeUpdateRef = useRef(onTimeUpdate);
  const onClipChangeRef = useRef(onClipChange);
  const onPlayStateChangeRef = useRef(onPlayStateChange);
  
  useEffect(() => {
    onTimeUpdateRef.current = onTimeUpdate;
    onClipChangeRef.current = onClipChange;
    onPlayStateChangeRef.current = onPlayStateChange;
  }, [onTimeUpdate, onClipChange, onPlayStateChange]);
  
  // ========== 初始化引擎 ==========
  useEffect(() => {
    const engine = createPlaybackEngine();
    engineRef.current = engine;
    
    // 注册状态变化回调
    const unsubscribeState = engine.onStateChange((newState) => {
      setState(newState);
      
      // 触发播放状态回调
      if (onPlayStateChangeRef.current) {
        onPlayStateChangeRef.current(newState.isPlaying);
      }
    });
    
    // 注册时间更新回调
    const unsubscribeTime = engine.onTimeUpdate((timeMs) => {
      if (onTimeUpdateRef.current) {
        onTimeUpdateRef.current(timeMs);
      }
    });
    
    // 注册片段切换回调
    const unsubscribeClip = engine.onClipChangeEvent((clip) => {
      if (onClipChangeRef.current) {
        onClipChangeRef.current(clip);
      }
    });
    
    setIsReady(true);
    
    return () => {
      unsubscribeState();
      unsubscribeTime();
      unsubscribeClip();
      engine.destroy();
      engineRef.current = null;
    };
  }, []);
  
  // ========== 加载片段 ==========
  useEffect(() => {
    const engine = engineRef.current;
    if (!engine || clips.length === 0) return;
    
    engine.loadClips(clips);
    
    // 自动预加载
    if (autoPreload) {
      const videoClips = clips.filter(c => c.assetType === 'video').slice(0, 3);
      engine.preloadClips(videoClips);
    }
  }, [clips, autoPreload]);
  
  // ========== 控制方法 ==========
  
  const play = useCallback(async () => {
    await engineRef.current?.play();
  }, []);
  
  const pause = useCallback(() => {
    engineRef.current?.pause();
  }, []);
  
  const stop = useCallback(() => {
    engineRef.current?.stop();
  }, []);
  
  const togglePlayPause = useCallback(async () => {
    await engineRef.current?.togglePlayPause();
  }, []);
  
  const seekToTime = useCallback(async (timeMs: number) => {
    await engineRef.current?.seekToTime(timeMs);
  }, []);
  
  const seekToFrame = useCallback(async (frameNumber: number) => {
    await engineRef.current?.seekToFrame(frameNumber);
  }, []);
  
  const stepForward = useCallback(async () => {
    await engineRef.current?.stepForward();
  }, []);
  
  const stepBackward = useCallback(async () => {
    await engineRef.current?.stepBackward();
  }, []);
  
  const setVolume = useCallback((volume: number) => {
    engineRef.current?.setVolume(volume);
  }, []);
  
  const setMute = useCallback((muted: boolean) => {
    engineRef.current?.setMute(muted);
  }, []);
  
  const toggleMute = useCallback(() => {
    engineRef.current?.toggleMute();
  }, []);
  
  const setPlaybackRate = useCallback((rate: number) => {
    engineRef.current?.setPlaybackRate(rate);
  }, []);
  
  // ========== 返回值 ==========
  return useMemo(() => ({
    // 状态
    isPlaying: state.isPlaying,
    currentTime: state.currentTime,
    duration: state.duration,
    playbackRate: state.playbackRate,
    volume: state.volume,
    isMuted: state.isMuted,
    currentClip: state.currentClip,
    isReady,
    
    // 控制方法
    play,
    pause,
    stop,
    togglePlayPause,
    seekToTime,
    seekToFrame,
    stepForward,
    stepBackward,
    
    // 音量控制
    setVolume,
    setMute,
    toggleMute,
    
    // 速率控制
    setPlaybackRate,
    
    // 引擎引用
    engine: engineRef.current,
  }), [
    state,
    isReady,
    play,
    pause,
    stop,
    togglePlayPause,
    seekToTime,
    seekToFrame,
    stepForward,
    stepBackward,
    setVolume,
    setMute,
    toggleMute,
    setPlaybackRate,
  ]);
}

export default usePlaybackEngine;
