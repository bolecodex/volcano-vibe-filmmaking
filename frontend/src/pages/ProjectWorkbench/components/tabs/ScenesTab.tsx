/**
 * ScenesTab - 场景列表 Tab 组件
 * 
 * 展示场景列表，支持生成图片、编辑场景信息等功能
 */
import React, { useState, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Loader2,
  MapPin,
  Plus,
  Image as ImageIcon,
  Sparkles,
} from 'lucide-react';
import { api } from '@/services/api';
import type { SceneWithImages } from '@/types/novelAnalyzer';
import BatchGenerateModal, { type BatchGenerateStatus } from '@/components/BatchGenerateModal';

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

// 容器动画变体
const containerVariants = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.06 },
  },
};

// 卡片动画变体
const cardVariants = {
  hidden: { opacity: 0, y: 20, scale: 0.95 },
  show: {
    opacity: 1,
    y: 0,
    scale: 1,
    transition: { type: 'spring', stiffness: 300, damping: 24 },
  },
};

interface ScenesTabProps {
  analysisId: string | null;
  scenes: SceneWithImages[];
  setScenes: React.Dispatch<React.SetStateAction<SceneWithImages[]>>;
  isLoading: boolean;
  onRefresh: () => void;
}

export default function ScenesTab({
  analysisId,
  scenes,
  setScenes,
  isLoading,
  onRefresh,
}: ScenesTabProps) {
  const [searchQuery, setSearchQuery] = useState('');
  const [generatingIds, setGeneratingIds] = useState<Set<number>>(new Set());
  const [isBatchGenerating, setIsBatchGenerating] = useState(false);

  // 弹窗状态
  const [showModal, setShowModal] = useState(false);
  const [modalStatus, setModalStatus] = useState<BatchGenerateStatus>('submitting');
  const [modalMessage, setModalMessage] = useState('');

  // 过滤场景（兼容两种数据格式）
  const filteredScenes = scenes.filter((scene) => {
    const name = (scene as any).name || scene.elementCtx?.name || '';
    return name.toLowerCase().includes(searchQuery.toLowerCase());
  });

  // 获取待生成场景数量
  const pendingCount = scenes.filter(
    (s) => !s.images?.length || s.images.every((img) => !img.path && !img.url)
  ).length;

  // 生成单个场景图片
  const handleGenerateImage = useCallback(
    async (sceneId: number) => {
      if (!analysisId || generatingIds.has(sceneId)) return;

      setGeneratingIds((prev) => new Set(prev).add(sceneId));

      try {
        const response = await api.generateSceneImage(analysisId, sceneId, {
          size: '2K',
          aspect_ratio: '16:9',
        });

        if (response.success) {
          // 更新场景图片
          setScenes((prev) =>
            prev.map((s) =>
              s.id === sceneId
                ? {
                    ...s,
                    images: [
                      {
                        id: Date.now(),
                        path: response.image_path || '',
                        url: response.image_url || '',
                        is_current: true,
                        created_at: new Date().toISOString(),
                      },
                    ],
                  }
                : s
            )
          );
        }
      } catch (err) {
        console.error('生成图片失败:', err);
      } finally {
        setGeneratingIds((prev) => {
          const next = new Set(prev);
          next.delete(sceneId);
          return next;
        });
      }
    },
    [analysisId, generatingIds, setScenes]
  );

  // 批量生成
  const handleBatchGenerate = useCallback(async () => {
    if (!analysisId || isBatchGenerating) return;

    // 显示提交中弹窗
    setShowModal(true);
    setModalStatus('submitting');
    setModalMessage('正在提交生成任务...');
    setIsBatchGenerating(true);

    // 标记所有待生成的场景为生成中
    const pendingIds = scenes
      .filter((s) => {
        const imagePath = (s as any).image_path;
        const imageUrlDirect = (s as any).image_url;
        const currentImage = s.images?.find((img) => img.is_current);
        const hasImage = imagePath || imageUrlDirect || currentImage?.path || currentImage?.url;
        return !hasImage;
      })
      .map((s) => s.id);

    setGeneratingIds(new Set(pendingIds));

    try {
      const response = await api.batchGenerateSceneImages(analysisId, {
        pending_only: true,
        size: '2K',
        aspect_ratio: '16:9',
      });

      if (response.success) {
        setModalStatus('success');
        setModalMessage(`已提交 ${pendingIds.length} 个场景图片生成任务`);
        // 刷新数据
        setTimeout(() => onRefresh(), 1500);
      } else {
        setModalStatus('error');
        setModalMessage('提交失败，请重试');
        setGeneratingIds(new Set());
      }
    } catch (err) {
      console.error('批量生成失败:', err);
      setModalStatus('error');
      setModalMessage('提交失败，请重试');
      setGeneratingIds(new Set());
    } finally {
      setIsBatchGenerating(false);
    }
  }, [analysisId, isBatchGenerating, scenes, onRefresh]);

  // 加载中状态
  if (isLoading && scenes.length === 0) {
    return (
      <div className="h-full flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex flex-col items-center gap-4"
        >
          <div className="relative">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-purple-500/20 to-pink-500/20 flex items-center justify-center">
              <Loader2 className="w-7 h-7 text-purple-400 animate-spin" />
            </div>
          </div>
          <span className="text-white/40 text-sm">正在提取场景信息...</span>
        </motion.div>
      </div>
    );
  }

  // 空状态
  if (scenes.length === 0) {
    return (
      <div className="h-full flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-center"
        >
          <div className="w-20 h-20 rounded-3xl bg-white/[0.02] border border-white/[0.06] flex items-center justify-center mx-auto mb-6">
            <MapPin size={32} className="text-white/15" />
          </div>
          <p className="text-white/30 text-sm">暂无场景数据</p>
          <p className="text-white/20 text-xs mt-2">场景将在分析完成后显示</p>
        </motion.div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* 精简工具栏 */}
      <div className="flex-shrink-0 px-4 py-2.5 border-b border-white/[0.04] flex items-center justify-between">
        <span className="text-white/50 text-sm">
          共 <span className="text-white/70">{scenes.length}</span> 个场景
        </span>

        <motion.button
          whileHover={{ scale: 1.02, y: -1 }}
          whileTap={{ scale: 0.98 }}
          onClick={handleBatchGenerate}
          disabled={isBatchGenerating || pendingCount === 0}
          className="px-4 py-1.5 bg-gradient-to-r from-violet-600 to-fuchsia-600 hover:from-violet-500 hover:to-fuchsia-500 text-white text-xs font-medium rounded-full disabled:opacity-30 disabled:cursor-not-allowed transition-all cursor-pointer shadow-lg shadow-violet-500/20"
        >
          {isBatchGenerating ? (
            <span className="flex items-center gap-1.5">
              <Loader2 size={12} className="animate-spin" />
              正在急速生成...
            </span>
          ) : (
            <span>
              批量生成 {pendingCount > 0 && `(${pendingCount})`}
            </span>
          )}
        </motion.button>
      </div>

      {/* 场景网格 */}
      <div className="flex-1 overflow-y-auto custom-scrollbar">
        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="show"
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4 p-6"
        >
          {filteredScenes.map((scene) => {
            // 优先使用直接字段，兼容 elementCtx
            const name = (scene as any).name || scene.elementCtx?.name || '未知场景';
            const style = (scene as any).style || scene.elementCtx?.style || '';
            const prompt = (scene as any).prompt || scene.elementCtx?.prompt || '';
            const currentImage = scene.images?.find((img) => img.is_current);
            // 尝试多种图片路径
            const imagePath = (scene as any).image_path;
            const imageUrlDirect = (scene as any).image_url;
            const imageUrl = convertToStaticPath(imagePath) || imageUrlDirect || convertToStaticPath(currentImage?.path) || currentImage?.url;
            const isGenerating = generatingIds.has(scene.id);

            return (
              <motion.div
                key={scene.id}
                variants={cardVariants}
                whileHover={{ y: -4 }}
                className="group cursor-pointer"
              >
                <div className="relative aspect-video rounded-xl overflow-hidden bg-gradient-to-br from-white/[0.03] to-white/[0.01] border border-white/[0.06] group-hover:border-purple-500/30 transition-all">
                  {/* 图片 */}
                  {imageUrl ? (
                    <img
                      src={imageUrl}
                      alt={name}
                      className="absolute inset-0 w-full h-full object-cover"
                    />
                  ) : (
                    <div className="absolute inset-0 flex flex-col items-center justify-center">
                      <ImageIcon size={32} className="text-white/10 mb-2" />
                      <span className="text-white/20 text-xs">待生成</span>
                    </div>
                  )}

                  {/* 生成中覆盖层 - 居中显示 */}
                  <AnimatePresence>
                    {isGenerating && (
                      <motion.div
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        className="absolute inset-0 bg-black/70 backdrop-blur-sm flex flex-col items-center justify-center"
                      >
                        <motion.div
                          animate={{ rotate: 360 }}
                          transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
                          className="w-10 h-10 rounded-full border-2 border-violet-500/30 border-t-violet-400 mb-3"
                        />
                        <span className="text-white/80 text-xs font-medium">正在急速生成...</span>
                        <div className="flex items-center gap-1 mt-1.5">
                          {[0, 1, 2].map((i) => (
                            <motion.div
                              key={i}
                              className="w-1 h-1 rounded-full bg-violet-400"
                              animate={{ opacity: [0.3, 1, 0.3] }}
                              transition={{ duration: 1, repeat: Infinity, delay: i * 0.2 }}
                            />
                          ))}
                        </div>
                      </motion.div>
                    )}
                  </AnimatePresence>

                  {/* 悬浮操作层 */}
                  <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity flex items-end p-3">
                    <div className="flex gap-2 w-full">
                      <motion.button
                        whileHover={{ scale: 1.1 }}
                        whileTap={{ scale: 0.9 }}
                        onClick={(e) => {
                          e.stopPropagation();
                          handleGenerateImage(scene.id);
                        }}
                        disabled={isGenerating}
                        className="flex-1 py-1.5 bg-purple-500/80 hover:bg-purple-500 text-white text-xs rounded-lg flex items-center justify-center gap-1.5 disabled:opacity-50 cursor-pointer"
                      >
                        <Sparkles size={12} />
                        生成
                      </motion.button>
                    </div>
                  </div>

                  {/* 风格标签 */}
                  {style && (
                    <div className="absolute top-2 right-2">
                      <span className="px-2 py-0.5 bg-black/60 backdrop-blur-sm text-[10px] text-white/70 rounded">
                        {style}
                      </span>
                    </div>
                  )}
                </div>

                {/* 场景信息 */}
                <div className="mt-3">
                  <h3 className="text-sm font-medium text-white truncate group-hover:text-purple-300 transition-colors">
                    {name}
                  </h3>
                  <p className="text-xs text-white/40 mt-1 line-clamp-2">{prompt}</p>
                </div>
              </motion.div>
            );
          })}

          {/* 添加场景卡片 */}
          <motion.div
            variants={cardVariants}
            whileHover={{ scale: 1.02 }}
            className="aspect-video rounded-xl border-2 border-dashed border-white/[0.08] hover:border-purple-500/30 flex flex-col items-center justify-center cursor-pointer transition-all group"
          >
            <div className="w-12 h-12 rounded-xl bg-white/[0.03] group-hover:bg-purple-500/10 flex items-center justify-center mb-3 transition-colors">
              <Plus size={24} className="text-white/20 group-hover:text-purple-400 transition-colors" />
            </div>
            <span className="text-white/30 group-hover:text-purple-300 text-sm transition-colors">
              添加场景
            </span>
          </motion.div>
        </motion.div>
      </div>

      {/* 批量生成弹窗 */}
      <BatchGenerateModal
        isOpen={showModal}
        status={modalStatus}
        title={modalStatus === 'submitting' ? '提交任务' : modalStatus === 'success' ? '提交成功' : '提交失败'}
        message={modalMessage}
        onClose={() => setShowModal(false)}
      />
    </div>
  );
}

