/**
 * 阶段三：合成进度组件
 */

import { useMemo } from 'react';
import { motion } from 'framer-motion';
import { Loader2, Check, Clock } from 'lucide-react';
import type { StreamingLog } from '../../types/tts';

interface SynthesisProgressProps {
  logs: StreamingLog[];
  total: number;
}

export default function SynthesisProgress({ logs, total }: SynthesisProgressProps) {
  // 计算进度
  const progress = useMemo(() => {
    const progressLogs = logs.filter(l => l.type === 'progress');
    if (progressLogs.length === 0) return 0;
    
    const lastLog = progressLogs[progressLogs.length - 1];
    const match = lastLog.message.match(/(\d+)\/(\d+)/);
    if (match) {
      return Math.round((parseInt(match[1]) / parseInt(match[2])) * 100);
    }
    return 0;
  }, [logs]);

  const completed = useMemo(() => {
    const progressLogs = logs.filter(l => l.type === 'progress');
    if (progressLogs.length === 0) return 0;
    
    const lastLog = progressLogs[progressLogs.length - 1];
    const match = lastLog.message.match(/(\d+)\/(\d+)/);
    if (match) {
      return parseInt(match[1]);
    }
    return 0;
  }, [logs]);

  return (
    <div className="max-w-2xl mx-auto">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="bg-white/[0.02] rounded-2xl border border-white/5 p-8"
      >
        {/* 标题 */}
        <div className="text-center mb-8">
          <motion.div
            animate={{ rotate: 360 }}
            transition={{ duration: 2, repeat: Infinity, ease: 'linear' }}
            className="w-16 h-16 rounded-2xl bg-gradient-to-br from-pink-500/20 to-rose-500/20 
                      flex items-center justify-center mx-auto mb-4"
          >
            <Loader2 size={28} className="text-pink-400" />
          </motion.div>
          <h2 className="text-xl font-semibold text-white mb-2">正在合成语音</h2>
          <p className="text-sm text-gray-500">
            请耐心等待，合成完成后将自动显示结果
          </p>
        </div>

        {/* 进度条 */}
        <div className="mb-8">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-gray-400">合成进度</span>
            <span className="text-sm text-pink-400">{progress}%</span>
          </div>
          <div className="h-3 bg-white/5 rounded-full overflow-hidden">
            <motion.div
              initial={{ width: 0 }}
              animate={{ width: `${progress}%` }}
              className="h-full bg-gradient-to-r from-pink-500 to-rose-500 rounded-full"
            />
          </div>
          <div className="flex items-center justify-between mt-2">
            <span className="text-xs text-gray-600">
              {completed} / {total} 条
            </span>
            <span className="text-xs text-gray-600 flex items-center gap-1">
              <Clock size={12} />
              预计剩余 {Math.ceil((total - completed) * 2)} 秒
            </span>
          </div>
        </div>

        {/* 详细日志 */}
        <div className="bg-white/[0.02] rounded-xl border border-white/5 p-4 max-h-60 overflow-auto">
          <div className="space-y-2">
            {logs.slice(-10).map((log) => (
              <div
                key={log.id}
                className={`text-sm flex items-start gap-2 ${
                  log.type === 'success'
                    ? 'text-emerald-400'
                    : log.type === 'error'
                    ? 'text-red-400'
                    : log.type === 'progress'
                    ? 'text-blue-400'
                    : 'text-gray-400'
                }`}
              >
                <span className="flex-shrink-0 mt-0.5">
                  {log.type === 'success' ? (
                    <Check size={14} />
                  ) : log.type === 'progress' ? (
                    <Loader2 size={14} className="animate-spin" />
                  ) : (
                    '→'
                  )}
                </span>
                <span>{log.message}</span>
              </div>
            ))}
          </div>
        </div>
      </motion.div>
    </div>
  );
}
