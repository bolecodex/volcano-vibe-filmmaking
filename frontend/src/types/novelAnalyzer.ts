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
 * 分镜数据
 */
export interface StoryboardData {
  shots: ShotItem[];
  total_shots?: number;
  [key: string]: any;
}

/**
 * 单个镜头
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

