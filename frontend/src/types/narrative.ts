/**
 * 叙事结构相关类型定义
 */

// 幕结构信息
export interface NarrativeActInfo {
  act_number: number;
  act_type: string;
  start_chapter: number;
  end_chapter: number;
  summary: string;
  key_events: string[];
}

// 冲突信息
export interface NarrativeConflictInfo {
  conflict_type: string;
  description: string;
  parties: string[];
  start_chapter?: number;
  end_chapter?: number;
  resolution?: string;
  intensity: number;
}

// 情节节点信息
export interface NarrativePlotPointInfo {
  point_type: string;
  chapter: number;
  description: string;
  impact: string;
  characters_involved: string[];
}

// 故事线信息
export interface NarrativeStorylineInfo {
  name: string;
  storyline_type: string;
  description: string;
  main_characters: string[];
  start_chapter?: number;
  end_chapter?: number;
  key_events: string[];
  is_resolved: boolean;
}

// 人物弧光信息
export interface NarrativeCharacterArcInfo {
  character_name: string;
  arc_type: string;
  start_state: string;
  end_state: string;
  turning_points: string[];
  growth_description: string;
}

// 时间线事件信息
export interface NarrativeTimelineEventInfo {
  event_name: string;
  time_description: string;
  chapter?: number;
  duration?: string;
  is_flashback: boolean;
  related_events: string[];
}

// 章节分析信息
export interface NarrativeChapterAnalysis {
  chapter_id: number;
  title: string;
  tension_level: number;
  emotional_tone: string;
  key_events_count: number;
  characters_count: number;
  cliffhanger: boolean;
}

// 分组分析信息
export interface NarrativeGroupAnalysis {
  group_id: number;
  chapter_range: [number, number];
  local_act_guess: string;
  storyline_segments_count: number;
  key_plot_points_count: number;
  conflicts_count: number;
}

// 叙事摘要
export interface NarrativeSummary {
  total_chapters_analyzed: number;
  acts_count: number;
  conflicts_count: number;
  plot_points_count: number;
  storylines_count: number;
  character_arcs_count: number;
  timeline_events_count: number;
  climax: string;
  resolution: string;
  pov_structure: string;
  analysis_notes: string[];
}

// API 响应类型
export interface NarrativeStatusResponse {
  success: boolean;
  exists: boolean;
  message: string;
  chapter_analyses_count?: number;
  group_analyses_count?: number;
  has_narrative_structure?: boolean;
  total_chapters_analyzed?: number;
  updated_at?: string;
  created_at?: string;
}

export interface NarrativeStructureResponse {
  success: boolean;
  message: string;
  data: {
    chapter_count: number;
    chapters_per_group: number;
    num_groups: number;
    processed_chapters: number;
    processed_groups: number;
    chapter_analyses: any[];
    group_analyses: any[];
    narrative_structure: {
      acts: NarrativeActInfo[];
      conflicts: NarrativeConflictInfo[];
      plot_points: NarrativePlotPointInfo[];
      climax: string;
      resolution: string;
      main_storyline: NarrativeStorylineInfo | null;
      sub_storylines: NarrativeStorylineInfo[];
      character_arcs: NarrativeCharacterArcInfo[];
      timeline: NarrativeTimelineEventInfo[];
      pov_structure: string;
      total_chapters_analyzed: number;
      analysis_notes: string[];
    } | null;
  };
}

export interface NarrativeSummaryResponse {
  success: boolean;
  message: string;
  summary: NarrativeSummary;
}

export interface NarrativeActsListResponse {
  success: boolean;
  message: string;
  total_count: number;
  acts: NarrativeActInfo[];
}

export interface NarrativeStorylinesResponse {
  success: boolean;
  message: string;
  main_storyline: NarrativeStorylineInfo | null;
  sub_storylines: NarrativeStorylineInfo[];
  total_count: number;
}

export interface NarrativePlotPointsListResponse {
  success: boolean;
  message: string;
  total_count: number;
  plot_points: NarrativePlotPointInfo[];
}

export interface NarrativeCharacterArcsListResponse {
  success: boolean;
  message: string;
  total_count: number;
  character_arcs: NarrativeCharacterArcInfo[];
}

export interface NarrativeTimelineResponse {
  success: boolean;
  message: string;
  total_count: number;
  timeline: NarrativeTimelineEventInfo[];
}

export interface NarrativeConflictsListResponse {
  success: boolean;
  message: string;
  total_count: number;
  conflicts: NarrativeConflictInfo[];
}

export interface NarrativeChapterAnalysesResponse {
  success: boolean;
  message: string;
  total: number;
  chapter_analyses: NarrativeChapterAnalysis[];
}

export interface NarrativeGroupAnalysesResponse {
  success: boolean;
  message: string;
  total: number;
  group_analyses: NarrativeGroupAnalysis[];
}

export interface NarrativeRunResponse {
  success: boolean;
  message: string;
  task_id: string;
  task_type: string;
}

