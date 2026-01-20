/**
 * 移动素材位置命令
 * 
 * 拖拽调整素材在轨道中的顺序时执行
 */

import { CommandType } from '../types';
import type { ICommand } from '../types';
import type { TimelineStateManager } from '../TimelineStateManager';
import type { BackendSyncService } from '../BackendSyncService';
import { BaseCommand } from './BaseCommand';

/**
 * 移动素材位置命令
 */
export class MoveClipCommand extends BaseCommand {
  private clipId: string;
  private fromIndex: number;
  private toIndex: number;
  
  constructor(
    clipId: string,
    fromIndex: number,
    toIndex: number,
    stateManager: TimelineStateManager,
    backendSync: BackendSyncService,
  ) {
    super(stateManager, backendSync);
    this.clipId = clipId;
    this.fromIndex = fromIndex;
    this.toIndex = toIndex;
  }
  
  get type(): CommandType {
    return CommandType.MOVE_CLIP;
  }
  
  get description(): string {
    return `移动素材 (${this.fromIndex + 1} → ${this.toIndex + 1})`;
  }
  
  /**
   * 获取移动的片段 ID
   */
  getClipId(): string {
    return this.clipId;
  }
  
  /**
   * 获取原始位置
   */
  getFromIndex(): number {
    return this.fromIndex;
  }
  
  /**
   * 获取目标位置
   */
  getToIndex(): number {
    return this.toIndex;
  }
  
  async execute(): Promise<boolean> {
    try {
      // 1. 保存执行前快照
      this.saveSnapshotBefore();
      
      // 2. 移动片段
      const success = this.stateManager.moveClip(this.clipId, this.toIndex);
      
      if (!success) {
        console.error('[MoveClipCommand] 移动失败');
        return false;
      }
      
      // 3. 同步到后端
      const clipIds = this.stateManager.getClips().map(c => c.id);
      await this.backendSync.syncState(clipIds);
      
      // 4. 保存执行后快照
      this.saveSnapshotAfter();
      
      console.log(`[MoveClipCommand] 素材已移动: ${this.fromIndex} → ${this.toIndex}`);
      return true;
    } catch (error) {
      console.error('[MoveClipCommand] 执行失败:', error);
      
      // 回滚到执行前状态
      if (this.snapshotBefore) {
        this.stateManager.restoreSnapshot(this.snapshotBefore);
      }
      
      return false;
    }
  }
  
  /**
   * 支持连续移动操作合并
   */
  canMergeWith(other: ICommand): boolean {
    return (
      other instanceof MoveClipCommand &&
      other.clipId === this.clipId
    );
  }
  
  /**
   * 合并另一个移动命令
   */
  mergeWith(other: ICommand): void {
    if (other instanceof MoveClipCommand && other.clipId === this.clipId) {
      // 合并：只保留最终位置
      this.toIndex = other.toIndex;
    }
  }
}
