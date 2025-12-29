/**
 * 工作流相关类型定义
 */

// 步骤状态
export type StepStatus = 'pending' | 'in_progress' | 'completed' | 'error';

// 子任务
export interface SubTask {
  id: string;
  name: string;
  status: StepStatus;
  progress?: number;
  error?: string;
  canRerun: boolean;
}

// 工作流步骤
export interface WorkflowStep {
  id: string;
  stepNumber: number;
  name: string;
  status: StepStatus;
  progress?: number;
  result?: {
    count?: number;
    stats?: string;
  };
  subTasks?: SubTask[];
  canRerun: boolean;
}

// 工作流状态
export interface WorkflowState {
  steps: WorkflowStep[];
  currentStep: number;
  overallProgress: number;
  isProcessing: boolean;
}

// 任务进度数据
export interface TaskProgressData {
  task_id: string;
  progress: number;
  current_step: string;
  status?: string;
  agent_id?: string;  // 标识来自哪个 agent
  detail?: TaskProgressDetail;  // 详细信息
}

// 任务进度详情
export interface TaskProgressDetail {
  current_step?: string;
  current_chapter?: number;
  total_chapters?: number;
  chapter_index?: number;
  characters_found?: number;
  new_characters?: number;
  merged_characters?: number;
  layer?: number;
  current_group?: number;
  num_groups?: number;
  processed?: number;
  failed?: number;
  duration?: number;
  error?: string;
  [key: string]: any;  // 允许其他自定义字段
}

// 并行任务状态（带独立日志）
export interface ParallelTaskWithLogs {
  taskType: string;
  taskId: string | null;
  name: string;
  description: string;
  progress: number;
  status: 'pending' | 'running' | 'completed' | 'failed';
  logs: LogEntry[];  // 独立的日志数组
  detail?: TaskProgressDetail;  // 详细信息
}

// 处理状态
export interface ProcessingState {
  isProcessing: boolean;
  overallProgress: number;
  currentTask: {
    name: string;
    description: string;
    progress: number;
    estimatedTimeLeft?: number;
  } | null;
  logs: LogEntry[];
}

// 日志条目
export interface LogEntry {
  timestamp: string;
  message: string;
  level: 'info' | 'warn' | 'error';
}

// 章节信息（扩展）
export interface ChapterItem {
  index: number;
  title: string;
  char_count: number;
  content_preview?: string;
  status?: 'normal' | 'selected' | 'warning';
}

// 工作流API状态响应
export interface WorkflowStatusResponse {
  chapters: {
    success: boolean;
    total_count?: number;
    total_chars?: number;
  };
  characters: {
    exists: boolean;
    total_characters?: number;
  };
  worldbuilding: {
    exists: boolean;
    factions_count?: number;
    locations_count?: number;
  };
  narrative: {
    exists: boolean;
    has_narrative_structure?: boolean;
  };
  style?: {
    exists: boolean;
  };
  voice?: {
    has_profiles: boolean;
    has_scripts: boolean;
  };
}

// ========== 任务管理类型 ==========

// 任务状态枚举
export type TaskStatusEnum = 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';

// 任务类型枚举
export type TaskTypeEnum = 
  | 'character_extraction'
  | 'worldbuilding_extraction'
  | 'narrative_extraction'
  | 'narrative_analysis'  // 兼容旧名称
  | 'screenplay_generation'
  | 'storyboard_generation'
  | 'style_extraction'
  | 'style_anchor'
  | 'voice_extraction';

// 任务信息
export interface TaskInfo {
  task_id: string;
  task_type: TaskTypeEnum;
  project_path: string;
  status: TaskStatusEnum;
  progress: number;
  current_step: string | null;
  result: any | null;
  error: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

// 任务状态响应
export interface TaskStatusResponse {
  success: boolean;
  message: string;
  task: TaskInfo | null;
}

// 任务列表响应
export interface TaskListResponse {
  success: boolean;
  message: string;
  total_count: number;
  tasks: TaskInfo[];
}

