/**
 * TimelineController - 时间轴控制器
 * 
 * 管理多片段播放序列：
 * - 计算当前应该播放哪个片段
 * - 处理片段边界切换
 * - 与外部时间轴状态同步
 */

// 微秒/毫秒常量
const MICROSECONDS_PER_MS = 1000;
const MS_PER_SECOND = 1000;

// ========== 类型定义 ==========

export interface TimelineClip {
  id: string;
  assetId: string;
  assetType: 'image' | 'video';
  startTime: number;        // 微秒
  duration: number;         // 微秒
  thumbnailUrl: string;
  sourceUrl: string;
  shotId: number;
  sceneId: number;
  shotNumber: number;
  hasAudio?: boolean;
  
  // 入出点（可选，用于裁剪）
  inPoint?: number;         // 微秒，素材内的入点
  outPoint?: number;        // 微秒，素材内的出点
  
  // 效果属性
  speed?: number;           // 播放速度倍率
  volume?: number;          // 音量 0-1
}

export interface ClipAtTime {
  clip: TimelineClip;
  clipIndex: number;
  offsetInClip: number;     // 在片段内的偏移（毫秒）
  offsetInSource: number;   // 在原素材内的偏移（毫秒）
}

export interface ClipBoundaryInfo {
  isNear: boolean;
  nextClip: TimelineClip | null;
  timeToEnd: number;        // 距离当前片段结束的时间（毫秒）
}

export type ClipChangeCallback = (
  prevClip: TimelineClip | null,
  nextClip: TimelineClip | null,
  offsetInClip: number
) => void;

// ========== TimelineController ==========

export class TimelineController {
  // ========== 内部状态 ==========
  private clips: TimelineClip[] = [];
  private currentClipIndex: number = -1;
  private totalDurationMs: number = 0;
  
  // ========== 回调 ==========
  private clipChangeCallbacks: Set<ClipChangeCallback> = new Set();
  
  constructor() {}
  
  // ========== 公共方法 ==========
  
  /**
   * 设置时间轴数据
   */
  setClips(clips: TimelineClip[]): void {
    // 按 startTime 排序
    this.clips = [...clips].sort((a, b) => a.startTime - b.startTime);
    
    // 计算总时长
    this.calculateTotalDuration();
    
    // 重置当前索引
    this.currentClipIndex = -1;
  }
  
  /**
   * 获取所有片段
   */
  getClips(): TimelineClip[] {
    return this.clips;
  }
  
  /**
   * 获取总时长（毫秒）
   */
  getTotalDuration(): number {
    return this.totalDurationMs;
  }
  
  /**
   * 根据时间获取当前片段
   */
  getClipAtTime(timeMs: number): ClipAtTime | null {
    const timeMicros = timeMs * MICROSECONDS_PER_MS;
    
    for (let i = 0; i < this.clips.length; i++) {
      const clip = this.clips[i];
      const clipEnd = clip.startTime + clip.duration;
      
      if (timeMicros >= clip.startTime && timeMicros < clipEnd) {
        const offsetInClipMicros = timeMicros - clip.startTime;
        const offsetInClipMs = offsetInClipMicros / MICROSECONDS_PER_MS;
        
        // 计算在原素材内的偏移（考虑入点和速度）
        const inPoint = clip.inPoint || 0;
        const speed = clip.speed || 1.0;
        const offsetInSourceMicros = inPoint + (offsetInClipMicros * speed);
        const offsetInSourceMs = offsetInSourceMicros / MICROSECONDS_PER_MS;
        
        return {
          clip,
          clipIndex: i,
          offsetInClip: offsetInClipMs,
          offsetInSource: offsetInSourceMs,
        };
      }
    }
    
    // 如果时间超过最后一个片段，返回最后一个片段的末尾
    if (this.clips.length > 0) {
      const lastClip = this.clips[this.clips.length - 1];
      const lastClipEnd = lastClip.startTime + lastClip.duration;
      
      if (timeMicros >= lastClipEnd) {
        const durationMs = lastClip.duration / MICROSECONDS_PER_MS;
        const inPoint = lastClip.inPoint || 0;
        const speed = lastClip.speed || 1.0;
        const offsetInSourceMs = (inPoint + lastClip.duration * speed) / MICROSECONDS_PER_MS;
        
        return {
          clip: lastClip,
          clipIndex: this.clips.length - 1,
          offsetInClip: durationMs,
          offsetInSource: offsetInSourceMs,
        };
      }
    }
    
    return null;
  }
  
