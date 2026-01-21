/**
 * JSONL 动态渲染器
 * 
 * 根据 JSONL 流中的组件类型动态渲染对应的 React 组件
 * 兼容 json-render 的组件结构
 */

import React from 'react';
import type { RenderItem, JsonlComponentType } from '../../types/jsonl';

// ============================================================================
// 组件实现
// ============================================================================

/** 状态消息（暗色主题） */
const StatusMessage: React.FC<{
  type: 'info' | 'success' | 'warning' | 'error';
  message: string;
  code?: string;
}> = ({ type, message, code }) => {
  const styles: Record<string, string> = {
    info: 'bg-blue-500/10 text-blue-400 border-blue-500/30',
    success: 'bg-green-500/10 text-green-400 border-green-500/30',
    warning: 'bg-yellow-500/10 text-yellow-400 border-yellow-500/30',
    error: 'bg-red-500/10 text-red-400 border-red-500/30',
  };
  
  const icons: Record<string, string> = {
    info: 'ℹ️',
    success: '✅',
    warning: '⚠️',
    error: '❌',
  };

  return (
    <div className={`px-4 py-2 rounded-lg border ${styles[type]} mb-2`}>
      <span className="mr-2">{icons[type]}</span>
      {message}
      {code && <span className="text-xs ml-2 opacity-60">[{code}]</span>}
    </div>
  );
};

/** 思考过程（暗色主题） */
const ThinkingBlock: React.FC<{ content: string }> = ({ content }) => (
  <div className="text-sm text-gray-500 italic pl-4 border-l-2 border-gray-600 my-1">
    <span className="mr-1 opacity-70">💭</span>
    <span className="opacity-80">{content}</span>
  </div>
);

/** 对话条目（暗色主题，匹配截图样式） */
const DialogueItem: React.FC<{
  index: number;
  character: string;
  text: string;
  instruction?: string;
  characterDesc?: string;
  context?: string;
}> = ({ index, character, text, instruction, characterDesc }) => (
  <div className="p-4 bg-white/[0.02] border border-white/5 rounded-xl mb-2 
                hover:border-white/10 transition-all">
    <div className="flex items-center gap-2 mb-2 flex-wrap">
      <span className="text-sm text-gray-500 font-mono">#{index + 1}</span>
      <span className="font-medium text-pink-400">{character}</span>
      {characterDesc && (
        <span className="text-sm text-gray-500">（{characterDesc}）</span>
      )}
    </div>
    {instruction && (
      <div className="text-sm text-emerald-400 mb-2 font-mono">
        {instruction}
      </div>
    )}
    <p className="text-base text-gray-200 leading-relaxed">{text}</p>
  </div>
);

/** 音色映射（暗色主题） */
const VoiceMapping: React.FC<{
  character: string;
  voiceId: string;
  voiceName?: string;
  reason?: string;
  previewAudio?: string;
}> = ({ character, voiceId, voiceName, reason }) => (
  <div className="p-4 bg-gradient-to-r from-purple-500/10 to-pink-500/10 
                border border-purple-500/20 rounded-xl mb-2">
    <div className="flex items-center justify-between mb-2">
      <span className="font-medium text-purple-400">{character}</span>
      <span className="text-sm bg-purple-500/20 text-purple-300 px-3 py-1 rounded-lg">
        🎤 {voiceName || voiceId}
      </span>
    </div>
    {reason && (
      <p className="text-sm text-gray-400 italic">
        💡 {reason}
      </p>
    )}
  </div>
);

/** 音频播放器（暗色主题） */
const AudioPlayer: React.FC<{
  index: number;
  path: string;
  duration?: number;
  character?: string;
  text?: string;
}> = ({ index, path, duration, character, text }) => (
  <div className="p-3 bg-white/[0.02] border border-white/5 rounded-xl mb-2 
                flex items-center gap-3 hover:border-white/10 transition-all">
    <div className="flex-shrink-0 w-10 h-10 bg-gradient-to-br from-green-500 to-emerald-600 
                  text-white rounded-lg flex items-center justify-center">
      🎵
    </div>
    <div className="flex-1 min-w-0">
      <div className="flex items-center gap-2">
        <span className="text-xs text-gray-500">#{index + 1}</span>
        {character && <span className="font-medium text-pink-400">{character}</span>}
        {duration && (
          <span className="text-xs text-gray-500">
            {duration.toFixed(1)}s
          </span>
        )}
      </div>
      {text && (
        <p className="text-sm text-gray-400 truncate">{text}</p>
      )}
    </div>
    <audio 
      controls 
      src={path}
      className="h-8 opacity-80"
      preload="none"
    />
  </div>
);

/** 进度条（暗色主题） */
const Progress: React.FC<{
  current: number;
  total: number;
  percent: number;
  message?: string;
}> = ({ current, total, percent, message }) => (
  <div className="mb-2">
    <div className="flex items-center justify-between text-sm text-gray-400 mb-1">
      <span>{message || `处理中...`}</span>
      <span>{current}/{total} ({percent}%)</span>
    </div>
    <div className="w-full bg-white/10 rounded-full h-2 overflow-hidden">
      <div 
        className="bg-gradient-to-r from-pink-500 to-purple-500 h-2 rounded-full transition-all duration-300"
        style={{ width: `${percent}%` }}
      />
    </div>
  </div>
);

/** 文本片段（流式输出，暗色主题） */
const TextChunk: React.FC<{ content: string }> = ({ content }) => (
  <span className="text-gray-300">{content}</span>
);

// ============================================================================
// 组件映射
// ============================================================================

const componentMap: Record<JsonlComponentType, React.FC<any>> = {
  StatusMessage,
  ThinkingBlock,
  DialogueItem,
  DialogueList: ({ items }: { items: any[] }) => (
    <div className="space-y-2">
      {items?.map((item, idx) => (
        <DialogueItem key={idx} {...item} />
      ))}
    </div>
  ),
  VoiceMapping,
  AudioPlayer,
  Progress,
  TextChunk,
};

// ============================================================================
// 主渲染器
// ============================================================================

interface JsonlRendererProps {
  /** 单个渲染项 */
  item?: RenderItem;
  /** 渲染项列表 */
  items?: RenderItem[];
  /** 是否显示思考过程 */
  showThinking?: boolean;
  /** 自定义组件覆盖 */
  components?: Partial<Record<JsonlComponentType, React.FC<any>>>;
}

export const JsonlRenderer: React.FC<JsonlRendererProps> = ({
  item,
  items,
  showThinking = true,
  components = {},
}) => {
  const mergedComponents = { ...componentMap, ...components };

  // 渲染单个项
  const renderItem = (renderItem: RenderItem) => {
    const { id, component, props } = renderItem;

    // 可选：隐藏思考过程
    if (!showThinking && component === 'ThinkingBlock') {
      return null;
    }

    const Component = mergedComponents[component];
    if (!Component) {
      console.warn(`未知组件类型: ${component}`);
      return null;
    }

    return <Component key={id} {...props} />;
  };

  // 渲染列表
  if (items) {
    return (
      <div className="space-y-1">
        {items.map(renderItem)}
      </div>
    );
  }

  // 渲染单个
  if (item) {
    return renderItem(item);
  }

  return null;
};

// 导出各组件供单独使用
export {
  StatusMessage,
  ThinkingBlock,
  DialogueItem,
  VoiceMapping,
  AudioPlayer,
  Progress,
  TextChunk,
};

export default JsonlRenderer;
