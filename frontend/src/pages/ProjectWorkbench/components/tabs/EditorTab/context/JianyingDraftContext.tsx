/**
 * JianyingDraftContext - 剪映草稿状态管理（完整版）
 * 
 * 核心职责：
 * - 管理草稿数据状态（与后端同步）
 * - 提供 CRUD 操作方法
 * - 实现乐观更新策略
 * - 支持撤销/重做（基于 Command Pattern）
 * - 管理导出功能
 */

import React, {
  createContext,
  useContext,
  useState,
  useCallback,
  useRef,
  useMemo,
  useEffect,
  ReactNode,
} from 'react';
import {
  jianyingDraftApi,
  SimplifiedDraftView,
  SimplifiedClip,
  ShotAsset,
} from '../services/jianyingDraftApi';
import { getFileServeUrl } from '@/utils/imageUrl';

// 撤销系统导入
import { UndoManager } from '../undo/UndoManager';
import { TimelineStateManager } from '../undo/TimelineStateManager';
import { BackendSyncService } from '../undo/BackendSyncService';
import {
  AddClipCommand,
  AddLocalFileCommand,
  DeleteClipCommand,
  MoveClipCommand,
  ResizeClipCommand,
  BatchCommand,
} from '../undo/commands';

// ============================================================================
//                              常量
// ============================================================================

const MICROSECONDS_PER_SECOND = 1_000_000;
const DEFAULT_IMAGE_DURATION_MICROS = 5_000_000; // 5秒
const DEFAULT_VIDEO_DURATION_MICROS = 5_000_000; // 5秒
const MAX_HISTORY_LENGTH = 50;

// ============================================================================
//                              类型定义
// ============================================================================

// 兼容 useEditorState 的 TimelineClip 格式
export interface TimelineClip {
  id: string;
  assetId: string;
  assetType: 'image' | 'video';
  startTime: number;        // 微秒
  duration: number;         // 微秒
  thumbnailUrl: string;
  sourceUrl: string;
  shotId: number;
  sceneId: number;
  shotNumber: number;
  hasAudio?: boolean;
  isLocal?: boolean;
  localFile?: File;
}

// 导入素材数据（兼容 useEditorState）
export interface ImportAssetData {
  assetId: string;
  assetType: 'image' | 'video';
  thumbnailUrl: string;
  sourceUrl: string;
  filePath?: string;       // 本地文件路径（用于导出到剪映）
  shotId: number;
  sceneId: number;
  shotNumber: number;
  duration?: number;       // 秒
  hasAudio?: boolean;
}

// 本地文件导入数据
export interface LocalFileData {
  file: File;
  type: 'image' | 'video';
  objectUrl: string;
  thumbnailUrl: string;
  duration?: number;       // 秒
  hasAudio?: boolean;
}

// 历史记录项
interface HistoryEntry {
  clips: TimelineClip[];
  timestamp: number;
}

// Context 值类型
interface JianyingDraftContextValue {
  // 草稿数据
  draftView: SimplifiedDraftView | null;
  clips: TimelineClip[];
  selectedClipId: string | null;          // 主选中（最后选中的），向后兼容
  selectedClipIds: string[];              // 所有选中的片段 ID 列表
  
  // 加载状态
  isLoading: boolean;
  isSaving: boolean;
  isExporting: boolean;
  error: string | null;
  
  // 撤销/重做
  canUndo: boolean;
  canRedo: boolean;
  
  // 计算属性
  totalDuration: number;
  
  // 草稿操作
  loadDraft: (projectId: string, projectName: string, shotAssets?: ShotAsset[]) => Promise<boolean>;
  resetDraft: (projectId: string, projectName: string, shotAssets?: ShotAsset[]) => Promise<boolean>;
  refreshDraft: () => Promise<void>;
  
  // 片段操作（与 useEditorState 兼容）
  addClip: (asset: ImportAssetData, insertIndex?: number) => void;
  addLocalFile: (fileData: LocalFileData, insertIndex?: number) => void;
  removeClip: (clipId: string) => void;
  removeSelectedClip: () => void;
  removeSelectedClips: () => void;         // 批量删除所有选中的片段
  moveClip: (clipId: string, newIndex: number) => void;
  updateClipDuration: (clipId: string, duration: number) => void;
  splitClip: (clipId: string, splitTime: number) => void;  // 在指定时间点分割片段
  
