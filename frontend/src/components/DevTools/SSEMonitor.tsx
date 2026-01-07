/**
 * 🔧 SSE 监控面板
 * 
 * 开发者工具，用于监控 SSE 连接状态和消息流。
 * 
 * 功能:
 * - 显示连接状态
 * - 实时消息日志
 * - 事件类型列表
 * - 手动发送测试消息
 * 
 * 使用方式:
 * ```tsx
 * // 在需要调试的页面添加
 * {process.env.NODE_ENV === 'development' && <SSEMonitor />}
 * ```
 */

import React, { useState, useEffect, useRef, useCallback } from 'react';
import { X, Wifi, WifiOff, Send, Trash2, ChevronDown, ChevronUp, Bug } from 'lucide-react';
import { useNotification, useNotificationStatus } from '@/hooks/useNotification';
import { SSE_EVENTS, EVENT_DESCRIPTIONS, getAllEventTypes } from '@/constants/sseEvents';
import { NotificationMessage } from '@/contexts/NotificationContext';

interface LogEntry {
  id: string;
  timestamp: Date;
  type: string;
  payload: Record<string, any>;
  message: NotificationMessage;
}

interface SSEMonitorProps {
  /** 初始是否展开 */
  defaultExpanded?: boolean;
  /** 最大日志条数 */
  maxLogs?: number;
}

export function SSEMonitor({ defaultExpanded = false, maxLogs = 50 }: SSEMonitorProps) {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded);
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [activeTab, setActiveTab] = useState<'logs' | 'events' | 'test'>('logs');
  const [testEventType, setTestEventType] = useState('character:created');
  const [testPayload, setTestPayload] = useState('{"id": 1, "name": "测试角色"}');
  const [isSending, setIsSending] = useState(false);
  const logsEndRef = useRef<HTMLDivElement>(null);
  
  const { isConnected, error } = useNotificationStatus();
  
  // 订阅所有消息
  useNotification('*', useCallback((payload, message) => {
    // 忽略 ping 消息
    if (message.type === 'ping') return;
    
    setLogs(prev => {
      const newLogs = [...prev, {
        id: message.id || `log-${Date.now()}`,
        timestamp: new Date(),
        type: message.type,
        payload,
        message,
      }];
      
      // 限制日志数量
      if (newLogs.length > maxLogs) {
        return newLogs.slice(-maxLogs);
      }
      return newLogs;
    });
  }, [maxLogs]));
  
  // 自动滚动到底部
  useEffect(() => {
    if (logsEndRef.current) {
      logsEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [logs]);
  
  // 清除日志
  const clearLogs = () => setLogs([]);
  
  // 发送测试消息
  const sendTestMessage = async () => {
    try {
      setIsSending(true);
      const payload = JSON.parse(testPayload);
      
      const response = await fetch('http://127.0.0.1:8765/api/notifications/broadcast', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          event_type: testEventType,
          payload,
        }),
      });
      
      if (!response.ok) {
        throw new Error('发送失败');
      }
    } catch (e) {
      console.error('发送测试消息失败:', e);
    } finally {
      setIsSending(false);
    }
  };
  
  // 折叠状态下只显示图标
  if (!isExpanded) {
    return (
      <button
        onClick={() => setIsExpanded(true)}
        className="fixed bottom-14 right-4 z-50 p-2 rounded-full 
                   bg-gray-800/90 hover:bg-gray-700 border border-gray-600
                   text-gray-300 hover:text-white transition-colors shadow-lg"
        title="SSE 监控面板"
      >
        <Bug className="w-5 h-5" />
        {isConnected ? (
          <span className="absolute -top-1 -right-1 w-3 h-3 bg-emerald-500 rounded-full border-2 border-gray-800" />
        ) : (
          <span className="absolute -top-1 -right-1 w-3 h-3 bg-amber-500 rounded-full border-2 border-gray-800 animate-pulse" />
        )}
      </button>
    );
  }
  
  return (
    <div className="fixed bottom-14 right-4 z-50 w-96 max-h-[500px] 
                    bg-gray-900/95 backdrop-blur-sm rounded-lg border border-gray-700 
                    shadow-2xl flex flex-col overflow-hidden">
      {/* 头部 */}
      <div className="flex items-center justify-between px-3 py-2 bg-gray-800/80 border-b border-gray-700">
        <div className="flex items-center gap-2">
          <Bug className="w-4 h-4 text-purple-400" />
          <span className="text-sm font-medium text-gray-200">SSE Monitor</span>
          {isConnected ? (
            <span className="flex items-center gap-1 text-xs text-emerald-400">
              <Wifi className="w-3 h-3" />
              已连接
            </span>
          ) : (
            <span className="flex items-center gap-1 text-xs text-amber-400">
              <WifiOff className="w-3 h-3" />
              {error || '断开'}
            </span>
          )}
        </div>
        <button
          onClick={() => setIsExpanded(false)}
          className="p-1 rounded hover:bg-gray-700 text-gray-400 hover:text-white"
        >
          <X className="w-4 h-4" />
        </button>
      </div>
      
      {/* 标签页 */}
      <div className="flex border-b border-gray-700">
        {(['logs', 'events', 'test'] as const).map(tab => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`flex-1 px-3 py-1.5 text-xs font-medium transition-colors
                       ${activeTab === tab 
                         ? 'text-purple-400 bg-purple-500/10 border-b-2 border-purple-400' 
                         : 'text-gray-400 hover:text-gray-200 hover:bg-gray-800/50'}`}
          >
            {tab === 'logs' && `消息日志 (${logs.length})`}
            {tab === 'events' && '事件类型'}
            {tab === 'test' && '发送测试'}
          </button>
        ))}
      </div>
      
      {/* 内容区 */}
      <div className="flex-1 overflow-auto min-h-[200px] max-h-[350px]">
        {/* 消息日志 */}
        {activeTab === 'logs' && (
          <div className="p-2 space-y-1">
            {logs.length === 0 ? (
              <div className="text-center text-gray-500 text-xs py-8">
                暂无消息，等待接收...
              </div>
            ) : (
              <>
                {logs.map(log => (
                  <LogItem key={log.id} log={log} />
                ))}
                <div ref={logsEndRef} />
              </>
            )}
          </div>
        )}
        
        {/* 事件类型列表 */}
        {activeTab === 'events' && (
          <div className="p-2 space-y-1">
            {Object.entries(SSE_EVENTS).map(([category, events]) => {
              if (typeof events === 'string') {
                // 单独的事件类型（如 REFRESH）
                return (
                  <EventTypeItem
                    key={events}
                    eventType={events}
                    description={EVENT_DESCRIPTIONS[events] || ''}
                  />
                );
              }
              
              return (
                <div key={category} className="mb-2">
                  <div className="text-xs font-medium text-gray-500 px-2 py-1 uppercase">
                    {category}
                  </div>
                  {Object.entries(events).map(([action, eventType]) => (
                    <EventTypeItem
                      key={eventType}
                      eventType={eventType}
                      description={EVENT_DESCRIPTIONS[eventType] || ''}
                    />
                  ))}
                </div>
              );
            })}
          </div>
        )}
        
        {/* 发送测试 */}
        {activeTab === 'test' && (
          <div className="p-3 space-y-3">
            <div>
              <label className="block text-xs text-gray-400 mb-1">事件类型</label>
              <select
                value={testEventType}
                onChange={e => setTestEventType(e.target.value)}
                className="w-full px-2 py-1.5 text-sm bg-gray-800 border border-gray-600 
                           rounded text-gray-200 focus:border-purple-500 focus:outline-none"
              >
                {getAllEventTypes().map(type => (
                  <option key={type} value={type}>{type}</option>
                ))}
              </select>
            </div>
            
            <div>
              <label className="block text-xs text-gray-400 mb-1">Payload (JSON)</label>
              <textarea
                value={testPayload}
                onChange={e => setTestPayload(e.target.value)}
                rows={4}
                className="w-full px-2 py-1.5 text-sm bg-gray-800 border border-gray-600 
                           rounded text-gray-200 font-mono focus:border-purple-500 focus:outline-none
                           resize-none"
                placeholder='{"key": "value"}'
              />
            </div>
            
            <button
              onClick={sendTestMessage}
              disabled={isSending}
              className="w-full flex items-center justify-center gap-2 px-3 py-2 
                         bg-purple-600 hover:bg-purple-500 disabled:bg-gray-600
                         text-white text-sm font-medium rounded transition-colors"
            >
              <Send className="w-4 h-4" />
              {isSending ? '发送中...' : '发送消息'}
            </button>
          </div>
        )}
      </div>
      
      {/* 底部操作栏 */}
      {activeTab === 'logs' && logs.length > 0 && (
        <div className="flex items-center justify-end px-3 py-2 bg-gray-800/50 border-t border-gray-700">
          <button
            onClick={clearLogs}
            className="flex items-center gap-1 px-2 py-1 text-xs text-gray-400 
                       hover:text-white hover:bg-gray-700 rounded transition-colors"
          >
            <Trash2 className="w-3 h-3" />
            清除日志
          </button>
        </div>
      )}
    </div>
  );
}

