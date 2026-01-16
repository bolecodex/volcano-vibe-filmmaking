/**
 * PlaybackEngine - 专业级播放引擎
 * 
 * 整合所有播放组件，提供统一的播放控制接口：
 * - ClockSource：高精度时钟
 * - TimelineController：时间轴管理
 * - FrameBuffer：帧缓冲
 * - AudioEngine：音频播放
 */

import { ClockSource, ClockSourceState } from './ClockSource';
import { TimelineController, TimelineClip, ClipAtTime } from './TimelineController';
import { FrameBuffer, BufferedFrame } from './FrameBuffer';
import { AudioEngine } from './AudioEngine';

// ========== 常量 ==========

const PRELOAD_THRESHOLD_MS = 2000;        // 预加载阈值
const AUDIO_SYNC_INTERVAL_MS = 1000;      // 音频同步间隔
const AUDIO_SYNC_THRESHOLD_MS = 50;       // 音频同步阈值
const FRAME_RATE = 30;
const FRAME_DURATION_MS = 1000 / FRAME_RATE;
const PRELOAD_TIMEOUT_MS = 5000;          // 单个资源预加载超时时间

// ========== 类型定义 ==========

export interface PlaybackEngineConfig {
  canvas?: HTMLCanvasElement;
  frameRate?: number;
  preloadCount?: number;
}

export interface PlaybackState {
  isPlaying: boolean;
  currentTime: number;          // 毫秒
  duration: number;             // 毫秒
  playbackRate: number;
  volume: number;
  isMuted: boolean;
  currentClip: TimelineClip | null;
  bufferedPercent: number;
}

export type TimeUpdateCallback = (timeMs: number) => void;
export type ClipChangeCallback = (clip: TimelineClip | null) => void;
export type StateChangeCallback = (state: PlaybackState) => void;
export type FrameRenderCallback = (frame: BufferedFrame | null, timeMs: number) => void;

// ========== PlaybackEngine ==========

export class PlaybackEngine {
  // ========== 核心组件 ==========
  private clockSource: ClockSource;
  private timelineController: TimelineController;
  private frameBuffer: FrameBuffer;
  private audioEngine: AudioEngine;
  
  // ========== 渲染目标 ==========
  private canvas: HTMLCanvasElement | null = null;
  private ctx: CanvasRenderingContext2D | null = null;
  
  // ========== 状态 ==========
  private _currentClip: TimelineClip | null = null;
  private _frameRate: number = FRAME_RATE;
  
  // ========== 视频元素（HTML5 降级） ==========
  private videoElements: Map<string, HTMLVideoElement> = new Map();
  private activeVideoId: string | null = null;
  private preloadingClips: Set<string> = new Set();  // 正在预加载的片段ID
  
  // ========== 回调 ==========
  private timeUpdateCallbacks: Set<TimeUpdateCallback> = new Set();
  private clipChangeCallbacks: Set<ClipChangeCallback> = new Set();
  private stateChangeCallbacks: Set<StateChangeCallback> = new Set();
  private frameRenderCallbacks: Set<FrameRenderCallback> = new Set();
  
  // ========== 同步 ==========
  private audioSyncTimer: number = 0;
  
  constructor(config?: PlaybackEngineConfig) {
    // 初始化组件
    this.clockSource = new ClockSource();
    this.timelineController = new TimelineController();
    this.frameBuffer = new FrameBuffer();
    this.audioEngine = new AudioEngine();
    
    // 配置
    if (config?.canvas) {
      this.setCanvas(config.canvas);
    }
    if (config?.frameRate) {
      this._frameRate = config.frameRate;
    }
    
    // 绑定事件
    this.setupEventBindings();
  }
  
  // ========== 初始化 ==========
  
  private setupEventBindings(): void {
    // 时钟帧回调
    this.clockSource.onFrame((timeMs, deltaMs) => {
      this.onFrame(timeMs, deltaMs);
    });
    
    // 时钟状态变化
    this.clockSource.onStateChange((state) => {
      this.notifyStateChange();
    });
    
    // 片段切换回调
    this.timelineController.onClipChange((prev, next, offset) => {
      this._currentClip = next;
      this.onClipChange(prev, next, offset);
    });
  }
  
  /**
   * 设置渲染画布
   */
  setCanvas(canvas: HTMLCanvasElement): void {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
  }
  
  // ========== 公共属性 ==========
  