  /**
   * 获取最近片段（用于空白区域预览）
   * 
   * 策略：
   * - 如果时间在第一个片段之前，返回第一个片段
   * - 如果时间在片段之间，返回前一个片段
   * - 如果时间在最后一个片段之后，返回最后一个片段
   * - 如果没有片段，返回 null
   */
  getNearestClip(timeMs: number): ClipAtTime | null {
    if (this.clips.length === 0) {
      return null;
    }
    
    const timeMicros = timeMs * MICROSECONDS_PER_MS;
    
    // 如果时间在第一个片段之前，返回第一个片段
    const firstClip = this.clips[0];
    if (timeMicros < firstClip.startTime) {
      return {
        clip: firstClip,
        clipIndex: 0,
        offsetInClip: 0,
        offsetInSource: (firstClip.inPoint || 0) / MICROSECONDS_PER_MS,
      };
    }
    
    // 查找时间点所在的片段或前一个片段
    for (let i = 0; i < this.clips.length; i++) {
      const clip = this.clips[i];
      const clipEnd = clip.startTime + clip.duration;
      
      // 如果时间在这个片段内，返回这个片段
      if (timeMicros >= clip.startTime && timeMicros < clipEnd) {
        const offsetInClipMicros = timeMicros - clip.startTime;
        const offsetInClipMs = offsetInClipMicros / MICROSECONDS_PER_MS;
        const inPoint = clip.inPoint || 0;
        const speed = clip.speed || 1.0;
        const offsetInSourceMicros = inPoint + (offsetInClipMicros * speed);
        const offsetInSourceMs = offsetInSourceMicros / MICROSECONDS_PER_MS;
        
        return {
          clip,
          clipIndex: i,
          offsetInClip: offsetInClipMs,
          offsetInSource: offsetInSourceMs,
        };
      }
      
      // 如果时间在这个片段之前，返回前一个片段（如果有）
      if (timeMicros < clip.startTime) {
        if (i > 0) {
          const prevClip = this.clips[i - 1];
          const prevClipEnd = prevClip.startTime + prevClip.duration;
          const durationMs = prevClip.duration / MICROSECONDS_PER_MS;
          const inPoint = prevClip.inPoint || 0;
          const speed = prevClip.speed || 1.0;
          const offsetInSourceMs = (inPoint + prevClip.duration * speed) / MICROSECONDS_PER_MS;
          
          return {
            clip: prevClip,
            clipIndex: i - 1,
            offsetInClip: durationMs,
            offsetInSource: offsetInSourceMs,
          };
        }
        // 没有前一个片段，返回第一个片段
        return {
          clip: firstClip,
          clipIndex: 0,
          offsetInClip: 0,
          offsetInSource: (firstClip.inPoint || 0) / MICROSECONDS_PER_MS,
        };
      }
    }
    
    // 如果时间超过最后一个片段，返回最后一个片段
    const lastClip = this.clips[this.clips.length - 1];
    const lastClipEnd = lastClip.startTime + lastClip.duration;
    const durationMs = lastClip.duration / MICROSECONDS_PER_MS;
    const inPoint = lastClip.inPoint || 0;
    const speed = lastClip.speed || 1.0;
    const offsetInSourceMs = (inPoint + lastClip.duration * speed) / MICROSECONDS_PER_MS;
    
    return {
      clip: lastClip,
      clipIndex: this.clips.length - 1,
      offsetInClip: durationMs,
      offsetInSource: offsetInSourceMs,
    };
  }
  
  /**
   * 根据 ID 获取片段
   */
  getClipById(clipId: string): TimelineClip | null {
    return this.clips.find(c => c.id === clipId) || null;
  }
  
  /**
   * 获取片段索引
   */
  getClipIndex(clipId: string): number {
    return this.clips.findIndex(c => c.id === clipId);
  }
  
  /**
   * 获取下一个片段
   */
  getNextClip(currentClipId: string): TimelineClip | null {
    const currentIndex = this.getClipIndex(currentClipId);
    if (currentIndex === -1 || currentIndex >= this.clips.length - 1) {
      return null;
    }
    return this.clips[currentIndex + 1];
  }
  
  /**
   * 获取上一个片段
   */
  getPrevClip(currentClipId: string): TimelineClip | null {
    const currentIndex = this.getClipIndex(currentClipId);
    if (currentIndex <= 0) {
      return null;
    }
    return this.clips[currentIndex - 1];
  }
  
  /**
   * 获取指定范围内的片段
   */
  getClipsInRange(startMs: number, endMs: number): TimelineClip[] {
    const startMicros = startMs * MICROSECONDS_PER_MS;
    const endMicros = endMs * MICROSECONDS_PER_MS;
    
    return this.clips.filter(clip => {
      const clipEnd = clip.startTime + clip.duration;
      return clipEnd > startMicros && clip.startTime < endMicros;
    });
  }
  
  /**
   * 获取指定数量的后续视频片段
   */
  getUpcomingVideoClips(fromClipId: string, count: number): TimelineClip[] {
    const currentIndex = this.getClipIndex(fromClipId);
    if (currentIndex === -1) return [];
    
    const result: TimelineClip[] = [];
    for (let i = currentIndex + 1; i < this.clips.length && result.length < count; i++) {
      if (this.clips[i].assetType === 'video' && this.clips[i].sourceUrl) {
        result.push(this.clips[i]);
      }
    }
    return result;
  }
  
