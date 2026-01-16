/**
 * ClockSource - 高精度时钟源
 * 
 * 提供稳定的播放时基，使用 performance.now() + requestAnimationFrame
 * 确保视频播放和时间轴的精确同步
 */

export type FrameCallback = (timeMs: number, deltaMs: number) => void;

export interface ClockSourceState {
  currentTime: number;     // 当前时间（毫秒）
  isRunning: boolean;      // 是否正在运行
  playbackRate: number;    // 播放速率
}

export class ClockSource {
  // ========== 内部状态 ==========
  private _currentTime: number = 0;        // 当前时间（毫秒）
  private _playbackRate: number = 1.0;     // 播放速率
  private _isRunning: boolean = false;     // 是否正在运行
  
  // ========== RAF 控制 ==========
  private rafId: number = 0;
  private lastFrameTime: number = 0;       // 上一帧的 performance.now()
  
  // ========== 回调 ==========
  private frameCallbacks: Set<FrameCallback> = new Set();
  private stateChangeCallbacks: Set<(state: ClockSourceState) => void> = new Set();
  
  // ========== 时间边界 ==========
  private minTime: number = 0;
  private maxTime: number = Infinity;
  
  constructor() {
    this.tick = this.tick.bind(this);
  }
  
  // ========== 公共属性 ==========
  
  get currentTime(): number {
    return this._currentTime;
  }
  
  get isRunning(): boolean {
    return this._isRunning;
  }
  
  get playbackRate(): number {
    return this._playbackRate;
  }
  
  // ========== 公共方法 ==========
  
  /**
   * 开始计时
   */
  start(): void {
    if (this._isRunning) return;
    
    this._isRunning = true;
    this.lastFrameTime = performance.now();
    this.rafId = requestAnimationFrame(this.tick);
    
    this.notifyStateChange();
  }
  
  /**
   * 暂停计时
   */
  pause(): void {
    if (!this._isRunning) return;
    
    this._isRunning = false;
    
    if (this.rafId) {
      cancelAnimationFrame(this.rafId);
      this.rafId = 0;
    }
    
    this.notifyStateChange();
  }
  
  /**
   * 停止并重置
   */
  stop(): void {
    this.pause();
    this._currentTime = 0;
    this.notifyStateChange();
  }
  
  /**
   * 获取当前时间（毫秒）
   */
  getCurrentTime(): number {
    return this._currentTime;
  }
  
  /**
   * 设置当前时间
   */
  setCurrentTime(timeMs: number): void {
    const clampedTime = Math.max(this.minTime, Math.min(this.maxTime, timeMs));
    this._currentTime = clampedTime;
    this.notifyStateChange();
  }
  
  /**
   * 设置播放速率
   */
  setPlaybackRate(rate: number): void {
    if (rate <= 0 || rate > 16) {
      console.warn('[ClockSource] 无效的播放速率:', rate);
      return;
    }
    
    this._playbackRate = rate;
    this.notifyStateChange();
  }
  
  /**
   * 设置时间边界
   */
  setBounds(minTime: number, maxTime: number): void {
    this.minTime = minTime;
    this.maxTime = maxTime;
    
    // 确保当前时间在边界内
    if (this._currentTime < minTime) {
      this._currentTime = minTime;
    } else if (this._currentTime > maxTime) {
      this._currentTime = maxTime;
    }
  }
  
  /**
   * 注册帧回调（每帧调用）
   */
  onFrame(callback: FrameCallback): () => void {
    this.frameCallbacks.add(callback);
    return () => this.frameCallbacks.delete(callback);
  }
  
  /**
   * 注册状态变化回调
   */
  onStateChange(callback: (state: ClockSourceState) => void): () => void {
    this.stateChangeCallbacks.add(callback);
    return () => this.stateChangeCallbacks.delete(callback);
  }
  
  /**
   * 获取当前状态
   */
  getState(): ClockSourceState {
    return {
      currentTime: this._currentTime,
      isRunning: this._isRunning,
      playbackRate: this._playbackRate,
    };
  }
  
  /**
   * 销毁
   */
  destroy(): void {
    this.pause();
    this.frameCallbacks.clear();
    this.stateChangeCallbacks.clear();
  }
  
  // ========== 私有方法 ==========
  
  /**
   * RAF 主循环
   */
  private tick(now: number): void {
    if (!this._isRunning) return;
    
    // 计算时间增量
    const deltaMs = (now - this.lastFrameTime) * this._playbackRate;
    this.lastFrameTime = now;
    
    // 更新时间
    const newTime = this._currentTime + deltaMs;
    
    // 边界检查
    if (newTime >= this.maxTime) {
      this._currentTime = this.maxTime;
      this.pause();
      this.notifyFrameCallbacks(deltaMs);
      return;
    }
    
    this._currentTime = Math.max(this.minTime, newTime);
    
    // 通知帧回调
    this.notifyFrameCallbacks(deltaMs);
    
    // 继续下一帧
    this.rafId = requestAnimationFrame(this.tick);
  }
  
  /**
   * 通知帧回调
   */
  private notifyFrameCallbacks(deltaMs: number): void {
    for (const callback of this.frameCallbacks) {
      try {
        callback(this._currentTime, deltaMs);
      } catch (error) {
        console.error('[ClockSource] 帧回调错误:', error);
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
        console.error('[ClockSource] 状态回调错误:', error);
      }
    }
  }
}

// 导出单例（可选）
let clockSourceInstance: ClockSource | null = null;

export function getClockSource(): ClockSource {
  if (!clockSourceInstance) {
    clockSourceInstance = new ClockSource();
  }
  return clockSourceInstance;
}

export function resetClockSource(): void {
  if (clockSourceInstance) {
    clockSourceInstance.destroy();
    clockSourceInstance = null;
  }
}
