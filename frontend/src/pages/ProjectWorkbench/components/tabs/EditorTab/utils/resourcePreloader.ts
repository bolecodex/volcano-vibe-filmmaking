/**
 * ResourcePreloader - 资源预加载工具
 * 
 * 确保编辑器显示前所有必要资源已就绪
 * 
 * 加载顺序：
 * 1. 缩略图（快速显示占位）
 * 2. 视频元数据（获取时长等信息）
 */

import type { TimelineClip } from '../context/JianyingDraftContext';

// ============================================================================
//                              常量
// ============================================================================

const THUMBNAIL_TIMEOUT_MS = 5000;   // 缩略图加载超时
const METADATA_TIMEOUT_MS = 10000;   // 元数据加载超时
const CONCURRENT_THUMBNAILS = 10;    // 缩略图并发数
const CONCURRENT_METADATA = 3;       // 元数据并发数

// ============================================================================
//                              类型定义
// ============================================================================

export type PreloadPhase = 'idle' | 'thumbnails' | 'metadata' | 'ready' | 'error';

export interface PreloadState {
  phase: PreloadPhase;
  progress: number;           // 0-100
  loadedClips: Set<string>;
  failedClips: Set<string>;
  errorMessage?: string;
}

export interface PreloadResult {
  success: boolean;
  loadedCount: number;
  failedCount: number;
  totalCount: number;
}

export type ProgressCallback = (state: PreloadState) => void;

// ============================================================================
//                              工具函数
// ============================================================================

/**
 * 加载单张图片
 */
function loadImage(url: string, timeout: number = THUMBNAIL_TIMEOUT_MS): Promise<boolean> {
  return new Promise((resolve) => {
    if (!url) {
      resolve(false);
      return;
    }
    
    const img = new Image();
    let resolved = false;
    
    const finish = (success: boolean) => {
      if (resolved) return;
      resolved = true;
      resolve(success);
    };
    
    const timer = setTimeout(() => finish(false), timeout);
    
    img.onload = () => {
      clearTimeout(timer);
      finish(true);
    };
    
    img.onerror = () => {
      clearTimeout(timer);
      finish(false);
    };
    
    img.src = url;
  });
}

/**
 * 加载视频元数据
 */
function loadVideoMetadata(url: string, timeout: number = METADATA_TIMEOUT_MS): Promise<boolean> {
  return new Promise((resolve) => {
    if (!url) {
      resolve(false);
      return;
    }
    
    const video = document.createElement('video');
    video.preload = 'metadata';
    video.muted = true;
    
    let resolved = false;
    
    const finish = (success: boolean) => {
      if (resolved) return;
      resolved = true;
      
      // 清理
      video.src = '';
      video.load();
      
      resolve(success);
    };
    
    const timer = setTimeout(() => finish(false), timeout);
    
    video.onloadedmetadata = () => {
      clearTimeout(timer);
      finish(true);
    };
    
    video.onerror = () => {
      clearTimeout(timer);
      finish(false);
    };
    
    video.src = url;
    video.load();
  });
}

/**
 * 批量处理（带并发控制）
 */
async function processBatch<T, R>(
  items: T[],
  processor: (item: T) => Promise<R>,
  concurrency: number,
  onItemComplete?: (index: number, total: number) => void
): Promise<R[]> {
  const results: R[] = [];
  let completedCount = 0;
  
  for (let i = 0; i < items.length; i += concurrency) {
    const batch = items.slice(i, i + concurrency);
    const batchResults = await Promise.all(
      batch.map(async (item, batchIndex) => {
        const result = await processor(item);
        completedCount++;
        onItemComplete?.(completedCount, items.length);
        return result;
      })
    );
    results.push(...batchResults);
  }
  
  return results;
}

// ============================================================================
//                              主预加载函数
// ============================================================================

/**
 * 预加载所有资源
 * 
 * @param clips 片段列表
 * @param onProgress 进度回调
 * @returns 预加载结果
 */
export async function preloadAllResources(
  clips: TimelineClip[],
  onProgress?: ProgressCallback
): Promise<PreloadResult> {
  const state: PreloadState = {
    phase: 'idle',
    progress: 0,
    loadedClips: new Set(),
    failedClips: new Set(),
  };
  
  const notifyProgress = () => {
    onProgress?.({ ...state, loadedClips: new Set(state.loadedClips), failedClips: new Set(state.failedClips) });
  };
  
  if (clips.length === 0) {
    state.phase = 'ready';
    state.progress = 100;
    notifyProgress();
    return {
      success: true,
      loadedCount: 0,
      failedCount: 0,
      totalCount: 0,
    };
  }
  
  const videoClips = clips.filter(c => c.assetType === 'video' && c.sourceUrl);
  const totalSteps = clips.length + videoClips.length;
  let completedSteps = 0;
  
  // ========== Phase 1: 加载缩略图 ==========
  state.phase = 'thumbnails';
  notifyProgress();
  
  await processBatch(
    clips,
    async (clip) => {
      const success = await loadImage(clip.thumbnailUrl);
      if (success) {
        state.loadedClips.add(`thumb-${clip.id}`);
      }
      return success;
    },
    CONCURRENT_THUMBNAILS,
    (completed, total) => {
      completedSteps = completed;
      state.progress = Math.floor((completedSteps / totalSteps) * 100);
      notifyProgress();
    }
  );
  
  // ========== Phase 2: 加载视频元数据 ==========
  state.phase = 'metadata';
  notifyProgress();
  
  const metadataResults = await processBatch(
    videoClips,
    async (clip) => {
      const success = await loadVideoMetadata(clip.sourceUrl);
      if (success) {
        state.loadedClips.add(clip.id);
      } else {
        state.failedClips.add(clip.id);
      }
      return { clipId: clip.id, success };
    },
    CONCURRENT_METADATA,
    (completed, total) => {
      completedSteps = clips.length + completed;
      state.progress = Math.floor((completedSteps / totalSteps) * 100);
      notifyProgress();
    }
  );
  
  // ========== 完成 ==========
  state.phase = 'ready';
  state.progress = 100;
  notifyProgress();
  
  const failedCount = metadataResults.filter(r => !r.success).length;
  
  return {
    success: failedCount === 0,
    loadedCount: videoClips.length - failedCount,
    failedCount,
    totalCount: videoClips.length,
  };
}

/**
 * 快速预加载（只加载缩略图，用于快速显示）
 */
export async function quickPreload(
  clips: TimelineClip[],
  onProgress?: (progress: number) => void
): Promise<void> {
  if (clips.length === 0) {
    onProgress?.(100);
    return;
  }
  
  let completed = 0;
  const total = clips.length;
  
  await processBatch(
    clips,
    async (clip) => {
      await loadImage(clip.thumbnailUrl);
      completed++;
      onProgress?.(Math.floor((completed / total) * 100));
    },
    CONCURRENT_THUMBNAILS
  );
}

/**
 * 检查单个片段是否可以显示
 */
export async function canDisplayClip(clip: TimelineClip): Promise<boolean> {
  // 图片片段只需要缩略图
  if (clip.assetType === 'image') {
    return loadImage(clip.thumbnailUrl || clip.sourceUrl);
  }
  
  // 视频片段需要元数据
  const [thumbOk, metaOk] = await Promise.all([
    loadImage(clip.thumbnailUrl),
    loadVideoMetadata(clip.sourceUrl),
  ]);
  
  return thumbOk || metaOk;
}

export default {
  preloadAllResources,
  quickPreload,
  canDisplayClip,
};
