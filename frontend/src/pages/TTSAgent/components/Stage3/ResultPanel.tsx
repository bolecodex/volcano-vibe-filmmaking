/**
 * 阶段三：合成结果面板
 * 
 * 功能：
 * - 播放完整音频时高亮当前对话
 * - 播放分句音频时高亮对应行
 * - 自动滚动到当前播放位置
 */

import React, { useState, useRef, useMemo, useEffect, useCallback, forwardRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Play,
  Pause,
  Download,
  Music,
  FileAudio,
  Check,
  Volume2,
  ChevronDown,
  ChevronUp,
  Sparkles,
  BookOpen,
} from 'lucide-react';
import { getAudioUrl } from '@/utils/imageUrl';
import type { DialogueItem } from '../../types/tts';

// 时间范围类型
interface TimeRange {
  start: number;  // 开始时间（秒）
  end: number;    // 结束时间（秒）
}

interface ResultPanelProps {
  audioFiles: string[];
  mergedAudio?: string;
  dialogues: DialogueItem[];
}

export default function ResultPanel({ audioFiles, mergedAudio, dialogues }: ResultPanelProps) {
  const [playingMerged, setPlayingMerged] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const mergedAudioRef = useRef<HTMLAudioElement>(null);
  
  // 高亮状态管理
  const [highlightIndex, setHighlightIndex] = useState<number | null>(null);
  const [playingSource, setPlayingSource] = useState<'merged' | 'item' | null>(null);
  const [playingItemIndex, setPlayingItemIndex] = useState<number | null>(null);
  
  // 字级高亮：当前高亮到第几个字（0-1 之间的比例）
  const [charProgress, setCharProgress] = useState<number>(0);
  
  // 动态加载的音频时长（秒）
  const [loadedDurations, setLoadedDurations] = useState<number[]>([]);
  const [durationsLoaded, setDurationsLoaded] = useState(false);
  
  // 列表容器引用（用于自动滚动）
  const listContainerRef = useRef<HTMLDivElement>(null);
  // 每个项目的引用
  const itemRefs = useRef<Map<number, HTMLDivElement>>(new Map());

  // 将本地路径转换为可访问的 URL
  const mergedAudioUrl = useMemo(
    () => getAudioUrl(null, mergedAudio) || mergedAudio,
    [mergedAudio]
  );
  
  const audioFileUrls = useMemo(
    () => audioFiles.map(path => getAudioUrl(null, path) || path),
    [audioFiles]
  );

  // 动态加载所有音频文件的时长
  useEffect(() => {
    if (audioFileUrls.length === 0) return;
    
    const loadDurations = async () => {
      const durations: number[] = [];
      
      for (const url of audioFileUrls) {
        try {
          const audio = new Audio(url);
          const durationSec = await new Promise<number>((resolve) => {
            audio.addEventListener('loadedmetadata', () => {
              resolve(audio.duration);
            });
            audio.addEventListener('error', () => {
              // 加载失败时使用估算值
              resolve(2);
            });
            // 超时保护
            setTimeout(() => resolve(2), 5000);
          });
          durations.push(durationSec);
        } catch {
          durations.push(2); // 失败时用默认值
        }
      }
      
      setLoadedDurations(durations);
      setDurationsLoaded(true);
      console.log('🎵 音频时长加载完成:', durations);
    };
    
    loadDurations();
  }, [audioFileUrls]);

  // 计算每条对话在合并音频中的时间范围
  // 注意：后端 audio_merge 在每个分句之间添加了 500ms 的静音间隔
  const timeRanges = useMemo<TimeRange[]>(() => {
    const ranges: TimeRange[] = [];
    const GAP_SEC = 0.5;  // 与后端 audio_merge 的 gap_ms=500 保持一致
    let currentStart = 0;
    
    for (let i = 0; i < dialogues.length; i++) {
      const dialogue = dialogues[i];
      // 优先使用动态加载的时长，其次使用 duration_ms，最后估算 2 秒
      const durationSec = loadedDurations[i] 
        || (dialogue.duration_ms ? dialogue.duration_ms / 1000 : 2);
      ranges.push({
        start: currentStart,
        end: currentStart + durationSec,
      });
      // 当前分句结束后，加上分句时长
      currentStart += durationSec;
      // 除了最后一个分句，每个分句后面都有 gap（静音间隔）
      if (i < dialogues.length - 1) {
        currentStart += GAP_SEC;
      }
    }
    
    console.log('🎵 时间范围计算（含 gap）:', ranges.map((r, i) => ({
      index: i + 1,
      start: r.start.toFixed(2),
      end: r.end.toFixed(2),
      duration: (r.end - r.start).toFixed(2),
    })));
    
    return ranges;
  }, [dialogues, loadedDurations]);

  // 根据当前播放时间查找对应的对话索引和字级进度
  const findCurrentDialogueIndex = useCallback((time: number): { index: number | null; progress: number } => {
    for (let i = 0; i < timeRanges.length; i++) {
      const range = timeRanges[i];
      if (time >= range.start && time < range.end) {
        // 计算在当前分段内的进度（0-1）
        const segmentDuration = range.end - range.start;
        const timeInSegment = time - range.start;
        const progress = segmentDuration > 0 ? timeInSegment / segmentDuration : 0;
        return { index: i, progress };
      }
    }
    // 如果超出最后一个范围但还在播放，返回最后一个
    if (timeRanges.length > 0 && time >= timeRanges[timeRanges.length - 1].start) {
      return { index: timeRanges.length - 1, progress: 1 };
    }
    return { index: null, progress: 0 };
  }, [timeRanges]);

  // 自动滚动到高亮项
  const scrollToItem = useCallback((index: number) => {
    const itemElement = itemRefs.current.get(index);
    if (itemElement && listContainerRef.current) {
      itemElement.scrollIntoView({
        behavior: 'smooth',
        block: 'center',
      });
    }
  }, []);

  // 处理合并音频时间更新
  const handleMergedTimeUpdate = useCallback((time: number) => {
    setCurrentTime(time);
    
    if (playingSource === 'merged') {
      const { index, progress } = findCurrentDialogueIndex(time);
      setCharProgress(progress);
      
      if (index !== null && index !== highlightIndex) {
        setHighlightIndex(index);
        scrollToItem(index);
      }
    }
  }, [playingSource, findCurrentDialogueIndex, highlightIndex, scrollToItem]);

  // 处理分句音频播放开始
  const handleItemPlayStart = useCallback((index: number) => {
    // 如果合并音频正在播放，先暂停
    if (mergedAudioRef.current && playingMerged) {
      mergedAudioRef.current.pause();
      setPlayingMerged(false);
    }
    
    setPlayingSource('item');
    setPlayingItemIndex(index);
    setHighlightIndex(index);
    setCharProgress(0);  // 重置字级进度
  }, [playingMerged]);

  // 处理分句音频播放结束
  const handleItemPlayEnd = useCallback((index: number) => {
    if (playingItemIndex === index) {
      setPlayingItemIndex(null);
      setCharProgress(0);  // 重置字级进度
      // 保持高亮一小段时间后清除
      setTimeout(() => {
        if (playingSource === 'item') {
          setHighlightIndex(null);
          setPlayingSource(null);
        }
      }, 500);
    }
  }, [playingItemIndex, playingSource]);

  // 播放/暂停合并音频
  const toggleMergedPlay = async () => {
    if (!mergedAudioRef.current) return;

    if (playingMerged) {
      mergedAudioRef.current.pause();
      setPlayingMerged(false);
      setPlayingSource(null);
    } else {
      try {
        // 停止所有分句音频播放（通过设置状态，让子组件响应）
        setPlayingItemIndex(null);
        
        await mergedAudioRef.current.play();
        setPlayingMerged(true);
        setPlayingSource('merged');
        
        // 立即计算当前高亮
        const { index, progress } = findCurrentDialogueIndex(mergedAudioRef.current.currentTime);
        setCharProgress(progress);
        if (index !== null) {
          setHighlightIndex(index);
          scrollToItem(index);
        }
      } catch (err) {
        console.error('播放失败:', err);
      }
    }
  };

  // 合并音频播放结束
  const handleMergedEnded = useCallback(() => {
    setPlayingMerged(false);
    setPlayingSource(null);
    setHighlightIndex(null);
    setCharProgress(0);
  }, []);

  // 格式化时间
  const formatTime = (seconds: number): string => {
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
  };

  // 生成时间戳文件名
  const generateTimestampFilename = (prefix: string, ext: string = 'mp3'): string => {
    const now = new Date();
    const timestamp = `${now.getFullYear()}${String(now.getMonth() + 1).padStart(2, '0')}${String(now.getDate()).padStart(2, '0')}_${String(now.getHours()).padStart(2, '0')}${String(now.getMinutes()).padStart(2, '0')}${String(now.getSeconds()).padStart(2, '0')}`;
    return `${prefix}_${timestamp}.${ext}`;
  };

  // 下载音频（使用后端下载端点，支持自定义文件名）
  const handleDownload = (url: string, filename: string) => {
    // 从现有 URL 中提取文件路径参数
    // URL 格式: http://127.0.0.1:8765/api/files/serve?path=...
    const urlObj = new URL(url);
    const filePath = urlObj.searchParams.get('path');
    
    if (filePath) {
      // 使用后端下载端点，支持自定义文件名
      const downloadUrl = `http://127.0.0.1:8765/api/files/download?path=${encodeURIComponent(filePath)}&filename=${encodeURIComponent(filename)}`;
      window.open(downloadUrl, '_blank');
    } else {
      // 降级到直接链接方式
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
    }
  };

  return (
    <div className="space-y-8">
      {/* 成功提示 */}
      <motion.div
        initial={{ opacity: 0, scale: 0.9 }}
        animate={{ opacity: 1, scale: 1 }}
        className="text-center py-6"
      >
        <div className="w-20 h-20 rounded-2xl bg-gradient-to-br from-emerald-500/20 to-teal-500/20 
                      flex items-center justify-center mx-auto mb-4">
          <Check size={36} className="text-emerald-400" />
        </div>
        <h2 className="text-xl font-semibold text-white mb-2">合成完成</h2>
        <p className="text-sm text-gray-500">
          共生成 {audioFiles.length} 个音频文件
        </p>
      </motion.div>

      {/* 完整音频播放器 */}
      {mergedAudio && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="bg-gradient-to-r from-pink-500/10 to-rose-500/10 
                   rounded-2xl border border-pink-500/20 p-6"
        >
          <div className="flex items-center gap-4 mb-4">
            <div className="w-14 h-14 rounded-xl bg-pink-500/20 flex items-center justify-center">
              <Music size={24} className="text-pink-400" />
            </div>
            <div className="flex-1">
              <h3 className="text-lg font-medium text-white">完整音频</h3>
              <p className="text-sm text-gray-500">所有对话合并后的完整音频</p>
            </div>
            <button
              onClick={() => handleDownload(mergedAudioUrl!, generateTimestampFilename('dialogue_full'))}
              className="flex items-center gap-2 px-4 py-2 bg-pink-500 hover:bg-pink-400 
                       text-white rounded-xl transition-colors"
            >
              <Download size={16} />
              下载
            </button>
          </div>

          {/* 播放控制 */}
          <div className="flex items-center gap-4">
            <button
              onClick={toggleMergedPlay}
              className="w-12 h-12 rounded-full bg-pink-500 hover:bg-pink-400 
                       flex items-center justify-center text-white transition-colors"
            >
              {playingMerged ? <Pause size={20} /> : <Play size={20} />}
            </button>

            <div className="flex-1">
              <div className="h-2 bg-white/10 rounded-full cursor-pointer">
                <div
                  className="h-full bg-pink-500 rounded-full transition-all"
                  style={{ width: `${duration ? (currentTime / duration) * 100 : 0}%` }}
                />
              </div>
              <div className="flex justify-between mt-1 text-xs text-gray-500">
                <span>{formatTime(currentTime)}</span>
                <span>{formatTime(duration)}</span>
              </div>
            </div>
          </div>

          <audio
            ref={mergedAudioRef}
            src={mergedAudioUrl}
            onTimeUpdate={(e) => handleMergedTimeUpdate(e.currentTarget.currentTime)}
            onLoadedMetadata={(e) => setDuration(e.currentTarget.duration)}
            onEnded={handleMergedEnded}
          />
        </motion.div>
      )}

      {/* 分句音频列表 */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="bg-white/[0.02] rounded-2xl border border-white/5 overflow-hidden"
      >
        <div className="p-4 border-b border-white/5 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <FileAudio size={18} className="text-gray-400" />
            <h3 className="text-sm font-medium text-gray-300">分句音频 ({audioFiles.length})</h3>
          </div>
          <button
            onClick={() => {
              // 打包下载所有
              const timestamp = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14);
              audioFileUrls.forEach((url, i) => {
                setTimeout(() => {
                  handleDownload(url, `dialogue_${String(i + 1).padStart(3, '0')}_${timestamp}.mp3`);
                }, i * 200);
              });
            }}
            className="text-xs text-gray-400 hover:text-white transition-colors"
          >
            全部下载
          </button>
        </div>

        <div 
          ref={listContainerRef}
          className="max-h-[500px] overflow-auto divide-y divide-white/5 scroll-smooth"
        >
          {audioFileUrls.map((url, index) => {
            const dialogue = dialogues[index];
            const isHighlighted = highlightIndex === index;
            const isItemPlaying = playingItemIndex === index;
            
            return (
              <AudioFileItem
                key={index}
                ref={(el) => {
                  if (el) {
                    itemRefs.current.set(index, el);
                  } else {
                    itemRefs.current.delete(index);
                  }
                }}
                url={url}
                index={index + 1}
                character={dialogue?.character}
                text={dialogue?.text}
                instruction={dialogue?.instruction}
                context={dialogue?.context}
                isHighlighted={isHighlighted}
                isPlaying={isItemPlaying}
                shouldStopPlaying={playingSource === 'merged' && playingMerged}
                charProgress={isHighlighted && playingSource === 'merged' ? charProgress : 0}
                onPlayStart={() => handleItemPlayStart(index)}
                onPlayEnd={() => handleItemPlayEnd(index)}
                onDownload={() => handleDownload(url, generateTimestampFilename(`dialogue_${String(index + 1).padStart(3, '0')}`))}
              />
            );
          })}
        </div>
      </motion.div>
    </div>
  );
}

