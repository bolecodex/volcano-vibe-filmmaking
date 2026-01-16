/**
 * FrameBuffer - 帧缓冲管理
 * 
 * 维护预解码帧队列，实现：
 * - 快速 seek
 * - 无缝片段切换
 * - 内存优化
 */

import { TimelineClip } from './TimelineController';

// ========== 常量 ==========

const DEFAULT_BUFFER_SIZE = 30;           // 默认缓冲帧数
const DEFAULT_LOOKAHEAD_MS = 2000;        // 默认预加载时长
const MAX_MEMORY_MB = 512;                // 最大内存占用
const FRAME_RATE = 30;                    // 假设帧率
const FRAME_DURATION_MS = 1000 / FRAME_RATE;

// ========== 类型定义 ==========

export interface BufferedFrame {
  timestamp: number;        // 时间戳（毫秒）
  frame: VideoFrame | ImageBitmap | HTMLImageElement;
  clipId: string;
  isKeyframe: boolean;
  size: number;             // 估算内存占用（字节）
}

export interface FrameBufferConfig {
  bufferSizeFrames: number;
  lookAheadMs: number;
  maxMemoryMB: number;
}

export interface FrameBufferStats {
  frameCount: number;
  memoryUsageMB: number;
  oldestTimestamp: number;
  newestTimestamp: number;
  clipsCached: string[];
}

// ========== FrameBuffer ==========

export class FrameBuffer {
  // ========== 配置 ==========
  private config: FrameBufferConfig;
  
  // ========== 帧队列 ==========
  private frames: Map<number, BufferedFrame> = new Map();
  private framesByClip: Map<string, Set<number>> = new Map();
  
  // ========== 内存跟踪 ==========
  private totalMemory: number = 0;
  
  // ========== 解码器引用 ==========
  private decoder: VideoDecoder | null = null;
  private decoderConfig: VideoDecoderConfig | null = null;
  
  constructor(config?: Partial<FrameBufferConfig>) {
    this.config = {
      bufferSizeFrames: config?.bufferSizeFrames ?? DEFAULT_BUFFER_SIZE,
      lookAheadMs: config?.lookAheadMs ?? DEFAULT_LOOKAHEAD_MS,
      maxMemoryMB: config?.maxMemoryMB ?? MAX_MEMORY_MB,
    };
  }
  
  // ========== 公共方法 ==========
  
  /**
   * 添加帧到缓冲
   */
  addFrame(frame: BufferedFrame): void {
    const key = this.getFrameKey(frame.timestamp);
    
    // 如果已存在，先释放旧帧
    if (this.frames.has(key)) {
      this.removeFrame(key);
    }
    
    // 检查内存限制
    while (this.totalMemory + frame.size > this.config.maxMemoryMB * 1024 * 1024) {
      this.evictOldestFrame();
    }
    
    // 添加帧
    this.frames.set(key, frame);
    this.totalMemory += frame.size;
    
    // 更新片段索引
    if (!this.framesByClip.has(frame.clipId)) {
      this.framesByClip.set(frame.clipId, new Set());
    }
    this.framesByClip.get(frame.clipId)!.add(key);
  }
  
  /**
   * 获取指定时间戳的帧
   */
  getFrame(timestampMs: number): BufferedFrame | null {
    const key = this.getFrameKey(timestampMs);
    return this.frames.get(key) || null;
  }
  
  /**
   * 获取最近的帧（向前查找）
   */
  getNearestFrame(timestampMs: number): BufferedFrame | null {
    const key = this.getFrameKey(timestampMs);
    
    // 精确匹配
    if (this.frames.has(key)) {
      return this.frames.get(key)!;
    }
    
    // 向前查找最近的帧
    let nearestKey = -1;
    let nearestDiff = Infinity;
    
    for (const [frameKey, frame] of this.frames) {
      const diff = timestampMs - frame.timestamp;
      if (diff >= 0 && diff < nearestDiff) {
        nearestDiff = diff;
        nearestKey = frameKey;
      }
    }
    
    return nearestKey >= 0 ? this.frames.get(nearestKey)! : null;
  }
  
  /**
   * 获取最近的关键帧
   */
  getNearestKeyframe(timestampMs: number): BufferedFrame | null {
    let nearestKeyframe: BufferedFrame | null = null;
    let nearestDiff = Infinity;
    
    for (const frame of this.frames.values()) {
      if (!frame.isKeyframe) continue;
      
      const diff = timestampMs - frame.timestamp;
      if (diff >= 0 && diff < nearestDiff) {
        nearestDiff = diff;
        nearestKeyframe = frame;
      }
    }
    
    return nearestKeyframe;
  }
  
  /**
   * 检查时间戳是否有帧
   */
  hasFrame(timestampMs: number): boolean {
    const key = this.getFrameKey(timestampMs);
    return this.frames.has(key);
  }
  
