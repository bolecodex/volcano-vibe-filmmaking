/**
 * 剪辑草稿服务
 * 
 * 提供类似剪映的工程文件管理功能：
 * - 首次进入草稿时自动初始化
 * - 编辑操作实时保存（防抖）
 * - 离开页面时强制保存
 */

import { api } from './api';

// ============================================================================
//                              类型定义
// ============================================================================

/** 画布配置 */
export interface CanvasConfig {
  aspectRatio: '16:9' | '9:16' | '1:1';
  width: number;
  height: number;
  frameRate: number;
}

/** 时间轴片段 */
export interface TimelineClip {
  id: string;
  assetId: string;
  assetType: 'image' | 'video';
  startTime: number;  // 微秒
  duration: number;   // 微秒
  thumbnailUrl: string;
  sourceUrl: string;
  shotId: number;
  sceneId: number;
  shotNumber: number;
  inPoint?: number;
  outPoint?: number;
  speed?: number;
  volume?: number;
}

/** 时间轴视图状态 */
export interface TimelineState {
  zoom: number;
  scrollX: number;
  lastCurrentTime: number;  // 微秒
}

/** 导出配置 */
export interface ExportConfig {
  resolution: '720p' | '1080p' | '4K';
  format: 'mp4' | 'mov';
  frameRate: number;
  includeAudio: boolean;
}

/** 完整草稿内容 */
export interface DraftContent {
  version: string;
  draftId: string;
  projectId: string;
  name: string;
  canvas: CanvasConfig;
  clips: TimelineClip[];
  subtitleTrack: unknown[];
  audioTrack: unknown[];
  timeline: TimelineState;
  exportConfig: ExportConfig;
  createdAt: string;
  updatedAt: string;
}

/** 草稿列表项 */
export interface DraftInfo {
  draftId: string;
  projectId: string;
  name: string;
  durationMs: number;
  clipCount: number;
  aspectRatio: string;
  resolutionWidth: number;
  resolutionHeight: number;
  frameRate: number;
  createdAt: string;
  updatedAt: string;
}

/** 草稿更新数据 */
export interface DraftUpdateData {
  name?: string;
  canvas?: Partial<CanvasConfig>;
  clips?: TimelineClip[];
  subtitleTrack?: unknown[];
  audioTrack?: unknown[];
  timeline?: Partial<TimelineState>;
  exportConfig?: Partial<ExportConfig>;
}

// ============================================================================
//                              草稿服务类
// ============================================================================

class DraftService {
  private saveTimer: ReturnType<typeof setTimeout> | null = null;
  private pendingData: DraftUpdateData = {};
  private currentDraftId: string | null = null;
  private isSaving = false;
  
  /** 防抖延迟（毫秒） */
  private readonly DEBOUNCE_DELAY = 500;
  
  /**
   * 加载或初始化草稿
   * 
   * 首次进入剪辑页面时调用：
   * - 如果项目已有草稿，返回最新草稿
   * - 如果没有，基于项目镜头数据创建新草稿
   * 
   * @param projectId 项目 UUID
   * @param draftId 可选的草稿 ID
   * @param name 可选的草稿名称（创建时使用）
   */
  async loadOrInitDraft(
    projectId: string,
    draftId?: string,
    name?: string
  ): Promise<DraftContent | null> {
    try {
      const response = await api.createOrGetDraft({
        projectId,
        draftId,
        name,
      });
      
      if (response.success && response.data) {
        this.currentDraftId = response.data.draftId;
        return response.data as DraftContent;
      }
      
      console.error('加载草稿失败:', response.error);
      return null;
    } catch (error) {
      console.error('加载草稿异常:', error);
      return null;
    }
  }
  
  /**
   * 获取草稿详情
   * 
   * @param draftId 草稿 ID
   */
  async getDraft(draftId: string): Promise<DraftContent | null> {
    try {
      const response = await api.getDraft(draftId);
      
      if (response.success && response.data) {
        return response.data as DraftContent;
      }
      
      console.error('获取草稿失败:', response.error);
      return null;
    } catch (error) {
      console.error('获取草稿异常:', error);
      return null;
    }
  }
  
  /**
   * 防抖保存草稿
   * 
   * 每次编辑操作后调用此方法，会合并更新数据并在 500ms 后保存。
   * 如果在 500ms 内又有新的更新，会重置计时器。
   * 
   * @param draftId 草稿 ID
   * @param data 要更新的数据（部分）
   */
  debouncedSave(draftId: string, data: DraftUpdateData): void {
    // 合并待保存数据
    this.pendingData = this.mergeUpdateData(this.pendingData, data);
    this.currentDraftId = draftId;
    
    // 清除之前的定时器
    if (this.saveTimer) {
      clearTimeout(this.saveTimer);
    }
    
    // 设置新的定时器
    this.saveTimer = setTimeout(async () => {
      await this.flushSave();
    }, this.DEBOUNCE_DELAY);
  }
  
