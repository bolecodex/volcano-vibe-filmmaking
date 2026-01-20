/**
 * 阶段一：JSONL 流式渲染版本
 * 
 * 使用 @json-render/react 实现流式对话分析和动态渲染
 */

import React, { useState, useCallback } from 'react';
import { motion } from 'framer-motion';
import {
  Sparkles,
  ArrowRight,
  Loader2,
  RotateCcw,
  X,
} from 'lucide-react';
import { useUIStream, Renderer } from '@json-render/react';
import { ttsRegistry } from '../../jsonl';
import { ttsApi } from '../../services/ttsApi';
import type { DialogueItem } from '../../types/tts';

// API 基础地址
const API_BASE = 'http://127.0.0.1:8765/api/tts';

// ============================================================================
// 类型定义
// ============================================================================

interface Stage1JsonlProps {
  sessionId: string | null;
  onSessionCreate?: (sessionId: string) => void;
  onNextStage?: () => void;
}

// ============================================================================
// 输入面板组件
// ============================================================================

interface InputPanelProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  isLoading: boolean;
  disabled?: boolean;
}

const InputPanel: React.FC<InputPanelProps> = ({
  value,
  onChange,
  onSubmit,
  isLoading,
  disabled,
}) => {
  return (
    <div className="bg-white/[0.02] rounded-2xl border border-white/5 p-6">
      {/* 标题 */}
      <div className="flex items-center gap-3 mb-4">
        <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-pink-500 to-purple-500 
                      flex items-center justify-center">
          <Sparkles size={20} className="text-white" />
        </div>
        <div>
          <h2 className="text-lg font-medium text-gray-100">输入内容</h2>
          <p className="text-sm text-gray-500">输入主题、对话或长文，AI 将自动分析并生成对话列表</p>
        </div>
      </div>

      {/* 输入框 */}
      <textarea
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="例如：科幻冒险故事&#10;或者直接粘贴对话内容..."
        disabled={disabled || isLoading}
        rows={6}
        className="w-full px-4 py-3 bg-black/30 border border-white/10 rounded-xl
                 text-base text-gray-200 placeholder:text-gray-600 resize-none
                 focus:outline-none focus:border-pink-500/30 focus:ring-1 focus:ring-pink-500/10
                 disabled:opacity-50 transition-all"
      />

      {/* 提交按钮 */}
      <div className="mt-4 flex justify-end">
        <button
          onClick={onSubmit}
          disabled={!value.trim() || isLoading || disabled}
          className="flex items-center gap-2 px-6 py-2.5 bg-gradient-to-r from-pink-500 to-purple-500
                   text-white font-medium rounded-xl transition-all
                   hover:from-pink-400 hover:to-purple-400 hover:scale-[1.02]
                   disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:scale-100"
        >
          {isLoading ? (
            <>
              <Loader2 size={18} className="animate-spin" />
              分析中...
            </>
          ) : (
            <>
              <Sparkles size={18} />
              开始分析
            </>
          )}
        </button>
      </div>
    </div>
  );
};

// ============================================================================
// 流式渲染面板
// ============================================================================

interface StreamPanelProps {
  tree: any;
  isLoading: boolean;
  onCancel?: () => void;
}

const StreamPanel: React.FC<StreamPanelProps> = ({
  tree,
  isLoading,
  onCancel,
}) => {
  if (!tree && !isLoading) {
    return null;
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className="bg-white/[0.02] rounded-2xl border border-white/5 p-6"
    >
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-500 to-cyan-500 
                        flex items-center justify-center">
            <span className="text-white text-sm">🤖</span>
          </div>
          <div>
            <h3 className="text-sm font-medium text-gray-300">AI 正在分析您的输入</h3>
            <p className="text-xs text-gray-500">识别输入类型并生成对话列表...</p>
          </div>
        </div>
        
        {/* 加载指示器 */}
        {isLoading && (
          <div className="flex items-center gap-2">
            <div className="flex gap-1">
              <div className="w-2 h-2 rounded-full bg-pink-500 animate-bounce" style={{ animationDelay: '0ms' }} />
              <div className="w-2 h-2 rounded-full bg-purple-500 animate-bounce" style={{ animationDelay: '150ms' }} />
              <div className="w-2 h-2 rounded-full bg-blue-500 animate-bounce" style={{ animationDelay: '300ms' }} />
            </div>
            {onCancel && (
              <button
                onClick={onCancel}
                className="ml-4 flex items-center gap-1.5 px-3 py-1.5 text-sm text-gray-400
                         hover:text-red-400 hover:bg-red-500/10 rounded-lg transition-colors"
              >
                <X size={14} />
                取消分析
              </button>
            )}
          </div>
        )}
      </div>

      {/* json-render 流式渲染 */}
      <div className="space-y-2">
        {tree ? (
          <Renderer 
            tree={tree} 
            registry={ttsRegistry}
            loading={isLoading}
          />
        ) : isLoading ? (
          <div className="flex items-center justify-center py-6 text-gray-500">
            <Loader2 size={24} className="animate-spin mr-2" />
            等待响应...
          </div>
        ) : null}
      </div>
    </motion.div>
  );
};