// ============================================================================
// HighlightedText 组件 - 字级高亮显示
// ============================================================================

interface HighlightedTextProps {
  text: string;
  progress: number;  // 0-1 之间
}

function HighlightedText({ text, progress }: HighlightedTextProps) {
  // 根据进度计算高亮到第几个字符
  const highlightedCount = Math.floor(text.length * Math.min(progress, 1));
  
  return (
    <span className="inline">
      {/* 已播放部分 - 高亮 */}
      <span className="text-pink-300 font-medium">
        {text.slice(0, highlightedCount)}
      </span>
      {/* 当前字符 - 强调动画 */}
      {highlightedCount < text.length && (
        <span className="text-pink-400 font-semibold animate-pulse">
          {text[highlightedCount]}
        </span>
      )}
      {/* 未播放部分 - 灰色 */}
      <span className="text-gray-500">
        {text.slice(highlightedCount + 1)}
      </span>
    </span>
  );
}

// ============================================================================
// AudioFileItem 组件
// ============================================================================

interface AudioFileItemProps {
  url: string;
  index: number;
  character?: string;
  text?: string;
  instruction?: string;
  context?: string;
  isHighlighted?: boolean;
  isPlaying?: boolean;
  shouldStopPlaying?: boolean;
  charProgress?: number;  // 0-1 之间，表示当前播放到文本的哪个位置
  onPlayStart?: () => void;
  onPlayEnd?: () => void;
  onTimeUpdate?: (progress: number) => void;  // 分句播放时的进度回调
  onDownload: () => void;
}

