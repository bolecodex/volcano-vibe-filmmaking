/**
 * PropsTab - 道具列表 Tab 组件
 * 
 * 展示道具列表，支持查看详情、筛选、生成图片、查看历史版本等功能
 */
import React, { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Loader2,
  Package,
  Plus,
  Sparkles,
  History,
} from 'lucide-react';
import { api } from '@/services/api';
import type { ProjectPropItem } from '@/types/novelAnalyzer';
import BatchGenerateModal, { type BatchGenerateStatus } from '@/components/BatchGenerateModal';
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


interface PropsTabProps {
  analysisId: string | null;
  isLoading: boolean;
  onRefresh: () => void;
}

export default function PropsTab({
  analysisId,
  isLoading: parentLoading,
  onRefresh,
}: PropsTabProps) {
  const [props, setProps] = useState<ProjectPropItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [generatingIds, setGeneratingIds] = useState<Set<number>>(new Set());
  const [isBatchGenerating, setIsBatchGenerating] = useState(false);

  // 弹窗状态
  const [showModal, setShowModal] = useState(false);
  const [modalStatus, setModalStatus] = useState<BatchGenerateStatus>('submitting');
  const [modalMessage, setModalMessage] = useState('');
  
  // 历史弹窗状态
  const [showHistory, setShowHistory] = useState(false);
  const [selectedProp, setSelectedProp] = useState<{ id: number; name: string } | null>(null);

  // 处理生成单个道具图片
  const handleGenerateImage = useCallback(async (propId: number) => {
    if (!analysisId || generatingIds.has(propId)) return;
    
    // 获取道具的 prompt
    const prop = props.find((p) => p.id === propId);
    const propPrompt = prop?.description || '';
    
    setGeneratingIds((prev) => new Set(prev).add(propId));
    
    try {
      const response = await api.generatePropImage(analysisId, propId, {
        prompt: propPrompt || 'Prop item, high quality, detailed, clean background',
        size: '2K',
        aspect_ratio: '1:1',
      });

      if (response.success) {
        // 更新道具图片
        setProps((prev) =>
          prev.map((p) =>
            p.id === propId
              ? {
                  ...p,
                  image_path: response.image_path || p.image_path,
                  image_url: response.image_url || p.image_url,
                }
              : p
          )
        );
      }
    } catch (err) {
      console.error('生成道具图片失败:', err);
    } finally {
      setGeneratingIds((prev) => {
        const next = new Set(prev);
        next.delete(propId);
        return next;
      });
    }
  }, [analysisId, generatingIds, props]);

  // 批量生成道具图片
  const handleBatchGenerate = useCallback(async () => {
    if (!analysisId || isBatchGenerating) return;

    // 显示提交中弹窗
    setShowModal(true);
    setModalStatus('submitting');
    setModalMessage('正在提交生成任务...');
    setIsBatchGenerating(true);

    // 标记所有待生成的道具为生成中
    const pendingIds = props
      .filter((p) => !p.image_path && !p.image_url)
      .map((p) => p.id);

    setGeneratingIds(new Set(pendingIds));

    try {
      const response = await api.batchGeneratePropImages(analysisId, {
        pending_only: true,
        size: '2K',
        aspect_ratio: '1:1',
        concurrency: 3,
      });

      if (response.success) {
        setModalStatus('success');
        setModalMessage(`已提交 ${pendingIds.length} 个道具图片生成任务`);
        // 刷新数据
        setTimeout(() => {
          loadProps();
          onRefresh();
        }, 1500);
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
  }, [analysisId, isBatchGenerating, props, onRefresh]);

  // 加载道具数据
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

  // 初始加载
  useEffect(() => {
    loadProps();
  }, [loadProps]);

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

  // 空状态
  if (props.length === 0) {
    return (
      <div className="h-full flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-center"
        >
          <div className="w-20 h-20 rounded-3xl bg-white/[0.02] border border-white/[0.06] flex items-center justify-center mx-auto mb-6">
            <Package size={32} className="text-white/15" />
          </div>
          <p className="text-white/30 text-sm">暂无道具数据</p>
          <p className="text-white/20 text-xs mt-2">道具将在分析完成后显示</p>
        </motion.div>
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

      {/* 道具网格 */}
      <div className="flex-1 overflow-y-auto custom-scrollbar">
        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="show"
          className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4 p-6"
        >
          {props.map((prop) => {
            const imageUrl = convertToStaticPath(prop.image_path) || prop.image_url;
            const isGenerating = generatingIds.has(prop.id);

            return (
              <motion.div
                key={prop.id}
                variants={cardVariants}
                whileHover={{ y: -4 }}
                className="group cursor-pointer"
              >
                <div className="relative aspect-square rounded-xl overflow-hidden bg-gradient-to-br from-white/[0.03] to-white/[0.01] border border-white/[0.06] group-hover:border-violet-500/30 transition-all">
                  {/* 图片 */}
                  {imageUrl ? (
                    <img
                      src={imageUrl}
                      alt={prop.name}
                      className="absolute inset-0 w-full h-full object-cover"
                    />
                  ) : (
                    <div className="absolute inset-0 flex flex-col items-center justify-center">
                      <Package size={32} className="text-white/10 mb-2" />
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
                        whileHover={{ scale: 1.05 }}
                        whileTap={{ scale: 0.95 }}
                        onClick={(e) => {
                          e.stopPropagation();
                          handleGenerateImage(prop.id);
                        }}
                        disabled={isGenerating}
                        className="flex-1 py-1.5 bg-gradient-to-r from-violet-600 to-fuchsia-600 hover:from-violet-500 hover:to-fuchsia-500 text-white text-xs rounded-lg flex items-center justify-center gap-1.5 disabled:opacity-50 cursor-pointer shadow-lg shadow-violet-500/20"
                      >
                        <Sparkles size={12} />
                        生成
                      </motion.button>
                      {/* 查看历史按钮 */}
                      {imageUrl && (
                        <motion.button
                          whileHover={{ scale: 1.05 }}
                          whileTap={{ scale: 0.95 }}
                          onClick={(e) => {
                            e.stopPropagation();
                            setSelectedProp({ id: prop.id, name: prop.name });
                            setShowHistory(true);
                          }}
                          className="py-1.5 px-2.5 bg-slate-700/80 hover:bg-slate-600/80 text-white text-xs rounded-lg flex items-center justify-center gap-1 cursor-pointer"
                        >
                          <History size={12} />
                        </motion.button>
                      )}
                    </div>
                  </div>
                </div>

                {/* 道具信息 */}
                <div className="mt-3">
                  <h3 className="text-sm font-medium text-white truncate group-hover:text-violet-300 transition-colors">
                    {prop.name}
                  </h3>
                  <p className="text-xs text-white/40 mt-1 line-clamp-2">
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
            className="aspect-square rounded-xl border-2 border-dashed border-white/[0.08] hover:border-violet-500/30 flex flex-col items-center justify-center cursor-pointer transition-all group"
          >
            <div className="w-12 h-12 rounded-xl bg-white/[0.03] group-hover:bg-violet-500/10 flex items-center justify-center mb-3 transition-colors">
              <Plus size={24} className="text-white/20 group-hover:text-violet-400 transition-colors" />
            </div>
            <span className="text-white/30 group-hover:text-violet-300 text-sm transition-colors">
              添加道具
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
    </div>
  );
}

