/**
 * PropsTab - 道具列表 Tab 组件
 * 
 * 展示道具列表，支持查看详情、筛选、生成图片、查看历史版本等功能
 */
import React, { useState, useEffect, useCallback, useRef } from 'react';
import ReactDOM from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Loader2,
  Package,
  Plus,
  Trash2,
  XCircle,
  ChevronDown,
  Share2,
  Check,
  Download,
} from 'lucide-react';
import { api } from '@/services/api';
import { useNotificationContext } from '@/contexts/NotificationContext';
import { SSE_EVENTS, type AssetGeneratedPayload, type AssetFailedPayload } from '@/constants/sseEvents';
import type { ProjectPropItem } from '@/types/novelAnalyzer';
import BatchGenerateModal, { type BatchGenerateStatus } from '@/components/BatchGenerateModal';
import EntityImageHistoryModal from '@/components/EntityImageHistoryModal';
import AddPropModal from '@/components/AddPropModal';
import EditPropModal from '@/components/EditPropModal';
import ConfirmModal from '@/components/ConfirmModal';
import ImportPublicPropsModal from '@/components/ImportPublicPropsModal';
import { getImageUrl } from '@/utils/imageUrl';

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


// 刷新范围类型
type RefreshScope = 'characters' | 'props' | 'scenes' | 'storyboard' | 'all';

interface PropsTabProps {
  analysisId: string | null;
  isLoading: boolean;
  onRefresh: (scope?: RefreshScope) => void;
  hasStyleAnchor?: boolean;
  projectStyleName?: string;
}

