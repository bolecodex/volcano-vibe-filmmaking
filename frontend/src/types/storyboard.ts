/**
 * 分镜相关类型定义
 */

// ============================================================================
// 帧相关类型
// ============================================================================

/**
 * 帧概览信息
 */
export interface FrameInfo {
  frame_id: string;
  frame_number: number;
  scene_number: number;
  episode_number: number;
  shot_type: string;
  camera_movement: string;
  camera_angle: string;
  visual_description: string;
  duration: number;
  frame_type: string;
  dialogue?: string;
  dialogue_character?: string;
  has_dialogue: boolean;
}

/**
 * 帧详细信息
 */
export interface FrameDetailInfo {
  frame_id: string;
  frame_number: number;
  scene_number: number;
  episode_number: number;
  shot_type: string;
  camera_movement: string;
  movement_direction: string;
  camera_angle: string;
  composition_notes: string;
  visual_description: string;
  characters_in_frame: string[];
  character_positions: Record<string, string>;
  action_description: string;
  background_description: string;
  lighting: string;
  mood: string;
  dialogue?: string;
  dialogue_character?: string;
  sound_effects: string[];
  music_note?: string;
  duration: number;
  timing_note: string;
  frame_type: string;
  notes?: string;
}

// ============================================================================
// 场景相关类型
// ============================================================================

/**
 * 场景概览信息
 */
export interface SceneInfo {
  scene_id: string;
  scene_number: number;
  episode_number: number;
  scene_heading: string;
  total_frames: number;
  total_duration: number;
  characters: string[];
}

/**
 * 场景详细信息
 */
export interface SceneDetailInfo {
  scene_id: string;
  scene_number: number;
  episode_number: number;
  scene_heading: string;
  scene_description: string;
  frames: FrameDetailInfo[];
  total_frames: number;
  total_duration: number;
  characters: string[];
  key_emotions: string[];
  transition_in: string;
  transition_out: string;
}

// ============================================================================
// 集相关类型
// ============================================================================

/**
 * 集概览信息
 */
export interface EpisodeInfo {
  episode_number: number;
  title: string;
  scene_count: number;
  total_frames: number;
  total_duration: number;
}

/**
 * 集详细信息
 */
export interface EpisodeDetailInfo {
  episode_number: number;
  title: string;
  scenes: SceneInfo[];
  total_frames: number;
  total_duration: number;
}

// ============================================================================
// 汇总信息
// ============================================================================

/**
 * 分镜汇总信息
 */
export interface StoryboardSummary {
  total_episodes: number;
  total_scenes: number;
  total_frames: number;
  total_duration: number;
  total_duration_minutes: number;
}

// ============================================================================
// 请求类型
// ============================================================================

/**
 * 创建帧请求
 */
export interface FrameCreateRequest {
  shot_type: string;
  visual_description: string;
  camera_movement?: string;
  camera_angle?: string;
  duration?: number;
  dialogue?: string;
  dialogue_character?: string;
  action_description?: string;
  characters_in_frame?: string[];
  sound_effects?: string[];
  music_note?: string;
  lighting?: string;
  mood?: string;
  frame_type?: string;
  notes?: string;
}

/**
 * 更新帧请求
 */
export interface FrameUpdateRequest {
  shot_type?: string;
  camera_movement?: string;
  movement_direction?: string;
  camera_angle?: string;
  composition_notes?: string;
  visual_description?: string;
  characters_in_frame?: string[];
  character_positions?: Record<string, string>;
  action_description?: string;
  background_description?: string;
  lighting?: string;
  mood?: string;
  dialogue?: string;
  dialogue_character?: string;
  sound_effects?: string[];
  music_note?: string;
  duration?: number;
  timing_note?: string;
  frame_type?: string;
  notes?: string;
}

/**
 * 更新场景元数据请求
 */
export interface SceneMetadataUpdateRequest {
  scene_heading?: string;
  scene_description?: string;
  characters?: string[];
  key_emotions?: string[];
  transition_in?: string;
  transition_out?: string;
}

/**
 * 帧重排序请求
 */
export interface FrameReorderRequest {
  frame_order: number[];
}

/**
 * 帧合并请求
 */
export interface FrameMergeRequest {
  frame_numbers: number[];
}

/**
 * 帧拆分请求
 */
export interface FrameSplitRequest {
  split_at_duration?: number;
}

/**
 * 批量帧更新项
 */
export interface BatchFrameUpdate {
  frame_number: number;
  updates: FrameUpdateRequest;
}

/**
 * 批量帧更新请求
 */
export interface BatchFrameUpdateRequest {
  updates: BatchFrameUpdate[];
}

