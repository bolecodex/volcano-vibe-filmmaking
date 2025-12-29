/**
 * AI处理蒙层组件
 * 显示AI处理进度和日志
 * 
 * 支持两种模式：
 * 1. 单任务模式：显示单一进度条和统一日志
 * 2. 并行任务模式：显示多个独立进度条和分组日志
 */
import React, { useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { FileText, Users, Globe, BookOpen, Palette, Mic, Film, Video } from 'lucide-react';
import type { ProcessingState, LogEntry, ParallelTaskWithLogs } from '@/types/workflow';
import ParallelTasksProgress from '../ParallelTasksProgress';

interface ProcessingOverlayProps {
  state: ProcessingState;
  /** 并行任务列表（如果提供，将显示多任务进度视图） */
  parallelTasks?: ParallelTaskWithLogs[];
}

// 任务图标映射
const TASK_ICONS: Record<string, React.ReactNode> = {
  'chapter': <FileText size={16} className="text-violet-400" />,
  'character': <Users size={16} className="text-violet-400" />,
  'worldbuilding': <Globe size={16} className="text-violet-400" />,
  'narrative': <BookOpen size={16} className="text-violet-400" />,
  'screenplay': <Film size={16} className="text-violet-400" />,
  'storyboard': <Video size={16} className="text-cyan-400" />,
  'style': <Palette size={16} className="text-violet-400" />,
  'voice': <Mic size={16} className="text-violet-400" />,
};

export default function ProcessingOverlay({ state, parallelTasks }: ProcessingOverlayProps) {
  const logContainerRef = useRef<HTMLDivElement>(null);

  // 自动滚动到底部
  useEffect(() => {
    if (logContainerRef.current) {
      logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
    }
  }, [state.logs]);

  // 判断是否为并行任务模式（有多个带日志的并行任务）
  const isParallelMode = parallelTasks && parallelTasks.length > 1;

  return (
    <AnimatePresence>
      {state.isProcessing && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-[100] bg-[#1a1a1d]/95 backdrop-blur-sm flex flex-col items-center justify-center"
        >
          {/* 顶部提示 */}
          <div className="absolute top-0 left-0 right-0 h-12 bg-violet-500/10 border-b border-violet-500/20 flex items-center justify-center">
            <div className="flex items-center gap-3">
              <div className="w-2 h-2 bg-violet-400 rounded-full animate-pulse" />
              <span className="text-sm text-violet-400 font-medium">
                AI 全力工作中，请不要关闭当前页面
              </span>
            </div>
          </div>

          {/* 主内容区 */}
          <div className={`w-full px-8 overflow-y-auto max-h-[calc(100vh-8rem)] ${isParallelMode ? 'max-w-3xl' : 'max-w-2xl'}`}>
            {/* 并行任务模式：使用 ParallelTasksProgress 组件 */}
            {isParallelMode ? (
              <ParallelTasksProgress 
                tasks={parallelTasks} 
                overallProgress={state.overallProgress} 
              />
            ) : (
              <>
                {/* 单任务模式：原有逻辑 */}
                {/* 总进度 */}
                <div className="mb-10">
                  <div className="flex items-center justify-between mb-3">
                    <span className="text-sm text-zinc-400">总体进度</span>
                    <span className="text-sm text-white font-medium">
                      {state.overallProgress}%
                    </span>
                  </div>
                  <div className="h-2 bg-[#2a2a2e] rounded-full overflow-hidden">
                    <motion.div
                      className="h-full bg-violet-500 rounded-full relative"
                      initial={{ width: 0 }}
                      animate={{ width: `${state.overallProgress}%` }}
                      transition={{ duration: 0.3 }}
                    >
                      {/* 光效 */}
                      <div className="absolute inset-0 overflow-hidden">
                        <div 
                          className="absolute inset-0"
                          style={{
                            background: 'linear-gradient(90deg, transparent 0%, rgba(255,255,255,0.2) 50%, transparent 100%)',
                            backgroundSize: '200% 100%',
                            animation: 'shimmer 1.5s infinite',
                          }}
                        />
                      </div>
                    </motion.div>
                  </div>
                </div>

                {/* 当前任务 */}
                {state.currentTask && (
                  <div className="bg-[#222225] rounded-2xl border border-white/[0.08] overflow-hidden">
                    {/* 任务标题 */}
                    <div className="px-5 py-4 border-b border-white/[0.08] flex items-center justify-between">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-lg bg-violet-500/10 flex items-center justify-center">
                          {getTaskIcon(state.currentTask.name)}
                        </div>
                        <div>
                          <h3 className="text-sm font-medium text-white">
                            {state.currentTask.name}
                          </h3>
                          <p className="text-[11px] text-zinc-500">
                            {state.currentTask.description}
                          </p>
                        </div>
                      </div>
                      <div className="text-right">
                        <div className="text-sm font-medium text-violet-400">
                          {state.currentTask.progress}%
                        </div>
                        {state.currentTask.estimatedTimeLeft !== undefined && (
                          <div className="text-[10px] text-zinc-500">
                            预计剩余 {formatTime(state.currentTask.estimatedTimeLeft)}
                          </div>
                        )}
                      </div>
                    </div>

                    {/* 任务进度条 */}
                    <div className="px-5 py-3 border-b border-white/[0.08]">
                      <div className="h-1.5 bg-[#2a2a2e] rounded-full overflow-hidden">
                        <motion.div
                          className="h-full bg-violet-500 rounded-full"
                          initial={{ width: 0 }}
                          animate={{ width: `${state.currentTask.progress}%` }}
                          transition={{ duration: 0.3 }}
                        />
                      </div>
                    </div>

                    {/* 工作日志 */}
                    <div
                      ref={logContainerRef}
                      className="px-5 py-4 max-h-48 overflow-y-auto bg-[#1a1a1d]/50 font-mono text-[11px] leading-relaxed"
                    >
                      <div className="space-y-1.5">
                        {state.logs.length === 0 ? (
                          <div className="text-zinc-600">等待日志输出...</div>
                        ) : (
                          state.logs.map((log, index) => (
                            <LogLine key={index} log={log} isLast={index === state.logs.length - 1} />
                          ))
                        )}
                      </div>
                    </div>
                  </div>
                )}
              </>
            )}

            {/* 底部提示 */}
            <div className="mt-6 text-center">
              <p className="text-xs text-zinc-600">处理过程中请保持网络连接稳定</p>
            </div>
          </div>

          {/* CSS for shimmer animation */}
          <style>{`
            @keyframes shimmer {
              0% { background-position: -200% 0; }
              100% { background-position: 200% 0; }
            }
          `}</style>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

// 日志行
function LogLine({ log, isLast }: { log: LogEntry; isLast: boolean }) {
  const time = new Date(log.timestamp).toLocaleTimeString('zh-CN', {
    hour12: false,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });

  return (
    <div 
      className={`
        ${isLast ? 'text-zinc-300' : 'text-zinc-600'}
        ${log.level === 'error' ? 'text-red-400' : ''}
        ${log.level === 'warn' ? 'text-amber-400' : ''}
      `}
    >
      <span className="text-zinc-600">[{time}]</span> {log.message}
    </div>
  );
}

// 获取任务图标
function getTaskIcon(taskName: string): React.ReactNode {
  const name = taskName.toLowerCase();
  if (name.includes('章节')) return TASK_ICONS['chapter'];
  if (name.includes('角色')) return TASK_ICONS['character'];
  if (name.includes('世界观')) return TASK_ICONS['worldbuilding'];
  if (name.includes('叙事')) return TASK_ICONS['narrative'];
  if (name.includes('剧') || name.includes('改编')) return TASK_ICONS['screenplay'];
  if (name.includes('分镜')) return TASK_ICONS['storyboard'];
  if (name.includes('风格')) return TASK_ICONS['style'];
  if (name.includes('配音')) return TASK_ICONS['voice'];
  return TASK_ICONS['chapter'];
}

// 格式化时间
function formatTime(seconds: number): string {
  if (seconds < 60) {
    return `${seconds}s`;
  }
  const minutes = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${minutes}m ${secs}s`;
}