export default function PropsTab({
  analysisId,
  isLoading: parentLoading,
  onRefresh,
  hasStyleAnchor = false,
  projectStyleName = '',
}: PropsTabProps) {
  const [props, setProps] = useState<ProjectPropItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [generatingIds, setGeneratingIds] = useState<Set<number>>(new Set());
  const [isBatchGenerating, setIsBatchGenerating] = useState(false);
  const [showBatchMenu, setShowBatchMenu] = useState(false);
  const batchMenuRef = useRef<HTMLDivElement>(null);

  // 弹窗状态
  const [showModal, setShowModal] = useState(false);
  const [modalStatus, setModalStatus] = useState<BatchGenerateStatus>('submitting');
  const [modalMessage, setModalMessage] = useState('');

  // 历史弹窗状态
  const [showHistory, setShowHistory] = useState(false);
  const [selectedProp, setSelectedProp] = useState<{ id: number; name: string } | null>(null);

  // 添加道具弹窗状态
  const [showAddProp, setShowAddProp] = useState(false);

  // 从公共库导入弹窗状态
  const [showImportModal, setShowImportModal] = useState(false);

  // 编辑道具弹窗状态
  const [showEditProp, setShowEditProp] = useState(false);
  const [editingProp, setEditingProp] = useState<{
    id: number;
    name: string;
    prompt: string;
    imageUrl: string | null;
  } | null>(null);

  // 删除确认状态
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  // 正在重绘中的道具 ID 集合
  const [redrawingIds, setRedrawingIds] = useState<Set<number>>(new Set());

  // 图片放大弹窗状态
  const [zoomImageUrl, setZoomImageUrl] = useState<string | null>(null);

  // 发布到公共库状态
  const [publishingProp, setPublishingProp] = useState<{ id: number; name: string } | null>(null);
  const [publishTags, setPublishTags] = useState('');
  const [isPublishing, setIsPublishing] = useState(false);
  const [publishSuccess, setPublishSuccess] = useState(false);

  // SSE 通知订阅
  const { subscribe } = useNotificationContext();

  // 加载道具数据（需要在其他 callback 前定义）
  const loadProps = useCallback(async () => {
    if (!analysisId) return;

    setIsLoading(true);
    try {
      const response = await api.getProjectProps(analysisId, {
        limit: 100,
      });

      if (response.success) {
        setProps(response.data || []);
      }
    } catch (err) {
      console.error('加载道具数据失败:', err);
    } finally {
      setIsLoading(false);
    }
  }, [analysisId]);

  // 处理添加道具成功
  const handleAddPropSuccess = useCallback((propId: number, isRedrawing: boolean) => {
    if (isRedrawing) {
      // 添加到重绘中集合
      setRedrawingIds((prev) => new Set(prev).add(propId));
    }
    // 刷新道具列表
    loadProps();
    onRefresh('props');
  }, [onRefresh, loadProps]);

  // 确认删除道具
  const confirmDeleteProp = useCallback(async () => {
    if (!confirmDeleteId || !analysisId || deletingId) return;

    setDeletingId(confirmDeleteId);
    setConfirmDeleteId(null);

    try {
      const response = await api.deleteProjectProp(analysisId, confirmDeleteId);
      if (response.success) {
        loadProps();
        onRefresh('props');
      }
    } catch (err: any) {
      console.error('删除道具失败:', err);
    } finally {
      setDeletingId(null);
    }
  }, [confirmDeleteId, analysisId, deletingId, loadProps, onRefresh]);

  // 发布道具到公共库
  const handlePublishProp = useCallback(async () => {
    if (!publishingProp || !analysisId || isPublishing) return;

    setIsPublishing(true);
    try {
      const response = await api.publishPropToPublic(analysisId, publishingProp.id, publishTags);
      if (response.success) {
        setPublishSuccess(true);
        setTimeout(() => {
          setPublishingProp(null);
          setPublishTags('');
          setPublishSuccess(false);
        }, 1500);
      } else {
        console.error('发布失败:', response.message);
      }
    } catch (err) {
      console.error('发布失败:', err);
    } finally {
      setIsPublishing(false);
    }
  }, [publishingProp, analysisId, isPublishing, publishTags]);

  // ========== SSE 订阅：监听素材生成完成事件 ==========
  useEffect(() => {
    // 订阅素材生成完成事件
    const unsubGenerated = subscribe(SSE_EVENTS.ASSET.GENERATED, (payload) => {
      const { entity_type, entity_id, image_url, image_path } = payload as AssetGeneratedPayload;

      // 只处理道具类型的事件
      if (entity_type === 'prop') {

        // 从重绘中集合移除
        setRedrawingIds((prev) => {
          const next = new Set(prev);
          next.delete(entity_id);
          return next;
        });

        // 从生成中集合移除
        setGeneratingIds((prev) => {
          const next = new Set(prev);
          next.delete(entity_id);
          return next;
        });

        // 更新道具图片和状态
        setProps((prev) =>
          prev.map((p) =>
            p.id === entity_id
              ? {
                ...p,
                image_path: image_path || p.image_path,
                image_url: image_url || p.image_url,
                image_status: 'completed' as const,
              }
              : p
          )
        );
      }
    });

    // 订阅素材生成失败事件
    const unsubFailed = subscribe(SSE_EVENTS.ASSET.FAILED, (payload) => {
      const { entity_type, entity_id, error } = payload as AssetFailedPayload;

      if (entity_type === 'prop') {
        console.warn('❌ PropsTab: 道具图片生成失败', entity_id, error);

        // 从状态集合中移除
        setRedrawingIds((prev) => {
          const next = new Set(prev);
          next.delete(entity_id);
          return next;
        });
        setGeneratingIds((prev) => {
          const next = new Set(prev);
          next.delete(entity_id);
          return next;
        });

        // 更新道具状态为失败
        setProps((prev) =>
          prev.map((p) =>
            p.id === entity_id
              ? { ...p, image_status: 'failed' as const }
              : p
          )
        );
      }
    });

    return () => {
      unsubGenerated();
      unsubFailed();
    };
  }, [subscribe]);

  // 处理生成单个道具图片（异步模式，依赖 SSE 事件更新状态）
  const handleGenerateImage = useCallback(async (propId: number) => {
    if (!analysisId || generatingIds.has(propId)) return;

    // 获取道具的 prompt
    const prop = props.find((p) => p.id === propId);
    const propPrompt = prop?.prompt || prop?.description || '';

    // 添加到生成中集合
    setGeneratingIds((prev) => new Set(prev).add(propId));

    try {
      // 使用统一媒体生成接口（异步模式）
      const response = await api.generateMedia({
        prompt: propPrompt || 'Prop item, high quality, detailed, clean background',
        model: 'seedream-5.0',
        mode: 't2i',
        aspect_ratio: '1:1',
        size: '2K',
        project_id: analysisId,
        entity_type: 'prop',
        entity_id: propId,
        sync: false,  // 异步模式
        priority: 5,
      });

      if (response.success && response.task_id) {
        // 任务提交成功，通过 SSE 事件监听结果
        // 不需要在这里等待，SSE 会推送完成事件
      } else {
        console.error('生成任务提交失败:', response);
        // 任务提交失败，从生成中集合移除
        setGeneratingIds((prev) => {
          const next = new Set(prev);
          next.delete(propId);
          return next;
        });
      }
    } catch (err) {
      console.error('生成道具图片失败:', err);
      // 请求失败，从生成中集合移除
      setGeneratingIds((prev) => {
        const next = new Set(prev);
        next.delete(propId);
        return next;
      });
    }
    // 注意：不在 finally 中清除状态，而是在 SSE 事件回调中处理
  }, [analysisId, generatingIds, props]);

  // 批量生成道具图片（使用统一媒体生成接口）
  const handleBatchGenerate = useCallback(async (regenerateAll: boolean) => {
    if (!analysisId || isBatchGenerating) return;

    setShowBatchMenu(false);
    setIsBatchGenerating(true);

    // 根据模式选择要生成的道具
    let targetProps: typeof props;
    if (regenerateAll) {
      // 重新生成全部：所有道具
      targetProps = props;
    } else {
      // 仅生成待处理：没有图片的道具
      targetProps = props.filter((p) => !p.image_path && !p.image_url);
    }

    const targetIds = targetProps.map((p) => p.id);

    if (targetIds.length === 0) {
      setIsBatchGenerating(false);
      return;
    }

    // 设置所有目标道具为生成中状态
    setGeneratingIds(new Set(targetIds));

    try {
      // 使用统一媒体生成接口，并发提交所有任务
      const generatePromises = targetProps.map(async (prop) => {
        const propPrompt = prop?.prompt || prop?.description || '';

        try {
          const response = await api.generateMedia({
            prompt: propPrompt || 'Prop item, high quality, detailed, clean background',
            model: 'seedream-5.0',
            mode: 't2i',
            aspect_ratio: '1:1',
            size: '2K',
            project_id: analysisId,
            entity_type: 'prop',
            entity_id: prop.id,
            sync: false,  // 异步模式
            priority: 5,
          });

          return { propId: prop.id, success: response.success, taskId: response.task_id };
        } catch (err) {
          console.error(`道具 ${prop.id} 生成任务提交失败:`, err);
          return { propId: prop.id, success: false };
        }
      });

      // 等待所有任务提交完成
      const results = await Promise.all(generatePromises);
      const successCount = results.filter(r => r.success).length;

      if (successCount > 0) {
        // 任务提交成功，通过 SSE 事件监听结果
        // 刷新数据以获取最新状态
        setTimeout(() => {
          loadProps();
          onRefresh('props');
        }, 500);
      }

      // 移除提交失败的道具的生成中状态
      const failedIds = results.filter(r => !r.success).map(r => r.propId);
      if (failedIds.length > 0) {
        setGeneratingIds((prev) => {
          const next = new Set(prev);
          failedIds.forEach(id => next.delete(id));
          return next;
        });

        if (successCount === 0) {
          setShowModal(true);
          setModalStatus('error');
          setModalMessage('提交失败，请重试');
        }
      }
    } catch (err) {
      console.error('批量生成失败:', err);
      setShowModal(true);
      setModalStatus('error');
      setModalMessage('提交失败，请重试');
      setGeneratingIds(new Set());
    } finally {
      setIsBatchGenerating(false);
    }
  }, [analysisId, isBatchGenerating, props, onRefresh, loadProps]);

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

  // 初始加载
  useEffect(() => {
    loadProps();
  }, [loadProps]);

  // ========== 初始化时根据 image_status 同步生成状态 ==========
  useEffect(() => {
    // 根据后端状态重新计算集合（同步模式，确保与后端状态一致）
    // pending: 队列等待中，generating: 正在生成，downloading: 正在下载
    const newGeneratingIds = new Set<number>();
    props.forEach((prop) => {
      const imageStatus = (prop as any).image_status;
      if (imageStatus === 'generating' || imageStatus === 'pending' || imageStatus === 'downloading') {
        newGeneratingIds.add(prop.id);
      }
    });

    // 直接替换集合，确保与后端状态同步（移除已完成的 ID）
    setGeneratingIds(newGeneratingIds);
  }, [props]);

  // 加载中状态
  if ((isLoading || parentLoading) && props.length === 0) {
    return (
      <div className="h-full flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex flex-col items-center gap-4"
        >
          <div className="relative">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-amber-500/20 to-orange-500/20 flex items-center justify-center">
              <Loader2 className="w-7 h-7 text-amber-400 animate-spin" />
            </div>
          </div>
          <span className="text-white/40 text-sm">正在加载道具信息...</span>
        </motion.div>
      </div>
    );
  }

  // 空状态 - 提供手动添加入口
  if (props.length === 0) {
    return (
      <div className="h-full flex flex-col">
        {/* 空状态主体 */}
        <div className="flex-1 flex items-center justify-center">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="text-center"
          >
            <div className="w-20 h-20 rounded-3xl bg-gradient-to-br from-amber-500/10 to-orange-500/10 border border-white/[0.06] flex items-center justify-center mx-auto mb-6">
              <Package size={32} className="text-amber-400/40" />
            </div>
            <p className="text-white/40 text-sm mb-6">暂无道具数据</p>
            
            {/* 操作按钮 */}
            <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => setShowAddProp(true)}
                className="flex items-center gap-2 px-5 py-2.5 rounded-xl
                         bg-gradient-to-r from-violet-600 to-fuchsia-600 
                         hover:from-violet-500 hover:to-fuchsia-500
                         text-white text-sm font-medium
                         shadow-lg shadow-violet-500/20
                         transition-all duration-200 cursor-pointer"
              >
                <Plus size={18} />
                <span>手动添加道具</span>
              </motion.button>
              
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => setShowImportModal(true)}
                className="flex items-center gap-2 px-5 py-2.5 rounded-xl
                         bg-white/[0.04] hover:bg-white/[0.08]
                         text-white/70 hover:text-white text-sm font-medium
                         border border-white/[0.06] hover:border-amber-500/30
                         transition-all duration-200 cursor-pointer"
              >
                <Download size={18} />
                <span>从公共库导入</span>
              </motion.button>
            </div>
            
            <p className="text-white/20 text-xs mt-6">或点击"开始分析"自动提取道具</p>
          </motion.div>
        </div>
        
        {/* 添加道具弹窗 */}
        {analysisId && (
          <AddPropModal
            isOpen={showAddProp}
            onClose={() => setShowAddProp(false)}
            projectId={analysisId}
            hasStyleAnchor={hasStyleAnchor}
            projectStyleName={projectStyleName}
            onSuccess={handleAddPropSuccess}
          />
        )}

        {/* 从公共库导入道具弹窗 */}
        {analysisId && (
          <ImportPublicPropsModal
            isOpen={showImportModal}
            onClose={() => setShowImportModal(false)}
            projectId={analysisId}
            onSuccess={() => {
              loadProps();
              onRefresh('props');
            }}
          />
        )}
      </div>
    );
  }

  // 获取待生成道具数量
  const pendingCount = props.filter((p) => !p.image_path && !p.image_url).length;

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* 精简工具栏 - 与角色列表一致 */}
      <div className="flex-shrink-0 px-4 py-2.5 border-b border-white/[0.04] flex items-center justify-between">
        <span className="text-white/50 text-sm">
          共 <span className="text-white/70">{props.length}</span> 个道具
        </span>

        <div className="relative" ref={batchMenuRef}>
          <motion.button
            whileHover={{ scale: 1.02, y: -1 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => setShowBatchMenu(!showBatchMenu)}
            disabled={isBatchGenerating || props.length === 0}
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
                    {props.length}
                  </span>
                </button>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>

      {/* 道具网格 */}
      <div className="flex-1 overflow-y-auto custom-scrollbar">
        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="show"
          className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4 p-6"
        >
          {props.map((prop) => {
            const imageUrl = getImageUrl(prop.image_url, prop.image_path);
            const imageStatus = (prop as any).image_status || 'none';
            // pending: 队列等待中，generating: 正在生成，downloading: 正在下载
            const isGenerating = generatingIds.has(prop.id) || imageStatus === 'generating' || imageStatus === 'pending';
            const isDownloading = imageStatus === 'downloading';
            const isRedrawing = redrawingIds.has(prop.id);
            const isFailed = imageStatus === 'failed';
            const isInProgress = isGenerating || isDownloading;

            // 名称显示限制
            const displayedName = prop.name.length > 8 ? `${prop.name.substring(0, 8)}...` : prop.name;

            return (
              <motion.div
                key={prop.id}
                variants={cardVariants}
                whileHover={{ y: -4 }}
                className="group cursor-pointer"
              >
                <div
                  className="group/image relative aspect-square rounded-xl overflow-hidden bg-gradient-to-br from-white/[0.03] to-white/[0.01] border border-white/[0.06] group-hover:border-violet-500/30 transition-all cursor-pointer"
                  onClick={() => imageUrl && setZoomImageUrl(imageUrl)}
                >
                  {/* 左上角发布按钮 - 悬浮显示 */}
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      setPublishingProp({ id: prop.id, name: prop.name });
                    }}
                    className="absolute top-2 left-2 p-1.5 rounded-lg bg-black/60 hover:bg-emerald-600/90 backdrop-blur-sm opacity-0 group-hover:opacity-100 transition-all z-10 duration-200 transform hover:scale-105"
                    title="发布到公共库"
                  >
                    <Share2 size={14} className="text-white/90" />
                  </button>

                  {/* 右上角删除按钮 - 常显 */}
                  {deletingId !== prop.id && (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setConfirmDeleteId(prop.id);
                      }}
                      className="absolute top-2 right-2 p-1.5 rounded-lg bg-black/60 
                        hover:bg-red-500/80 transition-colors z-10"
                    >
                      <Trash2 size={14} className="text-white/70 hover:text-white" />
                    </button>
                  )}

                  {/* 图片 */}
                  {imageUrl ? (
                    <img
                      src={imageUrl}
                      alt={prop.name}
                      className="absolute inset-0 w-full h-full object-cover cursor-zoom-in"
                    />
                  ) : (
                    <div className="absolute inset-0 flex flex-col items-center justify-center">
                      <Package size={32} className="text-white/10 mb-2" />
                      <span className="text-white/20 text-xs">待生成</span>
                    </div>
                  )}

                  {/* 生成中/下载中覆盖层 - 居中显示 */}
                  <AnimatePresence>
                    {(isInProgress || isRedrawing) && (
                      <motion.div
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        className="absolute inset-0 bg-black/70 backdrop-blur-sm flex flex-col items-center justify-center"
                      >
                        <motion.div
                          animate={{ rotate: 360 }}
                          transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
                          className={`w-10 h-10 rounded-full border-2 mb-3 ${
                            isDownloading
                              ? 'border-blue-500/30 border-t-blue-400'
                              : isRedrawing
                                ? 'border-cyan-500/30 border-t-cyan-400'
                                : 'border-violet-500/30 border-t-violet-400'
                          }`}
                        />
                        <span className="text-white/80 text-xs font-medium">
                          {isRedrawing 
                            ? '正在重绘中...' 
                            : isDownloading 
                              ? '正在下载中...' 
                              : '正在急速生成...'}
                        </span>
                        <div className="flex items-center gap-1 mt-1.5">
                          {[0, 1, 2].map((i) => (
                            <motion.div
                              key={i}
                              className={`w-1 h-1 rounded-full ${
                                isDownloading 
                                  ? 'bg-blue-400' 
                                  : isRedrawing 
                                    ? 'bg-cyan-400' 
                                    : 'bg-violet-400'
                              }`}
                              animate={{ opacity: [0.3, 1, 0.3] }}
                              transition={{ duration: 1, repeat: Infinity, delay: i * 0.2 }}
                            />
                          ))}
                        </div>
                      </motion.div>
                    )}
                  </AnimatePresence>

                  {/* 生成失败覆盖层 */}
                  {isFailed && !isInProgress && !isRedrawing && (
                    <div className="absolute inset-0 bg-red-900/70 backdrop-blur-sm flex flex-col items-center justify-center">
                      <XCircle size={28} className="text-red-400 mb-2" />
                      <span className="text-white/80 text-xs font-medium">生成失败</span>
                      <span className="text-white/50 text-[10px] mt-0.5">请尝试重新绘制</span>
                    </div>
                  )}

                  {/* 悬浮操作层 - 精简文字按钮 */}
                  <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent opacity-0 group-hover/image:opacity-100 transition-opacity duration-200 flex items-end justify-center pb-3 pointer-events-none group-hover/image:pointer-events-auto">
                    <div className="flex items-center gap-3 text-xs font-medium text-white/70">
                      <motion.button
                        whileHover={{ scale: 1.1, color: '#fff' }}
                        whileTap={{ scale: 0.95 }}
                        onClick={(e) => {
                          e.stopPropagation();
                          setEditingProp({
                            id: prop.id,
                            name: prop.name,
                            prompt: prop.prompt || '',
                            imageUrl,
                          });
                          setShowEditProp(true);
                        }}
                        className="hover:text-white transition-colors"
                        title="编辑道具信息"
                      >
                        编辑
                      </motion.button>
                      <span className="text-white/20">|</span>
                      <motion.button
                        whileHover={{ scale: 1.1, color: '#c4b5fd' }}
                        whileTap={{ scale: 0.95 }}
                        onClick={(e) => {
                          e.stopPropagation();
                          handleGenerateImage(prop.id);
                        }}
                        disabled={isGenerating || isRedrawing}
                        className="text-violet-300 hover:text-violet-200 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                        title="重绘道具图片"
                      >
                        重绘
                      </motion.button>
                      {imageUrl && (
                        <>
                          <span className="text-white/20">|</span>
                          <motion.button
                            whileHover={{ scale: 1.1, color: '#fff' }}
                            whileTap={{ scale: 0.95 }}
                            onClick={(e) => {
                              e.stopPropagation();
                              setSelectedProp({ id: prop.id, name: prop.name });
                              setShowHistory(true);
                            }}
                            className="hover:text-white transition-colors relative"
                            title="查看图片历史"
                          >
                            图集
                            {((prop as any).image_version_count || 0) > 1 && (
                              <span className="absolute -top-2.5 -right-2 min-w-[16px] h-4 px-1 rounded-full bg-violet-500 text-[10px] text-white flex items-center justify-center font-medium">
                                {(prop as any).image_version_count}
                              </span>
                            )}
                          </motion.button>
                        </>
                      )}
                    </div>
                  </div>
                </div>

                {/* 道具信息 */}
                <div className="mt-3 px-0.5">
                  <h3 className="text-sm font-semibold text-white truncate group-hover:text-violet-300 transition-colors mb-1.5">
                    {displayedName}
                  </h3>
                  <p className="text-xs text-white/40 line-clamp-2 leading-relaxed">
                    {prop.prompt || '暂无描述'}
                  </p>
                </div>
              </motion.div>
            );
          })}

          {/* 添加道具卡片 */}
          <motion.div
            variants={cardVariants}
            whileHover={{ scale: 1.02 }}
            onClick={() => setShowAddProp(true)}
            className="aspect-square rounded-xl border-2 border-dashed border-white/[0.08] hover:border-violet-500/30 flex flex-col items-center justify-center cursor-pointer transition-all group"
          >
            <div className="w-12 h-12 rounded-xl bg-white/[0.03] group-hover:bg-violet-500/10 flex items-center justify-center mb-3 transition-colors">
              <Plus size={24} className="text-white/20 group-hover:text-violet-400 transition-colors" />
            </div>
            <span className="text-white/30 group-hover:text-violet-300 text-sm transition-colors">
              添加道具
            </span>
          </motion.div>

          {/* 从公共库导入卡片 */}
          <motion.div
            variants={cardVariants}
            whileHover={{ scale: 1.02 }}
            onClick={() => setShowImportModal(true)}
            className="aspect-square rounded-xl border-2 border-dashed border-white/[0.08] hover:border-amber-500/30 flex flex-col items-center justify-center cursor-pointer transition-all group"
          >
            <div className="w-12 h-12 rounded-xl bg-white/[0.03] group-hover:bg-amber-500/10 flex items-center justify-center mb-3 transition-colors">
              <Download size={24} className="text-white/20 group-hover:text-amber-400 transition-colors" />
            </div>
            <span className="text-white/30 group-hover:text-amber-300 text-sm transition-colors">
              从公共库导入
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

      {/* 历史图片弹窗 */}
      {analysisId && selectedProp && (
        <EntityImageHistoryModal
          isOpen={showHistory}
          onClose={() => {
            setShowHistory(false);
            setSelectedProp(null);
          }}
          analysisId={analysisId}
          entityType="prop"
          entityId={selectedProp.id}
          entityName={selectedProp.name}
          onVersionChange={() => loadProps()}
        />
      )}

      {/* 添加道具弹窗 */}
      {analysisId && (
        <AddPropModal
          isOpen={showAddProp}
          onClose={() => setShowAddProp(false)}
          projectId={analysisId}
          hasStyleAnchor={hasStyleAnchor}
          projectStyleName={projectStyleName}
          onSuccess={handleAddPropSuccess}
        />
      )}

      {/* 从公共库导入道具弹窗 */}
      {analysisId && (
        <ImportPublicPropsModal
          isOpen={showImportModal}
          onClose={() => setShowImportModal(false)}
          projectId={analysisId}
          onSuccess={() => {
            loadProps();
            onRefresh('props');
          }}
        />
      )}

      {/* 编辑道具弹窗 */}
      {analysisId && editingProp && (
        <EditPropModal
          isOpen={showEditProp}
          onClose={() => setShowEditProp(false)}
          propId={editingProp.id}
          initialName={editingProp.name}
          initialPrompt={editingProp.prompt}
          imageUrl={editingProp.imageUrl}
          onSuccess={() => {
            loadProps();
            onRefresh('props');
          }}
        />
      )}

      {/* 删除确认弹窗 */}
      <ConfirmModal
        isOpen={confirmDeleteId !== null}
        message="确定要删除该道具吗？此操作无法撤销。"
        confirmText="删除"
        cancelText="取消"
        confirmType="danger"
        onConfirm={confirmDeleteProp}
        onCancel={() => setConfirmDeleteId(null)}
      />

      {/* 发布到公共库弹窗 */}
      <AnimatePresence>
        {publishingProp && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
            onClick={() => {
              if (!isPublishing) {
                setPublishingProp(null);
                setPublishTags('');
              }
            }}
          >
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              onClick={(e) => e.stopPropagation()}
              className="bg-gray-800 border border-white/10 rounded-2xl p-6 w-96 shadow-2xl"
            >
              {publishSuccess ? (
                <div className="flex flex-col items-center py-4">
                  <div className="w-14 h-14 rounded-full bg-emerald-500/20 flex items-center justify-center mb-4">
                    <Check size={28} className="text-emerald-400" />
                  </div>
                  <h3 className="text-lg font-semibold text-white">发布成功！</h3>
                  <p className="text-sm text-white/50 mt-1">道具已添加到公共道具库</p>
                </div>
              ) : (
                <>
                  <div className="flex items-center gap-3 mb-5">
                    <div className="w-10 h-10 rounded-xl bg-emerald-500/20 flex items-center justify-center">
                      <Share2 size={20} className="text-emerald-400" />
                    </div>
                    <div>
                      <h3 className="text-lg font-semibold text-white">发布到公共库</h3>
                      <p className="text-xs text-white/50">将道具「{publishingProp.name}」分享给其他项目使用</p>
                    </div>
                  </div>

                  <div className="mb-5">
                    <label className="block text-sm text-white/70 mb-2">标签（可选，逗号分隔）</label>
                    <input
                      type="text"
                      value={publishTags}
                      onChange={(e) => setPublishTags(e.target.value)}
                      placeholder="如：武器,神器,玄幻"
                      className="w-full px-4 py-2.5 bg-white/5 border border-white/10 rounded-lg text-sm text-white placeholder:text-white/30 focus:outline-none focus:border-emerald-500/50 transition-colors"
                    />
                  </div>

                  <div className="flex gap-3">
                    <button
                      onClick={() => {
                        setPublishingProp(null);
                        setPublishTags('');
                      }}
                      disabled={isPublishing}
                      className="flex-1 px-4 py-2.5 bg-white/5 hover:bg-white/10 text-white/70 rounded-lg text-sm font-medium transition-colors disabled:opacity-50"
                    >
                      取消
                    </button>
                    <button
                      onClick={handlePublishProp}
                      disabled={isPublishing}
                      className="flex-1 px-4 py-2.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-sm font-medium transition-colors disabled:opacity-50 flex items-center justify-center gap-2"
                    >
                      {isPublishing ? (
                        <>
                          <Loader2 size={14} className="animate-spin" />
                          发布中...
                        </>
                      ) : (
                        '确认发布'
                      )}
                    </button>
                  </div>
                </>
              )}
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 图片放大弹窗 - 点击空白区域关闭 */}
      {typeof document !== 'undefined' && ReactDOM.createPortal(
        <AnimatePresence>
          {zoomImageUrl && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.15 }}
              className="fixed inset-0 z-[999999] flex items-center justify-center bg-black/90 cursor-pointer"
              onClick={() => setZoomImageUrl(null)}
            >
              <motion.img
                initial={{ scale: 0.9, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                exit={{ scale: 0.9, opacity: 0 }}
                transition={{ duration: 0.15 }}
                src={zoomImageUrl}
                alt="放大图片"
                className="max-w-[75vw] max-h-[80vh] object-contain rounded-xl shadow-2xl"
                onClick={(e) => e.stopPropagation()}
              />
            </motion.div>
          )}
        </AnimatePresence>,
        document.body
      )}
    </div>
  );
}
