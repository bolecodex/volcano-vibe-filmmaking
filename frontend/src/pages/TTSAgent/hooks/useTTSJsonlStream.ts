/**
 * TTS JSONL 流式消费 Hook
 * 
 * 用于消费后端的 JSONL 流式响应，配合 json-render 进行动态渲染
 */

import { useState, useCallback, useRef } from 'react';
import type { 
  RenderItem, 
  JsonlEvent, 
  JsonlComponentEvent,
  JsonlDoneEvent,
  isComponentEvent,
  isDoneEvent,
  parseJsonlLine,
} from '../types/jsonl';

// API 基础地址
const API_BASE = 'http://127.0.0.1:8765/api/tts';

// ============================================================================
// Hook 返回类型
// ============================================================================

export interface UseTTSJsonlStreamResult {
  /** 渲染项列表 */
  items: RenderItem[];
  /** 是否正在流式加载 */
  isStreaming: boolean;
  /** 是否已完成 */
  isDone: boolean;
  /** 完成摘要 */
  summary: Record<string, any> | null;
  /** 错误信息 */
  error: string | null;
  /** 流式分析 */
  streamAnalyze: (sessionId: string, userInput: string) => Promise<void>;
  /** 流式匹配 */
  streamMatch: (sessionId: string) => Promise<void>;
  /** 流式合成 */
  streamSynthesize: (sessionId: string) => Promise<void>;
  /** 中止当前流 */
  abort: () => void;
  /** 清空渲染项 */
  clear: () => void;
}

// ============================================================================
// Hook 实现
// ============================================================================

export function useTTSJsonlStream(): UseTTSJsonlStreamResult {
  const [items, setItems] = useState<RenderItem[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [isDone, setIsDone] = useState(false);
  const [summary, setSummary] = useState<Record<string, any> | null>(null);
  const [error, setError] = useState<string | null>(null);
  
  const abortControllerRef = useRef<AbortController | null>(null);
  const itemIdRef = useRef(0);

  /**
   * 清空状态
   */
  const clear = useCallback(() => {
    setItems([]);
    setIsDone(false);
    setSummary(null);
    setError(null);
    itemIdRef.current = 0;
  }, []);

  /**
   * 中止当前流
   */
  const abort = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setIsStreaming(false);
  }, []);

  /**
   * 通用 JSONL 流消费函数
   */
  const consumeJsonlStream = useCallback(async (
    url: string,
    options: RequestInit = {}
  ) => {
    // 清空之前的状态
    clear();
    setIsStreaming(true);
    setError(null);
    
    // 创建 AbortController
    abortControllerRef.current = new AbortController();
    
    try {
      const response = await fetch(url, {
        ...options,
        signal: abortControllerRef.current.signal,
        headers: {
          'Content-Type': 'application/json',
          ...options.headers,
        },
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const reader = response.body?.getReader();
      if (!reader) {
        throw new Error('无法获取响应流');
      }

      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        
        if (done) {
          break;
        }

        // 解码并追加到缓冲区
        buffer += decoder.decode(value, { stream: true });
        
        // 按行分割处理
        const lines = buffer.split('\n');
        buffer = lines.pop() || ''; // 保留最后一个不完整的行

        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed) continue;

          try {
            const event = JSON.parse(trimmed) as JsonlEvent;

            if ('done' in event && event.done === true) {
              // 完成事件
              setIsDone(true);
              setSummary((event as JsonlDoneEvent).summary);
            } else if ('component' in event) {
              // 组件事件
              const componentEvent = event as JsonlComponentEvent;
              const newItem: RenderItem = {
                id: `item-${itemIdRef.current++}`,
                component: componentEvent.component,
                props: componentEvent.props as Record<string, any>,
                timestamp: Date.now(),
              };
              setItems(prev => [...prev, newItem]);

              // 检查是否是错误消息
              if (
                componentEvent.component === 'StatusMessage' && 
                (componentEvent.props as any).type === 'error'
              ) {
                setError((componentEvent.props as any).message);
              }
            }
          } catch (e) {
            console.warn('JSONL 解析失败:', trimmed, e);
          }
        }
      }

      // 处理剩余的缓冲区
      if (buffer.trim()) {
        try {
          const event = JSON.parse(buffer.trim()) as JsonlEvent;
          if ('done' in event && event.done === true) {
            setIsDone(true);
            setSummary((event as JsonlDoneEvent).summary);
          }
        } catch {
          // 忽略
        }
      }

    } catch (e) {
      if ((e as Error).name === 'AbortError') {
        console.log('流已中止');
      } else {
        const errorMessage = (e as Error).message || '未知错误';
        setError(errorMessage);
        console.error('JSONL 流消费错误:', e);
      }
    } finally {
      setIsStreaming(false);
      abortControllerRef.current = null;
    }
  }, [clear]);

  /**
   * 流式分析
   */
  const streamAnalyze = useCallback(async (sessionId: string, userInput: string) => {
    await consumeJsonlStream(
      `${API_BASE}/sessions/${sessionId}/analyze`,
      {
        method: 'POST',
        body: JSON.stringify({ user_input: userInput }),
      }
    );
  }, [consumeJsonlStream]);

  /**
   * 流式匹配
   */
  const streamMatch = useCallback(async (sessionId: string) => {
    await consumeJsonlStream(
      `${API_BASE}/sessions/${sessionId}/match`,
      {
        method: 'POST',
      }
    );
  }, [consumeJsonlStream]);

  /**
   * 流式合成
   */
  const streamSynthesize = useCallback(async (sessionId: string) => {
    await consumeJsonlStream(
      `${API_BASE}/sessions/${sessionId}/synthesize`,
      {
        method: 'POST',
      }
    );
  }, [consumeJsonlStream]);

  return {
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
  };
}

export default useTTSJsonlStream;
