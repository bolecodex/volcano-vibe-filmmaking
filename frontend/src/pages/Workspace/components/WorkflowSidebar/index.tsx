/**
 * 工作流侧边栏组件
 * 显示项目信息和工作流程步骤
 */
import { useNavigate } from 'react-router-dom';
import { RefreshCw, Check, AlertCircle, Play } from 'lucide-react';
import type { WorkflowStep, SubTask, StepStatus } from '@/types/workflow';

interface WorkflowSidebarProps {
  projectName: string;
  projectPath: string;
  steps: WorkflowStep[];
  onRerun: (stepId: string, subTaskId?: string) => void;
  onSubTaskClick?: (stepId: string, subTaskId: string) => void;
  onStepClick?: (stepId: string) => void;
  onStartStep?: (stepId: string) => void;
  disabled?: boolean;
}

export default function WorkflowSidebar({
  projectName,
  projectPath,
  steps,
  onRerun,
  onSubTaskClick,
  onStepClick,
  onStartStep,
  disabled = false,
}: WorkflowSidebarProps) {
  const navigate = useNavigate();

  // 检查前置步骤是否完成
  const canStartStep = (stepId: string, stepIndex: number): boolean => {
    if (stepIndex === 0) return true;
    // 检查前一个步骤是否完成
    const prevStep = steps[stepIndex - 1];
    return prevStep?.status === 'completed';
  };

  return (
    <aside className="w-52 bg-[#222225] border-r border-white/[0.08] flex flex-col flex-shrink-0">
      {/* 项目信息 */}
      <div className="p-4 border-b border-white/[0.08]">
        <div className="flex items-center gap-2 mb-1">
          <div className="w-2 h-2 bg-green-500 rounded-full" />
          <span className="text-sm font-medium text-white truncate">{projectName}</span>
        </div>
        <div className="text-[10px] text-zinc-500 font-mono truncate">
          {projectPath.split('/').slice(-2).join('/')}
        </div>
        <button
          onClick={() => navigate('/')}
          className="mt-2 text-[10px] text-zinc-500 hover:text-zinc-300 transition-colors"
        >
          切换项目 →
        </button>
      </div>

      {/* 工作流程步骤 */}
      <nav className="flex-1 p-4 overflow-y-auto">
        <div className="text-[10px] text-zinc-500 uppercase tracking-wider mb-4">处理流程</div>

        <div className="space-y-4">
          {steps.map((step, index) => (
            <WorkflowStepItem
              key={step.id}
              step={step}
              isLast={index === steps.length - 1}
              onRerun={onRerun}
              onSubTaskClick={onSubTaskClick}
              onStepClick={onStepClick}
              onStartStep={onStartStep}
              canStart={canStartStep(step.id, index)}
              disabled={disabled}
            />
          ))}
        </div>
      </nav>
    </aside>
  );
}