// ============================================================================
// 响应类型
// ============================================================================

/**
 * 分镜响应基类
 */
export interface StoryboardResponse {
  success: boolean;
  message?: string;
}

/**
 * 分镜汇总响应
 */
export interface StoryboardSummaryResponse extends StoryboardResponse {
  data?: StoryboardSummary;
}

/**
 * 集列表响应
 */
export interface EpisodesListResponse extends StoryboardResponse {
  episodes: EpisodeInfo[];
}

/**
 * 集详情响应
 */
export interface EpisodeDetailResponse extends StoryboardResponse {
  episode?: EpisodeDetailInfo;
}

/**
 * 场景列表响应
 */
export interface ScenesListResponse extends StoryboardResponse {
  scenes: SceneInfo[];
}

/**
 * 场景详情响应
 */
export interface SceneDetailResponse extends StoryboardResponse {
  scene?: SceneDetailInfo;
}

/**
 * 帧列表响应
 */
export interface FramesListResponse extends StoryboardResponse {
  scene_id: string;
  scene_heading: string;
  total_frames: number;
  total_duration: number;
  frames: FrameInfo[];
}

/**
 * 帧详情响应
 */
export interface FrameDetailResponse extends StoryboardResponse {
  frame?: FrameDetailInfo;
}

/**
 * 帧操作响应
 */
export interface FrameOperationResponse extends StoryboardResponse {
  frame?: FrameDetailInfo;
  total_frames?: number;
}

/**
 * 帧拆分响应
 */
export interface FrameSplitResponse extends StoryboardResponse {
  first_frame?: FrameDetailInfo;
  second_frame?: FrameDetailInfo;
  total_frames?: number;
}

/**
 * 帧合并响应
 */
export interface FrameMergeResponse extends StoryboardResponse {
  merged_frame?: FrameDetailInfo;
  total_frames?: number;
}

/**
 * 任务创建响应
 */
export interface StoryboardRunResponse {
  success: boolean;
  task_id: string;
  message: string;
}

/**
 * 分镜状态响应（用于检查是否有分镜数据）
 */
export interface StoryboardStatusResponse {
  exists: boolean;
  total_episodes?: number;
  total_scenes?: number;
  total_frames?: number;
  total_duration?: number;
}

// ============================================================================
// 常量枚举
// ============================================================================

/**
 * 景别类型
 */
export const SHOT_TYPES = [
  { value: 'ECU', label: '特写 (ECU)' },
  { value: 'CU', label: '近景 (CU)' },
  { value: 'MCU', label: '中近景 (MCU)' },
  { value: 'MS', label: '中景 (MS)' },
  { value: 'MLS', label: '中远景 (MLS)' },
  { value: 'LS', label: '远景 (LS)' },
  { value: 'ELS', label: '大远景 (ELS)' },
  { value: 'OTS', label: '过肩镜头 (OTS)' },
  { value: 'POV', label: '主观镜头 (POV)' },
  { value: 'INSERT', label: '插入镜头' },
] as const;

/**
 * 镜头运动类型
 */
export const CAMERA_MOVEMENTS = [
  { value: '静止', label: '静止' },
  { value: '推', label: '推镜头' },
  { value: '拉', label: '拉镜头' },
  { value: '摇', label: '摇镜头' },
  { value: '移', label: '移动镜头' },
  { value: '跟', label: '跟镜头' },
  { value: '升', label: '升镜头' },
  { value: '降', label: '降镜头' },
  { value: '环绕', label: '环绕镜头' },
  { value: '手持', label: '手持镜头' },
] as const;

/**
 * 机位角度
 */
export const CAMERA_ANGLES = [
  { value: '平视', label: '平视' },
  { value: '俯视', label: '俯视' },
  { value: '仰视', label: '仰视' },
  { value: '鸟瞰', label: '鸟瞰' },
  { value: '斜角', label: '斜角' },
] as const;

/**
 * 帧类型
 */
export const FRAME_TYPES = [
  { value: '对话', label: '对话' },
  { value: '动作', label: '动作' },
  { value: '反应', label: '反应' },
  { value: '场景', label: '场景' },
  { value: '转场', label: '转场' },
  { value: '空镜', label: '空镜' },
] as const;

/**
 * 转场类型
 */
export const TRANSITION_TYPES = [
  { value: 'CUT TO', label: '硬切' },
  { value: 'FADE IN', label: '淡入' },
  { value: 'FADE OUT', label: '淡出' },
  { value: 'DISSOLVE TO', label: '溶解' },
  { value: 'WIPE TO', label: '划变' },
  { value: 'SMASH CUT', label: '快切' },
  { value: 'MATCH CUT', label: '匹配切' },
] as const;

