/**
 * 并行任务进度组件
 * 
 * 显示多个并行执行的 agent 任务，每个任务有：
 * - 独立的进度条
 * - 独立的日志区域（可折叠）
 * - 实时状态更新
 */
import React, { useRef, useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  Users, 
  Globe, 
  BookOpen, 
  ChevronDown, 
  ChevronUp,
  Loader2,
  CheckCircle2,
  XCircle,
  Clock
} from 'lucide-react';
import type { ParallelTaskWithLogs, LogEntry } from '@/types/workflow';

// 任务图标映射
const TASK_ICONS: Record<string, React.ReactNode> = {
  'characters': <Users size={16} className="text-violet-400" />,
  'worldbuilding': <Globe size={16} className="text-emerald-400" />,
  'narrative': <BookOpen size={16} className="text-amber-400" />,
};

// 任务颜色映射
const TASK_COLORS: Record<string, { bg: string; progress: string; text: string }> = {
  'characters': {
    bg: 'bg-violet-500/10',
    progress: 'bg-violet-500',
    text: 'text-violet-400',
  },
  'worldbuilding': {
    bg: 'bg-emerald-500/10',
    progress: 'bg-emerald-500',
    text: 'text-emerald-400',
  },
  'narrative': {
    bg: 'bg-amber-500/10',
    progress: 'bg-amber-500',
    text: 'text-amber-400',
  },
};

interface ParallelTasksProgressProps {
  tasks: ParallelTaskWithLogs[];
  overallProgress: number;
}

export default function ParallelTasksProgress({ 
  tasks, 
  overallProgress 
}: ParallelTasksProgressProps) {
  // 默认展开所有任务的日志
  const [expandedTasks, setExpandedTasks] = useState<Set<string>>(
    new Set(tasks.map(t => t.taskType))
  );

  // 切换任务日志展开/折叠
  const toggleTask = (taskType: string) => {
    setExpandedTasks(prev => {
      const next = new Set(prev);
      if (next.has(taskType)) {
        next.delete(taskType);
      } else {
        next.add(taskType);
      }
      return next;
    });
  };

  return (
    <div className="space-y-4">
      {/* 总体进度 */}
      <div className="bg-[#222225] rounded-xl border border-white/[0.08] p-4">
        <div className="flex items-center justify-between mb-2">
          <span className="text-sm text-zinc-400">总体进度</span>
          <span className="text-sm font-medium text-white">{overallProgress}%</span>
        </div>
        <div className="h-2 bg-[#2a2a2e] rounded-full overflow-hidden">
          <motion.div
            className="h-full bg-gradient-to-r from-violet-500 via-emerald-500 to-amber-500 rounded-full"
            initial={{ width: 0 }}
            animate={{ width: `${overallProgress}%` }}
            transition={{ duration: 0.3 }}
          />
        </div>
      </div>

      {/* 各任务进度 */}
      {tasks.map((task) => (
        <TaskProgressCard
          key={task.taskType}
          task={task}
          isExpanded={expandedTasks.has(task.taskType)}
          onToggle={() => toggleTask(task.taskType)}
        />
      ))}
    </div>
  );
}

// 单个任务进度卡片
interface TaskProgressCardProps {
  task: ParallelTaskWithLogs;
  isExpanded: boolean;
  onToggle: () => void;
}

