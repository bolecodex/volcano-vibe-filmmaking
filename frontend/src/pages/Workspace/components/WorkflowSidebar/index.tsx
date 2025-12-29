/**
 * 工作流侧边栏组件
 * 精简的 Tab 风格设计，黑白主色调 + 蓝色渐变次色调
 */
import { useState, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  ArrowLeft, 
  Check, 
  AlertCircle, 
  Play, 
  Loader2,
  ChevronRight,
  RefreshCw,
  FileText,
  Users,
  Globe,
  BookOpen,
  Film,
  Video,
  Palette,
  Mic,
} from 'lucide-react';
import type { WorkflowStep, SubTask, StepStatus } from '@/types/workflow';

// 并发任务状态接口
interface ParallelTaskState {
  taskType: string;
  taskId: string | null;
  name: string;
  description: string;
  progress: number;
  status: 'pending' | 'running' | 'completed' | 'failed';
}

interface WorkflowSidebarProps {
  projectName: string;
  projectPath: string;
  steps: WorkflowStep[];
  onRerun: (stepId: string, subTaskId?: string) => void;
  onSubTaskClick?: (stepId: string, subTaskId: string) => void;
  onStepClick?: (stepId: string) => void;
  onStartStep?: (stepId: string) => void;
  onViewTaskDetail?: (taskId: string, taskType: string) => void;
  disabled?: boolean;
  runningTasks?: ParallelTaskState[];
}

// 步骤图标映射
const STEP_ICONS: Record<string, React.ReactNode> = {
  'chapter-split': <FileText size={14} />,
  'content-analysis': <Users size={14} />,
  'screenplay-adaptation': <Film size={14} />,
  'storyboard-generation': <Video size={14} />,
  'style-extraction': <Palette size={14} />,
  'voice-extraction': <Mic size={14} />,
};

// 子任务图标映射
const SUBTASK_ICONS: Record<string, React.ReactNode> = {
  'characters': <Users size={12} />,
  'worldbuilding': <Globe size={12} />,
  'narrative': <BookOpen size={12} />,
};

export default function WorkflowSidebar({
  projectName,
  projectPath,
  steps,
  onRerun,
  onSubTaskClick,
  onStepClick,
  onStartStep,
  onViewTaskDetail,
  disabled = false,
  runningTasks = [],
}: WorkflowSidebarProps) {
  const navigate = useNavigate();
  const [expandedSteps, setExpandedSteps] = useState<Set<string>>(new Set(['content-analysis']));

  // 切换展开状态
  const toggleExpand = (stepId: string) => {
    setExpandedSteps(prev => {
      const next = new Set(prev);
      if (next.has(stepId)) {
        next.delete(stepId);
      } else {
        next.add(stepId);
      }
      return next;
    });
  };

  // 检查前置步骤是否完成
  const canStartStep = (stepId: string, stepIndex: number): boolean => {
    if (stepIndex === 0) return true;
    const prevStep = steps[stepIndex - 1];
    return prevStep?.status === 'completed';
  };

  // 获取某个任务类型的运行状态
  const getRunningTaskForStep = (stepId: string): ParallelTaskState | undefined => {
    const stepToTaskType: Record<string, string[]> = {
      'chapter-split': ['split-chapters'],
      'content-analysis': ['characters', 'worldbuilding', 'narrative'],
      'screenplay-adaptation': ['screenplay'],
      'storyboard-generation': ['storyboard'],
      'style-extraction': ['style'],
      'voice-extraction': ['voice'],
    };
    const taskTypes = stepToTaskType[stepId] || [];
    return runningTasks.find(t => taskTypes.includes(t.taskType) && t.status === 'running');
  };

  // 计算整体进度
  const overallProgress = useMemo(() => {
    const completedSteps = steps.filter(s => s.status === 'completed').length;
    return Math.round((completedSteps / steps.length) * 100);
  }, [steps]);

  return (
    <aside className="w-52 bg-[#1a1a1d] border-r border-white/[0.06] flex flex-col flex-shrink-0">
      {/* 返回按钮 */}
      <div className="p-3 border-b border-white/[0.06]">
        <button
          onClick={() => navigate('/')}
          className="w-full flex items-center gap-2 px-2 py-2 rounded-lg text-zinc-400 
                   hover:text-white hover:bg-white/[0.03] transition-colors group"
        >
          <ArrowLeft size={14} className="transition-transform group-hover:-translate-x-0.5" />
          <span className="text-xs font-medium">返回项目列表</span>
        </button>
      </div>

      {/* 项目信息 */}
      <div className="p-3 border-b border-white/[0.06]">
        <div className="mb-3">
          <div className="text-xs font-medium text-white mb-1 truncate">{projectName}</div>
          <div className="text-[10px] text-zinc-500 font-mono truncate">
            {projectPath.split('/').slice(-1).join('/')}
          </div>
        </div>
        
        {/* 整体进度 */}
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[10px] text-zinc-500">整体进度</span>
            <span className="text-[10px] text-zinc-400 font-medium">{overallProgress}%</span>
          </div>
          <div className="h-1 bg-[#0a0a0a] rounded-full overflow-hidden">
            <motion.div
              className="h-full bg-gradient-to-r from-blue-500 to-cyan-400 rounded-full"
              initial={{ width: 0 }}
              animate={{ width: `${overallProgress}%` }}
              transition={{ duration: 0.5, ease: 'easeOut' }}
            />
          </div>
        </div>
      </div>

      {/* 流程 Tab 列表 */}
      <div className="flex-1 overflow-y-auto px-2 py-3 custom-scrollbar">
        <div className="text-[10px] text-zinc-500 uppercase tracking-wider mb-3 px-2">
          处理流程
        </div>

        <div className="space-y-1">
          {steps.map((step, index) => (
            <WorkflowTab
              key={step.id}
              step={step}
              stepIndex={index}
              isExpanded={expandedSteps.has(step.id)}
              onToggle={() => toggleExpand(step.id)}
              onRerun={onRerun}
              onSubTaskClick={onSubTaskClick}
              onStepClick={onStepClick}
              onStartStep={onStartStep}
              onViewTaskDetail={onViewTaskDetail}
              canStart={canStartStep(step.id, index)}
              disabled={disabled}
              runningTask={getRunningTaskForStep(step.id)}
              runningSubTasks={runningTasks.filter(t => 
                ['characters', 'worldbuilding', 'narrative'].includes(t.taskType) &&
                step.id === 'content-analysis'
              )}
            />
          ))}
        </div>
      </div>
    </aside>
  );
}

