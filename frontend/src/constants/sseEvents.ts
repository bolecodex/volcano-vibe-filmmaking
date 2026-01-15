/**
 * 📋 SSE 消息类型常量
 * 
 * 统一管理所有 SSE 消息类型，确保前后端消息一致性。
 * 
 * 使用方式:
 * ```tsx
 * import { SSE_EVENTS, SSEEventType } from '@/constants/sseEvents';
 * 
 * useNotification(SSE_EVENTS.CHARACTER.CREATED, (payload) => {
 *   console.log('新角色:', payload);
 * });
 * ```
 */

// ============ 事件类型常量 ============

/**
 * SSE 事件类型常量
 * 
 * 按类别组织，方便 IDE 自动补全
 */
export const SSE_EVENTS = {
  // ===== System =====
  SYSTEM: {
    CONNECTED: 'connected',
    PING: 'ping',
    ERROR: 'error',
    ALERT: 'system:alert',
  },
  
  // ===== Project =====
  PROJECT: {
    UPDATED: 'project:updated',
    DELETED: 'project:deleted',
  },
  
  // ===== Character =====
  CHARACTER: {
    CREATED: 'character:created',
    UPDATED: 'character:updated',
    DELETED: 'character:deleted',
  },
  
  // ===== Scene =====
  SCENE: {
    CREATED: 'scene:created',
    UPDATED: 'scene:updated',
    DELETED: 'scene:deleted',
    ANGLE_GENERATING: 'scene:angle_generating',
    ANGLE_COMPLETED: 'scene:angle_completed',
    ANGLE_FAILED: 'scene:angle_failed',
  },
  
  // ===== Shot =====
  SHOT: {
    CREATED: 'shot:created',
    UPDATED: 'shot:updated',
    DELETED: 'shot:deleted',
  },
  
  // ===== Storyboard =====
  STORYBOARD: {
    UPDATED: 'storyboard:updated',
  },
  
  // ===== Asset =====
  ASSET: {
    GENERATED: 'asset:generated',
    FAILED: 'asset:failed',
  },
  
  // ===== Analysis =====
  ANALYSIS: {
    STARTED: 'analysis:started',
    PROGRESS: 'analysis:progress',
    PHASE_START: 'analysis:phase_start',
    PHASE_COMPLETE: 'analysis:phase_complete',
    COMPLETED: 'analysis:completed',
    FAILED: 'analysis:failed',
  },
  
  // ===== Style =====
  STYLE: {
    UPDATED: 'style:updated',
  },
  
  // ===== Public Character (公共角色库) =====
  PUBLIC_CHARACTER: {
    CREATED: 'public_character:created',
    UPDATED: 'public_character:updated',
    DELETED: 'public_character:deleted',
    IMAGE_GENERATING: 'public_character:image_generating',
    IMAGE_COMPLETED: 'public_character:image_completed',
    IMAGE_FAILED: 'public_character:image_failed',
  },
  
  // ===== Refresh =====
  REFRESH: 'refresh',
} as const;

// ============ 类型定义 ============

/** 事件类别 */
export type EventCategory = 
  | 'system'
  | 'project'
  | 'character'
  | 'scene'
  | 'shot'
  | 'storyboard'
  | 'asset'
  | 'analysis'
  | 'style'
  | 'public_character';

/** 所有事件类型 */
export type SSEEventType = 
  | typeof SSE_EVENTS.SYSTEM[keyof typeof SSE_EVENTS.SYSTEM]
  | typeof SSE_EVENTS.PROJECT[keyof typeof SSE_EVENTS.PROJECT]
  | typeof SSE_EVENTS.CHARACTER[keyof typeof SSE_EVENTS.CHARACTER]
  | typeof SSE_EVENTS.SCENE[keyof typeof SSE_EVENTS.SCENE]
  | typeof SSE_EVENTS.SHOT[keyof typeof SSE_EVENTS.SHOT]
  | typeof SSE_EVENTS.STORYBOARD[keyof typeof SSE_EVENTS.STORYBOARD]
  | typeof SSE_EVENTS.ASSET[keyof typeof SSE_EVENTS.ASSET]
  | typeof SSE_EVENTS.ANALYSIS[keyof typeof SSE_EVENTS.ANALYSIS]
  | typeof SSE_EVENTS.STYLE[keyof typeof SSE_EVENTS.STYLE]
  | typeof SSE_EVENTS.PUBLIC_CHARACTER[keyof typeof SSE_EVENTS.PUBLIC_CHARACTER]
  | typeof SSE_EVENTS.REFRESH;

