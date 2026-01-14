/**
 * ShotMediaVersionThumbnails - 分镜媒体版本缩略图组件
 * 
 * 显示分镜的图片/视频版本列表，支持切换查看
 * 特性：横向滚动、选中项居中、生成状态动画、暗色主题风格
 */
import React, { useState, useRef, useEffect } from 'react';
import { motion } from 'framer-motion';
import { Loader2, ImageIcon, Video, Play, X, Plus } from 'lucide-react';
import { getImageUrl } from '@/utils/imageUrl';

// 媒体版本项
export interface MediaVersionItem {
  asset_id: string;
  version: number;
  status: 'pending' | 'generating' | 'completed' | 'failed';
  is_current: boolean;
  file_url: string | null;
  file_path: string | null;
  thumbnail_url?: string | null;
  model_id: string | null;
  prompt_used: string | null;
  created_at: string | null;
}

interface ShotMediaVersionThumbnailsProps {
  /** 版本列表 */
  versions: MediaVersionItem[];
  /** 当前选中查看的版本 asset_id（null = 当前版本） */
  selectedAssetId: string | null;
  /** 选中回调（切换查看） */
  onSelect: (assetId: string | null) => void;
  /** 设为当前版本回调（点击即应用） */
  onSetCurrent?: (assetId: string, version: MediaVersionItem) => void;
  /** 添加本地文件回调（桌面应用使用文件路径） */
  onAddLocal?: (filePath: string) => void;
  /** 媒体类型 */
  mediaType: 'image' | 'video';
  /** 是否正在加载版本列表 */
  isLoading?: boolean;
  /** 禁用状态 */
  disabled?: boolean;
  /** 正在生成中的 asset_id 集合（前端本地状态） */
  generatingAssetIds?: Set<string>;
  /** 是否正在添加 */
  isAdding?: boolean;
}

// Electron API 文件过滤器
const IMAGE_FILTERS = [
  { name: '图片文件', extensions: ['png', 'jpg', 'jpeg', 'webp', 'gif', 'bmp'] }
];
const VIDEO_FILTERS = [
  { name: '视频文件', extensions: ['mp4', 'mov', 'webm', 'avi', 'mkv'] }
];