// 工作流 Tab 组件
function WorkflowTab({
  step,
  stepIndex,
  isExpanded,
  onToggle,
  onRerun,
  onSubTaskClick,
  onStepClick,
  onStartStep,
  onViewTaskDetail,
  canStart,
  disabled,
  runningTask,
  runningSubTasks = [],
}: {
  step: WorkflowStep;
  stepIndex: number;
  isExpanded: boolean;
  onToggle: () => void;
  onRerun: (stepId: string, subTaskId?: string) => void;
  onSubTaskClick?: (stepId: string, subTaskId: string) => void;
  onStepClick?: (stepId: string) => void;
  onStartStep?: (stepId: string) => void;
  onViewTaskDetail?: (taskId: string, taskType: string) => void;
  canStart: boolean;
  disabled: boolean;
  runningTask?: ParallelTaskState;
  runningSubTasks?: ParallelTaskState[];
}) {
  const isPending = step.status === 'pending' && !runningTask;
  const isRunning = step.status === 'in_progress' || !!runningTask || runningSubTasks.some(t => t.status === 'running');
  const isCompleted = step.status === 'completed' && !runningTask && !runningSubTasks.some(t => t.status === 'running');
  const isError = step.status === 'error';
  
  const hasSubTasks = step.subTasks && step.subTasks.length > 0;
  const canClickStep = isCompleted && !hasSubTasks && onStepClick;
  const canStartThisStep = isPending && canStart && !disabled && onStartStep && !runningTask;
  const showStartButton = canStartThisStep && 
    (step.id === 'screenplay-adaptation' || step.id === 'storyboard-generation' || step.id === 'style-extraction');

  // 计算子任务进度
  const subTaskProgress = useMemo(() => {
    if (!step.subTasks || step.subTasks.length === 0) return 0;
    const completed = step.subTasks.filter(t => t.status === 'completed').length;
    const running = runningSubTasks.filter(t => t.status === 'running').length;
    if (running > 0) {
      const runningProgress = runningSubTasks.reduce((sum, t) => sum + t.progress, 0) / runningSubTasks.length;
      return Math.round(((completed + runningProgress / 100) / step.subTasks.length) * 100);
    }
    return Math.round((completed / step.subTasks.length) * 100);
  }, [step.subTasks, runningSubTasks]);

  return (
    <div className="rounded-lg overflow-hidden">
      {/* Tab 头部 */}
      <div
        onClick={hasSubTasks ? onToggle : (canClickStep ? () => onStepClick?.(step.id) : undefined)}
        className={`
          px-3 py-2 flex items-center gap-2.5 transition-colors rounded-lg
          ${isRunning ? 'bg-white/[0.03]' : ''}
          ${isCompleted ? 'bg-white/[0.02]' : ''}
          ${hasSubTasks || canClickStep ? 'cursor-pointer hover:bg-white/[0.03]' : ''}
        `}
      >
        {/* 状态指示器 */}
        <div className="flex-shrink-0">
          {isCompleted && (
            <div className="w-5 h-5 rounded flex items-center justify-center bg-white/[0.05]">
              <Check size={12} className="text-white" strokeWidth={2.5} />
            </div>
          )}
          {isRunning && (
            <div className="w-5 h-5 rounded flex items-center justify-center bg-gradient-to-br from-blue-500/20 to-cyan-400/20">
              <Loader2 size={12} className="text-blue-400 animate-spin" />
            </div>
          )}
          {isPending && (
            <div className="w-5 h-5 rounded flex items-center justify-center bg-white/[0.03] border border-white/[0.06]">
              {STEP_ICONS[step.id] && (
                <div className="text-zinc-500">
                  {STEP_ICONS[step.id]}
                </div>
              )}
            </div>
          )}
          {isError && (
            <div className="w-5 h-5 rounded flex items-center justify-center bg-white/[0.05]">
              <AlertCircle size={12} className="text-red-400" />
            </div>
          )}
        </div>

        {/* 内容 */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className={`
              text-xs font-medium truncate
              ${isCompleted ? 'text-white' : ''}
              ${isRunning ? 'text-white' : ''}
              ${isPending ? 'text-zinc-400' : ''}
              ${isError ? 'text-red-400' : ''}
            `}>
              {step.name}
            </span>
            {isRunning && (
              <span className="text-[9px] px-1.5 py-0.5 bg-gradient-to-r from-blue-500/20 to-cyan-400/20 
                             text-blue-400 rounded font-medium">
                {runningTask?.progress ?? (hasSubTasks ? subTaskProgress : undefined) ?? 0}%
              </span>
            )}
          </div>
          
          {/* 子信息 */}
          {step.result?.stats && isCompleted && (
            <div className="text-[10px] text-zinc-500 mt-0.5">{step.result.stats}</div>
          )}
          {runningTask && (
            <div className="text-[10px] text-blue-400/70 mt-0.5 truncate">
              {runningTask.description}
            </div>
          )}
        </div>

        {/* 右侧操作区 */}
        <div className="flex items-center gap-1 flex-shrink-0">
          {/* 重新执行按钮 */}
          {step.canRerun && isCompleted && !disabled && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onRerun(step.id);
              }}
              className="p-1 rounded text-zinc-500 hover:text-blue-400 
                       hover:bg-blue-500/10 transition-all"
              title="重新执行"
            >
              <RefreshCw size={11} />
            </button>
          )}
          
          {/* 展开箭头 */}
          {hasSubTasks && (
            <motion.div
              animate={{ rotate: isExpanded ? 90 : 0 }}
              transition={{ duration: 0.2 }}
              className="text-zinc-500"
            >
              <ChevronRight size={12} />
            </motion.div>
          )}
        </div>
      </div>

      {/* 运行中进度条 */}
      {isRunning && !hasSubTasks && runningTask && (
        <div className="px-3 pb-2 space-y-1.5">
          <div className="h-0.5 bg-[#0a0a0a] rounded-full overflow-hidden">
            <motion.div
              className="h-full bg-gradient-to-r from-blue-500 to-cyan-400 rounded-full"
              initial={{ width: 0 }}
              animate={{ width: `${runningTask.progress}%` }}
              transition={{ duration: 0.3 }}
            />
          </div>
          {/* 查看详情按钮 */}
          {runningTask.taskId && onViewTaskDetail && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onViewTaskDetail(runningTask.taskId!, runningTask.taskType);
              }}
              className="w-full px-2 py-1 text-[10px] text-blue-400 hover:text-blue-300 
                       hover:bg-blue-500/10 rounded transition-colors text-center"
            >
              查看详情 →
            </button>
          )}
        </div>
      )}

      {/* 展开的子任务列表 */}
      <AnimatePresence>
        {hasSubTasks && isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2, ease: 'easeInOut' }}
            className="overflow-hidden"
          >
            <div className="px-3 pb-2 space-y-1">
              {step.subTasks?.map((subTask) => {
                const runningSubTask = runningSubTasks.find(t => t.taskType === subTask.id);
                return (
                  <SubTaskTab
                    key={subTask.id}
                    subTask={subTask}
                    stepId={step.id}
                    runningTask={runningSubTask}
                    onRerun={() => onRerun(step.id, subTask.id)}
                    onClick={() => onSubTaskClick?.(step.id, subTask.id)}
                    onViewDetail={runningSubTask?.taskId ? () => onViewTaskDetail?.(runningSubTask.taskId!, runningSubTask.taskType) : undefined}
                    disabled={disabled}
                  />
                );
              })}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 启动按钮 */}
      {showStartButton && (
        <div className="px-3 pb-2">
          <button
            onClick={(e) => {
              e.stopPropagation();
              onStartStep?.(step.id);
            }}
            className="w-full px-3 py-1.5 bg-gradient-to-r from-blue-500/20 to-cyan-400/20 
                     hover:from-blue-500/30 hover:to-cyan-400/30
                     text-blue-400 text-[10px] font-medium rounded-lg 
                     flex items-center justify-center gap-1.5
                     transition-all border border-blue-500/20 hover:border-blue-500/30"
          >
            <Play size={10} fill="currentColor" />
            开始{step.name}
          </button>
        </div>
      )}
    </div>
  );
}

