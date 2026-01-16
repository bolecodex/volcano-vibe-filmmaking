/**
 * MPV 播放器 Hook
 *
 * 提供 MPV 播放器的 React 封装：
 * - 自动检测 MPV 可用性
 * - 播放控制（播放/暂停/seek）
 * - 状态同步
 * - 代理文件自动生成
 */

import { useState, useEffect, useCallback, useRef } from 'react';

// ============================================================================
//                              类型定义
// ============================================================================

export interface TimelineClipForMPV {
  id: string;
  assetId: string;
  assetType: 'image' | 'video';
  startTime: number; // 微秒
  duration: number; // 微秒
  sourceUrl: string;
  proxyUrl?: string;
}

export interface MPVPlayerState {
  available: boolean; // MPV 是否可用
  ready: boolean; // MPV 是否就绪
  isPlaying: boolean;
  currentTime: number; // 秒
  duration: number; // 秒
  volume: number;
  muted: boolean;
  loading: boolean;
  error: string | null;
}

export interface UseMPVPlayerReturn {
  state: MPVPlayerState;
  // 控制方法
  play: () => Promise<void>;
  pause: () => Promise<void>;
  togglePlay: () => Promise<void>;
  seek: (timeSeconds: number) => Promise<void>;
  seekTimeline: (timeMicros: number) => Promise<void>;
  setVolume: (volume: number) => Promise<void>;
  setMute: (muted: boolean) => Promise<void>;
  // 加载方法
  loadTimeline: (clips: TimelineClipForMPV[]) => Promise<void>;
  // 代理方法
  prepareProxies: (clips: TimelineClipForMPV[]) => Promise<TimelineClipForMPV[]>;
}

// ============================================================================
//                              常量
// ============================================================================

const INITIAL_STATE: MPVPlayerState = {
  available: false,
  ready: false,
  isPlaying: false,
  currentTime: 0,
  duration: 0,
  volume: 100,
  muted: false,
  loading: true,
  error: null
};

// ============================================================================
//                              Hook 实现
// ============================================================================

