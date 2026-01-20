/**
 * 后端同步服务
 * 
 * 负责将前端状态变更同步到后端
 * 所有后端 API 调用都通过此服务进行
 */

import { jianyingDraftApi } from '../services/jianyingDraftApi';
import type { ImportAssetData } from '../context/JianyingDraftContext';

// 常量
const MICROSECONDS_PER_SECOND = 1000000;

/**
 * 服务器返回的片段数据
 */
export interface ServerClip {
  id: string;
  type: 'video' | 'image';
  duration: number;
  thumbnail_url?: string;
  source_path?: string;
  shot_id?: number;
  scene_id?: number;
  shot_number?: number;
}

/**
 * 后端同步服务类
 */
export class BackendSyncService {
  private draftId: string;
  private isSyncing: boolean = false;
  
  constructor(draftId: string) {
    this.draftId = draftId;
  }
  
  /**
   * 更新草稿 ID
   */
  setDraftId(draftId: string): void {
    this.draftId = draftId;
  }
  
  /**
   * 获取当前草稿 ID
   */
  getDraftId(): string {
    return this.draftId;
  }
  
  /**
   * 是否正在同步
   */
  get busy(): boolean {
    return this.isSyncing;
  }
  
  // ========================================================================
  //                              同步操作
  // ========================================================================
  
  /**
   * 同步状态（传入完整的 clipIds 列表）
   * 后端会删除不在列表中的片段
   * 
   * @param clipIds 当前前端的完整片段 ID 列表
   */
  async syncState(clipIds: string[]): Promise<boolean> {
    if (!this.draftId) {
      console.warn('[BackendSync] 草稿 ID 未设置');
      return false;
    }
    
    this.isSyncing = true;
    
    try {
      await jianyingDraftApi.reorderClips(this.draftId, clipIds);
      console.log('[BackendSync] 状态已同步，片段数:', clipIds.length);
      return true;
    } catch (error) {
      console.error('[BackendSync] 同步失败:', error);
      return false;
    } finally {
      this.isSyncing = false;
    }
  }
  
  /**
   * 添加片段到服务器
   * 
   * @param asset 素材数据
   * @param insertIndex 插入位置
   * @returns 服务器返回的新片段，或 null（失败时）
   */
  async addClipToServer(
    asset: ImportAssetData,
    insertIndex: number,
  ): Promise<ServerClip | null> {
    if (!this.draftId) {
      console.warn('[BackendSync] 草稿 ID 未设置');
      return null;
    }
    
    this.isSyncing = true;
    
    try {
      const durationMicros = asset.duration 
        ? Math.round(asset.duration * MICROSECONDS_PER_SECOND)
        : undefined;
      
      const sourcePath = asset.filePath || asset.sourceUrl;
      
      const response = await jianyingDraftApi.addClip(this.draftId, {
        type: asset.assetType,
        source_path: sourcePath,
        duration: durationMicros,
        insert_index: insertIndex,
        shot_id: asset.shotId,
        scene_id: asset.sceneId,
        shot_number: asset.shotNumber,
        thumbnail_url: asset.thumbnailUrl,
      });
      
      if (response.success && response.data) {
        // 找到新添加的片段（按插入位置或最后一个）
        const clips = response.data.clips;
        const newClip = clips[insertIndex] ?? clips[clips.length - 1];
        
        if (newClip) {
          console.log('[BackendSync] 片段已添加到服务器:', newClip.id);
          return {
            id: newClip.id,
            type: newClip.type,
            duration: newClip.duration,
            thumbnail_url: newClip.thumbnail_url,
            source_path: newClip.source_path,
            shot_id: newClip.shot_id,
            scene_id: newClip.scene_id,
            shot_number: newClip.shot_number,
          };
        }
      }
      
      console.error('[BackendSync] 添加片段失败:', response.message);
      return null;
    } catch (error) {
      console.error('[BackendSync] 添加片段异常:', error);
      return null;
    } finally {
      this.isSyncing = false;
    }
  }
  
  /**
   * 更新片段属性
   * 
   * @param clipId 片段 ID
   * @param updates 要更新的属性
   */
  async updateClipOnServer(
    clipId: string,
    updates: { duration?: number },
  ): Promise<boolean> {
    if (!this.draftId) {
      console.warn('[BackendSync] 草稿 ID 未设置');
      return false;
    }
    
    this.isSyncing = true;
    
    try {
      const response = await jianyingDraftApi.updateClip(this.draftId, clipId, updates);
      
      if (response.success) {
        console.log('[BackendSync] 片段已更新:', clipId);
        return true;
      }
      
      console.error('[BackendSync] 更新片段失败:', response.message);
      return false;
    } catch (error) {
      console.error('[BackendSync] 更新片段异常:', error);
      return false;
    } finally {
      this.isSyncing = false;
    }
  }
  
  /**
   * 删除片段（通过同步空列表或指定列表实现）
   * 
   * @param clipIdsToKeep 要保留的片段 ID 列表
   */
  async deleteClipsExcept(clipIdsToKeep: string[]): Promise<boolean> {
    return this.syncState(clipIdsToKeep);
  }
}
