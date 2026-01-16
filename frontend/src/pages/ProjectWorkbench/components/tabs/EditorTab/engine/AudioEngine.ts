/**
 * AudioEngine - 音频引擎
 * 
 * 使用 Web Audio API 实现：
 * - 精确音视频同步
 * - 音量控制
 * - 静音切换
 * - 多音频源管理
 */

// ========== 类型定义 ==========

export interface AudioSource {
  id: string;
  url: string;
  buffer: AudioBuffer | null;
  startTime: number;        // 时间轴上的开始时间（毫秒）
  duration: number;         // 持续时间（毫秒）
  volume: number;           // 音量 0-1
  inPoint: number;          // 素材内入点（毫秒）
}

export interface AudioEngineState {
  isPlaying: boolean;
  currentTime: number;      // 毫秒
  volume: number;
  isMuted: boolean;
}

export type StateChangeCallback = (state: AudioEngineState) => void;

// ========== AudioEngine ==========

export class AudioEngine {
  // ========== Web Audio 组件 ==========
  private audioContext: AudioContext | null = null;
  private masterGain: GainNode | null = null;
  
  // ========== 音频源管理 ==========
  private sources: Map<string, AudioSource> = new Map();
  private activeNodes: Map<string, AudioBufferSourceNode> = new Map();
  private sourceGains: Map<string, GainNode> = new Map();
  
  // ========== 状态 ==========
  private _isPlaying: boolean = false;
  private _currentTime: number = 0;
  private _volume: number = 1.0;
  private _isMuted: boolean = false;
  private startContextTime: number = 0;
  private startPlaybackTime: number = 0;
  
  // ========== 回调 ==========
  private stateChangeCallbacks: Set<StateChangeCallback> = new Set();
  
  // ========== 缓存 ==========
  private bufferCache: Map<string, AudioBuffer> = new Map();
  
  constructor() {
    this.initAudioContext();
  }
  
  // ========== 初始化 ==========
  
  private initAudioContext(): void {
    try {
      this.audioContext = new (window.AudioContext || (window as any).webkitAudioContext)();
      this.masterGain = this.audioContext.createGain();
      this.masterGain.connect(this.audioContext.destination);
      console.log('[AudioEngine] 初始化成功');
    } catch (error) {
      console.error('[AudioEngine] 初始化失败:', error);
    }
  }
  
  /**
   * 确保 AudioContext 处于运行状态
   */
  async ensureResumed(): Promise<void> {
    if (this.audioContext && this.audioContext.state === 'suspended') {
      await this.audioContext.resume();
    }
  }
  
  // ========== 公共属性 ==========
  
  get isPlaying(): boolean {
    return this._isPlaying;
  }
  
  get currentTime(): number {
    if (!this._isPlaying || !this.audioContext) {
      return this._currentTime;
    }
    return this.startPlaybackTime + 
           (this.audioContext.currentTime - this.startContextTime) * 1000;
  }
  
  get volume(): number {
    return this._volume;
  }
  
  get isMuted(): boolean {
    return this._isMuted;
  }
  
  // ========== 音频加载 ==========
  
  /**
   * 加载音频文件
   */
  async loadAudio(url: string): Promise<AudioBuffer | null> {
    if (!this.audioContext) {
      console.error('[AudioEngine] AudioContext 未初始化');
      return null;
    }
    
    // 检查缓存
    if (this.bufferCache.has(url)) {
      return this.bufferCache.get(url)!;
    }
    
    try {
      const response = await fetch(url);
      const arrayBuffer = await response.arrayBuffer();
      const audioBuffer = await this.audioContext.decodeAudioData(arrayBuffer);
      
      // 缓存
      this.bufferCache.set(url, audioBuffer);
      
      console.log('[AudioEngine] 音频加载成功:', url);
      return audioBuffer;
    } catch (error) {
      console.error('[AudioEngine] 音频加载失败:', url, error);
      return null;
    }
  }
  