  get isPlaying(): boolean {
    return this.clockSource.isRunning;
  }
  
  get currentTime(): number {
    return this.clockSource.getCurrentTime();
  }
  
  get duration(): number {
    return this.timelineController.getTotalDuration();
  }
  
  get playbackRate(): number {
    return this.clockSource.playbackRate;
  }
  
  get volume(): number {
    return this.audioEngine.volume;
  }
  
  get isMuted(): boolean {
    return this.audioEngine.isMuted;
  }
  
  get currentClip(): TimelineClip | null {
    return this._currentClip;
  }
  
  // ========== 时间轴数据 ==========
  
  /**
   * 加载片段列表
   */
  loadClips(clips: TimelineClip[]): void {
    this.timelineController.setClips(clips);
    this.clockSource.setBounds(0, this.timelineController.getTotalDuration());
    
    // 注册音频源
    this.registerAudioSources(clips);
    
    // 预加载首个片段
    if (clips.length > 0) {
      this.preloadClip(clips[0]);
    }
    
    this.notifyStateChange();
  }
  
  /**
   * 获取所有片段
   */
  getClips(): TimelineClip[] {
    return this.timelineController.getClips();
  }
  
  // ========== 播放控制 ==========
  
  /**
   * 播放
   */
  async play(): Promise<void> {
    if (this.isPlaying) return;
    
    // 获取当前片段
    const clipInfo = this.timelineController.getClipAtTime(this.currentTime);
    if (clipInfo) {
      this._currentClip = clipInfo.clip;
      
      // 播放视频
      if (clipInfo.clip.assetType === 'video') {
        await this.playVideo(clipInfo.clip, clipInfo.offsetInClip);
      }
    }
    
    // 播放音频
    await this.audioEngine.playAt(this.currentTime);
    
    // 启动时钟
    this.clockSource.start();
    
    // 启动音频同步
    this.startAudioSync();
    
    this.notifyStateChange();
  }
  
  /**
   * 暂停
   */
  pause(): void {
    if (!this.isPlaying) return;
    
    // 暂停时钟
    this.clockSource.pause();
    
    // 暂停音频
    this.audioEngine.pause();
    
    // 暂停视频
    this.pauseActiveVideo();
    
    // 停止音频同步
    this.stopAudioSync();
    
    this.notifyStateChange();
  }
  
  /**
   * 停止
   */
  stop(): void {
    // 停止时钟
    this.clockSource.stop();
    
    // 停止音频
    this.audioEngine.stop();
    
    // 停止视频
    this.stopAllVideos();
    
    // 停止音频同步
    this.stopAudioSync();
    
    this._currentClip = null;
    this.notifyStateChange();
  }
  
  /**
   * 切换播放/暂停
   */
  async togglePlayPause(): Promise<void> {
    if (this.isPlaying) {
      this.pause();
    } else {
      await this.play();
    }
  }
  
  // ========== Seek 控制 ==========
  
  /**
   * 跳转到指定时间（毫秒）
   */
  async seekToTime(timeMs: number): Promise<void> {
    const wasPlaying = this.isPlaying;
    
    // 暂停播放
    if (wasPlaying) {
      this.clockSource.pause();
      this.audioEngine.pause();
      this.pauseActiveVideo();
    }
    
    // 设置时间
    this.clockSource.setCurrentTime(timeMs);
    
    // 获取目标片段
    const clipInfo = this.timelineController.updateCurrentClip(timeMs);
    
    if (clipInfo) {
      this._currentClip = clipInfo.clip;
      
      // 跳转视频
      if (clipInfo.clip.assetType === 'video') {
        await this.seekVideo(clipInfo.clip, clipInfo.offsetInClip);
      }
      
      // 渲染当前帧
      this.renderCurrentFrame(timeMs, clipInfo);
    }
    
    // 通知时间更新
    this.notifyTimeUpdate(timeMs);
    
    // 如果之前在播放，继续播放
    if (wasPlaying) {
      await this.play();
    }
    
    this.notifyStateChange();
  }
  
  /**
   * 跳转到指定帧
   */
  async seekToFrame(frameNumber: number): Promise<void> {
    const timeMs = this.timelineController.frameToTime(frameNumber, this._frameRate);
    await this.seekToTime(timeMs);
  }
  
  /**
   * 前进一帧
   */
  async stepForward(): Promise<void> {
    const currentFrame = this.timelineController.getFrameNumber(
      this.currentTime, 
      this._frameRate
    );
    await this.seekToFrame(currentFrame + 1);
  }
  
