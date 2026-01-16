/**
 * 剪映草稿 API 服务层
 * 
 * 封装与后端剪映草稿 API 的通信
 */

const API_BASE = 'http://127.0.0.1:8765/api/jianying-drafts';

// ============================================================================
//                              类型定义
// ============================================================================

export interface CanvasConfig {
  width: number;
  height: number;
  fps: number;
  aspect_ratio: string;
}

export interface SimplifiedClip {
  id: string;
  material_id: string;
  type: 'image' | 'video';
  start_time: number;
  duration: number;
  thumbnail_url: string;
  source_path: string;
  shot_id?: number;
  scene_id?: number;
  shot_number?: number;
  speed: number;
  volume: number;
  has_audio: boolean;
}

export interface SimplifiedDraftView {
  draft_id: string;
  draft_name: string;
  draft_path: string;
  canvas: CanvasConfig;
  clips: SimplifiedClip[];
  subtitles: any[];
  audios: any[];
  total_duration: number;
  clip_count: number;
  created_at: string;
  updated_at: string;
  project_id?: string;
}

export interface DraftResponse {
  success: boolean;
  data?: SimplifiedDraftView;
  message: string;
}

export interface JianyingPathInfo {
  path: string;
  exists: boolean;
  is_writable: boolean;
  source: 'user' | 'env' | 'default' | 'detected';
  message: string;
}

export interface ExportResponse {
  success: boolean;
  path: string;
  message: string;
  validation_report?: {
    valid: boolean;
    total: number;
    missing: Array<{ material_id: string; material_name: string; path: string }>;
    repaired: Array<{ material_id: string; material_name: string; source: string }>;
    failed: Array<{ material_id: string; material_name: string; reason: string }>;
  };
}

export interface ShotAsset {
  asset_id: string;
  shot_id: number;
  scene_id: number;
  shot_number: number;
  asset_type: 'image' | 'video';
  file_url: string | null;
  file_path: string | null;
  thumbnail_url: string | null;
  duration_seconds: number | null;
  is_current: boolean;
  created_at?: string | null;  // 创建时间，用于后端排序选择最新素材
}

// ============================================================================
//                              API 方法
// ============================================================================

/**
 * 加载或创建草稿
 */
export async function loadOrCreateDraft(
  projectId: string,
  projectName: string,
  shotAssets?: ShotAsset[],
): Promise<DraftResponse> {
  const response = await fetch(`${API_BASE}/load`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      project_id: projectId,
      project_name: projectName,
      shot_assets: shotAssets?.map(asset => ({
        asset_id: asset.asset_id,
        source_path: asset.file_path || asset.file_url,
        type: asset.asset_type,
        shot_id: asset.shot_id,
        scene_id: asset.scene_id,
        shot_number: asset.shot_number,
        thumbnail_url: asset.thumbnail_url,
        duration: asset.duration_seconds,
        is_current: asset.is_current ?? true,
        created_at: asset.created_at,
      })),
    }),
  });
  return response.json();
}

/**
 * 获取草稿详情
 */
export async function getDraft(draftId: string): Promise<DraftResponse> {
  const response = await fetch(`${API_BASE}/${draftId}`);
  return response.json();
}

/**
 * 删除草稿
 */
export async function deleteDraft(projectId: string): Promise<{ success: boolean; message: string }> {
  const response = await fetch(`${API_BASE}/${projectId}`, {
    method: 'DELETE',
  });
  return response.json();
}

/**
 * 添加片段
 */
export async function addClip(
  draftId: string,
  clipData: {
    type: 'image' | 'video';
    source_path: string;
    duration?: number;
    insert_index?: number;
    shot_id?: number;
    scene_id?: number;
    shot_number?: number;
    thumbnail_url?: string;
  },
): Promise<DraftResponse> {
  const response = await fetch(`${API_BASE}/${draftId}/clips`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(clipData),
  });
  return response.json();
}

/**
 * 删除片段
 */
export async function removeClip(
  draftId: string,
  clipId: string,
): Promise<DraftResponse> {
  const response = await fetch(`${API_BASE}/${draftId}/clips/${clipId}`, {
    method: 'DELETE',
  });
  return response.json();
}

/**
 * 更新片段
 */
export async function updateClip(
  draftId: string,
  clipId: string,
  updates: {
    duration?: number;
    speed?: number;
    volume?: number;
  },
): Promise<DraftResponse> {
  const response = await fetch(`${API_BASE}/${draftId}/clips/${clipId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(updates),
  });
  return response.json();
}

/**
 * 重排片段
 */
export async function reorderClips(
  draftId: string,
  clipIds: string[],
): Promise<DraftResponse> {
  const response = await fetch(`${API_BASE}/${draftId}/reorder`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ clip_ids: clipIds }),
  });
  return response.json();
}

/**
 * 导出到剪映
 */
export async function exportToJianying(
  draftId: string,
  targetFolder?: string,
): Promise<ExportResponse> {
  const response = await fetch(`${API_BASE}/${draftId}/export`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      target_folder: targetFolder,
      use_absolute_paths: false,
      validate_before_export: true,
    }),
  });
  return response.json();
}

/**
 * 获取草稿路径
 */
export async function getDraftPath(draftId: string): Promise<{ success: boolean; path: string }> {
  const response = await fetch(`${API_BASE}/${draftId}/path`);
  return response.json();
}

/**
 * 获取剪映路径配置
 */
export async function getJianyingPath(): Promise<JianyingPathInfo> {
  const response = await fetch(`${API_BASE}/jianying-path`);
  return response.json();
}

/**
 * 设置剪映路径
 */
export async function setJianyingPath(path: string): Promise<{ success: boolean; message: string }> {
  const response = await fetch(`${API_BASE}/jianying-path`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ path }),
  });
  return response.json();
}

/**
 * 自动检测剪映路径
 */
export async function detectJianyingPath(): Promise<{ found: boolean; path: string; message: string }> {
  const response = await fetch(`${API_BASE}/jianying-path/detect`);
  return response.json();
}

export const jianyingDraftApi = {
  loadOrCreateDraft,
  getDraft,
  deleteDraft,
  addClip,
  removeClip,
  updateClip,
  reorderClips,
  exportToJianying,
  getDraftPath,
  getJianyingPath,
  setJianyingPath,
  detectJianyingPath,
};

export default jianyingDraftApi;
