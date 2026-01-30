import { contextBridge, ipcRenderer } from 'electron';

// ============================================================================
//                              类型定义
// ============================================================================

export interface TimelineClip {
  id: string;
  assetId: string;
  assetType: 'image' | 'video';
  startTime: number;
  duration: number;
  sourceUrl: string;
  proxyUrl?: string;
}

export interface MPVState {
  isPlaying: boolean;
  currentTime: number;
  duration: number;
  volume: number;
  muted: boolean;
  ready: boolean;
}

export interface ProxyVideoInfo {
  sourcePath: string;
  proxyPath: string;
  status: 'pending' | 'generating' | 'ready' | 'error';
  progress: number;
  errorMessage?: string;
}

export interface VideoMetadata {
  codec: string;
  profile: string;
  level: string;
  width: number;
  height: number;
  frameRate: number;
  duration: number;
  bitrate: number;
  colorSpace?: string;
  hasAudio: boolean;
  audioCodec?: string;
  sampleRate?: number;
  channels?: number;
}

export interface CodecConfig {
  codec: string;
  codedWidth: number;
  codedHeight: number;
  description?: number[];
}

export interface EncodedChunk {
  type: 'key' | 'delta';
  timestamp: number;
  duration: number;
  data: number[];
}

export interface SeekResult {
  keyframeTimestamp: number;
  chunks: EncodedChunk[];
}

// ============================================================================
//                              API 定义
// ============================================================================

// 定义暴露给渲染进程的 API
const api = {
  // ========== 文件操作 ==========
  file: {
    // 打开文件夹选择对话框
    openFolder: () => ipcRenderer.invoke('file:openFolder'),
    
    // 打开文件选择对话框
    openFile: (options?: Electron.OpenDialogOptions) => 
      ipcRenderer.invoke('file:openFile', options),
  },

  // ========== 窗口操作 ==========
  window: {
    minimize: () => ipcRenderer.invoke('window:minimize'),
    maximize: () => ipcRenderer.invoke('window:maximize'),
    close: () => ipcRenderer.invoke('window:close'),
    isMaximized: () => ipcRenderer.invoke('window:isMaximized'),
  },

  // ========== Shell 操作 ==========
  shell: {
    openExternal: (url: string) => ipcRenderer.invoke('shell:openExternal', url),
    showItemInFolder: (path: string) => ipcRenderer.invoke('shell:showItemInFolder', path),
  },

  // ========== 应用路径 ==========
  app: {
    getPath: (name: 'home' | 'appData' | 'userData' | 'desktop' | 'documents') => 
      ipcRenderer.invoke('app:getPath', name),
    getAppPath: () => ipcRenderer.invoke('app:getAppPath'),
    getDefaultDraftsPath: () => ipcRenderer.invoke('app:getDefaultDraftsPath'),
    isDev: () => ipcRenderer.invoke('app:isDev'),
    // 版本更新相关
    getVersion: () => ipcRenderer.invoke('app:getVersion'),
    getPlatform: () => ipcRenderer.invoke('app:getPlatform') as Promise<'darwin' | 'win32' | 'linux'>,
  },

  // ========== MPV 播放器 ==========
  mpv: {
    // 检查 MPV 是否可用
    check: (): Promise<boolean> => ipcRenderer.invoke('mpv:check'),
    
    // 启动 MPV
    start: (): Promise<boolean> => ipcRenderer.invoke('mpv:start'),
    
    // 停止 MPV
    stop: (): Promise<boolean> => ipcRenderer.invoke('mpv:stop'),
    
    // 加载文件
    loadFile: (filePath: string): Promise<boolean> => 
      ipcRenderer.invoke('mpv:loadFile', filePath),
    
    // 加载时间轴
    loadTimeline: (clips: TimelineClip[]): Promise<boolean> => 
      ipcRenderer.invoke('mpv:loadTimeline', clips),
    
    // 播放
    play: (): Promise<boolean> => ipcRenderer.invoke('mpv:play'),
    
    // 暂停
    pause: (): Promise<boolean> => ipcRenderer.invoke('mpv:pause'),
    
    // Seek（秒）
    seek: (timeSeconds: number): Promise<boolean> => 
      ipcRenderer.invoke('mpv:seek', timeSeconds),
    
    // Seek 到时间轴位置（微秒）
    seekTimeline: (timeMicros: number): Promise<boolean> => 
      ipcRenderer.invoke('mpv:seekTimeline', timeMicros),
    
    // 设置音量 (0-100)
    setVolume: (volume: number): Promise<boolean> => 
      ipcRenderer.invoke('mpv:setVolume', volume),
    
    // 设置静音
    setMute: (muted: boolean): Promise<boolean> => 
      ipcRenderer.invoke('mpv:setMute', muted),
    
    // 获取状态
    getState: (): Promise<MPVState> => ipcRenderer.invoke('mpv:getState'),
    
    // 监听时间更新（通过自定义事件）
    onTimeUpdate: (callback: (time: number) => void) => {
      const handler = (_: any, time: number) => callback(time);
      ipcRenderer.on('mpv:timeUpdate', handler);
      return () => ipcRenderer.removeListener('mpv:timeUpdate', handler);
    },
    
    // 监听状态变化
    onStateChange: (callback: (state: Partial<MPVState>) => void) => {
      const handler = (_: any, state: Partial<MPVState>) => callback(state);
      ipcRenderer.on('mpv:stateChange', handler);
      return () => ipcRenderer.removeListener('mpv:stateChange', handler);
    },
  },

  // ========== 代理视频 ==========
  proxy: {
    // 获取或创建代理
    getOrCreate: (sourcePath: string, force?: boolean): Promise<ProxyVideoInfo> => 
      ipcRenderer.invoke('proxy:getOrCreate', sourcePath, force),
    
    // 批量生成代理
    batch: (sourcePaths: string[]): Promise<Record<string, ProxyVideoInfo>> => 
      ipcRenderer.invoke('proxy:batch', sourcePaths),
    
    // 获取代理状态
    status: (sourcePath: string): Promise<ProxyVideoInfo> => 
      ipcRenderer.invoke('proxy:status', sourcePath),
    
    // 获取缓存目录
    getCacheDir: (): Promise<string> => 
      ipcRenderer.invoke('proxy:getCacheDir'),
  },

  // ========== 解复用器 (WebCodecs 支持) ==========
  demuxer: {
    // 获取视频元数据
    getMetadata: (filePath: string): Promise<VideoMetadata> =>
      ipcRenderer.invoke('demuxer:getMetadata', filePath),
    
    // 获取编解码器配置
    getCodecConfig: (filePath: string): Promise<CodecConfig> =>
      ipcRenderer.invoke('demuxer:getCodecConfig', filePath),
    
    // 提取编码数据块
    extractChunks: (
      filePath: string, 
      startTime: number, 
      endTime: number, 
      options?: { maxChunks?: number }
    ): Promise<EncodedChunk[]> =>
      ipcRenderer.invoke('demuxer:extractChunks', filePath, startTime, endTime, options),
    
    // 精确 seek
    seekToTime: (filePath: string, targetTime: number): Promise<SeekResult> =>
      ipcRenderer.invoke('demuxer:seekToTime', filePath, targetTime),
  },
};

// 暴露到全局
contextBridge.exposeInMainWorld('electron', api);

// 类型声明
export type ElectronAPI = typeof api;

