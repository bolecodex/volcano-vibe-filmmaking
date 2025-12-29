/**
 * 任务进度管理 Hook
 * 
 * 功能：
 * 1. 支持并发执行多个任务
 * 2. 任务 ID 持久化到 localStorage
 * 3. 页面加载时恢复未完成的任务订阅
 * 4. SSE 订阅任务进度
 */
import { useState, useCallback, useRef, useEffect } from 'react';
import { api } from '@/services/api';
import {
  getProjectTasks,
  storeTask,
  storeTasks,
  removeTask,
  removeProjectTask,
  TASK_TYPE_MAP,
  REVERSE_TASK_TYPE_MAP,
  type StoredTask,
} from '@/services/taskStorage';
import type { ProcessingState, LogEntry, TaskInfo, TaskTypeEnum, ParallelTaskWithLogs, TaskProgressDetail } from '@/types/workflow';
import type { ScreenplayGenerateRequest } from '@/types/screenplay';

// 任务名称映射
const TASK_NAMES: Record<string, string> = {
  'split-chapters': '章节提取',
  'characters': '角色提取',
  'worldbuilding': '世界观分析',
  'narrative': '叙事结构分析',
  'screenplay': '剧情改编',
  'storyboard': '分镜生成',
  'style': '风格提取',
  'voice': '配音角色提取',
};

// 任务描述映射
const TASK_DESCRIPTIONS: Record<string, string> = {
  'split-chapters': '正在识别章节标记并切割...',
  'characters': '正在提取角色信息和关系...',
  'worldbuilding': '正在分析世界观设定...',
  'narrative': '正在分析叙事结构...',
  'screenplay': '正在生成剧本改编...',
  'storyboard': '正在生成分镜脚本...',
  'style': '正在提取文风特征...',
  'voice': '正在生成配音角色档案...',
};

// agent_id 到任务类型的映射
const AGENT_ID_TO_TASK_TYPE: Record<string, string> = {
  'characters': 'characters',
  'worldbuilding': 'worldbuilding',
  'narrative': 'narrative',
};

// 单个并发任务的状态（兼容旧接口）
interface ParallelTaskState {
  taskType: string;
  taskId: string | null;
  name: string;
  description: string;
  progress: number;
  status: 'pending' | 'running' | 'completed' | 'failed';
}

// 任务配置类型映射
interface TaskConfigMap {
  screenplay: ScreenplayGenerateRequest;
  // 未来可以添加其他任务的配置类型
  [key: string]: unknown;
}

interface UseTaskProgressReturn extends ProcessingState {
  startTask: <T extends keyof TaskConfigMap>(taskType: T, config?: TaskConfigMap[T]) => Promise<string | null>;
  startMultipleTasks: (taskTypes: string[]) => Promise<void>;
  cancelCurrentTask: () => void;
  parallelTasks: ParallelTaskState[];
  parallelTasksWithLogs: ParallelTaskWithLogs[];  // 带独立日志的并行任务
  resumePendingTasks: () => Promise<void>;
  hasActiveTasks: boolean;
}

interface UseTaskProgressOptions {
  projectPath: string | null;
}

