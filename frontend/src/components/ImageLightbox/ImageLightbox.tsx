/**
 * ImageLightbox - 图片画廊放大查看弹窗
 * 
 * 支持多图切换、缩略图导航、键盘操作
 * 点击空白区域关闭，无关闭按钮
 */
import React, { useEffect, useCallback, useRef } from 'react';
import { createPortal } from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { ChevronLeft, ChevronRight, Star, ImageIcon, Loader2, XCircle } from 'lucide-react';

export interface LightboxImage {
  url: string | null;
  label: string;
  isMain?: boolean;
  status?: 'pending' | 'generating' | 'completed' | 'failed';
}

interface ImageLightboxProps {
  isOpen: boolean;
  /** 图片列表 */
  images: LightboxImage[];
  /** 当前选中索引 */
  currentIndex: number;
  /** 切换索引回调 */
  onIndexChange: (index: number) => void;
  /** 关闭回调 */
  onClose: () => void;
}

// 将本地路径转换为静态路径
const convertToStaticPath = (path: string | null | undefined): string | null => {
  if (!path) return null;
  if (path.startsWith('http://') || path.startsWith('https://')) return path;
  const outputMatch = path.match(/output[/\\](.+)$/);
  if (outputMatch) {
    return `http://127.0.0.1:8765/static/output/${outputMatch[1].replace(/\\/g, '/')}`;
  }
  return null;
};