// 工作流步骤项
function WorkflowStepItem({
  step,
  isLast,
  onRerun,
  onSubTaskClick,
  onStepClick,
  onStartStep,
  canStart,
  disabled,
}: {
  step: WorkflowStep;
  isLast: boolean;
  onRerun: (stepId: string, subTaskId?: string) => void;
  onSubTaskClick?: (stepId: string, subTaskId: string) => void;
  onStepClick?: (stepId: string) => void;
  onStartStep?: (stepId: string) => void;
  canStart: boolean;
  disabled: boolean;
}) {
  const isPending = step.status === 'pending';
  const isInProgress = step.status === 'in_progress';
  const isCompleted = step.status === 'completed';
  const isError = step.status === 'error';
  
  // 如果步骤已完成且没有子任务，可以点击查看详情
  const canClickStep = isCompleted && !step.subTasks && onStepClick;
  
  // 检查该步骤是否可以启动（处于 pending 状态且前置条件满足）
  const canStartThisStep = isPending && canStart && !disabled && onStartStep;
  
  // 需要显示启动按钮的步骤（剧情改编、分镜生成、风格提取）
  const showStartButton = canStartThisStep && 
    (step.id === 'screenplay-adaptation' || step.id === 'storyboard-generation' || step.id === 'style-extraction');

  return (
    <div className="relative">
      {/* 连接线 */}
      {!isLast && (
        <div className="absolute left-[11px] top-8 bottom-0 w-px bg-white/[0.08]" />
      )}

      {/* 步骤按钮 */}
      <div
        onClick={canClickStep ? () => onStepClick(step.id) : undefined}
        className={`
          w-full text-left pl-8 pr-2 py-2 rounded-lg transition-all relative
          ${isInProgress ? 'bg-violet-500/10 border border-violet-500/20' : ''}
          ${isCompleted ? 'bg-green-500/5 border border-green-500/10' : ''}
          ${isPending && !showStartButton ? 'opacity-40' : ''}
          ${isPending && showStartButton ? 'opacity-80 border border-dashed border-cyan-500/30' : ''}
          ${isError ? 'bg-red-500/5 border border-red-500/20' : ''}
          ${canClickStep ? 'cursor-pointer hover:bg-green-500/10' : ''}
        `}
      >
        {/* 状态指示器 */}
        <div
          className={`
            absolute left-2 top-1/2 -translate-y-1/2 w-4 h-4 rounded-full
            flex items-center justify-center
            ${isCompleted ? 'bg-green-500' : ''}
            ${isInProgress ? 'bg-violet-500' : ''}
            ${isPending && !showStartButton ? 'bg-[#2a2a2e] border border-white/[0.08]' : ''}
            ${isPending && showStartButton ? 'bg-cyan-500/20 border border-cyan-500/50' : ''}
            ${isError ? 'bg-red-500' : ''}
          `}
        >
          {isCompleted && <Check size={10} className="text-[#1a1a1d]" strokeWidth={3} />}
          {isInProgress && (
            <span className="text-[8px] font-bold text-[#1a1a1d]">{step.stepNumber}</span>
          )}
          {isPending && (
            <span className={`text-[8px] font-bold ${showStartButton ? 'text-cyan-400' : 'text-zinc-500'}`}>
              {step.stepNumber}
            </span>
          )}
          {isError && <AlertCircle size={10} className="text-white" />}
        </div>

        {/* 步骤内容 */}
        <div className="flex items-center justify-between">
          <div>
            <div className="text-[11px] font-medium text-white flex items-center gap-1.5">
              {step.name}
              <StepStatusBadge status={step.status} progress={step.progress} />
            </div>
            {step.result?.stats && (
              <div className="text-[10px] text-zinc-500 mt-0.5">{step.result.stats}</div>
            )}
          </div>

          {/* 重新执行按钮 */}
          {step.canRerun && isCompleted && !disabled && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onRerun(step.id);
              }}
              className="p-1 text-zinc-500 hover:text-violet-400 rounded transition-colors"
              title="重新提取"
            >
              <RefreshCw size={12} />
            </button>
          )}
        </div>

        {/* 子任务列表 */}
        {step.subTasks && step.subTasks.length > 0 && (
          <div className="mt-2 ml-0.5 border-l border-white/[0.08] pl-2.5 space-y-1">
            {step.subTasks.map((subTask) => (
              <SubTaskItem
                key={subTask.id}
                subTask={subTask}
                onRerun={() => onRerun(step.id, subTask.id)}
                onClick={() => onSubTaskClick?.(step.id, subTask.id)}
                disabled={disabled}
              />
            ))}
          </div>
        )}
        
        {/* 启动按钮 - 对于可启动的步骤显示 */}
        {showStartButton && (
          <button
            onClick={(e) => {
              e.stopPropagation();
              onStartStep?.(step.id);
            }}
            className="mt-2 w-full px-2 py-1.5 bg-cyan-500/20 hover:bg-cyan-500/30 
                       text-cyan-400 text-[10px] rounded-md flex items-center justify-center gap-1.5
                       transition-colors border border-cyan-500/30 hover:border-cyan-500/50"
          >
            <Play size={10} />
            开始{step.name}
          </button>
        )}
      </div>
    </div>
  );
}

// 子任务项
function SubTaskItem({
  subTask,
  onRerun,
  onClick,
  disabled,
}: {
  subTask: SubTask;
  onRerun: () => void;
  onClick?: () => void;
  disabled: boolean;
}) {
  const isCompleted = subTask.status === 'completed';
  const isInProgress = subTask.status === 'in_progress';
  const isPending = subTask.status === 'pending';
  const isError = subTask.status === 'error';
  
  // 只有已完成的任务才可以点击查看详情
  const canClick = isCompleted && onClick;

  return (
    <div 
      className={`flex items-center justify-between py-1 ${canClick ? 'cursor-pointer hover:bg-white/[0.03] -mx-1 px-1 rounded' : ''}`}
      onClick={canClick ? onClick : undefined}
    >
      <div className="flex items-center gap-1.5">
        <div
          className={`
            w-1 h-1 rounded-full
            ${isCompleted ? 'bg-green-500' : ''}
            ${isInProgress ? 'bg-violet-400 animate-pulse' : ''}
            ${isPending ? 'bg-zinc-600' : ''}
            ${isError ? 'bg-red-500' : ''}
          `}
        />
        <span
          className={`text-[10px] ${isPending ? 'text-zinc-600' : 'text-zinc-400'} ${canClick ? 'hover:text-zinc-200' : ''}`}
        >
          {subTask.name}
        </span>
        {isCompleted && <span className="text-[9px] text-green-500">✓</span>}
        {isInProgress && subTask.progress !== undefined && (
          <span className="text-[9px] text-violet-400">{subTask.progress}%</span>
        )}
        {isError && <span className="text-[9px] text-red-400">!</span>}
      </div>

      {subTask.canRerun && (isCompleted || isError) && !disabled && (
        <button
          onClick={(e) => {
            e.stopPropagation();
            onRerun();
          }}
          className="p-0.5 text-zinc-600 hover:text-violet-400 rounded transition-colors"
        >
          <RefreshCw size={10} />
        </button>
      )}
    </div>
  );
}

// 状态徽章
function StepStatusBadge({
  status,
  progress,
}: {
  status: StepStatus;
  progress?: number;
}) {
  if (status === 'completed') {
    return (
      <span className="text-[9px] px-1 py-0.5 bg-green-500/15 text-green-400 rounded">
        完成
      </span>
    );
  }

  if (status === 'in_progress') {
    return (
      <span className="text-[9px] px-1 py-0.5 bg-violet-500/15 text-violet-400 rounded animate-pulse">
        {progress !== undefined ? `${progress}%` : '进行中'}
      </span>
    );
  }

  if (status === 'error') {
    return (
      <span className="text-[9px] px-1 py-0.5 bg-red-500/15 text-red-400 rounded">
        失败
      </span>
    );
  }

  return null;
}

