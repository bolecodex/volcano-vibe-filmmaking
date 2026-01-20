/**
 * 撤销管理器 React Hook
 * 
 * 提供 React 组件使用的撤销/重做功能接口
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import type { TimelineClip, ImportAssetData, LocalFileData } from '../context/JianyingDraftContext';
import type { CommandHistoryEntry } from './types';
import { UndoManager } from './UndoManager';
import { TimelineStateManager } from './TimelineStateManager';
import { BackendSyncService } from './BackendSyncService';
import {
  AddClipCommand,
  AddLocalFileCommand,
  DeleteClipCommand,
  MoveClipCommand,
  ResizeClipCommand,
  BatchCommand,
} from './commands';

/**
 * Hook 返回类型
 */
export interface UseUndoManagerReturn {
  // 操作方法
  addClip: (asset: ImportAssetData, insertIndex?: number) => Promise<boolean>;
  addLocalFile: (fileData: LocalFileData, insertIndex?: number) => Promise<boolean>;
  deleteClip: (clipId: string) => Promise<boolean>;
  moveClip: (clipId: string, fromIndex: number, toIndex: number) => Promise<boolean>;
  resizeClip: (clipId: string, newDuration: number) => Promise<boolean>;
  
  // 撤销/重做
  undo: () => Promise<boolean>;
  redo: () => Promise<boolean>;
  
  // 状态
  canUndo: boolean;
  canRedo: boolean;
  isBusy: boolean;
  history: CommandHistoryEntry[];
  
  // 清空历史
  clearHistory: () => void;
}

/**
 * 撤销管理器 Hook
 */
