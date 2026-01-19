/**
 * PreloadScheduler - 智能预加载调度器 (专业级)
 * 
 * 核心职责：
 * 1. 根据播放状态和位置智能预加载
 * 2. 管理优先级队列
 * 3. 控制并发数量
 * 4. 支持取消和重新调度
 * 
 * 优先级策略：
 * - 当前片段：最高优先级，立即加载到 proxy 级别
 * - 下一个片段：次高优先级
 * - 播放方向的片段：较高优先级
 * - 时间轴可见区域：中等优先级
 * - 其他片段：后台预加载
 */

import { TimelineClip } from './TimelineController';
import { AssetManager, AssetLevel } from './AssetManager';

// ========== 常量 ==========

// 优先级（数字越小优先级越高）
export const PRIORITY = {
  CURRENT: 0,         // 当前播放的片段
  NEXT: 1,            // 下一个片段
  VISIBLE: 2,         // 时间轴可见区域
  NEARBY: 3,          // 附近的片段
  BACKGROUND: 4,      // 后台预加载
} as const;

// 预加载配置
const CONFIG = {
  MAX_CONCURRENT: 3,           // 最大并发数
  LOOK_AHEAD_COUNT: 5,         // 向前预加载数量
  LOOK_BEHIND_COUNT: 2,        // 向后预加载数量
  PROCESS_INTERVAL_MS: 100,    // 处理间隔
};

// ========== 类型 ==========

interface PreloadTask {
  clipId: string;
  priority: number;
  targetLevel: AssetLevel;
  addedAt: number;
}

interface SchedulerState {
  currentClipId: string | null;
  currentTimeMs: number;
  isPlaying: boolean;
  playDirection: 1 | -1;
  visibleStartMs: number;
  visibleEndMs: number;
}

// ========== PreloadScheduler ==========

export class PreloadScheduler {
  private assetManager: AssetManager;
  private clips: TimelineClip[] = [];
  
  private state: SchedulerState = {
    currentClipId: null,
    currentTimeMs: 0,
    isPlaying: false,
    playDirection: 1,
    visibleStartMs: 0,
    visibleEndMs: 30000,
  };
  
  // 任务队列
  private taskQueue: Map<string, PreloadTask> = new Map();
  private activeCount: number = 0;
  
  // 处理定时器
  private processTimer: number | null = null;
  private isProcessing: boolean = false;
  
  // 销毁标志
  private isDestroyed: boolean = false;
  
  constructor(assetManager: AssetManager) {
    this.assetManager = assetManager;
    console.log('[PreloadScheduler] 初始化');
  }
  
  // ========== 状态更新 ==========
  
  /**
   * 设置片段列表
   */
  setClips(clips: TimelineClip[]): void {
    if (this.isDestroyed) return;
    
    this.clips = clips;
    
    // 注册到 AssetManager
    this.assetManager.registerClips(clips);
    
    // 初始调度：优先加载前几个片段
    this.scheduleInitial();
    
    console.log('[PreloadScheduler] 设置片段:', clips.length);
  }
  
  /**
   * 更新播放状态
   */
  updatePlaybackState(
    currentTimeMs: number,
    isPlaying: boolean,
    currentClipId?: string
  ): void {
    if (this.isDestroyed) return;
    
    const prevClipId = this.state.currentClipId;
    
    this.state.currentTimeMs = currentTimeMs;
    this.state.isPlaying = isPlaying;
    this.state.currentClipId = currentClipId || null;
    
    // 如果切换了片段，重新调度
    if (currentClipId && currentClipId !== prevClipId) {
      this.scheduleAroundCurrent();
    }
  }
  
  /**
   * 更新可见区域
   */
  updateVisibleRange(startMs: number, endMs: number): void {
    if (this.isDestroyed) return;
    
    this.state.visibleStartMs = startMs;
    this.state.visibleEndMs = endMs;
    
    // 调度可见区域
    this.scheduleVisible();
  }
  
  /**
   * Seek 时调用
   */
  onSeek(timeMs: number): void {
    if (this.isDestroyed) return;
    
    // 更新状态
    this.state.currentTimeMs = timeMs;
    
    // 找到当前片段
    const currentClip = this.findClipAtTime(timeMs);
    if (currentClip) {
      this.state.currentClipId = currentClip.id;
    }
    
    // 重新调度
    this.scheduleAroundCurrent();
  }
  
  // ========== 调度策略 ==========
  
  /**
   * 初始调度（刚设置片段时）
   */
  private scheduleInitial(): void {
    const count = Math.min(CONFIG.LOOK_AHEAD_COUNT, this.clips.length);
    
    for (let i = 0; i < count; i++) {
      const clip = this.clips[i];
      const priority = i === 0 ? PRIORITY.CURRENT : PRIORITY.NEARBY;
      const targetLevel = clip.assetType === 'video' ? 'proxy' : 'thumbnail';
      
      this.addTask(clip.id, priority, targetLevel);
    }
    
    this.startProcessing();
  }
  
