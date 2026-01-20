/**
 * 调整素材时长命令
 * 
 * 拖拽调整素材长度时执行
 */

import { CommandType } from '../types';
import type { ICommand } from '../types';
import type { TimelineStateManager } from '../TimelineStateManager';
import type { BackendSyncService } from '../BackendSyncService';
import { BaseCommand } from './BaseCommand';

// 常量
const MICROSECONDS_PER_SECOND = 1000000;

/**
 * 调整素材时长命令
 */
export class ResizeClipCommand extends BaseCommand {
  private clipId: string;
  private oldDuration: number;
  private newDuration: number;
  
  constructor(
    clipId: string,
    newDuration: number,
    stateManager: TimelineStateManager,
    backendSync: BackendSyncService,
  ) {
    super(stateManager, backendSync);
    this.clipId = clipId;
    this.newDuration = newDuration;
    
    // 获取旧时长
    const clip = stateManager.getClipById(clipId);
    this.oldDuration = clip?.duration || 0;
  }
  
  get type(): CommandType {
    return CommandType.RESIZE_CLIP;
  }
  
  get description(): string {
    const oldSec = (this.oldDuration / MICROSECONDS_PER_SECOND).toFixed(1);
    const newSec = (this.newDuration / MICROSECONDS_PER_SECOND).toFixed(1);
    return `调整时长 (${oldSec}s → ${newSec}s)`;
  }
  
  /**
   * 获取片段 ID
   */
  getClipId(): string {
    return this.clipId;
  }
  
  /**
   * 获取旧时长
   */
  getOldDuration(): number {
    return this.oldDuration;
  }
  
  /**
   * 获取新时长
   */
  getNewDuration(): number {
    return this.newDuration;
  }
  
  async execute(): Promise<boolean> {
    try {
      // 1. 保存执行前快照
      this.saveSnapshotBefore();
      
      // 2. 更新时长
      const success = this.stateManager.updateClipDuration(this.clipId, this.newDuration);
      
      if (!success) {
        console.error('[ResizeClipCommand] 更新时长失败');
        return false;
      }
      
      // 3. 同步到后端
      await this.backendSync.updateClipOnServer(this.clipId, {
        duration: this.newDuration,
      });
      
      // 4. 保存执行后快照
      this.saveSnapshotAfter();
      
      console.log(`[ResizeClipCommand] 时长已更新: ${this.oldDuration} → ${this.newDuration}`);
      return true;
    } catch (error) {
      console.error('[ResizeClipCommand] 执行失败:', error);
      
      // 回滚到执行前状态
      if (this.snapshotBefore) {
        this.stateManager.restoreSnapshot(this.snapshotBefore);
      }
      
      return false;
    }
  }
  
  /**
   * 支持连续调整时长操作合并
   */
  canMergeWith(other: ICommand): boolean {
    return (
      other instanceof ResizeClipCommand &&
      other.clipId === this.clipId
    );
  }
  
  /**
   * 合并另一个调整时长命令
   */
  mergeWith(other: ICommand): void {
    if (other instanceof ResizeClipCommand && other.clipId === this.clipId) {
      // 合并：只保留最终时长
      this.newDuration = other.newDuration;
    }
  }
}
