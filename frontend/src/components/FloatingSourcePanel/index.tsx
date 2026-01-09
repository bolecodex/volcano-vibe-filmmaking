/**
 * FloatingSourcePanel - 可拖拽的原文/剧本浮动面板
 * 
 * 特性：
 * - 无遮罩，不阻挡主工作区
 * - 可拖拽移动标题栏
 * - 可拖拽边缘调整大小
 * - 可最小化收起
 * - 支持原文/剧本 Tab 切换
 * - 记忆位置、尺寸和状态
 */
import React, { useState, useRef, useEffect, useCallback } from 'react';
import ReactDOM from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { FileText, X, Minus, Maximize2, GripVertical, ArrowUp, Clapperboard } from 'lucide-react';

interface FloatingSourcePanelProps {
  isOpen: boolean;
  onClose: () => void;
  title?: string;
  content: string | null;        // 原文内容
  screenplay?: string | null;    // 剧本内容
  isLoading?: boolean;
}

type TabType = 'source' | 'screenplay';

// 尺寸限制
const SIZE_LIMITS = {
  minWidth: 280,
  minHeight: 300,
  maxWidth: 800,
  maxHeight: 900,
};

// 默认尺寸
const DEFAULT_SIZE = { width: 400, height: 480 };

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
const saveState = (state: { x: number; y: number; width: number; height: number; tab?: TabType }) => {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {}
};