  /**
   * 后退一帧
   */
  async stepBackward(): Promise<void> {
    const currentFrame = this.timelineController.getFrameNumber(
      this.currentTime, 
      this._frameRate
    );
    await this.seekToFrame(Math.max(0, currentFrame - 1));
  }
  
  // ========== 音量控制 ==========
  
  /**
   * 设置音量
   */
  setVolume(volume: number): void {
    this.audioEngine.setVolume(volume);
    
    // 同步到视频元素
    for (const video of this.videoElements.values()) {
      video.volume = volume;
    }
    
    this.notifyStateChange();
  }
  
  /**
   * 设置静音
   */
  setMute(muted: boolean): void {
    this.audioEngine.setMute(muted);
    
    // 同步到视频元素
    for (const video of this.videoElements.values()) {
      video.muted = muted;
    }
    
    this.notifyStateChange();
  }
  
  /**
   * 切换静音
   */
  toggleMute(): void {
    this.setMute(!this.isMuted);
  }
  
  // ========== 播放速率 ==========
  
  /**
   * 设置播放速率
   */
  setPlaybackRate(rate: number): void {
    this.clockSource.setPlaybackRate(rate);
    
    // 同步到视频元素
    for (const video of this.videoElements.values()) {
      video.playbackRate = rate;
    }
    
    this.notifyStateChange();
  }
  
  // ========== 回调注册 ==========
  
  /**
   * 注册时间更新回调
   */
  onTimeUpdate(callback: TimeUpdateCallback): () => void {
    this.timeUpdateCallbacks.add(callback);
    return () => this.timeUpdateCallbacks.delete(callback);
  }
  
  /**
   * 注册片段切换回调
   */
  onClipChangeEvent(callback: ClipChangeCallback): () => void {
    this.clipChangeCallbacks.add(callback);
    return () => this.clipChangeCallbacks.delete(callback);
  }
  
  /**
   * 注册状态变化回调
   */
  onStateChange(callback: StateChangeCallback): () => void {
    this.stateChangeCallbacks.add(callback);
    return () => this.stateChangeCallbacks.delete(callback);
  }
  
  /**
   * 注册帧渲染回调
   */
  onFrameRender(callback: FrameRenderCallback): () => void {
    this.frameRenderCallbacks.add(callback);
    return () => this.frameRenderCallbacks.delete(callback);
  }
  
  // ========== 状态查询 ==========
  
  /**
   * 获取当前播放状态
   */
  getState(): PlaybackState {
    return {
      isPlaying: this.isPlaying,
      currentTime: this.currentTime,
      duration: this.duration,
      playbackRate: this.playbackRate,
      volume: this.volume,
      isMuted: this.isMuted,
      currentClip: this._currentClip,
      bufferedPercent: this.getBufferedPercent(),
    };
  }
  
  /**
   * 获取缓冲百分比
   */
  private getBufferedPercent(): number {
    const stats = this.frameBuffer.getStats();
    if (stats.newestTimestamp <= 0) return 0;
    
    const bufferedRange = stats.newestTimestamp - stats.oldestTimestamp;
    const lookAhead = PRELOAD_THRESHOLD_MS;
    return Math.min(100, (bufferedRange / lookAhead) * 100);
  }
  
  // ========== 资源管理 ==========
  
