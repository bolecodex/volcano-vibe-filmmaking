/**
 * ExportVideoModal - 直接导出视频弹窗
 * 
 * 功能：
 * - 配置导出参数（分辨率、帧率）
 * - 显示片段统计
 * - 显示导出进度
 * - 完成后打开文件位置
 */

import React, { useState, useEffect, useCallback, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  X,
  Film,
  Image as ImageIcon,
  Check,
  AlertCircle,
  Loader2,
  FolderOpen,
  Download,
  Monitor,
  Clock,
} from 'lucide-react';
import { api } from '@/services/api';
import { useNotificationContext } from '@/contexts/NotificationContext';

// ============ 类型 ============

interface ExportClipData {
  sourceUrl: string;
  assetType: 'image' | 'video';
  durationSeconds: number;
}

interface ExportVideoModalProps {
  isOpen: boolean;
  onClose: () => void;
  projectId: string;
  clips: ExportClipData[];
  totalDurationMs: number;
}

type ExportState = 'config' | 'exporting' | 'success' | 'error';

// ============ 分辨率选项 ============

const RESOLUTION_OPTIONS = [
  { label: '1080p (1920x1080)', value: '1920x1080' },
  { label: '720p (1280x720)', value: '1280x720' },
  { label: '4K (3840x2160)', value: '3840x2160' },
];

const FPS_OPTIONS = [
  { label: '24 fps', value: 24 },
  { label: '30 fps', value: 30 },
  { label: '60 fps', value: 60 },
];

// ============ 格式化工具 ============

function formatDuration(ms: number): string {
  const totalSeconds = Math.round(ms / 1000);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  if (minutes > 0) {
    return `${minutes}分${seconds}秒`;
  }
  return `${seconds}秒`;
}

// ============ 组件 ============