export function useMPVPlayer(): UseMPVPlayerReturn {
  const [state, setState] = useState<MPVPlayerState>(INITIAL_STATE);
  const initialized = useRef(false);
  const cleanupRef = useRef<(() => void) | null>(null);

  // ==========================================================================
  //                              初始化
  // ==========================================================================

  useEffect(() => {
    if (initialized.current) return;
    initialized.current = true;

    const init = async () => {
      // 设置初始化超时（3秒）
      const timeoutId = setTimeout(() => {
        console.log('[useMPVPlayer] 初始化超时，降级到 HTML5 播放器');
        setState((prev) => ({ ...prev, available: false, loading: false }));
      }, 3000);

      try {
        // 检查是否在 Electron 环境
        if (!window.electron?.mpv) {
          console.log('[useMPVPlayer] 非 Electron 环境，跳过 MPV');
          clearTimeout(timeoutId);
          setState((prev) => ({ ...prev, available: false, loading: false }));
          return;
        }

        // 检查 MPV 是否可用
        let available = false;
        try {
          available = await window.electron.mpv.check();
        } catch (e) {
          console.log('[useMPVPlayer] MPV 检查失败:', e);
        }
        console.log('[useMPVPlayer] MPV 可用:', available);

        if (!available) {
          clearTimeout(timeoutId);
          setState((prev) => ({ ...prev, available: false, loading: false }));
          return;
        }

        // 启动 MPV
        let started = false;
        try {
          started = await window.electron.mpv.start();
        } catch (e) {
          console.log('[useMPVPlayer] MPV 启动失败:', e);
        }
        console.log('[useMPVPlayer] MPV 启动:', started);

        clearTimeout(timeoutId);

        if (started) {
          setState((prev) => ({
            ...prev,
            available: true,
            ready: true,
            loading: false
          }));

          // 设置事件监听
          const unsubTime = window.electron.mpv.onTimeUpdate((time) => {
            setState((prev) => ({ ...prev, currentTime: time }));
          });

          const unsubState = window.electron.mpv.onStateChange((partial) => {
            setState((prev) => ({ ...prev, ...partial }));
          });

          cleanupRef.current = () => {
            unsubTime();
            unsubState();
          };
        } else {
          setState((prev) => ({
            ...prev,
            available: false,
            loading: false,
            error: 'MPV 启动失败'
          }));
        }
      } catch (error) {
        clearTimeout(timeoutId);
        console.error('[useMPVPlayer] 初始化失败:', error);
        setState((prev) => ({
          ...prev,
          available: false,
          loading: false,
          error: String(error)
        }));
      }
    };

    init();

    return () => {
      cleanupRef.current?.();
      // 停止 MPV
      window.electron?.mpv?.stop().catch(console.error);
    };
  }, []);

  // ==========================================================================
  //                              控制方法
  // ==========================================================================

  const play = useCallback(async () => {
    if (!state.ready) return;
    try {
      await window.electron.mpv.play();
      setState((prev) => ({ ...prev, isPlaying: true }));
    } catch (error) {
      console.error('[useMPVPlayer] play 失败:', error);
    }
  }, [state.ready]);

  const pause = useCallback(async () => {
    if (!state.ready) return;
    try {
      await window.electron.mpv.pause();
      setState((prev) => ({ ...prev, isPlaying: false }));
    } catch (error) {
      console.error('[useMPVPlayer] pause 失败:', error);
    }
  }, [state.ready]);

  const togglePlay = useCallback(async () => {
    if (state.isPlaying) {
      await pause();
    } else {
      await play();
    }
  }, [state.isPlaying, play, pause]);

  const seek = useCallback(
    async (timeSeconds: number) => {
      if (!state.ready) return;
      try {
        await window.electron.mpv.seek(timeSeconds);
        setState((prev) => ({ ...prev, currentTime: timeSeconds }));
      } catch (error) {
        console.error('[useMPVPlayer] seek 失败:', error);
      }
    },
    [state.ready]
  );

  const seekTimeline = useCallback(
    async (timeMicros: number) => {
      if (!state.ready) return;
      try {
        await window.electron.mpv.seekTimeline(timeMicros);
        const timeSeconds = timeMicros / 1_000_000;
        setState((prev) => ({ ...prev, currentTime: timeSeconds }));
      } catch (error) {
        console.error('[useMPVPlayer] seekTimeline 失败:', error);
      }
    },
    [state.ready]
  );

  const setVolume = useCallback(
    async (volume: number) => {
      if (!state.ready) return;
      try {
        await window.electron.mpv.setVolume(volume);
        setState((prev) => ({ ...prev, volume }));
      } catch (error) {
        console.error('[useMPVPlayer] setVolume 失败:', error);
      }
    },
    [state.ready]
  );

  const setMute = useCallback(
    async (muted: boolean) => {
      if (!state.ready) return;
      try {
        await window.electron.mpv.setMute(muted);
        setState((prev) => ({ ...prev, muted }));
      } catch (error) {
        console.error('[useMPVPlayer] setMute 失败:', error);
      }
    },
    [state.ready]
  );

  // ==========================================================================
  //                              加载方法
  // ==========================================================================

  const loadTimeline = useCallback(
    async (clips: TimelineClipForMPV[]) => {
      if (!state.ready) return;
      try {
        setState((prev) => ({ ...prev, loading: true }));

        // 准备代理文件
        const clipsWithProxy = await prepareProxies(clips);

        // 加载到 MPV
        await window.electron.mpv.loadTimeline(clipsWithProxy);

        // 计算总时长
        const totalDuration = clips.reduce((sum, clip) => sum + clip.duration, 0);

        setState((prev) => ({
          ...prev,
          loading: false,
          duration: totalDuration / 1_000_000
        }));
      } catch (error) {
        console.error('[useMPVPlayer] loadTimeline 失败:', error);
        setState((prev) => ({
          ...prev,
          loading: false,
          error: String(error)
        }));
      }
    },
    [state.ready]
  );

  // ==========================================================================
  //                              代理方法
  // ==========================================================================

  const prepareProxies = useCallback(async (clips: TimelineClipForMPV[]): Promise<TimelineClipForMPV[]> => {
    if (!window.electron?.proxy) {
      return clips;
    }

    try {
      // 获取所有视频片段的源路径
      const videoPaths = clips
        .filter((c) => c.assetType === 'video' && c.sourceUrl)
        .map((c) => {
          // 从 URL 提取本地路径
          // 假设 sourceUrl 是 http://localhost:8765/api/files/serve?path=xxx
          const url = new URL(c.sourceUrl);
          const path = url.searchParams.get('path');
          return path || c.sourceUrl;
        });

      if (videoPaths.length === 0) {
        return clips;
      }

      // 批量获取代理
      const proxyResults = await window.electron.proxy.batch(videoPaths);

      // 更新片段的代理 URL
      return clips.map((clip) => {
        if (clip.assetType !== 'video') {
          return clip;
        }

        const url = new URL(clip.sourceUrl);
        const path = url.searchParams.get('path');

        if (path && proxyResults[path]) {
          const proxyInfo = proxyResults[path];
          if (proxyInfo.status === 'ready') {
            return {
              ...clip,
              proxyUrl: proxyInfo.proxyPath
            };
          }
        }

        return clip;
      });
    } catch (error) {
      console.error('[useMPVPlayer] prepareProxies 失败:', error);
      return clips;
    }
  }, []);

  return {
    state,
    play,
    pause,
    togglePlay,
    seek,
    seekTimeline,
    setVolume,
    setMute,
    loadTimeline,
    prepareProxies
  };
}