  /**
   * 预加载片段
   * 优化：添加超时机制、去重检查、使用 metadata 预加载
   */
  async preloadClip(clip: TimelineClip): Promise<void> {
    if (clip.assetType !== 'video') return;
    // 已经加载过
    if (this.videoElements.has(clip.id)) return;
    // 正在加载中（防止重复请求）
    if (this.preloadingClips.has(clip.id)) return;
    
    console.log('[PlaybackEngine] 预加载片段:', clip.id);
    this.preloadingClips.add(clip.id);
    
    const video = document.createElement('video');
    // 使用 metadata 而不是 auto，减少网络请求
    video.preload = 'metadata';
    video.muted = this.isMuted;
    video.volume = this.volume;
    video.playsInline = true;
    video.crossOrigin = 'anonymous';
    video.src = clip.sourceUrl;
    
    // 等待可播放，带超时
    return new Promise((resolve) => {
      let resolved = false;
      
      const finish = (success: boolean) => {
        if (resolved) return;
        resolved = true;
        this.preloadingClips.delete(clip.id);
        
        if (success) {
          this.videoElements.set(clip.id, video);
        } else {
          // 加载失败时清理
          video.src = '';
          video.load();
          console.warn('[PlaybackEngine] 预加载失败:', clip.id);
        }
        resolve();
      };
      
      // 超时机制
      const timeout = setTimeout(() => {
        console.warn('[PlaybackEngine] 预加载超时:', clip.id);
        finish(false);
      }, PRELOAD_TIMEOUT_MS);
      
      video.addEventListener('loadedmetadata', () => {
        clearTimeout(timeout);
        finish(true);
      }, { once: true });
      
      video.addEventListener('canplay', () => {
        clearTimeout(timeout);
        finish(true);
      }, { once: true });
      
      video.addEventListener('error', (e) => {
        clearTimeout(timeout);
        console.error('[PlaybackEngine] 视频加载错误:', clip.id, e);
        finish(false);
      }, { once: true });
      
      video.load();
    });
  }
  
  /**
   * 批量预加载（限制并发数量）
   */
  async preloadClips(clips: TimelineClip[]): Promise<void> {
    const videoClips = clips.filter(c => c.assetType === 'video');
    const CONCURRENT_LIMIT = 3; // 限制并发预加载数量
    
    // 分批预加载
    for (let i = 0; i < videoClips.length; i += CONCURRENT_LIMIT) {
      const batch = videoClips.slice(i, i + CONCURRENT_LIMIT);
      await Promise.all(batch.map(c => this.preloadClip(c)));
    }
  }
  
  /**
   * 清理资源
   */
  cleanup(): void {
    this.stopAllVideos();
    // 清理视频元素
    for (const video of this.videoElements.values()) {
      video.src = '';
      video.load();
    }
    this.videoElements.clear();
    this.preloadingClips.clear();
    this.frameBuffer.clear();
    this.audioEngine.clearSources();
  }
  
  /**
   * 销毁
   */
  destroy(): void {
    this.stop();
    this.cleanup();
    
    this.clockSource.destroy();
    this.timelineController.destroy();
    this.frameBuffer.destroy();
    this.audioEngine.destroy();
    
    this.timeUpdateCallbacks.clear();
    this.clipChangeCallbacks.clear();
    this.stateChangeCallbacks.clear();
    this.frameRenderCallbacks.clear();
  }
  
  // ========== 私有方法 ==========
  
  /**
   * 每帧回调
   */
  private onFrame(timeMs: number, deltaMs: number): void {
    // 更新当前片段
    const clipInfo = this.timelineController.updateCurrentClip(timeMs);
    
    // 渲染当前帧
    if (clipInfo) {
      this.renderCurrentFrame(timeMs, clipInfo);
    }
    
    // 检查预加载
    this.checkPreload(timeMs);
    
    // 通知时间更新
    this.notifyTimeUpdate(timeMs);
  }
  
  /**
   * 片段切换处理
   */
  private async onClipChange(
    prevClip: TimelineClip | null,
    nextClip: TimelineClip | null,
    offsetInClip: number
  ): void {
    console.log('[PlaybackEngine] 片段切换:', prevClip?.id, '->', nextClip?.id);
    
    // 暂停旧视频
    if (prevClip && prevClip.assetType === 'video') {
      const prevVideo = this.videoElements.get(prevClip.id);
      if (prevVideo) {
        prevVideo.pause();
      }
    }
    
    // 播放新视频
    if (nextClip && nextClip.assetType === 'video' && this.isPlaying) {
      await this.playVideo(nextClip, offsetInClip);
    }
    
    // 通知回调
    for (const callback of this.clipChangeCallbacks) {
      try {
        callback(nextClip);
      } catch (error) {
        console.error('[PlaybackEngine] 片段切换回调错误:', error);
      }
    }
  }
  
  /**
   * 渲染当前帧
   */
  private renderCurrentFrame(timeMs: number, clipInfo: ClipAtTime): void {
    // 尝试从缓冲获取帧
    const frame = this.frameBuffer.getNearestFrame(timeMs);
    
    if (frame && this.ctx && this.canvas) {
      // 渲染到画布
      this.ctx.drawImage(
        frame.frame as CanvasImageSource,
        0, 0,
        this.canvas.width,
        this.canvas.height
      );
    }
    
    // 通知帧渲染回调
    for (const callback of this.frameRenderCallbacks) {
      try {
        callback(frame, timeMs);
      } catch (error) {
        console.error('[PlaybackEngine] 帧渲染回调错误:', error);
      }
    }
  }
  
