/**
 * AssetPanel - 资源库面板组件（剪映风格）
 * 
 * 功能：
 * - 按分镜头分组展示资源（包括历史版本）
 * - 支持全部/图片/视频筛选
 * - 显示视频真实时长
 * - 点击资源在预览区展示
 * - 支持拖拽到时间轴
 * - 支持本地文件拖入
 */
import React, { useState, useMemo, useCallback } from 'react';
import { motion } from 'framer-motion';
import {
  FolderOpen,
  Image as ImageIcon,
  Video,
  Loader2,
  Upload,
} from 'lucide-react';
import type { AssetPanelProps } from '../types';
import { getImageUrl } from '@/utils/imageUrl';

// 筛选类型
type FilterType = 'all' | 'image' | 'video';

// 后端返回的资源数据类型
interface ShotAssetData {
  asset_id: string;
  shot_id: number;
  scene_id: number;
  shot_number: number;
  asset_type: 'image' | 'video';
  file_url: string | null;
  file_path: string | null;
  thumbnail_url: string | null;
  duration_seconds: number | null;
  is_current: boolean;
  created_at: string | null;
}

// 媒体项（展示用）
interface MediaItem {
  id: string;
  shotId: number;
  sceneId: number;
  shotNumber: number;
  type: 'image' | 'video';
  url: string;
  thumbnailUrl: string;
  duration?: number;
  filePath?: string;  // 本地文件路径（用于导出到剪映）
}

// 分镜头分组
interface ShotGroup {
  shotId: number;
  sceneId: number;
  shotNumber: number;
  label: string;
  videos: MediaItem[];
  images: MediaItem[];
}

// 资源卡片组件
const AssetCard = ({
  item,
  onClick,
  onDragStart,
  isSelected = false,
}: {
  item: MediaItem;
  onClick: () => void;
  onDragStart: (e: React.DragEvent) => void;
  isSelected?: boolean;
}) => {
  const isVideo = item.type === 'video';
  const [videoDuration, setVideoDuration] = React.useState<number | undefined>(item.duration);
  const videoRef = React.useRef<HTMLVideoElement>(null);

  // 动态获取视频时长
  React.useEffect(() => {
    if (!isVideo || item.duration) return;
    
    const video = videoRef.current;
    if (!video) return;
    
    const handleLoadedMetadata = () => {
      if (video.duration && isFinite(video.duration)) {
        setVideoDuration(video.duration);
      }
    };
    
    video.addEventListener('loadedmetadata', handleLoadedMetadata);
    
    // 如果已经加载了元数据
    if (video.readyState >= 1 && video.duration && isFinite(video.duration)) {
      setVideoDuration(video.duration);
    }
    
    return () => {
      video.removeEventListener('loadedmetadata', handleLoadedMetadata);
    };
  }, [isVideo, item.duration, item.url]);

  const handleDragStart = (e: React.DragEvent) => {
    e.dataTransfer.setData('application/json', JSON.stringify({
      shot: {
        shotId: item.shotId,
        sceneId: item.sceneId,
        shotNumber: item.shotNumber,
        sceneName: `场景${item.sceneId}`,
        imageUrl: item.type === 'image' ? item.url : item.thumbnailUrl,
        videoUrl: item.type === 'video' ? item.url : null,
        filePath: item.filePath,  // 本地文件路径（用于导出到剪映）
        defaultDuration: videoDuration || item.duration || 5,
      },
      type: item.type,
    }));
    e.dataTransfer.effectAllowed = 'copy';
    onDragStart(e);
  };

  return (
    <motion.div
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      className={`relative aspect-video rounded overflow-hidden cursor-pointer bg-[#1a1a24] ${
        isSelected ? 'ring-2 ring-cyan-400' : ''
      }`}
      onClick={onClick}
      draggable
      onDragStart={handleDragStart}
    >
      {/* 媒体内容 */}
      {isVideo && item.url ? (
        <video
          ref={videoRef}
          src={item.url}
          className="w-full h-full object-cover"
          muted
          preload="metadata"
        />
      ) : item.thumbnailUrl ? (
        <img
          src={item.thumbnailUrl}
          alt=""
          className="w-full h-full object-cover"
          loading="lazy"
        />
      ) : (
        <div className="w-full h-full flex items-center justify-center">
          <ImageIcon size={14} className="text-white/20" />
        </div>
      )}

      {/* 右上角标识 - 视频显示真实时长，图片显示图标 */}
      <div className="absolute top-0.5 right-0.5 px-1 py-0.5 rounded bg-black/60 backdrop-blur-sm">
        {isVideo ? (
          <span className="text-[8px] text-white/90 font-medium">
            {videoDuration ? `${videoDuration.toFixed(1)}s` : (item.duration ? `${item.duration.toFixed(1)}s` : '...')}
          </span>
        ) : (
          <ImageIcon size={8} className="text-white/70" />
        )}
      </div>
    </motion.div>
  );
};

