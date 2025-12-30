/**
 * 任务进度页面
 * 
 * 显示任务执行进度、日志和结果
 */
import { useState, useEffect, useRef, useCallback } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  ArrowLeft, 
  Film, 
  Video, 
  CheckCircle2, 
  XCircle, 
  Loader2,
  Clock,
  RefreshCw,
  Palette,
  Users,
  Globe,
  BookOpen,
  Sparkles,
  Zap
} from 'lucide-react';
import { api } from '@/services/api';

// 任务类型配置
const TASK_CONFIG: Record<string, {
  name: string;
  icon: React.ReactNode;
  accentColor: string;
  bgPattern: string;
}> = {
  'character_extraction': {
    name: '角色提取',
    icon: <Users size={20} />,
    accentColor: '#a78bfa',
    bgPattern: 'radial-gradient(ellipse at 20% 0%, rgba(167, 139, 250, 0.15) 0%, transparent 50%), radial-gradient(ellipse at 80% 100%, rgba(139, 92, 246, 0.1) 0%, transparent 50%)',
  },
  'worldbuilding_extraction': {
    name: '世界观分析',
    icon: <Globe size={20} />,
    accentColor: '#60a5fa',
    bgPattern: 'radial-gradient(ellipse at 0% 50%, rgba(96, 165, 250, 0.15) 0%, transparent 50%), radial-gradient(ellipse at 100% 50%, rgba(59, 130, 246, 0.1) 0%, transparent 50%)',
  },
  'narrative_extraction': {
    name: '叙事结构分析',
    icon: <BookOpen size={20} />,
    accentColor: '#34d399',
    bgPattern: 'radial-gradient(ellipse at 50% 0%, rgba(52, 211, 153, 0.15) 0%, transparent 50%), radial-gradient(ellipse at 50% 100%, rgba(16, 185, 129, 0.1) 0%, transparent 50%)',
  },
  'screenplay_generation': {
    name: '剧情改编',
    icon: <Film size={20} />,
    accentColor: '#fb7185',
    bgPattern: 'radial-gradient(ellipse at 30% 0%, rgba(251, 113, 133, 0.15) 0%, transparent 50%), radial-gradient(ellipse at 70% 100%, rgba(244, 63, 94, 0.1) 0%, transparent 50%)',
  },
  'storyboard_generation': {
    name: '分镜生成',
    icon: <Video size={20} />,
    accentColor: '#22d3ee',
    bgPattern: 'radial-gradient(ellipse at 80% 20%, rgba(34, 211, 238, 0.15) 0%, transparent 50%), radial-gradient(ellipse at 20% 80%, rgba(6, 182, 212, 0.1) 0%, transparent 50%)',
  },
  'style_anchor': {
    name: '风格提取',
    icon: <Palette size={20} />,
    accentColor: '#e879f9',
    bgPattern: 'radial-gradient(ellipse at 10% 30%, rgba(232, 121, 249, 0.15) 0%, transparent 50%), radial-gradient(ellipse at 90% 70%, rgba(217, 70, 239, 0.1) 0%, transparent 50%)',
  },
};

interface LogEntry {
  timestamp: string;
  message: string;
  level: 'info' | 'warn' | 'error';
}

type TaskStatus = 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';