  /**
   * 强制保存草稿
   * 
   * 离开页面前调用，确保所有待保存数据都被保存。
   * 
   * @param draftId 草稿 ID
   * @param data 要保存的完整数据
   */
  async forceSave(draftId: string, data: DraftUpdateData): Promise<boolean> {
    // 清除定时器
    if (this.saveTimer) {
      clearTimeout(this.saveTimer);
      this.saveTimer = null;
    }
    
    // 合并待保存数据
    const mergedData = this.mergeUpdateData(this.pendingData, data);
    this.pendingData = {};
    
    if (Object.keys(mergedData).length === 0) {
      return true;
    }
    
    return this.doSave(draftId, mergedData);
  }
  
  /**
   * 立即保存待保存的数据
   */
  async flushSave(): Promise<boolean> {
    if (this.saveTimer) {
      clearTimeout(this.saveTimer);
      this.saveTimer = null;
    }
    
    if (!this.currentDraftId || Object.keys(this.pendingData).length === 0) {
      return true;
    }
    
    const data = { ...this.pendingData };
    this.pendingData = {};
    
    return this.doSave(this.currentDraftId, data);
  }
  
  /**
   * 执行实际的保存操作
   */
  private async doSave(draftId: string, data: DraftUpdateData): Promise<boolean> {
    if (this.isSaving) {
      // 如果正在保存，重新加入待保存队列
      this.pendingData = this.mergeUpdateData(this.pendingData, data);
      return false;
    }
    
    this.isSaving = true;
    
    try {
      const response = await api.updateDraft(draftId, data);
      
      if (response.success) {
        console.debug(`✅ 草稿已保存 (v${response.version})`);
        return true;
      }
      
      console.error('保存草稿失败:', response.error);
      return false;
    } catch (error) {
      console.error('保存草稿异常:', error);
      return false;
    } finally {
      this.isSaving = false;
      
      // 如果在保存期间有新数据加入，继续保存
      if (Object.keys(this.pendingData).length > 0) {
        this.debouncedSave(draftId, {});
      }
    }
  }
  
  /**
   * 合并更新数据
   */
  private mergeUpdateData(existing: DraftUpdateData, incoming: DraftUpdateData): DraftUpdateData {
    const result = { ...existing };
    
    for (const [key, value] of Object.entries(incoming)) {
      if (value !== undefined) {
        if (key === 'canvas' || key === 'timeline' || key === 'exportConfig') {
          // 对象类型：深度合并
          result[key as keyof DraftUpdateData] = {
            ...(existing[key as keyof DraftUpdateData] as object || {}),
            ...(value as object),
          } as any;
        } else {
          // 其他类型：直接覆盖
          (result as any)[key] = value;
        }
      }
    }
    
    return result;
  }
  
  /**
   * 列出项目的所有草稿
   * 
   * @param projectId 项目 UUID
   */
  async listProjectDrafts(projectId: string): Promise<DraftInfo[]> {
    try {
      const response = await api.listProjectDrafts(projectId);
      
      if (response.success) {
        return response.drafts;
      }
      
      console.error('获取草稿列表失败');
      return [];
    } catch (error) {
      console.error('获取草稿列表异常:', error);
      return [];
    }
  }
  
  /**
   * 删除草稿
   * 
   * @param draftId 草稿 ID
   */
  async deleteDraft(draftId: string): Promise<boolean> {
    try {
      const response = await api.deleteDraft(draftId);
      return response.success;
    } catch (error) {
      console.error('删除草稿异常:', error);
      return false;
    }
  }
  
  /**
   * 复制草稿
   * 
   * @param draftId 原草稿 ID
   * @param newName 新草稿名称
   */
  async duplicateDraft(draftId: string, newName?: string): Promise<DraftContent | null> {
    try {
      const response = await api.duplicateDraft(draftId, newName);
      
      if (response.success && response.data) {
        return response.data as DraftContent;
      }
      
      console.error('复制草稿失败:', response.error);
      return null;
    } catch (error) {
      console.error('复制草稿异常:', error);
      return null;
    }
  }
  
  /**
   * 清理服务状态（切换项目时调用）
   */
  cleanup(): void {
    if (this.saveTimer) {
      clearTimeout(this.saveTimer);
      this.saveTimer = null;
    }
    this.pendingData = {};
    this.currentDraftId = null;
    this.isSaving = false;
  }
  
  /**
   * 获取当前草稿 ID
   */
  getCurrentDraftId(): string | null {
    return this.currentDraftId;
  }
  
  /**
   * 检查是否有待保存的数据
   */
  hasPendingChanges(): boolean {
    return Object.keys(this.pendingData).length > 0;
  }
}

// ============================================================================
//                              导出单例
// ============================================================================

export const draftService = new DraftService();