// ============ Payload 类型定义 ============

/** 连接成功 payload */
export interface ConnectedPayload {
  client_id: string;
  project_id?: string;
  message: string;
}

/** 错误 payload */
export interface ErrorPayload {
  message: string;
  code?: string;
}

/** 系统通知 payload */
export interface SystemAlertPayload {
  level: 'info' | 'warning' | 'error';
  title?: string;
  message: string;
}

/** 项目更新 payload */
export interface ProjectUpdatedPayload {
  id: string;
  fields?: string[];
}

/** 项目删除 payload */
export interface ProjectDeletedPayload {
  id: string;
}

/** 角色创建 payload */
export interface CharacterCreatedPayload {
  id: number;
  name: string;
  project_id?: string;
}

/** 角色更新 payload */
export interface CharacterUpdatedPayload {
  id: number;
  fields?: string[];
}

/** 角色删除 payload */
export interface CharacterDeletedPayload {
  id: number;
}

/** 场景创建 payload */
export interface SceneCreatedPayload {
  id: number;
  name: string;
}

/** 场景更新 payload */
export interface SceneUpdatedPayload {
  id: number;
  fields?: string[];
}

/** 场景删除 payload */
export interface SceneDeletedPayload {
  id: number;
}

/** 场景角度图开始生成 payload */
export interface SceneAngleGeneratingPayload {
  scene_id: number;
  angle_id: number;
  angle_index: number;
  angle_name: string;
}

/** 场景角度图生成完成 payload */
export interface SceneAngleCompletedPayload {
  scene_id: number;
  angle_id: number;
  angle_index: number;
  angle_name: string;
  image_url: string;
}

/** 场景角度图生成失败 payload */
export interface SceneAngleFailedPayload {
  scene_id: number;
  angle_id: number;
  angle_index: number;
  angle_name: string;
  error: string;
}

/** 分镜创建 payload */
export interface ShotCreatedPayload {
  id: number;
  scene_id: number;
}

/** 分镜更新 payload */
export interface ShotUpdatedPayload {
  id: number;
  fields?: string[];
}

/** 分镜删除 payload */
export interface ShotDeletedPayload {
  id: number;
}

/** 分镜表更新 payload */
export interface StoryboardUpdatedPayload {
  project_id: string;
  scene_count?: number;
  shot_count?: number;
}

/** 素材生成完成 payload */
export interface AssetGeneratedPayload {
  entity_type: 'character' | 'scene' | 'shot' | 'prop';
  entity_id: number;
  asset_id?: string;           // 素材 ID，用于精确更新版本
  view_type?: string;          // 视图类型：image/video/main/angle_x
  image_url?: string;
  image_path?: string;
  generation_mode?: string;    // 生成模式：txt2img/img2img/txt2video
}

/** 素材生成失败 payload */
export interface AssetFailedPayload {
  entity_type: string;
  entity_id: number;
  asset_id?: string;           // 素材 ID，用于精确更新版本
  asset_type?: string;         // 素材类型：image/video
  error: string;
}

/** 分析开始 payload */
export interface AnalysisStartedPayload {
  project_id: string;
  phases?: string[];
}

/** 分析进度 payload */
export interface AnalysisProgressPayload {
  project_id: string;
  phase: string;
  progress: number;
  message: string;
}

/** 分析阶段开始 payload */
export interface AnalysisPhaseStartPayload {
  project_id: string;
  phase: 'screenplay' | 'summary' | 'style' | 'entities' | 'scenes' | 'shots';
  phase_index: number;
  message: string;
}

/** 分析阶段完成 payload */
export interface AnalysisPhaseCompletePayload {
  project_id: string;
  phase: 'screenplay' | 'summary' | 'style' | 'entities' | 'scenes' | 'shots';
  phase_index: number;
  result?: Record<string, unknown>;
}

/** 分析完成 payload */
export interface AnalysisCompletedPayload {
  project_id: string;
  duration?: number;
  summary?: {
    characters?: number;
    scenes?: number;
    shots?: number;
  };
}

/** 分析失败 payload */
export interface AnalysisFailedPayload {
  project_id: string;
  error: string;
  phase?: string;
}