  /**
   * 注册音频源
   */
  async registerSource(source: Omit<AudioSource, 'buffer'>): Promise<boolean> {
    const buffer = await this.loadAudio(source.url);
    
    this.sources.set(source.id, {
      ...source,
      buffer,
    });
    
    return buffer !== null;
  }
  
  /**
   * 移除音频源
   */
  removeSource(id: string): void {
    this.stopSource(id);
    this.sources.delete(id);
  }
  
  /**
   * 清除所有音频源
   */
  clearSources(): void {
    this.stop();
    this.sources.clear();
    this.bufferCache.clear();
  }
  
  // ========== 播放控制 ==========
  
  /**
   * 从指定时间开始播放
   */
  async playAt(timeMs: number): Promise<void> {
    if (!this.audioContext || !this.masterGain) {
      console.error('[AudioEngine] AudioContext 未初始化');
      return;
    }
    
    await this.ensureResumed();
    
    // 停止当前播放
    this.stopAllNodes();
    
    this._currentTime = timeMs;
    this.startContextTime = this.audioContext.currentTime;
    this.startPlaybackTime = timeMs;
    
    // 找出需要播放的音频源
    for (const [id, source] of this.sources) {
      if (!source.buffer) continue;
      
      const sourceEnd = source.startTime + source.duration;
      
      // 检查是否在播放范围内
      if (timeMs >= source.startTime && timeMs < sourceEnd) {
        // 计算在音频内的偏移
        const offsetInSource = source.inPoint + (timeMs - source.startTime);
        const offsetSeconds = offsetInSource / 1000;
        
        this.playSource(id, source, offsetSeconds);
      } else if (timeMs < source.startTime) {
        // 延迟播放
        const delayMs = source.startTime - timeMs;
        const delaySeconds = delayMs / 1000;
        
        this.playSourceDelayed(id, source, delaySeconds);
      }
    }
    
    this._isPlaying = true;
    this.notifyStateChange();
  }
  
  /**
   * 播放单个音频源
   */
  private playSource(
    id: string, 
    source: AudioSource, 
    offsetSeconds: number
  ): void {
    if (!this.audioContext || !this.masterGain || !source.buffer) return;
    
    // 创建音频节点
    const bufferSource = this.audioContext.createBufferSource();
    bufferSource.buffer = source.buffer;
    
    // 创建增益节点（用于单独音量控制）
    const gainNode = this.audioContext.createGain();
    gainNode.gain.value = source.volume;
    
    // 连接节点
    bufferSource.connect(gainNode);
    gainNode.connect(this.masterGain);
    
    // 开始播放
    const durationSeconds = (source.duration - (offsetSeconds * 1000 - source.inPoint)) / 1000;
    bufferSource.start(0, offsetSeconds, durationSeconds);
    
    // 保存引用
    this.activeNodes.set(id, bufferSource);
    this.sourceGains.set(id, gainNode);
    
    // 播放结束回调
    bufferSource.onended = () => {
      this.activeNodes.delete(id);
      this.sourceGains.delete(id);
    };
  }
  
  /**
   * 延迟播放音频源
   */
  private playSourceDelayed(
    id: string, 
    source: AudioSource, 
    delaySeconds: number
  ): void {
    if (!this.audioContext || !this.masterGain || !source.buffer) return;
    
    // 创建音频节点
    const bufferSource = this.audioContext.createBufferSource();
    bufferSource.buffer = source.buffer;
    
    // 创建增益节点
    const gainNode = this.audioContext.createGain();
    gainNode.gain.value = source.volume;
    
    // 连接节点
    bufferSource.connect(gainNode);
    gainNode.connect(this.masterGain);
    
    // 延迟开始
    const startAt = this.audioContext.currentTime + delaySeconds;
    const offsetSeconds = source.inPoint / 1000;
    const durationSeconds = source.duration / 1000;
    bufferSource.start(startAt, offsetSeconds, durationSeconds);
    
    // 保存引用
    this.activeNodes.set(id, bufferSource);
    this.sourceGains.set(id, gainNode);
    
    // 播放结束回调
    bufferSource.onended = () => {
      this.activeNodes.delete(id);
      this.sourceGains.delete(id);
    };
  }
  
