/**
 * JianyingDraftContext - 剪映草稿状态管理（完整版）
 * 
 * 核心职责：
 * - 管理草稿数据状态（与后端同步）
 * - 提供 CRUD 操作方法
 * - 实现乐观更新策略
 * - 支持撤销/重做
 * - 管理导出功能
 */

import React, {
  createContext,
  useContext,
  useState,
  useCallback,
  useRef,
  useMemo,
  ReactNode,
} from 'react';
import {
  jianyingDraftApi,
  SimplifiedDraftView,
  SimplifiedClip,
  ShotAsset,
} from '../services/jianyingDraftApi';
import { getFileServeUrl } from '@/utils/imageUrl';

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
  selectedClipId: string | null;
  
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
  moveClip: (clipId: string, newIndex: number) => void;
  updateClipDuration: (clipId: string, duration: number) => void;
  splitClip: (clipId: string, splitTime: number) => void;  // 在指定时间点分割片段
  
  // 批量操作
  addClipsFromAssets: (assets: ImportAssetData[]) => void;
  clearAllClips: () => void;
  initializeFromAssets: (assets: ImportAssetData[]) => void;
  
  // 选择操作
  selectClip: (clipId: string | null) => void;
  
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
  const [selectedClipId, setSelectedClipId] = useState<string | null>(null);
  
  // 加载状态
  const [isLoading, setIsLoading] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isExporting, setIsExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  
  // 历史记录
  const historyRef = useRef<HistoryEntry[]>([]);
  const historyIndexRef = useRef<number>(-1);
  const [historyVersion, setHistoryVersion] = useState(0);

  // 后台同步队列（防止频繁调用 API）
  const syncTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const pendingSyncRef = useRef<boolean>(false);

  // 保存历史记录
  const saveHistory = useCallback((currentClips: TimelineClip[]) => {
    // 截断 redo 栈
    historyRef.current = historyRef.current.slice(0, historyIndexRef.current + 1);
    
    // 添加新记录
    historyRef.current.push({
      clips: JSON.parse(JSON.stringify(currentClips)),
      timestamp: Date.now(),
    });
    
    // 限制历史长度
    if (historyRef.current.length > MAX_HISTORY_LENGTH) {
      historyRef.current.shift();
    } else {
      historyIndexRef.current++;
    }
    
    setHistoryVersion(v => v + 1);
  }, []);

  // 后台同步到后端（防抖）
  const syncToBackend = useCallback(() => {
    if (!draftView) return;
    
    pendingSyncRef.current = true;
    
    if (syncTimeoutRef.current) {
      clearTimeout(syncTimeoutRef.current);
    }
    
    syncTimeoutRef.current = setTimeout(async () => {
      if (!pendingSyncRef.current) return;
      pendingSyncRef.current = false;
      
      try {
        // 重排片段顺序
        const clipIds = clips.map(c => c.id);
        await jianyingDraftApi.reorderClips(draftView.draft_id, clipIds);
      } catch (err) {
        console.error('后台同步失败:', err);
      }
    }, 500);
  }, [draftView, clips]);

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
        
        // 重置历史
        historyRef.current = [];
        historyIndexRef.current = -1;
        setHistoryVersion(v => v + 1);
        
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
        
        // 重置历史
        historyRef.current = [];
        historyIndexRef.current = -1;
        setHistoryVersion(v => v + 1);
        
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
    // 1. 先乐观更新前端 UI
    const tempId = generateClipId();
    
    setClips(prev => {
      saveHistory(prev);
      
      const durationMicros = asset.duration 
        ? Math.round(asset.duration * MICROSECONDS_PER_SECOND)
        : (asset.assetType === 'video' ? DEFAULT_VIDEO_DURATION_MICROS : DEFAULT_IMAGE_DURATION_MICROS);
      
      const newClip: TimelineClip = {
        id: tempId,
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
    
    // 2. 同步到后端（关键：调用 addClip API）
    if (draftView) {
      try {
        const durationMicros = asset.duration 
          ? Math.round(asset.duration * MICROSECONDS_PER_SECOND)
          : undefined;
        
        // 优先使用本地文件路径，其次使用 URL（后端需要本地路径来复制素材）
        const sourcePath = asset.filePath || asset.sourceUrl;
        
        const response = await jianyingDraftApi.addClip(draftView.draft_id, {
          type: asset.assetType,
          source_path: sourcePath,
          duration: durationMicros,
          insert_index: insertIndex ?? -1,
          shot_id: asset.shotId,
          scene_id: asset.sceneId,
          shot_number: asset.shotNumber,
          thumbnail_url: asset.thumbnailUrl,
        });
        
        if (response.success && response.data) {
          // 3. 用后端返回的真实数据更新前端（确保 ID 同步）
          const serverClips = response.data.clips.map(simplifiedToTimeline);
          setClips(serverClips);
          console.log('[JianyingDraft] 片段已同步到后端，共', serverClips.length, '个片段');
        } else {
          console.error('[JianyingDraft] 添加片段到后端失败:', response.message);
        }
      } catch (err) {
        console.error('[JianyingDraft] 添加片段到后端异常:', err);
      }
    }
  }, [saveHistory, draftView]);

  const addLocalFile = useCallback((fileData: LocalFileData, insertIndex?: number) => {
    setClips(prev => {
      saveHistory(prev);
      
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
  }, [saveHistory]);

  const removeClip = useCallback(async (clipId: string) => {
    // 先清除选中状态（避免嵌套状态更新）
    if (selectedClipId === clipId) {
      setSelectedClipId(null);
    }
    
    // 1. 先乐观更新前端 UI
    setClips(prev => {
      const index = prev.findIndex(c => c.id === clipId);
      if (index === -1) {
        console.warn('[JianyingDraft] 尝试删除不存在的片段:', clipId);
        return prev;
      }
      
      saveHistory(prev);
      
      const newClips = prev.filter(c => c.id !== clipId);
      console.log('[JianyingDraft] 删除片段:', clipId, '剩余片段数:', newClips.length);
      
      return recalculateStartTimes(newClips);
    });
    
    // 2. 同步到后端（调用 removeClip API）
    if (draftView) {
      try {
        const response = await jianyingDraftApi.removeClip(draftView.draft_id, clipId);
        
        if (response.success && response.data) {
          // 用后端返回的真实数据更新前端
          const serverClips = response.data.clips.map(simplifiedToTimeline);
          setClips(serverClips);
          console.log('[JianyingDraft] 删除已同步到后端，剩余', serverClips.length, '个片段');
        } else {
          console.error('[JianyingDraft] 删除片段后端同步失败:', response.message);
        }
      } catch (err) {
        console.error('[JianyingDraft] 删除片段后端同步异常:', err);
      }
    }
  }, [saveHistory, selectedClipId, draftView]);

  const removeSelectedClip = useCallback(() => {
    if (selectedClipId) {
      removeClip(selectedClipId);
    }
  }, [selectedClipId, removeClip]);

  const moveClip = useCallback((clipId: string, newIndex: number) => {
    setClips(prev => {
      const currentIndex = prev.findIndex(c => c.id === clipId);
      if (currentIndex === -1 || currentIndex === newIndex) return prev;
      
      saveHistory(prev);
      
      const newClips = [...prev];
      const [clip] = newClips.splice(currentIndex, 1);
      newClips.splice(newIndex, 0, clip);
      
      return recalculateStartTimes(newClips);
    });
    
    syncToBackend();
  }, [saveHistory, syncToBackend]);

  const updateClipDuration = useCallback((clipId: string, duration: number) => {
    setClips(prev => {
      const index = prev.findIndex(c => c.id === clipId);
      if (index === -1) return prev;
      
      saveHistory(prev);
      
      const newClips = prev.map(clip => 
        clip.id === clipId ? { ...clip, duration } : clip
      );
      
      return recalculateStartTimes(newClips);
    });
    
    syncToBackend();
  }, [saveHistory, syncToBackend]);

  // 分割片段：在指定时间点将片段一分为二
  const splitClip = useCallback((clipId: string, splitTime: number) => {
    setClips(prev => {
      const index = prev.findIndex(c => c.id === clipId);
      if (index === -1) return prev;
      
      const clip = prev[index];
      const clipEndTime = clip.startTime + clip.duration;
      
      // 检查分割点是否在片段范围内
      if (splitTime <= clip.startTime || splitTime >= clipEndTime) {
        console.warn('[JianyingDraftContext] 分割点不在片段范围内:', splitTime, clip.startTime, clipEndTime);
        return prev;
      }
      
      saveHistory(prev);
      
      // 创建两个新片段
      const firstDuration = splitTime - clip.startTime;
      const secondDuration = clipEndTime - splitTime;
      
      const firstClip: TimelineClip = {
        ...clip,
        duration: firstDuration,
      };
      
      const secondClip: TimelineClip = {
        ...clip,
        id: generateClipId(),
        startTime: splitTime,
        duration: secondDuration,
      };
      
      // 替换原片段为两个新片段
      const newClips = [
        ...prev.slice(0, index),
        firstClip,
        secondClip,
        ...prev.slice(index + 1),
      ];
      
      return recalculateStartTimes(newClips);
    });
    
    // 选中第二个片段（分割后的后半部分）
    syncToBackend();
  }, [saveHistory, syncToBackend]);

  // ========================================================================
  //                              批量操作
  // ========================================================================

  const addClipsFromAssets = useCallback((assets: ImportAssetData[]) => {
    if (assets.length === 0) return;
    
    setClips(prev => {
      saveHistory(prev);
      
      let currentTime = prev.length > 0 
        ? prev[prev.length - 1].startTime + prev[prev.length - 1].duration 
        : 0;
      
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
      
      return [...prev, ...newClips];
    });
    
    syncToBackend();
  }, [saveHistory, syncToBackend]);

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
    historyRef.current = [];
    historyIndexRef.current = -1;
    setHistoryVersion(v => v + 1);
  }, []);

  const clearAllClips = useCallback(() => {
    setClips(prev => {
      if (prev.length === 0) return prev;
      saveHistory(prev);
      return [];
    });
    setSelectedClipId(null);
    syncToBackend();
  }, [saveHistory, syncToBackend]);

  // ========================================================================
  //                              选择操作
  // ========================================================================

  const selectClip = useCallback((clipId: string | null) => {
    setSelectedClipId(clipId);
  }, []);

  // ========================================================================
  //                              历史操作
  // ========================================================================

  const canUndo = historyIndexRef.current >= 0;
  const canRedo = historyIndexRef.current < historyRef.current.length - 1;

  const undo = useCallback(() => {
    if (!canUndo) return;
    
    // 如果是第一次 undo，先保存当前状态
    if (historyIndexRef.current === historyRef.current.length - 1) {
      historyRef.current.push({
        clips: JSON.parse(JSON.stringify(clips)),
        timestamp: Date.now(),
      });
    }
    
    const entry = historyRef.current[historyIndexRef.current];
    setClips(entry.clips);
    historyIndexRef.current--;
    setHistoryVersion(v => v + 1);
    setSelectedClipId(null);
    
    syncToBackend();
  }, [canUndo, clips, syncToBackend]);

  const redo = useCallback(() => {
    if (!canRedo) return;
    
    historyIndexRef.current++;
    const entry = historyRef.current[historyIndexRef.current + 1];
    if (entry) {
      setClips(entry.clips);
    }
    setHistoryVersion(v => v + 1);
    
    syncToBackend();
  }, [canRedo, syncToBackend]);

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
    moveClip,
    updateClipDuration,
    splitClip,
    addClipsFromAssets,
    clearAllClips,
    initializeFromAssets,
    selectClip,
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
