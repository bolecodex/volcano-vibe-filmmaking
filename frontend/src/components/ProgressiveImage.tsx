/**
 * ProgressiveImage - 渐进式图片加载组件
 * 
 * 特性：
 * 1. 支持 blur 占位图 -> 缩略图 -> 原图的渐进式加载
 * 2. 懒加载（IntersectionObserver）
 * 3. 加载状态和错误处理
 * 4. 平滑的淡入动画
 */
import React, { useState, useEffect, useRef, useCallback, memo } from 'react';
import { 
  getThumbnailUrl, 
  getSuggestedThumbnailSize,
  Thumbnails,
  ThumbnailSize 
} from '../utils/imageUrl';

interface ProgressiveImageProps {
  /** 多尺寸缩略图对象 */
  thumbnails?: Thumbnails | null;
  /** 原图 URL */
  src?: string | null;
  /** 图片 alt 文本 */
  alt?: string;
  /** 容器宽度（用于自动选择缩略图尺寸） */
  width?: number | string;
  /** 容器高度 */
  height?: number | string;
  /** 指定使用的缩略图尺寸，不指定则根据 width 自动选择 */
  thumbnailSize?: ThumbnailSize;
  /** 图片填充模式 */
  objectFit?: 'cover' | 'contain' | 'fill' | 'none';
  /** 自定义类名 */
  className?: string;
  /** 容器样式 */
  style?: React.CSSProperties;
  /** 是否禁用懒加载 */
  eager?: boolean;
  /** 加载完成回调 */
  onLoad?: () => void;
  /** 加载错误回调 */
  onError?: () => void;
  /** 点击回调 */
  onClick?: () => void;
  /** 占位图背景色 */
  placeholderColor?: string;
}

/**
 * ProgressiveImage 组件
 * 
 * 使用示例：
 * ```tsx
 * <ProgressiveImage
 *   thumbnails={item.thumbnails}
 *   src={item.image_url}
 *   width={300}
 *   alt={item.name}
 *   className="rounded-lg"
 * />
 * ```
 */
export const ProgressiveImage = memo(function ProgressiveImage({
  thumbnails,
  src,
  alt = '',
  width,
  height,
  thumbnailSize,
  objectFit = 'cover',
  className = '',
  style,
  eager = false,
  onLoad,
  onError,
  onClick,
  placeholderColor = '#1a1a1f',
}: ProgressiveImageProps) {
  const [isInView, setIsInView] = useState(eager);
  const [isLoaded, setIsLoaded] = useState(false);
  const [hasError, setHasError] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const imgRef = useRef<HTMLImageElement>(null);

  // 计算最终显示的图片 URL
  const displayWidth = typeof width === 'number' ? width : 300;
  const size = thumbnailSize || getSuggestedThumbnailSize(displayWidth);
  const imageUrl = getThumbnailUrl(thumbnails, size, src);
  const blurUrl = thumbnails?.blur || null;

  // 懒加载：IntersectionObserver
  useEffect(() => {
    if (eager || isInView) return;

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setIsInView(true);
          observer.disconnect();
        }
      },
      {
        rootMargin: '100px', // 提前 100px 开始加载
        threshold: 0.01,
      }
    );

    if (containerRef.current) {
      observer.observe(containerRef.current);
    }

    return () => observer.disconnect();
  }, [eager, isInView]);

  // 处理图片加载完成
  const handleLoad = useCallback(() => {
    setIsLoaded(true);
    setHasError(false);
    onLoad?.();
  }, [onLoad]);

  // 处理图片加载错误
  const handleError = useCallback(() => {
    setHasError(true);
    setIsLoaded(false);
    onError?.();
  }, [onError]);

  // 容器样式
  const containerStyle: React.CSSProperties = {
    position: 'relative',
    width: width || '100%',
    height: height || 'auto',
    overflow: 'hidden',
    backgroundColor: placeholderColor,
    ...style,
  };

  // 图片基础样式
  const imgBaseStyle: React.CSSProperties = {
    position: 'absolute',
    top: 0,
    left: 0,
    width: '100%',
    height: '100%',
    objectFit,
  };

  return (
    <div
      ref={containerRef}
      className={`progressive-image ${className}`}
      style={containerStyle}
      onClick={onClick}
    >
      {/* Blur 占位图 - 始终显示直到主图加载完成 */}
      {blurUrl && !isLoaded && (
        <img
          src={blurUrl}
          alt=""
          aria-hidden="true"
          style={{
            ...imgBaseStyle,
            filter: 'blur(20px)',
            transform: 'scale(1.1)', // 略微放大以覆盖模糊边缘
          }}
        />
      )}

      {/* 主图片 - 仅在视口内时加载 */}
      {isInView && imageUrl && !hasError && (
        <img
          ref={imgRef}
          src={imageUrl}
          alt={alt}
          onLoad={handleLoad}
          onError={handleError}
          loading={eager ? 'eager' : 'lazy'}
          decoding="async"
          style={{
            ...imgBaseStyle,
            opacity: isLoaded ? 1 : 0,
            transition: 'opacity 0.3s ease-in-out',
          }}
        />
      )}

      {/* 错误状态 */}
      {hasError && (
        <div
          style={{
            ...imgBaseStyle,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: 'rgba(255,255,255,0.3)',
            fontSize: '12px',
          }}
        >
          加载失败
        </div>
      )}

      {/* 加载指示器 - 当没有 blur 且正在加载时显示 */}
      {isInView && !isLoaded && !hasError && !blurUrl && (
        <div
          style={{
            ...imgBaseStyle,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <div
            style={{
              width: '24px',
              height: '24px',
              border: '2px solid rgba(255,255,255,0.1)',
              borderTopColor: 'rgba(255,255,255,0.3)',
              borderRadius: '50%',
              animation: 'spin 1s linear infinite',
            }}
          />
        </div>
      )}

      <style>{`
        @keyframes spin {
          to { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  );
});

export default ProgressiveImage;
