/**
 * TTS Agent TypeScript 类型定义
 */

// ============================================================================
// 枚举类型
// ============================================================================

export type SessionStatus =
  | 'created'
  | 'analyzing'
  | 'dialogue_ready'
  | 'matching'
  | 'voice_ready'
  | 'synthesizing'
  | 'completed'
  | 'error';

export type InputType = 'topic' | 'article' | 'dialogue';

// ============================================================================
// 基础数据模型
// ============================================================================

export interface DialogueItem {
  id?: number;
  index: number;
  character: string;
  character_desc?: string;
  text: string;
  instruction?: string;
  context?: string;
  audio_path?: string;
  duration_ms?: number;
}

export interface VoiceMapping {
  id?: number;
  character: string;
  voice_id: string;
  voice_name?: string;
  reason?: string;
  preview_text?: string;
  preview_audio?: string;
}

export interface VoiceInfo {
  voice_id: string;
  name: string;
  gender: string;
  description?: string;
  tags?: string[];
  category?: string;
}

export interface VoiceCategory {
  category: string;
  name: string;
  description?: string;
  count: number;
}

// ============================================================================
// 会话模型
// ============================================================================

export interface TTSSession {
  session_id: string;
  status: SessionStatus;
  project_id?: number;
  user_input?: string;
  input_type?: InputType;
  dialogue_list: DialogueItem[];
  voice_mapping: VoiceMapping[];
  audio_files: string[];
  merged_audio?: string;
  output_dir?: string;
  error?: string;
  created_at: string;
  updated_at: string;
}

export interface SessionSummary {
  session_id: string;
  status: SessionStatus;
  user_input?: string;
  input_type?: InputType;
  dialogue_count: number;
  voice_mapping_count: number;
  has_merged_audio: boolean;
  created_at?: string;
  updated_at?: string;
}

// ============================================================================
// API 请求模型
// ============================================================================

export interface CreateSessionRequest {
  project_id?: number;
}

export interface AnalyzeRequest {
  user_input: string;
}

export interface RefineDialogueRequest {
  instruction: string;
  target_indices?: number[];
}

export interface UpdateDialogueRequest {
  dialogue_list: DialogueItem[];
}

export interface RematchVoiceRequest {
  instruction: string;
  target_characters?: string[];
}

export interface ChangeVoiceRequest {
  voice_id: string;
  voice_name?: string;
}

// ============================================================================
// API 响应模型
// ============================================================================

export interface ApiResponse<T = any> {
  success: boolean;
  data?: T;
  error?: string;
  message?: string;
}

export interface SessionResponse {
  session_id: string;
  status: SessionStatus;
  project_id?: number;
  user_input?: string;
  input_type?: string;
  dialogue_count: number;
  voice_mapping_count: number;
  audio_files_count: number;
  merged_audio?: string;
  error?: string;
  created_at: string;
  updated_at: string;
}

export interface SessionListResponse {
  success: boolean;
  sessions: SessionSummary[];
  total: number;
  page: number;
  page_size: number;
  has_more: boolean;
}

export interface DialogueListResponse {
  success: boolean;
  session_id: string;
  input_type?: string;
  dialogue_list: DialogueItem[];
  error?: string;
}

export interface VoiceMappingResponse {
  success: boolean;
  session_id: string;
  voice_mapping: VoiceMapping[];
  error?: string;
}

export interface SynthesisResultResponse {
  success: boolean;
  session_id: string;
  audio_files: string[];
  merged_audio?: string;
  output_dir?: string;
  error?: string;
}

export interface VoiceListResponse {
  success: boolean;
  voices: VoiceInfo[];
  total: number;
}

export interface VoiceCategoryResponse {
  success: boolean;
  categories: VoiceCategory[];
}

// ============================================================================
// SSE 事件类型
// ============================================================================

export type TTSEventType =
  | 'tts:session:created'
  | 'tts:session:connected'
  | 'tts:session:ended'
  | 'tts:analyze:start'
  | 'tts:analyze:chunk'
  | 'tts:analyze:complete'
  | 'tts:match:start'
  | 'tts:match:character'
  | 'tts:preview:generating'
  | 'tts:preview:ready'
  | 'tts:match:complete'
  | 'tts:synth:start'
  | 'tts:synth:item'
  | 'tts:synth:merge'
  | 'tts:synth:complete'
  | 'tts:status:changed'
  | 'tts:error';

export interface TTSEvent {
  type: TTSEventType;
  data: Record<string, any>;
}

// ============================================================================
// UI 状态类型
// ============================================================================

export type Stage = 1 | 2 | 3;

export interface StageInfo {
  stage: Stage;
  label: string;
  status: 'pending' | 'active' | 'completed';
}

export interface StreamingLog {
  id: string;
  type: 'info' | 'success' | 'error' | 'progress';
  message: string;
  timestamp: Date;
}