// 分镜头组组件
const ShotGroupSection = ({
  group,
  filterType,
  onAssetClick,
  onAssetDragStart,
  selectedAssetId,
}: {
  group: ShotGroup;
  filterType: FilterType;
  onAssetClick: (item: MediaItem) => void;
  onAssetDragStart: (item: MediaItem, e: React.DragEvent) => void;
  selectedAssetId?: string | null;
}) => {
  // 根据筛选类型获取要显示的媒体项
  const displayItems = useMemo(() => {
    if (filterType === 'video') {
      return group.videos;
    }
    if (filterType === 'image') {
      return group.images;
    }
    // 全部模式：视频在前，图片在后
    return [...group.videos, ...group.images];
  }, [group, filterType]);

  // 如果没有内容则不渲染
  if (displayItems.length === 0) {
    return null;
  }

  return (
    <div className="mb-3">
      {/* 分镜头标题 + 分隔线 */}
      <div className="flex items-center gap-2 mb-2 px-1">
        <span className="text-[10px] text-white/30 font-medium flex-shrink-0">
          {group.label}
        </span>
        <div className="flex-1 h-px bg-white/[0.06]" />
      </div>

      {/* 三列网格 */}
      <div className="grid grid-cols-3 gap-1.5">
        {displayItems.map(item => (
          <AssetCard
            key={item.id}
            item={item}
            onClick={() => onAssetClick(item)}
            onDragStart={(e) => onAssetDragStart(item, e)}
            isSelected={selectedAssetId === item.id}
          />
        ))}
      </div>
    </div>
  );
};