export default function ExportVideoModal({
  isOpen,
  onClose,
  projectId,
  clips,
  totalDurationMs,
}: ExportVideoModalProps) {
  const [state, setState] = useState<ExportState>('config');
  const [resolution, setResolution] = useState('1920x1080');
  const [fps, setFps] = useState(30);
  const [progress, setProgress] = useState(0);
  const [taskId, setTaskId] = useState('');
  const [outputPath, setOutputPath] = useState('');
  const [errorMessage, setErrorMessage] = useState('');
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  const { subscribe } = useNotificationContext();
  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const startTimeRef = useRef<number>(0);
  const elapsedTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // 统计
  const imageCount = clips.filter(c => c.assetType === 'image').length;
  const videoCount = clips.filter(c => c.assetType === 'video').length;

  // 重置状态
  useEffect(() => {
    if (isOpen) {
      setState('config');
      setProgress(0);
      setTaskId('');
      setOutputPath('');
      setErrorMessage('');
      setElapsedSeconds(0);
    }
    return () => {
      if (pollingRef.current) clearInterval(pollingRef.current);
      if (elapsedTimerRef.current) clearInterval(elapsedTimerRef.current);
    };
  }, [isOpen]);

  // 订阅 SSE 事件
  useEffect(() => {
    if (!taskId) return;

    const unsubProgress = subscribe('export:progress', (payload) => {
      if (payload.task_id === taskId) {
        setProgress(payload.progress || 0);
      }
    });

    const unsubCompleted = subscribe('export:completed', (payload) => {
      if (payload.task_id === taskId) {
        setProgress(100);
        setOutputPath(payload.output_path || '');
        setState('success');
        if (pollingRef.current) clearInterval(pollingRef.current);
        if (elapsedTimerRef.current) clearInterval(elapsedTimerRef.current);
      }
    });

    const unsubFailed = subscribe('export:failed', (payload) => {
      if (payload.task_id === taskId) {
        setErrorMessage(payload.error || '导出失败');
        setState('error');
        if (pollingRef.current) clearInterval(pollingRef.current);
        if (elapsedTimerRef.current) clearInterval(elapsedTimerRef.current);
      }
    });

    return () => {
      unsubProgress();
      unsubCompleted();
      unsubFailed();
    };
  }, [taskId, subscribe]);

  // 轮询作为 SSE 的备份
  const startPolling = useCallback((tid: string) => {
    pollingRef.current = setInterval(async () => {
      try {
        const status = await api.getExportStatus(tid);
        setProgress(status.progress);
        if (status.status === 'completed') {
          setOutputPath(status.output_path || '');
          setState('success');
          if (pollingRef.current) clearInterval(pollingRef.current);
          if (elapsedTimerRef.current) clearInterval(elapsedTimerRef.current);
        } else if (status.status === 'failed') {
          setErrorMessage(status.error_message || '导出失败');
          setState('error');
          if (pollingRef.current) clearInterval(pollingRef.current);
          if (elapsedTimerRef.current) clearInterval(elapsedTimerRef.current);
        }
      } catch {
        // 忽略轮询错误
      }
    }, 2000);
  }, []);

  // 开始导出
  const handleExport = async () => {
    setState('exporting');
    setProgress(0);
    startTimeRef.current = Date.now();

    // 计时器
    elapsedTimerRef.current = setInterval(() => {
      setElapsedSeconds(Math.floor((Date.now() - startTimeRef.current) / 1000));
    }, 1000);

    try {
      const exportClips = clips.map(clip => ({
        source_path: clip.sourceUrl,
        asset_type: clip.assetType,
        duration_seconds: clip.durationSeconds,
      }));

      const result = await api.exportVideo({
        project_id: projectId,
        clips: exportClips,
        resolution,
        fps,
      });

      if (result.success) {
        setTaskId(result.task_id);
        startPolling(result.task_id);
      } else {
        setErrorMessage('提交导出任务失败');
        setState('error');
        if (elapsedTimerRef.current) clearInterval(elapsedTimerRef.current);
      }
    } catch (err: any) {
      setErrorMessage(err?.response?.data?.detail || err?.message || '导出失败');
      setState('error');
      if (elapsedTimerRef.current) clearInterval(elapsedTimerRef.current);
    }
  };

  // 打开文件位置
  const handleOpenFolder = () => {
    if (outputPath && window.electron?.shell?.showItemInFolder) {
      window.electron.shell.showItemInFolder(outputPath);
    }
  };

  if (!isOpen) return null;

  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          className="fixed inset-0 z-50 flex items-center justify-center"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
        >
          {/* 遮罩 */}
          <div className="absolute inset-0 bg-black/60" onClick={state === 'exporting' ? undefined : onClose} />
          
          {/* 弹窗 */}
          <motion.div
            className="relative w-[480px] bg-[#1a1a24] rounded-2xl border border-white/[0.08] shadow-2xl overflow-hidden"
            initial={{ scale: 0.95, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.95, opacity: 0 }}
          >
            {/* 顶部标题栏 */}
            <div className="flex items-center justify-between px-5 py-4 border-b border-white/[0.06]">
              <div className="flex items-center gap-2">
                <Film size={18} className="text-violet-400" />
                <span className="text-sm font-medium text-white/90">导出视频</span>
              </div>
              {state !== 'exporting' && (
                <button
                  onClick={onClose}
                  className="p-1 rounded-lg hover:bg-white/[0.06] text-white/40 hover:text-white/70 transition-colors"
                >
                  <X size={16} />
                </button>
              )}
            </div>

            {/* 内容区域 */}
            <div className="px-5 py-4">

              {/* === 配置状态 === */}
              {state === 'config' && (
                <div className="space-y-4">
                  {/* 片段统计 */}
                  <div className="flex items-center gap-4 p-3 rounded-xl bg-white/[0.03] border border-white/[0.06]">
                    <div className="flex items-center gap-1.5 text-xs text-white/50">
                      <ImageIcon size={13} className="text-blue-400" />
                      <span>{imageCount} 张图片</span>
                    </div>
                    <div className="flex items-center gap-1.5 text-xs text-white/50">
                      <Film size={13} className="text-green-400" />
                      <span>{videoCount} 个视频</span>
                    </div>
                    <div className="flex items-center gap-1.5 text-xs text-white/50">
                      <Clock size={13} className="text-amber-400" />
                      <span>总时长 {formatDuration(totalDurationMs)}</span>
                    </div>
                  </div>

                  {/* 分辨率 */}
                  <div>
                    <label className="block text-xs text-white/50 mb-2">输出分辨率</label>
                    <div className="grid grid-cols-3 gap-2">
                      {RESOLUTION_OPTIONS.map(opt => (
                        <button
                          key={opt.value}
                          onClick={() => setResolution(opt.value)}
                          className={`px-3 py-2 rounded-lg text-xs font-medium transition-colors border ${
                            resolution === opt.value
                              ? 'bg-violet-500/20 border-violet-500/40 text-violet-300'
                              : 'bg-white/[0.03] border-white/[0.06] text-white/50 hover:bg-white/[0.06]'
                          }`}
                        >
                          {opt.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* 帧率 */}
                  <div>
                    <label className="block text-xs text-white/50 mb-2">帧率</label>
                    <div className="grid grid-cols-3 gap-2">
                      {FPS_OPTIONS.map(opt => (
                        <button
                          key={opt.value}
                          onClick={() => setFps(opt.value)}
                          className={`px-3 py-2 rounded-lg text-xs font-medium transition-colors border ${
                            fps === opt.value
                              ? 'bg-violet-500/20 border-violet-500/40 text-violet-300'
                              : 'bg-white/[0.03] border-white/[0.06] text-white/50 hover:bg-white/[0.06]'
                          }`}
                        >
                          {opt.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* 导出按钮 */}
                  <button
                    onClick={handleExport}
                    disabled={clips.length === 0}
                    className="w-full py-2.5 rounded-xl bg-violet-500 hover:bg-violet-600 text-white text-sm font-medium
                             transition-colors disabled:opacity-50 disabled:cursor-not-allowed
                             flex items-center justify-center gap-2"
                  >
                    <Download size={15} />
                    开始导出 ({clips.length} 个片段)
                  </button>
                </div>
              )}

              {/* === 导出中 === */}
              {state === 'exporting' && (
                <div className="space-y-4 py-2">
                  <div className="text-center">
                    <Loader2 size={32} className="text-violet-400 animate-spin mx-auto mb-3" />
                    <p className="text-sm text-white/70 mb-1">正在导出视频...</p>
                    <p className="text-xs text-white/40">
                      {progress > 0 && progress < 80
                        ? `正在处理片段 (${progress}%)`
                        : progress >= 80 && progress < 95
                        ? '正在拼接视频...'
                        : progress >= 95
                        ? '即将完成...'
                        : '准备中...'}
                    </p>
                  </div>

                  {/* 进度条 */}
                  <div className="w-full bg-white/[0.06] rounded-full h-2 overflow-hidden">
                    <motion.div
                      className="h-full bg-gradient-to-r from-violet-500 to-fuchsia-500 rounded-full"
                      initial={{ width: 0 }}
                      animate={{ width: `${progress}%` }}
                      transition={{ duration: 0.3 }}
                    />
                  </div>

                  <div className="flex items-center justify-between text-xs text-white/40">
                    <span>{progress}%</span>
                    <span>已耗时 {elapsedSeconds}秒</span>
                  </div>
                </div>
              )}

              {/* === 成功 === */}
              {state === 'success' && (
                <div className="space-y-4 py-2">
                  <div className="text-center">
                    <div className="w-12 h-12 rounded-full bg-green-500/20 flex items-center justify-center mx-auto mb-3">
                      <Check size={24} className="text-green-400" />
                    </div>
                    <p className="text-sm text-white/80 font-medium mb-1">导出完成!</p>
                    <p className="text-xs text-white/40">
                      耗时 {elapsedSeconds}秒，共 {clips.length} 个片段
                    </p>
                  </div>

                  {/* 输出路径 */}
                  {outputPath && (
                    <div className="p-3 rounded-xl bg-white/[0.03] border border-white/[0.06]">
                      <p className="text-[10px] text-white/30 mb-1">输出文件</p>
                      <p className="text-xs text-white/60 break-all leading-relaxed">{outputPath}</p>
                    </div>
                  )}

                  <div className="flex gap-2">
                    {outputPath && (
                      <button
                        onClick={handleOpenFolder}
                        className="flex-1 py-2.5 rounded-xl bg-violet-500/20 text-violet-300 text-sm font-medium
                                 hover:bg-violet-500/30 transition-colors flex items-center justify-center gap-2"
                      >
                        <FolderOpen size={15} />
                        打开文件位置
                      </button>
                    )}
                    <button
                      onClick={onClose}
                      className="flex-1 py-2.5 rounded-xl bg-white/[0.06] text-white/60 text-sm font-medium
                               hover:bg-white/[0.08] transition-colors"
                    >
                      关闭
                    </button>
                  </div>
                </div>
              )}

              {/* === 错误 === */}
              {state === 'error' && (
                <div className="space-y-4 py-2">
                  <div className="text-center">
                    <div className="w-12 h-12 rounded-full bg-red-500/20 flex items-center justify-center mx-auto mb-3">
                      <AlertCircle size={24} className="text-red-400" />
                    </div>
                    <p className="text-sm text-white/80 font-medium mb-1">导出失败</p>
                    <p className="text-xs text-red-400/80">{errorMessage}</p>
                  </div>

                  <div className="flex gap-2">
                    <button
                      onClick={() => setState('config')}
                      className="flex-1 py-2.5 rounded-xl bg-violet-500/20 text-violet-300 text-sm font-medium
                               hover:bg-violet-500/30 transition-colors"
                    >
                      重试
                    </button>
                    <button
                      onClick={onClose}
                      className="flex-1 py-2.5 rounded-xl bg-white/[0.06] text-white/60 text-sm font-medium
                               hover:bg-white/[0.08] transition-colors"
                    >
                      关闭
                    </button>
                  </div>
                </div>
              )}
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
