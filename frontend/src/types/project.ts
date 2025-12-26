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

