/**
 * JSONL 流式渲染类型定义
 * 
 * 兼容 json-render 框架的组件定义
 */

// ============================================================================
// JSONL 组件类型
// ============================================================================

export type JsonlComponentType =
  | 'StatusMessage'
  | 'ThinkingBlock'
  | 'DialogueItem'
  | 'DialogueList'
  | 'VoiceMapping'
  | 'AudioPlayer'
  | 'Progress'
  | 'TextChunk';

// ============================================================================
// 组件 Props 类型
// ============================================================================

export interface StatusMessageProps {
  type: 'info' | 'success' | 'warning' | 'error';
  message: string;
  code?: string;
}

export interface ThinkingBlockProps {
  content: string;
}

export interface DialogueItemProps {
  index: number;
  character: string;
  text: string;
  instruction?: string;
  characterDesc?: string;
  context?: string;
}

export interface DialogueListProps {
  items: DialogueItemProps[];
  inputType?: 'topic' | 'article' | 'dialogue';
}

export interface VoiceMappingProps {
  character: string;
  voiceId: string;
  voiceName?: string;
  reason?: string;
  previewAudio?: string;
}

export interface AudioPlayerProps {
  index: number;
  path: string;
  duration?: number;
  character?: string;
  text?: string;
}

export interface ProgressProps {
  current: number;
  total: number;
  percent: number;
  message?: string;
}

export interface TextChunkProps {
  content: string;
}

// ============================================================================
// JSONL 事件类型
// ============================================================================

export interface JsonlComponentEvent {
  component: JsonlComponentType;
  props: 
    | StatusMessageProps 
    | ThinkingBlockProps 
    | DialogueItemProps 
    | DialogueListProps 
    | VoiceMappingProps 
    | AudioPlayerProps 
    | ProgressProps 
    | TextChunkProps;
}

export interface JsonlDoneEvent {
  done: true;
  summary: Record<string, any>;
}

export type JsonlEvent = JsonlComponentEvent | JsonlDoneEvent;

// ============================================================================
// 渲染项类型（用于 UI 渲染）
// ============================================================================

export interface RenderItem {
  id: string;
  component: JsonlComponentType;
  props: Record<string, any>;
  timestamp: number;
}

// ============================================================================
// 类型守卫
// ============================================================================

export function isComponentEvent(event: JsonlEvent): event is JsonlComponentEvent {
  return 'component' in event && typeof event.component === 'string';
}

export function isDoneEvent(event: JsonlEvent): event is JsonlDoneEvent {
  return 'done' in event && event.done === true;
}

// ============================================================================
// 辅助函数
// ============================================================================

export function parseJsonlLine(line: string): JsonlEvent | null {
  try {
    const trimmed = line.trim();
    if (!trimmed) return null;
    return JSON.parse(trimmed) as JsonlEvent;
  } catch {
    return null;
  }
}