// 日志条目组件
function LogItem({ log }: { log: LogEntry }) {
  const [isExpanded, setIsExpanded] = useState(false);
  
  const timeStr = log.timestamp.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
  
  // 根据事件类型确定颜色
  const getTypeColor = (type: string) => {
    if (type.includes('created')) return 'text-emerald-400';
    if (type.includes('updated')) return 'text-blue-400';
    if (type.includes('deleted')) return 'text-red-400';
    if (type.includes('failed') || type.includes('error')) return 'text-red-400';
    if (type.includes('completed') || type.includes('generated')) return 'text-emerald-400';
    if (type === 'connected') return 'text-purple-400';
    return 'text-gray-300';
  };
  
  return (
    <div className="bg-gray-800/50 rounded border border-gray-700/50 overflow-hidden">
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-center gap-2 px-2 py-1.5 text-left hover:bg-gray-700/30"
      >
        <span className="text-xs text-gray-500 font-mono">{timeStr}</span>
        <span className={`text-xs font-medium ${getTypeColor(log.type)}`}>
          {log.type}
        </span>
        <span className="flex-1" />
        {isExpanded ? (
          <ChevronUp className="w-3 h-3 text-gray-500" />
        ) : (
          <ChevronDown className="w-3 h-3 text-gray-500" />
        )}
      </button>
      
      {isExpanded && (
        <div className="px-2 py-2 border-t border-gray-700/50 bg-gray-900/50">
          <pre className="text-xs text-gray-300 font-mono overflow-x-auto">
            {JSON.stringify(log.payload, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}

// 事件类型条目组件
function EventTypeItem({ eventType, description }: { eventType: string; description: string }) {
  return (
    <div className="flex items-start gap-2 px-2 py-1.5 rounded hover:bg-gray-800/50">
      <code className="text-xs text-purple-300 font-mono bg-purple-500/10 px-1.5 py-0.5 rounded">
        {eventType}
      </code>
      <span className="text-xs text-gray-400 flex-1">{description}</span>
    </div>
  );
}

export default SSEMonitor;

