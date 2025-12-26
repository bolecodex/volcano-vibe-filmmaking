export interface ProjectInfo {
  name: string;
  path: string;
  created_at?: string;
  updated_at?: string;
  current_phase: string;
  source_novel?: string;
  artifact_count: number;
}

export interface ProjectResponse {
  success: boolean;
  message: string;
  project?: ProjectInfo;
  project_path?: string;
}

export interface ProjectStatus {
  exists: boolean;
  has_manifest: boolean;
  has_source: boolean;
  phase?: string;
  progress: number;
}

export interface RecentProjectsResponse {
  projects: ProjectInfo[];
  total: number;
}

export interface SplitChaptersResponse {
  success: boolean;
  message: string;
  chapter_count?: number;
  output_dir?: string;
  review?: Record<string, any>;
  error?: string;
}

// ============ 章节相关类型 ============

export interface ChapterInfo {
  index: number;
  title: string;
  char_count: number;
  content_preview?: string;
  status?: string;
  issues?: string[];
}

export interface ChaptersListResponse {
  success: boolean;
  message: string;
  total_count: number;
  total_chars: number;
  detected_pattern?: string;
  detected_pattern_name?: string;
  chapters: ChapterInfo[];
}

export interface ChapterDetailResponse {
  success: boolean;
  message: string;
  chapter?: ChapterInfo;
  content?: string;
  file_path?: string;
}

