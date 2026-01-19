/**
 * CanvasPlaybackEngine - Canvas 播放引擎 (专业级 v2)
 * 
 * 核心改进：
 * 1. 使用 AssetManager 统一管理三层资源（缩略图/代理/原始）
 * 2. 使用 PreloadScheduler 智能预加载
 * 3. 使用 FrameCache 缓存已解码帧
 * 4. 立即可用：无阻塞加载，缩略图作为即时占位
 * 5. 渐进式加载：缩略图 → 代理 → 原始
 */

import { MasterClock, createMasterClock } from './MasterClock';
import { AssetManager, createAssetManager, AssetLevel } from './AssetManager';
import { PreloadScheduler, createPreloadScheduler } from './PreloadScheduler';
import { FrameCache, createFrameCache } from './FrameCache';
import { CanvasRenderer, createCanvasRenderer, ScaleMode } from './CanvasRenderer';
import { TimelineController, createTimelineController, TimelineClip, ClipAtTime } from './TimelineController';

// ========== 常量 ==========
const FRAME_RATE = 30;
const FRAME_DURATION_MS = 1000 / FRAME_RATE;
const MICROSECONDS_PER_MS = 1000;
const VIDEO_SYNC_THRESHOLD_MS = 100;

// ========== 类型定义 ==========

/**
 * 显示模式
 * - 'exact': 播放头在片段内，显示对应帧
 * - 'nearest': 播放头在空白区域，显示最近片段的边缘帧
 */
export type DisplayMode = 'exact' | 'nearest';

export interface CanvasPlaybackState {
  isPlaying: boolean;
  currentTimeMs: number;
  totalDurationMs: number;
  
  // 播放位置相关（播放头所在的片段，可能为 null）
  currentClip: TimelineClip | null;
  currentClipIndex: number;
  
  // 显示相关（当前应显示的片段，除非没有片段否则不为 null）
  displayClip: TimelineClip | null;
  displayClipIndex: number;
  displayMode: DisplayMode;
  displayOffsetInClip: number;  // 应该显示的片段内时间点（毫秒）
  
  volume: number;
  isMuted: boolean;
  playbackRate: number;
  isBuffering: boolean;
  error: string | null;
  
  // 资源加载状态
  loadedThumbnails: number;
  loadedProxies: number;
  totalClips: number;
  currentResourceLevel: AssetLevel;
}

export interface CanvasPlaybackEngineConfig {
  clips?: TimelineClip[];
  scaleMode?: ScaleMode;
  initialTimeMs?: number;
  proxyResolution?: '360p' | '480p' | '720p';
}

export type StateChangeCallback = (state: CanvasPlaybackState) => void;
export type ClipChangeCallback = (prevClip: TimelineClip | null, nextClip: TimelineClip | null) => void;

// ========== CanvasPlaybackEngine ==========

export class CanvasPlaybackEngine {
  // ========== 核心组件 ==========
  private clock: MasterClock;
  private assetManager: AssetManager;
  private scheduler: PreloadScheduler;
  private frameCache: FrameCache;
  private renderer: CanvasRenderer;
  private timeline: TimelineController;
  
  // ========== Canvas ==========
  private canvas: HTMLCanvasElement | null = null;
  