function TaskProgressCard({ task, isExpanded, onToggle }: TaskProgressCardProps) {
  const logContainerRef = useRef<HTMLDivElement>(null);
  const colors = TASK_COLORS[task.taskType] || TASK_COLORS['characters'];
  const icon = TASK_ICONS[task.taskType] || <Users size={16} />;

  // 自动滚动到日志底部
  useEffect(() => {
    if (logContainerRef.current && isExpanded) {
      logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
    }
  }, [task.logs, isExpanded]);

  // 获取状态图标
  const getStatusIcon = () => {
    switch (task.status) {
      case 'completed':
        return <CheckCircle2 size={14} className="text-green-400" />;
      case 'failed':
        return <XCircle size={14} className="text-red-400" />;
      case 'running':
        return <Loader2 size={14} className="text-violet-400 animate-spin" />;
      default:
        return <Clock size={14} className="text-zinc-500" />;
    }
  };

  // 获取状态文本
  const getStatusText = () => {
    switch (task.status) {
      case 'completed':
        return '完成';
      case 'failed':
        return '失败';
      case 'running':
        return '运行中';
      default:
        return '等待中';
    }
  };

  return (
    <div 
      className={`
        bg-[#222225] rounded-xl border overflow-hidden transition-all
        ${task.status === 'running' ? 'border-violet-500/30' : 'border-white/[0.08]'}
        ${task.status === 'completed' ? 'border-green-500/20' : ''}
        ${task.status === 'failed' ? 'border-red-500/20' : ''}
      `}
    >
      {/* 任务头部 */}
      <div 
        className="px-4 py-3 flex items-center justify-between cursor-pointer hover:bg-white/[0.02] transition-colors"
        onClick={onToggle}
      >
        <div className="flex items-center gap-3 flex-1 min-w-0">
          <div className={`w-8 h-8 rounded-lg ${colors.bg} flex items-center justify-center`}>
            {icon}
          </div>
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2">
              <h3 className="text-sm font-medium text-white truncate">
                {task.name}
              </h3>
              <div className="flex items-center gap-1">
                {getStatusIcon()}
                <span className={`text-[10px] ${colors.text}`}>
                  {getStatusText()}
                </span>
              </div>
            </div>
            <p className="text-[11px] text-zinc-500 truncate mt-0.5">
              {task.description}
            </p>
          </div>
        </div>
        
        <div className="flex items-center gap-3 flex-shrink-0">
          <span className={`text-sm font-medium ${colors.text}`}>
            {task.progress}%
          </span>
          {isExpanded ? (
            <ChevronUp size={16} className="text-zinc-500" />
          ) : (
            <ChevronDown size={16} className="text-zinc-500" />
          )}
        </div>
      </div>

      {/* 进度条 */}
      <div className="px-4 pb-3">
        <div className="h-1.5 bg-[#1a1a1d] rounded-full overflow-hidden">
          <motion.div
            className={`h-full ${colors.progress} rounded-full relative`}
            initial={{ width: 0 }}
            animate={{ width: `${task.progress}%` }}
            transition={{ duration: 0.3 }}
          >
            {task.status === 'running' && (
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
            )}
          </motion.div>
        </div>
      </div>

      {/* 日志区域（可折叠） */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
          >
            <div className="border-t border-white/[0.05]">
              <div
                ref={logContainerRef}
                className="px-4 py-3 max-h-40 overflow-y-auto bg-[#1a1a1d]/50 font-mono text-[11px] leading-relaxed"
              >
                {task.logs.length === 0 ? (
                  <div className="text-zinc-600 flex items-center gap-2">
                    <Loader2 size={12} className="animate-spin" />
                    等待日志输出...
                  </div>
                ) : (
                  <div className="space-y-1">
                    {task.logs.map((log, index) => (
                      <LogLine 
                        key={index} 
                        log={log} 
                        isLast={index === task.logs.length - 1}
                        taskType={task.taskType}
                      />
                    ))}
                  </div>
                )}
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* CSS for shimmer animation */}
      <style>{`
        @keyframes shimmer {
          0% { background-position: -200% 0; }
          100% { background-position: 200% 0; }
        }
      `}</style>
    </div>
  );
}

// 日志行组件
function LogLine({ 
  log, 
  isLast,
  taskType 
}: { 
  log: LogEntry; 
  isLast: boolean;
  taskType: string;
}) {
  const time = new Date(log.timestamp).toLocaleTimeString('zh-CN', {
    hour12: false,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });

  const colors = TASK_COLORS[taskType] || TASK_COLORS['characters'];

  return (
    <div 
      className={`
        py-0.5
        ${isLast ? 'text-zinc-300' : 'text-zinc-500'}
        ${log.level === 'error' ? 'text-red-400' : ''}
        ${log.level === 'warn' ? 'text-amber-400' : ''}
      `}
    >
      <span className="text-zinc-600">[{time}]</span>{' '}
      {log.message}
    </div>
  );
}

