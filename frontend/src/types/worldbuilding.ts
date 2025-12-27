/**
 * 世界观相关类型定义
 */

// ============ 基础类型 ============

// 时代设定
export interface EraInfo {
  period_type: string;
  period_name: string;
  time_description: string;
  historical_events: HistoricalEvent[];
}

export interface HistoricalEvent {
  name: string;
  time: string;
  description: string;
  impact: string;
}

// 地理设定
export interface GeographyInfo {
  world_scope: string;
  main_regions: RegionInfo[];
  special_locations: string[];
}

export interface RegionInfo {
  name: string;
  description: string;
  climate?: string;
  features?: string[];
}

// 社会体系
export interface SocietyInfo {
  political_structure: string;
  social_classes: SocialClass[];
  economy: EconomyInfo;
  cultural_practices: CulturalPractice[];
}

export interface SocialClass {
  name: string;
  characteristics: string;
  population_ratio: string;
}

export interface EconomyInfo {
  currency?: string;
  main_industries?: string[];
  trade_routes?: string[];
}

export interface CulturalPractice {
  name: string;
  practice_type: string;
  description: string;
}

// 力量体系
export interface PowerSystemInfo {
  system_type: string;
  system_name: string;
  power_source: string;
  levels: PowerLevel[];
  special_abilities: string[];
  rules_and_limits: string[];
}

export interface PowerLevel {
  name: string;
  level_number: number;
  description: string;
  abilities: string[];
  requirements: string;
}

// 势力组织
export interface FactionInfo {
  name: string;
  faction_type: string;
  description: string;
  leader?: string;
  notable_members: string[];
  headquarters?: string;
  ideology?: string;
  allies: string[];
  enemies: string[];
  power_level?: string;
  key_members?: string[];
  territory?: string;
  signature_elements?: string[];
}

// 地点
export interface LocationInfo {
  name: string;
  location_type: string;
  description: string;
  region?: string;
  importance: string;
  features: string[];
  inhabitants: string[];
  events: string[];
  visual_description?: string;
  atmosphere?: string;
  significance?: string;
  first_appearance?: number;
}

// 物品
export interface ArtifactInfo {
  name: string;
  artifact_type: string;
  description: string;
  abilities: string[];
  origin?: string;
  current_owner?: string;
  rarity?: string;
  visual_description?: string;
  owner?: string;
  significance?: string;
}

// 生物种族
export interface CreatureInfo {
  name: string;
  creature_type: string;
  description: string;
  habitat?: string;
  abilities: string[];
  threat_level?: string;
  notable_individuals: string[];
  visual_description?: string;
  relation_to_humans?: string;
}

// 视觉指南
export interface VisualGuidelinesInfo {
  overall_aesthetic: string;
  architecture_style: string;
  clothing_style: string;
  weapon_style: string;
  color_palette: string[];
  lighting_atmosphere: string;
  reference_inspirations: string[];
  aesthetic_keywords: string[];
}

// 语言术语
export interface LanguageTermsInfo {
  honorifics: HonorificInfo[];
  special_terms: TermInfo[];
  speech_style: string;
}

export interface HonorificInfo {
  term: string;
  usage: string;
  social_level: string;
}

export interface TermInfo {
  term: string;
  meaning: string;
}

// ============ 完整世界观数据 ============

export interface WorldbuildingData {
  meta: {
    novel_type: string;
    world_type: string;
    analysis_confidence: number;
    extraction_notes: string[];
  };
  era: EraInfo;
  geography: GeographyInfo;
  society: SocietyInfo;
  power_system: PowerSystemInfo;
  factions: FactionInfo[];
  locations: LocationInfo[];
  artifacts: ArtifactInfo[];
  creatures: CreatureInfo[];
  visual_guidelines: VisualGuidelinesInfo;
  language_and_terms: LanguageTermsInfo;
  created_at?: string;
  updated_at?: string;
}

// ============ API响应类型 ============

export interface WorldbuildingResponse {
  success: boolean;
  message: string;
  data: WorldbuildingData;
}

export interface WorldbuildingSummaryResponse {
  success: boolean;
  message: string;
  summary: {
    novel_type: string;
    world_type: string;
    analysis_confidence: number;
    factions_count: number;
    locations_count: number;
    artifacts_count: number;
    creatures_count: number;
    power_levels_count: number;
    historical_events_count: number;
    visual_keywords: string[];
    overall_aesthetic: string;
    extraction_notes: string[];
  };
}

export interface WorldbuildingStatusResponse {
  success: boolean;
  exists: boolean;
  message: string;
  novel_type?: string;
  world_type?: string;
  analysis_confidence?: number;
  factions_count?: number;
  locations_count?: number;
  updated_at?: string;
  created_at?: string;
}

export interface WorldbuildingRunResponse {
  success: boolean;
  message: string;
  task_id: string;
  task_type: string;
}

// 势力列表响应
export interface FactionsListResponse {
  success: boolean;
  message: string;
  total_count: number;
  factions: FactionInfo[];
}

// 地点列表响应
export interface LocationsListResponse {
  success: boolean;
  message: string;
  total_count: number;
  locations: LocationInfo[];
}

// 物品列表响应
export interface ArtifactsListResponse {
  success: boolean;
  message: string;
  total_count: number;
  artifacts: ArtifactInfo[];
}

// 生物列表响应
export interface CreaturesListResponse {
  success: boolean;
  message: string;
  total_count: number;
  creatures: CreatureInfo[];
}

// ============ 创建/更新请求类型 ============

export interface FactionCreateRequest {
  name: string;
  faction_type?: string;
  description?: string;
  power_level?: string;
  territory?: string;
  leader?: string;
  key_members?: string[];
  allies?: string[];
  enemies?: string[];
  signature_elements?: string[];
}