  /**
   * 获取片段的所有缓存帧
   */
  getClipFrames(clipId: string): BufferedFrame[] {
    const keys = this.framesByClip.get(clipId);
    if (!keys) return [];
    
    const frames: BufferedFrame[] = [];
    for (const key of keys) {
      const frame = this.frames.get(key);
      if (frame) frames.push(frame);
    }
    
    return frames.sort((a, b) => a.timestamp - b.timestamp);
  }
  
  /**
   * 预加载片段
   */
  async preloadClip(
    clip: TimelineClip, 
    startOffsetMs: number = 0,
    endOffsetMs?: number
  ): Promise<number> {
    // 此方法需要与外部解码器配合使用
    // 这里只提供接口定义，实际解码逻辑在 PlaybackEngine 中
    console.log('[FrameBuffer] 预加载片段:', clip.id, 'from', startOffsetMs);
    return 0;
  }
  
  /**
   * 清理指定时间之前的帧
   */
  pruneFramesBefore(timestampMs: number): number {
    let prunedCount = 0;
    const keysToRemove: number[] = [];
    
    for (const [key, frame] of this.frames) {
      if (frame.timestamp < timestampMs) {
        keysToRemove.push(key);
      }
    }
    
    for (const key of keysToRemove) {
      this.removeFrame(key);
      prunedCount++;
    }
    
    return prunedCount;
  }
  
  /**
   * 清理指定片段的帧
   */
  pruneClipFrames(clipId: string): number {
    const keys = this.framesByClip.get(clipId);
    if (!keys) return 0;
    
    let prunedCount = 0;
    for (const key of keys) {
      this.removeFrame(key);
      prunedCount++;
    }
    
    this.framesByClip.delete(clipId);
    return prunedCount;
  }
  
  /**
   * 清除所有帧
   */
  clear(): void {
    // 释放所有 VideoFrame
    for (const frame of this.frames.values()) {
      this.releaseFrame(frame);
    }
    
    this.frames.clear();
    this.framesByClip.clear();
    this.totalMemory = 0;
  }
  
  /**
   * 获取统计信息
   */
  getStats(): FrameBufferStats {
    let oldest = Infinity;
    let newest = -Infinity;
    
    for (const frame of this.frames.values()) {
      if (frame.timestamp < oldest) oldest = frame.timestamp;
      if (frame.timestamp > newest) newest = frame.timestamp;
    }
    
    return {
      frameCount: this.frames.size,
      memoryUsageMB: this.totalMemory / (1024 * 1024),
      oldestTimestamp: oldest === Infinity ? 0 : oldest,
      newestTimestamp: newest === -Infinity ? 0 : newest,
      clipsCached: Array.from(this.framesByClip.keys()),
    };
  }
  
  /**
   * 设置解码器（用于硬件加速解码）
   */
  setDecoder(decoder: VideoDecoder, config: VideoDecoderConfig): void {
    this.decoder = decoder;
    this.decoderConfig = config;
  }
  
  /**
   * 销毁
   */
  destroy(): void {
    this.clear();
    this.decoder = null;
    this.decoderConfig = null;
  }
  
  // ========== 私有方法 ==========
  
  /**
   * 计算帧的键（基于帧对齐的时间戳）
   */
  private getFrameKey(timestampMs: number): number {
    return Math.floor(timestampMs / FRAME_DURATION_MS);
  }
  
  /**
   * 移除帧
   */
  private removeFrame(key: number): void {
    const frame = this.frames.get(key);
    if (!frame) return;
    
    // 释放帧资源
    this.releaseFrame(frame);
    
    // 从主映射移除
    this.frames.delete(key);
    this.totalMemory -= frame.size;
    
    // 从片段索引移除
    const clipFrames = this.framesByClip.get(frame.clipId);
    if (clipFrames) {
      clipFrames.delete(key);
      if (clipFrames.size === 0) {
        this.framesByClip.delete(frame.clipId);
      }
    }
  }
  
  /**
   * 释放帧资源
   */
  private releaseFrame(bufferedFrame: BufferedFrame): void {
    const frame = bufferedFrame.frame;
    
    if (frame instanceof VideoFrame) {
      frame.close();
    } else if (frame instanceof ImageBitmap) {
      frame.close();
    }
    // HTMLImageElement 不需要手动释放
  }
  
  /**
   * 驱逐最旧的帧
   */
  private evictOldestFrame(): void {
    let oldestKey = -1;
    let oldestTimestamp = Infinity;
    
    for (const [key, frame] of this.frames) {
      if (frame.timestamp < oldestTimestamp) {
        oldestTimestamp = frame.timestamp;
        oldestKey = key;
      }
    }
    
    if (oldestKey >= 0) {
      this.removeFrame(oldestKey);
    }
  }
  
  /**
   * 估算帧内存大小
   */
  static estimateFrameSize(width: number, height: number): number {
    // RGBA 格式：4 字节/像素
    return width * height * 4;
  }
}

// 导出工厂函数
export function createFrameBuffer(config?: Partial<FrameBufferConfig>): FrameBuffer {
  return new FrameBuffer(config);
}
