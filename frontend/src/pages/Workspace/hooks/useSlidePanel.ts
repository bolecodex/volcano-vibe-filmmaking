/**
 * 推拉门面板状态管理 Hook
 */
import { useState, useCallback } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/services/api';

interface UseSlidePanelOptions {
  totalChapters: number;
}

export function useSlidePanel({ totalChapters }: UseSlidePanelOptions) {
  const [isOpen, setIsOpen] = useState(false);
  const [selectedChapterId, setSelectedChapterId] = useState<number | null>(null);

  // 获取章节详情
  const { data: chapterDetail, isLoading: isDetailLoading } = useQuery({
    queryKey: ['chapterDetail', selectedChapterId],
    queryFn: () => api.getChapterContent(selectedChapterId!),
    enabled: isOpen && selectedChapterId !== null,
    staleTime: 60000, // 缓存 1 分钟
  });

  // 打开面板
  const openPanel = useCallback((chapterId: number) => {
    setSelectedChapterId(chapterId);
    setIsOpen(true);
  }, []);

  // 关闭面板
  const closePanel = useCallback(() => {
    setIsOpen(false);
    // 延迟清除选中ID，等动画结束
    setTimeout(() => {
      setSelectedChapterId(null);
    }, 300);
  }, []);

  // 上一章
  const goToPrev = useCallback(() => {
    if (selectedChapterId !== null && selectedChapterId > 0) {
      setSelectedChapterId(selectedChapterId - 1);
    }
  }, [selectedChapterId]);

  // 下一章
  const goToNext = useCallback(() => {
    if (selectedChapterId !== null && selectedChapterId < totalChapters - 1) {
      setSelectedChapterId(selectedChapterId + 1);
    }
  }, [selectedChapterId, totalChapters]);

  return {
    isOpen,
    selectedChapterId,
    chapterDetail: chapterDetail || null,
    isDetailLoading,
    openPanel,
    closePanel,
    goToPrev,
    goToNext,
  };
}

