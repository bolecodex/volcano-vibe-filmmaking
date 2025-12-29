/**
 * 风格锚点相关类型定义
 */

// ============================================================================
// 风格维度类型
// ============================================================================

/**
 * 风格维度信息
 */
export interface StyleAnchorDimensionsInfo {
  main_style?: string;        // 主画风类别
  art_mother?: string;        // 题材/美术母体
  linework?: string;          // 线稿与形体倾向
  coloring_texture?: string;  // 上色与质感
  lighting?: string;          // 光线基调
  color_palette?: string;     // 色彩倾向
  clarity_detail?: string;    // 清晰度与细节
}

/**
 * 风格锚点信息
 */
export interface StyleAnchorInfo {
  anchor_line: string;              // 锚点句（25-60字中文）
  dimensions: StyleAnchorDimensionsInfo;
  confidence?: number;              // 置信度（0.0-1.0）
  source_scope?: string;            // 来源范围
  violations?: string[];            // 违规项
  fix_suggestions?: string[];       // 修复建议
}

// ============================================================================
// API 响应类型
// ============================================================================

/**
 * 风格锚点状态响应
 */
export interface StyleAnchorStatusResponse {
  success: boolean;
  message: string;
  exists: boolean;
  json_file?: string;
  md_file?: string;
  in_memory: boolean;
  file_size?: number;
  modified_at?: string;
}

/**
 * 风格锚点响应
 */
export interface StyleAnchorResponse {
  success: boolean;
  message: string;
  style_anchor?: StyleAnchorInfo;
  created_at?: string;
  source?: string;
}

/**
 * 风格锚点更新响应
 */
export interface StyleAnchorUpdateResponse {
  success: boolean;
  message: string;
  old_value?: string;
  new_value?: string;
  updated_field?: string;
}

/**
 * 风格锚点维度更新响应
 */
export interface StyleAnchorDimensionUpdateResponse {
  success: boolean;
  message: string;
  dimension_key?: string;
  old_value?: string;
  new_value?: string;
}

/**
 * 风格锚点维度批量更新响应
 */
export interface StyleAnchorDimensionsBatchUpdateResponse {
  success: boolean;
  message: string;
  updated_dimensions?: string[];
  dimensions?: StyleAnchorDimensionsInfo;
}

/**
 * 风格锚点删除响应
 */
export interface StyleAnchorDeleteResponse {
  success: boolean;
  message: string;
  deleted_files?: string[];
}

/**
 * 风格锚点验证响应
 */
export interface StyleAnchorValidateResponse {
  success: boolean;
  message: string;
  passed: boolean;
  violations?: string[];
  missing_dimensions?: string[];
  fix_suggestions?: string[];
}

/**
 * 风格锚点运行响应
 */
export interface StyleAnchorRunResponse {
  success: boolean;
  message: string;
  task_id?: string;
  task_type?: string;
  mode?: string;
  anchor_line?: string;
  output_file?: string;
}

/**
 * 风格锚点依赖检查响应
 */
export interface StyleAnchorDependenciesResponse {
  success: boolean;
  message: string;
  worldbuilding_exists?: boolean;
  characters_exists?: boolean;
  chapters_exists?: boolean;
  recommended_mode?: string;
}

// ============================================================================
// 请求类型
// ============================================================================

/**
 * 更新锚点句请求
 */
export interface StyleAnchorLineUpdateRequest {
  anchor_line: string;
}

/**
 * 更新单个维度请求
 */
export interface StyleAnchorDimensionUpdateRequest {
  dimension_key: string;
  dimension_value: string;
}

/**
 * 批量更新维度请求
 */
export interface StyleAnchorDimensionsBatchUpdateRequest {
  main_style?: string;
  art_mother?: string;
  linework?: string;
  coloring_texture?: string;
  lighting?: string;
  color_palette?: string;
  clarity_detail?: string;
}

/**
 * 更新置信度请求
 */
export interface StyleAnchorConfidenceUpdateRequest {
  confidence: number;
}

