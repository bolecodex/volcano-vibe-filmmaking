/**
 * TTS SSE 事件订阅 Hook
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import type { TTSEvent, TTSEventType } from '../types/tts';

// 使用与统一 API 服务相同的基础 URL
const API_BASE = 'http://127.0.0.1:8765/api/tts';

export interface UseTTSSSEResult {
  isConnected: boolean;
  error: string | null;
  lastEvent: TTSEvent | null;
  connect: () => void;
  disconnect: () => void;
}

export function useTTSSSE(
  sessionId: string | null,
  onEvent?: (event: TTSEvent) => void,
  autoConnect = true
): UseTTSSSEResult {
  const [isConnected, setIsConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastEvent, setLastEvent] = useState<TTSEvent | null>(null);
  const eventSourceRef = useRef<EventSource | null>(null);
  const onEventRef = useRef(onEvent);

  // 保持 callback 引用最新
  useEffect(() => {
    onEventRef.current = onEvent;
  }, [onEvent]);

  // 处理事件
  const handleEvent = useCallback((eventType: TTSEventType, data: any) => {
    const event: TTSEvent = {
      type: eventType,
      data: typeof data === 'string' ? JSON.parse(data) : data,
    };
    setLastEvent(event);
    onEventRef.current?.(event);
  }, []);

  // 连接 SSE
  const connect = useCallback(() => {
    if (!sessionId) return;
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
    }

    setError(null);
    
    const eventSource = new EventSource(`${API_BASE}/sessions/${sessionId}/stream`);
    eventSourceRef.current = eventSource;

    eventSource.onopen = () => {
      setIsConnected(true);
      setError(null);
    };

    eventSource.onerror = (e) => {
      setIsConnected(false);
      setError('SSE 连接失败');
      eventSource.close();
    };

    // 监听所有 TTS 事件类型
    const eventTypes: TTSEventType[] = [
      'tts:session:created',
      'tts:session:connected',
      'tts:session:ended',
      'tts:analyze:start',
      'tts:analyze:chunk',
      'tts:analyze:complete',
      'tts:match:start',
      'tts:match:character',
      'tts:preview:generating',
      'tts:preview:ready',
      'tts:match:complete',
      'tts:synth:start',
      'tts:synth:item',
      'tts:synth:merge',
      'tts:synth:complete',
      'tts:status:changed',
      'tts:error',
    ];

    eventTypes.forEach((eventType) => {
      eventSource.addEventListener(eventType, (e: MessageEvent) => {
        handleEvent(eventType, e.data);
      });
    });

    // 通用消息处理
    eventSource.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data);
        if (data.event) {
          handleEvent(data.event as TTSEventType, data.data || data);
        }
      } catch {
        // 忽略解析错误
      }
    };
  }, [sessionId, handleEvent]);

  // 断开连接
  const disconnect = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
    setIsConnected(false);
  }, []);

  // 自动连接/断开
  useEffect(() => {
    if (autoConnect && sessionId) {
      connect();
    }
    return () => {
      disconnect();
    };
  }, [sessionId, autoConnect, connect, disconnect]);

  return {
    isConnected,
    error,
    lastEvent,
    connect,
    disconnect,
  };
}

export default useTTSSSE;
