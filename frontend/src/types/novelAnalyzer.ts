/**
 * 小说分析器类型定义
 */

// ========== 请求类型 ==========

/**
 * 分析请求
 */
export interface NovelAnalyzeRequest {
  content?: string;
  file_path?: string;
  enable_storyboard?: boolean;
  output_dir?: string;
}

// ========== 响应类型 ==========

/**
 * 分析响应
 */
export interface NovelAnalyzeResponse {
  success: boolean;
  message: string;
  task_id?: string;
}

/**
 * 分析结果响应
 */
export interface NovelAnalysisResultResponse {
  success: boolean;
  message: string;
  data?: NovelAnalysisResult;
}

/**
 * 分析状态响应
 */
export interface NovelAnalysisStatusResponse {
  success: boolean;
  task_id: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';
  progress: number;
  current_step: string;
  error?: string;
  created_at?: string;
  started_at?: string;
  completed_at?: string;
}

// ========== 数据类型 ==========

/**
 * 分析结果
 */
export interface NovelAnalysisResult {
  success: boolean;
  source_file?: string;
  content_length: number;
  synopsis?: SynopsisResult;
  highlights?: HighlightItem[];
  art_style?: ArtStyleResult;
  entities?: EntityResult;
  storyboard?: StoryboardData;
  formatted_output?: string;
  saved_files?: SavedFiles;
  errors?: string[];
}

/**
 * 故事梗概
 */
export interface SynopsisResult {
  title: string;
  genre: string;
  summary: string;
  core_conflict: string;
  themes: string[];
}

/**
 * 故事亮点
 */
export interface HighlightItem {
  index: number;
  title: string;
  description: string;
  highlight_type: string;
}

/**
 * 美术风格
 */
export interface ArtStyleResult {
  base_style: string;
  style_keywords: string[];
  detailed_prompt: string;
  mood: string;
  genre: string;
}

/**
 * 实体结果
 */
export interface EntityResult {
  characters: CharacterEntity[];
  scenes: SceneEntity[];
  character_count: number;
  scene_count: number;
}

/**
 * 角色实体
 */
export interface CharacterEntity {
  elementCtx: {
    name: string;
    gender: string;
    ageGroup: string;
    prompt: string;
    [key: string]: any;
  };
  [key: string]: any;
}

/**
 * 场景实体
 */
export interface SceneEntity {
  elementCtx: {
    name: string;
    style: string;
    prompt: string;
    [key: string]: any;
  };
  [key: string]: any;
}

/**
 * 分镜数据（支持新旧两种格式）
 */
export interface StoryboardData {
  // 新格式：场景列表（每个场景包含多个镜头）
  scenes?: StoryboardScene[];
  meta?: StoryboardMeta;
  // 旧格式：扁平镜头列表
  shots?: ShotItem[];
  total_shots?: number;
  [key: string]: any;
}

/**
 * 分镜元信息
 */
export interface StoryboardMeta {
  generated_at?: string;
  source?: string;
  art_style?: string;
  total_scenes?: number;
  total_shots?: number;
}

/**
 * 分镜场景
 */
export interface StoryboardScene {
  sceneId: number;
  sceneName: string;
  location?: string;
  timeOfDay?: string;
  description?: string;
  atmosphere?: string;
  shots: StoryboardShot[];
}

/**
 * 镜头信息（新格式）
 */
export interface StoryboardShot {
  shotNumber: number;
  shotType?: string;
  camera?: {
    angle?: string;
    movement?: string;
  };
  characters?: string[];
  composition?: string;
  dialogues?: StoryboardDialogue[];
  prompts?: {
    image?: string;
    video?: string;
  };
}

/**
 * 对白信息
 */
export interface StoryboardDialogue {
  type?: 'narration' | 'dialogue' | 'inner' | 'off_screen';
  speaker?: string;
  text: string;
}

/**
 * 单个镜头（旧格式）
 */
export interface ShotItem {
  shot_id: number | string;
  scene: string;
  description: string;
  characters?: string[];
  dialogue?: string;
  action?: string;
  camera?: string;
  [key: string]: any;
}

/**
 * 保存的文件
 */
export interface SavedFiles {
  characters?: string;
  scenes?: string;
  analysis?: string;
  full_result?: string;
  report?: string;
}

// ========== 进度事件类型 ==========

/**
 * 进度事件
 */
export interface AnalysisProgressEvent {
  task_id: string;
  phase: string;
  message: string;
  progress: number;
}

/**
 * 日志事件
 */
export interface AnalysisLogEvent {
  task_id: string;
  message: string;
  level: 'info' | 'debug' | 'warning' | 'error' | 'stream';
  timestamp: string;
}