export default function TaskProgressPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  
  const taskId = searchParams.get('taskId');
  const taskType = searchParams.get('taskType') || 'screenplay_generation';
  const projectPath = searchParams.get('path');
  
  const [status, setStatus] = useState<TaskStatus>('pending');
  const [progress, setProgress] = useState(0);
  const [currentStep, setCurrentStep] = useState('正在初始化...');
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [startTime] = useState(() => new Date());
  const [elapsedTime, setElapsedTime] = useState(0);
  const [autoReturnCountdown, setAutoReturnCountdown] = useState<number | null>(null);
  
  const logContainerRef = useRef<HTMLDivElement>(null);
  const eventSourceRef = useRef<EventSource | null>(null);
  
  const taskConfig = TASK_CONFIG[taskType] || TASK_CONFIG['screenplay_generation'];

  // 添加日志
  const addLog = useCallback((message: string, level: LogEntry['level'] = 'info') => {
    setLogs(prev => [
      ...prev,
      {
        timestamp: new Date().toISOString(),
        message,
        level,
      },
    ]);
  }, []);

  // 自动滚动到日志底部
  useEffect(() => {
    if (logContainerRef.current) {
      logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
    }
  }, [logs]);

  // 更新已用时间
  useEffect(() => {
    if (status === 'running' || status === 'pending') {
      const timer = setInterval(() => {
        setElapsedTime(Math.floor((Date.now() - startTime.getTime()) / 1000));
      }, 1000);
      return () => clearInterval(timer);
    }
  }, [status, startTime]);

  // 任务完成后自动返回工作区
  useEffect(() => {
    if (status === 'completed') {
      setAutoReturnCountdown(5);
      const timer = setInterval(() => {
        setAutoReturnCountdown(prev => {
          if (prev === null || prev <= 1) {
            clearInterval(timer);
            handleBack();
            return null;
          }
          return prev - 1;
        });
      }, 1000);
      return () => clearInterval(timer);
    }
  }, [status]);

  // 订阅任务进度
  useEffect(() => {
    if (!taskId) {
      setError('缺少任务ID');
      return;
    }

    addLog(`🚀 开始订阅任务进度: ${taskId}`);
    setStatus('running');

    const eventSource = api.subscribeTaskProgress(taskId, {
      onProgress: (data) => {
        setProgress(data.progress);
        if (data.current_step) {
          setCurrentStep(data.current_step);
          addLog(data.current_step);
        }
      },
      onComplete: () => {
        setStatus('completed');
        setProgress(100);
        setCurrentStep('任务完成');
        addLog('✅ 任务执行完成！', 'info');
      },
      onError: (errorMsg) => {
        setStatus('failed');
        setError(errorMsg);
        addLog(`❌ 任务失败: ${errorMsg}`, 'error');
      },
    });

    eventSourceRef.current = eventSource;

    return () => {
      eventSource.close();
    };
  }, [taskId, addLog]);

  // 返回工作区
  const handleBack = () => {
    if (projectPath) {
      navigate(`/workspace?path=${encodeURIComponent(projectPath)}`);
    } else {
      navigate(-1);
    }
  };

  // 格式化时间
  const formatTime = (seconds: number): string => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  return (
    <div className="h-screen flex flex-col bg-[#0d0d0f] overflow-hidden">
      {/* 顶部拖动区域 */}
      <div className="h-10 flex-shrink-0 flex items-center px-4 border-b border-white/[0.04] window-drag-region">
        <div className="w-20 flex-shrink-0" />
        <div className="flex-1" />
        <div className="w-20" />
      </div>

      {/* 主内容区 */}
      <div className="flex-1 overflow-auto">
        <div className="max-w-3xl mx-auto px-6 py-8">
          {/* 返回按钮 */}
          <button
            onClick={handleBack}
            className="flex items-center gap-2 text-xs text-zinc-500 hover:text-white transition-colors mb-8 group"
          >
            <ArrowLeft size={14} className="group-hover:-translate-x-1 transition-transform" />
            <span>返回工作区</span>
          </button>

          {/* 任务信息卡片 - 高级设计 */}
          <div 
            className="relative rounded-2xl overflow-hidden mb-8"
            style={{ background: taskConfig.bgPattern }}
          >
            {/* 玻璃态背景 */}
            <div className="absolute inset-0 bg-[#18181b]/80 backdrop-blur-xl" />
            
            {/* 边框光效 */}
            <div 
              className="absolute inset-0 rounded-2xl"
              style={{
                border: '1px solid transparent',
                background: `linear-gradient(135deg, ${taskConfig.accentColor}20, transparent 50%, ${taskConfig.accentColor}10) border-box`,
                WebkitMask: 'linear-gradient(#fff 0 0) padding-box, linear-gradient(#fff 0 0)',
                WebkitMaskComposite: 'xor',
                maskComposite: 'exclude',
              }}
            />

            <div className="relative p-6">
              {/* 头部 */}
              <div className="flex items-start justify-between mb-8">
                <div className="flex items-center gap-4">
                  {/* 图标 */}
                  <div 
                    className="w-12 h-12 rounded-xl flex items-center justify-center"
                    style={{ 
                      background: `linear-gradient(135deg, ${taskConfig.accentColor}30, ${taskConfig.accentColor}10)`,
                      boxShadow: `0 0 20px ${taskConfig.accentColor}20`,
                    }}
                  >
                    <div style={{ color: taskConfig.accentColor }}>
                      {taskConfig.icon}
                    </div>
                  </div>
                  
                  <div>
                    <h1 className="text-lg font-medium text-white mb-1">
                      {taskConfig.name}
                    </h1>
                    <p className="text-xs text-zinc-500 font-mono">
                      {taskId?.slice(0, 24)}...
                    </p>
                  </div>
                </div>

                {/* 状态指示器 */}
                <div className="flex items-center gap-2">
                  {status === 'running' && (
                    <motion.div
                      animate={{ opacity: [0.5, 1, 0.5] }}
                      transition={{ duration: 2, repeat: Infinity }}
                      className="flex items-center gap-1.5 px-3 py-1.5 rounded-full"
                      style={{ background: `${taskConfig.accentColor}15` }}
                    >
                      <Zap size={12} style={{ color: taskConfig.accentColor }} />
                      <span className="text-xs font-medium" style={{ color: taskConfig.accentColor }}>
                        执行中
                      </span>
                    </motion.div>
                  )}
                  {status === 'completed' && (
                    <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-emerald-500/10">
                      <CheckCircle2 size={12} className="text-emerald-400" />
                      <span className="text-xs font-medium text-emerald-400">已完成</span>
                    </div>
                  )}
                  {status === 'failed' && (
                    <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-red-500/10">
                      <XCircle size={12} className="text-red-400" />
                      <span className="text-xs font-medium text-red-400">失败</span>
                    </div>
                  )}
                </div>
              </div>

              {/* 进度区域 */}
              <div className="mb-6">
                <div className="flex items-center justify-between mb-3">
                  <span className="text-sm text-zinc-400 truncate max-w-[70%]">
                    {currentStep}
                  </span>
                  <div className="flex items-center gap-3">
                    <span className="text-xs text-zinc-500 flex items-center gap-1">
                      <Clock size={12} />
                      {formatTime(elapsedTime)}
                    </span>
                    <span 
                      className="text-sm font-mono font-medium"
                      style={{ color: taskConfig.accentColor }}
                    >
                      {progress}%
                    </span>
                  </div>
                </div>

                {/* 进度条 */}
                <div className="relative h-1.5 bg-white/[0.06] rounded-full overflow-hidden">
                  <motion.div
                    className="absolute inset-y-0 left-0 rounded-full"
                    style={{ backgroundColor: taskConfig.accentColor }}
                    initial={{ width: 0 }}
                    animate={{ width: `${progress}%` }}
                    transition={{ duration: 0.3, ease: 'easeOut' }}
                  />
                  {/* 光效 */}
                  {status === 'running' && (
                    <motion.div
                      className="absolute inset-y-0 w-20 rounded-full"
                      style={{
                        background: `linear-gradient(90deg, transparent, ${taskConfig.accentColor}40, transparent)`,
                      }}
                      animate={{ x: ['-100%', '400%'] }}
                      transition={{ duration: 1.5, repeat: Infinity, ease: 'easeInOut' }}
                    />
                  )}
                </div>
              </div>

              {/* 完成信息 */}
              <AnimatePresence>
                {status === 'completed' && autoReturnCountdown !== null && (
                  <motion.div
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex items-center justify-center gap-2 py-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20"
                  >
                    <Sparkles size={14} className="text-emerald-400" />
                    <span className="text-sm text-emerald-400">
                      任务完成！{autoReturnCountdown} 秒后返回工作区
                    </span>
                  </motion.div>
                )}
              </AnimatePresence>

              {/* 错误信息 */}
              <AnimatePresence>
                {error && (
                  <motion.div
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="flex items-start gap-3 py-3 px-4 rounded-xl bg-red-500/10 border border-red-500/20"
                  >
                    <XCircle size={16} className="text-red-400 flex-shrink-0 mt-0.5" />
                    <div className="flex-1">
                      <p className="text-sm text-red-400">{error}</p>
                    </div>
                    <button
                      onClick={() => window.location.reload()}
                      className="flex items-center gap-1 text-xs text-red-400 hover:text-red-300 transition-colors"
                    >
                      <RefreshCw size={12} />
                      重试
                    </button>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>

          {/* 日志区域 */}
          <div className="rounded-2xl overflow-hidden bg-[#18181b]/50 border border-white/[0.04]">
            <div className="px-5 py-3 border-b border-white/[0.04] flex items-center justify-between">
              <h2 className="text-sm font-medium text-zinc-400">执行日志</h2>
              <span className="text-xs text-zinc-600">{logs.length} 条</span>
            </div>
            <div
              ref={logContainerRef}
              className="px-5 py-4 h-72 overflow-y-auto font-mono text-[11px] leading-relaxed custom-scrollbar"
            >
              {logs.length === 0 ? (
                <div className="text-zinc-600 flex items-center gap-2">
                  <Loader2 size={12} className="animate-spin" />
                  等待日志输出...
                </div>
              ) : (
                logs.map((log, index) => (
                  <LogLine 
                    key={index} 
                    log={log} 
                    isLast={index === logs.length - 1}
                    accentColor={taskConfig.accentColor}
                  />
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

// 日志行组件
function LogLine({ log, isLast, accentColor }: { log: LogEntry; isLast: boolean; accentColor: string }) {
  const time = new Date(log.timestamp).toLocaleTimeString('zh-CN', {
    hour12: false,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });

  return (
    <div 
      className={`py-0.5 ${log.level === 'error' ? 'text-red-400' : log.level === 'warn' ? 'text-amber-400' : ''}`}
      style={{ color: isLast && log.level === 'info' ? accentColor : undefined }}
    >
      <span className="text-zinc-600">[{time}]</span>{' '}
      <span className={isLast && log.level === 'info' ? '' : 'text-zinc-500'}>
        {log.message}
      </span>
    </div>
  );
}
