/**
 * MasterClock - 高精度主时钟
 * 
 * 设计原则：
 * 1. 单一时间源 - 所有播放逻辑都从这里获取时间
 * 2. 使用 performance.now() + RAF 确保高精度
 * 3. 不依赖任何外部状态（如 video.currentTime）
 * 4. 支持播放速率调整
 */

export type TickCallback = (currentTimeMs: number, deltaMs: number) => void;
export type BoundaryCallback = () => void;

export interface MasterClockConfig {
  onTick: TickCallback;
  onBoundaryReached?: BoundaryCallback;
  initialTimeMs?: number;
  playbackRate?: number;
}

export interface MasterClockState {
  currentTimeMs: number;
  isRunning: boolean;
  playbackRate: number;
}

export class MasterClock {
  // ========== 状态 ==========
  private _currentTimeMs: number = 0;
  private _isRunning: boolean = false;
  private _playbackRate: number = 1.0;
  
  // ========== 时间边界 ==========
  private _minTimeMs: number = 0;
  private _maxTimeMs: number = Infinity;
  
  // ========== RAF 控制 ==========
  private rafId: number = 0;
  private lastFrameTime: number = 0;
  
  // ========== 回调 ==========
  private onTick: TickCallback;
  private onBoundaryReached?: BoundaryCallback;
  
  constructor(config: MasterClockConfig) {
    this.onTick = config.onTick;
    this.onBoundaryReached = config.onBoundaryReached;
    this._currentTimeMs = config.initialTimeMs ?? 0;
    this._playbackRate = config.playbackRate ?? 1.0;
    
    // 绑定 this
    this.tick = this.tick.bind(this);
  }
  
  // ========== 公共属性 ==========
  
  get currentTimeMs(): number {
    return this._currentTimeMs;
  }
  
  get isRunning(): boolean {
    return this._isRunning;
  }
  
  get playbackRate(): number {
    return this._playbackRate;
  }
  
  get minTimeMs(): number {
    return this._minTimeMs;
  }
  
  get maxTimeMs(): number {
    return this._maxTimeMs;
  }
  
  // ========== 公共方法 ==========
  
  /**
   * 开始计时
   */
  start(): void {
    if (this._isRunning) return;
    
    // 如果在末尾，从头开始
    if (this._currentTimeMs >= this._maxTimeMs - 10) {
      this._currentTimeMs = this._minTimeMs;
    }
    
    this._isRunning = true;
    this.lastFrameTime = performance.now();
    this.rafId = requestAnimationFrame(this.tick);
    
    console.log('[MasterClock] 启动，当前时间:', this._currentTimeMs.toFixed(2), 'ms');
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
    
    console.log('[MasterClock] 暂停，当前时间:', this._currentTimeMs.toFixed(2), 'ms');
  }
  
  /**
   * 停止并重置
   */
  stop(): void {
    this.pause();
    this._currentTimeMs = this._minTimeMs;
    console.log('[MasterClock] 停止');
  }
  
  /**
   * 跳转到指定时间
   */
  seekTo(timeMs: number): void {
    const clampedTime = Math.max(this._minTimeMs, Math.min(this._maxTimeMs, timeMs));
    this._currentTimeMs = clampedTime;
    
    // 如果正在运行，重置帧时间以避免时间跳跃
    if (this._isRunning) {
      this.lastFrameTime = performance.now();
    }
    
    // 立即通知一次（用于 seek 时的 UI 更新）
    this.onTick(this._currentTimeMs, 0);
  }
  
  /**
   * 设置播放速率
   */
  setPlaybackRate(rate: number): void {
    if (rate <= 0 || rate > 16) {
      console.warn('[MasterClock] 无效的播放速率:', rate);
      return;
    }
    this._playbackRate = rate;
  }
  
  /**
   * 设置时间边界
   */
  setBounds(minMs: number, maxMs: number): void {
    this._minTimeMs = minMs;
    this._maxTimeMs = maxMs;
    
    // 确保当前时间在边界内
    if (this._currentTimeMs < minMs) {
      this._currentTimeMs = minMs;
    } else if (this._currentTimeMs > maxMs) {
      this._currentTimeMs = maxMs;
    }
  }
  
  /**
   * 获取当前状态
   */
  getState(): MasterClockState {
    return {
      currentTimeMs: this._currentTimeMs,
      isRunning: this._isRunning,
      playbackRate: this._playbackRate,
    };
  }
  
  /**
   * 销毁
   */
  destroy(): void {
    this.pause();
    console.log('[MasterClock] 销毁');
  }
  
  // ========== 私有方法 ==========
  
  /**
   * RAF 主循环
   */
  private tick(now: number): void {
    if (!this._isRunning) return;
    
    // 计算时间增量
    const rawDeltaMs = now - this.lastFrameTime;
    const deltaMs = rawDeltaMs * this._playbackRate;
    this.lastFrameTime = now;
    
    // 更新时间
    const newTime = this._currentTimeMs + deltaMs;
    
    // 边界检查 - 到达末尾
    if (newTime >= this._maxTimeMs) {
      this._currentTimeMs = this._maxTimeMs;
      this._isRunning = false;
      
      if (this.rafId) {
        cancelAnimationFrame(this.rafId);
        this.rafId = 0;
      }
      
      // 最后一次 tick
      this.onTick(this._currentTimeMs, deltaMs);
      
      // 通知边界到达
      this.onBoundaryReached?.();
      
      console.log('[MasterClock] 到达末尾');
      return;
    }
    
    // 更新当前时间
    this._currentTimeMs = Math.max(this._minTimeMs, newTime);
    
    // 通知回调
    this.onTick(this._currentTimeMs, deltaMs);
    
    // 继续下一帧
    this.rafId = requestAnimationFrame(this.tick);
  }
}

/**
 * 工厂函数
 */
export function createMasterClock(config: MasterClockConfig): MasterClock {
  return new MasterClock(config);
}