export default function FloatingSourcePanel({
  isOpen,
  onClose,
  title = '小说原文',
  content,
  screenplay,
  isLoading = false,
}: FloatingSourcePanelProps) {
  // 面板状态
  const [isMinimized, setIsMinimized] = useState(false);
  const [size, setSize] = useState(DEFAULT_SIZE);
  const [position, setPosition] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [isResizing, setIsResizing] = useState(false);
  const [resizeDirection, setResizeDirection] = useState<string>('');
  const [activeTab, setActiveTab] = useState<TabType>('source');

  // Refs
  const panelRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);
  const dragStartRef = useRef({ x: 0, y: 0, posX: 0, posY: 0 });
  const resizeStartRef = useRef({ x: 0, y: 0, width: 0, height: 0, posX: 0, posY: 0 });
  const hasInitialized = useRef(false);

  // 初始化位置和尺寸
  useEffect(() => {
    if (isOpen && !hasInitialized.current) {
      const stored = getStoredState();
      if (stored) {
        setPosition({ x: stored.x, y: stored.y });
        setSize({ width: stored.width || DEFAULT_SIZE.width, height: stored.height || DEFAULT_SIZE.height });
        if (stored.tab) setActiveTab(stored.tab);
      } else {
        // 默认位置：右侧居中
        setPosition({
          x: window.innerWidth - DEFAULT_SIZE.width - 24,
          y: Math.max(80, (window.innerHeight - DEFAULT_SIZE.height) / 2),
        });
      }
      hasInitialized.current = true;
    }
  }, [isOpen]);

  // 保存状态
  useEffect(() => {
    if (hasInitialized.current && !isDragging && !isResizing) {
      saveState({ x: position.x, y: position.y, width: size.width, height: size.height, tab: activeTab });
    }
  }, [position, size, isDragging, isResizing, activeTab]);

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

  // 调整大小处理
  const handleResizeStart = useCallback((e: React.MouseEvent, direction: string) => {
    e.preventDefault();
    e.stopPropagation();
    
    setIsResizing(true);
    setResizeDirection(direction);
    resizeStartRef.current = {
      x: e.clientX,
      y: e.clientY,
      width: size.width,
      height: size.height,
      posX: position.x,
      posY: position.y,
    };
  }, [size, position]);

  useEffect(() => {
    if (!isDragging && !isResizing) return;

    const handleMouseMove = (e: MouseEvent) => {
      if (isDragging) {
        const deltaX = e.clientX - dragStartRef.current.x;
        const deltaY = e.clientY - dragStartRef.current.y;
        
        let newX = dragStartRef.current.posX + deltaX;
        let newY = dragStartRef.current.posY + deltaY;
        
        // 边界约束
        const minVisible = 100;
        newX = Math.max(-size.width + minVisible, Math.min(window.innerWidth - minVisible, newX));
        newY = Math.max(0, Math.min(window.innerHeight - minVisible, newY));
        
        setPosition({ x: newX, y: newY });
      }
      
      if (isResizing) {
        const deltaX = e.clientX - resizeStartRef.current.x;
        const deltaY = e.clientY - resizeStartRef.current.y;
        
        let newWidth = resizeStartRef.current.width;
        let newHeight = resizeStartRef.current.height;
        let newX = resizeStartRef.current.posX;
        let newY = resizeStartRef.current.posY;
        
        // 根据方向调整
        if (resizeDirection.includes('e')) {
          newWidth = Math.max(SIZE_LIMITS.minWidth, Math.min(SIZE_LIMITS.maxWidth, resizeStartRef.current.width + deltaX));
        }
        if (resizeDirection.includes('w')) {
          const widthChange = Math.max(SIZE_LIMITS.minWidth, Math.min(SIZE_LIMITS.maxWidth, resizeStartRef.current.width - deltaX)) - resizeStartRef.current.width;
          newWidth = resizeStartRef.current.width + widthChange;
          newX = resizeStartRef.current.posX - widthChange;
        }
        if (resizeDirection.includes('s')) {
          newHeight = Math.max(SIZE_LIMITS.minHeight, Math.min(SIZE_LIMITS.maxHeight, resizeStartRef.current.height + deltaY));
        }
        if (resizeDirection.includes('n')) {
          const heightChange = Math.max(SIZE_LIMITS.minHeight, Math.min(SIZE_LIMITS.maxHeight, resizeStartRef.current.height - deltaY)) - resizeStartRef.current.height;
          newHeight = resizeStartRef.current.height + heightChange;
          newY = resizeStartRef.current.posY - heightChange;
        }
        
        setSize({ width: newWidth, height: newHeight });
        setPosition({ x: newX, y: newY });
      }
    };

    const handleMouseUp = () => {
      setIsDragging(false);
      setIsResizing(false);
      setResizeDirection('');
    };

    document.addEventListener('mousemove', handleMouseMove);
    document.addEventListener('mouseup', handleMouseUp);
    
    return () => {
      document.removeEventListener('mousemove', handleMouseMove);
      document.removeEventListener('mouseup', handleMouseUp);
    };
  }, [isDragging, isResizing, resizeDirection, size.width]);

  // 滚动到顶部
  const scrollToTop = useCallback(() => {
    contentRef.current?.scrollTo({ top: 0, behavior: 'smooth' });
  }, []);

  // 获取当前显示的内容
  const currentContent = activeTab === 'source' ? content : screenplay;

  // 渲染剧本内容（支持 Markdown 格式）
  const renderScreenplayContent = useCallback(() => {
    if (!screenplay) return null;
    
    const lines = screenplay.split('\n');
    return lines.map((line, idx) => {
      const trimmed = line.trim();
      
      // 标题
      if (trimmed.startsWith('### ')) {
        return (
          <h3 key={idx} className="text-base font-semibold text-white/90 mt-4 mb-2 first:mt-0">
            {trimmed.slice(4)}
          </h3>
        );
      }
      if (trimmed.startsWith('## ')) {
        return (
          <h2 key={idx} className="text-lg font-bold text-white mt-5 mb-3 first:mt-0 border-b border-white/10 pb-1">
            {trimmed.slice(3)}
          </h2>
        );
      }
      if (trimmed.startsWith('# ')) {
        return (
          <h1 key={idx} className="text-xl font-bold text-white mt-5 mb-3 first:mt-0">
            {trimmed.slice(2)}
          </h1>
        );
      }
      
      // 场景标记
      if (trimmed.startsWith('INT.') || trimmed.startsWith('EXT.') || trimmed.startsWith('内景') || trimmed.startsWith('外景')) {
        return (
          <div key={idx} className="mt-4 mb-2 first:mt-0">
            <span className="inline-block px-2 py-1 bg-violet-500/20 text-violet-300 text-xs font-mono rounded border border-violet-500/30">
              {trimmed}
            </span>
          </div>
        );
      }
      
      // 角色名
      if (/^[A-Z\u4e00-\u9fa5]{2,}[:：]/.test(trimmed) || /^\[.+\]$/.test(trimmed)) {
        return (
          <div key={idx} className="mt-3 mb-1">
            <span className="text-amber-400/90 font-medium text-xs">
              {trimmed}
            </span>
          </div>
        );
      }
      
      // 括号内的场景指示
      if (trimmed.startsWith('(') && trimmed.endsWith(')')) {
        return (
          <div key={idx} className="text-white/40 italic text-xs my-1 pl-3">
            {trimmed}
          </div>
        );
      }
      
      // 空行
      if (trimmed === '') {
        return <div key={idx} className="h-2" />;
      }
      
      // 普通段落
      return (
        <p key={idx} className="text-white/70 leading-relaxed mb-1.5 text-xs">
          {line}
        </p>
      );
    });
  }, [screenplay]);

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
              style={{ 
                top: position.y,
                // @ts-ignore - Electron specific CSS property
                WebkitAppRegion: 'no-drag',
              }}
              className="fixed right-0 z-[100] flex items-center gap-2 px-3 py-2 
                       bg-[#1a1a1f]/95 backdrop-blur-xl border border-white/10 
                       rounded-l-lg shadow-xl cursor-pointer
                       hover:bg-[#222228] transition-colors duration-200 group"
            >
              <FileText size={14} className="text-violet-400" />
              <span className="text-xs text-white/70 group-hover:text-white">
                {activeTab === 'source' ? '原文' : '剧本'}
              </span>
              <Maximize2 size={12} className="text-white/40 group-hover:text-white/60" />
            </motion.button>
          ) : (
            /* 浮动面板 */
            <motion.div
              ref={panelRef}
              initial={{ opacity: 0, scale: 0.95, y: 10 }}
              animate={{ 
                opacity: 1, 
                scale: (isDragging || isResizing) ? 1.01 : 1, 
                y: 0,
                boxShadow: (isDragging || isResizing)
                  ? '0 25px 50px -12px rgba(0, 0, 0, 0.6), 0 0 0 1px rgba(168, 85, 247, 0.2)' 
                  : '0 20px 40px -12px rgba(0, 0, 0, 0.5)'
              }}
              exit={{ opacity: 0, scale: 0.95, y: 10 }}
              transition={{ type: 'spring', stiffness: 400, damping: 30 }}
              style={{
                left: position.x,
                top: position.y,
                width: size.width,
                height: size.height,
                // @ts-ignore - Electron specific CSS property
                WebkitAppRegion: 'no-drag',
              }}
              className="fixed z-[100] flex flex-col rounded-xl overflow-hidden
                       bg-gradient-to-b from-[#18181c] to-[#111114] 
                       border border-white/[0.08]"
            >
              {/* 调整大小的边缘拖拽区域 */}
              {/* 四条边 */}
              <div 
                onMouseDown={(e) => handleResizeStart(e, 'n')}
                className="absolute top-0 left-2 right-2 h-1 cursor-n-resize z-10 hover:bg-violet-500/20 transition-colors"
              />
              <div 
                onMouseDown={(e) => handleResizeStart(e, 's')}
                className="absolute bottom-0 left-2 right-2 h-1 cursor-s-resize z-10 hover:bg-violet-500/20 transition-colors"
              />
              <div 
                onMouseDown={(e) => handleResizeStart(e, 'w')}
                className="absolute left-0 top-2 bottom-2 w-1 cursor-w-resize z-10 hover:bg-violet-500/20 transition-colors"
              />
              <div 
                onMouseDown={(e) => handleResizeStart(e, 'e')}
                className="absolute right-0 top-2 bottom-2 w-1 cursor-e-resize z-10 hover:bg-violet-500/20 transition-colors"
              />
              {/* 四个角 */}
              <div 
                onMouseDown={(e) => handleResizeStart(e, 'nw')}
                className="absolute top-0 left-0 w-3 h-3 cursor-nw-resize z-20 hover:bg-violet-500/30 rounded-tl-xl transition-colors"
              />
              <div 
                onMouseDown={(e) => handleResizeStart(e, 'ne')}
                className="absolute top-0 right-0 w-3 h-3 cursor-ne-resize z-20 hover:bg-violet-500/30 rounded-tr-xl transition-colors"
              />
              <div 
                onMouseDown={(e) => handleResizeStart(e, 'sw')}
                className="absolute bottom-0 left-0 w-3 h-3 cursor-sw-resize z-20 hover:bg-violet-500/30 rounded-bl-xl transition-colors"
              />
              <div 
                onMouseDown={(e) => handleResizeStart(e, 'se')}
                className="absolute bottom-0 right-0 w-3 h-3 cursor-se-resize z-20 hover:bg-violet-500/30 rounded-br-xl transition-colors"
              />

              {/* 标题栏 - 可拖拽区域 */}
              <div
                onMouseDown={handleMouseDown}
                className={`flex items-center justify-between px-3 py-2 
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
                  {/* 最小化 */}
                  <button
                    onClick={() => setIsMinimized(true)}
                    className="p-1.5 rounded-md hover:bg-white/[0.06] text-white/40 hover:text-white/60 transition-colors duration-200 cursor-pointer"
                    title="最小化"
                  >
                    <Minus size={13} />
                  </button>
                  {/* 关闭 */}
                  <button
                    onClick={onClose}
                    className="p-1.5 rounded-md hover:bg-red-500/20 text-white/40 hover:text-red-400 transition-colors duration-200 cursor-pointer"
                    title="关闭"
                  >
                    <X size={13} />
                  </button>
                </div>
              </div>

              {/* Tab 切换栏 */}
              <div className="flex items-center gap-1 px-3 py-2 border-b border-white/[0.06]">
                <button
                  onClick={() => setActiveTab('source')}
                  className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md 
                            transition-colors duration-200 cursor-pointer
                            ${activeTab === 'source'
                              ? 'bg-violet-500/20 text-violet-300 border border-violet-500/30'
                              : 'text-white/50 hover:text-white/70 hover:bg-white/[0.04]'
                            }`}
                >
                  <FileText size={12} />
                  原文
                </button>
                <button
                  onClick={() => setActiveTab('screenplay')}
                  className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md 
                            transition-colors duration-200 cursor-pointer
                            ${activeTab === 'screenplay'
                              ? 'bg-violet-500/20 text-violet-300 border border-violet-500/30'
                              : 'text-white/50 hover:text-white/70 hover:bg-white/[0.04]'
                            }`}
                >
                  <Clapperboard size={12} />
                  剧本
                </button>
              </div>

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
                ) : activeTab === 'source' ? (
                  // 原文内容
                  content ? (
                    <div className="text-sm text-white/70 leading-relaxed whitespace-pre-wrap font-sans">
                      {content}
                    </div>
                  ) : (
                    <div className="flex flex-col items-center justify-center h-full text-white/30">
                      <FileText size={32} className="mb-2 opacity-50" />
                      <p className="text-xs">暂无原文内容</p>
                    </div>
                  )
                ) : (
                  // 剧本内容
                  screenplay ? (
                    <div className="prose prose-invert prose-sm max-w-none">
                      {renderScreenplayContent()}
                    </div>
                  ) : (
                    <div className="flex flex-col items-center justify-center h-full text-white/30">
                      <Clapperboard size={32} className="mb-3 opacity-50" />
                      <p className="text-sm font-medium mb-1">剧本暂未生成</p>
                      <p className="text-xs opacity-70">请先点击「开始分析」生成剧本</p>
                    </div>
                  )
                )}
              </div>

              {/* 底部状态栏 */}
              <div className="flex items-center justify-between px-3 py-1.5 border-t border-white/[0.06] bg-white/[0.01]">
                <span className="text-[10px] text-white/30">
                  {currentContent ? `${currentContent.length.toLocaleString()} 字` : ''}
                </span>
                {currentContent && (
                  <button
                    onClick={scrollToTop}
                    className="flex items-center gap-1 text-[10px] text-white/30 hover:text-white/50 
                             transition-colors duration-200 cursor-pointer no-drag"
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
