/**
 * libmpv-node TypeScript 类型定义
 */

export interface MPVState {
  ready: boolean;
  isPlaying: boolean;
  currentTime: number;
  duration: number;
  volume: number;
  muted: boolean;
}

export interface MPVEvent {
  event_id: number;
  event_name: string;
  error: number;
  reply_userdata: number;
  property?: {
    name: string;
    data: any;
  };
}

export interface MPVPlayerOptions {
  vo?: string;           // 视频输出 (default: 'libmpv')
  hwdec?: string;        // 硬件解码 (default: 'auto')
  volume?: number;       // 初始音量 (0-100)
}

export declare class MPVPlayer {
  constructor(options?: MPVPlayerOptions);
  
  // 生命周期
  initialize(): boolean;
  destroy(): void;
  isInitialized(): boolean;
  
  // 文件加载
  loadFile(path: string): boolean;
  
  // 播放控制
  play(): boolean;
  pause(): boolean;
  stop(): boolean;
  seek(seconds: number, mode?: 'absolute' | 'relative'): boolean;
  
  // 属性操作
  getProperty(name: string): any;
  setProperty(name: string, value: any): boolean;
  
  // 音量控制
  setVolume(volume: number): boolean;
  setMute(muted: boolean): boolean;
  
  // 事件处理
  waitEvent(timeout?: number): MPVEvent | null;
  getState(): MPVState;
}

/**
 * 检查 libmpv 是否可用
 */
export declare function isAvailable(): boolean;

/**
 * 获取 libmpv 版本
 */
export declare function getVersion(): string;
