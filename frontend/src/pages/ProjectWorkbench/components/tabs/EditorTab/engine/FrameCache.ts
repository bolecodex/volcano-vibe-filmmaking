/**
 * FrameCache - 帧级缓存 (专业级)
 * 
 * 核心职责：
 * 1. 缓存已解码的视频帧（ImageBitmap）
 * 2. 基于 LRU 策略淘汰
 * 3. 提供快速帧查找
 * 4. 支持预解码帧范围
 * 
 * 使用场景：
 * - 暂停时快速显示当前帧
 * - Seek 时快速显示最近的缓存帧
 * - 倒放时使用缓存帧
 */

// ========== 常量 ==========
const DEFAULT_MAX_FRAMES = 300;  // 约 10 秒 @ 30fps
const FRAME_DURATION_MS = 1000 / 30;

// ========== 类型 ==========

interface CachedFrame {
  clipId: string;
  frameIndex: number;      // 帧在片段内的索引
  timeMs: number;          // 时间轴绝对时间
  bitmap: ImageBitmap;
  lastAccess: number;
}

// ========== FrameCache ==========

export class FrameCache {
  private cache: Map<string, CachedFrame> = new Map();
  private maxFrames: number;
  private isDestroyed: boolean = false;
  
  constructor(maxFrames: number = DEFAULT_MAX_FRAMES) {
    this.maxFrames = maxFrames;
    console.log('[FrameCache] 初始化，最大帧数:', maxFrames);
  }
  
  // ========== 缓存操作 ==========
  
  /**
   * 生成缓存 key
   */
  private makeKey(clipId: string, frameIndex: number): string {
    return `${clipId}:${frameIndex}`;
  }
  
  /**
   * 添加帧到缓存
   */
  put(clipId: string, frameIndex: number, timeMs: number, bitmap: ImageBitmap): void {
    if (this.isDestroyed) return;
    
    const key = this.makeKey(clipId, frameIndex);
    
    // 如果已存在，更新访问时间
    const existing = this.cache.get(key);
    if (existing) {
      existing.lastAccess = Date.now();
      return;
    }
    
    // 淘汰旧帧
    while (this.cache.size >= this.maxFrames) {
      this.evictLRU();
    }
    
    this.cache.set(key, {
      clipId,
      frameIndex,
      timeMs,
      bitmap,
      lastAccess: Date.now(),
    });
  }
  
  /**
   * 获取缓存的帧
   */
  get(clipId: string, frameIndex: number): ImageBitmap | null {
    const key = this.makeKey(clipId, frameIndex);
    const frame = this.cache.get(key);
    
    if (frame) {
      frame.lastAccess = Date.now();
      return frame.bitmap;
    }
    
    return null;
  }
  
  /**
   * 检查帧是否已缓存
   */
  has(clipId: string, frameIndex: number): boolean {
    return this.cache.has(this.makeKey(clipId, frameIndex));
  }
  
  /**
   * 获取时间附近的缓存帧
   */
  getNearest(clipId: string, targetFrameIndex: number): CachedFrame | null {
    let nearest: CachedFrame | null = null;
    let minDistance = Infinity;
    
    for (const frame of this.cache.values()) {
      if (frame.clipId !== clipId) continue;
      
      const distance = Math.abs(frame.frameIndex - targetFrameIndex);
      if (distance < minDistance) {
        minDistance = distance;
        nearest = frame;
      }
    }
    
    if (nearest) {
      nearest.lastAccess = Date.now();
    }
    
    return nearest;
  }
  
  /**
   * 获取时间点附近的帧
   */
  getNearestByTime(clipId: string, targetTimeMs: number): CachedFrame | null {
    let nearest: CachedFrame | null = null;
    let minDistance = Infinity;
    
    for (const frame of this.cache.values()) {
      if (frame.clipId !== clipId) continue;
      
      const distance = Math.abs(frame.timeMs - targetTimeMs);
      if (distance < minDistance) {
        minDistance = distance;
        nearest = frame;
      }
    }
    
    if (nearest) {
      nearest.lastAccess = Date.now();
    }
    
    return nearest;
  }
  
  /**
   * 获取片段的所有缓存帧索引
   */
  getFrameIndices(clipId: string): number[] {
    const indices: number[] = [];
    
    for (const frame of this.cache.values()) {
      if (frame.clipId === clipId) {
        indices.push(frame.frameIndex);
      }
    }
    
    return indices.sort((a, b) => a - b);
  }
  
  /**
   * 从视频中提取并缓存帧
   */
  async captureFrame(
    clipId: string,
    frameIndex: number,
    timeMs: number,
    video: HTMLVideoElement
  ): Promise<ImageBitmap | null> {
    if (this.isDestroyed) return null;
    
    // 检查视频是否可用
    if (video.readyState < 2 || video.videoWidth === 0 || video.videoHeight === 0) {
      return null;
    }
    
    // 检查是否已缓存
    const existing = this.get(clipId, frameIndex);
    if (existing) return existing;
    
    try {
      // 创建 ImageBitmap
      const bitmap = await createImageBitmap(video);
      
      // 添加到缓存
      this.put(clipId, frameIndex, timeMs, bitmap);
      
      return bitmap;
    } catch (error) {
      console.warn('[FrameCache] 捕获帧失败:', error);
      return null;
    }
  }
  
  // ========== 清理 ==========
  
  /**
   * 清除指定片段的缓存
   */
  clearClip(clipId: string): void {
    for (const [key, frame] of this.cache) {
      if (frame.clipId === clipId) {
        frame.bitmap.close();
        this.cache.delete(key);
      }
    }
  }
  
  /**
   * 淘汰最少使用的帧
   */
  private evictLRU(): void {
    let oldest: string | null = null;
    let oldestTime = Infinity;
    
    for (const [key, frame] of this.cache) {
      if (frame.lastAccess < oldestTime) {
        oldestTime = frame.lastAccess;
        oldest = key;
      }
    }
    
    if (oldest) {
      const frame = this.cache.get(oldest);
      frame?.bitmap.close();
      this.cache.delete(oldest);
    }
  }
  
  /**
   * 清空所有缓存
   */
  clear(): void {
    for (const frame of this.cache.values()) {
      frame.bitmap.close();
    }
    this.cache.clear();
  }
  
  /**
   * 销毁
   */
  destroy(): void {
    if (this.isDestroyed) return;
    this.isDestroyed = true;
    
    this.clear();
    console.log('[FrameCache] 销毁');
  }
  
  // ========== 统计 ==========
  
  get size(): number {
    return this.cache.size;
  }
  
  getStats(): { total: number; byClip: Map<string, number> } {
    const byClip = new Map<string, number>();
    
    for (const frame of this.cache.values()) {
      const count = byClip.get(frame.clipId) || 0;
      byClip.set(frame.clipId, count + 1);
    }
    
    return { total: this.cache.size, byClip };
  }
  
  /**
   * 计算帧索引
   */
  static timeToFrameIndex(timeMs: number, frameRate: number = 30): number {
    return Math.floor(timeMs / (1000 / frameRate));
  }
  
  static frameIndexToTime(frameIndex: number, frameRate: number = 30): number {
    return frameIndex * (1000 / frameRate);
  }
}

/**
 * 工厂函数
 */
export function createFrameCache(maxFrames?: number): FrameCache {
  return new FrameCache(maxFrames);
}
