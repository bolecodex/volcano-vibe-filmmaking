/**
 * 任务进度管理 Hook
 * 使用 SSE 订阅任务进度
 */
import { useState, useCallback, useRef, useEffect } from 'react';
import { api } from '@/services/api';
import type { ProcessingState, LogEntry } from '@/types/workflow';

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

interface UseTaskProgressReturn extends ProcessingState {
  startTask: (taskType: string) => Promise<string | null>;
  startMultipleTasks: (taskTypes: string[]) => Promise<void>;
  cancelCurrentTask: () => void;
}

export function useTaskProgress(): UseTaskProgressReturn {
  const [state, setState] = useState<ProcessingState>({
    isProcessing: false,
    overallProgress: 0,
    currentTask: null,
    logs: [],
  });

  const eventSourceRef = useRef<EventSource | null>(null);
  const taskQueueRef = useRef<string[]>([]);
  const currentTaskTypeRef = useRef<string | null>(null);
  const isCancelledRef = useRef(false);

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

  // 关闭 EventSource
  const closeEventSource = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
  }, []);

  // 执行单个任务
  const executeTask = useCallback(async (taskType: string): Promise<boolean> => {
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

    addLog(`开始任务: ${taskName}`);

    try {
      // 启动任务
      let taskId: string;
      
      switch (taskType) {
        case 'split-chapters':
          const splitResult = await api.splitChapters();
          // 章节切割是同步的，直接返回
          addLog(`章节切割完成，共 ${splitResult.chapter_count || 0} 章`);
          setState(prev => ({
            ...prev,
            currentTask: prev.currentTask ? {
              ...prev.currentTask,
              progress: 100,
            } : null,
          }));
          return true;

        case 'characters':
          const charResult = await api.runCharacterExtraction();
          taskId = charResult.task_id;
          break;

        case 'worldbuilding':
          const worldResult = await api.runWorldbuildingExtraction();
          taskId = worldResult.task_id;
          break;

        case 'narrative':
          const narrativeResult = await api.runNarrativeExtraction();
          taskId = narrativeResult.task_id;
          break;

        case 'screenplay':
          const screenplayResult = await api.runScreenplayGeneration();
          taskId = screenplayResult.task_id!;
          break;

        case 'storyboard':
          const storyboardResult = await api.runStoryboardGeneration();
          taskId = storyboardResult.task_id;
          break;

        default:
          addLog(`未知任务类型: ${taskType}`, 'error');
          return false;
      }

      // 订阅 SSE 进度
      return new Promise<boolean>((resolve) => {
        const eventSource = api.subscribeTaskProgress(taskId, {
          onProgress: (data) => {
            if (isCancelledRef.current) {
              closeEventSource();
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
            addLog(`任务完成: ${taskName}`);
            closeEventSource();
            resolve(true);
          },
          onError: (error) => {
            addLog(`任务失败: ${error}`, 'error');
            closeEventSource();
            resolve(false);
          },
        });

        eventSourceRef.current = eventSource;
      });

    } catch (error: any) {
      const errorMsg = error.response?.data?.detail || error.message || '未知错误';
      addLog(`任务失败: ${errorMsg}`, 'error');
      return false;
    }
  }, [addLog, closeEventSource]);

  // 处理任务队列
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
        // 任务失败但未取消，可以选择继续或停止
        addLog(`任务 ${TASK_NAMES[taskType] || taskType} 失败，继续下一个任务`, 'warn');
      }
    }

    // 完成
    setState(prev => ({
      ...prev,
      isProcessing: false,
      overallProgress: 100,
      currentTask: null,
    }));

    addLog('所有任务已完成');
    currentTaskTypeRef.current = null;
  }, [executeTask, addLog]);

  // 启动单个任务
  const startTask = useCallback(async (taskType: string): Promise<string | null> => {
    isCancelledRef.current = false;
    
    setState({
      isProcessing: true,
      overallProgress: 0,
      currentTask: null,
      logs: [],
    });

    taskQueueRef.current = [taskType];
    await processQueue();
    
    return null; // 返回 task_id 或 null
  }, [processQueue]);

  // 启动多个任务
  const startMultipleTasks = useCallback(async (taskTypes: string[]): Promise<void> => {
    if (taskTypes.length === 0) return;

    isCancelledRef.current = false;

    setState({
      isProcessing: true,
      overallProgress: 0,
      currentTask: null,
      logs: [],
    });

    addLog(`开始执行 ${taskTypes.length} 个任务`);
    taskQueueRef.current = [...taskTypes];
    await processQueue();
  }, [processQueue, addLog]);

  // 取消当前任务
  const cancelCurrentTask = useCallback(() => {
    isCancelledRef.current = true;
    closeEventSource();
    taskQueueRef.current = [];
    
    setState(prev => ({
      ...prev,
      isProcessing: false,
      currentTask: null,
    }));

    addLog('任务已取消', 'warn');
  }, [closeEventSource, addLog]);

  // 组件卸载时清理
  useEffect(() => {
    return () => {
      closeEventSource();
    };
  }, [closeEventSource]);

  return {
    ...state,
    startTask,
    startMultipleTasks,
    cancelCurrentTask,
  };
}

