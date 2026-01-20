/**
 * 添加本地文件命令
 * 
 * 从本地拖拽文件到轨道时执行
 */

import { CommandType } from '../types';
import type { LocalFileData } from '../../context/JianyingDraftContext';
import type { TimelineStateManager } from '../TimelineStateManager';
import type { BackendSyncService } from '../BackendSyncService';
import { BaseCommand } from './BaseCommand';

/**
 * 添加本地文件命令
 */
export class AddLocalFileCommand extends BaseCommand {
  private fileData: LocalFileData;
  private insertIndex: number;
  private addedClipId: string | null = null;
  
  constructor(
    fileData: LocalFileData,
    insertIndex: number,
    stateManager: TimelineStateManager,
    backendSync: BackendSyncService,
  ) {
    super(stateManager, backendSync);
    this.fileData = fileData;
    this.insertIndex = insertIndex;
  }
  
  get type(): CommandType {
    return CommandType.ADD_LOCAL_FILE;
  }
  
  get description(): string {
    const typeLabel = this.fileData.type === 'video' ? '视频' : '图片';
    return `添加本地${typeLabel}`;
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
      const newClip = this.stateManager.createClipFromLocalFile(this.fileData);
      this.addedClipId = newClip.id;
      
      // 3. 插入到轨道
      this.stateManager.insertClipAt(newClip, this.insertIndex);
      
      // 4. 本地文件暂不同步到后端（或后续实现上传逻辑）
      // TODO: 如果需要，可以在这里添加文件上传逻辑
      
      // 5. 保存执行后快照
      this.saveSnapshotAfter();
      
      console.log(`[AddLocalFileCommand] 本地文件已添加: ${this.addedClipId}`);
      return true;
    } catch (error) {
      console.error('[AddLocalFileCommand] 执行失败:', error);
      
      // 回滚到执行前状态
      if (this.snapshotBefore) {
        this.stateManager.restoreSnapshot(this.snapshotBefore);
      }
      
      return false;
    }
  }
  
  /**
   * 撤销时需要清理 Object URL
   */
  async undo(): Promise<boolean> {
    // 先调用父类撤销
    const success = await super.undo();
    
    // 清理 Object URL（如果是新创建的）
    // 注意：这里不清理，因为可能还需要 redo
    
    return success;
  }
}
