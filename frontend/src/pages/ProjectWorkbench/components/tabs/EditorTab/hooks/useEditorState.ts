/**
 * useEditorState - 编辑器状态管理 Hook
 * 
 * 核心功能：
 * - 管理轨道片段(clips)状态
 * - 操作历史管理（撤回/重做）
 * - 提供增删改操作方法
 * - 支持本地文件导入
 */
import { useState, useCallback, useRef, useMemo } from 'react';

// 时间常量
const MICROSECONDS_PER_SECOND = 1_000_000;
const DEFAULT_IMAGE_DURATION_MICROS = 5_000_000; // 5秒
const DEFAULT_VIDEO_DURATION_MICROS = 5_000_000; // 5秒
const MAX_HISTORY_LENGTH = 50; // 最大历史记录数

// ========== 类型定义 ==========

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
  // 本地文件标记
  isLocal?: boolean;
  localFile?: File;
}

// 操作类型
type OperationType = 
  | 'add_clip'
  | 'remove_clip'
  | 'move_clip'
  | 'batch_add'
  | 'batch_remove'
  | 'reorder';

// 历史记录项
interface HistoryEntry {
  type: OperationType;
  timestamp: number;
  clips: TimelineClip[];  // 操作前的完整状态
}

// 导入素材数据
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

// Hook 返回类型
export interface EditorStateReturn {
  // 状态
  clips: TimelineClip[];
  selectedClipId: string | null;
  canUndo: boolean;
  canRedo: boolean;
  
  // 选择操作
  selectClip: (clipId: string | null) => void;
  
  // 片段操作
  addClip: (asset: ImportAssetData, insertIndex?: number) => void;
  addLocalFile: (fileData: LocalFileData, insertIndex?: number) => void;
  removeClip: (clipId: string) => void;
  removeSelectedClip: () => void;
  moveClip: (clipId: string, newIndex: number) => void;
  updateClipDuration: (clipId: string, duration: number) => void;
  
  // 批量操作
  addClipsFromAssets: (assets: ImportAssetData[]) => void;
  clearAllClips: () => void;
  
  // 历史操作
  undo: () => void;
  redo: () => void;
  
  // 初始化
  initializeFromAssets: (assets: ImportAssetData[]) => void;
  
  // 计算属性
  totalDuration: number;
}

