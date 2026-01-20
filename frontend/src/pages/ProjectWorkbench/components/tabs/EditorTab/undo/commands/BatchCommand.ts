/**
 * 批量命令
 * 
 * 将多个操作合并为一个撤销单位
 */

import { CommandType } from '../types';
import type { ICommand, StateSnapshot } from '../types';
import type { TimelineStateManager } from '../TimelineStateManager';
import type { BackendSyncService } from '../BackendSyncService';
import { BaseCommand } from './BaseCommand';

/**
 * 批量命令
 */
export class BatchCommand extends BaseCommand {
  private commands: ICommand[];
  private batchDescription: string;
  
  constructor(
    commands: ICommand[],
    description: string,
    stateManager: TimelineStateManager,
    backendSync: BackendSyncService,
  ) {
    super(stateManager, backendSync);
    this.commands = commands;
    this.batchDescription = description;
  }
  
  get type(): CommandType {
    return CommandType.BATCH;
  }
  
  get description(): string {
    return this.batchDescription;
  }
  
  /**
   * 获取包含的命令列表
   */
  getCommands(): ICommand[] {
    return this.commands;
  }
  
  /**
   * 获取命令数量
   */
  getCommandCount(): number {
    return this.commands.length;
  }
  
  async execute(): Promise<boolean> {
    try {
      // 1. 保存执行前快照
      this.saveSnapshotBefore();
      
      // 2. 依次执行所有命令
      for (let i = 0; i < this.commands.length; i++) {
        const command = this.commands[i];
        const success = await command.execute();
        
        if (!success) {
          console.error(`[BatchCommand] 命令 ${i + 1}/${this.commands.length} 执行失败`);
          
          // 回滚已执行的命令
          await this.restoreSnapshotBefore();
          return false;
        }
      }
      
      // 3. 保存执行后快照
      this.saveSnapshotAfter();
      
      console.log(`[BatchCommand] 批量命令完成: ${this.commands.length} 个操作`);
      return true;
    } catch (error) {
      console.error('[BatchCommand] 执行失败:', error);
      
      // 回滚到执行前状态
      if (this.snapshotBefore) {
        this.stateManager.restoreSnapshot(this.snapshotBefore);
      }
      
      return false;
    }
  }
  
  /**
   * 撤销使用基类的快照恢复（无需逐个撤销）
   */
  async undo(): Promise<boolean> {
    console.log(`[BatchCommand] 撤销批量操作: ${this.commands.length} 个操作`);
    return super.undo();
  }
  
  /**
   * 重做使用基类的快照恢复（无需逐个重做）
   */
  async redo(): Promise<boolean> {
    console.log(`[BatchCommand] 重做批量操作: ${this.commands.length} 个操作`);
    return super.redo();
  }
  
  /**
   * 获取执行前快照（覆盖以提供类型安全）
   */
  getSnapshotBefore(): StateSnapshot | null {
    return this.snapshotBefore;
  }
  
  /**
   * 获取执行后快照（覆盖以提供类型安全）
   */
  getSnapshotAfter(): StateSnapshot | null {
    return this.snapshotAfter;
  }
}
