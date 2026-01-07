/**
 * 🔔 通知订阅 Hook
 * 
 * 便捷的事件订阅 Hook，简化组件中的消息监听。
 * 支持类型安全的事件订阅。
 * 
 * 使用方式:
 * ```tsx
 * import { SSE_EVENTS } from '@/constants/sseEvents';
 * 
 * // 使用类型常量订阅（推荐）
 * useNotification(SSE_EVENTS.CHARACTER.CREATED, (payload) => {
 *   console.log('新角色:', payload);
 *   refetchCharacters();
 * });
 * 
 * // 订阅多个事件
 * useNotification(
 *   [SSE_EVENTS.CHARACTER.CREATED, SSE_EVENTS.CHARACTER.UPDATED],
 *   (payload, message) => {
 *     console.log(`角色变更 [${message.type}]:`, payload);
 *     refetchCharacters();
 *   }
 * );
 * 
 * // 订阅所有事件
 * useNotification('*', (payload, message) => {
 *   console.log('收到消息:', message.type);
 * });
 * ```
 */

import { useEffect, useRef, useCallback } from 'react';
import { useNotificationContext, NotificationHandler, NotificationMessage } from '../contexts/NotificationContext';
import { SSE_EVENTS, SSEEventType, SSEEventPayloadMap } from '../constants/sseEvents';

// 重新导出常量，方便使用
export { SSE_EVENTS } from '../constants/sseEvents';
export type { SSEEventType, SSEEventPayloadMap } from '../constants/sseEvents';

/**
 * 订阅通知事件
 * 
 * @param eventType - 事件类型或事件类型数组，'*' 表示订阅所有事件
 * @param handler - 消息处理函数
 * @param deps - 依赖数组，用于控制 handler 的更新
 */
export function useNotification(
  eventType: string | string[],
  handler: NotificationHandler,
  deps: React.DependencyList = []
): void {
  const { subscribe } = useNotificationContext();
  
  // 使用 ref 存储最新的 handler，避免频繁重新订阅
  const handlerRef = useRef(handler);
  
  // 更新 ref
  useEffect(() => {
    handlerRef.current = handler;
  }, [handler, ...deps]);
  
  // 订阅事件
  useEffect(() => {
    const eventTypes = Array.isArray(eventType) ? eventType : [eventType];
    
    // 创建稳定的包装函数
    const stableHandler: NotificationHandler = (payload, message) => {
      handlerRef.current(payload, message);
    };
    
    // 订阅所有事件类型
    const unsubscribes = eventTypes.map(type => subscribe(type, stableHandler));
    
    // 清理：取消所有订阅
    return () => {
      unsubscribes.forEach(unsubscribe => unsubscribe());
    };
  }, [subscribe, ...(Array.isArray(eventType) ? eventType : [eventType])]);
}

/**
 * 获取通知连接状态
 */
export function useNotificationStatus() {
  const { isConnected, error, projectId, setProjectId } = useNotificationContext();
  
  return {
    isConnected,
    error,
    projectId,
    setProjectId,
  };
}

/**
 * 数据刷新事件类型
 */
export type RefreshScope = 
  | 'project'
  | 'characters'
  | 'scenes'
  | 'shots'
  | 'storyboard'
  | 'assets'
  | 'style'
  | 'all';

/**
 * 订阅数据刷新通知
 * 
 * 便捷 Hook，自动处理常见的数据刷新场景。
 * 
 * @param scope - 刷新范围
 * @param onRefresh - 刷新回调
 * @param deps - 依赖数组
 * 
 * 使用方式:
 * ```tsx
 * // 在角色列表页面
 * useRefreshNotification('characters', () => {
 *   refetchCharacters();
 * });
 * 
 * // 在项目工作台
 * useRefreshNotification('all', () => {
 *   refetchAll();
 * });
 * ```
 */
export function useRefreshNotification(
  scope: RefreshScope | RefreshScope[],
  onRefresh: () => void,
  deps: React.DependencyList = []
): void {
  const scopes = Array.isArray(scope) ? scope : [scope];
  
  // 根据 scope 确定要监听的事件类型（使用常量）
  const eventTypes = scopes.flatMap(s => {
    switch (s) {
      case 'project':
        return [SSE_EVENTS.PROJECT.UPDATED];
      case 'characters':
        return [
          SSE_EVENTS.CHARACTER.CREATED,
          SSE_EVENTS.CHARACTER.UPDATED,
          SSE_EVENTS.CHARACTER.DELETED,
        ];
      case 'scenes':
        return [
          SSE_EVENTS.SCENE.CREATED,
          SSE_EVENTS.SCENE.UPDATED,
          SSE_EVENTS.SCENE.DELETED,
        ];
      case 'shots':
        return [
          SSE_EVENTS.SHOT.CREATED,
          SSE_EVENTS.SHOT.UPDATED,
          SSE_EVENTS.SHOT.DELETED,
        ];
      case 'storyboard':
        return [SSE_EVENTS.STORYBOARD.UPDATED];
      case 'assets':
        return [SSE_EVENTS.ASSET.GENERATED];
      case 'style':
        return [SSE_EVENTS.STYLE.UPDATED];
      case 'all':
        return [
          SSE_EVENTS.PROJECT.UPDATED,
          SSE_EVENTS.CHARACTER.CREATED,
          SSE_EVENTS.CHARACTER.UPDATED,
          SSE_EVENTS.CHARACTER.DELETED,
          SSE_EVENTS.SCENE.CREATED,
          SSE_EVENTS.SCENE.UPDATED,
          SSE_EVENTS.SCENE.DELETED,
          SSE_EVENTS.SHOT.CREATED,
          SSE_EVENTS.SHOT.UPDATED,
          SSE_EVENTS.SHOT.DELETED,
          SSE_EVENTS.STORYBOARD.UPDATED,
          SSE_EVENTS.ASSET.GENERATED,
          SSE_EVENTS.STYLE.UPDATED,
        ];
      default:
        return [];
    }
  });
  
  // 去重
  const uniqueEventTypes = [...new Set(eventTypes)];
  
  // 使用稳定的回调
  const stableOnRefresh = useCallback(onRefresh, deps);
  
  useNotification(uniqueEventTypes, () => {
    stableOnRefresh();
  }, [stableOnRefresh]);
}

export default useNotification;

