/**
 * 执行记录详情页面
 * 
 * 展示小说分析执行记录的详细信息，支持：
 * - 查看各阶段完成状态
 * - 查看阶段结果数据
 * - 恢复中断的执行
 * - 删除执行记录
 */
import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ArrowLeft,
  RefreshCw,
  Trash2,
  Play,
  CheckCircle2,
  Circle,
  Clock,
  AlertCircle,
  FileText,
  ChevronDown,
  ChevronRight,
  Loader2,
} from 'lucide-react';
import { api } from '@/services/api';
import type { ExecutionRecordDetail } from '@/types/novelAnalyzer';

// 阶段信息映射
const PHASE_INFO: Record<string, { label: string; icon: string; description: string }> = {
  phase1: { label: '故事梗概与风格', icon: '📖', description: '提取标题、类型、摘要和美术风格' },
  phase2: { label: '实体提取', icon: '👤', description: '提取角色和场景信息' },
  phase3: { label: '结果聚合', icon: '📦', description: '整合分析结果' },
  phase4: { label: '分镜生成', icon: '🎬', description: '生成分镜脚本' },
};

export default function ExecutionDetailPage() {
  const navigate = useNavigate();
  const { executionId } = useParams<{ executionId: string }>();
  const [detail, setDetail] = useState<ExecutionRecordDetail | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string>('');
  const [isDeleting, setIsDeleting] = useState(false);
  const [isResuming, setIsResuming] = useState(false);
  const [expandedPhases, setExpandedPhases] = useState<Set<string>>(new Set());
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);

  // 加载详情
  const loadDetail = useCallback(async () => {
    if (!executionId) return;

    setIsLoading(true);
    setError('');
    try {
      const response = await api.getCheckpointDetail(executionId);
      if (response.success && response.data) {
        setDetail(response.data);
      } else {
        setError(response.message || '加载失败');
      }
    } catch (err) {
      setError((err as Error).message || '加载失败');
    } finally {
      setIsLoading(false);
    }
  }, [executionId]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  // 恢复执行
  const handleResume = async () => {
    if (!executionId) return;

    setIsResuming(true);
    try {
      const response = await api.resumeCheckpoint({ execution_id: executionId });
      if (response.success && response.task_id) {
        // 跳转到小说分析页面，携带任务ID
        navigate(`/novel-analyzer?task_id=${response.task_id}`);
      } else {
        alert(response.message || '恢复失败');
      }
    } catch (err) {
      alert((err as Error).message || '恢复失败');
    } finally {
      setIsResuming(false);
    }
  };

  // 删除执行记录
  const handleDelete = async () => {
    if (!executionId) return;

    setIsDeleting(true);
    try {
      const response = await api.deleteCheckpoint(executionId);
      if (response.success) {
        navigate('/');
      } else {
        alert(response.message || '删除失败');
      }
    } catch (err) {
      alert((err as Error).message || '删除失败');
    } finally {
      setIsDeleting(false);
      setShowDeleteConfirm(false);
    }
  };

  // 切换阶段展开状态
  const togglePhase = (phase: string) => {
    setExpandedPhases((prev) => {
      const next = new Set(prev);
      if (next.has(phase)) {
        next.delete(phase);
      } else {
        next.add(phase);
      }
      return next;
    });
  };

  // 获取阶段状态
  const getPhaseStatus = (phase: string): 'completed' | 'current' | 'pending' => {
    if (!detail) return 'pending';
    if (detail.completed_phases.includes(phase)) return 'completed';
    if (detail.current_phase === phase) return 'current';
    return 'pending';
  };

  // 格式化时间
  const formatTime = (timeStr: string) => {
    try {
      const date = new Date(timeStr);
      return date.toLocaleString('zh-CN', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
      });
    } catch {
      return timeStr;
    }
  };

  // 从文件路径提取文件名
  const getFileName = (path?: string) => {
    if (!path) return '未知来源';
    const parts = path.split(/[/\\]/);
    return parts[parts.length - 1] || path;
  };

  if (isLoading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950 flex items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
          <span className="text-white/60">加载中...</span>
        </div>
      </div>
    );
  }

  if (error || !detail) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950 flex items-center justify-center">
        <div className="text-center">
          <AlertCircle className="w-12 h-12 text-red-400 mx-auto mb-4" />
          <h2 className="text-xl font-bold text-white mb-2">加载失败</h2>
          <p className="text-white/50 mb-4">{error || '执行记录不存在'}</p>
          <button
            onClick={() => navigate('/')}
            className="px-4 py-2 bg-white/10 hover:bg-white/20 text-white rounded-lg transition-colors"
          >
            返回首页
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950">
      {/* Header */}
      <header className="bg-black/40 backdrop-blur-sm border-b border-white/5 sticky top-0 z-10">
        <div className="max-w-5xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <button
                onClick={() => navigate('/')}
                className="p-2 text-white/50 hover:text-white hover:bg-white/10 rounded-lg transition-all"
              >
                <ArrowLeft size={20} />
              </button>
              <div>
                <h1 className="text-lg font-bold text-white flex items-center gap-2">
                  <FileText size={20} className="text-cyan-400" />
                  执行记录详情
                </h1>
                <p className="text-xs text-white/40 mt-0.5 font-mono">
                  {executionId?.slice(0, 8)}...
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={loadDetail}
                className="p-2 text-white/50 hover:text-white hover:bg-white/10 rounded-lg transition-all"
                title="刷新"
              >
                <RefreshCw size={18} />
              </button>

              {!detail.is_completed && !detail.error && (
                <button
                  onClick={handleResume}
                  disabled={isResuming}
                  className="flex items-center gap-2 px-4 py-2 bg-gradient-to-r from-cyan-500 to-emerald-500 
                           hover:from-cyan-400 hover:to-emerald-400 text-white text-sm font-medium 
                           rounded-lg transition-all disabled:opacity-50"
                >
                  {isResuming ? (
                    <Loader2 size={16} className="animate-spin" />
                  ) : (
                    <Play size={16} />
                  )}
                  恢复执行
                </button>
              )}

              <button
                onClick={() => setShowDeleteConfirm(true)}
                className="p-2 text-red-400/70 hover:text-red-400 hover:bg-red-500/10 rounded-lg transition-all"
                title="删除"
              >
                <Trash2 size={18} />
              </button>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-5xl mx-auto px-6 py-8 space-y-6">
        {/* 基本信息卡片 */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="bg-white/[0.03] border border-white/[0.06] rounded-xl p-6"
        >
          <h2 className="text-sm font-medium text-white/60 mb-4">基本信息</h2>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-6">
            <div>
              <div className="text-xs text-white/40 mb-1">来源文件</div>
              <div className="text-sm text-white truncate" title={detail.source_file}>
                {getFileName(detail.source_file)}
              </div>
            </div>
            <div>
              <div className="text-xs text-white/40 mb-1">状态</div>
              <div className="flex items-center gap-2">
                {detail.is_completed ? (
                  <>
                    <CheckCircle2 size={14} className="text-emerald-400" />
                    <span className="text-sm text-emerald-400">已完成</span>
                  </>
                ) : detail.error ? (
                  <>
                    <AlertCircle size={14} className="text-red-400" />
                    <span className="text-sm text-red-400">失败</span>
                  </>
                ) : (
                  <>
                    <Clock size={14} className="text-amber-400" />
                    <span className="text-sm text-amber-400">进行中</span>
                  </>
                )}
              </div>
            </div>
            <div>
              <div className="text-xs text-white/40 mb-1">创建时间</div>
              <div className="text-sm text-white">{formatTime(detail.created_at)}</div>
            </div>
            <div>
              <div className="text-xs text-white/40 mb-1">更新时间</div>
              <div className="text-sm text-white">{formatTime(detail.updated_at)}</div>
            </div>
          </div>

          {detail.error && (
            <div className="mt-4 p-3 bg-red-500/10 border border-red-500/20 rounded-lg">
              <div className="text-xs text-red-400/80 mb-1">错误信息</div>
              <div className="text-sm text-red-400">{detail.error}</div>
            </div>
          )}
        </motion.div>

        {/* 阶段进度 */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 }}
          className="bg-white/[0.03] border border-white/[0.06] rounded-xl p-6"
        >
          <h2 className="text-sm font-medium text-white/60 mb-4">执行阶段</h2>
          <div className="space-y-2">
            {Object.entries(PHASE_INFO).map(([phase, info], index) => {
              const status = getPhaseStatus(phase);
              const hasResult = detail.phase_results && Object.keys(detail.phase_results).some(
                key => key.startsWith(phase)
              );
              const isExpanded = expandedPhases.has(phase);

              return (
                <div key={phase}>
                  <button
                    onClick={() => hasResult && togglePhase(phase)}
                    disabled={!hasResult}
                    className={`w-full flex items-center gap-4 p-4 rounded-lg transition-all
                              ${hasResult ? 'hover:bg-white/[0.03] cursor-pointer' : 'cursor-default'}
                              ${isExpanded ? 'bg-white/[0.03]' : ''}`}
                  >
                    {/* 状态图标 */}
                    <div className="flex-shrink-0">
                      {status === 'completed' ? (
                        <CheckCircle2 size={20} className="text-emerald-400" />
                      ) : status === 'current' ? (
                        <Loader2 size={20} className="text-amber-400 animate-spin" />
                      ) : (
                        <Circle size={20} className="text-white/20" />
                      )}
                    </div>

                    {/* 阶段信息 */}
                    <div className="flex-1 text-left">
                      <div className="flex items-center gap-2">
                        <span className="text-lg">{info.icon}</span>
                        <span className={`text-sm font-medium ${
                          status === 'completed' ? 'text-white' : 
                          status === 'current' ? 'text-amber-400' : 'text-white/40'
                        }`}>
                          {info.label}
                        </span>
                        {status === 'completed' && (
                          <span className="px-2 py-0.5 text-[10px] bg-emerald-500/20 text-emerald-400 rounded-full">
                            完成
                          </span>
                        )}
                      </div>
                      <div className="text-xs text-white/40 mt-0.5">{info.description}</div>
                    </div>

                    {/* 展开图标 */}
                    {hasResult && (
                      <div className="text-white/30">
                        {isExpanded ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
                      </div>
                    )}
                  </button>

                  {/* 结果展示 */}
                  <AnimatePresence>
                    {isExpanded && hasResult && (
                      <motion.div
                        initial={{ height: 0, opacity: 0 }}
                        animate={{ height: 'auto', opacity: 1 }}
                        exit={{ height: 0, opacity: 0 }}
                        className="overflow-hidden"
                      >
                        <div className="ml-12 mt-2 p-4 bg-black/30 rounded-lg border border-white/[0.06]">
                          <PhaseResultViewer phase={phase} results={detail.phase_results} />
                        </div>
                      </motion.div>
                    )}
                  </AnimatePresence>

                  {/* 连接线 */}
                  {index < Object.keys(PHASE_INFO).length - 1 && (
                    <div className="ml-[29px] h-2 border-l-2 border-white/10" />
                  )}
                </div>
              );
            })}
          </div>
        </motion.div>

        {/* 如果已完成，显示查看结果按钮 */}
        {detail.is_completed && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
            className="flex justify-center pt-4"
          >
            <button
              onClick={() => navigate('/novel-analyzer')}
              className="px-6 py-3 bg-gradient-to-r from-cyan-500 to-emerald-500 
                       hover:from-cyan-400 hover:to-emerald-400 text-white font-medium 
                       rounded-lg shadow-lg shadow-cyan-500/20 transition-all"
            >
              开始新的分析
            </button>
          </motion.div>
        )}
      </main>

      {/* 删除确认弹窗 */}
      <AnimatePresence>
        {showDeleteConfirm && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50"
            onClick={() => setShowDeleteConfirm(false)}
          >
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="bg-[#1e1e22] border border-white/10 rounded-2xl p-6 max-w-md mx-4"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="text-center">
                <div className="w-16 h-16 bg-red-500/10 rounded-full flex items-center justify-center mx-auto mb-4">
                  <Trash2 size={28} className="text-red-400" />
                </div>
                <h3 className="text-lg font-bold text-white mb-2">确认删除</h3>
                <p className="text-white/50 text-sm mb-6">
                  删除后将无法恢复此执行记录，确定要删除吗？
                </p>
                <div className="flex gap-3 justify-center">
                  <button
                    onClick={() => setShowDeleteConfirm(false)}
                    className="px-4 py-2 bg-white/10 hover:bg-white/20 text-white text-sm rounded-lg transition-all"
                  >
                    取消
                  </button>
                  <button
                    onClick={handleDelete}
                    disabled={isDeleting}
                    className="px-4 py-2 bg-red-500 hover:bg-red-400 text-white text-sm rounded-lg 
                             transition-all disabled:opacity-50 flex items-center gap-2"
                  >
                    {isDeleting && <Loader2 size={14} className="animate-spin" />}
                    确认删除
                  </button>
                </div>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// 阶段结果查看器
interface PhaseResultViewerProps {
  phase: string;
  results: Record<string, any>;
}

const PhaseResultViewer: React.FC<PhaseResultViewerProps> = ({ phase, results }) => {
  // 获取该阶段的所有结果
  const phaseResults = Object.entries(results).filter(([key]) => key.startsWith(phase));

  if (phaseResults.length === 0) {
    return <div className="text-white/40 text-sm">暂无数据</div>;
  }

  return (
    <div className="space-y-4">
      {phaseResults.map(([key, value]) => (
        <div key={key}>
          <div className="text-xs text-cyan-400/80 mb-2 font-mono">
            {key.replace(phase + '_', '')}
          </div>
          <pre className="text-xs text-white/60 bg-black/30 p-3 rounded-lg overflow-x-auto max-h-64">
            {JSON.stringify(value, null, 2)}
          </pre>
        </div>
      ))}
    </div>
  );
};

