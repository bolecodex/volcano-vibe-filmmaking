/**
 * ScenesTab - 场景列表 Tab 组件
 * 
 * 展示场景列表，支持生成图片、编辑场景信息、查看历史版本等功能
 */
import React, { useState, useCallback, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Loader2,
  MapPin,
  Plus,
  Image as ImageIcon,
  Sparkles,
  ChevronDown,
  History,
} from 'lucide-react';
import { api } from '@/services/api';
import type { SceneWithImages, SceneAngleImage } from '@/types/novelAnalyzer';
import BatchGenerateModal, { type BatchGenerateStatus } from '@/components/BatchGenerateModal';
import SceneAnglePreviewModal from '@/components/SceneAnglePreviewModal';
import EntityImageHistoryModal from '@/components/EntityImageHistoryModal';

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
  const [showBatchMenu, setShowBatchMenu] = useState(false);
  const batchMenuRef = useRef<HTMLDivElement>(null);

  // 弹窗状态
  const [showModal, setShowModal] = useState(false);
  const [modalStatus, setModalStatus] = useState<BatchGenerateStatus>('submitting');
  const [modalMessage, setModalMessage] = useState('');

  // 多角度预览弹窗状态
  const [showAnglePreview, setShowAnglePreview] = useState(false);
  const [previewScene, setPreviewScene] = useState<SceneWithImages | null>(null);
  const [angleImages, setAngleImages] = useState<SceneAngleImage[]>([]);
  const [loadingAngleImages, setLoadingAngleImages] = useState(false);
  
  // 历史弹窗状态
  const [showHistory, setShowHistory] = useState(false);
  const [selectedScene, setSelectedScene] = useState<{ id: number; name: string } | null>(null);

  // 点击外部关闭下拉菜单
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (batchMenuRef.current && !batchMenuRef.current.contains(event.target as Node)) {
        setShowBatchMenu(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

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

      // 获取场景的 prompt
      const scene = scenes.find((s) => s.id === sceneId);
      const scenePrompt = (scene as any)?.prompt || scene?.elementCtx?.prompt || '';

      setGeneratingIds((prev) => new Set(prev).add(sceneId));

      try {
        const response = await api.generateSceneImage(analysisId, sceneId, {
          prompt: scenePrompt || 'Scene background, high quality, detailed, cinematic lighting',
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
    [analysisId, generatingIds, setScenes, scenes]
  );

  // 轮询刷新角度图片的引用
  const angleRefreshIntervalRef = useRef<NodeJS.Timeout | null>(null);

  // 清理轮询
  const clearAngleRefresh = useCallback(() => {
    if (angleRefreshIntervalRef.current) {
      clearInterval(angleRefreshIntervalRef.current);
      angleRefreshIntervalRef.current = null;
    }
  }, []);

  // 点击图片查看多角度预览
  const handleImageClick = useCallback(
    async (scene: SceneWithImages) => {
      console.log('🖼️ 点击场景图片:', scene.id, (scene as any).name || scene.elementCtx?.name);

      if (!analysisId) {
        console.error('❌ analysisId 为空');
        return;
      }

      console.log('📋 analysisId:', analysisId);
      setPreviewScene(scene);
      setShowAnglePreview(true);
      setLoadingAngleImages(true);

      // 清理之前的轮询
      clearAngleRefresh();

      const fetchAngleImages = async () => {
        try {
          const response = await api.getSceneAngleImages(analysisId, scene.id);
          console.log('📥 API响应:', response);

          if (response.success && response.images) {
            setAngleImages(response.images);

            // 如果已经有5张图片（主图+4个角度图），停止轮询
            if (response.images.length >= 5) {
              console.log('✅ 所有角度图片已加载完成');
              clearAngleRefresh();
            }
            return response.images.length;
          } else {
            // 如果没有多角度图片，尝试用场景主图作为左视图（兼容旧数据）
            const imagePath = (scene as any).image_path;
            const imageUrl = (scene as any).image_url;
            const currentImage = scene.images?.find((img) => img.is_current);
            const mainImageUrl = imagePath || imageUrl || currentImage?.path || currentImage?.url;

            if (mainImageUrl) {
              setAngleImages([{
                angle: 'left_view',  // 使用 left_view 作为默认视角
                url: mainImageUrl,
                path: imagePath || currentImage?.path || null,
              }]);
            } else {
              setAngleImages([]);
            }
            return 1;
          }
        } catch (err) {
          console.error('❌ 获取多角度图片失败:', err);
          return 0;
        }
      };

      // 首次加载
      const initialCount = await fetchAngleImages();
      setLoadingAngleImages(false);

      // 如果图片不足5张，启动轮询刷新（每3秒刷新一次，最多刷新60秒）
      if (initialCount < 5) {
        let pollCount = 0;
        const maxPolls = 20; // 最多轮询20次（60秒）

        angleRefreshIntervalRef.current = setInterval(async () => {
          pollCount++;
          console.log(`🔄 轮询刷新角度图片 (${pollCount}/${maxPolls})...`);

          const count = await fetchAngleImages();

          if (count >= 5 || pollCount >= maxPolls) {
            clearAngleRefresh();
            if (pollCount >= maxPolls) {
              console.log('⏰ 轮询超时，停止刷新');
            }
          }
        }, 3000);
      }
    },
    [analysisId, clearAngleRefresh]
  );

  // 批量生成
  const handleBatchGenerate = useCallback(async (regenerateAll: boolean = false) => {
    if (!analysisId || isBatchGenerating) return;

    // 关闭下拉菜单
    setShowBatchMenu(false);

    // 显示提交中弹窗
    setShowModal(true);
    setModalStatus('submitting');
    setModalMessage('正在提交生成任务...');
    setIsBatchGenerating(true);

    // 根据模式选择要生成的场景
    let targetIds: number[];
    if (regenerateAll) {
      // 重新生成全部：所有场景
      targetIds = scenes.map((s) => s.id);
    } else {
      // 仅生成待处理：没有图片的场景
      targetIds = scenes
        .filter((s) => {
          const imagePath = (s as any).image_path;
          const imageUrlDirect = (s as any).image_url;
          const currentImage = s.images?.find((img) => img.is_current);
          const hasImage = imagePath || imageUrlDirect || currentImage?.path || currentImage?.url;
          return !hasImage;
        })
        .map((s) => s.id);
    }

    // 设置所有目标场景为生成中状态
    setGeneratingIds(new Set(targetIds));

    try {
      const response = await api.batchGenerateSceneImages(analysisId, {
        pending_only: !regenerateAll,
        size: '2K',
        aspect_ratio: '16:9',
      });

      if (response.success) {
        setModalStatus('success');
        setModalMessage(`已提交 ${targetIds.length} 个场景图片生成任务，后台正在处理...`);

        // 关闭弹窗
        setTimeout(() => {
          setShowModal(false);
        }, 1500);

        // 使用轮询刷新来检测完成状态（每5秒刷新一次）
        let pollCount = 0;
        const maxPolls = 60; // 最多轮询5分钟

        const pollInterval = setInterval(() => {
          pollCount++;
          console.log(`🔄 刷新场景数据 (${pollCount}/${maxPolls})...`);
          onRefresh();

          // 超时后停止轮询并清除状态
          if (pollCount >= maxPolls) {
            console.log('⏰ 轮询超时，停止刷新');
            clearInterval(pollInterval);
            setGeneratingIds(new Set());
            setIsBatchGenerating(false);
          }
        }, 5000);

        // 30秒后清除加载状态（让用户知道可以继续操作）
        setTimeout(() => {
          setGeneratingIds(new Set());
          setIsBatchGenerating(false);
        }, 30000);

      } else {
        setModalStatus('error');
        setModalMessage('提交失败，请重试');
        setGeneratingIds(new Set());
        setIsBatchGenerating(false);
      }
    } catch (err) {
      console.error('批量生成失败:', err);
      setModalStatus('error');
      setModalMessage('提交失败，请重试');
      setGeneratingIds(new Set());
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

        <div className="relative" ref={batchMenuRef}>
          <motion.button
            whileHover={{ scale: 1.02, y: -1 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => setShowBatchMenu(!showBatchMenu)}
            disabled={isBatchGenerating || scenes.length === 0}
            className="px-4 py-1.5 bg-gradient-to-r from-violet-600 to-fuchsia-600 hover:from-violet-500 hover:to-fuchsia-500 text-white text-xs font-medium rounded-full disabled:opacity-30 disabled:cursor-not-allowed transition-all cursor-pointer shadow-lg shadow-violet-500/20 flex items-center gap-1.5"
          >
            {isBatchGenerating ? (
              <span className="flex items-center gap-1.5">
                <Loader2 size={12} className="animate-spin" />
                生成中...
              </span>
            ) : (
              <>
                <span>批量生成</span>
                <ChevronDown size={12} className={`transition-transform ${showBatchMenu ? 'rotate-180' : ''}`} />
              </>
            )}
          </motion.button>

          {/* 下拉菜单 */}
          <AnimatePresence>
            {showBatchMenu && !isBatchGenerating && (
              <motion.div
                initial={{ opacity: 0, y: -10, scale: 0.95 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -10, scale: 0.95 }}
                transition={{ duration: 0.15 }}
                className="absolute right-0 mt-2 w-48 bg-gray-800/95 backdrop-blur-sm border border-white/10 rounded-lg shadow-xl overflow-hidden z-50"
              >
                <button
                  onClick={() => handleBatchGenerate(false)}
                  disabled={pendingCount === 0}
                  className="w-full px-4 py-2.5 text-left text-sm text-white/90 hover:bg-white/10 disabled:opacity-40 disabled:cursor-not-allowed transition-colors flex items-center justify-between"
                >
                  <span>仅生成待处理</span>
                  {pendingCount > 0 && (
                    <span className="text-xs text-violet-400 bg-violet-500/20 px-2 py-0.5 rounded-full">
                      {pendingCount}
                    </span>
                  )}
                </button>
                <button
                  onClick={() => handleBatchGenerate(true)}
                  className="w-full px-4 py-2.5 text-left text-sm text-white/90 hover:bg-white/10 transition-colors flex items-center justify-between border-t border-white/5"
                >
                  <span>重新生成全部</span>
                  <span className="text-xs text-fuchsia-400 bg-fuchsia-500/20 px-2 py-0.5 rounded-full">
                    {scenes.length}
                  </span>
                </button>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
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
            const thumbUrlDirect = (scene as any).thumbnail_url;

            // 兜底逻辑：如果接口直接返回了缩略图，优先使用；否则看看 images 数组里有没有
            const finalThumbUrl = thumbUrlDirect || (currentImage as any)?.thumbnail_url || convertToStaticPath(imagePath) || imageUrlDirect;
            const finalFullUrl = imageUrlDirect || convertToStaticPath(imagePath) || currentImage?.url || convertToStaticPath(currentImage?.path);

            const imageUrl = finalThumbUrl || finalFullUrl;
            const isGenerating = generatingIds.has(scene.id);

            return (
              <motion.div
                key={scene.id}
                variants={cardVariants}
                whileHover={{ y: -4 }}
                className="group cursor-pointer"
                onClick={() => imageUrl && handleImageClick(scene)}
              >
                <div className="relative aspect-video rounded-xl overflow-hidden bg-gradient-to-br from-white/[0.03] to-white/[0.01] border border-white/[0.06] group-hover:border-purple-500/30 transition-all">
                  {/* 图片 */}
                  {imageUrl ? (
                    <img
                      src={imageUrl}
                      alt={name}
                      className="absolute inset-0 w-full h-full object-cover cursor-zoom-in"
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
                        <span className="text-white/80 text-xs font-medium">图片生成中</span>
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

                  {/* 悬浮操作层 - 默认不拦截点击，悬停时才启用 */}
                  <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity flex items-end p-3 pointer-events-none group-hover:pointer-events-auto">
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
                      {/* 查看历史按钮 */}
                      {imageUrl && (
                        <motion.button
                          whileHover={{ scale: 1.1 }}
                          whileTap={{ scale: 0.9 }}
                          onClick={(e) => {
                            e.stopPropagation();
                            setSelectedScene({ id: scene.id, name });
                            setShowHistory(true);
                          }}
                          className="py-1.5 px-2.5 bg-slate-700/80 hover:bg-slate-600/80 text-white text-xs rounded-lg flex items-center justify-center gap-1 cursor-pointer"
                        >
                          <History size={12} />
                        </motion.button>
                      )}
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

      {/* 多角度预览弹窗 */}
      <SceneAnglePreviewModal
        isOpen={showAnglePreview}
        onClose={() => {
          clearAngleRefresh();  // 清理轮询
          setShowAnglePreview(false);
          setPreviewScene(null);
          setAngleImages([]);
        }}
        sceneName={(previewScene as any)?.name || previewScene?.elementCtx?.name || '场景预览'}
        sceneId={previewScene?.id}
        analysisId={analysisId || undefined}
        images={angleImages}
        loadingAngleImages={loadingAngleImages}
        onAnglesGenerated={(newImages) => {
          setAngleImages(newImages);
        }}
      />

      {/* 历史图片弹窗 */}
      {analysisId && selectedScene && (
        <EntityImageHistoryModal
          isOpen={showHistory}
          onClose={() => {
            setShowHistory(false);
            setSelectedScene(null);
          }}
          analysisId={analysisId}
          entityType="scene"
          entityId={selectedScene.id}
          entityName={selectedScene.name}
          onVersionChange={onRefresh}
        />
      )}
    </div>
  );
}

