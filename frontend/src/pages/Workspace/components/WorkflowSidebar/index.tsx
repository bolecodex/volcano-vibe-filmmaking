/**
 * 工作流侧边栏组件
 * 精简的 Tab 风格设计，黑白主色调 + 紫色渐变次色调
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
  ChevronDown,
  RefreshCw,
  FileText,
  Users,
  Globe,
  BookOpen,
  Film,
  Video,
  Palette,
  Mic,
  FolderOpen,
} from 'lucide-react';
import type { WorkflowStep, SubTask } from '@/types/workflow';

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
  'chapter-split': <FileText size={12} />,
  'content-analysis': <Users size={12} />,
  'screenplay-adaptation': <Film size={12} />,
  'storyboard-generation': <Video size={12} />,
  'style-extraction': <Palette size={12} />,
  'voice-extraction': <Mic size={12} />,
};

// 子任务图标映射
const SUBTASK_ICONS: Record<string, React.ReactNode> = {
  'characters': <Users size={10} />,
  'worldbuilding': <Globe size={10} />,
  'narrative': <BookOpen size={10} />,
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
    <aside className="w-52 bg-[#131316] border-r border-white/[0.04] flex flex-col flex-shrink-0">
      {/* 返回按钮 */}
      <div className="p-3 border-b border-white/[0.04]">
        <button
          onClick={() => navigate('/')}
          className="w-full flex items-center gap-2 px-2 py-1.5 rounded-lg text-zinc-500 
                   hover:text-white hover:bg-white/[0.03] transition-colors group"
        >
          <ArrowLeft size={12} className="transition-transform group-hover:-translate-x-0.5" />
          <span className="text-[11px]">返回项目列表</span>
        </button>
      </div>

      {/* 项目信息 */}
      <div className="p-3 border-b border-white/[0.04]">
        <div className="mb-3">
          <div className="text-[11px] font-medium text-white mb-1 truncate">{projectName}</div>
          <div className="flex items-center gap-1">
            <div 
              className="flex-1 text-[9px] text-zinc-600 font-mono truncate"
              title={projectPath}
            >
              {projectPath}
            </div>
            <button
              onClick={async () => {
                // 调用 Electron API 打开文件夹
                try {
                  if ((window as any).electron?.shell?.showItemInFolder) {
                    await (window as any).electron.shell.showItemInFolder(projectPath);
                  }
                } catch (e) {
                  console.error('打开文件夹失败:', e);
                }
              }}
              className="flex-shrink-0 p-1 rounded text-zinc-600 hover:text-violet-400 
                       hover:bg-violet-500/10 transition-all"
              title="打开文件所在位置"
            >
              <FolderOpen size={10} />
            </button>
          </div>
        </div>
        
        {/* 整体进度 - 紫色渐变 */}
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[10px] text-zinc-600">整体进度</span>
            <span className="text-[10px] text-zinc-400 font-medium">{overallProgress}%</span>
          </div>
          <div className="h-1 bg-white/[0.04] rounded-full overflow-hidden">
            <motion.div
              className="h-full rounded-full"
              style={{
                background: 'linear-gradient(90deg, #8b5cf6, #a78bfa, #c4b5fd)',
              }}
              initial={{ width: 0 }}
              animate={{ width: `${overallProgress}%` }}
              transition={{ duration: 0.5, ease: 'easeOut' }}
            />
          </div>
        </div>
      </div>

      {/* 流程 Tab 列表 */}
      <div className="flex-1 overflow-y-auto py-3 custom-scrollbar">
        <div className="text-[9px] text-zinc-600 uppercase tracking-wider mb-2 px-4">
          处理流程
        </div>

        <div className="px-2">
          {steps.map((step, index) => (
            <div key={step.id}>
              <WorkflowTab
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
              {/* Tab 下划线分隔 */}
              {index < steps.length - 1 && (
                <div className="mx-2 my-1 border-b border-white/[0.04]" />
              )}
            </div>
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
          px-2 py-2 flex items-center gap-2 transition-all rounded-lg
          ${isRunning ? 'bg-violet-500/[0.06]' : ''}
          ${hasSubTasks || canClickStep ? 'cursor-pointer hover:bg-white/[0.03]' : ''}
        `}
      >
        {/* 状态指示器 - 紫色渐变勾 */}
        <div className="flex-shrink-0">
          {isCompleted && (
            <div 
              className="w-4 h-4 rounded-[4px] flex items-center justify-center"
              style={{
                background: 'linear-gradient(135deg, #8b5cf6, #a78bfa)',
              }}
            >
              <Check size={10} className="text-white" strokeWidth={3} />
            </div>
          )}
          {isRunning && (
            <div 
              className="w-4 h-4 rounded-[4px] flex items-center justify-center"
              style={{
                background: 'linear-gradient(135deg, rgba(139, 92, 246, 0.2), rgba(167, 139, 250, 0.2))',
              }}
            >
              <Loader2 size={10} className="text-violet-400 animate-spin" />
            </div>
          )}
          {isPending && (
            <div className="w-4 h-4 rounded-[4px] flex items-center justify-center bg-white/[0.04] border border-white/[0.06]">
              <div className="text-zinc-600">
                {STEP_ICONS[step.id]}
              </div>
            </div>
          )}
          {isError && (
            <div className="w-4 h-4 rounded-[4px] flex items-center justify-center bg-red-500/10">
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
              {step.name}
            </span>
            {isRunning && (
              <span 
                className="text-[9px] px-1 py-0.5 rounded text-violet-300 font-medium"
                style={{ background: 'rgba(139, 92, 246, 0.15)' }}
              >
                {runningTask?.progress ?? (hasSubTasks ? subTaskProgress : undefined) ?? 0}%
              </span>
            )}
          </div>
          
          {/* 子信息 */}
          {step.result?.stats && isCompleted && (
            <div className="text-[9px] text-zinc-600 mt-0.5">{step.result.stats}</div>
          )}
          {runningTask && (
            <div className="text-[9px] text-violet-400/60 mt-0.5 truncate">
              {runningTask.description}
            </div>
          )}
        </div>

        {/* 右侧操作区 */}
        <div className="flex items-center gap-0.5 flex-shrink-0">
          {/* 重新执行按钮 */}
          {step.canRerun && isCompleted && !disabled && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onRerun(step.id);
              }}
              className="p-1 rounded text-zinc-600 hover:text-violet-400 
                       hover:bg-violet-500/10 transition-all"
              title="重新执行"
            >
              <RefreshCw size={10} />
            </button>
          )}
          
          {/* 展开箭头 */}
          {hasSubTasks && (
            <motion.div
              animate={{ rotate: isExpanded ? 180 : 0 }}
              transition={{ duration: 0.2 }}
              className="text-zinc-600"
            >
              <ChevronDown size={12} />
            </motion.div>
          )}
        </div>
      </div>

      {/* 运行中进度条 */}
      {isRunning && !hasSubTasks && runningTask && (
        <div className="px-2 pb-2 space-y-1">
          <div className="h-0.5 bg-white/[0.04] rounded-full overflow-hidden ml-6">
            <motion.div
              className="h-full rounded-full"
              style={{
                background: 'linear-gradient(90deg, #8b5cf6, #a78bfa)',
              }}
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
              className="ml-6 text-[9px] text-violet-400/70 hover:text-violet-400 transition-colors"
            >
              查看详情 →
            </button>
          )}
        </div>
      )}

      {/* 展开的子任务列表 - 更明显的层级结构 */}
      <AnimatePresence>
        {hasSubTasks && isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2, ease: 'easeInOut' }}
            className="overflow-hidden"
          >
            {/* 二级结构容器 - 带左侧连接线 */}
            <div className="ml-4 pl-3 pb-2 border-l border-white/[0.06] space-y-0.5">
              {step.subTasks?.map((subTask, index) => {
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
                    isLast={index === (step.subTasks?.length || 0) - 1}
                  />
                );
              })}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 启动按钮 */}
      {showStartButton && (
        <div className="px-2 pb-2">
          <button
            onClick={(e) => {
              e.stopPropagation();
              onStartStep?.(step.id);
            }}
            className="w-full px-2 py-1.5 rounded-lg text-[10px] font-medium
                     flex items-center justify-center gap-1
                     text-violet-300 transition-all"
            style={{
              background: 'linear-gradient(135deg, rgba(139, 92, 246, 0.1), rgba(167, 139, 250, 0.1))',
              border: '1px solid rgba(139, 92, 246, 0.2)',
            }}
          >
            <Play size={9} fill="currentColor" />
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
  isLast,
}: {
  subTask: SubTask;
  stepId: string;
  runningTask?: ParallelTaskState;
  onRerun: () => void;
  onClick: () => void;
  onViewDetail?: () => void;
  disabled: boolean;
  isLast: boolean;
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
        relative px-2 py-1.5 rounded-md transition-all
        ${isCompleted ? 'hover:bg-white/[0.03] cursor-pointer' : ''}
        ${isRunning ? 'bg-violet-500/[0.06]' : ''}
        ${isPending ? 'opacity-40' : ''}
        ${isError ? 'bg-red-500/5' : ''}
      `}
    >
      {/* 连接点 */}
      <div 
        className="absolute -left-3 top-1/2 -translate-y-1/2 w-1.5 h-1.5 rounded-full"
        style={{
          background: isCompleted 
            ? 'linear-gradient(135deg, #8b5cf6, #a78bfa)' 
            : isRunning 
              ? '#8b5cf6' 
              : 'rgba(255,255,255,0.1)',
        }}
      />

      <div className="flex items-center gap-2">
        {/* 状态图标 - 紫色渐变 */}
        <div className="flex-shrink-0">
          {isCompleted && (
            <div 
              className="w-3.5 h-3.5 rounded-[3px] flex items-center justify-center"
              style={{
                background: 'linear-gradient(135deg, #8b5cf6, #a78bfa)',
              }}
            >
              <Check size={8} className="text-white" strokeWidth={3} />
            </div>
          )}
          {isRunning && (
            <div 
              className="w-3.5 h-3.5 rounded-[3px] flex items-center justify-center"
              style={{
                background: 'linear-gradient(135deg, rgba(139, 92, 246, 0.2), rgba(167, 139, 250, 0.2))',
              }}
            >
              <Loader2 size={8} className="text-violet-400 animate-spin" />
            </div>
          )}
          {isPending && (
            <div className="w-3.5 h-3.5 rounded-[3px] flex items-center justify-center bg-white/[0.04]">
              <div className="text-zinc-600">
                {SUBTASK_ICONS[subTask.id]}
              </div>
            </div>
          )}
          {isError && (
            <div className="w-3.5 h-3.5 rounded-[3px] flex items-center justify-center bg-red-500/10">
              <AlertCircle size={8} className="text-red-400" />
            </div>
          )}
        </div>

        {/* 内容 */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-1">
            <span className={`
              text-[10px] font-medium truncate
              ${isCompleted ? 'text-zinc-300' : ''}
              ${isRunning ? 'text-white' : ''}
              ${isPending ? 'text-zinc-600' : ''}
              ${isError ? 'text-red-400' : ''}
            `}>
              {subTask.name}
            </span>
            {isRunning && progress !== undefined && (
              <span 
                className="text-[8px] px-1 py-0.5 rounded text-violet-300 font-medium"
                style={{ background: 'rgba(139, 92, 246, 0.15)' }}
              >
                {progress}%
              </span>
            )}
          </div>
          
          {/* 进度条 */}
          {isRunning && progress !== undefined && (
            <div className="mt-1 space-y-0.5">
              <div className="h-0.5 bg-white/[0.04] rounded-full overflow-hidden">
                <motion.div
                  className="h-full rounded-full"
                  style={{
                    background: 'linear-gradient(90deg, #8b5cf6, #a78bfa)',
                  }}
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
                  className="text-[8px] text-violet-400/70 hover:text-violet-400 transition-colors"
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
            className="p-0.5 rounded text-zinc-600 hover:text-violet-400 
                     hover:bg-violet-500/10 transition-all flex-shrink-0"
          >
            <RefreshCw size={8} />
          </button>
        )}
      </div>
    </div>
  );
}
