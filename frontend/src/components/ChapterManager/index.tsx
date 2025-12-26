import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/services/api';
import type { ChapterInfo } from '@/types/project';
import { 
  BookOpen, 
  FileText, 
  Hash, 
  Loader2, 
  ChevronRight,
  ChevronLeft,
  X,
  Eye,
  List,
  BarChart3,
  AlertCircle
} from 'lucide-react';

interface ChapterManagerProps {
  isOpen: boolean;
  onClose: () => void;
}

export default function ChapterManager({ isOpen, onClose }: ChapterManagerProps) {
  const [selectedChapter, setSelectedChapter] = useState<number | null>(null);
  const [viewMode, setViewMode] = useState<'list' | 'detail'>('list');

  // 获取章节列表
  const { data: chaptersData, isLoading: isLoadingList, error: listError } = useQuery({
    queryKey: ['chapters'],
    queryFn: () => api.getChaptersList(),
    enabled: isOpen,
  });

  // 获取选中章节的内容
  const { data: chapterDetail, isLoading: isLoadingDetail } = useQuery({
    queryKey: ['chapter', selectedChapter],
    queryFn: () => api.getChapterContent(selectedChapter!),
    enabled: selectedChapter !== null && viewMode === 'detail',
  });

  if (!isOpen) return null;

  const chapters = chaptersData?.chapters || [];
  const totalChars = chaptersData?.total_chars || 0;
  const patternName = chaptersData?.detected_pattern_name || '自动检测';

  const handleSelectChapter = (index: number) => {
    setSelectedChapter(index);
    setViewMode('detail');
  };

  const handleBackToList = () => {
    setViewMode('list');
  };

  return (
    <div className="fixed inset-0 z-50 flex">
      {/* 遮罩层 */}
      <div 
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
        onClick={onClose}
      />
      
      {/* 章节管理面板 */}
      <div className="relative ml-auto w-full max-w-4xl bg-bg-primary border-l border-border shadow-2xl flex flex-col animate-slide-in-right">
        {/* 头部 */}
        <div className="h-16 border-b border-border flex items-center justify-between px-6 bg-bg-secondary/50">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-primary/10 rounded-lg">
              <BookOpen className="text-primary" size={22} />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-text-primary">章节管理</h2>
              <p className="text-xs text-text-muted">
                {chaptersData?.success ? `共 ${chapters.length} 章 · ${totalChars.toLocaleString()} 字` : '加载中...'}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-text-secondary hover:text-text-primary hover:bg-bg-tertiary rounded-lg transition-colors"
          >
            <X size={20} />
          </button>
        </div>

        {/* 内容区 */}
        <div className="flex-1 overflow-hidden flex">
          {isLoadingList ? (
            <div className="flex-1 flex items-center justify-center">
              <div className="text-center">
                <Loader2 className="animate-spin text-primary mx-auto mb-3" size={32} />
                <p className="text-text-secondary">加载章节列表中...</p>
              </div>
            </div>
          ) : listError || !chaptersData?.success ? (
            <div className="flex-1 flex items-center justify-center">
              <div className="text-center">
                <AlertCircle className="text-amber-500 mx-auto mb-3" size={32} />
                <p className="text-text-secondary mb-2">
                  {chaptersData?.message || '加载章节列表失败'}
                </p>
                <p className="text-xs text-text-muted">请先完成章节切割</p>
              </div>
            </div>
          ) : viewMode === 'list' ? (
            // 章节列表视图
            <div className="flex-1 flex flex-col">
              {/* 统计信息栏 */}
              <div className="p-4 border-b border-border bg-bg-secondary/30">
                <div className="grid grid-cols-3 gap-4">
                  <StatCard 
                    icon={<Hash size={16} />}
                    label="总章节"
                    value={`${chapters.length} 章`}
                  />
                  <StatCard 
                    icon={<FileText size={16} />}
                    label="总字数"
                    value={`${(totalChars / 10000).toFixed(1)} 万字`}
                  />
                  <StatCard 
                    icon={<BarChart3 size={16} />}
                    label="章节模式"
                    value={patternName}
                  />
                </div>
              </div>

              {/* 章节列表 */}
              <div className="flex-1 overflow-y-auto p-4">
                <div className="space-y-2">
                  {chapters.map((chapter) => (
                    <ChapterItem
                      key={chapter.index}
                      chapter={chapter}
                      onClick={() => handleSelectChapter(chapter.index)}
                    />
                  ))}
                </div>
              </div>
            </div>
          ) : (
            // 章节详情视图
            <div className="flex-1 flex flex-col">
              {/* 详情头部 */}
              <div className="p-4 border-b border-border bg-bg-secondary/30 flex items-center gap-4">
                <button
                  onClick={handleBackToList}
                  className="p-2 text-text-secondary hover:text-text-primary hover:bg-bg-tertiary rounded-lg transition-colors"
                >
                  <ChevronLeft size={20} />
                </button>
                <div className="flex-1">
                  <h3 className="font-semibold text-text-primary">
                    {chapterDetail?.chapter?.title || `第 ${selectedChapter} 章`}
                  </h3>
                  <p className="text-xs text-text-muted">
                    {chapterDetail?.chapter?.char_count?.toLocaleString() || '-'} 字
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => selectedChapter !== null && selectedChapter > 0 && handleSelectChapter(selectedChapter - 1)}
                    disabled={selectedChapter === 0}
                    className="p-2 text-text-secondary hover:text-text-primary hover:bg-bg-tertiary rounded-lg transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
                    title="上一章"
                  >
                    <ChevronLeft size={18} />
                  </button>
                  <span className="text-xs text-text-muted px-2">
                    {(selectedChapter ?? 0) + 1} / {chapters.length}
                  </span>
                  <button
                    onClick={() => selectedChapter !== null && selectedChapter < chapters.length - 1 && handleSelectChapter(selectedChapter + 1)}
                    disabled={selectedChapter === chapters.length - 1}
                    className="p-2 text-text-secondary hover:text-text-primary hover:bg-bg-tertiary rounded-lg transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
                    title="下一章"
                  >
                    <ChevronRight size={18} />
                  </button>
                </div>
              </div>

              {/* 章节内容 */}
              <div className="flex-1 overflow-y-auto p-6">
                {isLoadingDetail ? (
                  <div className="flex items-center justify-center h-full">
                    <Loader2 className="animate-spin text-primary" size={24} />
                  </div>
                ) : chapterDetail?.content ? (
                  <div className="prose prose-invert max-w-none">
                    <pre className="whitespace-pre-wrap font-sans text-text-primary text-base leading-relaxed bg-transparent p-0 m-0">
                      {chapterDetail.content}
                    </pre>
                  </div>
                ) : (
                  <div className="text-center text-text-secondary">
                    加载失败或内容为空
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      <style>{`
        @keyframes slide-in-right {
          from {
            transform: translateX(100%);
            opacity: 0;
          }
          to {
            transform: translateX(0);
            opacity: 1;
          }
        }
        .animate-slide-in-right {
          animation: slide-in-right 0.3s ease-out;
        }
      `}</style>
    </div>
  );
}

// 统计卡片组件
function StatCard({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <div className="bg-bg-tertiary/50 rounded-lg p-3 border border-border/50">
      <div className="flex items-center gap-2 text-text-muted mb-1">
        {icon}
        <span className="text-xs">{label}</span>
      </div>
      <div className="text-sm font-semibold text-text-primary">{value}</div>
    </div>
  );
}

// 章节项组件
function ChapterItem({ chapter, onClick }: { chapter: ChapterInfo; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      className="w-full text-left p-4 bg-bg-secondary/50 hover:bg-bg-secondary border border-border/50 hover:border-primary/30 rounded-lg transition-all group"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <span className="text-xs text-primary font-mono bg-primary/10 px-2 py-0.5 rounded">
              #{chapter.index.toString().padStart(3, '0')}
            </span>
            {chapter.status === 'reviewed' && (
              <span className="text-xs text-green-500 bg-green-500/10 px-2 py-0.5 rounded">
                已审核
              </span>
            )}
          </div>
          <h4 className="font-medium text-text-primary mb-2 truncate">
            {chapter.title}
          </h4>
          {chapter.content_preview && (
            <p className="text-sm text-text-muted line-clamp-2 leading-relaxed">
              {chapter.content_preview}
            </p>
          )}
        </div>
        <div className="flex flex-col items-end gap-2 shrink-0">
          <span className="text-xs text-text-muted">
            {chapter.char_count.toLocaleString()} 字
          </span>
          <div className="p-1.5 text-text-muted group-hover:text-primary group-hover:bg-primary/10 rounded transition-colors">
            <Eye size={16} />
          </div>
        </div>
      </div>
    </button>
  );
}

