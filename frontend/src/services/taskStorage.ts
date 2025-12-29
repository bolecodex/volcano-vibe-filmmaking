/**
 * 任务存储服务
 * 
 * 将任务 ID 持久化到 localStorage，支持页面刷新后恢复任务状态
 */
import type { TaskInfo, TaskTypeEnum } from '@/types/workflow';

// 存储键名
const STORAGE_KEY = 'novel_split_active_tasks';

// 存储的任务信息
export interface StoredTask {
  taskId: string;
  taskType: string;
  projectPath: string;
  startedAt: string;
}

// 任务类型到 API taskType 的映射
export const TASK_TYPE_MAP: Record<string, TaskTypeEnum> = {
  'characters': 'character_extraction',
  'worldbuilding': 'worldbuilding_extraction',
  'narrative': 'narrative_extraction',
  'screenplay': 'screenplay_generation',
  'storyboard': 'storyboard_generation',
  'style': 'style_anchor',
  'voice': 'voice_extraction',
};

// 反向映射：API taskType 到前端 taskType
export const REVERSE_TASK_TYPE_MAP: Record<string, string> = {
  'character_extraction': 'characters',
  'worldbuilding_extraction': 'worldbuilding',
  'narrative_extraction': 'narrative',
  'narrative_analysis': 'narrative', // 兼容旧的类型名
  'screenplay_generation': 'screenplay',
  'storyboard_generation': 'storyboard',
  'style_anchor': 'style',
  'style_extraction': 'style', // 兼容旧的类型名
  'voice_extraction': 'voice',
};

/**
 * 获取所有存储的任务
 */
export function getStoredTasks(): StoredTask[] {
  try {
    const data = localStorage.getItem(STORAGE_KEY);
    if (!data) return [];
    return JSON.parse(data);
  } catch {
    return [];
  }
}

/**
 * 获取指定项目的存储任务
 */
export function getProjectTasks(projectPath: string): StoredTask[] {
  const tasks = getStoredTasks();
  return tasks.filter(t => t.projectPath === projectPath);
}

/**
 * 存储新任务
 */
export function storeTask(task: StoredTask): void {
  const tasks = getStoredTasks();
  
  // 避免重复存储
  const existingIndex = tasks.findIndex(
    t => t.taskType === task.taskType && t.projectPath === task.projectPath
  );
  
  if (existingIndex >= 0) {
    // 更新已有任务
    tasks[existingIndex] = task;
  } else {
    tasks.push(task);
  }
  
  localStorage.setItem(STORAGE_KEY, JSON.stringify(tasks));
}

/**
 * 批量存储任务
 */
export function storeTasks(newTasks: StoredTask[]): void {
  const tasks = getStoredTasks();
  
  for (const task of newTasks) {
    const existingIndex = tasks.findIndex(
      t => t.taskType === task.taskType && t.projectPath === task.projectPath
    );
    
    if (existingIndex >= 0) {
      tasks[existingIndex] = task;
    } else {
      tasks.push(task);
    }
  }
  
  localStorage.setItem(STORAGE_KEY, JSON.stringify(tasks));
}

/**
 * 移除指定任务
 */
export function removeTask(taskId: string): void {
  const tasks = getStoredTasks();
  const filtered = tasks.filter(t => t.taskId !== taskId);
  localStorage.setItem(STORAGE_KEY, JSON.stringify(filtered));
}

/**
 * 移除指定项目的指定类型任务
 */
export function removeProjectTask(projectPath: string, taskType: string): void {
  const tasks = getStoredTasks();
  const filtered = tasks.filter(
    t => !(t.projectPath === projectPath && t.taskType === taskType)
  );
  localStorage.setItem(STORAGE_KEY, JSON.stringify(filtered));
}

/**
 * 清除指定项目的所有任务
 */
export function clearProjectTasks(projectPath: string): void {
  const tasks = getStoredTasks();
  const filtered = tasks.filter(t => t.projectPath !== projectPath);
  localStorage.setItem(STORAGE_KEY, JSON.stringify(filtered));
}

/**
 * 清除所有任务
 */
export function clearAllTasks(): void {
  localStorage.removeItem(STORAGE_KEY);
}

/**
 * 检查任务是否仍在运行
 */
export function isTaskActive(task: TaskInfo): boolean {
  return task.status === 'pending' || task.status === 'running';
}

/**
 * 从 TaskInfo 判断是否需要恢复订阅
 */
export function shouldResumeTask(task: TaskInfo): boolean {
  return isTaskActive(task);
}