  // 批量操作
  addClipsFromAssets: (assets: ImportAssetData[]) => void;
  clearAllClips: () => void;
  initializeFromAssets: (assets: ImportAssetData[]) => void;
  
  // 选择操作
  selectClip: (clipId: string | null) => void;             // 单选（清除其它选择）
  toggleClipSelection: (clipId: string) => void;           // 切换选中状态（Ctrl/Cmd+点击）
  selectClipRange: (clipId: string) => void;               // 范围选择（Shift+点击）
  selectAllClips: () => void;                               // 全选（Ctrl/Cmd+A）
  clearSelection: () => void;                               // 清除所有选择
  
  // 历史操作
  undo: () => void;
  redo: () => void;
  
  // 导出操作
  exportToJianying: (targetFolder?: string) => Promise<ExportResult>;
  
  // 工具方法
  clearError: () => void;
}

interface ExportResult {
  success: boolean;
  path: string;
  message: string;
}

// ============================================================================
//                              工具函数
// ============================================================================

function generateClipId(): string {
  return `clip-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}

// SimplifiedClip → TimelineClip 转换
// 使用后端文件服务 API 将本地路径转为可访问的 HTTP URL
function simplifiedToTimeline(clip: SimplifiedClip): TimelineClip {
  return {
    id: clip.id,
    assetId: clip.material_id,
    assetType: clip.type,
    startTime: clip.start_time,
    duration: clip.duration,
    // 使用统一的文件服务机制，通过 HTTP 访问本地文件
    thumbnailUrl: getFileServeUrl(clip.thumbnail_url) || '',
    sourceUrl: getFileServeUrl(clip.source_path) || '',
    shotId: clip.shot_id || -1,
    sceneId: clip.scene_id || -1,
    shotNumber: clip.shot_number || -1,
    hasAudio: clip.has_audio,
  };
}

// 重新计算 startTime（带数据校验）
function recalculateStartTimes(clips: TimelineClip[]): TimelineClip[] {
  let currentTime = 0;
  
  // 最大允许的单片段时长：1小时
  const MAX_CLIP_DURATION = 3600 * MICROSECONDS_PER_SECOND;
  // 最小片段时长：0.1秒
  const MIN_CLIP_DURATION = 0.1 * MICROSECONDS_PER_SECOND;
  
  return clips.map(clip => {
    // 校验 duration 是否在合理范围内
    let validDuration = clip.duration;
    
    if (!Number.isFinite(validDuration) || validDuration <= 0) {
      console.warn('[recalculateStartTimes] 无效的 duration:', clip.id, clip.duration);
      validDuration = DEFAULT_IMAGE_DURATION_MICROS; // 默认 5 秒
    } else if (validDuration > MAX_CLIP_DURATION) {
      console.warn('[recalculateStartTimes] duration 超过最大值，已修正:', clip.id, clip.duration / MICROSECONDS_PER_SECOND, 's');
      validDuration = MAX_CLIP_DURATION;
    } else if (validDuration < MIN_CLIP_DURATION) {
      validDuration = MIN_CLIP_DURATION;
    }
    
    const newClip = { ...clip, startTime: currentTime, duration: validDuration };
    currentTime += validDuration;
    return newClip;
  });
}

// ============================================================================
//                              Context
// ============================================================================

const JianyingDraftContext = createContext<JianyingDraftContextValue | null>(null);

// ============================================================================
//                              Provider
// ============================================================================

interface JianyingDraftProviderProps {
  children: ReactNode;
}

export function JianyingDraftProvider({ children }: JianyingDraftProviderProps) {
  // 草稿数据
  const [draftView, setDraftView] = useState<SimplifiedDraftView | null>(null);
  const [clips, setClips] = useState<TimelineClip[]>([]);
  const [selectedClipIds, setSelectedClipIds] = useState<string[]>([]);
  
  // 主选中项（最后选中的），向后兼容
  const selectedClipId = selectedClipIds.length > 0 ? selectedClipIds[selectedClipIds.length - 1] : null;
  
  // 加载状态
  const [isLoading, setIsLoading] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isExporting, setIsExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  
  // ========================================================================
  //                    撤销系统（基于 Command Pattern）
  // ========================================================================
  
  // 版本号（用于触发 canUndo/canRedo 更新）
  const [undoVersion, setUndoVersion] = useState(0);
  
  // Refs 用于保持最新值（供 Command 使用）
  const clipsRef = useRef(clips);
  const selectedClipIdsRef = useRef(selectedClipIds);
  // 保持 selectedClipIdRef 兼容旧逻辑
  const selectedClipIdRef = useRef(selectedClipId);
  
  // 更新 refs
  useEffect(() => {
    clipsRef.current = clips;
  }, [clips]);
  
  useEffect(() => {
    selectedClipIdsRef.current = selectedClipIds;
    selectedClipIdRef.current = selectedClipIds.length > 0 ? selectedClipIds[selectedClipIds.length - 1] : null;
  }, [selectedClipIds]);
  
  // 撤销管理器实例
  const undoManagerRef = useRef<UndoManager | null>(null);
  const stateManagerRef = useRef<TimelineStateManager | null>(null);
  const backendSyncRef = useRef<BackendSyncService | null>(null);
  
  // 初始化 UndoManager（只创建一次）
  useEffect(() => {
    if (!undoManagerRef.current) {
      undoManagerRef.current = new UndoManager({
        maxHistoryLength: MAX_HISTORY_LENGTH,
        mergeWindowMs: 300,
        autoRollbackOnError: true,
      });
      
      // 订阅变化以触发重渲染
      undoManagerRef.current.subscribe(() => {
        setUndoVersion(v => v + 1);
      });
    }
  }, []);
  
  // 创建/更新 StateManager 和 BackendSyncService
  useEffect(() => {
    stateManagerRef.current = new TimelineStateManager(
      () => clipsRef.current,
      (newClips) => {
        // 同步更新 ref（避免异步 useEffect 导致的数据不一致）
        clipsRef.current = newClips;
        setClips(newClips);
      },
      () => selectedClipIdRef.current,
      (id) => {
        // 同步更新 ref（兼容旧接口，单选）
        selectedClipIdRef.current = id;
        setSelectedClipIds(id ? [id] : []);
      },
    );
  }, []);
  
  // 更新 BackendSyncService 的 draftId
  useEffect(() => {
    if (draftView?.draft_id) {
      if (backendSyncRef.current) {
        backendSyncRef.current.setDraftId(draftView.draft_id);
      } else {
        backendSyncRef.current = new BackendSyncService(draftView.draft_id);
      }
    }
  }, [draftView?.draft_id]);

  // ========================================================================
  //                              草稿操作
  // ========================================================================

  const loadDraft = useCallback(async (
    projectId: string,
    projectName: string,
    shotAssets?: ShotAsset[],
  ): Promise<boolean> => {
    setIsLoading(true);
    setError(null);
    
    try {
      const response = await jianyingDraftApi.loadOrCreateDraft(
        projectId,
        projectName,
        shotAssets,
      );
      
      if (response.success && response.data) {
        setDraftView(response.data);
        
        // 转换为 TimelineClip 格式
        const timelineClips = response.data.clips.map(simplifiedToTimeline);
        setClips(timelineClips);
        
        // 重置撤销历史
        undoManagerRef.current?.clear();
        
        return true;
      } else {
        setError(response.message || '加载草稿失败');
        return false;
      }
    } catch (err) {
      console.error('加载草稿失败:', err);
      setError('加载草稿失败，请检查网络连接');
      return false;
    } finally {
      setIsLoading(false);
    }
  }, []);

  const resetDraft = useCallback(async (
    projectId: string,
    projectName: string,
    shotAssets?: ShotAsset[],
  ): Promise<boolean> => {
    setIsLoading(true);
    setError(null);
    
    try {
      // 1. 删除现有草稿
      await jianyingDraftApi.deleteDraft(projectId);
      
      // 2. 重新创建草稿
      const response = await jianyingDraftApi.loadOrCreateDraft(
        projectId,
        projectName,
        shotAssets,
      );
      
      if (response.success && response.data) {
        setDraftView(response.data);
        
        // 转换为 TimelineClip 格式
        const timelineClips = response.data.clips.map(simplifiedToTimeline);
        setClips(timelineClips);
        
        // 重置撤销历史
        undoManagerRef.current?.clear();
        
        return true;
      } else {
        setError(response.message || '重置草稿失败');
        return false;
      }
    } catch (err) {
      console.error('重置草稿失败:', err);
      setError('重置草稿失败，请检查网络连接');
      return false;
    } finally {
      setIsLoading(false);
    }
  }, []);

  const refreshDraft = useCallback(async () => {
    if (!draftView) return;
    
    try {
      const response = await jianyingDraftApi.getDraft(draftView.draft_id);
      if (response.success && response.data) {
        setDraftView(response.data);
        const timelineClips = response.data.clips.map(simplifiedToTimeline);
        setClips(timelineClips);
      }
    } catch (err) {
      console.error('刷新草稿失败:', err);
    }
  }, [draftView]);

  // ========================================================================
  //                              片段操作
  // ========================================================================

  const addClip = useCallback(async (asset: ImportAssetData, insertIndex?: number) => {
    // 使用 Command Pattern 添加素材
    if (!stateManagerRef.current || !backendSyncRef.current || !undoManagerRef.current) {
      console.warn('[JianyingDraft] 撤销系统未初始化，使用回退方案');
      // 回退方案：直接添加（不支持撤销）
      setClips(prev => {
        const durationMicros = asset.duration 
          ? Math.round(asset.duration * MICROSECONDS_PER_SECOND)
          : (asset.assetType === 'video' ? DEFAULT_VIDEO_DURATION_MICROS : DEFAULT_IMAGE_DURATION_MICROS);
        
        const newClip: TimelineClip = {
          id: generateClipId(),
          assetId: asset.assetId,
          assetType: asset.assetType,
          startTime: 0,
          duration: durationMicros,
          thumbnailUrl: asset.thumbnailUrl,
          sourceUrl: asset.sourceUrl,
          shotId: asset.shotId,
          sceneId: asset.sceneId,
          shotNumber: asset.shotNumber,
          hasAudio: asset.hasAudio,
        };
        
        const newClips = [...prev];
        if (insertIndex !== undefined && insertIndex >= 0 && insertIndex <= prev.length) {
          newClips.splice(insertIndex, 0, newClip);
        } else {
          newClips.push(newClip);
        }
        return recalculateStartTimes(newClips);
      });
      return;
    }
    
    const command = new AddClipCommand(
      asset,
      insertIndex ?? clipsRef.current.length,
      stateManagerRef.current,
      backendSyncRef.current,
    );
    
    await undoManagerRef.current.execute(command);
  }, []);

  const addLocalFile = useCallback(async (fileData: LocalFileData, insertIndex?: number) => {
    // 使用 Command Pattern 添加本地文件
    if (!stateManagerRef.current || !backendSyncRef.current || !undoManagerRef.current) {
      console.warn('[JianyingDraft] 撤销系统未初始化，使用回退方案');
      setClips(prev => {
        const durationMicros = fileData.duration 
          ? Math.round(fileData.duration * MICROSECONDS_PER_SECOND)
          : (fileData.type === 'video' ? DEFAULT_VIDEO_DURATION_MICROS : DEFAULT_IMAGE_DURATION_MICROS);
        
        const newClip: TimelineClip = {
          id: generateClipId(),
          assetId: `local-${Date.now()}`,
          assetType: fileData.type,
          startTime: 0,
          duration: durationMicros,
          thumbnailUrl: fileData.thumbnailUrl,
          sourceUrl: fileData.objectUrl,
          shotId: -1,
          sceneId: -1,
          shotNumber: -1,
          hasAudio: fileData.hasAudio,
          isLocal: true,
          localFile: fileData.file,
        };
        
        const newClips = [...prev];
        if (insertIndex !== undefined && insertIndex >= 0 && insertIndex <= prev.length) {
          newClips.splice(insertIndex, 0, newClip);
        } else {
          newClips.push(newClip);
        }
        return recalculateStartTimes(newClips);
      });
      return;
    }
    
    const command = new AddLocalFileCommand(
      fileData,
      insertIndex ?? clipsRef.current.length,
      stateManagerRef.current,
      backendSyncRef.current,
    );
    
    await undoManagerRef.current.execute(command);
  }, []);

  const removeClip = useCallback(async (clipId: string) => {
    // 使用 Command Pattern 删除素材
    if (!stateManagerRef.current || !backendSyncRef.current || !undoManagerRef.current) {
      console.warn('[JianyingDraft] 撤销系统未初始化，使用回退方案');
      setSelectedClipIds(prev => prev.filter(id => id !== clipId));
      setClips(prev => {
        const newClips = prev.filter(c => c.id !== clipId);
        return recalculateStartTimes(newClips);
      });
      return;
    }
    
    const command = new DeleteClipCommand(
      clipId,
      stateManagerRef.current,
      backendSyncRef.current,
    );
    
    await undoManagerRef.current.execute(command);
    // 从选中列表中移除
    setSelectedClipIds(prev => prev.filter(id => id !== clipId));
  }, []);

  const removeSelectedClip = useCallback(() => {
    if (selectedClipId) {
      removeClip(selectedClipId);
    }
  }, [selectedClipId, removeClip]);

  // 批量删除所有选中片段
  const removeSelectedClips = useCallback(async () => {
    const idsToDelete = selectedClipIdsRef.current;
    if (idsToDelete.length === 0) return;
    
    // 单个选中时走原有逻辑
    if (idsToDelete.length === 1) {
      removeClip(idsToDelete[0]);
      return;
    }
    
    // 多个选中时使用 BatchCommand
    if (!stateManagerRef.current || !backendSyncRef.current || !undoManagerRef.current) {
      console.warn('[JianyingDraft] 撤销系统未初始化，使用回退方案');
      setSelectedClipIds([]);
      setClips(prev => {
        const idSet = new Set(idsToDelete);
        const newClips = prev.filter(c => !idSet.has(c.id));
        return recalculateStartTimes(newClips);
      });
      return;
    }
    
    const deleteCommands = idsToDelete.map(clipId => 
      new DeleteClipCommand(
        clipId,
        stateManagerRef.current!,
        backendSyncRef.current!,
      )
    );
    
    const batchCommand = new BatchCommand(
      deleteCommands,
      `批量删除 ${idsToDelete.length} 个片段`,
      stateManagerRef.current,
      backendSyncRef.current,
    );
    
    await undoManagerRef.current.execute(batchCommand);
    setSelectedClipIds([]);
  }, [removeClip]);

  const moveClip = useCallback(async (clipId: string, newIndex: number) => {
    // 使用 Command Pattern 移动素材
    const currentIndex = clipsRef.current.findIndex(c => c.id === clipId);
    if (currentIndex === -1 || currentIndex === newIndex) return;
    
    if (!stateManagerRef.current || !backendSyncRef.current || !undoManagerRef.current) {
      console.warn('[JianyingDraft] 撤销系统未初始化，使用回退方案');
      setClips(prev => {
        const newClips = [...prev];
        const [clip] = newClips.splice(currentIndex, 1);
        newClips.splice(newIndex, 0, clip);
        return recalculateStartTimes(newClips);
      });
      return;
    }
    
    const command = new MoveClipCommand(
      clipId,
      currentIndex,
      newIndex,
      stateManagerRef.current,
      backendSyncRef.current,
    );
    
    await undoManagerRef.current.execute(command);
  }, []);

  const updateClipDuration = useCallback(async (clipId: string, duration: number) => {
    // 使用 Command Pattern 更新时长
    if (!stateManagerRef.current || !backendSyncRef.current || !undoManagerRef.current) {
      console.warn('[JianyingDraft] 撤销系统未初始化，使用回退方案');
      setClips(prev => {
        const newClips = prev.map(clip => 
          clip.id === clipId ? { ...clip, duration } : clip
        );
        return recalculateStartTimes(newClips);
      });
      return;
    }
    
    const command = new ResizeClipCommand(
      clipId,
      duration,
      stateManagerRef.current,
      backendSyncRef.current,
    );
    
    await undoManagerRef.current.execute(command);
  }, []);

  // 分割片段：在指定时间点将片段一分为二
  // TODO: 未来可以实现 SplitClipCommand
  const splitClip = useCallback(async (clipId: string, splitTime: number) => {
    if (!stateManagerRef.current || !backendSyncRef.current) {
      console.warn('[JianyingDraft] 撤销系统未初始化');
      return;
    }
    
    const result = stateManagerRef.current.splitClip(clipId, splitTime);
    if (result) {
      // 同步到后端
      const clipIds = clipsRef.current.map(c => c.id);
      await backendSyncRef.current.syncState(clipIds);
    }
  }, []);

  // ========================================================================
  //                              批量操作
  // ========================================================================

  const addClipsFromAssets = useCallback(async (assets: ImportAssetData[]) => {
    if (assets.length === 0) return;
    
    // 批量添加：依次执行 addClip
    for (const asset of assets) {
      await addClip(asset);
    }
  }, [addClip]);

  const initializeFromAssets = useCallback((assets: ImportAssetData[]) => {
    let currentTime = 0;
    
    const newClips = assets.map(asset => {
      const durationMicros = asset.duration 
        ? Math.round(asset.duration * MICROSECONDS_PER_SECOND)
        : (asset.assetType === 'video' ? DEFAULT_VIDEO_DURATION_MICROS : DEFAULT_IMAGE_DURATION_MICROS);
      
      const clip: TimelineClip = {
        id: generateClipId(),
        assetId: asset.assetId,
        assetType: asset.assetType,
        startTime: currentTime,
        duration: durationMicros,
        thumbnailUrl: asset.thumbnailUrl,
        sourceUrl: asset.sourceUrl,
        shotId: asset.shotId,
        sceneId: asset.sceneId,
        shotNumber: asset.shotNumber,
        hasAudio: asset.hasAudio,
      };
      
      currentTime += durationMicros;
      return clip;
    });
    
    setClips(newClips);
    // 清空撤销历史
    undoManagerRef.current?.clear();
  }, []);

  const clearAllClips = useCallback(async () => {
    if (clipsRef.current.length === 0) return;
    
    // 清空所有片段
    setClips([]);
    setSelectedClipIds([]);
    
    // 同步到后端
    if (backendSyncRef.current) {
      await backendSyncRef.current.syncState([]);
    }
  }, []);

  // ========================================================================
  //                              选择操作
  // ========================================================================

  // 单选：清除其它选择，只选中指定片段
  const selectClip = useCallback((clipId: string | null) => {
    setSelectedClipIds(clipId ? [clipId] : []);
  }, []);

  // 切换选中状态（Ctrl/Cmd+点击）
  const toggleClipSelection = useCallback((clipId: string) => {
    setSelectedClipIds(prev => {
      if (prev.includes(clipId)) {
        return prev.filter(id => id !== clipId);
      } else {
        return [...prev, clipId];
      }
    });
  }, []);

  // 范围选择（Shift+点击）：从最后选中的到目标，选中之间所有片段
  const selectClipRange = useCallback((clipId: string) => {
    const currentClips = clipsRef.current;
    const lastSelectedId = selectedClipIdsRef.current.length > 0 
      ? selectedClipIdsRef.current[selectedClipIdsRef.current.length - 1] 
      : null;
    
    if (!lastSelectedId) {
      // 没有已选中的，直接单选
      setSelectedClipIds([clipId]);
      return;
    }
    
    const lastIndex = currentClips.findIndex(c => c.id === lastSelectedId);
    const targetIndex = currentClips.findIndex(c => c.id === clipId);
    
    if (lastIndex === -1 || targetIndex === -1) {
      setSelectedClipIds([clipId]);
      return;
    }
    
    const startIdx = Math.min(lastIndex, targetIndex);
    const endIdx = Math.max(lastIndex, targetIndex);
    
    // 选中范围内所有片段
    const rangeIds = currentClips.slice(startIdx, endIdx + 1).map(c => c.id);
    
    // 合并已有选择和范围选择（去重）
    setSelectedClipIds(prev => {
      const merged = new Set([...prev, ...rangeIds]);
      return Array.from(merged);
    });
  }, []);

  // 全选
  const selectAllClips = useCallback(() => {
    const allIds = clipsRef.current.map(c => c.id);
    setSelectedClipIds(allIds);
  }, []);

  // 清除所有选择
  const clearSelection = useCallback(() => {
    setSelectedClipIds([]);
  }, []);

  // ========================================================================
  //                              历史操作（使用 UndoManager）
  // ========================================================================

  // 使用 undoVersion 触发重新计算
  const canUndo = undoManagerRef.current?.canUndo ?? false;
  const canRedo = undoManagerRef.current?.canRedo ?? false;

  const undo = useCallback(async () => {
    if (!undoManagerRef.current) {
      console.warn('[JianyingDraft] UndoManager 未初始化');
      return;
    }
    
    await undoManagerRef.current.undo();
  }, []);

  const redo = useCallback(async () => {
    if (!undoManagerRef.current) {
      console.warn('[JianyingDraft] UndoManager 未初始化');
      return;
    }
    
    await undoManagerRef.current.redo();
  }, []);

  // ========================================================================
  //                              导出操作
  // ========================================================================

  const exportToJianying = useCallback(async (
    targetFolder?: string,
  ): Promise<ExportResult> => {
    if (!draftView) {
      return { success: false, path: '', message: '没有打开的草稿' };
    }
    
    setIsExporting(true);
    setError(null);
    
    try {
      const response = await jianyingDraftApi.exportToJianying(
        draftView.draft_id,
        targetFolder,
      );
      
      if (!response.success) {
        setError(response.message);
      }
      
      return response;
    } catch (err) {
      console.error('导出失败:', err);
      const message = '导出失败，请检查网络连接';
      setError(message);
      return { success: false, path: '', message };
    } finally {
      setIsExporting(false);
    }
  }, [draftView]);

  // ========================================================================
  //                              工具方法
  // ========================================================================

  const clearError = useCallback(() => {
    setError(null);
  }, []);

  // ========================================================================
  //                              计算属性
  // ========================================================================

  const totalDuration = useMemo(() => {
    if (clips.length === 0) return 30 * MICROSECONDS_PER_SECOND;
    const lastClip = clips[clips.length - 1];
    return Math.max(lastClip.startTime + lastClip.duration, 30 * MICROSECONDS_PER_SECOND);
  }, [clips]);

  // ========================================================================
  //                              Context 值
  // ========================================================================

  const value: JianyingDraftContextValue = {
    // 状态
    draftView,
    clips,
    selectedClipId,
    selectedClipIds,
    isLoading,
    isSaving,
    isExporting,
    error,
    canUndo,
    canRedo,
    totalDuration,
    
    // 方法
    loadDraft,
    resetDraft,
    refreshDraft,
    addClip,
    addLocalFile,
    removeClip,
    removeSelectedClip,
    removeSelectedClips,
    moveClip,
    updateClipDuration,
    splitClip,
    addClipsFromAssets,
    clearAllClips,
    initializeFromAssets,
    selectClip,
    toggleClipSelection,
    selectClipRange,
    selectAllClips,
    clearSelection,
    undo,
    redo,
    exportToJianying,
    clearError,
  };

  return (
    <JianyingDraftContext.Provider value={value}>
      {children}
    </JianyingDraftContext.Provider>
  );
}

// ============================================================================
//                              Hook
// ============================================================================

export function useJianyingDraft(): JianyingDraftContextValue {
  const context = useContext(JianyingDraftContext);
  
  if (!context) {
    throw new Error('useJianyingDraft must be used within a JianyingDraftProvider');
  }
  
  return context;
}

export default JianyingDraftContext;
