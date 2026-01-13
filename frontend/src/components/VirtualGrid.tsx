/**
 * VirtualGrid - 虚拟滚动网格组件
 * 
 * 只渲染视口内可见的元素，大幅减少 DOM 节点数量。
 * 适用于大量图片卡片的渲染场景（如角色列表、场景列表等）。
 * 
 * 特性：
 * 1. 虚拟化渲染 - 只渲染可见区域的元素
 * 2. 动态列数 - 根据容器宽度自动计算
 * 3. 平滑滚动 - 预渲染上下缓冲区
 * 4. 响应式 - 支持窗口大小变化
 */
import React, { 
  useRef, 
  useState, 
  useEffect, 
  useCallback, 
  useMemo,
  memo,
  ReactNode 
} from 'react';

interface VirtualGridProps<T> {
  /** 数据数组 */
  items: T[];
  /** 每个项目的唯一标识符 key */
  getItemKey: (item: T, index: number) => string | number;
  /** 渲染单个项目 */
  renderItem: (item: T, index: number) => ReactNode;
  /** 项目宽度（像素） */
  itemWidth: number;
  /** 项目高度（像素） */
  itemHeight: number;
  /** 项目间距（像素） */
  gap?: number;
  /** 容器高度（像素或 CSS 值） */
  height?: number | string;
  /** 自定义容器类名 */
  className?: string;
  /** 容器样式 */
  style?: React.CSSProperties;
  /** 缓冲区大小（视口外预渲染的行数） */
  overscan?: number;
  /** 空数据时的占位内容 */
  emptyContent?: ReactNode;
  /** 加载中状态 */
  loading?: boolean;
  /** 加载中占位内容 */
  loadingContent?: ReactNode;
}

/**
 * VirtualGrid 组件
 * 
 * 使用示例：
 * ```tsx
 * <VirtualGrid
 *   items={characters}
 *   getItemKey={(char) => char.id}
 *   itemWidth={200}
 *   itemHeight={280}
 *   gap={16}
 *   height={600}
 *   renderItem={(char) => (
 *     <CharacterCard character={char} />
 *   )}
 * />
 * ```
 */
function VirtualGridInner<T>({
  items,
  getItemKey,
  renderItem,
  itemWidth,
  itemHeight,
  gap = 16,
  height = '100%',
  className = '',
  style,
  overscan = 3,
  emptyContent,
  loading = false,
  loadingContent,
}: VirtualGridProps<T>) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [containerWidth, setContainerWidth] = useState(0);
  const [scrollTop, setScrollTop] = useState(0);
  const [containerHeight, setContainerHeight] = useState(0);

  // 监听容器尺寸变化
  useEffect(() => {
    if (!containerRef.current) return;

    const updateSize = () => {
      if (containerRef.current) {
        setContainerWidth(containerRef.current.clientWidth);
        setContainerHeight(containerRef.current.clientHeight);
      }
    };

    updateSize();

    const resizeObserver = new ResizeObserver(updateSize);
    resizeObserver.observe(containerRef.current);

    return () => resizeObserver.disconnect();
  }, []);

  // 计算列数
  const columnCount = useMemo(() => {
    if (containerWidth === 0) return 1;
    return Math.max(1, Math.floor((containerWidth + gap) / (itemWidth + gap)));
  }, [containerWidth, itemWidth, gap]);

  // 计算行数
  const rowCount = useMemo(() => {
    return Math.ceil(items.length / columnCount);
  }, [items.length, columnCount]);

  // 计算总高度
  const totalHeight = useMemo(() => {
    return rowCount * itemHeight + Math.max(0, rowCount - 1) * gap;
  }, [rowCount, itemHeight, gap]);

  // 计算可见范围
  const { startRow, endRow, visibleItems } = useMemo(() => {
    const rowHeight = itemHeight + gap;
    const start = Math.max(0, Math.floor(scrollTop / rowHeight) - overscan);
    const visibleRowCount = Math.ceil(containerHeight / rowHeight) + 2 * overscan;
    const end = Math.min(rowCount - 1, start + visibleRowCount);

    const visible: { item: T; index: number; row: number; col: number }[] = [];
    
    for (let row = start; row <= end; row++) {
      for (let col = 0; col < columnCount; col++) {
        const index = row * columnCount + col;
        if (index < items.length) {
          visible.push({
            item: items[index],
            index,
            row,
            col,
          });
        }
      }
    }

    return { startRow: start, endRow: end, visibleItems: visible };
  }, [scrollTop, containerHeight, itemHeight, gap, columnCount, rowCount, items, overscan]);

  // 滚动处理
  const handleScroll = useCallback((e: React.UIEvent<HTMLDivElement>) => {
    setScrollTop(e.currentTarget.scrollTop);
  }, []);

  // 计算项目位置
  const getItemStyle = useCallback((row: number, col: number): React.CSSProperties => {
    const left = col * (itemWidth + gap);
    const top = row * (itemHeight + gap);
    
    return {
      position: 'absolute',
      left,
      top,
      width: itemWidth,
      height: itemHeight,
    };
  }, [itemWidth, itemHeight, gap]);

  // 加载中状态
  if (loading) {
    return (
      <div
        className={`virtual-grid ${className}`}
        style={{
          height,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          ...style,
        }}
      >
        {loadingContent || (
          <div className="text-white/30">加载中...</div>
        )}
      </div>
    );
  }

  // 空数据状态
  if (items.length === 0) {
    return (
      <div
        className={`virtual-grid ${className}`}
        style={{
          height,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          ...style,
        }}
      >
        {emptyContent || (
          <div className="text-white/30">暂无数据</div>
        )}
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      className={`virtual-grid ${className}`}
      style={{
        height,
        overflow: 'auto',
        position: 'relative',
        ...style,
      }}
      onScroll={handleScroll}
    >
      {/* 占位容器 - 撑开滚动高度 */}
      <div
        style={{
          height: totalHeight,
          position: 'relative',
        }}
      >
        {/* 渲染可见项目 */}
        {visibleItems.map(({ item, index, row, col }) => (
          <div
            key={getItemKey(item, index)}
            style={getItemStyle(row, col)}
          >
            {renderItem(item, index)}
          </div>
        ))}
      </div>
    </div>
  );
}

// 使用 memo 优化，泛型需要特殊处理
export const VirtualGrid = memo(VirtualGridInner) as typeof VirtualGridInner;

export default VirtualGrid;
