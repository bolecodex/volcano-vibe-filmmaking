/**
 * 章节推拉门面板组件
 * 显示章节详细内容的滑入滑出面板
 */
import { useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  ChevronLeft, 
  ChevronRight, 
  X, 
  Edit3, 
  GitMerge, 
  Trash2,
  Loader2
} from 'lucide-react';
import type { ChapterDetailResponse } from '@/types/project';

interface ChapterSlidePanelProps {
  isOpen: boolean;
  chapterId: number | null;
  chapterDetail: ChapterDetailResponse | null;
  isLoading: boolean;
  totalChapters: number;
  onClose: () => void;
  onPrev: () => void;
  onNext: () => void;
  onEdit?: () => void;
  onMerge?: () => void;
  onDelete?: () => void;
}

export default function ChapterSlidePanel({
  isOpen,
  chapterId,
  chapterDetail,
  isLoading,
  totalChapters,
  onClose,
  onPrev,
  onNext,
  onEdit,
  onMerge,
  onDelete,
}: ChapterSlidePanelProps) {
  // ESC 关闭
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isOpen) {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  // 键盘导航
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (!isOpen) return;
      if (e.key === 'ArrowLeft') {
        onPrev();
      } else if (e.key === 'ArrowRight') {
        onNext();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onPrev, onNext]);

  const chapter = chapterDetail?.chapter;
  const content = chapterDetail?.content;
  
  // 计算统计信息
  const paragraphCount = content?.split('\n\n').filter(p => p.trim()).length || 0;
  const dialogueCount = (content?.match(/["「『"]/g) || []).length;

  return (
    <AnimatePresence>
      {isOpen && (
        <>
          {/* 遮罩层 */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="fixed inset-0 bg-black/40 z-40"
            onClick={onClose}
          />

          {/* 面板 */}
          <motion.aside
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={{ type: 'spring', damping: 25, stiffness: 300 }}
            className="fixed top-0 right-0 bottom-0 w-[440px] max-w-[90vw] bg-[#222225] z-50 flex flex-col"
            style={{ boxShadow: '-4px 0 24px rgba(0, 0, 0, 0.5)' }}
          >
            {/* 左侧把手 */}
            <div 
              className="absolute left-0 top-1/2 -translate-y-1/2 -translate-x-full cursor-pointer"
              onClick={onClose}
            >
              <div className="flex items-center bg-[#222225] border border-white/[0.08] border-r-0 rounded-l-lg overflow-hidden">
                <div className="w-6 h-20 flex items-center justify-center hover:bg-[#2a2a2e] transition-colors">
                  <ChevronRight size={16} className="text-zinc-500" />
                </div>
              </div>
            </div>

            {/* 头部 */}
            <div className="h-14 border-b border-white/[0.08] flex items-center justify-between px-4 flex-shrink-0">
              <div className="flex items-center gap-2">
                {/* 上一章按钮 */}
                <button
                  onClick={onPrev}
                  disabled={chapterId === null || chapterId <= 0}
                  className="p-1.5 text-zinc-500 hover:text-white hover:bg-[#2a2a2e] rounded-lg transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
                >
                  <ChevronLeft size={16} />
                </button>

                {/* 标题 */}
                <div>
                  {isLoading ? (
                    <div className="flex items-center gap-2">
                      <Loader2 size={14} className="animate-spin text-zinc-500" />
                      <span className="text-sm text-zinc-500">加载中...</span>
                    </div>
                  ) : chapter ? (
                    <>
                      <h3 className="text-sm font-medium text-white">{chapter.title}</h3>
                      <p className="text-[10px] text-zinc-500">
                        {chapter.char_count.toLocaleString()} 字
                      </p>
                    </>
                  ) : (
                    <span className="text-sm text-zinc-500">未选择章节</span>
                  )}
                </div>

                {/* 下一章按钮 */}
                <button
                  onClick={onNext}
                  disabled={chapterId === null || chapterId >= totalChapters - 1}
                  className="p-1.5 text-zinc-500 hover:text-white hover:bg-[#2a2a2e] rounded-lg transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
                >
                  <ChevronRight size={16} />
                </button>
              </div>

              {/* 关闭按钮 */}
              <button
                onClick={onClose}
                className="p-1.5 text-zinc-500 hover:text-white hover:bg-[#2a2a2e] rounded-lg transition-colors"
              >
                <X size={16} />
              </button>
            </div>

            {/* 操作按钮 */}
            <div className="p-3 border-b border-white/[0.08] flex items-center gap-2 flex-shrink-0">
              <button
                onClick={onEdit}
                disabled={!chapter}
                className="flex-1 px-3 py-2 text-xs bg-[#2a2a2e] hover:bg-[#333338] text-zinc-400 hover:text-white 
                         rounded-lg transition-colors flex items-center justify-center gap-1.5 border border-white/[0.08]
                         disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Edit3 size={14} />
                编辑
              </button>
              <button
                onClick={onMerge}
                disabled={!chapter}
                className="flex-1 px-3 py-2 text-xs bg-[#2a2a2e] hover:bg-[#333338] text-zinc-400 hover:text-white 
                         rounded-lg transition-colors flex items-center justify-center gap-1.5 border border-white/[0.08]
                         disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <GitMerge size={14} />
                合并
              </button>
              <button
                onClick={onDelete}
                disabled={!chapter}
                className="flex-1 px-3 py-2 text-xs bg-[#2a2a2e] hover:bg-red-500/20 text-zinc-400 hover:text-red-400 
                         rounded-lg transition-colors flex items-center justify-center gap-1.5 border border-white/[0.08] 
                         hover:border-red-500/30 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Trash2 size={14} />
                删除
              </button>
            </div>

            {/* 内容 */}
            <div className="flex-1 overflow-y-auto p-5 custom-scrollbar">
              {isLoading ? (
                <div className="flex items-center justify-center h-full">
                  <Loader2 size={24} className="animate-spin text-zinc-500" />
                </div>
              ) : content ? (
                <div className="text-sm text-zinc-400 leading-loose">
                  {content.split('\n').map((paragraph, index) => (
                    paragraph.trim() ? (
                      <p key={index} className="mb-5 indent-8">
                        {paragraph}
                      </p>
                    ) : null
                  ))}
                </div>
              ) : (
                <div className="flex items-center justify-center h-full">
                  <p className="text-sm text-zinc-600">暂无内容</p>
                </div>
              )}
            </div>

            {/* 底部信息 */}
            {chapter && (
              <div className="p-4 border-t border-white/[0.08] flex-shrink-0">
                <div className="grid grid-cols-4 gap-4 text-center">
                  <StatItem 
                    label="章节" 
                    value={`#${String(chapter.index + 1).padStart(3, '0')}`} 
                  />
                  <StatItem 
                    label="字数" 
                    value={chapter.char_count.toLocaleString()} 
                  />
                  <StatItem 
                    label="段落" 
                    value={paragraphCount.toString()} 
                  />
                  <StatItem 
                    label="对话" 
                    value={dialogueCount.toString()} 
                  />
                </div>
              </div>
            )}
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}

// 把手组件（面板关闭时显示）
export function PanelHandle({ onClick }: { onClick: () => void }) {
  return (
    <div 
      className="fixed top-1/2 right-0 -translate-y-1/2 z-30 cursor-pointer"
      onClick={onClick}
    >
      <div className="flex items-center bg-[#222225] border border-white/[0.08] rounded-l-lg overflow-hidden shadow-lg">
        <div className="w-6 h-20 flex items-center justify-center hover:bg-[#2a2a2e] transition-colors">
          <ChevronLeft size={16} className="text-zinc-500" />
        </div>
      </div>
    </div>
  );
}

// 统计项
function StatItem({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="text-base font-semibold text-white">{value}</div>
      <div className="text-[10px] text-zinc-500">{label}</div>
    </div>
  );
}

