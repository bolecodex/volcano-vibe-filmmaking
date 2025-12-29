/**
 * 角色视觉相关类型定义
 */

// 图像类型
export type ImageType = 'portrait' | 'full_body';

// 视觉状态
export type VisualStatus = 'pending' | 'processing' | 'completed' | 'failed';

// 图像信息
export interface CharacterVisualImageInfo {
  urls: string[];
  files: string[];
  generation_type: 'txt2img' | 'img2img';
  success: boolean;
  error?: string;
}

// 提示词信息
export interface CharacterVisualPrompts {
  portrait_cn?: string;
  portrait_en?: string;
  full_body_cn?: string;
  full_body_en?: string;
}

// 角色视觉摘要信息（列表项）
export interface CharacterVisualSummaryInfo {
  character_name: string;
  status: VisualStatus;
  has_portrait: boolean;
  has_full_body: boolean;
}

// 角色视觉详情
export interface CharacterVisualInfo {
  character_id: string;
  character_name: string;
  prompts?: CharacterVisualPrompts;
  images?: Record<ImageType, CharacterVisualImageInfo>;
  status: VisualStatus;
  error?: string;
  started_at?: string;
  completed_at?: string;
}

// ============ API 响应类型 ============

// 统计状态响应
export interface CharacterVisualStatusResponse {
  success: boolean;
  message: string;
  exists: boolean;
  total_characters: number;
  success_count: number;
  failed_count: number;
  portrait_count: number;
  full_body_count: number;
  generated_at?: string;
}

// 视觉列表响应
export interface CharacterVisualListResponse {
  success: boolean;
  message: string;
  total: number;
  visuals: CharacterVisualSummaryInfo[];
}

// 视觉详情响应
export interface CharacterVisualDetailResponse {
  success: boolean;
  message: string;
  visual: CharacterVisualInfo;
}

// 更新响应
export interface CharacterVisualUpdateResponse {
  success: boolean;
  message: string;
  character_name: string;
  prompts: CharacterVisualPrompts;
}

// 删除响应
export interface CharacterVisualDeleteResponse {
  success: boolean;
  message: string;
  character_name: string;
  deleted_files: string[];
}

// 重新生成响应
export interface CharacterVisualRegenerateResponse {
  success: boolean;
  message: string;
  character_name: string;
  status?: VisualStatus;
  prompts?: CharacterVisualPrompts;
  images?: Record<string, any>;
  error?: string;
}

// 图像路径响应
export interface CharacterVisualImagePathResponse {
  success: boolean;
  message: string;
  character_name: string;
  image_type: ImageType;
  path?: string;
}

// 导出响应
export interface CharacterVisualExportResponse {
  success: boolean;
  message: string;
  export_dir?: string;
  exported_files: string[];
  total_files: number;
}

// 运行响应
export interface CharacterVisualRunResponse {
  success: boolean;
  message: string;
  total_characters: number;
  success_count: number;
  failed_count: number;
  elapsed_time?: number;
  output_file?: string;
}

// 任务创建响应
export interface CharacterVisualTaskResponse {
  success: boolean;
  message: string;
  task_id: string;
  task_type: string;
}

// ============ 请求类型 ============

// 提示词更新请求
export interface CharacterVisualPromptsUpdateRequest {
  portrait_cn?: string;
  portrait_en?: string;
  full_body_cn?: string;
  full_body_en?: string;
}

// 重新生成请求
export interface CharacterVisualRegenerateRequest {
  output_types?: ImageType[];
}

// 导出请求
export interface CharacterVisualExportRequest {
  export_dir?: string;
}

