/**
 * 删除素材命令
 * 
 * 删除轨道中的素材时执行
 */

import { CommandType } from '../types';
import type { TimelineClip } from '../../context/JianyingDraftContext';
import type { TimelineStateManager } from '../TimelineStateManager';
import type { BackendSyncService } from '../BackendSyncService';
import { BaseCommand } from './BaseCommand';

/**
 * 删除素材命令
 */
export class DeleteClipCommand extends BaseCommand {
  private clipId: string;
  private deletedClip: TimelineClip | null = null;
  private originalIndex: number = -1;
  
  constructor(
    clipId: string,
    stateManager: TimelineStateManager,
    backendSync: BackendSyncService,
  ) {
    super(stateManager, backendSync);
    this.clipId = clipId;
  }
  
  get type(): CommandType {
    return CommandType.DELETE_CLIP;
  }
  
  get description(): string {
    if (this.deletedClip) {
      const typeLabel = this.deletedClip.assetType === 'video' ? '视频' : '图片';
      return `删除${typeLabel}素材`;
    }
    return '删除素材';
  }
  
  /**
   * 获取被删除的片段
   */
  getDeletedClip(): TimelineClip | null {
    return this.deletedClip;
  }
  
  /**
   * 获取原始索引
   */
  getOriginalIndex(): number {
    return this.originalIndex;
  }
  
  async execute(): Promise<boolean> {
    try {
      // 1. 保存执行前快照
      this.saveSnapshotBefore();
      
      // 2. 获取要删除的片段信息
      const clips = this.stateManager.getClips();
      this.originalIndex = clips.findIndex(c => c.id === this.clipId);
      
      if (this.originalIndex === -1) {
        console.error('[DeleteClipCommand] 片段不存在:', this.clipId);
        return false;
      }
      
      this.deletedClip = { ...clips[this.originalIndex] };
      
      // 3. 从轨道移除
      this.stateManager.removeClip(this.clipId);
      
      // 4. 同步到后端
      const remainingClipIds = this.stateManager.getClips().map(c => c.id);
      await this.backendSync.syncState(remainingClipIds);
      
      // 5. 保存执行后快照
      this.saveSnapshotAfter();
      
      console.log(`[DeleteClipCommand] 素材已删除: ${this.clipId}`);
      return true;
    } catch (error) {
      console.error('[DeleteClipCommand] 执行失败:', error);
      
      // 回滚到执行前状态
      if (this.snapshotBefore) {
        this.stateManager.restoreSnapshot(this.snapshotBefore);
      }
      
      return false;
    }
  }
}