  /**
   * 检查并触发预加载
   */
  private checkPreload(timeMs: number): void {
    const boundaryInfo = this.timelineController.isNearClipBoundary(
      timeMs, 
      PRELOAD_THRESHOLD_MS
    );
    
    if (boundaryInfo.isNear && boundaryInfo.nextClip) {
      this.preloadClip(boundaryInfo.nextClip);
    }
  }
  
  /**
   * 播放视频
   */
  private async playVideo(clip: TimelineClip, offsetMs: number): Promise<void> {
    let video = this.videoElements.get(clip.id);
    
    if (!video) {
      await this.preloadClip(clip);
      video = this.videoElements.get(clip.id);
    }
    
    if (!video) return;
    
    video.currentTime = offsetMs / 1000;
    video.playbackRate = this.playbackRate;
    video.muted = this.isMuted;
    video.volume = this.volume;
    
    this.activeVideoId = clip.id;
    
    try {
      await video.play();
    } catch (error) {
      console.warn('[PlaybackEngine] 视频播放失败:', error);
    }
  }
  
  /**
   * 跳转视频
   */
  private async seekVideo(clip: TimelineClip, offsetMs: number): Promise<void> {
    let video = this.videoElements.get(clip.id);
    
    if (!video) {
      await this.preloadClip(clip);
      video = this.videoElements.get(clip.id);
    }
    
    if (!video) return;
    
    video.currentTime = offsetMs / 1000;
    this.activeVideoId = clip.id;
  }
  
  /**
   * 暂停当前视频
   */
  private pauseActiveVideo(): void {
    if (this.activeVideoId) {
      const video = this.videoElements.get(this.activeVideoId);
      if (video) {
        video.pause();
      }
    }
  }
  
  /**
   * 停止所有视频
   */
  private stopAllVideos(): void {
    for (const video of this.videoElements.values()) {
      video.pause();
      video.currentTime = 0;
    }
    this.activeVideoId = null;
  }
  
  /**
   * 注册音频源
   */
  private registerAudioSources(clips: TimelineClip[]): void {
    for (const clip of clips) {
      if (clip.assetType === 'video' && clip.hasAudio !== false) {
        this.audioEngine.registerSource({
          id: clip.id,
          url: clip.sourceUrl,
          startTime: clip.startTime / 1000,
          duration: clip.duration / 1000,
          volume: clip.volume ?? 1.0,
          inPoint: (clip.inPoint ?? 0) / 1000,
        });
      }
    }
  }
  
  /**
   * 启动音频同步
   */
  private startAudioSync(): void {
    if (this.audioSyncTimer) return;
    
    this.audioSyncTimer = window.setInterval(() => {
      if (!this.isPlaying) return;
      
      const videoTime = this.currentTime;
      const audioTime = this.audioEngine.getCurrentTime();
      const drift = Math.abs(videoTime - audioTime);
      
      if (drift > AUDIO_SYNC_THRESHOLD_MS) {
        console.log('[PlaybackEngine] 音频同步校正:', drift.toFixed(1), 'ms');
        this.audioEngine.syncTo(videoTime);
      }
    }, AUDIO_SYNC_INTERVAL_MS);
  }
  
  /**
   * 停止音频同步
   */
  private stopAudioSync(): void {
    if (this.audioSyncTimer) {
      clearInterval(this.audioSyncTimer);
      this.audioSyncTimer = 0;
    }
  }
  
  /**
   * 通知时间更新
   */
  private notifyTimeUpdate(timeMs: number): void {
    for (const callback of this.timeUpdateCallbacks) {
      try {
        callback(timeMs);
      } catch (error) {
        console.error('[PlaybackEngine] 时间更新回调错误:', error);
      }
    }
  }
  
  /**
   * 通知状态变化
   */
  private notifyStateChange(): void {
    const state = this.getState();
    for (const callback of this.stateChangeCallbacks) {
      try {
        callback(state);
      } catch (error) {
        console.error('[PlaybackEngine] 状态变化回调错误:', error);
      }
    }
  }
}

// 导出工厂函数
export function createPlaybackEngine(config?: PlaybackEngineConfig): PlaybackEngine {
  return new PlaybackEngine(config);
}