  /**
   * 围绕当前位置调度
   */
  private scheduleAroundCurrent(): void {
    const currentIndex = this.findClipIndex(this.state.currentClipId);
    if (currentIndex === -1) return;
    
    // 1. 当前片段 - 最高优先级
    const currentClip = this.clips[currentIndex];
    this.addTask(
      currentClip.id,
      PRIORITY.CURRENT,
      currentClip.assetType === 'video' ? 'proxy' : 'thumbnail'
    );
    
    // 2. 下一个片段
    if (currentIndex + 1 < this.clips.length) {
      const nextClip = this.clips[currentIndex + 1];
      this.addTask(
        nextClip.id,
        PRIORITY.NEXT,
        nextClip.assetType === 'video' ? 'proxy' : 'thumbnail'
      );
    }
    
    // 3. 向前预加载
    const direction = this.state.playDirection;
    for (let i = 2; i <= CONFIG.LOOK_AHEAD_COUNT; i++) {
      const index = currentIndex + (i * direction);
      if (index >= 0 && index < this.clips.length) {
        this.addTask(this.clips[index].id, PRIORITY.NEARBY, 'thumbnail');
      }
    }
    
    // 4. 向后预加载
    for (let i = 1; i <= CONFIG.LOOK_BEHIND_COUNT; i++) {
      const index = currentIndex - (i * direction);
      if (index >= 0 && index < this.clips.length) {
        this.addTask(this.clips[index].id, PRIORITY.NEARBY, 'thumbnail');
      }
    }
    
    this.startProcessing();
  }
  
  /**
   * 调度可见区域
   */
  private scheduleVisible(): void {
    const { visibleStartMs, visibleEndMs } = this.state;
    
    for (const clip of this.clips) {
      const clipStartMs = clip.startTime / 1000;
      const clipEndMs = (clip.startTime + clip.duration) / 1000;
      
      // 检查是否在可见范围内
      if (clipEndMs >= visibleStartMs && clipStartMs <= visibleEndMs) {
        // 可见区域只需要缩略图
        this.addTask(clip.id, PRIORITY.VISIBLE, 'thumbnail');
      }
    }
    
    this.startProcessing();
  }
  
  // ========== 任务管理 ==========
  
  /**
   * 添加任务
   */
  private addTask(clipId: string, priority: number, targetLevel: AssetLevel): void {
    // 检查是否已加载到目标级别
    const currentLevel = this.assetManager.getLoadLevel(clipId);
    const levelOrder: AssetLevel[] = ['none', 'thumbnail', 'proxy', 'source'];
    if (levelOrder.indexOf(currentLevel) >= levelOrder.indexOf(targetLevel)) {
      return;
    }
    
    const existing = this.taskQueue.get(clipId);
    if (existing) {
      // 更新到更高优先级
      if (priority < existing.priority) {
        existing.priority = priority;
      }
      // 更新到更高层级
      if (levelOrder.indexOf(targetLevel) > levelOrder.indexOf(existing.targetLevel)) {
        existing.targetLevel = targetLevel;
      }
      return;
    }
    
    this.taskQueue.set(clipId, {
      clipId,
      priority,
      targetLevel,
      addedAt: Date.now(),
    });
  }
  
  /**
   * 启动处理
   */
  private startProcessing(): void {
    if (this.processTimer || this.isDestroyed) return;
    
    this.processTimer = window.setTimeout(() => {
      this.processTimer = null;
      this.processQueue();
    }, CONFIG.PROCESS_INTERVAL_MS);
  }
  
  /**
   * 处理队列
   */
  private processQueue(): void {
    if (this.isDestroyed || this.isProcessing) return;
    
    this.isProcessing = true;
    
    try {
      // 按优先级排序
      const tasks = Array.from(this.taskQueue.values())
        .sort((a, b) => {
          if (a.priority !== b.priority) return a.priority - b.priority;
          return a.addedAt - b.addedAt;
        });
      
      // 处理任务
      for (const task of tasks) {
        if (this.activeCount >= CONFIG.MAX_CONCURRENT) break;
        
        // 检查是否已加载
        const currentLevel = this.assetManager.getLoadLevel(task.clipId);
        const levelOrder: AssetLevel[] = ['none', 'thumbnail', 'proxy', 'source'];
        if (levelOrder.indexOf(currentLevel) >= levelOrder.indexOf(task.targetLevel)) {
          this.taskQueue.delete(task.clipId);
          continue;
        }
        
        // 请求加载
        this.activeCount++;
        this.assetManager.requestLoad(task.clipId, task.targetLevel);
        this.taskQueue.delete(task.clipId);
        
        // 减少计数（异步完成后会由回调处理）
        // 这里简化处理，假设请求发出后就减少计数
        setTimeout(() => {
          this.activeCount = Math.max(0, this.activeCount - 1);
        }, 100);
      }
      
      // 如果还有任务，继续处理
      if (this.taskQueue.size > 0 && !this.isDestroyed) {
        this.startProcessing();
      }
    } finally {
      this.isProcessing = false;
    }
  }
  
  // ========== 工具方法 ==========
  
  private findClipAtTime(timeMs: number): TimelineClip | null {
    const timeMicros = timeMs * 1000;
    
    for (const clip of this.clips) {
      const clipEnd = clip.startTime + clip.duration;
      if (timeMicros >= clip.startTime && timeMicros < clipEnd) {
        return clip;
      }
    }
    
    return null;
  }
  
  private findClipIndex(clipId: string | null): number {
    if (!clipId) return -1;
    return this.clips.findIndex(c => c.id === clipId);
  }
  
  // ========== 清理 ==========
  
  destroy(): void {
    if (this.isDestroyed) return;
    this.isDestroyed = true;
    
    if (this.processTimer) {
      clearTimeout(this.processTimer);
      this.processTimer = null;
    }
    
    this.taskQueue.clear();
    this.clips = [];
    
    console.log('[PreloadScheduler] 销毁');
  }
}

/**
 * 工厂函数
 */
export function createPreloadScheduler(assetManager: AssetManager): PreloadScheduler {
  return new PreloadScheduler(assetManager);
}