export default function ImageLightbox({
  isOpen,
  images,
  currentIndex,
  onIndexChange,
  onClose,
}: ImageLightboxProps) {
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const itemRefs = useRef<Map<number, HTMLButtonElement>>(new Map());

  const currentImage = images[currentIndex];
  const currentUrl = convertToStaticPath(currentImage?.url);

  // 键盘导航
  const handleKeyDown = useCallback((e: KeyboardEvent) => {
    if (!isOpen) return;
    
    if (e.key === 'Escape') {
      onClose();
    } else if (e.key === 'ArrowLeft') {
      e.preventDefault();
      if (currentIndex > 0) {
        onIndexChange(currentIndex - 1);
      }
    } else if (e.key === 'ArrowRight') {
      e.preventDefault();
      if (currentIndex < images.length - 1) {
        onIndexChange(currentIndex + 1);
      }
    }
  }, [isOpen, currentIndex, images.length, onIndexChange, onClose]);

  useEffect(() => {
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [handleKeyDown]);

  // 选中项居中滚动
  useEffect(() => {
    if (!isOpen) return;
    
    const container = scrollContainerRef.current;
    const selectedElement = itemRefs.current.get(currentIndex);
    
    if (container && selectedElement) {
      const containerRect = container.getBoundingClientRect();
      const elementRect = selectedElement.getBoundingClientRect();
      const scrollLeft = elementRect.left - containerRect.left - (containerRect.width / 2) + (elementRect.width / 2) + container.scrollLeft;
      
      container.scrollTo({
        left: scrollLeft,
        behavior: 'smooth'
      });
    }
  }, [currentIndex, isOpen]);

  // 设置 item ref
  const setItemRef = (index: number, element: HTMLButtonElement | null) => {
    if (element) {
      itemRefs.current.set(index, element);
    } else {
      itemRefs.current.delete(index);
    }
  };

  const goToPrev = () => {
    if (currentIndex > 0) {
      onIndexChange(currentIndex - 1);
    }
  };

  const goToNext = () => {
    if (currentIndex < images.length - 1) {
      onIndexChange(currentIndex + 1);
    }
  };

  if (!isOpen || images.length === 0) return null;

  return createPortal(
    <AnimatePresence>
      {isOpen && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.15 }}
          className="fixed inset-0 z-[99999] flex flex-col items-center justify-center bg-black/90"
          onClick={onClose}
        >
          {/* 主图区域 - 不阻止冒泡，让点击空白处可以关闭 */}
          <div 
            className="relative flex-1 flex items-center justify-center w-full px-16"
          >
            {/* 左切换按钮 */}
            {currentIndex > 0 && (
              <motion.button
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                whileHover={{ scale: 1.1 }}
                whileTap={{ scale: 0.9 }}
                onClick={(e) => { e.stopPropagation(); goToPrev(); }}
                className="absolute left-4 p-3 rounded-full bg-white/10 hover:bg-white/20 transition-colors cursor-pointer"
              >
                <ChevronLeft size={28} className="text-white" />
              </motion.button>
            )}

            {/* 图片 - 点击图片不关闭 */}
            <AnimatePresence mode="wait">
              <motion.div
                key={currentIndex}
                initial={{ opacity: 0, scale: 0.95 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.95 }}
                transition={{ duration: 0.15 }}
                className="relative"
                onClick={(e) => e.stopPropagation()}
              >
                {currentUrl ? (
                  <img
                    src={currentUrl}
                    alt={currentImage?.label || '图片预览'}
                    className="max-w-[75vw] max-h-[70vh] object-contain rounded-xl shadow-2xl"
                  />
                ) : currentImage?.status === 'generating' ? (
                  /* 图片生成中 */
                  <div className="w-[400px] h-[300px] bg-white/5 rounded-xl flex flex-col items-center justify-center">
                    <motion.div
                      animate={{ rotate: 360 }}
                      transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
                      className="mb-4"
                    >
                      <Loader2 size={48} className="text-purple-400" />
                    </motion.div>
                    <span className="text-white/60 text-sm">图片生成中...</span>
                    <div className="flex items-center gap-1 mt-2">
                      {[0, 1, 2].map((i) => (
                        <motion.div
                          key={i}
                          className="w-1.5 h-1.5 rounded-full bg-purple-400"
                          animate={{ opacity: [0.3, 1, 0.3] }}
                          transition={{ duration: 1, repeat: Infinity, delay: i * 0.2 }}
                        />
                      ))}
                    </div>
                  </div>
                ) : currentImage?.status === 'failed' ? (
                  /* 图片生成失败 */
                  <div className="w-[400px] h-[300px] bg-white/5 rounded-xl flex flex-col items-center justify-center">
                    <XCircle size={48} className="text-red-400/60 mb-3" />
                    <span className="text-red-300/80 text-sm">图片生成失败</span>
                    <span className="text-white/30 text-xs mt-2">请关闭弹窗后点击重绘按钮重试</span>
                  </div>
                ) : (
                  <div className="w-[400px] h-[300px] bg-white/5 rounded-xl flex flex-col items-center justify-center">
                    <ImageIcon size={48} className="text-white/20 mb-3" />
                    <span className="text-white/40 text-sm">暂无图片</span>
                  </div>
                )}
              </motion.div>
            </AnimatePresence>

            {/* 右切换按钮 */}
            {currentIndex < images.length - 1 && (
              <motion.button
                initial={{ opacity: 0, x: 10 }}
                animate={{ opacity: 1, x: 0 }}
                whileHover={{ scale: 1.1 }}
                whileTap={{ scale: 0.9 }}
                onClick={(e) => { e.stopPropagation(); goToNext(); }}
                className="absolute right-4 p-3 rounded-full bg-white/10 hover:bg-white/20 transition-colors cursor-pointer"
              >
                <ChevronRight size={28} className="text-white" />
              </motion.button>
            )}
          </div>

          {/* 底部缩略图导航 */}
          <div 
            className="w-full py-4 px-8"
            onClick={(e) => e.stopPropagation()}
          >
            <div 
              ref={scrollContainerRef}
              className="flex items-center justify-center gap-2 overflow-x-auto scrollbar-hide"
              style={{ scrollbarWidth: 'none', msOverflowStyle: 'none' }}
            >
              {images.map((img, index) => {
                const imgUrl = convertToStaticPath(img.url);
                const isSelected = index === currentIndex;
                
                return (
                  <motion.button
                    key={index}
                    ref={(el) => setItemRef(index, el)}
                    whileHover={{ scale: 1.05 }}
                    whileTap={{ scale: 0.95 }}
                    onClick={() => onIndexChange(index)}
                    className={`
                      relative w-14 h-14 rounded-lg overflow-hidden flex-shrink-0 cursor-pointer
                      border-2 transition-all duration-200
                      ${isSelected 
                        ? 'border-violet-500 ring-2 ring-violet-500/40' 
                        : 'border-white/20 hover:border-white/40'
                      }
                    `}
                  >
                    {imgUrl ? (
                      <>
                        <img
                          src={imgUrl}
                          alt={img.label}
                          className="w-full h-full object-cover"
                        />
                        {/* 主图星标 */}
                        {img.isMain && (
                          <div className="absolute top-0.5 left-0.5">
                            <Star size={10} className="text-amber-400 fill-amber-400 drop-shadow" />
                          </div>
                        )}
                      </>
                    ) : img.status === 'generating' ? (
                      <div className="w-full h-full bg-purple-500/10 flex items-center justify-center">
                        <Loader2 size={14} className="text-purple-400 animate-spin" />
                      </div>
                    ) : img.status === 'failed' ? (
                      <div className="w-full h-full bg-red-500/10 flex items-center justify-center">
                        <XCircle size={14} className="text-red-400" />
                      </div>
                    ) : (
                      <div className="w-full h-full bg-white/5 flex items-center justify-center">
                        <ImageIcon size={16} className="text-white/20" />
                      </div>
                    )}
                  </motion.button>
                );
              })}
            </div>
            
            {/* 当前图片标签 */}
            <div className="text-center mt-2">
              <span className="text-white/60 text-sm">
                {currentImage?.label}
                <span className="text-white/30 ml-2">
                  {currentIndex + 1} / {images.length}
                </span>
              </span>
            </div>
          </div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body
  );
}