// 生成唯一 ID
function generateClipId(): string {
  return `clip-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}

// ========== Hook 实现 ==========

export function useEditorState(): EditorStateReturn {
  // 核心状态
  const [clips, setClips] = useState<TimelineClip[]>([]);
  const [selectedClipId, setSelectedClipId] = useState<string | null>(null);
  
  // 历史记录
  const historyRef = useRef<HistoryEntry[]>([]);
  const historyIndexRef = useRef<number>(-1);
  const [historyVersion, setHistoryVersion] = useState(0); // 触发重渲染
  
  // 保存历史记录
  const saveHistory = useCallback((type: OperationType, currentClips: TimelineClip[]) => {
    // 截断 redo 栈
    historyRef.current = historyRef.current.slice(0, historyIndexRef.current + 1);
    
    // 添加新记录
    historyRef.current.push({
      type,
      timestamp: Date.now(),
      clips: JSON.parse(JSON.stringify(currentClips)), // 深拷贝
    });
    
    // 限制历史长度
    if (historyRef.current.length > MAX_HISTORY_LENGTH) {
      historyRef.current.shift();
    } else {
      historyIndexRef.current++;
    }
    
    setHistoryVersion(v => v + 1);
  }, []);
  
  // 重新计算所有片段的 startTime
  const recalculateStartTimes = useCallback((clipList: TimelineClip[]): TimelineClip[] => {
    let currentTime = 0;
    return clipList.map(clip => {
      const newClip = { ...clip, startTime: currentTime };
      currentTime += clip.duration;
      return newClip;
    });
  }, []);
  
  // ========== 选择操作 ==========
  
  const selectClip = useCallback((clipId: string | null) => {
    setSelectedClipId(clipId);
  }, []);
  
  // ========== 片段操作 ==========
  
  // 添加片段
  const addClip = useCallback((asset: ImportAssetData, insertIndex?: number) => {
    setClips(prev => {
      saveHistory('add_clip', prev);
      
      const durationMicros = asset.duration 
        ? Math.round(asset.duration * MICROSECONDS_PER_SECOND)
        : (asset.assetType === 'video' ? DEFAULT_VIDEO_DURATION_MICROS : DEFAULT_IMAGE_DURATION_MICROS);
      
      const newClip: TimelineClip = {
        id: generateClipId(),
        assetId: asset.assetId,
        assetType: asset.assetType,
        startTime: 0, // 会被重新计算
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
  }, [saveHistory, recalculateStartTimes]);
  
  // 添加本地文件
  const addLocalFile = useCallback((fileData: LocalFileData, insertIndex?: number) => {
    setClips(prev => {
      saveHistory('add_clip', prev);
      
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
  }, [saveHistory, recalculateStartTimes]);
  
  // 删除片段
  const removeClip = useCallback((clipId: string) => {
    setClips(prev => {
      const index = prev.findIndex(c => c.id === clipId);
      if (index === -1) return prev;
      
      saveHistory('remove_clip', prev);
      
      const newClips = prev.filter(c => c.id !== clipId);
      
      // 如果删除的是选中的，清除选择
      if (selectedClipId === clipId) {
        setSelectedClipId(null);
      }
      
      return recalculateStartTimes(newClips);
    });
  }, [saveHistory, recalculateStartTimes, selectedClipId]);
  
  // 删除选中的片段
  const removeSelectedClip = useCallback(() => {
    if (selectedClipId) {
      removeClip(selectedClipId);
    }
  }, [selectedClipId, removeClip]);
  
  // 移动片段
  const moveClip = useCallback((clipId: string, newIndex: number) => {
    setClips(prev => {
      const currentIndex = prev.findIndex(c => c.id === clipId);
      if (currentIndex === -1 || currentIndex === newIndex) return prev;
      
      saveHistory('move_clip', prev);
      
      const newClips = [...prev];
      const [clip] = newClips.splice(currentIndex, 1);
      newClips.splice(newIndex, 0, clip);
      
      return recalculateStartTimes(newClips);
    });
  }, [saveHistory, recalculateStartTimes]);
  
  // 更新片段时长
  const updateClipDuration = useCallback((clipId: string, duration: number) => {
    setClips(prev => {
      const index = prev.findIndex(c => c.id === clipId);
      if (index === -1) return prev;
      
      saveHistory('move_clip', prev);
      
      const newClips = prev.map(clip => 
        clip.id === clipId ? { ...clip, duration } : clip
      );
      
      return recalculateStartTimes(newClips);
    });
  }, [saveHistory, recalculateStartTimes]);
  
  // ========== 批量操作 ==========
  
  // 从资源列表初始化
  const addClipsFromAssets = useCallback((assets: ImportAssetData[]) => {
    if (assets.length === 0) return;
    
    setClips(prev => {
      saveHistory('batch_add', prev);
      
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
  }, [saveHistory]);
  
  // 初始化（替换所有）
  const initializeFromAssets = useCallback((assets: ImportAssetData[]) => {
    // 不保存历史（初始化操作）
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
  
  // 清空所有
  const clearAllClips = useCallback(() => {
    setClips(prev => {
      if (prev.length === 0) return prev;
      saveHistory('batch_remove', prev);
      return [];
    });
    setSelectedClipId(null);
  }, [saveHistory]);
  
  // ========== 历史操作 ==========
  
  const canUndo = historyIndexRef.current >= 0;
  const canRedo = historyIndexRef.current < historyRef.current.length - 1;
  
  const undo = useCallback(() => {
    if (!canUndo) return;
    
    // 如果是第一次 undo，先保存当前状态
    if (historyIndexRef.current === historyRef.current.length - 1) {
      historyRef.current.push({
        type: 'reorder',
        timestamp: Date.now(),
        clips: JSON.parse(JSON.stringify(clips)),
      });
    }
    
    const entry = historyRef.current[historyIndexRef.current];
    setClips(entry.clips);
    historyIndexRef.current--;
    setHistoryVersion(v => v + 1);
    
    // 清除选择
    setSelectedClipId(null);
  }, [canUndo, clips]);
  
  const redo = useCallback(() => {
    if (!canRedo) return;
    
    historyIndexRef.current++;
    const entry = historyRef.current[historyIndexRef.current + 1];
    if (entry) {
      setClips(entry.clips);
    }
    setHistoryVersion(v => v + 1);
  }, [canRedo]);
  
  // ========== 计算属性 ==========
  
  const totalDuration = useMemo(() => {
    if (clips.length === 0) return 30 * MICROSECONDS_PER_SECOND;
    const lastClip = clips[clips.length - 1];
    return Math.max(lastClip.startTime + lastClip.duration, 30 * MICROSECONDS_PER_SECOND);
  }, [clips]);
  
  return {
    clips,
    selectedClipId,
    canUndo,
    canRedo,
    selectClip,
    addClip,
    addLocalFile,
    removeClip,
    removeSelectedClip,
    moveClip,
    updateClipDuration,
    addClipsFromAssets,
    clearAllClips,
    undo,
    redo,
    initializeFromAssets,
    totalDuration,
  };
}
