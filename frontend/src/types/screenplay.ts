/**
 * 剧情改编相关类型定义
 */

// 剧本元信息
export interface ScreenplayMetaInfo {
  title: string;
  original_work: string;
  genre: string;
  target_episodes: number;
  episode_duration: number;
  total_scenes: number;
  total_estimated_duration: number;
  adaptation_style: string;
  generation_date: string;
}

// 对话信息
export interface ScreenplayDialogueInfo {
  character: string;
  line: string;
  parenthetical: string;
  emotion_tag: string;
}

// 场景信息
export interface ScreenplaySceneInfo {
  scene_number: number;
  global_scene_number: number;
  location: string;
  time: string;
  int_ext: string;
  description: string;
  characters_present: string[];
  action_lines: string[];
  dialogues: ScreenplayDialogueInfo[];
  estimated_duration: number;
  pacing: string;
  importance: string;
}

// 集数基本信息
export interface ScreenplayEpisodeInfo {
  episode_number: number;
  title: string;
  summary: string;
  chapter_coverage: number[];
  scene_count: number;
  dialogue_count: number;
  estimated_duration: number;
  characters: string[];
  locations: string[];
}

// 集数详细信息
export interface ScreenplayEpisodeDetailInfo extends ScreenplayEpisodeInfo {
  scenes: ScreenplaySceneInfo[];
}

// 角色统计
export interface ScreenplayCharacterStatsInfo {
  name: string;
  total_scenes: number;
  total_dialogues: number;
  first_appearance: number;
  episodes_appeared: number[];
}

// 地点统计
export interface ScreenplayLocationStatsInfo {
  name: string;
  scene_count: number;
  episodes_used: number[];
}

// API 响应类型
export interface ScreenplaySummaryResponse {
  success: boolean;
  message: string;
  meta?: ScreenplayMetaInfo;
  episodes_count?: number;
  total_scenes?: number;
  total_dialogues?: number;
  characters_count?: number;
  locations_count?: number;
  strategy?: string;
  has_data: boolean;
}

export interface ScreenplayStatusResponse {
  success: boolean;
  exists: boolean;
  meta?: ScreenplayMetaInfo;
  episodes_count?: number;
  total_scenes?: number;
}

export interface ScreenplayEpisodesListResponse {
  success: boolean;
  message: string;
  total_count: number;
  episodes: ScreenplayEpisodeInfo[];
}

export interface ScreenplayEpisodeDetailResponse {
  success: boolean;
  message: string;
  episode: ScreenplayEpisodeDetailInfo;
}

export interface ScreenplayScenesListResponse {
  success: boolean;
  message: string;
  total_count: number;
  scenes: ScreenplaySceneInfo[];
}

export interface ScreenplayCharactersStatsResponse {
  success: boolean;
  message: string;
  total_count: number;
  characters: ScreenplayCharacterStatsInfo[];
}

export interface ScreenplayLocationsStatsResponse {
  success: boolean;
  message: string;
  total_count: number;
  locations: ScreenplayLocationStatsInfo[];
}

export interface ScreenplayRunResponse {
  success: boolean;
  message: string;
  task_id?: string;
  episodes_count?: number;
  total_scenes?: number;
  output_file?: string;
}

// 剧本生成请求配置
export interface ScreenplayGenerateRequest {
  target_episodes?: number;
  episode_duration?: number;
  adaptation_style?: 'faithful' | 'condensed' | 'expanded' | 'reimagined';
  tone?: string;
  pacing_preference?: 'fast' | 'moderate' | 'slow';
  output_format?: string[];
}

