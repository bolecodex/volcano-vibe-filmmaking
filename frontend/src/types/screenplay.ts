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

// 剧本生成请求配置 - 完整版
export interface ScreenplayGenerateRequest {
  // ===== 基础配置 =====
  target_episodes?: number;                    // 目标集数 (1-100, 默认12)
  episode_duration?: number;                   // 单集时长(分钟) (1-120, 默认24)
  season_structure?: 'single' | 'multi' | 'movie';  // 季度结构

  // ===== 改编风格 =====
  adaptation_style?: 'faithful' | 'condensed' | 'expanded' | 'reimagined';
  tone?: 'faithful_to_source' | 'darker' | 'lighter' | 'comedic' | 'dramatic';
  pacing_preference?: 'fast' | 'moderate' | 'slow';

  // ===== 改编重点 =====
  focus_areas?: ('plot' | 'character' | 'action' | 'emotion' | 'worldbuilding')[];
  de_emphasis_areas?: ('plot' | 'character' | 'action' | 'emotion' | 'worldbuilding')[];

  // ===== 角色配置 =====
  main_characters?: string[];                  // 指定主角名单
  focus_characters?: string[];                 // 重点刻画角色
  reduce_characters?: string[];                // 减少戏份角色

  // ===== 特殊要求 =====
  must_include_scenes?: string[];              // 必须保留的场景
  must_exclude_content?: string[];             // 必须删除的内容
  age_rating?: 'kids' | 'teen' | 'mature';     // 年龄分级
  custom_notes?: string;                       // 自定义备注

  // ===== 技术配置 =====
  parallel_processing?: boolean;               // 并行处理
  include_camera_notes?: boolean;              // 包含镜头建议
  include_music_notes?: boolean;               // 包含配乐建议
  output_format?: string[];                    // 输出格式
}

// 配置选项的标签定义
export const ADAPTATION_STYLE_OPTIONS = [
  { value: 'faithful', label: '忠实原著', description: '尽量保留原著内容和风格' },
  { value: 'condensed', label: '精简改编', description: '压缩剧情，保留核心' },
  { value: 'expanded', label: '扩展改编', description: '增加细节和支线' },
  { value: 'reimagined', label: '重新诠释', description: '大胆创新，重新构思' },
] as const;

export const TONE_OPTIONS = [
  { value: 'faithful_to_source', label: '忠于原作', description: '保持原著的情感基调' },
  { value: 'darker', label: '更加黑暗', description: '增加戏剧张力和紧张感' },
  { value: 'lighter', label: '更加轻松', description: '降低沉重感，增添趣味' },
  { value: 'comedic', label: '喜剧风格', description: '强调幽默和轻松元素' },
  { value: 'dramatic', label: '戏剧化', description: '强化情感冲突和高潮' },
] as const;

export const PACING_OPTIONS = [
  { value: 'fast', label: '快节奏', description: '紧凑的剧情推进' },
  { value: 'moderate', label: '中等', description: '平衡的叙事节奏' },
  { value: 'slow', label: '慢节奏', description: '细腻的情感铺垫' },
] as const;

export const FOCUS_AREA_OPTIONS = [
  { value: 'plot', label: '剧情' },
  { value: 'character', label: '角色' },
  { value: 'action', label: '动作' },
  { value: 'emotion', label: '情感' },
  { value: 'worldbuilding', label: '世界观' },
] as const;

export const AGE_RATING_OPTIONS = [
  { value: 'kids', label: '儿童', description: '适合所有年龄' },
  { value: 'teen', label: '青少年', description: '13岁以上' },
  { value: 'mature', label: '成人', description: '17岁以上' },
] as const;

export const SEASON_STRUCTURE_OPTIONS = [
  { value: 'single', label: '单季', description: '一季完结' },
  { value: 'multi', label: '多季', description: '分多季展开' },
  { value: 'movie', label: '电影', description: '电影篇幅' },
] as const;

