/**
 * 添加素材命令
 * 
 * 从素材库拖拽素材到轨道时执行
 */

import { CommandType } from '../types';
import type { ImportAssetData } from '../../context/JianyingDraftContext';
import type { TimelineStateManager } from '../TimelineStateManager';
import type { BackendSyncService } from '../BackendSyncService';
import { BaseCommand } from './BaseCommand';

/**
 * 添加素材命令
 */
export class AddClipCommand extends BaseCommand {
  private asset: ImportAssetData;
  private insertIndex: number;
  private addedClipId: string | null = null;
  
  constructor(
    asset: ImportAssetData,
    insertIndex: number,
    stateManager: TimelineStateManager,
    backendSync: BackendSyncService,
  ) {
    super(stateManager, backendSync);
    this.asset = asset;
    this.insertIndex = insertIndex;
  }
  
  get type(): CommandType {
    return CommandType.ADD_CLIP;
  }
  
  get description(): string {
    const typeLabel = this.asset.assetType === 'video' ? '视频' : '图片';
    return `添加${typeLabel}素材`;
  }
  
  /**
   * 获取添加的片段 ID
   */
  getAddedClipId(): string | null {
    return this.addedClipId;
  }
  
  async execute(): Promise<boolean> {
    try {
      // 1. 保存执行前快照
      this.saveSnapshotBefore();
      
      // 2. 创建新片段
      const newClip = this.stateManager.createClipFromAsset(this.asset);
      this.addedClipId = newClip.id;
      
      // 3. 插入到轨道
      this.stateManager.insertClipAt(newClip, this.insertIndex);
      
      // 4. 同步到后端
      const serverClip = await this.backendSync.addClipToServer(
        this.asset,
        this.insertIndex,
      );
      
      // 5. 如果后端返回了服务器 ID，更新本地 ID
      if (serverClip && serverClip.id !== newClip.id) {
        this.stateManager.updateClipId(newClip.id, serverClip.id);
        this.addedClipId = serverClip.id;
      }
      
      // 6. 保存执行后快照
      this.saveSnapshotAfter();
      
      console.log(`[AddClipCommand] 素材已添加: ${this.addedClipId}`);
      return true;
    } catch (error) {
      console.error('[AddClipCommand] 执行失败:', error);
      
      // 回滚到执行前状态
      if (this.snapshotBefore) {
        this.stateManager.restoreSnapshot(this.snapshotBefore);
      }
      
      return false;
    }
  }
}