/** 风格更新 payload */
export interface StyleUpdatedPayload {
  project_id: string;
  style_name?: string;
}

/** 刷新 payload */
export interface RefreshPayload {
  scope: 'all' | 'characters' | 'scenes' | 'shots' | 'storyboard' | 'assets' | 'style' | 'project_meta' | 'screenplay' | 'entities';
  message?: string;
}

/** 公共角色图片生成中 payload */
export interface PublicCharacterImageGeneratingPayload {
  id: number;
  task_id?: string;
  message: string;
}

/** 公共角色图片生成完成 payload */
export interface PublicCharacterImageCompletedPayload {
  id: number;
  image_path: string;
  image_id: string;
  total_images: number;
  message: string;
}

/** 公共角色图片生成失败 payload */
export interface PublicCharacterImageFailedPayload {
  id: number;
  error: string;
  message: string;
}

// ============ 事件类型到 Payload 的映射 ============

export interface SSEEventPayloadMap {
  [SSE_EVENTS.SYSTEM.CONNECTED]: ConnectedPayload;
  [SSE_EVENTS.SYSTEM.PING]: Record<string, never>;
  [SSE_EVENTS.SYSTEM.ERROR]: ErrorPayload;
  [SSE_EVENTS.SYSTEM.ALERT]: SystemAlertPayload;
  [SSE_EVENTS.PROJECT.UPDATED]: ProjectUpdatedPayload;
  [SSE_EVENTS.PROJECT.DELETED]: ProjectDeletedPayload;
  [SSE_EVENTS.CHARACTER.CREATED]: CharacterCreatedPayload;
  [SSE_EVENTS.CHARACTER.UPDATED]: CharacterUpdatedPayload;
  [SSE_EVENTS.CHARACTER.DELETED]: CharacterDeletedPayload;
  [SSE_EVENTS.SCENE.CREATED]: SceneCreatedPayload;
  [SSE_EVENTS.SCENE.UPDATED]: SceneUpdatedPayload;
  [SSE_EVENTS.SCENE.DELETED]: SceneDeletedPayload;
  [SSE_EVENTS.SHOT.CREATED]: ShotCreatedPayload;
  [SSE_EVENTS.SHOT.UPDATED]: ShotUpdatedPayload;
  [SSE_EVENTS.SHOT.DELETED]: ShotDeletedPayload;
  [SSE_EVENTS.STORYBOARD.UPDATED]: StoryboardUpdatedPayload;
  [SSE_EVENTS.ASSET.GENERATED]: AssetGeneratedPayload;
  [SSE_EVENTS.ASSET.FAILED]: AssetFailedPayload;
  [SSE_EVENTS.ANALYSIS.STARTED]: AnalysisStartedPayload;
  [SSE_EVENTS.ANALYSIS.PROGRESS]: AnalysisProgressPayload;
  [SSE_EVENTS.ANALYSIS.PHASE_START]: AnalysisPhaseStartPayload;
  [SSE_EVENTS.ANALYSIS.PHASE_COMPLETE]: AnalysisPhaseCompletePayload;
  [SSE_EVENTS.ANALYSIS.COMPLETED]: AnalysisCompletedPayload;
  [SSE_EVENTS.ANALYSIS.FAILED]: AnalysisFailedPayload;
  [SSE_EVENTS.STYLE.UPDATED]: StyleUpdatedPayload;
  [SSE_EVENTS.PUBLIC_CHARACTER.IMAGE_GENERATING]: PublicCharacterImageGeneratingPayload;
  [SSE_EVENTS.PUBLIC_CHARACTER.IMAGE_COMPLETED]: PublicCharacterImageCompletedPayload;
  [SSE_EVENTS.PUBLIC_CHARACTER.IMAGE_FAILED]: PublicCharacterImageFailedPayload;
  [SSE_EVENTS.REFRESH]: RefreshPayload;
}

// ============ 辅助函数 ============

/**
 * 获取事件类别
 */
export function getEventCategory(eventType: string): EventCategory | null {
  if (eventType === 'connected' || eventType === 'ping' || eventType === 'error' || eventType.startsWith('system:')) {
    return 'system';
  }
  
  const [category] = eventType.split(':');
  const validCategories: EventCategory[] = ['project', 'character', 'scene', 'shot', 'storyboard', 'asset', 'analysis', 'style'];
  
  if (validCategories.includes(category as EventCategory)) {
    return category as EventCategory;
  }
  
  return null;
}

