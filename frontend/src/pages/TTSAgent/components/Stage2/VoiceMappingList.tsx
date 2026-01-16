/**
 * 阶段二：音色映射列表组件
 */

import { useState, useRef, useMemo, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  User,
  Volume2,
  Play,
  Pause,
  RefreshCw,
  ChevronDown,
  Loader2,
  CheckCircle2,
  XCircle,
  Circle,
  ChevronUp,
} from 'lucide-react';
import { getAudioUrl } from '@/utils/imageUrl';
import type { VoiceMapping, StreamingLog } from '../../types/tts';

interface VoiceMappingListProps {
  mappings: VoiceMapping[];
  onChangeVoice: (character: string, voiceId: string, voiceName?: string) => Promise<void>;
  isStreaming?: boolean;
  streamingLogs?: StreamingLog[];
}

export default function VoiceMappingList({ 
  mappings, 
  onChangeVoice, 
  isStreaming = false,
  streamingLogs = [] 
}: VoiceMappingListProps) {
  const [showLogs, setShowLogs] = useState(true);
  const logsEndRef = useRef<HTMLDivElement>(null);

  // 自动滚动到最新日志
  useEffect(() => {
    if (isStreaming && logsEndRef.current) {
      logsEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [streamingLogs, isStreaming]);

  return (
    <div className="space-y-6">
      {/* 标题 */}
      <div className="flex items-center gap-3">
        <Volume2 size={20} className="text-pink-400" />
        <h3 className="text-lg font-medium text-white">音色匹配结果</h3>
        <span className="text-sm text-gray-500">({mappings.length} 个角色)</span>
        
        {/* 流式处理指示器 */}
        {isStreaming && (
          <div className="ml-auto flex items-center gap-2 px-3 py-1.5 bg-pink-500/10 rounded-lg">
            <Loader2 size={14} className="text-pink-400 animate-spin" />
            <span className="text-xs text-pink-400">匹配中...</span>
          </div>
        )}
      </div>

      {/* 流式日志面板 */}
      <AnimatePresence>
        {(isStreaming || streamingLogs.length > 0) && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="bg-[#0c0c10] rounded-xl border border-white/5 overflow-hidden"
          >
            {/* 日志面板头部 */}
            <button
              onClick={() => setShowLogs(!showLogs)}
              className="w-full flex items-center justify-between px-4 py-3 
                       hover:bg-white/[0.02] transition-colors cursor-pointer"
            >
              <div className="flex items-center gap-2">
                <div className={`w-2 h-2 rounded-full ${isStreaming ? 'bg-pink-400 animate-pulse' : 'bg-emerald-400'}`} />
                <span className="text-sm text-gray-300">
                  {isStreaming ? '音色匹配进行中' : '匹配完成'}
                </span>
                <span className="text-xs text-gray-500">({streamingLogs.length} 条日志)</span>
              </div>
              <motion.div
                animate={{ rotate: showLogs ? 180 : 0 }}
                transition={{ duration: 0.2 }}
              >
                <ChevronUp size={16} className="text-gray-500" />
              </motion.div>
            </button>

            {/* 日志内容 */}
            <AnimatePresence>
              {showLogs && (
                <motion.div
                  initial={{ height: 0 }}
                  animate={{ height: 'auto' }}
                  exit={{ height: 0 }}
                  className="overflow-hidden"
                >
                  <div className="px-4 pb-4 max-h-48 overflow-auto space-y-1.5">
                    {streamingLogs.map((log) => (
                      <motion.div
                        key={log.id}
                        initial={{ opacity: 0, x: -10 }}
                        animate={{ opacity: 1, x: 0 }}
                        className="flex items-start gap-2 text-sm"
                      >
                        {/* 日志图标 */}
                        <div className="flex-shrink-0 mt-0.5">
                          {log.type === 'success' ? (
                            <CheckCircle2 size={14} className="text-emerald-400" />
                          ) : log.type === 'error' ? (
                            <XCircle size={14} className="text-red-400" />
                          ) : log.type === 'progress' ? (
                            <Loader2 size={14} className="text-blue-400 animate-spin" />
                          ) : (
                            <Circle size={14} className="text-gray-500" />
                          )}
                        </div>
                        
                        {/* 日志内容 */}
                        <span className={`flex-1 ${
                          log.type === 'success' ? 'text-emerald-400' :
                          log.type === 'error' ? 'text-red-400' :
                          log.type === 'progress' ? 'text-blue-400' :
                          'text-gray-400'
                        }`}>
                          {log.message}
                        </span>
                        
                        {/* 时间戳 */}
                        <span className="flex-shrink-0 text-xs text-gray-600">
                          {new Date(log.timestamp).toLocaleTimeString('zh-CN', { 
                            hour: '2-digit', 
                            minute: '2-digit',
                            second: '2-digit'
                          })}
                        </span>
                      </motion.div>
                    ))}
                    <div ref={logsEndRef} />
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 音色卡片列表 */}
      <div className="grid gap-4">
        {mappings.map((mapping, index) => (
          <VoiceCard
            key={mapping.character}
            mapping={mapping}
            index={index}
            onChangeVoice={onChangeVoice}
          />
        ))}
      </div>
    </div>
  );
}

interface VoiceCardProps {
  mapping: VoiceMapping;
  index: number;
  onChangeVoice: (character: string, voiceId: string, voiceName?: string) => Promise<void>;
}

function VoiceCard({ mapping, index, onChangeVoice }: VoiceCardProps) {
  const [isPlaying, setIsPlaying] = useState(false);
  const [showSelector, setShowSelector] = useState(false);
  const audioRef = useRef<HTMLAudioElement>(null);

  // 将本地路径转换为可访问的 URL
  const previewAudioUrl = useMemo(
    () => mapping.preview_audio ? (getAudioUrl(null, mapping.preview_audio) || mapping.preview_audio) : null,
    [mapping.preview_audio]
  );

  // 播放/暂停试听
  const togglePlay = async () => {
    if (!audioRef.current || !previewAudioUrl) return;

    if (isPlaying) {
      audioRef.current.pause();
      setIsPlaying(false);
    } else {
      try {
        await audioRef.current.play();
        setIsPlaying(true);
      } catch (err) {
        console.error('播放失败:', err);
      }
    }
  };

  // 音频结束
  const handleEnded = () => {
    setIsPlaying(false);
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.1 }}
      className="bg-white/[0.02] rounded-xl border border-white/5 p-5"
    >
      <div className="flex items-start gap-4">
        {/* 角色图标 */}
        <div className="flex-shrink-0 w-12 h-12 rounded-xl bg-gradient-to-br from-pink-500/20 to-rose-500/20 
                      flex items-center justify-center">
          <User size={24} className="text-pink-400" />
        </div>

        {/* 内容 */}
        <div className="flex-1 min-w-0">
          {/* 角色名称 */}
          <h4 className="text-base font-medium text-white mb-1">
            {mapping.character}
          </h4>

          {/* 音色信息 */}
          <div className="flex items-center gap-2 mb-2">
            <span className="text-sm text-pink-400">{mapping.voice_name || mapping.voice_id}</span>
          </div>

          {/* 匹配理由 */}
          {mapping.reason && (
            <p className="text-xs text-gray-500 mb-3">{mapping.reason}</p>
          )}

          {/* 试听播放器 */}
          {previewAudioUrl && (
            <div className="flex items-center gap-3 p-3 bg-white/5 rounded-lg">
              <button
                onClick={togglePlay}
                className="flex-shrink-0 w-8 h-8 rounded-full bg-pink-500/20 
                         flex items-center justify-center text-pink-400
                         hover:bg-pink-500/30 transition-colors"
              >
                {isPlaying ? <Pause size={14} /> : <Play size={14} />}
              </button>

              <div className="flex-1">
                <div className="text-xs text-gray-400 mb-1 truncate">
                  {mapping.preview_text || '试听音频'}
                </div>
                <div className="h-1 bg-white/10 rounded-full">
                  <div className="h-full w-0 bg-pink-500 rounded-full" />
                </div>
              </div>

              <audio
                ref={audioRef}
                src={previewAudioUrl}
                onEnded={handleEnded}
              />
            </div>
          )}
        </div>

        {/* 更换音色按钮 */}
        <div className="flex-shrink-0 relative">
          <button
            onClick={() => setShowSelector(!showSelector)}
            className="flex items-center gap-2 px-3 py-2 text-sm text-gray-400
                     hover:text-white hover:bg-white/5 rounded-lg transition-colors"
          >
            <RefreshCw size={14} />
            更换
            <ChevronDown size={14} />
          </button>

          {/* 音色选择器 - 简化版 */}
          {showSelector && (
            <div className="absolute top-full right-0 mt-2 w-48 bg-[#1a1a20] border border-white/10 
                          rounded-xl shadow-xl z-10 overflow-hidden">
              <div className="p-2 text-xs text-gray-500 border-b border-white/5">
                选择音色
              </div>
              <div className="max-h-60 overflow-auto">
                {/* 这里应该是音色列表，暂时用占位符 */}
                <div className="p-3 text-sm text-gray-400 text-center">
                  音色列表加载中...
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </motion.div>
  );
}
