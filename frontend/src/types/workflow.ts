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