// ========== 阶段状态 ==========

export type PhaseStatus = 'pending' | 'running' | 'completed';

export interface PhasesState {
  phase1: PhaseStatus;
  phase2: PhaseStatus;
  phase3: PhaseStatus;
  phase4: PhaseStatus;
}

// ========== 检查点/执行记录类型 ==========

/**
 * 执行记录摘要（列表项）
 */
export interface ExecutionRecordSummary {
  execution_id: string;
  source_file?: string;
  current_phase: string;
  completed_phases: string[];
  is_completed: boolean;
  created_at: string;
  updated_at: string;
  error?: string;
  story_title?: string;     // 故事标题
  story_summary?: string;   // 故事概要
}

/**
 * 执行记录详情
 */
export interface ExecutionRecordDetail {
  execution_id: string;
  source_file?: string;
  content_hash?: string;
  current_phase: string;
  completed_phases: string[];
  phase_results: {
    phase1_highlight?: any;
    phase1_style?: any;
    phase2_entities?: any;
    phase3_aggregated?: any;
    phase4_storyboard?: any;
    [key: string]: any;
  };
  is_completed: boolean;
  error?: string | null;
  created_at: string;
  updated_at: string;
}

/**
 * 列出执行记录响应
 */
export interface CheckpointsListResponse {
  success: boolean;
  message: string;
  data: ExecutionRecordSummary[];
  total: number;
}

/**
 * 获取执行记录详情响应
 */
export interface CheckpointDetailResponse {
  success: boolean;
  message: string;
  data: ExecutionRecordDetail;
}

/**
 * 恢复执行请求
 */
export interface CheckpointResumeRequest {
  execution_id: string;
  content?: string;
}

/**
 * 恢复执行响应
 */
export interface CheckpointResumeResponse {
  success: boolean;
  message: string;
  task_id?: string;
}

/**
 * 删除执行记录响应
 */
export interface CheckpointDeleteResponse {
  success: boolean;
  message: string;
}

/**
 * 清理执行记录请求
 */
export interface CheckpointCleanupRequest {
  older_than_days: number;
}

/**
 * 清理执行记录响应
 */
export interface CheckpointCleanupResponse {
  success: boolean;
  message: string;
  cleaned_count: number;
}

// ========== 分析结果导入类型 ==========

/**
 * 导入分析结果请求
 */
export interface ImportAnalysisRequest {
  analysis_id: string;
}

/**
 * 导入分析结果响应
 */
export interface ImportAnalysisResponse {
  success: boolean;
  message: string;
  data?: {
    analysis_id: string;
    imported_at: string;
  };
  error?: string;
}

// ========== 主体管理类型 ==========

/**
 * 主体图片信息
 */
export interface EntityImage {
  id: number;
  path: string;
  url: string;
  is_current: boolean;
  created_at: string;
}

/**
 * 角色主体详情（包含图片）
 */
export interface CharacterWithImages extends CharacterEntity {
  id: number;
  analysis_id: string;
  images: EntityImage[];
}

/**
 * 场景主体详情（包含图片）
 */
export interface SceneWithImages extends SceneEntity {
  id: number;
  analysis_id: string;
  images: EntityImage[];
}

/**
 * 获取主体列表响应
 */
export interface EntitiesListResponse {
  success: boolean;
  message: string;
  data: {
    analysis_id: string;
    characters: CharacterWithImages[];
    scenes: SceneWithImages[];
  };
}

// ========== 分镜头列表类型 ==========

/**
 * 分镜头对白
 */
export interface StoryboardShotDialogue {
  type: 'narration' | 'dialogue' | 'inner' | 'off_screen';
  speaker: string;
  text: string;
}

/**
 * 分镜头详情
 */
export interface StoryboardShotDetail {
  id: number;
  shot_number: number;
  shot_type: string;
  camera_angle: string;
  camera_movement: string;
  composition: string;
  image_prompt: string;
  video_prompt: string;
  image_status: 'pending' | 'generating' | 'completed' | 'error';
  image_url: string | null;
  image_path: string | null;
  video_status: 'pending' | 'generating' | 'completed' | 'error';
  video_url: string | null;
  video_path: string | null;
  characters: string[];
  dialogues: StoryboardShotDialogue[];
}

/**
 * 分镜头场景
 */
export interface StoryboardSceneDetail {
  id: number;
  scene_id: number;
  scene_name: string;
  location: string;
  time_of_day: string;
  description: string;
  atmosphere: string;
  shots: StoryboardShotDetail[];
}

/**
 * 获取分镜头列表响应
 */
export interface StoryboardListResponse {
  success: boolean;
  message: string | null;
  data: {
    scenes: StoryboardSceneDetail[];
  };
}

