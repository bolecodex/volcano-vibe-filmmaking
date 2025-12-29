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
  FileText,
  RefreshCw,
  Palette,
  Users,
  Globe,
  BookOpen
} from 'lucide-react';
import { api } from '@/services/api';

// 任务类型配置
const TASK_CONFIG: Record<string, {
  name: string;
  icon: React.ReactNode;
  color: string;
  gradient: string;
}> = {
  'character_extraction': {
    name: '角色提取',
    icon: <Users size={24} />,
    color: 'violet',
    gradient: 'from-violet-500 to-purple-500',
  },
  'worldbuilding_extraction': {
    name: '世界观分析',
    icon: <Globe size={24} />,
    color: 'blue',
    gradient: 'from-blue-500 to-indigo-500',
  },
  'narrative_extraction': {
    name: '叙事结构分析',
    icon: <BookOpen size={24} />,
    color: 'emerald',
    gradient: 'from-emerald-500 to-teal-500',
  },
  'screenplay_generation': {
    name: '剧情改编',
    icon: <Film size={24} />,
    color: 'rose',
    gradient: 'from-rose-500 to-orange-500',
  },
  'storyboard_generation': {
    name: '分镜生成',
    icon: <Video size={24} />,
    color: 'cyan',
    gradient: 'from-cyan-500 to-blue-500',
  },
  'style_anchor': {
    name: '风格提取',
    icon: <Palette size={24} />,
    color: 'fuchsia',
    gradient: 'from-violet-500 to-fuchsia-500',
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
  const [result, setResult] = useState<any>(null);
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
      // 开始5秒倒计时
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
      onComplete: (data) => {
        setStatus('completed');
        setProgress(100);
        setCurrentStep('任务完成');
        setResult(data);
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

  // 查看结果
  const handleViewResult = () => {
    if (projectPath) {
      navigate(`/workspace?path=${encodeURIComponent(projectPath)}`);
    }
  };

  // 格式化时间
  const formatTime = (seconds: number): string => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  // 获取状态样式
  const getStatusStyle = () => {
    switch (status) {
      case 'completed':
        return {
          icon: <CheckCircle2 size={48} className="text-emerald-400" />,
          text: '任务完成',
          bgClass: 'bg-emerald-500/10 border-emerald-500/20',
          textClass: 'text-emerald-400',
        };
      case 'failed':
        return {
          icon: <XCircle size={48} className="text-red-400" />,
          text: '任务失败',
          bgClass: 'bg-red-500/10 border-red-500/20',
          textClass: 'text-red-400',
        };
      case 'running':
        return {
          icon: <Loader2 size={48} className="text-violet-400 animate-spin" />,
          text: '正在执行',
          bgClass: 'bg-violet-500/10 border-violet-500/20',
          textClass: 'text-violet-400',
        };
      default:
        return {
          icon: <Clock size={48} className="text-zinc-400" />,
          text: '等待中',
          bgClass: 'bg-zinc-500/10 border-zinc-500/20',
          textClass: 'text-zinc-400',
        };
    }
  };

  const statusStyle = getStatusStyle();

  return (
    <div className="h-screen flex flex-col bg-[#1a1a1d] overflow-hidden">
      {/* 顶部拖动区域 */}
      <div className="h-10 flex-shrink-0 flex items-center px-4 border-b border-white/[0.08] window-drag-region">
        <div className="w-20 flex-shrink-0" />
        <div className="flex-1 flex items-center justify-center">
          <span className="text-xs text-zinc-500">任务进度</span>
        </div>
        <div className="w-20" />
      </div>

      {/* 主内容区 */}
      <div className="flex-1 overflow-auto">
        <div className="max-w-4xl mx-auto px-6 py-8">
          {/* 返回按钮 */}
          <button
            onClick={handleBack}
            className="flex items-center gap-2 text-sm text-zinc-400 hover:text-white transition-colors mb-6 group"
          >
            <ArrowLeft size={16} className="group-hover:-translate-x-1 transition-transform" />
            返回工作区
          </button>

          {/* 任务头部信息 */}
          <div className="bg-[#222225] rounded-2xl border border-white/[0.08] overflow-hidden mb-6">
            <div className={`px-6 py-5 bg-gradient-to-r ${taskConfig.gradient} bg-opacity-10`}>
              <div className="flex items-center gap-4">
                <div className={`w-14 h-14 rounded-xl bg-gradient-to-br ${taskConfig.gradient} flex items-center justify-center text-white`}>
                  {taskConfig.icon}
                </div>
                <div className="flex-1">
                  <h1 className="text-xl font-semibold text-white mb-1">
                    {taskConfig.name}
                  </h1>
                  <p className="text-sm text-white/60">
                    任务ID: {taskId?.slice(0, 16)}...
                  </p>
                </div>
                <div className={`px-4 py-2 rounded-full border ${statusStyle.bgClass}`}>
                  <span className={`text-sm font-medium ${statusStyle.textClass}`}>
                    {statusStyle.text}
                  </span>
                </div>
              </div>
            </div>

            {/* 进度区域 */}
            <div className="px-6 py-5 border-b border-white/[0.08]">
              <div className="flex items-center justify-between mb-3">
                <span className="text-sm text-zinc-400">{currentStep}</span>
                <span className="text-sm font-medium text-white">{progress}%</span>
              </div>
              <div className="h-2 bg-[#2a2a2e] rounded-full overflow-hidden">
                <motion.div
                  className={`h-full bg-gradient-to-r ${taskConfig.gradient} rounded-full relative`}
                  initial={{ width: 0 }}
                  animate={{ width: `${progress}%` }}
                  transition={{ duration: 0.3 }}
                >
                  {status === 'running' && (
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

            {/* 统计信息 */}
            <div className="px-6 py-4 flex items-center gap-6 text-sm">
              <div className="flex items-center gap-2 text-zinc-400">
                <Clock size={14} />
                <span>已用时间: {formatTime(elapsedTime)}</span>
              </div>
              {result && (
                <>
                  <div className="flex items-center gap-2 text-zinc-400">
                    <FileText size={14} />
                    <span>生成集数: {result.episodes_count || 0}</span>
                  </div>
                  <div className="flex items-center gap-2 text-zinc-400">
                    <Film size={14} />
                    <span>总场景: {result.total_scenes || 0}</span>
                  </div>
                </>
              )}
            </div>
          </div>

          {/* 错误信息 */}
          <AnimatePresence>
            {error && (
              <motion.div
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                className="bg-red-500/10 border border-red-500/20 rounded-xl px-5 py-4 mb-6"
              >
                <div className="flex items-start gap-3">
                  <XCircle size={20} className="text-red-400 flex-shrink-0 mt-0.5" />
                  <div>
                    <h3 className="text-sm font-medium text-red-400 mb-1">任务执行失败</h3>
                    <p className="text-sm text-red-300/80">{error}</p>
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          {/* 完成信息 */}
          <AnimatePresence>
            {status === 'completed' && (
              <motion.div
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                className="bg-emerald-500/10 border border-emerald-500/20 rounded-xl px-5 py-4 mb-6"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <CheckCircle2 size={20} className="text-emerald-400" />
                    <div>
                      <span className="text-sm font-medium text-emerald-400">
                        任务已成功完成！
                      </span>
                      {autoReturnCountdown !== null && (
                        <span className="text-xs text-emerald-400/70 ml-2">
                          {autoReturnCountdown} 秒后自动返回工作区...
                        </span>
                      )}
                    </div>
                  </div>
                  <button
                    onClick={handleViewResult}
                    className={`px-4 py-2 bg-gradient-to-r ${taskConfig.gradient} text-white text-sm font-medium rounded-lg hover:opacity-90 transition-opacity flex items-center gap-2`}
                  >
                    立即返回
                    <ArrowLeft size={14} className="rotate-180" />
                  </button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          {/* 日志区域 */}
          <div className="bg-[#222225] rounded-2xl border border-white/[0.08] overflow-hidden">
            <div className="px-5 py-3 border-b border-white/[0.08] flex items-center justify-between">
              <h2 className="text-sm font-medium text-white">执行日志</h2>
              <span className="text-xs text-zinc-500">{logs.length} 条记录</span>
            </div>
            <div
              ref={logContainerRef}
              className="px-5 py-4 h-80 overflow-y-auto font-mono text-[12px] leading-relaxed bg-[#1a1a1d]/50"
            >
              {logs.length === 0 ? (
                <div className="text-zinc-600 flex items-center gap-2">
                  <Loader2 size={14} className="animate-spin" />
                  等待日志输出...
                </div>
              ) : (
                logs.map((log, index) => (
                  <LogLine 
                    key={index} 
                    log={log} 
                    isLast={index === logs.length - 1} 
                  />
                ))
              )}
            </div>
          </div>

          {/* 底部操作区 */}
          <div className="mt-6 flex items-center justify-between">
            <button
              onClick={handleBack}
              className="px-4 py-2 text-sm text-zinc-400 hover:text-white transition-colors"
            >
              返回工作区
            </button>
            
            <div className="flex items-center gap-3">
              {status === 'failed' && (
                <button
                  onClick={() => window.location.reload()}
                  className="px-4 py-2 bg-zinc-700 text-white text-sm rounded-lg hover:bg-zinc-600 transition-colors flex items-center gap-2"
                >
                  <RefreshCw size={14} />
                  重试
                </button>
              )}
              
              {(status === 'running' || status === 'pending') && (
                <button
                  onClick={handleBack}
                  className="px-4 py-2 bg-blue-500/20 text-blue-400 text-sm rounded-lg 
                           hover:bg-blue-500/30 transition-colors flex items-center gap-2
                           border border-blue-500/30"
                >
                  <ArrowLeft size={14} />
                  后台运行
                </button>
              )}
            </div>
          </div>
        </div>
      </div>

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
        py-0.5
        ${isLast ? 'text-zinc-300' : 'text-zinc-500'}
        ${log.level === 'error' ? 'text-red-400' : ''}
        ${log.level === 'warn' ? 'text-amber-400' : ''}
      `}
    >
      <span className="text-zinc-600">[{time}]</span> {log.message}
    </div>
  );
}

