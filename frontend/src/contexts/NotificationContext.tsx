/**
 * 🔔 通知上下文 (Notification Context)
 * 
 * 提供全局 SSE 消息订阅能力，让组件可以实时接收后端推送的消息。
 * 
 * 使用方式:
 * ```tsx
 * // 在 App.tsx 中包裹
 * <NotificationProvider>
 *   <App />
 * </NotificationProvider>
 * 
 * // 在组件中使用
 * const { subscribe, isConnected } = useNotificationContext();
 * 
 * useEffect(() => {
 *   const unsubscribe = subscribe('character:created', (payload) => {
 *     console.log('角色创建:', payload);
 *     refetchCharacters();
 *   });
 *   return unsubscribe;
 * }, []);
 * ```
 */

import React, { createContext, useContext, useEffect, useRef, useState, useCallback } from 'react';

// ============ 类型定义 ============

/** SSE 消息结构 */
export interface NotificationMessage {
  id: string;
  type: string;
  timestamp: string;
  project_id?: string;
  payload: Record<string, any>;
}

/** 消息处理回调 */
export type NotificationHandler = (payload: Record<string, any>, message: NotificationMessage) => void;

/** 上下文值类型 */
interface NotificationContextValue {
  /** 是否已连接 */
  isConnected: boolean;
  /** 连接错误 */
  error: string | null;
  /** 订阅事件 */
  subscribe: (eventType: string, handler: NotificationHandler) => () => void;
  /** 当前项目 ID */
  projectId: string | null;
  /** 设置项目 ID（重新连接） */
  setProjectId: (projectId: string | null) => void;
}

// ============ 常量 ============

const API_BASE = 'http://127.0.0.1:8765';
const RECONNECT_DELAY = 3000; // 重连延迟（毫秒）
const MAX_RECONNECT_ATTEMPTS = 10;

// ============ Context ============

const NotificationContext = createContext<NotificationContextValue | null>(null);

// ============ Provider ============

interface NotificationProviderProps {
  children: React.ReactNode;
  /** 初始项目 ID（可选） */
  initialProjectId?: string | null;
}