/**
 * 获取所有事件类型列表
 */
export function getAllEventTypes(): string[] {
  const types: string[] = [];
  
  Object.values(SSE_EVENTS.SYSTEM).forEach(t => types.push(t));
  Object.values(SSE_EVENTS.PROJECT).forEach(t => types.push(t));
  Object.values(SSE_EVENTS.CHARACTER).forEach(t => types.push(t));
  Object.values(SSE_EVENTS.SCENE).forEach(t => types.push(t));
  Object.values(SSE_EVENTS.SHOT).forEach(t => types.push(t));
  Object.values(SSE_EVENTS.STORYBOARD).forEach(t => types.push(t));
  Object.values(SSE_EVENTS.ASSET).forEach(t => types.push(t));
  Object.values(SSE_EVENTS.ANALYSIS).forEach(t => types.push(t));
  Object.values(SSE_EVENTS.STYLE).forEach(t => types.push(t));
  Object.values(SSE_EVENTS.PUBLIC_CHARACTER).forEach(t => types.push(t));
  types.push(SSE_EVENTS.REFRESH);
  
  return types;
}

/**
 * 事件类型描述映射
 */
export const EVENT_DESCRIPTIONS: Record<string, string> = {
  [SSE_EVENTS.SYSTEM.CONNECTED]: 'SSE 连接建立成功',
  [SSE_EVENTS.SYSTEM.PING]: '心跳消息',
  [SSE_EVENTS.SYSTEM.ERROR]: '系统错误',
  [SSE_EVENTS.SYSTEM.ALERT]: '系统通知',
  [SSE_EVENTS.PROJECT.UPDATED]: '项目信息更新',
  [SSE_EVENTS.PROJECT.DELETED]: '项目被删除',
  [SSE_EVENTS.CHARACTER.CREATED]: '新角色创建',
  [SSE_EVENTS.CHARACTER.UPDATED]: '角色信息更新',
  [SSE_EVENTS.CHARACTER.DELETED]: '角色被删除',
  [SSE_EVENTS.SCENE.CREATED]: '新场景创建',
  [SSE_EVENTS.SCENE.UPDATED]: '场景信息更新',
  [SSE_EVENTS.SCENE.DELETED]: '场景被删除',
  [SSE_EVENTS.SHOT.CREATED]: '新分镜创建',
  [SSE_EVENTS.SHOT.UPDATED]: '分镜信息更新',
  [SSE_EVENTS.SHOT.DELETED]: '分镜被删除',
  [SSE_EVENTS.STORYBOARD.UPDATED]: '分镜表更新',
  [SSE_EVENTS.ASSET.GENERATED]: '素材生成完成',
  [SSE_EVENTS.ASSET.FAILED]: '素材生成失败',
  [SSE_EVENTS.ANALYSIS.STARTED]: '小说分析开始',
  [SSE_EVENTS.ANALYSIS.PROGRESS]: '分析进度更新',
  [SSE_EVENTS.ANALYSIS.PHASE_START]: '分析阶段开始',
  [SSE_EVENTS.ANALYSIS.PHASE_COMPLETE]: '分析阶段完成',
  [SSE_EVENTS.ANALYSIS.COMPLETED]: '小说分析完成',
  [SSE_EVENTS.ANALYSIS.FAILED]: '小说分析失败',
  [SSE_EVENTS.STYLE.UPDATED]: '项目风格更新',
  [SSE_EVENTS.PUBLIC_CHARACTER.CREATED]: '公共角色创建',
  [SSE_EVENTS.PUBLIC_CHARACTER.UPDATED]: '公共角色更新',
  [SSE_EVENTS.PUBLIC_CHARACTER.DELETED]: '公共角色删除',
  [SSE_EVENTS.PUBLIC_CHARACTER.IMAGE_GENERATING]: '公共角色图片生成中',
  [SSE_EVENTS.PUBLIC_CHARACTER.IMAGE_COMPLETED]: '公共角色图片生成完成',
  [SSE_EVENTS.PUBLIC_CHARACTER.IMAGE_FAILED]: '公共角色图片生成失败',
  [SSE_EVENTS.REFRESH]: '数据刷新通知',
};

export default SSE_EVENTS;

