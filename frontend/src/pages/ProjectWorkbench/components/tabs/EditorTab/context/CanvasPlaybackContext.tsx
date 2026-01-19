/**
 * CanvasPlaybackContext - Canvas 播放 React Context (专业级 v2)
 * 
 * 设计原则：
 * 1. Engine 实例保存在 ref，不触发 React 重渲染
 * 2. 状态通过回调更新 useState，触发 UI 更新
 * 3. 方法使用 useCallback 包装，保持稳定引用
 * 4. 立即可用，无阻塞加载
 */

import React, {
  createContext,
  useContext,
  useState,
  useEffect,
  useRef,
  useCallback,
  useMemo,
  ReactNode,
} from 'react';

import {
  CanvasPlaybackEngine,
  createCanvasPlaybackEngine,
  CanvasPlaybackState,
  DisplayMode,
} from '../engine/CanvasPlaybackEngine';
import type { TimelineClip } from '../engine/TimelineController';
import type { AssetLevel } from '../engine/AssetManager';

// ========== 常量 ==========
const FRAME_RATE = 30;
const FRAME_DURATION_MS = 1000 / FRAME_RATE;

// ========== 类型定义 ==========

export interface CanvasPlaybackContextValue {
  // ========== 状态（只读）==========
  isPlaying: boolean;
  currentTimeMs: number;
  totalDurationMs: number;
  
  // 播放位置相关
  currentClip: TimelineClip | null;
  currentClipIndex: number;
  
  // 显示相关（用于 UI 渲染）
  displayClip: TimelineClip | null;
  displayClipIndex: number;
  displayMode: DisplayMode;
  
  volume: number;
  isMuted: boolean;
  playbackRate: number;
  isBuffering: boolean;
  error: string | null;
  clips: TimelineClip[];
  
  // 资源加载状态
  loadedThumbnails: number;
  loadedProxies: number;
  totalClips: number;
  currentResourceLevel: AssetLevel;
  
  // 计算属性
  isReady: boolean;  // 有任何资源可显示
  
  // ========== 方法（命令式）==========
  play: () => void;
  pause: () => void;
  stop: () => void;
  togglePlayPause: () => void;
  seek: (timeMs: number) => void;
  seekToClip: (clipId: string) => void;
  seekToFrame: (frame: number) => void;
  stepForward: () => void;
  stepBackward: () => void;
  setVolume: (volume: number) => void;
  setMuted: (muted: boolean) => void;
  toggleMute: () => void;
  setPlaybackRate: (rate: number) => void;
  
  // ========== Canvas ==========
  canvasRef: React.RefObject<HTMLCanvasElement>;
  setCanvasElement: (canvas: HTMLCanvasElement | null) => void;
  resizeCanvas: (width: number, height: number) => void;
}

// ========== 初始状态 ==========

const initialState: CanvasPlaybackState = {
  isPlaying: false,
  currentTimeMs: 0,
  totalDurationMs: 0,
  currentClip: null,
  currentClipIndex: -1,
  displayClip: null,
  displayClipIndex: -1,
  displayMode: 'exact',
  displayOffsetInClip: 0,
  volume: 1.0,
  isMuted: false,
  playbackRate: 1.0,
  isBuffering: false,
  error: null,
  loadedThumbnails: 0,
  loadedProxies: 0,
  totalClips: 0,
  currentResourceLevel: 'none',
};

// ========== Context ==========

const CanvasPlaybackContext = createContext<CanvasPlaybackContextValue | null>(null);

// ========== Provider Props ==========

interface CanvasPlaybackProviderProps {
  children: ReactNode;
  clips: TimelineClip[];
  initialTimeMs?: number;
}

// ========== Provider ==========

