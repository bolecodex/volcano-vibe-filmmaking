/**
 * 撤销管理器
 * 
 * 基于 Command Pattern 实现，管理所有可撤销操作的历史记录
 */

import type {
  ICommand,
  UndoManagerConfig,
  CommandHistoryEntry,
  UndoManagerEvent,
  UndoManagerListener,
} from './types';
import { DEFAULT_UNDO_CONFIG } from './types';

/**
 * 撤销管理器类
 */
export class UndoManager {
  private undoStack: ICommand[] = [];
  private redoStack: ICommand[] = [];
  private config: UndoManagerConfig;
  private isExecuting: boolean = false;
  private listeners: Set<UndoManagerListener> = new Set();
  
  constructor(config?: Partial<UndoManagerConfig>) {
    this.config = {
      ...DEFAULT_UNDO_CONFIG,
      ...config,
    };
  }
  
  // ========================================================================
  //                              状态查询
  // ========================================================================
  
  /** 是否可以撤销 */
  get canUndo(): boolean {
    return this.undoStack.length > 0 && !this.isExecuting;
  }
  
  /** 是否可以重做 */
  get canRedo(): boolean {
    return this.redoStack.length > 0 && !this.isExecuting;
  }
  
  /** 是否正在执行命令 */
  get isBusy(): boolean {
    return this.isExecuting;
  }
  
  /** 撤销栈长度 */
  get undoStackLength(): number {
    return this.undoStack.length;
  }
  
  /** 重做栈长度 */
  get redoStackLength(): number {
    return this.redoStack.length;
  }
  
  /** 获取历史记录（用于 UI 显示） */
  get history(): CommandHistoryEntry[] {
    const entries: CommandHistoryEntry[] = [];
    
    // 添加撤销栈中的命令
    this.undoStack.forEach((cmd, index) => {
      entries.push({
        id: cmd.id,
        type: cmd.type,
        description: cmd.description,
        timestamp: cmd.timestamp,
        isActive: index === this.undoStack.length - 1,
      });
    });
    
    // 添加重做栈中的命令（已撤销的）
    this.redoStack.slice().reverse().forEach(cmd => {
      entries.push({
        id: cmd.id,
        type: cmd.type,
        description: cmd.description,
        timestamp: cmd.timestamp,
        isActive: false,
      });
    });
    
    return entries;
  }
  
  // ========================================================================
  //                              核心操作
  // ========================================================================
  
  /**
   * 执行命令
   */
  async execute(command: ICommand): Promise<boolean> {
    if (this.isExecuting) {
      console.warn('[UndoManager] 正在执行其他命令，请稍候');
      return false;
    }
    
    this.isExecuting = true;
    
    try {
      // 1. 检查是否可以与上一个命令合并
      const lastCommand = this.undoStack[this.undoStack.length - 1];
      if (
        lastCommand &&
        command.canMergeWith?.(lastCommand) &&
        (command.timestamp - lastCommand.timestamp) < this.config.mergeWindowMs
      ) {
        // 合并命令
        lastCommand.mergeWith?.(command);
        const success = await lastCommand.redo();
        
        if (success) {
          this.notifyListeners({ type: 'execute', command: lastCommand });
        }
        
        return success;
      }
      
      // 2. 执行命令
      const success = await command.execute();
      
      if (success) {
        // 3. 清空重做栈（新操作后不能再重做之前的撤销）
        this.redoStack = [];
        
        // 4. 添加到撤销栈
        this.undoStack.push(command);
        
        // 5. 限制历史长度
        while (this.undoStack.length > this.config.maxHistoryLength) {
          this.undoStack.shift();
        }
        
        // 6. 通知监听器
        this.notifyListeners({ type: 'execute', command });
        
        console.log(`[UndoManager] 执行命令: ${command.description}`);
      } else {
        console.error(`[UndoManager] 命令执行失败: ${command.description}`);
      }
      
      return success;
    } catch (error) {
      console.error('[UndoManager] 执行命令异常:', error);
      return false;
    } finally {
      this.isExecuting = false;
    }
  }
  
  /**
   * 撤销
   */
  async undo(): Promise<boolean> {
    if (!this.canUndo) {
      console.log('[UndoManager] 无法撤销：栈为空或正在执行');
      return false;
    }
    
    this.isExecuting = true;
    
    try {
      const command = this.undoStack.pop()!;
      const success = await command.undo();
      
      if (success) {
        this.redoStack.push(command);
        this.notifyListeners({ type: 'undo', command });
        console.log(`[UndoManager] 撤销: ${command.description}`);
      } else if (this.config.autoRollbackOnError) {
        // 撤销失败，放回栈中
        this.undoStack.push(command);
        console.error(`[UndoManager] 撤销失败，已回滚: ${command.description}`);
      }
      
      return success;
    } catch (error) {
      console.error('[UndoManager] 撤销异常:', error);
      return false;
    } finally {
      this.isExecuting = false;
    }
  }
  
  /**
   * 重做
   */
  async redo(): Promise<boolean> {
    if (!this.canRedo) {
      console.log('[UndoManager] 无法重做：栈为空或正在执行');
      return false;
    }
    
    this.isExecuting = true;
    
    try {
      const command = this.redoStack.pop()!;
      const success = await command.redo();
      
      if (success) {
        this.undoStack.push(command);
        this.notifyListeners({ type: 'redo', command });
        console.log(`[UndoManager] 重做: ${command.description}`);
      } else if (this.config.autoRollbackOnError) {
        // 重做失败，放回栈中
        this.redoStack.push(command);
        console.error(`[UndoManager] 重做失败，已回滚: ${command.description}`);
      }
      
      return success;
    } catch (error) {
      console.error('[UndoManager] 重做异常:', error);
      return false;
    } finally {
      this.isExecuting = false;
    }
  }
  
  /**
   * 跳转到指定历史位置
   */
  async goToHistory(targetIndex: number): Promise<boolean> {
    const currentIndex = this.undoStack.length - 1;
    
    if (targetIndex === currentIndex) {
      return true;
    }
    
    if (targetIndex < -1 || targetIndex >= this.undoStack.length + this.redoStack.length) {
      console.error('[UndoManager] 无效的历史索引:', targetIndex);
      return false;
    }
    
    if (targetIndex < currentIndex) {
      // 需要撤销
      const steps = currentIndex - targetIndex;
      for (let i = 0; i < steps; i++) {
        const success = await this.undo();
        if (!success) return false;
      }
    } else {
      // 需要重做
      const steps = targetIndex - currentIndex;
      for (let i = 0; i < steps; i++) {
        const success = await this.redo();
        if (!success) return false;
      }
    }
    
    return true;
  }
  
  /**
   * 清空历史
   */
  clear(): void {
    this.undoStack = [];
    this.redoStack = [];
    this.notifyListeners({ type: 'clear' });
    console.log('[UndoManager] 历史已清空');
  }
  
  // ========================================================================
  //                              事件订阅
  // ========================================================================
  
  /**
   * 订阅状态变化
   */
  subscribe(listener: UndoManagerListener): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }
  
  /**
   * 通知所有监听器
   */
  private notifyListeners(event: UndoManagerEvent): void {
    this.listeners.forEach(listener => {
      try {
        listener(event);
      } catch (error) {
        console.error('[UndoManager] 监听器错误:', error);
      }
    });
  }
}