// 主组件
export default function AssetPanel({
  scenes,
  isCollapsed,
  onToggleCollapse,
  onAssetDragStart,
  onAssetDoubleClick,
  onGoToShot,
  selectedAsset,
  onSelectAsset,
  shotAssets = [],
  isLoadingAssets = false,
  onLocalFilesImport,
}: AssetPanelProps & {
  selectedAsset?: MediaItem | null;
  onSelectAsset?: (asset: MediaItem | null) => void;
  shotAssets?: ShotAssetData[];
  isLoadingAssets?: boolean;
  onLocalFilesImport?: (files: File[]) => void;
}) {
  const [filterType, setFilterType] = useState<FilterType>('all');
  const [isDragOver, setIsDragOver] = useState(false);
  
  // 本地文件拖入处理
  const handleDragEnter = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    // 检查是否是文件
    if (e.dataTransfer.types.includes('Files')) {
      setIsDragOver(true);
    }
  }, []);
  
  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.dataTransfer.types.includes('Files')) {
      e.dataTransfer.dropEffect = 'copy';
    }
  }, []);
  
  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);
  }, []);
  
  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      const files: File[] = [];
      for (let i = 0; i < e.dataTransfer.files.length; i++) {
        const file = e.dataTransfer.files[i];
        if (file.type.startsWith('image/') || file.type.startsWith('video/')) {
          files.push(file);
        }
      }
      if (files.length > 0 && onLocalFilesImport) {
        onLocalFilesImport(files);
      }
    }
  }, [onLocalFilesImport]);

  // 按分镜头分组资源（使用新的 shotAssets 数据）
  const shotGroups = useMemo(() => {
    const groupMap = new Map<number, ShotGroup>();
    
    // 按 shot_id 分组
    shotAssets.forEach(asset => {
      // 只处理有 URL 的资源
      if (!asset.file_url && !asset.file_path) return;
      
      // 使用 getImageUrl 转换路径为可访问的 HTTP URL
      const url = getImageUrl(asset.file_url, asset.file_path);
      if (!url) return;
      
      // 缩略图也需要转换
      const thumbnailUrl = asset.thumbnail_url 
        ? getImageUrl(asset.thumbnail_url, null) || url
        : url;
      
      let group = groupMap.get(asset.shot_id);
      if (!group) {
        group = {
          shotId: asset.shot_id,
          sceneId: asset.scene_id,
          shotNumber: asset.shot_number,
          label: `S${asset.scene_id} #${asset.shot_number}`,
          videos: [],
          images: [],
        };
        groupMap.set(asset.shot_id, group);
      }
      
      const mediaItem: MediaItem = {
        id: asset.asset_id,
        shotId: asset.shot_id,
        sceneId: asset.scene_id,
        shotNumber: asset.shot_number,
        type: asset.asset_type,
        url: url,
        thumbnailUrl: thumbnailUrl,
        duration: asset.duration_seconds || undefined,
        filePath: asset.file_path || undefined,  // 保存本地文件路径
      };
      
      if (asset.asset_type === 'video') {
        group.videos.push(mediaItem);
      } else {
        group.images.push(mediaItem);
      }
    });
    
    // 转换为数组并按 scene_id, shot_number 排序
    return Array.from(groupMap.values()).sort((a, b) => {
      if (a.sceneId !== b.sceneId) return a.sceneId - b.sceneId;
      return a.shotNumber - b.shotNumber;
    });
  }, [shotAssets]);

  // 根据筛选类型过滤分组
  const filteredGroups = useMemo(() => {
    return shotGroups.filter(group => {
      if (filterType === 'video') return group.videos.length > 0;
      if (filterType === 'image') return group.images.length > 0;
      return group.videos.length > 0 || group.images.length > 0;
    });
  }, [shotGroups, filterType]);

  // 统计
  const stats = useMemo(() => {
    let images = 0;
    let videos = 0;
    shotGroups.forEach(g => {
      images += g.images.length;
      videos += g.videos.length;
    });
    return { images, videos, total: images + videos };
  }, [shotGroups]);

  const handleAssetClick = (item: MediaItem) => {
    onSelectAsset?.(item);
  };

  const handleAssetDragStart = (item: MediaItem, e: React.DragEvent) => {
    onAssetDragStart(item as any, item.type);
  };

  return (
    <div 
      className={`w-[340px] flex-shrink-0 border-r border-white/[0.06] bg-[#0d0d14] flex flex-col relative h-full overflow-hidden ${
        isDragOver ? 'ring-2 ring-inset ring-cyan-400/50' : ''
      }`}
      onDragEnter={handleDragEnter}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
    >
      {/* 头部 */}
      <div className="flex-shrink-0 h-9 flex items-center justify-between px-3 border-b border-white/[0.06]">
        <div className="flex items-center gap-2">
          <FolderOpen size={13} className="text-cyan-400" />
          <span className="text-[11px] font-medium text-white/80">素材</span>
        </div>
        <div className="flex items-center gap-2 text-[10px] text-white/40">
          <div className="flex items-center gap-1">
            <ImageIcon size={10} />
            <span>{stats.images}</span>
          </div>
          <div className="flex items-center gap-1">
            <Video size={10} />
            <span>{stats.videos}</span>
          </div>
        </div>
      </div>

      {/* Tab 筛选 */}
      <div className="flex-shrink-0 px-3 py-2 border-b border-white/[0.04]">
        <div className="flex items-center gap-1">
          {(['all', 'image', 'video'] as FilterType[]).map(type => (
            <button
              key={type}
              onClick={() => setFilterType(type)}
              className={`
                px-2.5 py-1 rounded text-[10px] transition-colors
                ${filterType === type 
                  ? 'bg-cyan-500/15 text-cyan-400' 
                  : 'text-white/40 hover:text-white/60 hover:bg-white/[0.03]'
                }
              `}
            >
              {type === 'all' ? '全部' : type === 'image' ? '图片' : '视频'}
            </button>
          ))}
        </div>
      </div>

      {/* 分镜头分组列表 */}
      <div className="flex-1 min-h-0 overflow-y-auto px-2 py-2 scrollbar-thin scrollbar-thumb-white/10 scrollbar-track-transparent">
        {isLoadingAssets ? (
          <div className="flex flex-col items-center justify-center h-32 text-white/30">
            <Loader2 size={24} className="mb-2 animate-spin" />
            <span className="text-xs">加载素材中...</span>
          </div>
        ) : filteredGroups.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-32 text-white/30">
            <FolderOpen size={24} className="mb-2 opacity-50" />
            <span className="text-xs">暂无可用素材</span>
            <span className="text-[10px] mt-1">拖入本地图片/视频</span>
          </div>
        ) : (
          filteredGroups.map(group => (
            <ShotGroupSection
              key={`${group.sceneId}-${group.shotId}`}
              group={group}
              filterType={filterType}
              onAssetClick={handleAssetClick}
              onAssetDragStart={handleAssetDragStart}
              selectedAssetId={selectedAsset?.id}
            />
          ))
        )}
      </div>

      {/* 底部提示 */}
      <div className="flex-shrink-0 px-3 py-1.5 border-t border-white/[0.04] text-[9px] text-white/25 text-center">
        点击预览 · 拖拽添加 · 支持本地文件
      </div>
      
      {/* 拖拽遮罩 */}
      {isDragOver && (
        <div className="absolute inset-0 bg-[#0d0d14]/90 flex flex-col items-center justify-center pointer-events-none z-10">
          <div className="w-16 h-16 rounded-2xl bg-cyan-500/20 flex items-center justify-center mb-3">
            <Upload size={28} className="text-cyan-400" />
          </div>
          <span className="text-cyan-400 text-sm font-medium">释放以导入素材</span>
          <span className="text-white/40 text-[10px] mt-1">支持图片和视频文件</span>
        </div>
      )}
    </div>
  );
}