export function useUndoManager(
  clips: TimelineClip[],
  setClips: React.Dispatch<React.SetStateAction<TimelineClip[]>>,
  selectedClipId: string | null,
  setSelectedClipId: React.Dispatch<React.SetStateAction<string | null>>,
  draftId: string | null,
): UseUndoManagerReturn {
  // 版本号（触发组件重渲染）
  const [version, setVersion] = useState(0);
  
  // Refs 用于保持最新值
  const clipsRef = useRef(clips);
  const selectedClipIdRef = useRef(selectedClipId);
  
  // 更新 refs
  useEffect(() => {
    clipsRef.current = clips;
  }, [clips]);
  
  useEffect(() => {
    selectedClipIdRef.current = selectedClipId;
  }, [selectedClipId]);
  
  // 管理器实例（使用 ref 避免重复创建）
  const undoManagerRef = useRef<UndoManager | null>(null);
  const stateManagerRef = useRef<TimelineStateManager | null>(null);
  const backendSyncRef = useRef<BackendSyncService | null>(null);
  
  // 初始化管理器
  useEffect(() => {
    // 创建 UndoManager（只创建一次）
    if (!undoManagerRef.current) {
      undoManagerRef.current = new UndoManager({
        maxHistoryLength: 50,
        mergeWindowMs: 300,
        autoRollbackOnError: true,
      });
      
      // 订阅变化以触发重渲染
      undoManagerRef.current.subscribe(() => {
        setVersion(v => v + 1);
      });
    }
    
    // 创建 StateManager
    stateManagerRef.current = new TimelineStateManager(
      () => clipsRef.current,
      (newClips) => setClips(newClips),
      () => selectedClipIdRef.current,
      (id) => setSelectedClipId(id),
    );
    
    // 创建 BackendSyncService
    if (draftId) {
      backendSyncRef.current = new BackendSyncService(draftId);
    }
  }, [setClips, setSelectedClipId, draftId]);
  
  // 更新 draftId
  useEffect(() => {
    if (backendSyncRef.current && draftId) {
      backendSyncRef.current.setDraftId(draftId);
    } else if (draftId) {
      backendSyncRef.current = new BackendSyncService(draftId);
    }
  }, [draftId]);
  
  // ========================================================================
  //                              操作方法
  // ========================================================================
  
  /**
   * 添加素材
   */
  const addClip = useCallback(async (asset: ImportAssetData, insertIndex?: number): Promise<boolean> => {
    if (!stateManagerRef.current || !backendSyncRef.current || !undoManagerRef.current) {
      console.warn('[useUndoManager] 管理器未初始化');
      return false;
    }
    
    const command = new AddClipCommand(
      asset,
      insertIndex ?? clipsRef.current.length,
      stateManagerRef.current,
      backendSyncRef.current,
    );
    
    return undoManagerRef.current.execute(command);
  }, []);
  
  /**
   * 添加本地文件
   */
  const addLocalFile = useCallback(async (fileData: LocalFileData, insertIndex?: number): Promise<boolean> => {
    if (!stateManagerRef.current || !backendSyncRef.current || !undoManagerRef.current) {
      console.warn('[useUndoManager] 管理器未初始化');
      return false;
    }
    
    const command = new AddLocalFileCommand(
      fileData,
      insertIndex ?? clipsRef.current.length,
      stateManagerRef.current,
      backendSyncRef.current,
    );
    
    return undoManagerRef.current.execute(command);
  }, []);
  
  /**
   * 删除素材
   */
  const deleteClip = useCallback(async (clipId: string): Promise<boolean> => {
    if (!stateManagerRef.current || !backendSyncRef.current || !undoManagerRef.current) {
      console.warn('[useUndoManager] 管理器未初始化');
      return false;
    }
    
    const command = new DeleteClipCommand(
      clipId,
      stateManagerRef.current,
      backendSyncRef.current,
    );
    
    return undoManagerRef.current.execute(command);
  }, []);
  
  /**
   * 移动素材
   */
  const moveClip = useCallback(async (clipId: string, fromIndex: number, toIndex: number): Promise<boolean> => {
    if (!stateManagerRef.current || !backendSyncRef.current || !undoManagerRef.current) {
      console.warn('[useUndoManager] 管理器未初始化');
      return false;
    }
    
    const command = new MoveClipCommand(
      clipId,
      fromIndex,
      toIndex,
      stateManagerRef.current,
      backendSyncRef.current,
    );
    
    return undoManagerRef.current.execute(command);
  }, []);
  
  /**
   * 调整素材时长
   */
  const resizeClip = useCallback(async (clipId: string, newDuration: number): Promise<boolean> => {
    if (!stateManagerRef.current || !backendSyncRef.current || !undoManagerRef.current) {
      console.warn('[useUndoManager] 管理器未初始化');
      return false;
    }
    
    const command = new ResizeClipCommand(
      clipId,
      newDuration,
      stateManagerRef.current,
      backendSyncRef.current,
    );
    
    return undoManagerRef.current.execute(command);
  }, []);
  
  /**
   * 撤销
   */
  const undo = useCallback(async (): Promise<boolean> => {
    if (!undoManagerRef.current) {
      console.warn('[useUndoManager] 管理器未初始化');
      return false;
    }
    
    return undoManagerRef.current.undo();
  }, []);
  
  /**
   * 重做
   */
  const redo = useCallback(async (): Promise<boolean> => {
    if (!undoManagerRef.current) {
      console.warn('[useUndoManager] 管理器未初始化');
      return false;
    }
    
    return undoManagerRef.current.redo();
  }, []);
  
  /**
   * 清空历史
   */
  const clearHistory = useCallback((): void => {
    undoManagerRef.current?.clear();
  }, []);
  
  // ========================================================================
  //                              返回值
  // ========================================================================
  
  return {
    // 操作方法
    addClip,
    addLocalFile,
    deleteClip,
    moveClip,
    resizeClip,
    
    // 撤销/重做
    undo,
    redo,
    
    // 状态
    canUndo: undoManagerRef.current?.canUndo ?? false,
    canRedo: undoManagerRef.current?.canRedo ?? false,
    isBusy: undoManagerRef.current?.isBusy ?? false,
    history: undoManagerRef.current?.history ?? [],
    
    // 清空历史
    clearHistory,
  };
}
