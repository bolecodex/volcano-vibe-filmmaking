/**
 * 角色相关类型定义
 */

// 角色类型枚举
export type CharacterType = 'protagonist' | 'main' | 'supporting' | 'minor';

// 关系类型枚举
export type RelationType =
  | 'family' | 'friend' | 'enemy' | 'rival'
  | 'lover' | 'mentor' | 'student' | 'colleague'
  | 'ally' | 'subordinate' | 'acquaintance';

// 关键对白
export interface KeyDialogue {
  text: string;
  chapter: number;
  context?: string;
}

// 角色视觉档案 - 用于生成绘画提示词
export interface VisualProfile {
  // 基础外貌
  age_range?: string;
  height?: string;
  build?: string;
  skin_tone?: string;

  // 面部特征
  face_shape?: string;
  eyes?: string;
  eye_color?: string;
  nose?: string;
  lips?: string;
  distinguishing_marks?: string[];

  // 发型
  hair_length?: string;
  hair_style?: string;
  hair_color?: string;

  // 服装
  default_outfit?: string;
  outfit_style?: string;
  accessories?: string[];

  // 气质神态
  aura?: string;
  typical_expression?: string;
  posture?: string;

  // 绘画提示词
  portrait_prompt_cn?: string;
  portrait_prompt_en?: string;
  full_body_prompt_cn?: string;
  full_body_prompt_en?: string;
}

// 角色信息
export interface CharacterInfo {
  id: string;
  name: string;
  aliases: string[];
  type: CharacterType;
  gender?: string;
  species?: string;
  affiliation?: string;
  title?: string;
  appearance?: string;
  personality: string[];
  abilities: string[];
  background?: string;
  is_refined: boolean;
  first_appearance?: number;
  last_appearance?: number;
  appearance_count: number;
  appearance_chapters: number[];
  dialogue_count: number;
  key_dialogues: KeyDialogue[];
  character_arc?: string;
  design_prompt?: string;
  design_notes?: string;
  visual_profile?: VisualProfile;
}

// 角色摘要（用于列表）
export interface CharacterSummary {
  id: string;
  name: string;
  type: CharacterType;
  appearances: number;
  dialogues: number;
  is_refined: boolean;
}

// 被过滤角色信息
export interface FilteredCharacterInfo {
  name: string;
  appearances: number;
  dialogues: number;
  reason: string;
}

// 角色关系信息
export interface RelationshipInfo {
  from: string;
  to: string;
  type: RelationType;
  description?: string;
  is_mutual: boolean;
  strength: number;
  start_chapter?: number;
  change_events: {
    chapter: number;
    description: string;
  }[];
}

// ============ API 响应类型 ============

// 角色列表响应
export interface CharactersListResponse {
  success: boolean;
  message: string;
  total_count: number;
  main_characters: CharacterInfo[];
  minor_characters: CharacterInfo[];
  summary?: {
    total_characters?: number;
    total_relationships?: number;
    main_characters_count?: number;
    supporting_characters_count?: number;
    minor_characters_count?: number;
  };
}

// 角色详情响应
export interface CharacterDetailResponse {
  success: boolean;
  message: string;
  character?: CharacterInfo;
}

// 角色更新响应
export interface CharacterUpdateResponse {
  success: boolean;
  message: string;
  character?: CharacterInfo;
}

// 角色创建响应
export interface CharacterCreateResponse {
  success: boolean;
  message: string;
  character_id?: string;
  character?: CharacterInfo;
  error?: string;
}

// 角色删除响应
export interface CharacterDeleteResponse {
  success: boolean;
  message: string;
  deleted_character?: Record<string, any>;
  removed_relationships: number;
}

// 被过滤角色列表响应
export interface FilteredCharactersListResponse {
  success: boolean;
  message: string;
  total: number;
  characters: FilteredCharacterInfo[];
}

// 角色恢复响应
export interface CharacterRestoreResponse {
  success: boolean;
  message: string;
  character_id?: string;
  character?: CharacterInfo;
  note?: string;
  error?: string;
}

// 关系列表响应
export interface RelationshipsListResponse {
  success: boolean;
  message: string;
  total_count: number;
  relationships: RelationshipInfo[];
}

// 关系更新响应
export interface RelationshipUpdateResponse {
  success: boolean;
  message: string;
  relationship?: RelationshipInfo;
}

// 角色状态响应
export interface CharacterStatusResponse {
  success: boolean;
  exists: boolean;
  message: string;
  total_characters?: number;
  main_characters_count?: number;
  minor_characters_count?: number;
  total_relationships?: number;
  updated_at?: string;
  created_at?: string;
}

// ============ 请求类型 ============

// 创建角色请求
export interface CharacterCreateRequest {
  name: string;
  gender?: string;
  species?: string;
  appearance?: string;
  personality?: string[];
  background?: string;
  character_type?: CharacterType;
  aliases?: string[];
  affiliation?: string;
  title?: string;
}

// 更新角色请求
export interface CharacterUpdateRequest {
  name?: string;
  aliases?: string[];
  type?: CharacterType;
  gender?: string;
  species?: string;
  affiliation?: string;
  title?: string;
  appearance?: string;
  personality?: string[];
  abilities?: string[];
  background?: string;
  character_arc?: string;
  design_prompt?: string;
  design_notes?: string;
}

// 更新关系请求
export interface RelationshipUpdateRequest {
  type?: RelationType;
  description?: string;
  is_mutual?: boolean;
  strength?: number;
}

// 角色运行响应
export interface CharacterRunResponse {
  success: boolean;
  message: string;
  task_id?: string;
  task_type?: string;
  output_file?: string;
  character_count?: number;
  relationship_count?: number;
}

