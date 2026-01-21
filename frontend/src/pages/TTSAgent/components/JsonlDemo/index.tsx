/**
 * JSONL 流式渲染演示组件
 * 
 * 用于测试和演示 JSONL 流式 API 的消费和渲染
 */

import React, { useState, useCallback } from 'react';
import { useTTSJsonlStream } from '../../hooks/useTTSJsonlStream';
import { JsonlRenderer } from '../JsonlRenderer';
import { ttsApi } from '../../services/ttsApi';

export const JsonlDemo: React.FC = () => {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [userInput, setUserInput] = useState('小明：今天天气真好！\n小红：是呀，我们去公园吧！');
  const [stage, setStage] = useState<1 | 2 | 3>(1);
  const [showThinking, setShowThinking] = useState(true);

  const {
    items,
    isStreaming,
    isDone,
    summary,
    error,
    streamAnalyze,
    streamMatch,
    streamSynthesize,
    abort,
    clear,
  } = useTTSJsonlStream();

  // 创建会话
  const handleCreateSession = useCallback(async () => {
    try {
      const result = await ttsApi.createSession();
      setSessionId(result.session_id);
      clear();
      console.log('会话创建成功:', result.session_id);
    } catch (e) {
      console.error('创建会话失败:', e);
    }
  }, [clear]);

  // 阶段一：分析
  const handleAnalyze = useCallback(async () => {
    if (!sessionId || !userInput.trim()) return;
    setStage(1);
    await streamAnalyze(sessionId, userInput);
  }, [sessionId, userInput, streamAnalyze]);

  // 确认对话
  const handleConfirmDialogue = useCallback(async () => {
    if (!sessionId) return;
    try {
      await ttsApi.confirmDialogue(sessionId);
      console.log('对话已确认');
    } catch (e) {
      console.error('确认失败:', e);
    }
  }, [sessionId]);

  // 阶段二：匹配
  const handleMatch = useCallback(async () => {
    if (!sessionId) return;
    setStage(2);
    clear();
    await streamMatch(sessionId);
  }, [sessionId, streamMatch, clear]);

  // 阶段三：合成
  const handleSynthesize = useCallback(async () => {
    if (!sessionId) return;
    setStage(3);
    clear();
    await streamSynthesize(sessionId);
  }, [sessionId, streamSynthesize, clear]);

  return (
    <div className="max-w-4xl mx-auto p-6">
      <h1 className="text-2xl font-bold mb-6">🎤 JSONL 流式渲染演示</h1>

      {/* 会话管理 */}
      <div className="mb-6 p-4 bg-gray-100 rounded-lg">
        <div className="flex items-center gap-4">
          <button
            onClick={handleCreateSession}
            className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
          >
            创建会话
          </button>
          {sessionId && (
            <span className="text-sm text-gray-600">
              会话 ID: <code className="bg-gray-200 px-2 py-1 rounded">{sessionId}</code>
            </span>
          )}
        </div>
      </div>

      {/* 输入区域 */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">
          输入对话或主题：
        </label>
        <textarea
          value={userInput}
          onChange={(e) => setUserInput(e.target.value)}
          className="w-full h-32 border rounded-lg p-3 focus:ring-2 focus:ring-blue-500"
          placeholder="输入对话文本或主题..."
        />
      </div>

      {/* 操作按钮 */}
      <div className="mb-6 flex flex-wrap gap-3">
        <button
          onClick={handleAnalyze}
          disabled={!sessionId || isStreaming}
          className={`px-4 py-2 rounded ${
            !sessionId || isStreaming
              ? 'bg-gray-300 cursor-not-allowed'
              : 'bg-green-600 text-white hover:bg-green-700'
          }`}
        >
          {isStreaming && stage === 1 ? '分析中...' : '1. 分析对话'}
        </button>

        <button
          onClick={handleConfirmDialogue}
          disabled={!sessionId || isStreaming}
          className={`px-4 py-2 rounded ${
            !sessionId || isStreaming
              ? 'bg-gray-300 cursor-not-allowed'
              : 'bg-yellow-600 text-white hover:bg-yellow-700'
          }`}
        >
          确认对话
        </button>

        <button
          onClick={handleMatch}
          disabled={!sessionId || isStreaming}
          className={`px-4 py-2 rounded ${
            !sessionId || isStreaming
              ? 'bg-gray-300 cursor-not-allowed'
              : 'bg-purple-600 text-white hover:bg-purple-700'
          }`}
        >
          {isStreaming && stage === 2 ? '匹配中...' : '2. 匹配音色'}
        </button>

        <button
          onClick={handleSynthesize}
          disabled={!sessionId || isStreaming}
          className={`px-4 py-2 rounded ${
            !sessionId || isStreaming
              ? 'bg-gray-300 cursor-not-allowed'
              : 'bg-pink-600 text-white hover:bg-pink-700'
          }`}
        >
          {isStreaming && stage === 3 ? '合成中...' : '3. 合成语音'}
        </button>

        {isStreaming && (
          <button
            onClick={abort}
            className="px-4 py-2 bg-red-600 text-white rounded hover:bg-red-700"
          >
            中止
          </button>
        )}

        <button
          onClick={clear}
          className="px-4 py-2 bg-gray-600 text-white rounded hover:bg-gray-700"
        >
          清空
        </button>
      </div>

      {/* 选项 */}
      <div className="mb-4">
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={showThinking}
            onChange={(e) => setShowThinking(e.target.checked)}
          />
          <span className="text-sm text-gray-600">显示思考过程</span>
        </label>
      </div>

      {/* 状态显示 */}
      <div className="mb-4 flex items-center gap-4 text-sm">
        <span className={`px-2 py-1 rounded ${isStreaming ? 'bg-blue-100 text-blue-700' : 'bg-gray-100 text-gray-600'}`}>
          {isStreaming ? '🔄 流式加载中...' : '⏸️ 空闲'}
        </span>
        {isDone && (
          <span className="px-2 py-1 rounded bg-green-100 text-green-700">
            ✅ 已完成
          </span>
        )}
        {error && (
          <span className="px-2 py-1 rounded bg-red-100 text-red-700">
            ❌ {error}
          </span>
        )}
        <span className="text-gray-500">
          渲染项: {items.length}
        </span>
      </div>

      {/* 渲染区域 */}
      <div className="border rounded-lg p-4 bg-gray-50 min-h-[200px]">
        {items.length === 0 && !isStreaming ? (
          <div className="text-gray-400 text-center py-8">
            点击上方按钮开始测试 JSONL 流式渲染
          </div>
        ) : (
          <JsonlRenderer items={items} showThinking={showThinking} />
        )}
      </div>

      {/* 完成摘要 */}
      {isDone && summary && (
        <div className="mt-4 p-4 bg-blue-50 rounded-lg">
          <h3 className="font-medium text-blue-700 mb-2">📊 完成摘要</h3>
          <pre className="text-sm text-gray-700 overflow-auto">
            {JSON.stringify(summary, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
};

export default JsonlDemo;