// ============================================================================
// 主组件
// ============================================================================

export const Stage1Jsonl: React.FC<Stage1JsonlProps> = ({
  sessionId: initialSessionId,
  onSessionCreate,
  onNextStage,
}) => {
  const [sessionId, setSessionId] = useState<string | null>(initialSessionId);
  const [userInput, setUserInput] = useState('');
  const [dialogues, setDialogues] = useState<DialogueItem[]>([]);
  const [hasAnalyzed, setHasAnalyzed] = useState(false);
  const [analyzeError, setAnalyzeError] = useState<string | null>(null);

  // 动态 API URL（基于 session ID）
  const [apiUrl, setApiUrl] = useState<string>('');

  // 使用 json-render 的 useUIStream hook
  const { tree, isStreaming, error, send, clear } = useUIStream({
    api: apiUrl,
    onComplete: async () => {
      // 流完成后获取完整数据
      if (sessionId) {
        try {
          const fullData = await ttsApi.getSessionFull(sessionId);
          if (fullData.dialogue_list) {
            setDialogues(fullData.dialogue_list);
          }
        } catch (e) {
          console.error('获取完整数据失败:', e);
        }
      }
      setHasAnalyzed(true);
    },
    onError: (err) => {
      setAnalyzeError(err.message);
    },
  });

  // 创建或获取会话
  const ensureSession = useCallback(async (): Promise<string> => {
    if (sessionId) return sessionId;
    
    const result = await ttsApi.createSession();
    setSessionId(result.session_id);
    onSessionCreate?.(result.session_id);
    return result.session_id;
  }, [sessionId, onSessionCreate]);

  // 开始分析
  const handleAnalyze = useCallback(async () => {
    if (!userInput.trim()) return;
    
    try {
      setAnalyzeError(null);
      setHasAnalyzed(false);
      clear();
      
      const sid = await ensureSession();
      const url = `${API_BASE}/sessions/${sid}/analyze`;
      setApiUrl(url);
      
      // 使用 send 发起流式请求
      await send(userInput, { user_input: userInput });
      
    } catch (e) {
      console.error('分析失败:', e);
      setAnalyzeError((e as Error).message || '分析失败');
    }
  }, [userInput, ensureSession, send, clear]);

  // 重新分析
  const handleReanalyze = useCallback(() => {
    clear();
    setDialogues([]);
    setHasAnalyzed(false);
    setAnalyzeError(null);
  }, [clear]);

  // 更新对话列表
  const handleUpdateDialogues = useCallback(async (updated: DialogueItem[]) => {
    if (!sessionId) return;
    
    setDialogues(updated);
    await ttsApi.updateDialogue(sessionId, { dialogue_list: updated });
  }, [sessionId]);

  // 确认进入下一阶段
  const handleConfirmAndNext = useCallback(async () => {
    if (!sessionId) return;
    
    await ttsApi.confirmDialogue(sessionId);
    onNextStage?.();
  }, [sessionId, onNextStage]);

  // 判断是否可以进入下一阶段
  const canProceed = hasAnalyzed && !isStreaming && dialogues.length > 0;

  // 显示的错误信息
  const displayError = analyzeError || error?.message;

  return (
    <div className="space-y-6">
      {/* 输入面板 */}
      {!hasAnalyzed && !isStreaming && (
        <InputPanel
          value={userInput}
          onChange={setUserInput}
          onSubmit={handleAnalyze}
          isLoading={isStreaming}
        />
      )}

      {/* 流式渲染面板 */}
      <StreamPanel
        tree={tree}
        isLoading={isStreaming}
        onCancel={clear}
      />

      {/* 错误提示 */}
      {displayError && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="p-4 bg-red-500/10 border border-red-500/30 rounded-xl text-red-400"
        >
          <p className="text-sm">❌ {displayError}</p>
        </motion.div>
      )}

      {/* 底部操作栏 */}
      {canProceed && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="flex items-center justify-center gap-4 pt-6"
        >
          <button
            onClick={handleReanalyze}
            className="flex items-center gap-2 px-4 py-2.5 text-gray-400
                     hover:text-white hover:bg-white/5 rounded-xl transition-colors"
          >
            <RotateCcw size={18} />
            重新分析
          </button>
          
          <button
            onClick={handleConfirmAndNext}
            className="flex items-center gap-2 px-8 py-3 bg-gradient-to-r from-pink-500 to-purple-500
                     text-white font-medium rounded-xl transition-all
                     hover:from-pink-400 hover:to-purple-400 hover:scale-[1.02]"
          >
            确认进入音色匹配
            <ArrowRight size={18} />
          </button>
        </motion.div>
      )}

      {/* 摘要信息 */}
      {hasAnalyzed && dialogues.length > 0 && (
        <motion.div
          initial={{ opacity: 0, scale: 0.95 }}
          animate={{ opacity: 1, scale: 1 }}
          className="text-center text-sm text-gray-500"
        >
          ✨ 分析完成，共 {dialogues.length} 条对话
        </motion.div>
      )}
    </div>
  );
};

export default Stage1Jsonl;