  // ========== 状态 ==========
  private state: CanvasPlaybackState = {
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
  
  // ========== Clips ==========
  private clips: TimelineClip[] = [];
  
  // ========== 回调 ==========
  private stateCallbacks: Set<StateChangeCallback> = new Set();
  private clipCallbacks: Set<ClipChangeCallback> = new Set();
  
  // ========== 初始化标志 ==========
  private isInitialized: boolean = false;
  private isDestroyed: boolean = false;
  
  constructor(config?: CanvasPlaybackEngineConfig) {
    // 创建时钟
    this.clock = createMasterClock({
      onTick: this.onClockTick.bind(this),
      onBoundaryReached: this.onBoundaryReached.bind(this),
      initialTimeMs: config?.initialTimeMs ?? 0,
    });
    
    // 创建资源管理器
    this.assetManager = createAssetManager({
      proxyResolution: config?.proxyResolution ?? '480p',
      onAssetReady: this.onAssetReady.bind(this),
      onAssetError: this.onAssetError.bind(this),
    });
    
    // 创建预加载调度器
    this.scheduler = createPreloadScheduler(this.assetManager);
    
    // 创建帧缓存
    this.frameCache = createFrameCache(300);
    
    // 创建渲染器
    this.renderer = createCanvasRenderer({
      scaleMode: config?.scaleMode ?? 'contain',
    });
    
    // 创建时间轴控制器
    this.timeline = createTimelineController();
    
    // 加载初始 clips
    if (config?.clips) {
      this.loadClips(config.clips);
    }
    
    console.log('[CanvasPlaybackEngine] 初始化完成 (v2)');
  }
  
  // ========== Canvas 设置 ==========
  
  /**
   * 设置 Canvas 元素
   */
  setCanvas(canvas: HTMLCanvasElement): void {
    if (this.isDestroyed) return;
    
    this.canvas = canvas;
    this.renderer.setCanvas(canvas);
    this.isInitialized = true;
    
    console.log('[CanvasPlaybackEngine] Canvas 已设置');
    
    // 更新当前片段并立即渲染
    this.updateCurrentClip();
    requestAnimationFrame(() => {
      if (!this.isDestroyed) {
        this.renderCurrentFrame();
        this.notifyStateChange();
      }
    });
  }
  
  /**
   * 调整 Canvas 尺寸
   */
  resizeCanvas(width: number, height: number): void {
    if (this.isDestroyed) return;
    
    this.renderer.resize(width, height);
    this.renderCurrentFrame();
  }
  
  // ========== 数据加载 ==========
  
  /**
   * 加载片段列表（立即可用，无阻塞）
   */
  loadClips(clips: TimelineClip[]): void {
    this.clips = clips;
    this.timeline.setClips(clips);
    
    // 更新状态
    const totalDurationMs = this.timeline.getTotalDuration();
    this.state.totalDurationMs = totalDurationMs;
    this.state.totalClips = clips.length;
    
    // 设置时钟边界
    this.clock.setBounds(0, totalDurationMs);
    
    // 更新当前片段
    this.updateCurrentClip();
    
    // 注册到调度器（会自动开始预加载）
    this.scheduler.setClips(clips);
    
    // 立即渲染（使用缩略图或loading状态）
    if (this.isInitialized) {
      this.renderCurrentFrame();
    }
    
    this.notifyStateChange();
    
    console.log('[CanvasPlaybackEngine] 加载 clips:', clips.length, '总时长:', totalDurationMs.toFixed(2), 'ms');
  }
  
  /**
   * 更新片段列表
   */
  updateClips(clips: TimelineClip[]): void {
    const wasPlaying = this.state.isPlaying;
    
    if (wasPlaying) {
      this.pause();
    }
    
    this.loadClips(clips);
    
    // 恢复播放状态
    if (wasPlaying && clips.length > 0) {
      this.play();
    }
  }
  
  /**
   * 获取片段列表
   */
  getClips(): TimelineClip[] {
    return this.clips;
  }
  
  // ========== 播放控制 ==========
  
  /**
   * 播放
   */
  play(): void {
    if (this.isDestroyed) return;
    if (this.state.isPlaying) return;
    if (this.clips.length === 0) return;
    
    console.log('[CanvasPlaybackEngine] 播放');
    
    // 同步静音状态到所有视频（确保音频能播放）
    this.assetManager.setMuted(this.state.isMuted);
    
    // 如果当前片段是视频，尝试播放
    const currentClip = this.state.currentClip;
    if (currentClip?.assetType === 'video') {
      const clipStartMs = currentClip.startTime / MICROSECONDS_PER_MS;
      const offsetInClipMs = this.state.currentTimeMs - clipStartMs;
      const offsetSeconds = Math.max(0, offsetInClipMs / 1000);
      
      const video = this.assetManager.getVideoElement(currentClip.id);
      if (video) {
        // 确保当前视频不是静音的（如果用户没有设置静音）
        video.muted = this.state.isMuted;
        video.volume = this.state.volume;
        
        if (Math.abs(video.currentTime - offsetSeconds) > 0.1) {
          video.currentTime = offsetSeconds;
        }
        video.play().catch(() => {});
      }
    }
    
    // 启动时钟
    this.clock.start();
    this.state.isPlaying = true;
    this.notifyStateChange();
  }
  
  /**
   * 暂停
   */
  pause(): void {
    if (!this.state.isPlaying) return;
    
    console.log('[CanvasPlaybackEngine] 暂停');
    
    // 暂停时钟
    this.clock.pause();
    
    // 暂停所有视频
    this.assetManager.pauseAllVideos();
    
    this.state.isPlaying = false;
    this.state.isBuffering = false;
    this.notifyStateChange();
  }
  
  /**
   * 停止
   */
  stop(): void {
    this.pause();
    this.seek(0);
  }
  
  /**
   * 切换播放/暂停
   */
  togglePlayPause(): void {
    if (this.state.isPlaying) {
      this.pause();
    } else {
      this.play();
    }
  }
  
  // ========== Seek 控制 ==========
  
  /**
   * 跳转到指定时间
   */
  seek(timeMs: number): void {
    if (this.isDestroyed) return;
    
    const clampedTime = Math.max(0, Math.min(timeMs, this.state.totalDurationMs));
    
    // 更新时钟
    this.clock.seekTo(clampedTime);
    
    // 更新状态
    this.state.currentTimeMs = clampedTime;
    
    // 更新当前片段
    const prevClip = this.state.currentClip;
    this.updateCurrentClip();
    const newClip = this.state.currentClip;
    
    // 通知调度器
    this.scheduler.onSeek(clampedTime);
    
    // 同步视频时间
    if (newClip?.assetType === 'video') {
      const clipStartMs = newClip.startTime / MICROSECONDS_PER_MS;
      const offsetInClipMs = clampedTime - clipStartMs;
      const offsetSeconds = Math.max(0, offsetInClipMs / 1000);
      
      // 确保视频资源开始加载（避免长期停留在缩略图）
      this.assetManager.requestLoad(newClip.id, 'proxy');
      
      this.assetManager.seekVideo(newClip.id, offsetSeconds);
      
      // 如果正在播放，继续播放
      if (this.state.isPlaying) {
        this.assetManager.playVideo(newClip.id);
      }
    }
    
    // 渲染当前帧
    this.renderCurrentFrame();
    this.notifyStateChange();
  }
  
  /**
   * 跳转到指定片段
   */
  seekToClip(clipId: string): void {
    const clip = this.clips.find(c => c.id === clipId);
    if (clip) {
      this.seek(clip.startTime / MICROSECONDS_PER_MS);
    }
  }
  
  /**
   * 前进一帧
   */
  stepForward(): void {
    if (this.state.isPlaying) {
      this.pause();
    }
    this.seek(this.state.currentTimeMs + FRAME_DURATION_MS);
  }
  
  /**
   * 后退一帧
   */
  stepBackward(): void {
    if (this.state.isPlaying) {
      this.pause();
    }
    this.seek(this.state.currentTimeMs - FRAME_DURATION_MS);
  }
  
  // ========== 音量控制 ==========
  
  setVolume(volume: number): void {
    this.state.volume = Math.max(0, Math.min(1, volume));
    this.assetManager.setVolume(this.state.volume);
    this.notifyStateChange();
  }
  
  setMuted(muted: boolean): void {
    this.state.isMuted = muted;
    this.assetManager.setMuted(muted);
    this.notifyStateChange();
  }
  
  toggleMute(): void {
    this.setMuted(!this.state.isMuted);
  }
  
  // ========== 播放速率 ==========
  
  setPlaybackRate(rate: number): void {
    this.state.playbackRate = rate;
    this.clock.setPlaybackRate(rate);
    this.notifyStateChange();
  }
  
  // ========== 状态 ==========
  
  getState(): CanvasPlaybackState {
    return { ...this.state };
  }
  
  onStateChange(callback: StateChangeCallback): () => void {
    this.stateCallbacks.add(callback);
    return () => this.stateCallbacks.delete(callback);
  }
  
  onClipChange(callback: ClipChangeCallback): () => void {
    this.clipCallbacks.add(callback);
    return () => this.clipCallbacks.delete(callback);
  }
  
  // ========== 生命周期 ==========
  
  destroy(): void {
    if (this.isDestroyed) return;
    this.isDestroyed = true;
    
    this.pause();
    
    this.clock.destroy();
    this.assetManager.destroy();
    this.scheduler.destroy();
    this.frameCache.destroy();
    this.renderer.destroy();
    this.timeline.destroy();
    
    this.stateCallbacks.clear();
    this.clipCallbacks.clear();
    
    console.log('[CanvasPlaybackEngine] 销毁');
  }
  
  // ========== 私有方法 - 时钟回调 ==========
  
  private onClockTick(timeMs: number, deltaMs: number): void {
    if (this.isDestroyed) return;
    
    // 更新时间
    this.state.currentTimeMs = timeMs;
    
    // 获取当前片段
    const prevClip = this.state.currentClip;
    const clipInfo = this.timeline.getClipAtTime(timeMs);
    
    if (clipInfo) {
      // 检测片段切换
      if (clipInfo.clip.id !== prevClip?.id) {
        this.handleClipTransition(prevClip, clipInfo.clip, clipInfo.offsetInClip);
      }
      
      // 更新当前片段和显示片段
      this.state.currentClip = clipInfo.clip;
      this.state.currentClipIndex = clipInfo.clipIndex;
      this.state.displayClip = clipInfo.clip;
      this.state.displayClipIndex = clipInfo.clipIndex;
      this.state.displayMode = 'exact';
      this.state.displayOffsetInClip = clipInfo.offsetInClip;  // 保存片段内偏移
      
      // 同步视频时间
      if (clipInfo.clip.assetType === 'video' && this.state.isPlaying) {
        this.syncVideoTime(clipInfo);
      }
    } else {
      // 播放头在空白区域（播放中不应该出现，但做好处理）
      this.state.currentClip = null;
      this.state.currentClipIndex = -1;
      
      // 获取最近片段用于显示
      const nearestInfo = this.timeline.getNearestClip(timeMs);
      if (nearestInfo) {
        this.state.displayClip = nearestInfo.clip;
        this.state.displayClipIndex = nearestInfo.clipIndex;
        this.state.displayMode = 'nearest';
        this.state.displayOffsetInClip = nearestInfo.offsetInClip;  // 保存边缘帧位置
      }
    }
    
    // 渲染当前帧
    this.renderCurrentFrame();
    
    // 通知调度器更新
    this.scheduler.updatePlaybackState(timeMs, this.state.isPlaying, this.state.currentClip?.id);
    
    // 通知状态变化
    this.notifyStateChange();
  }
  
  private onBoundaryReached(): void {
    console.log('[CanvasPlaybackEngine] 播放结束');
    this.state.isPlaying = false;
    this.state.isBuffering = false;
    this.assetManager.pauseAllVideos();
    this.notifyStateChange();
  }
  
  // ========== 私有方法 - 片段切换 ==========
  
  private handleClipTransition(
    prevClip: TimelineClip | null,
    nextClip: TimelineClip,
    offsetInClipMs: number
  ): void {
    console.log('[CanvasPlaybackEngine] 片段切换:', prevClip?.id, '->', nextClip.id);
    
    // 暂停前一个视频
    if (prevClip?.assetType === 'video') {
      this.assetManager.pauseVideo(prevClip.id);
    }
    
    // 播放新视频
    if (nextClip.assetType === 'video' && this.state.isPlaying) {
      const video = this.assetManager.getVideoElement(nextClip.id);
      if (video && video.readyState >= 2) {
        const offsetSeconds = Math.max(0, offsetInClipMs / 1000);
        video.currentTime = offsetSeconds;
        // 同步音频状态
        video.muted = this.state.isMuted;
        video.volume = this.state.volume;
        video.play().catch(() => {});
        this.state.isBuffering = false;
      } else {
        // 视频未就绪，显示缩略图但标记 buffering
        this.state.isBuffering = true;
        // 请求加载
        this.assetManager.prioritize(nextClip.id);
      }
    }
    
    // 通知回调
    for (const callback of this.clipCallbacks) {
      try {
        callback(prevClip, nextClip);
      } catch (error) {
        console.error('[CanvasPlaybackEngine] 片段切换回调错误:', error);
      }
    }
  }
  
  private syncVideoTime(clipInfo: ClipAtTime): void {
    const video = this.assetManager.getVideoElement(clipInfo.clip.id);
    if (!video) return;
    
    if (video.readyState < 2) {
      this.state.isBuffering = true;
      return;
    }
    
    this.state.isBuffering = false;
    
    const expectedSeconds = clipInfo.offsetInClip / 1000;
    const actualSeconds = video.currentTime;
    const driftMs = Math.abs(actualSeconds - expectedSeconds) * 1000;
    
    if (driftMs > VIDEO_SYNC_THRESHOLD_MS) {
      console.log('[CanvasPlaybackEngine] 视频同步校正:', driftMs.toFixed(1), 'ms');
      video.currentTime = expectedSeconds;
    }
  }
  
  // ========== 私有方法 - 渲染 ==========
  
  /**
   * 渲染当前帧
   * 
   * 核心逻辑：
   * 1. 使用 displayClip 而不是 currentClip 决定显示内容
   * 2. 空白区域（displayMode === 'nearest'）不触发 buffering 状态
   * 3. 资源未加载时显示黑屏，不显示 loading 动画
   */
  private renderCurrentFrame(): void {
    if (this.isDestroyed) return;
    if (!this.isInitialized) return;
    if (!this.canvas) return;
    if (this.renderer.width === 0 || this.renderer.height === 0) return;
    
    const displayClip = this.state.displayClip;
    const isExactMode = this.state.displayMode === 'exact';
    
    // 无可显示片段
    if (!displayClip) {
      this.renderer.renderEmpty('添加素材到轨道开始预览');
      this.state.isBuffering = false;
      this.state.currentResourceLevel = 'none';
      return;
    }
    
    // 获取最佳可用资源
    const resource = this.assetManager.getBestAvailable(displayClip.id);
    this.state.currentResourceLevel = resource.level;
    
    switch (resource.level) {
      case 'source':
      case 'proxy':
        // 视频帧
        if (resource.video) {
          // 在非播放状态下，确保视频 seek 到正确位置
          if (!this.state.isPlaying && displayClip.assetType === 'video' && resource.video.readyState >= 1) {
            const targetSeconds = this.state.displayOffsetInClip / 1000;
            const currentSeconds = resource.video.currentTime;
            const duration = resource.video.duration || 0;
            
            // 只有差异大于阈值且视频时长有效时才 seek
            if (Math.abs(currentSeconds - targetSeconds) > 0.05 && duration > 0 && isFinite(duration)) {
              // 需要 seek：异步 seek 并等待帧就绪后再渲染
              this.assetManager.seekVideoAndWait(displayClip.id, targetSeconds).then((success) => {
                if (!this.isDestroyed && success) {
                  // seek 完成后重新渲染（此时不会再进入这个分支，因为时间差 < 0.05）
                  this.renderer.renderVideoFrame(resource.video!);
                  this.notifyStateChange();
                }
              });
              // 当前渲染暂时用现有帧（可能是旧帧，但马上会被更新）
              this.renderer.renderVideoFrame(resource.video);
              this.state.isBuffering = false;
              return; // 提前返回，等待异步 seek 完成后再渲染正确帧
            }
          }
          
          this.renderer.renderVideoFrame(resource.video);
          // 只有在精确模式下播放且视频未完全就绪时才 buffering
          this.state.isBuffering = isExactMode && this.state.isPlaying && resource.video.readyState < 3;
        }
        break;
        
      case 'thumbnail':
        // 缩略图（回退方案）
        if (resource.image) {
          this.renderer.renderImage(resource.image);
        } else if (resource.bitmap) {
          this.renderer.renderImage(resource.bitmap);
        }
        // 精确模式下如果是视频，主动请求更高层级资源
        if (isExactMode && displayClip.assetType === 'video') {
          this.assetManager.requestLoad(displayClip.id, 'proxy');
        }
        // 只有在精确模式下播放视频时才标记 buffering
        // 空白区域（nearest 模式）不触发 buffering
        this.state.isBuffering = isExactMode && 
                                  this.state.isPlaying && 
                                  displayClip.assetType === 'video';
        break;
        
      case 'none':
        // 没有可用资源，渲染黑屏（不显示 loading spinner）
        // 专业剪辑软件的做法：不显示 loading，而是显示黑屏
        this.renderer.renderEmpty('');
        // 只有在精确模式下才标记 buffering
        this.state.isBuffering = isExactMode;
        // 请求加载（后台进行，不阻塞渲染）
        this.assetManager.requestLoad(displayClip.id, 'thumbnail');
        break;
    }
  }
  
  // ========== 私有方法 - 回调 ==========
  
  /**
   * 更新当前片段和显示片段
   * 
   * - currentClip: 播放头实际所在的片段（可能为 null）
   * - displayClip: 当前应显示的片段（除非没有片段，否则不为 null）
   * - displayOffsetInClip: 应该显示的片段内时间点（毫秒）
   */
  private updateCurrentClip(): void {
    const clipInfo = this.timeline.getClipAtTime(this.state.currentTimeMs);
    
    if (clipInfo) {
      // 播放头在片段内
      this.state.currentClip = clipInfo.clip;
      this.state.currentClipIndex = clipInfo.clipIndex;
      this.state.displayClip = clipInfo.clip;
      this.state.displayClipIndex = clipInfo.clipIndex;
      this.state.displayMode = 'exact';
      this.state.displayOffsetInClip = clipInfo.offsetInClip;  // 保存片段内偏移
    } else {
      // 播放头在空白区域
      this.state.currentClip = null;
      this.state.currentClipIndex = -1;
      
      // 获取最近片段用于显示
      const nearestInfo = this.timeline.getNearestClip(this.state.currentTimeMs);
      if (nearestInfo) {
        this.state.displayClip = nearestInfo.clip;
        this.state.displayClipIndex = nearestInfo.clipIndex;
        this.state.displayMode = 'nearest';
        this.state.displayOffsetInClip = nearestInfo.offsetInClip;  // 关键：保存边缘帧位置
        
        // 预加载最近片段的资源
        this.assetManager.prioritize(nearestInfo.clip.id);
      } else {
        this.state.displayClip = null;
        this.state.displayClipIndex = -1;
        this.state.displayMode = 'exact';
        this.state.displayOffsetInClip = 0;
      }
    }
  }
  
  private onAssetReady(clipId: string, level: AssetLevel): void {
    // 更新统计
    const stats = this.assetManager.getLoadedCount();
    this.state.loadedThumbnails = stats.thumbnail;
    this.state.loadedProxies = stats.proxy;
    
    // 如果是当前显示片段，立即渲染
    const isDisplayClip = clipId === this.state.displayClip?.id;
    const isCurrentClip = clipId === this.state.currentClip?.id;
    
    if (isDisplayClip) {
      // 资源就绪后，若处于暂停状态，补一次 seek 并等待帧就绪后再渲染
      if (!this.state.isPlaying && this.state.displayClip?.assetType === 'video' && level !== 'thumbnail') {
        const targetSeconds = this.state.displayOffsetInClip / 1000;
        // 使用异步 seek 并等待帧就绪
        this.assetManager.seekVideoAndWait(clipId, targetSeconds).then((success) => {
          if (!this.isDestroyed) {
            this.renderCurrentFrame();
            this.notifyStateChange();
          }
        });
      } else {
        this.renderCurrentFrame();
      }
    }
    
    // 如果是当前播放片段（精确模式），且视频加载完成，开始播放
    if (isCurrentClip && level !== 'thumbnail' && this.state.isPlaying && this.state.currentClip?.assetType === 'video') {
      const clipStartMs = this.state.currentClip.startTime / MICROSECONDS_PER_MS;
      const offsetInClipMs = this.state.currentTimeMs - clipStartMs;
      const offsetSeconds = Math.max(0, offsetInClipMs / 1000);
      
      const video = this.assetManager.getVideoElement(clipId);
      if (video) {
        video.currentTime = offsetSeconds;
        // 同步音频状态
        video.muted = this.state.isMuted;
        video.volume = this.state.volume;
        video.play().catch(() => {});
      }
    }
    
    this.notifyStateChange();
  }
  
  private onAssetError(clipId: string, error: Error): void {
    console.error('[CanvasPlaybackEngine] 资源加载错误:', clipId, error);
    
    if (clipId === this.state.currentClip?.id) {
      this.state.error = `资源加载失败: ${error.message}`;
      this.notifyStateChange();
    }
  }
  
  private notifyStateChange(): void {
    const state = this.getState();
    
    for (const callback of this.stateCallbacks) {
      try {
        callback(state);
      } catch (error) {
        console.error('[CanvasPlaybackEngine] 状态回调错误:', error);
      }
    }
  }
  
}

/**
 * 工厂函数
 */
export function createCanvasPlaybackEngine(config?: CanvasPlaybackEngineConfig): CanvasPlaybackEngine {
  return new CanvasPlaybackEngine(config);
}
