/**
 * 会话列表组件
 */

import { motion } from 'framer-motion';
import {
  Clock,
  Trash2,
  RefreshCw,
  MessageSquare,
  CheckCircle2,
  AlertCircle,
  Loader2,
} from 'lucide-react';
import type { SessionSummary } from '../types/tts';

interface SessionListProps {
  sessions: SessionSummary[];
  currentSessionId?: string;
  isLoading: boolean;
  onSelect: (sessionId: string) => void;
  onDelete: (sessionId: string) => void;
  onRefresh: () => void;
}

export default function SessionList({
  sessions,
  currentSessionId,
  isLoading,
  onSelect,
  onDelete,
  onRefresh,
}: SessionListProps) {
  // 格式化时间
  const formatTime = (timeStr?: string): string => {
    if (!timeStr) return '';
    try {
      const date = new Date(timeStr);
      const now = new Date();
      const diffMs = now.getTime() - date.getTime();
      const diffMins = Math.floor(diffMs / (1000 * 60));
      const diffHours = Math.floor(diffMs / (1000 * 60 * 60));
      const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

      if (diffMins < 1) return '刚刚';
      if (diffMins < 60) return `${diffMins}分钟前`;
      if (diffHours < 24) return `${diffHours}小时前`;
      if (diffDays < 7) return `${diffDays}天前`;

      return date.toLocaleDateString('zh-CN', {
        month: 'short',
        day: 'numeric',
      });
    } catch {
      return '';
    }
  };

  // 获取状态图标和颜色
  const getStatusInfo = (status: string) => {
    switch (status) {
      case 'completed':
        return {
          icon: <CheckCircle2 size={12} />,
          color: 'text-emerald-400',
          bg: 'bg-emerald-500/10',
          label: '已完成',
        };
      case 'error':
        return {
          icon: <AlertCircle size={12} />,
          color: 'text-red-400',
          bg: 'bg-red-500/10',
          label: '错误',
        };
      case 'analyzing':
      case 'matching':
      case 'synthesizing':
        return {
          icon: <Loader2 size={12} className="animate-spin" />,
          color: 'text-blue-400',
          bg: 'bg-blue-500/10',
          label: '进行中',
        };
      default:
        return {
          icon: <MessageSquare size={12} />,
          color: 'text-gray-400',
          bg: 'bg-gray-500/10',
          label: '草稿',
        };
    }
  };

  // 截取输入文本
  const truncateInput = (input?: string, maxLen = 30): string => {
    if (!input) return '新会话';
    return input.length > maxLen ? input.slice(0, maxLen) + '...' : input;
  };

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      {/* 标题栏 */}
      <div className="px-4 py-3 flex items-center justify-between border-b border-white/5">
        <span className="text-xs text-gray-500">
          {sessions.length} 个会话
        </span>
        <button
          onClick={onRefresh}
          disabled={isLoading}
          className="p-1.5 text-gray-500 hover:text-white hover:bg-white/5 rounded-lg transition-colors"
        >
          <RefreshCw size={14} className={isLoading ? 'animate-spin' : ''} />
        </button>
      </div>

      {/* 会话列表 */}
      <div className="flex-1 overflow-auto custom-scrollbar p-2">
        {isLoading && sessions.length === 0 ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 size={20} className="text-gray-500 animate-spin" />
          </div>
        ) : sessions.length === 0 ? (
          <div className="text-center py-8">
            <p className="text-sm text-gray-600">暂无会话</p>
          </div>
        ) : (
          <div className="space-y-1">
            {sessions.map((session) => {
              const statusInfo = getStatusInfo(session.status);
              const isActive = session.session_id === currentSessionId;

              return (
                <motion.div
                  key={session.session_id}
                  whileHover={{ x: 2 }}
                  onClick={() => onSelect(session.session_id)}
                  className={`group p-3 rounded-xl cursor-pointer transition-all ${
                    isActive
                      ? 'bg-pink-500/10 border border-pink-500/30'
                      : 'hover:bg-white/[0.03] border border-transparent'
                  }`}
                >
                  <div className="flex items-start gap-3">
                    {/* 状态图标 */}
                    <div className={`flex-shrink-0 w-8 h-8 rounded-lg ${statusInfo.bg} 
                                   flex items-center justify-center ${statusInfo.color}`}>
                      {statusInfo.icon}
                    </div>

                    {/* 内容 */}
                    <div className="flex-1 min-w-0">
                      <h4 className={`text-sm truncate ${
                        isActive ? 'text-white' : 'text-gray-300'
                      }`}>
                        {truncateInput(session.user_input)}
                      </h4>
                      <div className="flex items-center gap-2 mt-1">
                        <span className={`text-xs ${statusInfo.color}`}>
                          {statusInfo.label}
                        </span>
                        {session.dialogue_count > 0 && (
                          <>
                            <span className="text-gray-700">•</span>
                            <span className="text-xs text-gray-600">
                              {session.dialogue_count} 条
                            </span>
                          </>
                        )}
                      </div>
                      <div className="flex items-center gap-1 mt-1 text-xs text-gray-600">
                        <Clock size={10} />
                        {formatTime(session.updated_at || session.created_at)}
                      </div>
                    </div>

                    {/* 删除按钮 */}
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        onDelete(session.session_id);
                      }}
                      className="flex-shrink-0 p-1.5 text-transparent group-hover:text-red-400/60 
                               hover:!text-red-400 hover:bg-red-500/10 rounded-lg transition-all"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </motion.div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
