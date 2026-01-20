/**
 * 轨道状态管理器
 * 
 * 负责管理轨道的所有状态，提供原子化操作接口
 * 与 React 状态解耦，便于 Command 操作
 */

import type { TimelineClip, ImportAssetData, LocalFileData } from '../context/JianyingDraftContext';
import type { StateSnapshot } from './types';

// 常量
const MICROSECONDS_PER_SECOND = 1000000;
const DEFAULT_IMAGE_DURATION_MICROS = 5 * MICROSECONDS_PER_SECOND;
const DEFAULT_VIDEO_DURATION_MICROS = 5 * MICROSECONDS_PER_SECOND;

/**
 * 生成片段 ID
 */
function generateClipId(): string {
  return `clip-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}

/**
 * 轨道状态管理器类
 */
export class TimelineStateManager {
  private getClipsRef: () => TimelineClip[];
  private setClipsRef: (clips: TimelineClip[]) => void;
  private getSelectedClipIdRef: () => string | null;
  private setSelectedClipIdRef: (id: string | null) => void;
  
  constructor(
    getClips: () => TimelineClip[],
    setClips: (clips: TimelineClip[]) => void,
    getSelectedClipId: () => string | null,
    setSelectedClipId: (id: string | null) => void,
  ) {
    this.getClipsRef = getClips;
    this.setClipsRef = setClips;
    this.getSelectedClipIdRef = getSelectedClipId;
    this.setSelectedClipIdRef = setSelectedClipId;
  }
  
  // ========================================================================
  //                              快照操作
  // ========================================================================
  
  /**
   * 获取当前状态快照
   */
  getSnapshot(): StateSnapshot {
    return {
      timestamp: Date.now(),
      clips: JSON.parse(JSON.stringify(this.getClipsRef())),  // 深拷贝
      selectedClipId: this.getSelectedClipIdRef(),
    };
  }
  
  /**
   * 从快照恢复状态
   */
  restoreSnapshot(snapshot: StateSnapshot): void {
    // 恢复片段列表（深拷贝以避免引用问题）
    const restoredClips = JSON.parse(JSON.stringify(snapshot.clips));
    this.setClipsRef(restoredClips);
    
    // 恢复选中状态
    this.setSelectedClipIdRef(snapshot.selectedClipId);
    
    console.log('[StateManager] 状态已从快照恢复，片段数:', restoredClips.length);
  }
  
  // ========================================================================
  //                              查询操作
  // ========================================================================
  
  /**
   * 获取片段列表
   */
  getClips(): TimelineClip[] {
    return this.getClipsRef();
  }
  
  /**
   * 根据 ID 获取片段
   */
  getClipById(clipId: string): TimelineClip | undefined {
    return this.getClipsRef().find(c => c.id === clipId);
  }
  
  /**
   * 获取片段索引
   */
  getClipIndex(clipId: string): number {
    return this.getClipsRef().findIndex(c => c.id === clipId);
  }
  
  /**
   * 获取选中的片段 ID
   */
  getSelectedClipId(): string | null {
    return this.getSelectedClipIdRef();
  }
  
  // ========================================================================
  //                              创建操作
  // ========================================================================
  
  /**
   * 从素材创建片段
   */
  createClipFromAsset(asset: ImportAssetData): TimelineClip {
    const durationMicros = asset.duration 
      ? Math.round(asset.duration * MICROSECONDS_PER_SECOND)
      : (asset.assetType === 'video' ? DEFAULT_VIDEO_DURATION_MICROS : DEFAULT_IMAGE_DURATION_MICROS);
    
    return {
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
  }
  
  /**
   * 从本地文件创建片段
   */
  createClipFromLocalFile(fileData: LocalFileData): TimelineClip {
    const durationMicros = fileData.duration 
      ? Math.round(fileData.duration * MICROSECONDS_PER_SECOND)
      : (fileData.type === 'video' ? DEFAULT_VIDEO_DURATION_MICROS : DEFAULT_IMAGE_DURATION_MICROS);
    
    return {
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
  }
  
  // ========================================================================
  //                              修改操作
  // ========================================================================
  
  /**
   * 在指定位置插入片段
   */
  insertClipAt(clip: TimelineClip, index: number): void {
    const clips = this.getClipsRef();
    const newClips = [...clips];
    const safeIndex = Math.max(0, Math.min(index, clips.length));
    newClips.splice(safeIndex, 0, clip);
    this.setClipsRef(this.recalculateStartTimes(newClips));
  }
  
  /**
   * 追加片段到末尾
   */
  appendClip(clip: TimelineClip): void {
    const clips = this.getClipsRef();
    this.setClipsRef(this.recalculateStartTimes([...clips, clip]));
  }
  
  /**
   * 移除片段
   */
  removeClip(clipId: string): TimelineClip | null {
    const clips = this.getClipsRef();
    const index = clips.findIndex(c => c.id === clipId);
    
    if (index === -1) {
      console.warn('[StateManager] 片段不存在:', clipId);
      return null;
    }
    
    const removedClip = clips[index];
    const newClips = clips.filter(c => c.id !== clipId);
    this.setClipsRef(this.recalculateStartTimes(newClips));
    
    // 如果删除的是选中的片段，清除选中状态
    if (this.getSelectedClipIdRef() === clipId) {
      this.setSelectedClipIdRef(null);
    }
    
    return removedClip;
  }
  
  /**
   * 移动片段位置
   */
  moveClip(clipId: string, toIndex: number): boolean {
    const clips = this.getClipsRef();
    const fromIndex = clips.findIndex(c => c.id === clipId);
    
    if (fromIndex === -1) {
      console.warn('[StateManager] 片段不存在:', clipId);
      return false;
    }
    
    const newClips = [...clips];
    const [clip] = newClips.splice(fromIndex, 1);
    const safeToIndex = Math.max(0, Math.min(toIndex, newClips.length));
    newClips.splice(safeToIndex, 0, clip);
    this.setClipsRef(this.recalculateStartTimes(newClips));
    
    return true;
  }
  
  /**
   * 更新片段时长
   */
  updateClipDuration(clipId: string, duration: number): boolean {
    const clips = this.getClipsRef();
    const index = clips.findIndex(c => c.id === clipId);
    
    if (index === -1) {
      console.warn('[StateManager] 片段不存在:', clipId);
      return false;
    }
    
    const newClips = clips.map(c => 
      c.id === clipId ? { ...c, duration } : c
    );
    this.setClipsRef(this.recalculateStartTimes(newClips));
    
    return true;
  }
  
  /**
   * 更新片段 ID（临时 ID → 服务器 ID）
   */
  updateClipId(oldId: string, newId: string): void {
    const clips = this.getClipsRef();
    const newClips = clips.map(c => 
      c.id === oldId ? { ...c, id: newId } : c
    );
    this.setClipsRef(newClips);
    
    // 更新选中状态
    if (this.getSelectedClipIdRef() === oldId) {
      this.setSelectedClipIdRef(newId);
    }
  }
  
  /**
   * 分割片段
   */
  splitClip(clipId: string, splitTime: number): { leftClipId: string; rightClipId: string } | null {
    const clips = this.getClipsRef();
    const index = clips.findIndex(c => c.id === clipId);
    
    if (index === -1) {
      console.warn('[StateManager] 片段不存在:', clipId);
      return null;
    }
    
    const clip = clips[index];
    
    // 验证分割点
    if (splitTime <= 0 || splitTime >= clip.duration) {
      console.warn('[StateManager] 无效的分割点:', splitTime);
      return null;
    }
    
    const leftId = generateClipId();
    const rightId = generateClipId();
    
    const leftClip: TimelineClip = {
      ...clip,
      id: leftId,
      duration: splitTime,
    };
    
    const rightClip: TimelineClip = {
      ...clip,
      id: rightId,
      duration: clip.duration - splitTime,
      // 如果是视频，后续可以添加 trimStart 属性
    };
    
    const newClips = [...clips];
    newClips.splice(index, 1, leftClip, rightClip);
    this.setClipsRef(this.recalculateStartTimes(newClips));
    
    return { leftClipId: leftId, rightClipId: rightId };
  }
  
  /**
   * 设置选中的片段
   */
  setSelectedClipId(clipId: string | null): void {
    this.setSelectedClipIdRef(clipId);
  }
  
  /**
   * 直接设置片段列表（用于批量操作）
   */
  setClips(clips: TimelineClip[]): void {
    this.setClipsRef(this.recalculateStartTimes(clips));
  }
  
  // ========================================================================
  //                              工具方法
  // ========================================================================
  
  /**
   * 重新计算所有片段的开始时间
   */
  private recalculateStartTimes(clips: TimelineClip[]): TimelineClip[] {
    let currentTime = 0;
    return clips.map(clip => {
      const updatedClip = { ...clip, startTime: currentTime };
      currentTime += clip.duration;
      return updatedClip;
    });
  }
}
