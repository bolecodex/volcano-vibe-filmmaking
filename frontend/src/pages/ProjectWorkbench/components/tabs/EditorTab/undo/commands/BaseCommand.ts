/**
 * 命令基类
 * 
 * 提供所有命令的通用功能，包括快照管理和状态恢复
 */

import type { ICommand, CommandType, StateSnapshot } from '../types';
import type { TimelineStateManager } from '../TimelineStateManager';
import type { BackendSyncService } from '../BackendSyncService';

/**
 * 命令基类 - 所有具体命令的父类
 */
export abstract class BaseCommand implements ICommand {
  readonly id: string;
  readonly timestamp: number;
  
  protected snapshotBefore: StateSnapshot | null = null;
  protected snapshotAfter: StateSnapshot | null = null;
  protected stateManager: TimelineStateManager;
  protected backendSync: BackendSyncService;
  
  constructor(
    stateManager: TimelineStateManager,
    backendSync: BackendSyncService,
  ) {
    this.id = crypto.randomUUID();
    this.timestamp = Date.now();
    this.stateManager = stateManager;
    this.backendSync = backendSync;
  }
  
  // ========================================================================
  //                              抽象属性（子类必须实现）
  // ========================================================================
  
  abstract get type(): CommandType;
  abstract get description(): string;
  
  // ========================================================================
  //                              快照操作
  // ========================================================================
  
  /**
   * 保存执行前快照
   */
  protected saveSnapshotBefore(): void {
    this.snapshotBefore = this.stateManager.getSnapshot();
  }
  
  /**
   * 保存执行后快照
   */
  protected saveSnapshotAfter(): void {
    this.snapshotAfter = this.stateManager.getSnapshot();
  }
  
  /**
   * 获取执行前快照
   */
  getSnapshotBefore(): StateSnapshot | null {
    return this.snapshotBefore;
  }
  
  /**
   * 获取执行后快照
   */
  getSnapshotAfter(): StateSnapshot | null {
    return this.snapshotAfter;
  }
  
  // ========================================================================
  //                              状态恢复
  // ========================================================================
  
  /**
   * 恢复到执行前状态
   */
  protected async restoreSnapshotBefore(): Promise<boolean> {
    if (!this.snapshotBefore) {
      console.error('[BaseCommand] 无执行前快照');
      return false;
    }
    
    try {
      // 1. 恢复前端状态
      this.stateManager.restoreSnapshot(this.snapshotBefore);
      
      // 2. 同步到后端
      const clipIds = this.snapshotBefore.clips.map(c => c.id);
      await this.backendSync.syncState(clipIds);
      
      return true;
    } catch (error) {
      console.error('[BaseCommand] 恢复执行前状态失败:', error);
      return false;
    }
  }
  
  /**
   * 恢复到执行后状态
   */
  protected async restoreSnapshotAfter(): Promise<boolean> {
    if (!this.snapshotAfter) {
      console.error('[BaseCommand] 无执行后快照');
      return false;
    }
    
    try {
      // 1. 恢复前端状态
      this.stateManager.restoreSnapshot(this.snapshotAfter);
      
      // 2. 同步到后端
      const clipIds = this.snapshotAfter.clips.map(c => c.id);
      await this.backendSync.syncState(clipIds);
      
      return true;
    } catch (error) {
      console.error('[BaseCommand] 恢复执行后状态失败:', error);
      return false;
    }
  }
  
  // ========================================================================
  //                              核心方法
  // ========================================================================
  
  /**
   * 执行命令（子类必须实现）
   */
  abstract execute(): Promise<boolean>;
  
  /**
   * 撤销命令（默认实现：恢复到执行前快照）
   */
  async undo(): Promise<boolean> {
    console.log(`[${this.constructor.name}] 撤销: ${this.description}`);
    return this.restoreSnapshotBefore();
  }
  
  /**
   * 重做命令（默认实现：恢复到执行后快照）
   */
  async redo(): Promise<boolean> {
    console.log(`[${this.constructor.name}] 重做: ${this.description}`);
    return this.restoreSnapshotAfter();
  }
  
  // ========================================================================
  //                              合并支持（可选）
  // ========================================================================
  
  /**
   * 是否可以与另一个命令合并（默认不支持）
   */
  canMergeWith?(other: ICommand): boolean {
    return false;
  }
  
  /**
   * 合并另一个命令（默认不实现）
   */
  mergeWith?(other: ICommand): void {
    // 子类可覆盖
  }
}