export function useTaskProgress(options?: UseTaskProgressOptions): UseTaskProgressReturn {
  const projectPath = options?.projectPath || '';
  
  const [state, setState] = useState<ProcessingState>({
    isProcessing: false,
    overallProgress: 0,
    currentTask: null,
    logs: [],
  });

  // 并发任务状态
  const [parallelTasks, setParallelTasks] = useState<ParallelTaskState[]>([]);
  
  // 带独立日志的并发任务状态
  const [parallelTasksWithLogs, setParallelTasksWithLogs] = useState<ParallelTaskWithLogs[]>([]);

  // 多个 EventSource 的引用（用于并发任务）
  const eventSourcesRef = useRef<Map<string, EventSource>>(new Map());
  const taskQueueRef = useRef<string[]>([]);
  const currentTaskTypeRef = useRef<string | null>(null);
  const isCancelledRef = useRef(false);
  const isResumingRef = useRef(false);

  // 添加日志
  const addLog = useCallback((message: string, level: LogEntry['level'] = 'info') => {
    setState(prev => ({
      ...prev,
      logs: [
        ...prev.logs,
        {
          timestamp: new Date().toISOString(),
          message,
          level,
        },
      ],
    }));
  }, []);

  // 关闭所有 EventSource
  const closeAllEventSources = useCallback(() => {
    eventSourcesRef.current.forEach((es) => {
      es.close();
    });
    eventSourcesRef.current.clear();
  }, []);

  // 关闭指定的 EventSource
  const closeEventSource = useCallback((taskType: string) => {
    const es = eventSourcesRef.current.get(taskType);
    if (es) {
      es.close();
      eventSourcesRef.current.delete(taskType);
    }
  }, []);

  // 更新并发任务状态
  const updateParallelTask = useCallback((
    taskType: string,
    updates: Partial<ParallelTaskState>
  ) => {
    setParallelTasks(prev => prev.map(task =>
      task.taskType === taskType ? { ...task, ...updates } : task
    ));
    // 同步更新带日志的任务状态
    setParallelTasksWithLogs(prev => prev.map(task =>
      task.taskType === taskType ? { ...task, ...updates } : task
    ));
  }, []);

  // 为特定任务添加日志
  const addLogToTask = useCallback((
    taskType: string, 
    message: string, 
    level: LogEntry['level'] = 'info'
  ) => {
    const logEntry: LogEntry = {
      timestamp: new Date().toISOString(),
      message,
      level,
    };
    
    // 添加到全局日志
    setState(prev => ({
      ...prev,
      logs: [...prev.logs, logEntry],
    }));
    
    // 添加到特定任务的日志
    setParallelTasksWithLogs(prev => prev.map(task =>
      task.taskType === taskType 
        ? { ...task, logs: [...task.logs, logEntry] } 
        : task
    ));
  }, []);

  // 更新带日志的并发任务状态（包含详细信息）
  const updateParallelTaskWithDetail = useCallback((
    taskType: string,
    updates: Partial<ParallelTaskWithLogs>
  ) => {
    setParallelTasksWithLogs(prev => prev.map(task =>
      task.taskType === taskType ? { ...task, ...updates } : task
    ));
    // 同步更新基础状态
    const { logs, detail, ...basicUpdates } = updates;
    if (Object.keys(basicUpdates).length > 0) {
      setParallelTasks(prev => prev.map(task =>
        task.taskType === taskType ? { ...task, ...basicUpdates } : task
      ));
    }
  }, []);

  // 启动单个任务的 API 调用
  const startTaskApi = useCallback(async (taskType: string, config?: unknown): Promise<string | null> => {
    switch (taskType) {
      case 'split-chapters':
        const splitResult = await api.splitChapters();
        addLog(`章节切割完成，共 ${splitResult.chapter_count || 0} 章`);
        return null; // 同步任务，无 task_id

      case 'characters':
        const charResult = await api.runCharacterExtraction();
        return charResult.task_id;

      case 'worldbuilding':
        const worldResult = await api.runWorldbuildingExtraction();
        return worldResult.task_id;

      case 'narrative':
        const narrativeResult = await api.runNarrativeExtraction();
        return narrativeResult.task_id;

      case 'screenplay':
        // 传递用户配置参数到剧本生成 API
        const screenplayConfig = config as ScreenplayGenerateRequest | undefined;
        const screenplayResult = await api.runScreenplayGeneration(screenplayConfig);
        return screenplayResult.task_id!;

      case 'storyboard':
        const storyboardResult = await api.runStoryboardGeneration();
        return storyboardResult.task_id;

      default:
        throw new Error(`未知任务类型: ${taskType}`);
    }
  }, [addLog]);

  // 订阅任务进度（SSE）
  const subscribeToTask = useCallback((
    taskId: string,
    taskType: string,
    onComplete?: () => void
  ): Promise<boolean> => {
    const taskName = TASK_NAMES[taskType] || taskType;
    const taskDescription = TASK_DESCRIPTIONS[taskType] || '处理中...';

    return new Promise<boolean>((resolve) => {
      const eventSource = api.subscribeTaskProgress(taskId, {
        onProgress: (data: any) => {
          if (isCancelledRef.current) {
            closeEventSource(taskType);
            resolve(false);
            return;
          }

          // 获取 agent_id，用于区分不同的并行任务
          const agentId = data.agent_id;
          const targetTaskType = agentId ? (AGENT_ID_TO_TASK_TYPE[agentId] || taskType) : taskType;
          const targetTaskName = TASK_NAMES[targetTaskType] || taskName;

          // 更新基础状态
          updateParallelTask(targetTaskType, {
            progress: data.progress,
            description: data.current_step || taskDescription,
            status: 'running',
          });

          // 更新带日志的任务状态（包含详细信息）
          updateParallelTaskWithDetail(targetTaskType, {
            progress: data.progress,
            description: data.current_step || taskDescription,
            status: 'running',
            detail: data.detail,
          });

          // 添加日志到特定任务
          if (data.current_step) {
            addLogToTask(targetTaskType, data.current_step);
          }
        },
        onComplete: () => {
          addLog(`✅ 任务完成: ${taskName}`);
          addLogToTask(taskType, `✅ ${taskName}完成`);
          updateParallelTask(taskType, {
            status: 'completed',
            progress: 100,
          });
          closeEventSource(taskType);
          // 任务完成，从存储中移除
          removeTask(taskId);
          onComplete?.();
          resolve(true);
        },
        onError: (error) => {
          addLog(`❌ 任务失败: ${taskName} - ${error}`, 'error');
          addLogToTask(taskType, `❌ 任务失败: ${error}`, 'error');
          updateParallelTask(taskType, {
            status: 'failed',
          });
          closeEventSource(taskType);
          // 任务失败，从存储中移除
          removeTask(taskId);
          resolve(false);
        },
      });

      eventSourcesRef.current.set(taskType, eventSource);
    });
  }, [addLog, addLogToTask, closeEventSource, updateParallelTask, updateParallelTaskWithDetail]);

  // 并发执行单个任务（返回 Promise）
  const executeTaskConcurrent = useCallback(async (taskType: string): Promise<boolean> => {
    if (isCancelledRef.current) return false;

    const taskName = TASK_NAMES[taskType] || taskType;
    const taskDescription = TASK_DESCRIPTIONS[taskType] || '处理中...';

    // 更新任务状态为运行中
    updateParallelTask(taskType, {
      status: 'running',
      description: taskDescription,
    });

    addLog(`🚀 开始任务: ${taskName}`);

    try {
      // 启动任务
      const taskId = await startTaskApi(taskType);

      // 同步任务（如章节切割）直接返回成功
      if (taskId === null) {
        updateParallelTask(taskType, {
          status: 'completed',
          progress: 100,
        });
        return true;
      }

      // 存储任务 ID 到 localStorage
      if (projectPath) {
        storeTask({
          taskId,
          taskType,
          projectPath,
          startedAt: new Date().toISOString(),
        });
      }

      // 更新任务 ID
      updateParallelTask(taskType, { taskId });

      // 订阅 SSE 进度
      return await subscribeToTask(taskId, taskType);

    } catch (error: any) {
      const errorMsg = error.response?.data?.detail || error.message || '未知错误';
      addLog(`❌ 任务失败: ${taskName} - ${errorMsg}`, 'error');
      updateParallelTask(taskType, {
        status: 'failed',
      });
      // 从存储中移除
      if (projectPath) {
        removeProjectTask(projectPath, taskType);
      }
      return false;
    }
  }, [addLog, projectPath, startTaskApi, subscribeToTask, updateParallelTask]);

  // 执行单个任务（串行模式，用于 startTask）
  const executeTask = useCallback(async (taskType: string, config?: unknown): Promise<boolean> => {
    if (isCancelledRef.current) return false;

    currentTaskTypeRef.current = taskType;
    
    const taskName = TASK_NAMES[taskType] || taskType;
    const taskDescription = TASK_DESCRIPTIONS[taskType] || '处理中...';

    setState(prev => ({
      ...prev,
      currentTask: {
        name: taskName,
        description: taskDescription,
        progress: 0,
      },
    }));

    addLog(`🚀 开始任务: ${taskName}`);

    try {
      const taskId = await startTaskApi(taskType, config);

      // 同步任务直接返回
      if (taskId === null) {
        setState(prev => ({
          ...prev,
          currentTask: prev.currentTask ? {
            ...prev.currentTask,
            progress: 100,
          } : null,
        }));
        return true;
      }

      // 存储任务 ID
      if (projectPath) {
        storeTask({
          taskId,
          taskType,
          projectPath,
          startedAt: new Date().toISOString(),
        });
      }

      // 订阅 SSE 进度
      return new Promise<boolean>((resolve) => {
        const eventSource = api.subscribeTaskProgress(taskId, {
          onProgress: (data) => {
            if (isCancelledRef.current) {
              closeAllEventSources();
              resolve(false);
              return;
            }

            setState(prev => ({
              ...prev,
              currentTask: prev.currentTask ? {
                ...prev.currentTask,
                progress: data.progress,
                description: data.current_step || prev.currentTask.description,
              } : null,
            }));

            if (data.current_step) {
              addLog(data.current_step);
            }
          },
          onComplete: () => {
            addLog(`✅ 任务完成: ${taskName}`);
            closeEventSource(taskType);
            removeTask(taskId);
            resolve(true);
          },
          onError: (error) => {
            addLog(`❌ 任务失败: ${error}`, 'error');
            closeEventSource(taskType);
            removeTask(taskId);
            resolve(false);
          },
        });

        eventSourcesRef.current.set(taskType, eventSource);
      });

    } catch (error: any) {
      const errorMsg = error.response?.data?.detail || error.message || '未知错误';
      addLog(`❌ 任务失败: ${errorMsg}`, 'error');
      return false;
    }
  }, [addLog, closeAllEventSources, closeEventSource, projectPath, startTaskApi]);

  // 处理任务队列（串行模式）
  const processQueue = useCallback(async () => {
    const queue = taskQueueRef.current;
    const totalTasks = queue.length;
    let completedTasks = 0;

    while (queue.length > 0 && !isCancelledRef.current) {
      const taskType = queue.shift()!;
      
      // 更新整体进度
      const progress = Math.round((completedTasks / totalTasks) * 100);
      setState(prev => ({
        ...prev,
        overallProgress: progress,
      }));

      const success = await executeTask(taskType);
      
      if (success) {
        completedTasks++;
      } else if (!isCancelledRef.current) {
        addLog(`⚠️ 任务 ${TASK_NAMES[taskType] || taskType} 失败，继续下一个任务`, 'warn');
      }
    }

    // 完成
    setState(prev => ({
      ...prev,
      isProcessing: false,
      overallProgress: 100,
      currentTask: null,
    }));

    addLog('🎉 所有任务已完成');
    currentTaskTypeRef.current = null;
  }, [executeTask, addLog]);

  // 存储任务配置的引用
  const taskConfigRef = useRef<unknown>(undefined);

  // 启动单个任务（串行模式）
  const startTask = useCallback(async <T extends keyof TaskConfigMap>(
    taskType: T, 
    config?: TaskConfigMap[T]
  ): Promise<string | null> => {
    isCancelledRef.current = false;
    taskConfigRef.current = config;
    
    setState({
      isProcessing: true,
      overallProgress: 0,
      currentTask: null,
      logs: [],
    });

    // 直接执行任务（不使用队列，因为需要传递配置）
    await executeTask(taskType as string, config);
    
    // 完成
    setState(prev => ({
      ...prev,
      isProcessing: false,
      overallProgress: 100,
      currentTask: null,
    }));

    addLog('🎉 任务已完成');
    currentTaskTypeRef.current = null;
    taskConfigRef.current = undefined;
    
    return null;
  }, [executeTask, addLog]);

  // 启动多个任务（并发模式）
  const startMultipleTasks = useCallback(async (taskTypes: string[]): Promise<void> => {
    if (taskTypes.length === 0) return;

    isCancelledRef.current = false;

    // 初始化并发任务状态
    const initialTasks: ParallelTaskState[] = taskTypes.map(taskType => ({
      taskType,
      taskId: null,
      name: TASK_NAMES[taskType] || taskType,
      description: TASK_DESCRIPTIONS[taskType] || '等待中...',
      progress: 0,
      status: 'pending' as const,
    }));

    // 初始化带日志的并发任务状态
    const initialTasksWithLogs: ParallelTaskWithLogs[] = taskTypes.map(taskType => ({
      taskType,
      taskId: null,
      name: TASK_NAMES[taskType] || taskType,
      description: TASK_DESCRIPTIONS[taskType] || '等待中...',
      progress: 0,
      status: 'pending' as const,
      logs: [],  // 每个任务独立的日志数组
    }));

    setParallelTasks(initialTasks);
    setParallelTasksWithLogs(initialTasksWithLogs);

    setState({
      isProcessing: true,
      overallProgress: 0,
      currentTask: {
        name: `并发执行 ${taskTypes.length} 个任务`,
        description: '正在同时运行多个分析任务...',
        progress: 0,
      },
      logs: [],
    });

    addLog(`🚀 开始并发执行 ${taskTypes.length} 个任务: ${taskTypes.map(t => TASK_NAMES[t] || t).join('、')}`);

    // 并发执行所有任务
    const results = await Promise.allSettled(
      taskTypes.map(taskType => executeTaskConcurrent(taskType))
    );

    // 统计结果
    const succeeded = results.filter(r => r.status === 'fulfilled' && r.value === true).length;
    const failed = taskTypes.length - succeeded;

    // 完成
    setState(prev => ({
      ...prev,
      isProcessing: false,
      overallProgress: 100,
      currentTask: null,
    }));

    if (failed === 0) {
      addLog(`🎉 所有任务已完成：${succeeded} 个成功`);
    } else {
      addLog(`⚠️ 任务执行完毕：${succeeded} 个成功，${failed} 个失败`, 'warn');
    }

    // 清理并发任务状态（延迟清理，让 UI 有时间显示最终状态）
    setTimeout(() => {
      setParallelTasks([]);
      setParallelTasksWithLogs([]);
    }, 3000);
  }, [addLog, executeTaskConcurrent]);

  // 恢复未完成的任务
  const resumePendingTasks = useCallback(async () => {
    if (!projectPath || isResumingRef.current) return;
    
    isResumingRef.current = true;
    
    const storedTasks = getProjectTasks(projectPath);
    if (storedTasks.length === 0) {
      isResumingRef.current = false;
      return;
    }

    addLog(`📋 发现 ${storedTasks.length} 个未完成的任务，正在检查状态...`);

    // 查询每个任务的当前状态
    const activeTasks: { stored: StoredTask; info: TaskInfo }[] = [];
    const completedOrFailedTasks: StoredTask[] = [];

    for (const stored of storedTasks) {
      try {
        const response = await api.getTaskStatus(stored.taskId);
        if (response.task) {
          const status = response.task.status;
          if (status === 'pending' || status === 'running') {
            activeTasks.push({ stored, info: response.task });
          } else {
            // 任务已完成/失败/取消
            completedOrFailedTasks.push(stored);
          }
        } else {
          // 任务不存在
          completedOrFailedTasks.push(stored);
        }
      } catch {
        // API 错误，移除任务
        completedOrFailedTasks.push(stored);
      }
    }

    // 清理已完成的任务
    for (const task of completedOrFailedTasks) {
      removeTask(task.taskId);
    }

    if (activeTasks.length === 0) {
      addLog(`✅ 所有历史任务已完成`);
      isResumingRef.current = false;
      return;
    }

    // 恢复活动任务
    addLog(`🔄 恢复 ${activeTasks.length} 个运行中的任务...`);

    // 初始化并发任务状态
    const initialTasks: ParallelTaskState[] = activeTasks.map(({ stored, info }) => ({
      taskType: stored.taskType,
      taskId: stored.taskId,
      name: TASK_NAMES[stored.taskType] || stored.taskType,
      description: info.current_step || TASK_DESCRIPTIONS[stored.taskType] || '处理中...',
      progress: info.progress,
      status: info.status === 'running' ? 'running' : 'pending',
    }));

    setParallelTasks(initialTasks);

    setState({
      isProcessing: true,
      overallProgress: 0,
      currentTask: {
        name: `恢复 ${activeTasks.length} 个任务`,
        description: '正在恢复任务订阅...',
        progress: 0,
      },
      logs: [],
    });

    // 并发订阅所有活动任务
    const results = await Promise.allSettled(
      activeTasks.map(({ stored }) => 
        subscribeToTask(stored.taskId, stored.taskType)
      )
    );

    // 统计结果
    const succeeded = results.filter(r => r.status === 'fulfilled' && r.value === true).length;
    const failed = activeTasks.length - succeeded;

    // 完成
    setState(prev => ({
      ...prev,
      isProcessing: false,
      overallProgress: 100,
      currentTask: null,
    }));

    if (failed === 0) {
      addLog(`🎉 所有任务已完成：${succeeded} 个成功`);
    } else {
      addLog(`⚠️ 任务执行完毕：${succeeded} 个成功，${failed} 个失败`, 'warn');
    }

    // 清理并发任务状态
    setTimeout(() => {
      setParallelTasks([]);
    }, 3000);

    isResumingRef.current = false;
  }, [projectPath, addLog, subscribeToTask]);

  // 取消当前任务
  const cancelCurrentTask = useCallback(() => {
    isCancelledRef.current = true;
    closeAllEventSources();
    taskQueueRef.current = [];
    
    setState(prev => ({
      ...prev,
      isProcessing: false,
      currentTask: null,
    }));

    setParallelTasks(prev => prev.map(task => ({
      ...task,
      status: task.status === 'running' ? 'failed' : task.status,
    })));

    addLog('⚠️ 任务已取消', 'warn');
  }, [closeAllEventSources, addLog]);

  // 监听并发任务进度，更新整体进度
  useEffect(() => {
    if (parallelTasks.length === 0) return;

    const totalProgress = parallelTasks.reduce((sum, task) => sum + task.progress, 0);
    const overallProgress = Math.round(totalProgress / parallelTasks.length);

    setState(prev => ({
      ...prev,
      overallProgress,
      currentTask: prev.currentTask ? {
        ...prev.currentTask,
        progress: overallProgress,
        description: parallelTasks
          .filter(t => t.status === 'running')
          .map(t => `${t.name}: ${t.progress}%`)
          .join(' | ') || '处理中...',
      } : null,
    }));
  }, [parallelTasks]);

  // 组件卸载时清理
  useEffect(() => {
    return () => {
      closeAllEventSources();
    };
  }, [closeAllEventSources]);

  // 计算是否有活动任务
  const hasActiveTasks = parallelTasks.some(t => t.status === 'running' || t.status === 'pending');

  return {
    ...state,
    startTask,
    startMultipleTasks,
    cancelCurrentTask,
    parallelTasks,
    parallelTasksWithLogs,
    resumePendingTasks,
    hasActiveTasks,
  };
}