  /**
   * 暂停
   */
  pause(): void {
    if (!this._isPlaying) return;
    
    this._currentTime = this.currentTime;
    this._isPlaying = false;
    
    this.stopAllNodes();
    this.notifyStateChange();
  }
  
  /**
   * 停止
   */
  stop(): void {
    this._currentTime = 0;
    this._isPlaying = false;
    
    this.stopAllNodes();
    this.notifyStateChange();
  }
  
  /**
   * 跳转
   */
  async seekTo(timeMs: number): Promise<void> {
    const wasPlaying = this._isPlaying;
    
    if (wasPlaying) {
      await this.playAt(timeMs);
    } else {
      this._currentTime = timeMs;
      this.notifyStateChange();
    }
  }
  
  /**
   * 停止指定音频源
   */
  private stopSource(id: string): void {
    const node = this.activeNodes.get(id);
    if (node) {
      try {
        node.stop();
      } catch {}
      this.activeNodes.delete(id);
    }
    
    const gain = this.sourceGains.get(id);
    if (gain) {
      gain.disconnect();
      this.sourceGains.delete(id);
    }
  }
  
  /**
   * 停止所有音频节点
   */
  private stopAllNodes(): void {
    for (const [id] of this.activeNodes) {
      this.stopSource(id);
    }
  }
  
  // ========== 音量控制 ==========
  
  /**
   * 设置主音量
   */
  setVolume(volume: number): void {
    this._volume = Math.max(0, Math.min(1, volume));
    
    if (this.masterGain) {
      this.masterGain.gain.value = this._isMuted ? 0 : this._volume;
    }
    
    this.notifyStateChange();
  }
  
  /**
   * 设置静音
   */
  setMute(muted: boolean): void {
    this._isMuted = muted;
    
    if (this.masterGain) {
      this.masterGain.gain.value = muted ? 0 : this._volume;
    }
    
    this.notifyStateChange();
  }
  
  /**
   * 切换静音
   */
  toggleMute(): void {
    this.setMute(!this._isMuted);
  }
  
  /**
   * 设置单个音频源音量
   */
  setSourceVolume(id: string, volume: number): void {
    const source = this.sources.get(id);
    if (source) {
      source.volume = Math.max(0, Math.min(1, volume));
    }
    
    const gain = this.sourceGains.get(id);
    if (gain) {
      gain.gain.value = volume;
    }
  }
  
  // ========== 同步 ==========
  
  /**
   * 获取当前播放时间
   */
  getCurrentTime(): number {
    return this.currentTime;
  }
  
  /**
   * 与外部时间同步
   */
  syncTo(timeMs: number): void {
    if (!this._isPlaying) return;
    
    const drift = Math.abs(this.currentTime - timeMs);
    
    // 如果偏差超过 50ms，重新同步
    if (drift > 50) {
      console.log('[AudioEngine] 同步校正:', drift.toFixed(1), 'ms');
      this.playAt(timeMs);
    }
  }
  
  // ========== 状态回调 ==========
  
  /**
   * 获取当前状态
   */
  getState(): AudioEngineState {
    return {
      isPlaying: this._isPlaying,
      currentTime: this.currentTime,
      volume: this._volume,
      isMuted: this._isMuted,
    };
  }
  
  /**
   * 注册状态变化回调
   */
  onStateChange(callback: StateChangeCallback): () => void {
    this.stateChangeCallbacks.add(callback);
    return () => this.stateChangeCallbacks.delete(callback);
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
        console.error('[AudioEngine] 状态回调错误:', error);
      }
    }
  }
  
  // ========== 销毁 ==========
  
  /**
   * 销毁
   */
  destroy(): void {
    this.stop();
    this.clearSources();
    
    if (this.audioContext) {
      this.audioContext.close();
      this.audioContext = null;
    }
    
    this.masterGain = null;
    this.stateChangeCallbacks.clear();
  }
}

// 导出工厂函数
export function createAudioEngine(): AudioEngine {
  return new AudioEngine();
}