const AudioFileItem = forwardRef<HTMLDivElement, AudioFileItemProps>(
  function AudioFileItem(
    { 
      url, 
      index, 
      character, 
      text, 
      instruction, 
      context, 
      isHighlighted = false,
      shouldStopPlaying = false,
      charProgress = 0,
      onPlayStart,
      onPlayEnd,
      onTimeUpdate,
      onDownload 
    },
    ref
  ) {
    const [isPlaying, setIsPlaying] = useState(false);
    const [isExpanded, setIsExpanded] = useState(false);
    const [localProgress, setLocalProgress] = useState(0);  // 分句播放时的本地进度
    const audioRef = useRef<HTMLAudioElement>(null);

    // 当外部要求停止播放时（如合并音频开始播放）
    useEffect(() => {
      if (shouldStopPlaying && isPlaying && audioRef.current) {
        audioRef.current.pause();
        setIsPlaying(false);
        setLocalProgress(0);
      }
    }, [shouldStopPlaying, isPlaying]);

    // 处理音频时间更新
    const handleTimeUpdate = () => {
      if (!audioRef.current) return;
      const duration = audioRef.current.duration;
      const currentTime = audioRef.current.currentTime;
      if (duration > 0) {
        const progress = currentTime / duration;
        setLocalProgress(progress);
        onTimeUpdate?.(progress);
      }
    };

    const togglePlay = async () => {
      if (!audioRef.current) return;

      if (isPlaying) {
        audioRef.current.pause();
        setIsPlaying(false);
        onPlayEnd?.();
      } else {
        try {
          onPlayStart?.();
          await audioRef.current.play();
          setIsPlaying(true);
        } catch (err) {
          console.error('播放失败:', err);
          onPlayEnd?.();
        }
      }
    };

    const handleEnded = () => {
      setIsPlaying(false);
      setLocalProgress(0);
      onPlayEnd?.();
    };
    
    // 计算实际使用的进度：分句播放时用本地进度，合并音频播放时用外部传入的进度
    const effectiveProgress = isPlaying ? localProgress : (isHighlighted ? charProgress : 0);

    // 解析 instruction 中的情绪标签，去掉 [# 和 ] 符号
    const parseInstruction = (inst?: string) => {
      if (!inst) return null;
      // 匹配 [#...] 格式
      const match = inst.match(/\[#(.+?)\]/);
      return match ? match[1] : inst;
    };

    const parsedInstruction = parseInstruction(instruction);
    const hasExtraInfo = parsedInstruction || context;

    return (
      <div 
        ref={ref}
        className={`
          transition-all duration-300 ease-out group
          ${isHighlighted 
            ? 'bg-gradient-to-r from-pink-500/15 via-pink-500/10 to-transparent border-l-2 border-pink-500 scale-[1.01]' 
            : 'hover:bg-white/[0.02] border-l-2 border-transparent'
          }
        `}
      >
        <div className="flex items-center gap-4 p-4">
          {/* 序号/播放指示器 */}
          <div className={`
            flex-shrink-0 w-8 h-8 rounded-lg 
            flex items-center justify-center text-xs transition-all
            ${isHighlighted 
              ? 'bg-pink-500/20 text-pink-400' 
              : 'bg-white/5 text-gray-500'
            }
          `}>
            {isPlaying || isHighlighted ? (
              <Volume2 size={14} className={isPlaying ? 'animate-pulse' : ''} />
            ) : (
              `#${index}`
            )}
          </div>

          {/* 播放按钮 */}
          <button
            onClick={togglePlay}
            className={`
              flex-shrink-0 w-8 h-8 rounded-full 
              flex items-center justify-center transition-colors
              ${isPlaying 
                ? 'bg-pink-500 text-white' 
                : 'bg-white/5 text-gray-400 hover:bg-pink-500/20 hover:text-pink-400'
              }
            `}
          >
            {isPlaying ? <Pause size={14} /> : <Play size={14} />}
          </button>

          {/* 内容 */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className={`
                text-sm font-medium transition-colors
                ${isHighlighted ? 'text-pink-300' : 'text-pink-400'}
              `}>
                {character || '未知'}
              </span>
              {parsedInstruction && (
                <span className={`
                  inline-flex items-center gap-1 px-2 py-0.5 
                  text-[10px] rounded-full border transition-colors
                  ${isHighlighted 
                    ? 'bg-amber-500/20 text-amber-300 border-amber-500/30' 
                    : 'bg-amber-500/10 text-amber-400 border-amber-500/20'
                  }
                `}>
                  <Sparkles size={10} />
                  {parsedInstruction.length > 20 ? parsedInstruction.slice(0, 20) + '...' : parsedInstruction}
                </span>
              )}
            </div>
            {text && (
              <p className={`
                text-xs mt-1 line-clamp-2 transition-colors leading-relaxed
                ${isHighlighted ? 'text-gray-300' : 'text-gray-400'}
              `}>
                {/* 字级高亮渲染 */}
                {(isHighlighted || isPlaying) && effectiveProgress > 0 ? (
                  <HighlightedText text={text} progress={effectiveProgress} />
                ) : (
                  text
                )}
              </p>
            )}
          </div>

          {/* 展开/收起按钮 */}
          {hasExtraInfo && (
            <button
              onClick={() => setIsExpanded(!isExpanded)}
              className="flex-shrink-0 p-2 text-gray-500 hover:text-white 
                       hover:bg-white/5 rounded-lg transition-all"
              title={isExpanded ? '收起详情' : '展开详情'}
            >
              {isExpanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
            </button>
          )}

          {/* 下载按钮 */}
          <button
            onClick={onDownload}
            className="flex-shrink-0 p-2 text-transparent group-hover:text-gray-400 
                     hover:!text-white hover:bg-white/5 rounded-lg transition-all"
          >
            <Download size={14} />
          </button>

          <audio
            ref={audioRef}
            src={url}
            onTimeUpdate={handleTimeUpdate}
            onEnded={handleEnded}
          />
        </div>

        {/* 展开的详情区域 */}
        <AnimatePresence>
          {isExpanded && hasExtraInfo && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="overflow-hidden"
            >
              <div className="px-4 pb-4 pt-0 ml-12 space-y-3">
                {/* 情绪/语气指令 */}
                {parsedInstruction && (
                  <div className="flex items-start gap-2">
                    <div className="flex-shrink-0 w-6 h-6 rounded-md bg-amber-500/10 
                                  flex items-center justify-center mt-0.5">
                      <Sparkles size={12} className="text-amber-400" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-[10px] text-gray-500 mb-0.5">情绪/语气</p>
                      <p className="text-xs text-amber-300/90 leading-relaxed">
                        {parsedInstruction}
                      </p>
                    </div>
                  </div>
                )}

                {/* 上下文场景 */}
                {context && (
                  <div className="flex items-start gap-2">
                    <div className="flex-shrink-0 w-6 h-6 rounded-md bg-cyan-500/10 
                                  flex items-center justify-center mt-0.5">
                      <BookOpen size={12} className="text-cyan-400" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-[10px] text-gray-500 mb-0.5">场景上下文</p>
                      <p className="text-xs text-cyan-300/80 leading-relaxed">
                        {context}
                      </p>
                    </div>
                  </div>
                )}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    );
  }
);
