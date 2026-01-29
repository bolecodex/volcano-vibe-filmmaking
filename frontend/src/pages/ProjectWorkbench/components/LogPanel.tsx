/**
 * LogPanel - 日志面板组件
 * 
 * 可折叠的底部日志面板，显示 Agent 执行日志
 */
import React, { useRef, useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Terminal,
  ChevronDown,
  ChevronUp,
  Trash2,
  List,
  AlignLeft,
} from 'lucide-react';

// 日志项类型
interface LogItem {
  id: string;
  message: string;
  level: string;
  timestamp: Date;
}

interface LogPanelProps {
  logs: LogItem[];
  isExpanded: boolean;
  setIsExpanded: (expanded: boolean) => void;
  onClear: () => void;
  isLiveMode: boolean;
}

export default function LogPanel({
  logs,
  isExpanded,
  setIsExpanded,
  onClear,
  isLiveMode,
}: LogPanelProps) {
  const logScrollRef = useRef<HTMLDivElement>(null);
  const [displayMode, setDisplayMode] = useState<'concat' | 'list'>('concat');

  // 拼接后的日志文本
  const concatenatedLogText = logs.map((log) => log.message).join('');

  // 自动滚动到底部
  useEffect(() => {
    if (logScrollRef.current && isExpanded) {
      logScrollRef.current.scrollTop = logScrollRef.current.scrollHeight;
    }
  }, [logs, isExpanded]);

  // 获取日志级别颜色
  const getLevelColor = (level: string) => {
    switch (level) {
      case 'error':
        return 'text-red-400';
      case 'warning':
      case 'warn':
        return 'text-amber-400';
      case 'success':
        return 'text-emerald-400';
      case 'token':
        return 'text-cyan-400/80';
      default:
        return 'text-violet-400/70';
    }
  };

  return (
    <motion.div
      initial={{ height: 0, opacity: 0 }}
      animate={{
        height: isExpanded ? 'auto' : 48,
        opacity: 1,
      }}
      transition={{ duration: 0.25, ease: [0.25, 0.1, 0.25, 1] }}
      className="flex-shrink-0 border-t border-white/[0.06] bg-black/40 backdrop-blur-xl overflow-hidden relative z-10"
    >
      {/* 日志面板头部 */}
      <div
        className="flex items-center justify-between px-5 py-3 cursor-pointer hover:bg-white/[0.02] transition-colors"
        onClick={() => setIsExpanded(!isExpanded)}
      >
        <div className="flex items-center gap-3">
          <div className="p-1.5 rounded-lg bg-emerald-500/10 border border-emerald-500/20">
            <Terminal size={12} className="text-emerald-400" />
          </div>
          <span className="text-xs font-medium text-white/70">
            {isLiveMode ? '实时日志' : '日志记录'}
          </span>
          <span className="text-[10px] text-white/30 px-2 py-0.5 bg-white/[0.03] rounded-md border border-white/[0.04]">
            {logs.length} 条
          </span>
          {!isExpanded && logs.length > 0 && (
            <span className="text-[11px] text-white/30 ml-2 truncate max-w-[400px] font-mono">
              {concatenatedLogText.slice(-80)}...
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          {isExpanded && (
            <>
              {/* 显示模式切换 */}
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setDisplayMode(displayMode === 'concat' ? 'list' : 'concat');
                }}
                className={`p-1.5 rounded-md transition-colors cursor-pointer ${
                  displayMode === 'concat'
                    ? 'text-emerald-400 bg-emerald-500/10'
                    : 'text-white/30 hover:text-white/60 hover:bg-white/[0.03]'
                }`}
                title={displayMode === 'concat' ? '切换到列表模式' : '切换到拼接模式'}
              >
                {displayMode === 'concat' ? <AlignLeft size={12} /> : <List size={12} />}
              </button>

              {/* 清空按钮 */}
              {logs.length > 0 && (
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    onClear();
                  }}
                  className="p-1.5 rounded-md text-white/30 hover:text-white/60 hover:bg-white/[0.03] transition-colors cursor-pointer"
                  title="清空日志"
                >
                  <Trash2 size={12} />
                </button>
              )}
            </>
          )}

          <div className="p-1 text-white/30">
            {isExpanded ? <ChevronDown size={14} /> : <ChevronUp size={14} />}
          </div>
        </div>
      </div>

      {/* 日志内容区 */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            ref={logScrollRef}
            className="h-56 overflow-y-auto px-5 pb-4 font-mono text-xs custom-scrollbar"
          >
            {logs.length === 0 ? (
              <div className="flex items-center justify-center h-full text-white/20">
                <span>{isLiveMode ? '等待日志输出...' : '暂无日志'}</span>
              </div>
            ) : displayMode === 'concat' ? (
              /* 拼接模式 - 所有日志合并展示 */
              <div className="text-white/60 leading-relaxed whitespace-pre-wrap break-all">
                {concatenatedLogText}
                {isLiveMode && (
                  <motion.span
                    animate={{ opacity: [1, 0] }}
                    transition={{ duration: 0.8, repeat: Infinity }}
                    className="inline-block w-2 h-4 bg-emerald-400/80 ml-0.5 align-middle rounded-sm"
                  />
                )}
              </div>
            ) : (
              /* 列表模式 - 每条日志单独展示 */
              <div className="space-y-1">
                {logs.map((log) => (
                  <div
                    key={log.id}
                    className="flex items-start gap-3 py-1 hover:bg-white/[0.02] px-2 -mx-2 rounded-md transition-colors"
                  >
                    <span className="text-white/20 flex-shrink-0 w-14 text-right">
                      {log.timestamp.toLocaleTimeString('zh-CN', {
                        hour: '2-digit',
                        minute: '2-digit',
                        second: '2-digit',
                      })}
                    </span>
                    <span
                      className={`flex-shrink-0 w-10 font-medium ${getLevelColor(log.level)}`}
                    >
                      [{log.level.toUpperCase().slice(0, 4)}]
                    </span>
                    <span className="text-white/60 break-all leading-relaxed">{log.message}</span>
                  </div>
                ))}
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

