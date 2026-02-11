/**
 * 公共资源库图集弹窗组件
 * 
 * 展示道具/场景的所有图片版本历史，支持设置为当前版本。
 * 样式参考截图：深色背景、圆角缩略图网格，当前版本高亮标记，hover 显示"设为当前"。
 */
import { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { X, History, Check, Loader2, Star } from 'lucide-react';
import { api } from '@/services/api';
import { getImageUrl } from '@/utils/imageUrl';

interface ImageItem {
  id: string;
  file_path?: string;
  thumbnail_path?: string;
  prompt_used?: string;
  model?: string;
  is_primary: boolean;
  created_at?: string;
}

interface PublicLibraryGalleryModalProps {
  isOpen: boolean;
  onClose: () => void;
  entityType: 'prop' | 'scene';
  entityId: number;
  entityName: string;
  /** 当版本被切换后的回调，用于刷新父组件数据 */
  onVersionChange?: () => void;
}

export default function PublicLibraryGalleryModal({
  isOpen,
  onClose,
  entityType,
  entityId,
  entityName,
  onVersionChange,
}: PublicLibraryGalleryModalProps) {
  const [isLoading, setIsLoading] = useState(true);
  const [images, setImages] = useState<ImageItem[]>([]);
  const [settingCurrent, setSettingCurrent] = useState<string | null>(null);

  // 主题色
  const accentColor = entityType === 'prop' ? 'amber' : 'blue';
  const accentBorderClass = entityType === 'prop' ? 'border-amber-500' : 'border-blue-500';
  const accentBgClass = entityType === 'prop' ? 'bg-amber-500' : 'bg-blue-500';
  const accentTextClass = entityType === 'prop' ? 'text-amber-400' : 'text-blue-400';

  // 加载图片列表
  const loadImages = async () => {
    if (!entityId) return;
    setIsLoading(true);
    try {
      const response = entityType === 'prop'
        ? await api.getPublicPropImages(entityId)
        : await api.getPublicSceneImages(entityId);
      if (response.success) {
        setImages(response.images as ImageItem[]);
      }
    } catch (err) {
      console.error('Failed to load images:', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      loadImages();
    }
  }, [isOpen, entityType, entityId]);

  // 设置为当前版本
  const handleSetCurrent = async (imageId: string) => {
    setSettingCurrent(imageId);
    try {
      const response = entityType === 'prop'
        ? await api.setPublicPropImagePrimary(entityId, imageId)
        : await api.setPublicSceneImagePrimary(entityId, imageId);
      if (response.success) {
        setImages(prev => prev.map(img => ({
          ...img,
          is_primary: img.id === imageId,
        })));
        onVersionChange?.();
      }
    } catch (err) {
      console.error('Failed to set primary:', err);
    } finally {
      setSettingCurrent(null);
    }
  };

  if (!isOpen) return null;

  // 道具用正方形，场景用宽屏
  const aspectRatio = entityType === 'prop' ? 'aspect-square' : 'aspect-video';
  const gridCols = entityType === 'prop' ? 'grid-cols-3 md:grid-cols-4' : 'grid-cols-2 md:grid-cols-3';

  return createPortal(
    <AnimatePresence>
      {isOpen && (
        <motion.div
          className="fixed inset-0 z-[100] flex items-center justify-center"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
        >
          {/* 背景遮罩 */}
          <div
            className="absolute inset-0 bg-black/80"
            onClick={onClose}
          />

          {/* 弹窗内容 */}
          <motion.div
            className="relative w-full max-w-3xl max-h-[80vh] mx-4 bg-slate-900 border border-white/10 rounded-xl shadow-2xl overflow-hidden"
            initial={{ scale: 0.95, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.95, opacity: 0 }}
            transition={{ duration: 0.15 }}
          >
            {/* 头部 */}
            <div className="flex items-center justify-between px-5 py-4 border-b border-white/10">
              <div className="flex items-center gap-2.5">
                <History className={`w-5 h-5 ${accentTextClass}`} />
                <div>
                  <span className="text-white font-medium">{entityName}</span>
                  <span className="text-white/40 text-sm ml-2">· {images.length} 个版本</span>
                </div>
              </div>
              <button
                onClick={onClose}
                className="p-1.5 rounded-lg hover:bg-white/10 text-white/40 hover:text-white transition-colors cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* 内容区域 */}
            <div className="p-4 overflow-y-auto max-h-[calc(80vh-64px)]">
              {isLoading ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className={`w-6 h-6 ${accentTextClass} animate-spin`} />
                </div>
              ) : images.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-12">
                  <p className="text-white/40 text-sm">暂无图片历史</p>
                  <p className="text-white/25 text-xs mt-1">点击"重绘"按钮可生成新的图片版本</p>
                </div>
              ) : (
                <div className={`grid ${gridCols} gap-3`}>
                  {images.map((item) => (
                    <motion.div
                      key={item.id}
                      className={`relative group rounded-lg overflow-hidden cursor-pointer border-2 transition-all ${
                        item.is_primary
                          ? accentBorderClass
                          : 'border-transparent hover:border-white/20'
                      }`}
                      whileHover={{ scale: 1.02 }}
                      onClick={() => !item.is_primary && handleSetCurrent(item.id)}
                    >
                      {/* 当前版本标识 */}
                      {item.is_primary && (
                        <div className={`absolute top-1.5 left-1.5 z-10 flex items-center gap-1 px-1.5 py-0.5 ${accentBgClass} rounded text-[10px] text-white font-medium`}>
                          <Star className="w-2.5 h-2.5 fill-current" />
                          当前
                        </div>
                      )}

                      {/* 图片 */}
                      <div className={`${aspectRatio} bg-slate-800`}>
                        {(item.file_path || item.thumbnail_path) && (
                          <img
                            src={getImageUrl(undefined, item.file_path || item.thumbnail_path) || ''}
                            alt="版本"
                            className="w-full h-full object-cover"
                          />
                        )}
                      </div>

                      {/* 设为当前的悬浮层 */}
                      {!item.is_primary && (
                        <div className="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
                          {settingCurrent === item.id ? (
                            <Loader2 className="w-5 h-5 text-white animate-spin" />
                          ) : (
                            <div className="flex items-center gap-1.5 text-white text-xs">
                              <Check className="w-4 h-4" />
                              设为当前
                            </div>
                          )}
                        </div>
                      )}
                    </motion.div>
                  ))}
                </div>
              )}
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body
  );
}
