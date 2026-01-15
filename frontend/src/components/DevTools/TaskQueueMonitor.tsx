/**
 * 📋 任务队列监控面板
 * 
 * 开发者工具，用于监控任务队列状态。
 * 
 * 功能:
 * - 显示队列统计（排队中/运行中/已完成/失败）
 * - 任务列表（支持状态筛选）
 * - 自动刷新
 * - 取消/重试任务
 * 
 * 使用方式:
 * ```tsx
 * // 在需要调试的页面添加
 * {process.env.NODE_ENV === 'development' && <TaskQueueMonitor />}
 * ```
 */

import React, { useState, useEffect, useCallback, useRef } from 'react';
import { 
  X, 
  ListTodo, 
  RefreshCw, 
  XCircle, 
  RotateCcw,
  Clock,
  CheckCircle,
  AlertCircle,
  Loader2,
  ChevronDown,
  ChevronUp,
  Image,
  Video,
  Music,
  Filter,
  Trash2,
} from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8765';

// ============================================================================
//                              类型定义
// ============================================================================

interface Task {
  id: string;
  task_type: string;
  task_subtype?: string;
  status: string;
  priority: number;
  project_id?: string;
  entity_type?: string;
  entity_id?: number;
  input_params?: string;
  output_result?: string;
  error_message?: string;
  retry_count: number;
  created_at: string;
  queued_at?: string;
  started_at?: string;
  completed_at?: string;
}

interface TasksListResponse {
  success: boolean;
  total: number;
  offset: number;
  limit: number;
  tasks: Task[];
}

interface TasksStatsResponse {
  success: boolean;
  queue_length: number;
  running_count: number;
  by_status: Record<string, number>;
  by_type: Record<string, number>;
  today: {
    submitted: number;
    completed: number;
    failed: number;
  };
}

type StatusFilter = '' | 'active' | 'pending' | 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
type TypeFilter = '' | 'image' | 'video' | 'audio';

interface TaskQueueMonitorProps {
  /** 初始是否展开 */
  defaultExpanded?: boolean;
  /** 自动刷新间隔（毫秒），0 表示不自动刷新 */
  refreshInterval?: number;
}

// ============================================================================
//                              主组件
// ============================================================================

const PAGE_SIZE = 30;  // 每页数量