  /**
   * 检查是否接近片段边界
   */
  isNearClipBoundary(timeMs: number, thresholdMs: number): ClipBoundaryInfo {
    const clipInfo = this.getClipAtTime(timeMs);
    
    if (!clipInfo) {
      return {
        isNear: false,
        nextClip: null,
        timeToEnd: 0,
      };
    }
    
    const clipDurationMs = clipInfo.clip.duration / MICROSECONDS_PER_MS;
    const timeToEnd = clipDurationMs - clipInfo.offsetInClip;
    
    const isNear = timeToEnd <= thresholdMs && timeToEnd > 0;
    const nextClip = isNear ? this.getNextClip(clipInfo.clip.id) : null;
    
    return {
      isNear,
      nextClip,
      timeToEnd,
    };
  }
  
  /**
   * 时间轴时间 → 片段内时间
   */
  toClipTime(timelineTimeMs: number, clip: TimelineClip): number {
    const timelineMicros = timelineTimeMs * MICROSECONDS_PER_MS;
    const offsetMicros = timelineMicros - clip.startTime;
    return Math.max(0, offsetMicros / MICROSECONDS_PER_MS);
  }
  
  /**
   * 片段内时间 → 时间轴时间
   */
  toTimelineTime(clipTimeMs: number, clip: TimelineClip): number {
    const clipTimeMicros = clipTimeMs * MICROSECONDS_PER_MS;
    const timelineMicros = clip.startTime + clipTimeMicros;
    return timelineMicros / MICROSECONDS_PER_MS;
  }
  
  /**
   * 时间轴时间 → 素材源时间（考虑入点和速度）
   */
  toSourceTime(timelineTimeMs: number, clip: TimelineClip): number {
    const clipTimeMs = this.toClipTime(timelineTimeMs, clip);
    const inPointMs = (clip.inPoint || 0) / MICROSECONDS_PER_MS;
    const speed = clip.speed || 1.0;
    return inPointMs + clipTimeMs * speed;
  }
  
  /**
   * 更新当前片段（并触发回调）
   */
  updateCurrentClip(timeMs: number): ClipAtTime | null {
    const clipInfo = this.getClipAtTime(timeMs);
    const newIndex = clipInfo?.clipIndex ?? -1;
    
    if (newIndex !== this.currentClipIndex) {
      const prevClip = this.currentClipIndex >= 0 
        ? this.clips[this.currentClipIndex] 
        : null;
      const nextClip = clipInfo?.clip || null;
      const offsetInClip = clipInfo?.offsetInClip || 0;
      
      this.currentClipIndex = newIndex;
      
      // 触发回调
      this.notifyClipChange(prevClip, nextClip, offsetInClip);
    }
    
    return clipInfo;
  }
  
  /**
   * 注册片段切换回调
   */
  onClipChange(callback: ClipChangeCallback): () => void {
    this.clipChangeCallbacks.add(callback);
    return () => this.clipChangeCallbacks.delete(callback);
  }
  
  /**
   * 获取帧号（基于帧率）
   */
  getFrameNumber(timeMs: number, frameRate: number = 30): number {
    const frameDurationMs = MS_PER_SECOND / frameRate;
    return Math.floor(timeMs / frameDurationMs);
  }
  
  /**
   * 帧号转时间
   */
  frameToTime(frameNumber: number, frameRate: number = 30): number {
    const frameDurationMs = MS_PER_SECOND / frameRate;
    return frameNumber * frameDurationMs;
  }
  
  /**
   * 对齐到帧边界
   */
  snapToFrame(timeMs: number, frameRate: number = 30): number {
    const frameNumber = this.getFrameNumber(timeMs, frameRate);
    return this.frameToTime(frameNumber, frameRate);
  }
  
  /**
   * 销毁
   */
  destroy(): void {
    this.clips = [];
    this.currentClipIndex = -1;
    this.clipChangeCallbacks.clear();
  }
  
  // ========== 私有方法 ==========
  
  /**
   * 计算总时长
   */
  private calculateTotalDuration(): void {
    if (this.clips.length === 0) {
      this.totalDurationMs = 0;
      return;
    }
    
    const lastClip = this.clips[this.clips.length - 1];
    const endMicros = lastClip.startTime + lastClip.duration;
    this.totalDurationMs = endMicros / MICROSECONDS_PER_MS;
  }
  
  /**
   * 通知片段变化
   */
  private notifyClipChange(
    prevClip: TimelineClip | null,
    nextClip: TimelineClip | null,
    offsetInClip: number
  ): void {
    for (const callback of this.clipChangeCallbacks) {
      try {
        callback(prevClip, nextClip, offsetInClip);
      } catch (error) {
        console.error('[TimelineController] 片段切换回调错误:', error);
      }
    }
  }
}

// 导出工厂函数
export function createTimelineController(): TimelineController {
  return new TimelineController();
}
