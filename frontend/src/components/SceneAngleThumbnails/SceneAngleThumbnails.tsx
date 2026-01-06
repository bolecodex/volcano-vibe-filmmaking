/**
 * SceneAngleThumbnails - 场景多角度缩略图组件
 * 
 * 显示场景的主图和多角度图片缩略图，支持切换
 * 特性：横向滚动、选中项居中、暗色主题风格
 */
import React, { useState, useRef, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Loader2, Star, ImageIcon } from 'lucide-react';

export interface CameraAngleItem {
  id: number;
  angle_index: number;
  angle_name: string;
  shot_type?: string;
  prompt?: string;
  image_url?: string | null;
}

interface SceneAngleThumbnailsProps {
  /** 主图 URL */
  mainImageUrl?: string | null;
  /** 多角度镜头列表 */
  cameraAngles: CameraAngleItem[];
  /** 当前选中的索引（-1 表示主图） */
  selectedIndex: number;
  /** 选中回调 */
  onSelect: (index: number) => void;
  /** 正在生成的角度 ID 集合 */
  generatingAngleIds?: Set<number>;
  /** 是否禁用（如正在生成主图时） */
  disabled?: boolean;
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

export default function SceneAngleThumbnails({
  mainImageUrl,
  cameraAngles,
  selectedIndex,
  onSelect,
  generatingAngleIds = new Set(),
  disabled = false,
}: SceneAngleThumbnailsProps) {
  const [imageErrors, setImageErrors] = useState<Set<number>>(new Set());
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const itemRefs = useRef<Map<number, HTMLButtonElement>>(new Map());

  // 处理图片加载错误
  const handleImageError = (index: number) => {
    setImageErrors(prev => new Set(prev).add(index));
  };

  // 主图 URL 处理
  const processedMainUrl = convertToStaticPath(mainImageUrl);
  const hasMainImage = !!processedMainUrl;

  // 选中项居中滚动
  useEffect(() => {
    const container = scrollContainerRef.current;
    if (!container) return;

    // 获取选中项的元素
    const selectedKey = selectedIndex === -1 ? -1 : selectedIndex;
    const selectedElement = itemRefs.current.get(selectedKey);
    
    if (selectedElement) {
      const containerRect = container.getBoundingClientRect();
      const elementRect = selectedElement.getBoundingClientRect();
      
      // 计算需要滚动的距离，使选中项居中
      const scrollLeft = elementRect.left - containerRect.left - (containerRect.width / 2) + (elementRect.width / 2) + container.scrollLeft;
      
      container.scrollTo({
        left: scrollLeft,
        behavior: 'smooth'
      });
    }
  }, [selectedIndex]);

  // 设置 item ref
  const setItemRef = (key: number, element: HTMLButtonElement | null) => {
    if (element) {
      itemRefs.current.set(key, element);
    } else {
      itemRefs.current.delete(key);
    }
  };

  return (
    <div 
      ref={scrollContainerRef}
      className="flex items-center gap-1.5 mt-2 overflow-x-auto scrollbar-hide"
      style={{ scrollbarWidth: 'none', msOverflowStyle: 'none' }}
    >
      {/* 主图缩略图 */}
      <motion.button
        ref={(el) => setItemRef(-1, el)}
        whileHover={{ scale: 1.05 }}
        whileTap={{ scale: 0.95 }}
        onClick={() => onSelect(-1)}
        disabled={disabled}
        className={`
          relative w-9 h-9 rounded-md overflow-hidden flex-shrink-0
          border-2 transition-all duration-200 cursor-pointer
          ${selectedIndex === -1 
            ? 'border-violet-500 ring-1 ring-violet-500/40' 
            : 'border-white/10 hover:border-white/20'
          }
          ${disabled ? 'opacity-50 cursor-not-allowed' : ''}
        `}
        title="主图"
      >
        {hasMainImage ? (
          <>
            <img
              src={processedMainUrl!}
              alt="主图"
              className="w-full h-full object-cover"
              onError={() => handleImageError(-1)}
            />
            {/* 主图标识 */}
            <div className="absolute top-0.5 left-0.5">
              <Star size={8} className="text-amber-400 fill-amber-400 drop-shadow" />
            </div>
          </>
        ) : (
          <div className="w-full h-full bg-white/[0.03] flex items-center justify-center">
            <ImageIcon size={12} className="text-white/20" />
          </div>
        )}
      </motion.button>

      {/* 分隔线 */}
      {cameraAngles.length > 0 && (
        <div className="w-px h-5 bg-white/10 mx-0.5 flex-shrink-0" />
      )}

      {/* 角度缩略图 */}
      {cameraAngles.map((angle) => {
        const angleUrl = convertToStaticPath(angle.image_url);
        const hasImage = !!angleUrl && !imageErrors.has(angle.id);
        const isGenerating = generatingAngleIds.has(angle.id);
        const isSelected = selectedIndex === angle.angle_index;

        return (
          <motion.button
            key={angle.id}
            ref={(el) => setItemRef(angle.angle_index, el)}
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={() => onSelect(angle.angle_index)}
            disabled={disabled}
            className={`
              relative w-9 h-9 rounded-md overflow-hidden flex-shrink-0
              border-2 transition-all duration-200 cursor-pointer
              ${isSelected 
                ? 'border-violet-500 ring-1 ring-violet-500/40' 
                : 'border-white/10 hover:border-white/20'
              }
              ${disabled ? 'opacity-70 cursor-not-allowed' : ''}
            `}
            title={angle.angle_name}
          >
            {hasImage ? (
              <img
                src={angleUrl!}
                alt={angle.angle_name}
                className="w-full h-full object-cover"
                onError={() => handleImageError(angle.id)}
              />
            ) : isGenerating ? (
              <div className="w-full h-full bg-violet-500/10 flex items-center justify-center">
                <Loader2 size={12} className="text-violet-400 animate-spin" />
              </div>
            ) : (
              <div className="w-full h-full bg-white/[0.03] flex items-center justify-center group">
                <span className="text-[7px] text-white/30 leading-none text-center px-0.5 truncate">
                  {angle.angle_name.length > 4 ? angle.angle_name.slice(0, 4) : angle.angle_name}
                </span>
              </div>
            )}
          </motion.button>
        );
      })}
    </div>
  );
}