export function TaskQueueMonitor({ 
  defaultExpanded = false, 
  refreshInterval = 5000 
}: TaskQueueMonitorProps) {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded);
  const [activeTab, setActiveTab] = useState<'list' | 'stats'>('list');
  const [tasks, setTasks] = useState<Task[]>([]);
  const [stats, setStats] = useState<TasksStatsResponse | null>(null);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('active');
  const [typeFilter, setTypeFilter] = useState<TypeFilter>('');
  const [error, setError] = useState<string | null>(null);
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  
  const refreshTimerRef = useRef<NodeJS.Timeout | null>(null);

  // 获取任务列表
  const fetchTasks = useCallback(async (append = false, customOffset = 0) => {
    try {
      if (append) {
        setLoadingMore(true);
      } else {
        setLoading(true);
        setOffset(0);
      }
      setError(null);
      
      const currentOffset = append ? customOffset : 0;
      
      // 如果选择 "active"，需要获取多个状态的任务
      if (statusFilter === 'active') {
        // 并行获取 pending, queued, running 状态的任务
        const statuses = ['pending', 'queued', 'running'];
        const fetchPromises = statuses.map(async (status) => {
          const params = new URLSearchParams();
          params.set('status', status);
          if (typeFilter) params.set('media_type', typeFilter);
          params.set('limit', String(PAGE_SIZE));
          params.set('offset', String(currentOffset));
          
          const response = await fetch(`${API_BASE}/api/media/tasks?${params}`);
          return response.json();
        });
        
        const results = await Promise.all(fetchPromises);
        
        // 合并结果
        const allTasks: Task[] = [];
        let totalCount = 0;
        
        for (const data of results) {
          if (data.success && data.tasks) {
            allTasks.push(...data.tasks);
            totalCount += data.total || 0;
          }
        }
        
        // 按创建时间倒序排列（最新的在前面）
        allTasks.sort((a, b) => {
          return new Date(b.created_at).getTime() - new Date(a.created_at).getTime();
        });
        
        if (append) {
          setTasks(prev => [...prev, ...allTasks]);
        } else {
          setTasks(allTasks);
        }
        setTotal(totalCount);
        setHasMore(allTasks.length >= PAGE_SIZE);
      } else {
        // 单状态查询
        const params = new URLSearchParams();
        if (statusFilter) params.set('status', statusFilter);
        if (typeFilter) params.set('media_type', typeFilter);
        params.set('limit', String(PAGE_SIZE));
        params.set('offset', String(currentOffset));
        
        const response = await fetch(`${API_BASE}/api/media/tasks?${params}`);
        const data: TasksListResponse = await response.json();
        
        if (data.success) {
          // 按创建时间倒序排列（最新的在前面）
          const sortedTasks = [...data.tasks].sort((a, b) => {
            return new Date(b.created_at).getTime() - new Date(a.created_at).getTime();
          });
          
          if (append) {
            setTasks(prev => [...prev, ...sortedTasks]);
          } else {
            setTasks(sortedTasks);
          }
          setTotal(data.total);
          setHasMore(currentOffset + sortedTasks.length < data.total);
        }
      }
    } catch (e) {
      setError('获取任务列表失败');
      console.error('获取任务列表失败:', e);
    } finally {
      setLoading(false);
      setLoadingMore(false);
    }
  }, [statusFilter, typeFilter]);

  // 加载更多
  const loadMore = useCallback(() => {
    const newOffset = offset + PAGE_SIZE;
    setOffset(newOffset);
    fetchTasks(true, newOffset);
  }, [offset, fetchTasks]);

  // 获取统计信息
  const fetchStats = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE}/api/media/stats`);
      const data: TasksStatsResponse = await response.json();
      
      if (data.success) {
        setStats(data);
      }
    } catch (e) {
      console.error('获取统计信息失败:', e);
    }
  }, []);

  // 刷新数据（重置到第一页）
  const refresh = useCallback(() => {
    fetchTasks(false, 0);
    fetchStats();
  }, [fetchTasks, fetchStats]);

  // 自动刷新
  useEffect(() => {
    if (isExpanded && autoRefresh && refreshInterval > 0) {
      refresh();
      refreshTimerRef.current = setInterval(refresh, refreshInterval);
      
      return () => {
        if (refreshTimerRef.current) {
          clearInterval(refreshTimerRef.current);
        }
      };
    }
  }, [isExpanded, autoRefresh, refreshInterval, refresh]);

  // 手动刷新
  useEffect(() => {
    if (isExpanded) {
      refresh();
    }
  }, [isExpanded, statusFilter, typeFilter]);

  // 取消任务
  const cancelTask = async (taskId: string) => {
    try {
      const response = await fetch(`${API_BASE}/api/media/tasks/${taskId}/cancel`, {
        method: 'POST',
      });
      const data = await response.json();
      
      if (data.success) {
        refresh();
      } else {
        alert(data.error || '取消失败');
      }
    } catch (e) {
      console.error('取消任务失败:', e);
      alert('取消任务失败');
    }
  };

  // 重试任务
  const retryTask = async (taskId: string) => {
    try {
      const response = await fetch(`${API_BASE}/api/queue/tasks/${taskId}/retry`, {
        method: 'POST',
      });
      const data = await response.json();
      
      if (data.success) {
        refresh();
      } else {
        alert(data.error || '重试失败');
      }
    } catch (e) {
      console.error('重试任务失败:', e);
      alert('重试任务失败');
    }
  };

  // 删除任务
  const deleteTask = async (taskId: string) => {
    try {
      const response = await fetch(`${API_BASE}/api/media/tasks/${taskId}`, {
        method: 'DELETE',
      });
      const data = await response.json();
      
      if (data.success) {
        refresh();
      } else {
        alert(data.error || '删除失败');
      }
    } catch (e) {
      console.error('删除任务失败:', e);
      alert('删除任务失败');
    }
  };

  // 折叠状态下只显示图标
  if (!isExpanded) {
    const runningCount = stats?.running_count || 0;
    const queueLength = stats?.queue_length || 0;
    
    return (
      <button
        onClick={() => setIsExpanded(true)}
        className="fixed bottom-28 right-4 z-50 p-2 rounded-full 
                   bg-gray-800/90 hover:bg-gray-700 border border-gray-600
                   text-gray-300 hover:text-white transition-colors shadow-lg"
        title="任务队列监控"
      >
        <ListTodo className="w-5 h-5" />
        {(runningCount > 0 || queueLength > 0) && (
          <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] 
                         bg-amber-500 rounded-full border-2 border-gray-800 
                         text-[10px] font-bold text-white flex items-center justify-center px-1">
            {runningCount + queueLength}
          </span>
        )}
      </button>
    );
  }

  return (
    <div className="fixed bottom-28 right-4 z-50 w-[420px] max-h-[550px] 
                    bg-gray-900/95 backdrop-blur-sm rounded-lg border border-gray-700 
                    shadow-2xl flex flex-col overflow-hidden">
      {/* 头部 */}
      <div className="flex items-center justify-between px-3 py-2 bg-gray-800/80 border-b border-gray-700">
        <div className="flex items-center gap-2">
          <ListTodo className="w-4 h-4 text-amber-400" />
          <span className="text-sm font-medium text-gray-200">任务机列表</span>
          {stats && (
            <span className="flex items-center gap-1 text-xs text-gray-400">
              <span className="text-amber-400">{stats.queue_length}</span> 排队
              <span className="mx-1">·</span>
              <span className="text-blue-400">{stats.running_count}</span> 运行
            </span>
          )}
        </div>
        <div className="flex items-center gap-1">
          {/* 手动刷新 */}
          <button
            onClick={refresh}
            disabled={loading}
            className="p-1 rounded hover:bg-gray-700 text-gray-400 hover:text-white transition-colors"
            title="刷新"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          </button>
          {/* 关闭 */}
          <button
            onClick={() => setIsExpanded(false)}
            className="p-1 rounded hover:bg-gray-700 text-gray-400 hover:text-white"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* 标签页 */}
      <div className="flex border-b border-gray-700">
        {(['list', 'stats'] as const).map(tab => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`flex-1 px-3 py-1.5 text-xs font-medium transition-colors
                       ${activeTab === tab 
                         ? 'text-amber-400 bg-amber-500/10 border-b-2 border-amber-400' 
                         : 'text-gray-400 hover:text-gray-200 hover:bg-gray-800/50'}`}
          >
            {tab === 'list' && `任务列表 (${total})`}
            {tab === 'stats' && '统计信息'}
          </button>
        ))}
      </div>

      {/* 内容区 */}
      <div className="flex-1 overflow-auto min-h-[250px] max-h-[400px]">
        {/* 任务列表 */}
        {activeTab === 'list' && (
          <div className="flex flex-col h-full">
            {/* 筛选栏 */}
            <div className="flex items-center gap-2 px-2 py-2 bg-gray-800/30 border-b border-gray-700/50">
              <Filter className="w-3.5 h-3.5 text-gray-500" />
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value as StatusFilter)}
                className="flex-1 px-2 py-1 text-xs bg-gray-800 border border-gray-600 
                           rounded text-gray-200 focus:border-amber-500 focus:outline-none"
              >
                <option value="active">活跃任务</option>
                <option value="">全部状态</option>
                <option value="pending">待处理</option>
                <option value="queued">排队中</option>
                <option value="running">运行中</option>
                <option value="completed">已完成</option>
                <option value="failed">失败</option>
                <option value="cancelled">已取消</option>
              </select>
              <select
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value as TypeFilter)}
                className="flex-1 px-2 py-1 text-xs bg-gray-800 border border-gray-600 
                           rounded text-gray-200 focus:border-amber-500 focus:outline-none"
              >
                <option value="">全部类型</option>
                <option value="image">图片</option>
                <option value="video">视频</option>
                <option value="audio">音频</option>
              </select>
            </div>

            {/* 任务列表 */}
            <div className="flex-1 overflow-auto p-2 space-y-1">
              {error && (
                <div className="text-center text-red-400 text-xs py-4">
                  {error}
                </div>
              )}
              {!error && tasks.length === 0 && !loading && (
                <div className="text-center text-gray-500 text-xs py-8">
                  暂无任务
                </div>
              )}
              {tasks.map(task => (
                <TaskItem 
                  key={task.id} 
                  task={task} 
                  onCancel={() => cancelTask(task.id)}
                  onRetry={() => retryTask(task.id)}
                  onDelete={() => deleteTask(task.id)}
                />
              ))}
              
              {/* 加载更多按钮 */}
              {hasMore && !loading && (
                <div className="pt-2 pb-1">
                  <button
                    onClick={loadMore}
                    disabled={loadingMore}
                    className="w-full py-2 text-xs text-gray-400 hover:text-amber-400 
                               bg-gray-800/50 hover:bg-gray-700/50 rounded border border-gray-700/50
                               transition-colors flex items-center justify-center gap-1.5"
                  >
                    {loadingMore ? (
                      <>
                        <Loader2 className="w-3 h-3 animate-spin" />
                        加载中...
                      </>
                    ) : (
                      <>
                        <ChevronDown className="w-3 h-3" />
                        加载更多 ({tasks.length}/{total})
                      </>
                    )}
                  </button>
                </div>
              )}
              
              {/* 加载中状态 */}
              {loading && tasks.length === 0 && (
                <div className="flex items-center justify-center py-8 text-gray-500 text-xs">
                  <Loader2 className="w-4 h-4 animate-spin mr-2" />
                  加载中...
                </div>
              )}
            </div>
          </div>
        )}

        {/* 统计信息 */}
        {activeTab === 'stats' && stats && (
          <div className="p-3 space-y-4">
            {/* 队列概览 */}
            <div className="grid grid-cols-2 gap-2">
              <StatCard label="排队中" value={stats.queue_length} color="amber" />
              <StatCard label="运行中" value={stats.running_count} color="blue" />
            </div>

            {/* 按状态统计 */}
            <div>
              <div className="text-xs font-medium text-gray-500 mb-2">按状态</div>
              <div className="grid grid-cols-3 gap-1.5">
                {Object.entries(stats.by_status).map(([status, count]) => (
                  <div key={status} className="flex items-center justify-between px-2 py-1.5 
                                               bg-gray-800/50 rounded text-xs">
                    <span className="text-gray-400">{getStatusLabel(status)}</span>
                    <span className={`font-medium ${getStatusColor(status)}`}>{count}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* 按类型统计 */}
            <div>
              <div className="text-xs font-medium text-gray-500 mb-2">按类型</div>
              <div className="grid grid-cols-3 gap-1.5">
                {Object.entries(stats.by_type).map(([type, count]) => (
                  <div key={type} className="flex items-center gap-1.5 px-2 py-1.5 
                                             bg-gray-800/50 rounded text-xs">
                    {getTypeIcon(type)}
                    <span className="text-gray-400">{type}</span>
                    <span className="ml-auto font-medium text-gray-200">{count}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* 今日统计 */}
            <div>
              <div className="text-xs font-medium text-gray-500 mb-2">今日统计</div>
              <div className="grid grid-cols-3 gap-1.5">
                <div className="flex items-center justify-between px-2 py-1.5 bg-gray-800/50 rounded text-xs">
                  <span className="text-gray-400">提交</span>
                  <span className="font-medium text-gray-200">{stats.today.submitted}</span>
                </div>
                <div className="flex items-center justify-between px-2 py-1.5 bg-gray-800/50 rounded text-xs">
                  <span className="text-gray-400">完成</span>
                  <span className="font-medium text-emerald-400">{stats.today.completed}</span>
                </div>
                <div className="flex items-center justify-between px-2 py-1.5 bg-gray-800/50 rounded text-xs">
                  <span className="text-gray-400">失败</span>
                  <span className="font-medium text-red-400">{stats.today.failed}</span>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// ============================================================================
//                              子组件
// ============================================================================

// 工具函数：将 UTC 时间字符串转换为本地时间对象
function parseUTCTime(dateStr?: string): Date | null {
  if (!dateStr) return null;
  // 后端返回的是 UTC 时间（不带 Z 后缀），需要手动加上 Z 标识为 UTC
  const utcStr = dateStr.endsWith('Z') ? dateStr : dateStr + 'Z';
  return new Date(utcStr);
}

// 任务项组件
function TaskItem({ 
  task, 
  onCancel, 
  onRetry,
  onDelete,
}: { 
  task: Task; 
  onCancel: () => void; 
  onRetry: () => void;
  onDelete: () => void;
}) {
  const [isExpanded, setIsExpanded] = useState(false);

  const formatTime = (dateStr?: string) => {
    const date = parseUTCTime(dateStr);
    if (!date) return '-';
    // 使用中国时区显示
    return date.toLocaleTimeString('zh-CN', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      timeZone: 'Asia/Shanghai',
    });
  };

  const canCancel = ['pending', 'queued', 'running'].includes(task.status);
  const canRetry = task.status === 'failed';
  const canDelete = ['completed', 'cancelled', 'failed'].includes(task.status);

  return (
    <div className="bg-gray-800/50 rounded border border-gray-700/50 overflow-hidden">
      <div className="flex items-center">
        <button
          onClick={() => setIsExpanded(!isExpanded)}
          className="flex-1 flex items-center gap-2 px-2 py-1.5 text-left hover:bg-gray-700/30"
        >
          {/* 类型图标 */}
          <span className="text-gray-400">
            {getTypeIcon(task.task_type)}
          </span>
          
          {/* 状态徽章 */}
          <StatusBadge status={task.status} />
          
          {/* 任务 ID（截断） */}
          <span className="text-xs text-gray-400 font-mono truncate max-w-[80px]">
            {task.id.slice(0, 8)}
          </span>
          
          {/* 实体信息 */}
          {task.entity_type && (
            <span className="text-xs text-gray-500">
              {task.entity_type}#{task.entity_id}
            </span>
          )}
          
          {/* 时间 */}
          <span className="text-xs text-gray-500 ml-auto">
            {formatTime(task.created_at)}
          </span>
          
          {/* 展开图标 */}
          {isExpanded ? (
            <ChevronUp className="w-3 h-3 text-gray-500" />
          ) : (
            <ChevronDown className="w-3 h-3 text-gray-500" />
          )}
        </button>
        
        {/* 快捷操作按钮 - 不需要展开就能操作 */}
        {canCancel && (
          <button
            onClick={(e) => {
              e.stopPropagation();
              onCancel();
            }}
            className="px-2 py-1.5 text-red-400 hover:text-red-300 hover:bg-red-500/20 
                       transition-colors"
            title="取消任务"
          >
            <XCircle className="w-4 h-4" />
          </button>
        )}
        {canRetry && (
          <button
            onClick={(e) => {
              e.stopPropagation();
              onRetry();
            }}
            className="px-2 py-1.5 text-amber-400 hover:text-amber-300 hover:bg-amber-500/20 
                       transition-colors"
            title="重试任务"
          >
            <RotateCcw className="w-4 h-4" />
          </button>
        )}
        {canDelete && (
          <button
            onClick={(e) => {
              e.stopPropagation();
              onDelete();
            }}
            className="px-2 py-1.5 text-gray-400 hover:text-red-300 hover:bg-red-500/20 
                       transition-colors"
            title="删除任务"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        )}
      </div>

      {isExpanded && (
        <div className="px-2 py-2 border-t border-gray-700/50 bg-gray-900/50 space-y-2">
          {/* 详细信息 */}
          <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
            <div className="flex justify-between">
              <span className="text-gray-500">任务ID:</span>
              <span className="text-gray-300 font-mono text-[10px]">{task.id}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-500">类型:</span>
              <span className="text-gray-300">{task.task_type}/{task.task_subtype || '-'}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-500">优先级:</span>
              <span className="text-gray-300">{task.priority}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-gray-500">重试次数:</span>
              <span className="text-gray-300">{task.retry_count}</span>
            </div>
            {task.started_at && (
              <div className="flex justify-between">
                <span className="text-gray-500">开始时间:</span>
                <span className="text-gray-300">{formatTime(task.started_at)}</span>
              </div>
            )}
            {task.completed_at && (
              <div className="flex justify-between">
                <span className="text-gray-500">完成时间:</span>
                <span className="text-gray-300">{formatTime(task.completed_at)}</span>
              </div>
            )}
          </div>

          {/* 输入参数 */}
          {task.input_params && (
            <ParamsDisplay label="输入参数" params={task.input_params} />
          )}

          {/* 输出结果 */}
          {task.output_result && (
            <ParamsDisplay label="输出结果" params={task.output_result} isOutput />
          )}

          {/* 错误信息 */}
          {task.error_message && (
            <div className="text-xs text-red-400 bg-red-500/10 px-2 py-1 rounded">
              {task.error_message}
            </div>
          )}

          {/* 操作按钮 */}
          <div className="flex gap-2 pt-1">
            {canCancel && (
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  onCancel();
                }}
                className="flex items-center gap-1 px-2 py-1 text-xs 
                         bg-red-500/20 hover:bg-red-500/30 text-red-400 
                         rounded transition-colors"
              >
                <XCircle className="w-3 h-3" />
                取消
              </button>
            )}
            {canRetry && (
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  onRetry();
                }}
                className="flex items-center gap-1 px-2 py-1 text-xs 
                         bg-amber-500/20 hover:bg-amber-500/30 text-amber-400 
                         rounded transition-colors"
              >
                <RotateCcw className="w-3 h-3" />
                重试
              </button>
            )}
            {canDelete && (
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  onDelete();
                }}
                className="flex items-center gap-1 px-2 py-1 text-xs 
                         bg-gray-500/20 hover:bg-red-500/30 text-gray-400 hover:text-red-400
                         rounded transition-colors"
              >
                <Trash2 className="w-3 h-3" />
                删除
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

// 状态徽章
function StatusBadge({ status }: { status: string }) {
  const config: Record<string, { icon: React.ReactNode; color: string; bg: string }> = {
    pending: { 
      icon: <Clock className="w-3 h-3" />, 
      color: 'text-gray-400', 
      bg: 'bg-gray-500/20' 
    },
    queued: { 
      icon: <Clock className="w-3 h-3" />, 
      color: 'text-amber-400', 
      bg: 'bg-amber-500/20' 
    },
    running: { 
      icon: <Loader2 className="w-3 h-3 animate-spin" />, 
      color: 'text-blue-400', 
      bg: 'bg-blue-500/20' 
    },
    completed: { 
      icon: <CheckCircle className="w-3 h-3" />, 
      color: 'text-emerald-400', 
      bg: 'bg-emerald-500/20' 
    },
    failed: { 
      icon: <AlertCircle className="w-3 h-3" />, 
      color: 'text-red-400', 
      bg: 'bg-red-500/20' 
    },
    cancelled: { 
      icon: <XCircle className="w-3 h-3" />, 
      color: 'text-gray-400', 
      bg: 'bg-gray-500/20' 
    },
  };

  const { icon, color, bg } = config[status] || config.pending;

  return (
    <span className={`flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] ${color} ${bg}`}>
      {icon}
      {getStatusLabel(status)}
    </span>
  );
}

// 参数展示组件
function ParamsDisplay({ 
  label, 
  params, 
  isOutput = false 
}: { 
  label: string; 
  params: string | Record<string, unknown>; 
  isOutput?: boolean;
}) {
  const [isExpanded, setIsExpanded] = useState(false);
  
  // 处理 params 可能是对象或字符串的情况
  let parsedParams: Record<string, unknown> | null = null;
  let parseError = false;
  let rawString: string = '';
  
  if (typeof params === 'object' && params !== null) {
    // params 已经是对象
    parsedParams = params as Record<string, unknown>;
    rawString = JSON.stringify(params, null, 2);
  } else if (typeof params === 'string') {
    rawString = params;
    try {
      parsedParams = JSON.parse(params);
    } catch {
      parseError = true;
    }
  } else {
    rawString = String(params);
    parseError = true;
  }
  
  // 过滤掉过长的值（如 base64 图片）用于预览
  const getPreviewValue = (value: unknown): string => {
    if (typeof value === 'string') {
      if (value.startsWith('data:image') || value.startsWith('http')) {
        return value.length > 60 ? value.slice(0, 60) + '...' : value;
      }
      return value.length > 100 ? value.slice(0, 100) + '...' : value;
    }
    if (typeof value === 'object' && value !== null) {
      return JSON.stringify(value).slice(0, 80) + '...';
    }
    return String(value);
  };
  
  // 获取关键参数预览
  const getKeyParams = () => {
    if (!parsedParams) return null;
    
    // 输出结果的关键字段
    if (isOutput) {
      const outputKeys = ['url', 'file_path', 'media_url', 'result', 'output'];
      for (const key of outputKeys) {
        if (parsedParams[key]) {
          return { [key]: getPreviewValue(parsedParams[key]) };
        }
      }
    }
    
    // 输入参数的关键字段
    const inputKeys = ['prompt', 'model', 'provider', 'image_url', 'video_url', 'aspect_ratio', 'duration'];
    const preview: Record<string, string> = {};
    for (const key of inputKeys) {
      if (parsedParams[key]) {
        preview[key] = getPreviewValue(parsedParams[key]);
      }
    }
    return Object.keys(preview).length > 0 ? preview : null;
  };
  
  const keyParams = getKeyParams();
  const bgColor = isOutput ? 'bg-emerald-500/10' : 'bg-blue-500/10';
  const borderColor = isOutput ? 'border-emerald-500/30' : 'border-blue-500/30';
  const labelColor = isOutput ? 'text-emerald-400' : 'text-blue-400';
  
  return (
    <div className={`text-xs rounded border ${borderColor} ${bgColor} overflow-hidden`}>
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-center justify-between px-2 py-1.5 hover:bg-white/5 transition-colors"
      >
        <span className={`font-medium ${labelColor}`}>{label}</span>
        <div className="flex items-center gap-1 text-gray-400">
          {!isExpanded && keyParams && (
            <span className="text-[10px] text-gray-500 max-w-[200px] truncate">
              {Object.entries(keyParams).map(([k, v]) => `${k}: ${v}`).join(', ')}
            </span>
          )}
          {isExpanded ? (
            <ChevronUp className="w-3 h-3" />
          ) : (
            <ChevronDown className="w-3 h-3" />
          )}
        </div>
      </button>
      
      {isExpanded && (
        <div className="px-2 py-1.5 border-t border-gray-700/30 bg-gray-900/50">
          {parseError ? (
            <pre className="text-[10px] text-gray-400 whitespace-pre-wrap break-all font-mono">
              {rawString}
            </pre>
          ) : (
            <div className="space-y-1">
              {parsedParams && Object.entries(parsedParams).map(([key, value]) => (
                <ParamItem key={key} paramKey={key} value={value} />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// 单个参数项
function ParamItem({ paramKey, value }: { paramKey: string; value: unknown }) {
  const [showFull, setShowFull] = useState(false);
  
  // 处理不同类型的值
  const renderValue = () => {
    if (value === null || value === undefined) {
      return <span className="text-gray-500 italic">null</span>;
    }
    
    if (typeof value === 'boolean') {
      return <span className={value ? 'text-emerald-400' : 'text-red-400'}>{String(value)}</span>;
    }
    
    if (typeof value === 'number') {
      return <span className="text-amber-400">{value}</span>;
    }
    
    if (typeof value === 'string') {
      // 检测是否是 URL 或图片
      if (value.startsWith('http')) {
        const isImage = /\.(jpg|jpeg|png|gif|webp)$/i.test(value) || value.includes('replicate.delivery');
        return (
          <a 
            href={value} 
            target="_blank" 
            rel="noopener noreferrer"
            className="text-blue-400 hover:underline break-all"
          >
            {isImage ? '🖼️ ' : '🔗 '}
            {value.length > 60 ? value.slice(0, 60) + '...' : value}
          </a>
        );
      }
      
      // 检测是否是 base64 图片
      if (value.startsWith('data:image')) {
        return (
          <span className="text-gray-400">
            📷 [Base64 图片, {Math.round(value.length / 1024)}KB]
          </span>
        );
      }
      
      // 长文本处理
      if (value.length > 150) {
        return (
          <div>
            <span className="text-gray-300 break-all">
              {showFull ? value : value.slice(0, 150) + '...'}
            </span>
            <button 
              onClick={(e) => { e.stopPropagation(); setShowFull(!showFull); }}
              className="ml-1 text-blue-400 hover:underline"
            >
              {showFull ? '收起' : '展开'}
            </button>
          </div>
        );
      }
      
      return <span className="text-gray-300 break-all">{value}</span>;
    }
    
    if (typeof value === 'object') {
      const jsonStr = JSON.stringify(value, null, 2);
      if (jsonStr.length > 200) {
        return (
          <div>
            <pre className="text-[10px] text-gray-400 whitespace-pre-wrap break-all font-mono">
              {showFull ? jsonStr : jsonStr.slice(0, 200) + '...'}
            </pre>
            <button 
              onClick={(e) => { e.stopPropagation(); setShowFull(!showFull); }}
              className="text-blue-400 hover:underline text-[10px]"
            >
              {showFull ? '收起' : '展开'}
            </button>
          </div>
        );
      }
      return (
        <pre className="text-[10px] text-gray-400 whitespace-pre-wrap break-all font-mono">
          {jsonStr}
        </pre>
      );
    }
    
    return <span className="text-gray-300">{String(value)}</span>;
  };
  
  return (
    <div className="flex gap-2">
      <span className="text-gray-500 shrink-0">{paramKey}:</span>
      <div className="flex-1 min-w-0">{renderValue()}</div>
    </div>
  );
}

// 统计卡片
function StatCard({ label, value, color }: { label: string; value: number; color: string }) {
  const colorClasses: Record<string, string> = {
    amber: 'text-amber-400 bg-amber-500/10 border-amber-500/30',
    blue: 'text-blue-400 bg-blue-500/10 border-blue-500/30',
    emerald: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/30',
    red: 'text-red-400 bg-red-500/10 border-red-500/30',
  };

  return (
    <div className={`flex flex-col items-center px-3 py-2 rounded border ${colorClasses[color]}`}>
      <span className="text-2xl font-bold">{value}</span>
      <span className="text-xs text-gray-400">{label}</span>
    </div>
  );
}

// ============================================================================
//                              工具函数
// ============================================================================

function getStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    pending: '待处理',
    queued: '排队中',
    running: '运行中',
    completed: '已完成',
    failed: '失败',
    cancelled: '已取消',
  };
  return labels[status] || status;
}

function getStatusColor(status: string): string {
  const colors: Record<string, string> = {
    pending: 'text-gray-400',
    queued: 'text-amber-400',
    running: 'text-blue-400',
    completed: 'text-emerald-400',
    failed: 'text-red-400',
    cancelled: 'text-gray-400',
  };
  return colors[status] || 'text-gray-400';
}

function getTypeIcon(type: string): React.ReactNode {
  switch (type) {
    case 'image':
      return <Image className="w-3.5 h-3.5" />;
    case 'video':
      return <Video className="w-3.5 h-3.5" />;
    case 'audio':
      return <Music className="w-3.5 h-3.5" />;
    default:
      return <ListTodo className="w-3.5 h-3.5" />;
  }
}

export default TaskQueueMonitor;
