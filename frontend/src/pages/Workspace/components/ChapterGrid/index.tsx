/**
 * 章节网格组件
 * 显示章节目录的网格视图
 */
import { useState, useMemo } from 'react';
import { Search, Grid3X3, RefreshCw, Play, AlertTriangle } from 'lucide-react';
import type { ChapterItem } from '@/types/workflow';

interface ChapterGridProps {
  chapters: ChapterItem[];
  totalChars: number;
  selectedChapterId: number | null;
  isLoading?: boolean;
  onChapterClick: (chapterId: number) => void;
  onResplit: () => void;
  onStartAnalysis: () => void;
  canStartAnalysis: boolean;
  isAnalyzing: boolean;
}

// 字数警告阈值
const CHAR_COUNT_WARNING_THRESHOLD = 500;

export default function ChapterGrid({
  chapters,
  totalChars,
  selectedChapterId,
  isLoading = false,
  onChapterClick,
  onResplit,
  onStartAnalysis,
  canStartAnalysis,
  isAnalyzing,
}: ChapterGridProps) {
  const [searchQuery, setSearchQuery] = useState('');

  // 过滤章节
  const filteredChapters = useMemo(() => {
    if (!searchQuery.trim()) return chapters;
    const query = searchQuery.toLowerCase();
    return chapters.filter(
      (ch) =>
        ch.title.toLowerCase().includes(query) ||
        ch.content_preview?.toLowerCase().includes(query)
    );
  }, [chapters, searchQuery]);

  // 格式化字数
  const formatCharCount = (count: number) => {
    if (count >= 10000) {
      return `${(count / 10000).toFixed(1)}万字`;
    }
    return `${count.toLocaleString()}字`;
  };

  if (isLoading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <div className="text-center">
          <div className="w-10 h-10 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin mx-auto mb-4" />
          <div className="text-sm text-zinc-500">加载章节中...</div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col overflow-hidden p-5">
      {/* 标题栏 */}
      <div className="flex items-center justify-between pb-4 flex-shrink-0">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-medium text-white">章节目录</h2>
          <span className="text-sm text-zinc-500">({chapters.length})</span>
          {totalChars > 0 && (
            <span className="text-xs text-zinc-600">· {formatCharCount(totalChars)}</span>
          )}
        </div>

        {/* 工具栏 */}
        <div className="flex items-center gap-2">
          {/* 搜索框 */}
          <div className="relative">
            <Search
              className="absolute left-2.5 top-1/2 -translate-y-1/2 text-zinc-500"
              size={12}
            />
            <input
              type="text"
              placeholder="搜索"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-28 pl-7 pr-2 py-1.5 bg-[#2a2a2e] rounded-lg text-xs text-white 
                       placeholder:text-zinc-600 focus:outline-none focus:ring-1 focus:ring-violet-500/30 
                       transition-all border border-white/[0.08]"
            />
          </div>

          {/* 视图切换按钮（暂时只支持网格） */}
          <button className="p-1.5 text-zinc-500 hover:text-white rounded-lg hover:bg-[#2a2a2e] transition-all border border-transparent hover:border-white/[0.08]">
            <Grid3X3 size={16} />
          </button>

          {/* 重新切割按钮 */}
          <button
            onClick={onResplit}
            disabled={isAnalyzing}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs text-zinc-500 hover:text-white 
                     rounded-lg hover:bg-[#2a2a2e] transition-all border border-transparent 
                     hover:border-white/[0.08] disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <RefreshCw size={14} />
            重新切割
          </button>

          {/* 开始分析按钮 */}
          <button
            onClick={onStartAnalysis}
            disabled={!canStartAnalysis || isAnalyzing}
            className="flex items-center gap-1.5 px-4 py-1.5 text-xs bg-violet-500 text-white 
                     font-medium rounded-lg hover:bg-violet-600 transition-all 
                     disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {isAnalyzing ? (
              <>
                <div className="w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                分析中...
              </>
            ) : (
              <>
                开始内容分析
                <Play size={14} fill="currentColor" />
              </>
            )}
          </button>
        </div>
      </div>

      {/* 章节网格 */}
      <div className="flex-1 overflow-y-auto custom-scrollbar overflow-x-visible">
        {filteredChapters.length === 0 ? (
          <div className="flex items-center justify-center h-full">
            <div className="text-center">
              <div className="w-16 h-16 rounded-2xl bg-[#222225] flex items-center justify-center mx-auto mb-4">
                <Search size={24} className="text-zinc-600" />
              </div>
              <p className="text-sm text-zinc-500">
                {searchQuery ? '没有找到匹配的章节' : '暂无章节数据'}
              </p>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 2xl:grid-cols-7 gap-4 p-1">
            {filteredChapters.map((chapter) => (
              <div key={chapter.index} className="relative z-0">
                <ChapterCard
                  chapter={chapter}
                  isSelected={selectedChapterId === chapter.index}
                  onClick={() => onChapterClick(chapter.index)}
                />
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

// 章节卡片
function ChapterCard({
  chapter,
  isSelected,
  onClick,
}: {
  chapter: ChapterItem;
  isSelected: boolean;
  onClick: () => void;
}) {
  const isWarning = chapter.char_count < CHAR_COUNT_WARNING_THRESHOLD;
  const chapterNumber = String(chapter.index + 1).padStart(2, '0');

  // 格式化字数显示
  const formatCount = (count: number) => {
    if (count >= 10000) {
      return `${(count / 10000).toFixed(1)}万`;
    }
    return count.toLocaleString();
  };

  return (
    <div className="group cursor-pointer relative z-0" onClick={onClick}>
      {/* 卡片封面 */}
      <div
        className={`
          aspect-[4/3] rounded-xl mb-2 overflow-hidden relative flex items-center justify-center
          transition-all
          ${isSelected
            ? 'bg-gradient-to-br from-blue-500/10 to-cyan-400/10 ring-1 ring-blue-500/30'
            : isWarning
            ? 'bg-amber-500/10 border border-amber-500/20 group-hover:ring-1 group-hover:ring-amber-500/30'
            : 'bg-[#2a2a2e] group-hover:ring-1 group-hover:ring-white/10'
          }
        `}
      >
        {/* 章节编号 */}
        <span
          className={`
            text-3xl font-bold transition-colors
            ${isSelected ? 'text-blue-400/30' : isWarning ? 'text-amber-500/20' : 'text-white/5'}
          `}
        >
          {chapterNumber}
        </span>

        {/* 悬停遮罩 */}
        <div className="absolute inset-0 bg-[#1a1a1d]/60 opacity-0 group-hover:opacity-100 flex items-center justify-center transition-all rounded-xl">
          <div className="w-10 h-10 rounded-full bg-white/10 backdrop-blur-sm flex items-center justify-center">
            <Play size={20} className="text-white ml-0.5" fill="currentColor" />
          </div>
        </div>

        {/* 字数标签 */}
        <div
          className={`
            absolute top-2 right-2 px-2 py-0.5 rounded text-[10px] z-10
            ${isWarning
              ? 'bg-amber-500 text-[#1a1a1d] font-medium'
              : 'bg-[#1a1a1d]/90 text-zinc-400 backdrop-blur-sm'
            }
          `}
        >
          {isWarning && <AlertTriangle size={10} className="inline mr-1" />}
          {formatCount(chapter.char_count)}字
        </div>
      </div>

      {/* 标题 */}
      <h3
        className={`
          text-sm truncate transition-colors
          ${isSelected
            ? 'text-white font-medium'
            : isWarning
            ? 'text-amber-400'
            : 'text-zinc-400 group-hover:text-white'
          }
        `}
      >
        {chapter.title}
      </h3>

      {/* 预览 */}
      {chapter.content_preview && (
        <p className="text-xs text-zinc-600 mt-0.5 truncate">
          {chapter.content_preview}
        </p>
      )}
    </div>
  );
}