// 子任务 Tab
function SubTaskTab({
  subTask,
  stepId,
  runningTask,
  onRerun,
  onClick,
  onViewDetail,
  disabled,
}: {
  subTask: SubTask;
  stepId: string;
  runningTask?: ParallelTaskState;
  onRerun: () => void;
  onClick: () => void;
  onViewDetail?: () => void;
  disabled: boolean;
}) {
  const isCompleted = subTask.status === 'completed' && !runningTask;
  const isRunning = subTask.status === 'in_progress' || (runningTask?.status === 'running');
  const isPending = subTask.status === 'pending' && !runningTask;
  const isError = subTask.status === 'error';
  
  const canClick = isCompleted && !runningTask;
  const progress = runningTask?.progress ?? subTask.progress;

  return (
    <div
      onClick={canClick ? onClick : undefined}
      className={`
        px-2.5 py-1.5 rounded-lg transition-all
        ${isCompleted ? 'bg-white/[0.02] hover:bg-white/[0.04] cursor-pointer' : ''}
        ${isRunning ? 'bg-gradient-to-r from-blue-500/10 to-cyan-400/10' : ''}
        ${isPending ? 'opacity-50' : ''}
        ${isError ? 'bg-red-500/10' : ''}
      `}
    >
      <div className="flex items-center gap-2">
        {/* 状态图标 */}
        <div className="flex-shrink-0">
          {isCompleted && (
            <div className="w-4 h-4 rounded flex items-center justify-center bg-white/[0.05]">
              <Check size={10} className="text-white" strokeWidth={2.5} />
            </div>
          )}
          {isRunning && (
            <div className="w-4 h-4 rounded flex items-center justify-center bg-gradient-to-br from-blue-500/20 to-cyan-400/20">
              <Loader2 size={10} className="text-blue-400 animate-spin" />
            </div>
          )}
          {isPending && (
            <div className="w-4 h-4 rounded flex items-center justify-center bg-white/[0.03]">
              {SUBTASK_ICONS[subTask.id] && (
                <div className="text-zinc-500">
                  {SUBTASK_ICONS[subTask.id]}
                </div>
              )}
            </div>
          )}
          {isError && (
            <div className="w-4 h-4 rounded flex items-center justify-center bg-white/[0.05]">
              <AlertCircle size={10} className="text-red-400" />
            </div>
          )}
        </div>

        {/* 内容 */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-1.5">
            <span className={`
              text-[11px] font-medium truncate
              ${isCompleted ? 'text-white' : ''}
              ${isRunning ? 'text-white' : ''}
              ${isPending ? 'text-zinc-500' : ''}
              ${isError ? 'text-red-400' : ''}
            `}>
              {subTask.name}
            </span>
            {isRunning && progress !== undefined && (
              <span className="text-[9px] px-1 py-0.5 bg-gradient-to-r from-blue-500/20 to-cyan-400/20 
                             text-blue-400 rounded font-medium flex-shrink-0">
                {progress}%
              </span>
            )}
          </div>
          
          {/* 进度条 */}
          {isRunning && progress !== undefined && (
            <div className="mt-1.5 space-y-1">
              <div className="h-0.5 bg-[#0a0a0a] rounded-full overflow-hidden">
                <motion.div
                  className="h-full bg-gradient-to-r from-blue-500 to-cyan-400 rounded-full"
                  initial={{ width: 0 }}
                  animate={{ width: `${progress}%` }}
                  transition={{ duration: 0.3 }}
                />
              </div>
              {/* 查看详情按钮 */}
              {onViewDetail && (
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    onViewDetail();
                  }}
                  className="text-[9px] text-blue-400 hover:text-blue-300 transition-colors"
                >
                  查看详情 →
                </button>
              )}
            </div>
          )}
        </div>

        {/* 重新执行按钮 */}
        {subTask.canRerun && (isCompleted || isError) && !disabled && !runningTask && (
          <button
            onClick={(e) => {
              e.stopPropagation();
              onRerun();
            }}
            className="p-0.5 rounded text-zinc-500 hover:text-blue-400 
                     hover:bg-blue-500/10 transition-all flex-shrink-0"
          >
            <RefreshCw size={9} />
          </button>
        )}
      </div>
    </div>
  );
}
