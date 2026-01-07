/**
 * FloatingSourcePanel - 可拖拽的原文浮动面板
 * 
 * 特性：
 * - 无遮罩，不阻挡主工作区
 * - 可拖拽移动，支持边界约束
 * - 可最小化收起
 * - 记忆位置和状态
 */
import React, { useState, useRef, useEffect, useCallback } from 'react';
import ReactDOM from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { FileText, X, Minus, Maximize2, GripVertical, Search, ArrowUp } from 'lucide-react';

interface FloatingSourcePanelProps {
  isOpen: boolean;
  onClose: () => void;
  title?: string;
  content: string | null;
  isLoading?: boolean;
}

// 尺寸预设
const SIZE_PRESETS = {
  compact: { width: 320, height: 400 },
  standard: { width: 420, height: 500 },
  wide: { width: 520, height: 600 },
};

type SizePreset = keyof typeof SIZE_PRESETS;

// 存储键
const STORAGE_KEY = 'floating-source-panel-state';

// 获取存储的状态
const getStoredState = () => {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) return JSON.parse(stored);
  } catch {}
  return null;
};

// 保存状态
const saveState = (state: { x: number; y: number; size: SizePreset }) => {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {}
};

export default function FloatingSourcePanel({
  isOpen,
  onClose,
  title = '小说原文',
  content,
  isLoading = false,
}: FloatingSourcePanelProps) {
  // 面板状态
  const [isMinimized, setIsMinimized] = useState(false);
  const [sizePreset, setSizePreset] = useState<SizePreset>('standard');
  const [position, setPosition] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [showSearch, setShowSearch] = useState(false);

  // Refs
  const panelRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);
  const dragStartRef = useRef({ x: 0, y: 0, posX: 0, posY: 0 });
  const hasInitialized = useRef(false);

  // 初始化位置
  useEffect(() => {
    if (isOpen && !hasInitialized.current) {
      const stored = getStoredState();
      if (stored) {
        setPosition({ x: stored.x, y: stored.y });
        setSizePreset(stored.size || 'standard');
      } else {
        // 默认位置：右侧偏下
        const { width, height } = SIZE_PRESETS.standard;
        setPosition({
          x: window.innerWidth - width - 24,
          y: Math.max(80, (window.innerHeight - height) / 2),
        });
      }
      hasInitialized.current = true;
    }
  }, [isOpen]);

  // 保存状态
  useEffect(() => {
    if (hasInitialized.current && !isDragging) {
      saveState({ x: position.x, y: position.y, size: sizePreset });
    }
  }, [position, sizePreset, isDragging]);

  // 拖拽处理
  const handleMouseDown = useCallback((e: React.MouseEvent) => {
    if ((e.target as HTMLElement).closest('.no-drag')) return;
    
    setIsDragging(true);
    dragStartRef.current = {
      x: e.clientX,
      y: e.clientY,
      posX: position.x,
      posY: position.y,
    };
    
    e.preventDefault();
  }, [position]);

  useEffect(() => {
    if (!isDragging) return;

    const handleMouseMove = (e: MouseEvent) => {
      const { width, height } = SIZE_PRESETS[sizePreset];
      const deltaX = e.clientX - dragStartRef.current.x;
      const deltaY = e.clientY - dragStartRef.current.y;
      
      let newX = dragStartRef.current.posX + deltaX;
      let newY = dragStartRef.current.posY + deltaY;
      
      // 边界约束：至少保留 100px 在可视区
      const minVisible = 100;
      newX = Math.max(-width + minVisible, Math.min(window.innerWidth - minVisible, newX));
      newY = Math.max(0, Math.min(window.innerHeight - minVisible, newY));
      
      setPosition({ x: newX, y: newY });
    };

    const handleMouseUp = () => {
      setIsDragging(false);
    };

    document.addEventListener('mousemove', handleMouseMove);
    document.addEventListener('mouseup', handleMouseUp);
    
    return () => {
      document.removeEventListener('mousemove', handleMouseMove);
      document.removeEventListener('mouseup', handleMouseUp);
    };
  }, [isDragging, sizePreset]);

  // 切换尺寸
  const toggleSize = useCallback(() => {
    const sizes: SizePreset[] = ['compact', 'standard', 'wide'];
    const currentIndex = sizes.indexOf(sizePreset);
    const nextIndex = (currentIndex + 1) % sizes.length;
    setSizePreset(sizes[nextIndex]);
  }, [sizePreset]);

  // 双击标题栏切换尺寸
  const handleDoubleClick = useCallback(() => {
    toggleSize();
  }, [toggleSize]);

  // 滚动到顶部
  const scrollToTop = useCallback(() => {
    contentRef.current?.scrollTo({ top: 0, behavior: 'smooth' });
  }, []);

  // 搜索高亮
  const highlightedContent = useCallback(() => {
    if (!content || !searchQuery.trim()) return content;
    
    const regex = new RegExp(`(${searchQuery.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
    return content.split(regex).map((part, i) => 
      regex.test(part) ? (
        <mark key={i} className="bg-violet-500/40 text-white rounded px-0.5">{part}</mark>
      ) : part
    );
  }, [content, searchQuery]);

  const { width, height } = SIZE_PRESETS[sizePreset];

  // 使用 Portal 渲染到 body
  return ReactDOM.createPortal(
    <AnimatePresence>
      {isOpen && (
        <>
          {/* 最小化状态的标签 */}
          {isMinimized ? (
            <motion.button
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              onClick={() => setIsMinimized(false)}
              style={{ top: position.y }}
              className="fixed right-0 z-[100] flex items-center gap-2 px-3 py-2 
                       bg-[#1a1a1f]/95 backdrop-blur-xl border border-white/10 
                       rounded-l-lg shadow-xl cursor-pointer
                       hover:bg-[#222228] transition-colors group"
            >
              <FileText size={14} className="text-violet-400" />
              <span className="text-xs text-white/70 group-hover:text-white">原文</span>
              <Maximize2 size={12} className="text-white/40 group-hover:text-white/60" />
            </motion.button>
          ) : (
            /* 浮动面板 */
            <motion.div
              ref={panelRef}
              initial={{ opacity: 0, scale: 0.95, y: 10 }}
              animate={{ 
                opacity: 1, 
                scale: isDragging ? 1.01 : 1, 
                y: 0,
                boxShadow: isDragging 
                  ? '0 25px 50px -12px rgba(0, 0, 0, 0.6), 0 0 0 1px rgba(168, 85, 247, 0.2)' 
                  : '0 20px 40px -12px rgba(0, 0, 0, 0.5)'
              }}
              exit={{ opacity: 0, scale: 0.95, y: 10 }}
              transition={{ type: 'spring', stiffness: 400, damping: 30 }}
              style={{
                left: position.x,
                top: position.y,
                width,
                height,
              }}
              className="fixed z-[100] flex flex-col rounded-xl overflow-hidden
                       bg-gradient-to-b from-[#18181c] to-[#111114] 
                       border border-white/[0.08]"
            >
              {/* 标题栏 - 可拖拽区域 */}
              <div
                onMouseDown={handleMouseDown}
                onDoubleClick={handleDoubleClick}
                className={`flex items-center justify-between px-3 py-2.5 
                          border-b border-white/[0.06] bg-white/[0.02]
                          ${isDragging ? 'cursor-grabbing' : 'cursor-grab'}`}
              >
                <div className="flex items-center gap-2 min-w-0">
                  <GripVertical size={14} className="text-white/20 flex-shrink-0" />
                  <FileText size={14} className="text-violet-400 flex-shrink-0" />
                  <span className="text-sm font-medium text-white/80 truncate">{title}</span>
                </div>
                
                {/* 控制按钮 */}
                <div className="flex items-center gap-0.5 no-drag">
                  {/* 搜索按钮 */}
                  <button
                    onClick={() => setShowSearch(!showSearch)}
                    className={`p-1.5 rounded-md transition-colors cursor-pointer
                              ${showSearch ? 'bg-violet-500/20 text-violet-400' : 'hover:bg-white/[0.06] text-white/40 hover:text-white/60'}`}
                  >
                    <Search size={13} />
                  </button>
                  {/* 最小化 */}
                  <button
                    onClick={() => setIsMinimized(true)}
                    className="p-1.5 rounded-md hover:bg-white/[0.06] text-white/40 hover:text-white/60 transition-colors cursor-pointer"
                  >
                    <Minus size={13} />
                  </button>
                  {/* 切换尺寸 */}
                  <button
                    onClick={toggleSize}
                    className="p-1.5 rounded-md hover:bg-white/[0.06] text-white/40 hover:text-white/60 transition-colors cursor-pointer"
                    title={`当前: ${sizePreset === 'compact' ? '紧凑' : sizePreset === 'standard' ? '标准' : '宽阔'}`}
                  >
                    <Maximize2 size={13} />
                  </button>
                  {/* 关闭 */}
                  <button
                    onClick={onClose}
                    className="p-1.5 rounded-md hover:bg-red-500/20 text-white/40 hover:text-red-400 transition-colors cursor-pointer"
                  >
                    <X size={13} />
                  </button>
                </div>
              </div>

              {/* 搜索栏 */}
              <AnimatePresence>
                {showSearch && (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    className="border-b border-white/[0.06] overflow-hidden"
                  >
                    <div className="px-3 py-2">
                      <div className="relative">
                        <Search size={12} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-white/30" />
                        <input
                          type="text"
                          value={searchQuery}
                          onChange={(e) => setSearchQuery(e.target.value)}
                          placeholder="搜索原文..."
                          className="w-full pl-7 pr-3 py-1.5 text-xs bg-white/[0.04] border border-white/[0.06] 
                                   rounded-md text-white/80 placeholder:text-white/30
                                   focus:outline-none focus:border-violet-500/40 focus:ring-1 focus:ring-violet-500/20
                                   transition-all no-drag"
                        />
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>

              {/* 内容区 */}
              <div 
                ref={contentRef}
                className="flex-1 overflow-y-auto px-4 py-3 storyboard-scrollbar"
              >
                {isLoading ? (
                  <div className="flex items-center justify-center h-full">
                    <div className="flex flex-col items-center gap-2">
                      <div className="w-5 h-5 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin" />
                      <span className="text-xs text-white/40">加载中...</span>
                    </div>
                  </div>
                ) : content ? (
                  <div className="text-sm text-white/70 leading-relaxed whitespace-pre-wrap font-sans">
                    {highlightedContent()}
                  </div>
                ) : (
                  <div className="flex flex-col items-center justify-center h-full text-white/30">
                    <FileText size={32} className="mb-2 opacity-50" />
                    <p className="text-xs">暂无原文内容</p>
                  </div>
                )}
              </div>

              {/* 底部状态栏 */}
              <div className="flex items-center justify-between px-3 py-2 border-t border-white/[0.06] bg-white/[0.01]">
                <span className="text-[10px] text-white/30">
                  {content ? `${content.length.toLocaleString()} 字` : ''}
                </span>
                {content && (
                  <button
                    onClick={scrollToTop}
                    className="flex items-center gap-1 text-[10px] text-white/30 hover:text-white/50 
                             transition-colors cursor-pointer no-drag"
                  >
                    <ArrowUp size={10} />
                    回到顶部
                  </button>
                )}
              </div>
            </motion.div>
          )}
        </>
      )}
    </AnimatePresence>,
    document.body
  );
}