export interface FactionUpdateRequest {
  description?: string;
  power_level?: string;
  territory?: string;
  leader?: string;
  key_members?: string[];
  allies?: string[];
  enemies?: string[];
  signature_elements?: string[];
}

export interface LocationCreateRequest {
  name: string;
  location_type?: string;
  region?: string;
  description?: string;
  visual_description?: string;
  atmosphere?: string;
  significance?: string;
  first_appearance?: number;
}

export interface LocationUpdateRequest {
  description?: string;
  visual_description?: string;
  atmosphere?: string;
  significance?: string;
  region?: string;
}

export interface ArtifactCreateRequest {
  name: string;
  artifact_type?: string;
  rarity?: string;
  description?: string;
  visual_description?: string;
  abilities?: string[];
  owner?: string;
  significance?: string;
}

export interface ArtifactUpdateRequest {
  description?: string;
  visual_description?: string;
  abilities?: string[];
  owner?: string;
  significance?: string;
  rarity?: string;
}

export interface CreatureCreateRequest {
  name: string;
  creature_type?: string;
  description?: string;
  visual_description?: string;
  abilities?: string[];
  habitat?: string;
  relation_to_humans?: string;
}

export interface CreatureUpdateRequest {
  description?: string;
  visual_description?: string;
  abilities?: string[];
  habitat?: string;
  relation_to_humans?: string;
}

export interface PowerLevelCreateRequest {
  name: string;
  level_number?: number;
  description?: string;
  abilities?: string[];
  requirements?: string;
}

export interface PowerLevelUpdateRequest {
  level_number?: number;
  description?: string;
  abilities?: string[];
  requirements?: string;
}

export interface PowerSystemUpdateRequest {
  system_name?: string;
  system_type?: string;
  power_source?: string;
  rules_and_limits?: string[];
}

export interface HistoricalEventCreateRequest {
  name: string;
  time?: string;
  description?: string;
  impact?: string;
}

export interface HistoricalEventUpdateRequest {
  time?: string;
  description?: string;
  impact?: string;
}

export interface EraUpdateRequest {
  period_type?: string;
  period_name?: string;
  time_description?: string;
}

export interface VisualGuidelinesUpdateRequest {
  overall_aesthetic?: string;
  architecture_style?: string;
  clothing_style?: string;
  weapon_style?: string;
  color_palette?: string[];
  lighting_atmosphere?: string;
  reference_inspirations?: string[];
  aesthetic_keywords?: string[];
}

export interface SocialClassCreateRequest {
  name: string;
  characteristics?: string;
  population_ratio?: string;
}

export interface SocialClassUpdateRequest {
  characteristics?: string;
  population_ratio?: string;
}

export interface CulturalPracticeCreateRequest {
  name: string;
  practice_type?: string;
  description?: string;
}

export interface CulturalPracticeUpdateRequest {
  practice_type?: string;
  description?: string;
}

export interface HonorificCreateRequest {
  term: string;
  usage?: string;
  social_level?: string;
}

export interface HonorificUpdateRequest {
  usage?: string;
  social_level?: string;
}

export interface TermCreateRequest {
  term: string;
  meaning?: string;
}

export interface TermUpdateRequest {
  meaning?: string;
}

// ============ 视图类型 ============

// 世界观分类标签
export type WorldbuildingCategory = 
  | 'overview'    // 概览
  | 'era'         // 时代设定
  | 'geography'   // 地理设定
  | 'society'     // 社会体系
  | 'power'       // 力量体系
  | 'factions'    // 势力组织
  | 'locations'   // 重要地点
  | 'artifacts'   // 重要物品
  | 'creatures'   // 生物种族
  | 'visual'      // 视觉指南
  | 'language';   // 语言术语

// 分类配置
export interface CategoryConfig {
  id: WorldbuildingCategory;
  name: string;
  icon: string;
  description: string;
}

// 势力类型
export type FactionType = 
  | 'sect'        // 门派
  | 'clan'        // 家族
  | 'guild'       // 公会
  | 'gang'        // 帮派
  | 'family'      // 世家
  | 'government'  // 政府
  | 'organization'; // 组织

// 地点类型
export type LocationType = 
  | 'city'        // 城市
  | 'village'     // 村庄
  | 'sect'        // 门派
  | 'mountain'    // 山脉
  | 'river'       // 河流
  | 'forest'      // 森林
  | 'landmark'    // 地标
  | 'building'    // 建筑
  | 'dimension';  // 异空间

// 物品类型
export type ArtifactType = 
  | 'weapon'      // 武器
  | 'armor'       // 防具
  | 'treasure'    // 宝物
  | 'tool'        // 工具
  | 'elixir'      // 丹药
  | 'material'    // 材料
  | 'book'        // 典籍
  | 'currency';   // 货币

// 生物类型
export type CreatureType = 
  | 'beast'       // 野兽
  | 'monster'     // 妖兽
  | 'spirit'      // 灵体
  | 'demon'       // 魔族
  | 'divine'      // 神族
  | 'plant'       // 植物
  | 'undead';     // 亡灵

// 力量体系类型
export type PowerSystemType = 
  | 'cultivation' // 修炼
  | 'magic'       // 魔法
  | 'technology'  // 科技
  | 'martial'     // 武术
  | 'none';       // 无

// 时代类型
export type EraPeriodType = 
  | 'ancient'     // 古代
  | 'medieval'    // 中古
  | 'modern'      // 现代
  | 'future'      // 未来
  | 'fantasy';    // 奇幻

// 习俗类型
export type PracticeType = 
  | 'festival'    // 节日
  | 'ritual'      // 仪式
  | 'taboo'       // 禁忌
  | 'custom';     // 习俗