export default function ShotMediaVersionThumbnails({
  versions,
  selectedAssetId,
  onSelect,
  onSetCurrent,
  onAddLocal,
  mediaType,
  isLoading = false,
  disabled = false,
  generatingAssetIds = new Set(),
  isAdding = false,
}: ShotMediaVersionThumbnailsProps) {
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const itemRefs = useRef<Map<string, HTMLButtonElement>>(new Map());
  const [imageErrors, setImageErrors] = useState<Set<string>>(new Set());

  // 获取当前版本
  const currentVersion = versions.find(v => v.is_current);
  // 当前选中的版本（用于高亮显示）
  const activeAssetId = selectedAssetId ?? currentVersion?.asset_id;

  // ========== 选中项居中滚动 ==========
  useEffect(() => {
    if (!scrollContainerRef.current || !activeAssetId) return;

    const container = scrollContainerRef.current;
    const selectedElement = itemRefs.current.get(activeAssetId);

    if (selectedElement) {
      const containerRect = container.getBoundingClientRect();
      const elementRect = selectedElement.getBoundingClientRect();

      // 计算让元素居中所需的滚动位置
      const scrollLeft = elementRect.left - containerRect.left 
        - (containerRect.width / 2) 
        + (elementRect.width / 2) 
        + container.scrollLeft;

      container.scrollTo({
        left: Math.max(0, scrollLeft),
        behavior: 'smooth',
      });
    }
  }, [activeAssetId]);

  // 设置 item ref
  const setItemRef = (assetId: string, element: HTMLButtonElement | null) => {
    if (element) {
      itemRefs.current.set(assetId, element);
    } else {
      itemRefs.current.delete(assetId);
    }
  };

  // 处理图片加载错误
  const handleImageError = (assetId: string) => {
    setImageErrors(prev => new Set(prev).add(assetId));
  };

  // 获取显示 URL
  // 优先使用本地路径（通过文件服务 API 访问），避免远程 URL 超时
  const getDisplayUrl = (version: MediaVersionItem) => {
    if (mediaType === 'video') {
      // 视频缩略图：优先使用本地缩略图路径，其次使用视频文件本地路径
      // thumbnail_url 实际上是本地路径，需要通过 getImageUrl 转换为可访问的文件服务 URL
      if (version.thumbnail_url) {
        return getImageUrl(null, version.thumbnail_url);
      }
      // 回退：使用视频文件路径（优先本地路径）
      return getImageUrl(null, version.file_path) || getImageUrl(version.file_url, null);
    }
    // 图片：优先使用本地路径
    return getImageUrl(null, version.file_path) || getImageUrl(version.file_url, null);
  };

  // 按版本号倒序排列（最新的在最左边）
  const sortedVersions = [...versions].sort((a, b) => b.version - a.version);

  // 使用 Electron 打开文件选择对话框
  const handleAddClick = async () => {
    if (!onAddLocal || !window.electron?.file?.openFile) {
      console.warn('Electron API 不可用');
      return;
    }

    try {
      const filters = mediaType === 'image' ? IMAGE_FILTERS : VIDEO_FILTERS;
      const filePath = await window.electron.file.openFile({
        title: `选择${mediaType === 'image' ? '图片' : '视频'}文件`,
        filters,
        properties: ['openFile'],
      });

      if (filePath) {
        onAddLocal(filePath);
      }
    } catch (err) {
      console.error('打开文件选择对话框失败:', err);
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-14 text-white/30 text-xs">
        <Loader2 size={14} className="animate-spin mr-2" />
        <span>加载版本列表...</span>
      </div>
    );
  }

  // 渲染添加按钮
  const renderAddButton = () => {
    if (!onAddLocal) return null;

    return (
      <div className="flex flex-col items-center flex-shrink-0">
        <motion.button
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
          onClick={handleAddClick}
          disabled={disabled || isAdding}
          className={`
            relative w-11 h-11 rounded-lg overflow-hidden
            border-2 border-dashed transition-all duration-200 cursor-pointer
            ${mediaType === 'image' 
              ? 'border-violet-500/40 hover:border-violet-500/70 hover:bg-violet-500/10' 
              : 'border-fuchsia-500/40 hover:border-fuchsia-500/70 hover:bg-fuchsia-500/10'
            }
            ${disabled || isAdding ? 'opacity-50 cursor-not-allowed' : ''}
            flex items-center justify-center
          `}
          title={`添加本地${mediaType === 'image' ? '图片' : '视频'}`}
        >
          {isAdding ? (
            <Loader2 
              size={16} 
              className={`animate-spin ${mediaType === 'image' ? 'text-violet-400' : 'text-fuchsia-400'}`} 
            />
          ) : (
            <Plus 
              size={16} 
              className={mediaType === 'image' ? 'text-violet-400/70' : 'text-fuchsia-400/70'} 
            />
          )}
        </motion.button>
        <span className="text-[9px] mt-1 text-white/40">
          添加
        </span>
      </div>
    );
  };

  if (versions.length === 0) {
    return (
      <div className="flex items-center gap-3 h-14">
        {renderAddButton()}
        <span className="text-white/30 text-xs">暂无{mediaType === 'image' ? '图片' : '视频'}版本</span>
      </div>
    );
  }

  return (
    <div
      ref={scrollContainerRef}
      className="flex items-start gap-2 overflow-x-auto pb-1 scrollbar-hide"
      style={{ scrollbarWidth: 'none', msOverflowStyle: 'none' }}
    >
      {sortedVersions.map((version) => {
        const displayUrl = getDisplayUrl(version);
        const hasImage = !!displayUrl && !imageErrors.has(version.asset_id);
        const isSelected = version.asset_id === activeAssetId;
        const isCurrent = version.is_current;
        
        // 判断生成状态：优先后端 status，兼容前端本地 generatingAssetIds
        const isGenerating = version.status === 'generating' 
          || version.status === 'pending'
          || generatingAssetIds.has(version.asset_id);
        const isFailed = version.status === 'failed';

        return (
          <div 
            key={version.asset_id} 
            className="flex flex-col items-center flex-shrink-0"
            data-asset-id={version.asset_id}
          >
            <motion.button
              ref={(el) => setItemRef(version.asset_id, el)}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={() => {
                onSelect(version.asset_id);
                // 如果有 onSetCurrent 回调，且版本已完成，则设为当前版本
                if (onSetCurrent && version.status === 'completed') {
                  onSetCurrent(version.asset_id, version);
                }
              }}
              disabled={disabled}
              className={`
                relative w-11 h-11 rounded-lg overflow-hidden
                border-2 transition-all duration-200 cursor-pointer
                ${isSelected && !isGenerating
                  ? mediaType === 'image' 
                    ? 'border-violet-500 ring-2 ring-violet-500/40' 
                    : 'border-fuchsia-500 ring-2 ring-fuchsia-500/40'
                  : 'border-white/10 hover:border-white/30'
                }
                ${disabled ? 'opacity-50 cursor-not-allowed' : ''}
              `}
              title={`版本 ${version.version}${isCurrent ? ' (当前)' : ''}`}
            >
              {/* 缩略图内容 */}
              {hasImage && !isGenerating ? (
                <>
                  {mediaType === 'video' ? (
                    // 视频缩略图 + 播放图标
                    <>
                      <img
                        src={displayUrl!}
                        alt={`v${version.version}`}
                        className="w-full h-full object-cover"
                        onError={() => handleImageError(version.asset_id)}
                      />
                      <div className="absolute inset-0 flex items-center justify-center bg-black/20">
                        <Play size={12} className="text-white/80 fill-white/80" />
                      </div>
                    </>
                  ) : (
                    <img
                      src={displayUrl!}
                      alt={`v${version.version}`}
                      className="w-full h-full object-cover"
                      onError={() => handleImageError(version.asset_id)}
                    />
                  )}
                </>
              ) : isGenerating ? (
                // 生成中状态 - 带动画效果
                <div className={`w-full h-full flex items-center justify-center ${
                  mediaType === 'image' ? 'bg-violet-500/10' : 'bg-fuchsia-500/10'
                }`}>
                  <motion.div
                    animate={{ rotate: 360 }}
                    transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
                  >
                    <Loader2 
                      size={16} 
                      className={mediaType === 'image' ? 'text-violet-400' : 'text-fuchsia-400'} 
                    />
                  </motion.div>
                </div>
              ) : isFailed ? (
                // 失败状态
                <div className="w-full h-full bg-red-500/10 flex items-center justify-center">
                  <X size={14} className="text-red-400/80" />
                </div>
              ) : (
                // 无图片状态
                <div className="w-full h-full bg-white/[0.03] flex items-center justify-center">
                  {mediaType === 'image' ? (
                    <ImageIcon size={14} className="text-white/20" />
                  ) : (
                    <Video size={14} className="text-white/20" />
                  )}
                </div>
              )}

              {/* 生成中静态边框（无闪烁） */}
              {isGenerating && (
                <div
                  className={`absolute inset-0 rounded-lg border-2 pointer-events-none ${
                    mediaType === 'image' ? 'border-violet-500' : 'border-fuchsia-500'
                  }`}
                />
              )}
            </motion.button>

            {/* 版本标签 */}
            <span className={`text-[9px] mt-1 ${
              isSelected ? 'text-white/70' : 'text-white/40'
            }`}>
              v{version.version}
            </span>
          </div>
        );
      })}

      {/* 添加按钮放在最右侧 */}
      {renderAddButton()}
    </div>
  );
}