export function NotificationProvider({ children, initialProjectId = null }: NotificationProviderProps) {
  const [isConnected, setIsConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [projectId, setProjectId] = useState<string | null>(initialProjectId);
  
  // 订阅者映射: eventType -> Set<handler>
  const subscribersRef = useRef<Map<string, Set<NotificationHandler>>>(new Map());
  
  // EventSource 引用
  const eventSourceRef = useRef<EventSource | null>(null);
  
  // 重连计数
  const reconnectAttemptsRef = useRef(0);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  
  /**
   * 连接 SSE
   */
  const connect = useCallback(() => {
    // 清理现有连接
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
    
    // 构建 URL
    let url = `${API_BASE}/api/notifications/stream`;
    if (projectId) {
      url += `?project_id=${encodeURIComponent(projectId)}`;
    }
    
    
    const eventSource = new EventSource(url);
    eventSourceRef.current = eventSource;
    
    // 连接成功
    eventSource.onopen = () => {
      setIsConnected(true);
      setError(null);
      reconnectAttemptsRef.current = 0;
    };
    
    // 接收消息（通用处理）
    eventSource.onmessage = (event) => {
      try {
        const message: NotificationMessage = JSON.parse(event.data);
        dispatchMessage(message);
      } catch (e) {
        console.warn('SSE 消息解析失败:', event.data);
      }
    };
    
    // 监听特定事件类型
    // 注意：这个列表需要与 backend/services/message_registry.py 中的事件类型保持同步
    const knownEventTypes = [
      // System
      'connected',
      'ping',
      'error',
      'system:alert',
      // Project
      'project:updated',
      'project:deleted',
      // Character
      'character:created',
      'character:updated',
      'character:deleted',
      // Scene
      'scene:created',
      'scene:updated',
      'scene:deleted',
      // Shot
      'shot:created',
      'shot:updated',
      'shot:deleted',
      // Storyboard
      'storyboard:updated',
      // Asset
      'asset:generated',
      'asset:failed',
      // Analysis
      'analysis:started',
      'analysis:progress',
      'analysis:phase_start',
      'analysis:phase_complete',
      'analysis:completed',
      'analysis:failed',
      // Style
      'style:updated',
      // Public Character
      'public_character:created',
      'public_character:updated',
      'public_character:deleted',
      'public_character:image_generating',
      'public_character:image_completed',
      'public_character:image_failed',
      // Refresh
      'refresh',
      // Export
      'export:progress',
      'export:completed',
      'export:failed',
    ];
    
    knownEventTypes.forEach(eventType => {
      eventSource.addEventListener(eventType, (event: MessageEvent) => {
        try {
          const message: NotificationMessage = JSON.parse(event.data);
          dispatchMessage(message);
        } catch (e) {
          console.warn(`SSE [${eventType}] 消息解析失败:`, event.data);
        }
      });
    });
    
    // 连接错误
    eventSource.onerror = (e) => {
      console.warn('⚠️ SSE 连接错误', e);
      setIsConnected(false);
      
      // 自动重连
      if (reconnectAttemptsRef.current < MAX_RECONNECT_ATTEMPTS) {
        reconnectAttemptsRef.current++;
        const delay = RECONNECT_DELAY * Math.min(reconnectAttemptsRef.current, 5);
        
        reconnectTimeoutRef.current = setTimeout(() => {
          connect();
        }, delay);
      } else {
        setError('SSE 连接失败，已达到最大重试次数');
      }
    };
  }, [projectId]);
  
  /**
   * 分发消息给订阅者
   */
  const dispatchMessage = useCallback((message: NotificationMessage) => {
    const { type, payload } = message;
    
    // 忽略 ping 消息的日志
    if (type !== 'ping') {
    }
    
    // 通知订阅了该事件类型的处理器
    const handlers = subscribersRef.current.get(type);
    if (handlers) {
      handlers.forEach(handler => {
        try {
          handler(payload, message);
        } catch (e) {
          console.error(`消息处理错误 [${type}]:`, e);
        }
      });
    }
    
    // 通知订阅了 '*' 的处理器（全局监听）
    const globalHandlers = subscribersRef.current.get('*');
    if (globalHandlers) {
      globalHandlers.forEach(handler => {
        try {
          handler(payload, message);
        } catch (e) {
          console.error('全局消息处理错误:', e);
        }
      });
    }
  }, []);
  
  /**
   * 订阅事件
   */
  const subscribe = useCallback((eventType: string, handler: NotificationHandler): (() => void) => {
    if (!subscribersRef.current.has(eventType)) {
      subscribersRef.current.set(eventType, new Set());
    }
    subscribersRef.current.get(eventType)!.add(handler);
    
    // 返回取消订阅函数
    return () => {
      const handlers = subscribersRef.current.get(eventType);
      if (handlers) {
        handlers.delete(handler);
        if (handlers.size === 0) {
          subscribersRef.current.delete(eventType);
        }
      }
    };
  }, []);
  
  /**
   * 设置项目 ID 并重新连接
   */
  const handleSetProjectId = useCallback((newProjectId: string | null) => {
    if (newProjectId !== projectId) {
      setProjectId(newProjectId);
    }
  }, [projectId]);
  
  // 连接 SSE
  useEffect(() => {
    connect();
    
    return () => {
      // 清理
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
        eventSourceRef.current = null;
      }
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
    };
  }, [connect]);
  
  const contextValue: NotificationContextValue = {
    isConnected,
    error,
    subscribe,
    projectId,
    setProjectId: handleSetProjectId,
  };
  
  return (
    <NotificationContext.Provider value={contextValue}>
      {children}
    </NotificationContext.Provider>
  );
}

// ============ Hook ============

/**
 * 获取通知上下文
 */
export function useNotificationContext(): NotificationContextValue {
  const context = useContext(NotificationContext);
  if (!context) {
    throw new Error('useNotificationContext must be used within a NotificationProvider');
  }
  return context;
}

export default NotificationContext;