export function CanvasPlaybackProvider({
  children,
  clips,
  initialTimeMs = 0,
}: CanvasPlaybackProviderProps) {
  // ========== Refs ==========
  const engineRef = useRef<CanvasPlaybackEngine | null>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const clipsRef = useRef<TimelineClip[]>(clips);
  const mountedRef = useRef(true);
  
  // ========== 状态 ==========
  const [state, setState] = useState<CanvasPlaybackState>({
    ...initialState,
    currentTimeMs: initialTimeMs,
  });
  
  // 同步 clipsRef
  useEffect(() => {
    clipsRef.current = clips;
  }, [clips]);
  
  // 组件卸载标记
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);
  
  // ========== 初始化 Engine ==========
  useEffect(() => {
    // 创建 Engine
    const engine = createCanvasPlaybackEngine({
      clips: clipsRef.current,
      initialTimeMs,
    });
    
    engineRef.current = engine;
    
    // 订阅状态变化
    const unsubscribe = engine.onStateChange((newState) => {
      if (mountedRef.current) {
        setState(newState);
      }
    });
    
    console.log('[CanvasPlaybackContext] Engine 初始化');
    
    return () => {
      unsubscribe();
      engine.destroy();
      engineRef.current = null;
      console.log('[CanvasPlaybackContext] Engine 销毁');
    };
  }, []); // 只在挂载时初始化
  
  // ========== 更新 Clips ==========
  useEffect(() => {
    if (!engineRef.current) return;
    engineRef.current.updateClips(clips);
  }, [clips]);
  
  // ========== Canvas 设置 ==========
  const setCanvasElement = useCallback((canvas: HTMLCanvasElement | null) => {
    if (!canvas || !engineRef.current) return;
    engineRef.current.setCanvas(canvas);
  }, []);
  
  const resizeCanvas = useCallback((width: number, height: number) => {
    engineRef.current?.resizeCanvas(width, height);
  }, []);
  
  // ========== 播放控制方法 ==========
  
  const play = useCallback(() => {
    engineRef.current?.play();
  }, []);
  
  const pause = useCallback(() => {
    engineRef.current?.pause();
  }, []);
  
  const stop = useCallback(() => {
    engineRef.current?.stop();
  }, []);
  
  const togglePlayPause = useCallback(() => {
    engineRef.current?.togglePlayPause();
  }, []);
  
  // ========== Seek 方法 ==========
  
  const seek = useCallback((timeMs: number) => {
    engineRef.current?.seek(timeMs);
  }, []);
  
  const seekToClip = useCallback((clipId: string) => {
    engineRef.current?.seekToClip(clipId);
  }, []);
  
  const seekToFrame = useCallback((frame: number) => {
    const timeMs = frame * FRAME_DURATION_MS;
    engineRef.current?.seek(timeMs);
  }, []);
  
  const stepForward = useCallback(() => {
    engineRef.current?.stepForward();
  }, []);
  
  const stepBackward = useCallback(() => {
    engineRef.current?.stepBackward();
  }, []);
  
  // ========== 音量方法 ==========
  
  const setVolume = useCallback((volume: number) => {
    engineRef.current?.setVolume(volume);
  }, []);
  
  const setMuted = useCallback((muted: boolean) => {
    engineRef.current?.setMuted(muted);
  }, []);
  
  const toggleMute = useCallback(() => {
    engineRef.current?.toggleMute();
  }, []);
  
  // ========== 播放速率 ==========
  
  const setPlaybackRate = useCallback((rate: number) => {
    engineRef.current?.setPlaybackRate(rate);
  }, []);
  
  // ========== 计算 isReady ==========
  // 有任何资源可显示就认为就绪
  const isReady = state.currentResourceLevel !== 'none' || state.loadedThumbnails > 0;
  
  // ========== Context 值 ==========
  
  const value = useMemo<CanvasPlaybackContextValue>(() => ({
    // 状态
    isPlaying: state.isPlaying,
    currentTimeMs: state.currentTimeMs,
    totalDurationMs: state.totalDurationMs,
    
    // 播放位置相关
    currentClip: state.currentClip,
    currentClipIndex: state.currentClipIndex,
    
    // 显示相关
    displayClip: state.displayClip,
    displayClipIndex: state.displayClipIndex,
    displayMode: state.displayMode,
    
    volume: state.volume,
    isMuted: state.isMuted,
    playbackRate: state.playbackRate,
    isBuffering: state.isBuffering,
    error: state.error,
    clips,
    
    // 资源加载状态
    loadedThumbnails: state.loadedThumbnails,
    loadedProxies: state.loadedProxies,
    totalClips: state.totalClips,
    currentResourceLevel: state.currentResourceLevel,
    isReady,
    
    // 方法
    play,
    pause,
    stop,
    togglePlayPause,
    seek,
    seekToClip,
    seekToFrame,
    stepForward,
    stepBackward,
    setVolume,
    setMuted,
    toggleMute,
    setPlaybackRate,
    
    // Canvas
    canvasRef,
    setCanvasElement,
    resizeCanvas,
  }), [
    state.isPlaying,
    state.currentTimeMs,
    state.totalDurationMs,
    state.currentClip,
    state.currentClipIndex,
    state.displayClip,
    state.displayClipIndex,
    state.displayMode,
    state.volume,
    state.isMuted,
    state.playbackRate,
    state.isBuffering,
    state.error,
    state.loadedThumbnails,
    state.loadedProxies,
    state.totalClips,
    state.currentResourceLevel,
    isReady,
    clips,
    play,
    pause,
    stop,
    togglePlayPause,
    seek,
    seekToClip,
    seekToFrame,
    stepForward,
    stepBackward,
    setVolume,
    setMuted,
    toggleMute,
    setPlaybackRate,
    setCanvasElement,
    resizeCanvas,
  ]);
  
  return (
    <CanvasPlaybackContext.Provider value={value}>
      {children}
    </CanvasPlaybackContext.Provider>
  );
}

// ========== Hook ==========

export function useCanvasPlayback(): CanvasPlaybackContextValue {
  const context = useContext(CanvasPlaybackContext);
  
  if (!context) {
    throw new Error('useCanvasPlayback must be used within CanvasPlaybackProvider');
  }
  
  return context;
}

// ========== 导出 ==========

export default CanvasPlaybackContext;
