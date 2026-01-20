/**
 * 撤销/重做系统类型定义
 * 
 * 基于 Command Pattern 实现，支持所有编辑操作的撤销重做
 */

import type { TimelineClip, ImportAssetData, LocalFileData } from '../context/JianyingDraftContext';

// ============================================================================
//                              命令类型
// ============================================================================

/**
 * 命令类型枚举
 */
export enum CommandType {
  ADD_CLIP = 'ADD_CLIP',
  ADD_LOCAL_FILE = 'ADD_LOCAL_FILE',
  DELETE_CLIP = 'DELETE_CLIP',
  MOVE_CLIP = 'MOVE_CLIP',
  RESIZE_CLIP = 'RESIZE_CLIP',
  SPLIT_CLIP = 'SPLIT_CLIP',
  BATCH = 'BATCH',
}

/**
 * 命令接口 - 所有可撤销操作的基类
 */
export interface ICommand {
  /** 命令唯一标识 */
  readonly id: string;
  
  /** 命令类型 */
  readonly type: CommandType;
  
  /** 命令描述（用于显示历史记录） */
  readonly description: string;
  
  /** 命令创建时间 */
  readonly timestamp: number;
  
  /**
   * 执行命令
   * @returns 执行是否成功
   */
  execute(): Promise<boolean>;
  
  /**
   * 撤销命令
   * @returns 撤销是否成功
   */
  undo(): Promise<boolean>;
  
  /**
   * 重做命令
   * @returns 重做是否成功
   */
  redo(): Promise<boolean>;
  
  /**
   * 获取命令执行前的状态快照
   */
  getSnapshotBefore(): StateSnapshot | null;
  
  /**
   * 获取命令执行后的状态快照
   */
  getSnapshotAfter(): StateSnapshot | null;
  
  /**
   * 命令是否可以与另一个命令合并
   * （用于连续操作合并，如连续拖动）
   */
  canMergeWith?(other: ICommand): boolean;
  
  /**
   * 合并另一个命令
   */
  mergeWith?(other: ICommand): void;
}

// ============================================================================
//                              状态快照
// ============================================================================

/**
 * 状态快照 - 用于撤销/重做时恢复完整状态
 */
export interface StateSnapshot {
  /** 快照时间 */
  timestamp: number;
  
  /** 片段列表（深拷贝） */
  clips: TimelineClip[];
  
  /** 选中的片段 ID */
  selectedClipId: string | null;
}

/**
 * 命令历史条目（用于 UI 显示）
 */
export interface CommandHistoryEntry {
  id: string;
  type: CommandType;
  description: string;
  timestamp: number;
  isActive: boolean;  // 当前是否在此状态
}

// ============================================================================
//                              管理器配置
// ============================================================================

/**
 * 撤销管理器配置
 */
export interface UndoManagerConfig {
  /** 最大历史记录数 */
  maxHistoryLength: number;
  
  /** 命令合并时间窗口（ms） */
  mergeWindowMs: number;
  
  /** 是否在执行失败时自动回滚 */
  autoRollbackOnError: boolean;
}

/**
 * 默认配置
 */
export const DEFAULT_UNDO_CONFIG: UndoManagerConfig = {
  maxHistoryLength: 50,
  mergeWindowMs: 300,
  autoRollbackOnError: true,
};

// ============================================================================
//                              命令参数
// ============================================================================

/**
 * 添加素材命令参数
 */
export interface AddClipParams {
  asset: ImportAssetData;
  insertIndex?: number;
}

/**
 * 添加本地文件命令参数
 */
export interface AddLocalFileParams {
  fileData: LocalFileData;
  insertIndex?: number;
}

/**
 * 删除素材命令参数
 */
export interface DeleteClipParams {
  clipId: string;
}

/**
 * 移动素材命令参数
 */
export interface MoveClipParams {
  clipId: string;
  fromIndex: number;
  toIndex: number;
}

/**
 * 调整时长命令参数
 */
export interface ResizeClipParams {
  clipId: string;
  newDuration: number;
}

/**
 * 分割素材命令参数
 */
export interface SplitClipParams {
  clipId: string;
  splitTime: number;  // 相对于片段开始的时间（微秒）
}

/**
 * 批量命令参数
 */
export interface BatchCommandParams {
  commands: ICommand[];
  description: string;
}

// ============================================================================
//                              事件类型
// ============================================================================

/**
 * 撤销管理器事件
 */
export type UndoManagerEvent = 
  | { type: 'execute'; command: ICommand }
  | { type: 'undo'; command: ICommand }
  | { type: 'redo'; command: ICommand }
  | { type: 'clear' };

/**
 * 撤销管理器监听器
 */
export type UndoManagerListener = (event: UndoManagerEvent) => void;
