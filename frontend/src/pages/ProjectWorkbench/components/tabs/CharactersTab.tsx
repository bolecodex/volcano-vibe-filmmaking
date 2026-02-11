/**
 * CharactersTab - 角色列表 Tab 组件
 * 
 * 展示角色列表，支持生成图片、编辑角色信息、查看历史版本等功能
 */
import React, { useState, useCallback, useEffect, useRef } from 'react';
import ReactDOM from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Loader2,
  Users,
  Plus,
  User,
  Trash2,
  XCircle,
  ChevronDown,
  Share2,
  Check,
  Download,
  Sparkles,
  BookOpen,
  Wand2,
} from 'lucide-react';
import { api } from '@/services/api';
import { useNotificationContext } from '@/contexts/NotificationContext';
import { SSE_EVENTS, type AssetGeneratedPayload, type AssetFailedPayload } from '@/constants/sseEvents';
import type { CharacterWithImages } from '@/types/novelAnalyzer';
import BatchGenerateModal, { type BatchGenerateStatus } from '@/components/BatchGenerateModal';
import EntityImageHistoryModal from '@/components/EntityImageHistoryModal';
import AddCharacterModal from '@/components/AddCharacterModal';
import EditCharacterModal from '@/components/EditCharacterModal';
import ConfirmModal from '@/components/ConfirmModal';
import ImportPublicCharactersModal from '@/components/ImportPublicCharactersModal';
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

interface CharactersTabProps {
  analysisId: string | null;
  characters: CharacterWithImages[];
  setCharacters: React.Dispatch<React.SetStateAction<CharacterWithImages[]>>;
  isLoading: boolean;
  onRefresh: (scope?: RefreshScope) => void;
  hasStyleAnchor?: boolean;  // 项目是否有风格锚点
  projectStyleName?: string;  // 项目风格名称
  onFocusCharacter?: (character: { id: number; name: string } | null) => void;  // 聚焦角色回调
}

export default function CharactersTab({
  analysisId,
  characters,
  setCharacters,
  isLoading,
  onRefresh,
  hasStyleAnchor = false,
  projectStyleName = '',
  onFocusCharacter,
}: CharactersTabProps) {
  const [searchQuery, setSearchQuery] = useState('');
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
  const [selectedCharacter, setSelectedCharacter] = useState<{ id: number; name: string } | null>(null);

  // 添加角色弹窗状态
  const [showAddCharacter, setShowAddCharacter] = useState(false);

  // 导入公共库弹窗状态
  const [showImportPublic, setShowImportPublic] = useState(false);

  // 删除确认状态
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  // 编辑角色弹窗状态
  const [showEditCharacter, setShowEditCharacter] = useState(false);
  const [editingCharacter, setEditingCharacter] = useState<{
    id: number;
    name: string;
    prompt: string;
    imageUrl: string | null;
  } | null>(null);

  // 正在重绘中的角色 ID 集合
  const [redrawingIds, setRedrawingIds] = useState<Set<number>>(new Set());

  // 发布到公共库状态
  const [publishingCharacter, setPublishingCharacter] = useState<{ id: number; name: string } | null>(null);
  const [publishTags, setPublishTags] = useState('');
  const [isPublishing, setIsPublishing] = useState(false);
  const [publishSuccess, setPublishSuccess] = useState(false);

  // 图片放大弹窗状态
  const [zoomImageUrl, setZoomImageUrl] = useState<string | null>(null);

  // 当前聚焦的角色 ID（用于高亮显示）
  const [focusedCharacterId, setFocusedCharacterId] = useState<number | null>(null);

  // SSE 通知订阅
  const { subscribe } = useNotificationContext();

  // ========== 初始化时根据 image_status 同步生成状态 ==========
  useEffect(() => {
    // 根据后端状态重新计算集合（同步模式，确保与后端状态一致）
    // pending: 队列等待中，generating: 正在生成，downloading: 正在下载
    const newGeneratingIds = new Set<number>();
    characters.forEach((char) => {
      const imageStatus = (char as any).image_status;
      if (imageStatus === 'generating' || imageStatus === 'pending' || imageStatus === 'downloading') {
        newGeneratingIds.add(char.id);
      }
    });

    // 直接替换集合，确保与后端状态同步（移除已完成的 ID）
    setGeneratingIds(newGeneratingIds);
  }, [characters]);

  // 处理添加角色成功
  const handleAddCharacterSuccess = useCallback((characterId: number, isRedrawing: boolean) => {
    if (isRedrawing) {
      // 添加到重绘中集合
      setRedrawingIds((prev) => new Set(prev).add(characterId));
    }
    // 刷新角色列表
    onRefresh('characters');
  }, [onRefresh]);

  // 确认删除角色
  const confirmDeleteCharacter = useCallback(async () => {
    if (!confirmDeleteId || !analysisId || deletingId) return;

    setDeletingId(confirmDeleteId);
    setConfirmDeleteId(null);

    try {
      const response = await api.deleteCharacter(analysisId, confirmDeleteId);
      if (response.success) {
        onRefresh('characters');
      }
    } catch (err: any) {
      console.error('删除角色失败:', err);
    } finally {
      setDeletingId(null);
    }
  }, [confirmDeleteId, analysisId, deletingId, onRefresh]);

  // 发布角色到公共库
  const handlePublishCharacter = useCallback(async () => {
    if (!publishingCharacter || !analysisId || isPublishing) return;

    setIsPublishing(true);
    try {
      const response = await api.publishCharacterToPublic(analysisId, publishingCharacter.id, publishTags);
      if (response.success) {
        setPublishSuccess(true);
        setTimeout(() => {
          setPublishingCharacter(null);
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
  }, [publishingCharacter, analysisId, isPublishing, publishTags]);

  // ========== SSE 订阅：监听素材生成完成事件 ==========
  useEffect(() => {
    // 订阅素材生成完成事件
    const unsubGenerated = subscribe(SSE_EVENTS.ASSET.GENERATED, (payload) => {
      const { entity_type, entity_id, image_url, image_path } = payload as AssetGeneratedPayload;

      // 只处理角色类型的事件
      if (entity_type === 'character') {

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

        // 更新角色图片和状态
        setCharacters((prev) =>
          prev.map((c) =>
            c.id === entity_id
              ? {
                ...c,
                front_image_path: image_path || (c as any).front_image_path,
                front_image_url: image_url || (c as any).front_image_url,
                image_status: 'completed' as const,
              }
              : c
          )
        );
      }
    });

    // 订阅素材生成失败事件
    const unsubFailed = subscribe(SSE_EVENTS.ASSET.FAILED, (payload) => {
      const { entity_type, entity_id, error } = payload as AssetFailedPayload;

      if (entity_type === 'character') {
        console.warn('❌ CharactersTab: 角色图片生成失败', entity_id, error);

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

        // 更新角色状态为失败
        setCharacters((prev) =>
          prev.map((c) =>
            c.id === entity_id
              ? { ...c, image_status: 'failed' as const }
              : c
          )
        );
      }
    });

    return () => {
      unsubGenerated();
      unsubFailed();
    };
  }, [subscribe, setCharacters]);

  // 过滤角色（兼容两种数据格式）
  const filteredCharacters = characters.filter((char) => {
    const name = (char as any).name || char.elementCtx?.name || '';
    return name.toLowerCase().includes(searchQuery.toLowerCase());
  });

  // 获取待生成角色数量
  const pendingCount = characters.filter(
    (c) => !c.images?.length || c.images.every((img) => !img.path && !img.url)
  ).length;

  // 生成单个角色图片（异步模式，依赖 SSE 事件更新状态）
  const handleGenerateImage = useCallback(
    async (characterId: number) => {
      if (!analysisId || generatingIds.has(characterId)) return;

      // 获取角色的 prompt
      const character = characters.find((c) => c.id === characterId);
      const characterPrompt = (character as any)?.prompt || character?.elementCtx?.prompt || '';

      // 添加到生成中集合
      setGeneratingIds((prev) => new Set(prev).add(characterId));

      try {
        // 使用统一媒体生成接口（异步模式）
        const response = await api.generateMedia({
          prompt: characterPrompt || 'Character portrait, high quality, detailed, anime style',
          model: 'seedream-4.5',
          mode: 't2i',
          aspect_ratio: '3:4',
          size: '2K',
          project_id: analysisId,
          entity_type: 'character',
          entity_id: characterId,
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
            next.delete(characterId);
            return next;
          });
        }
      } catch (err) {
        console.error('生成图片失败:', err);
        // 请求失败，从生成中集合移除
        setGeneratingIds((prev) => {
          const next = new Set(prev);
          next.delete(characterId);
          return next;
        });
      }
      // 注意：不在 finally 中清除状态，而是在 SSE 事件回调中处理
    },
    [analysisId, generatingIds, characters]
  );

  // 批量生成（使用统一媒体生成接口）
  const handleBatchGenerate = useCallback(async (regenerateAll: boolean) => {
    if (!analysisId || isBatchGenerating) return;

    setShowBatchMenu(false);
    setIsBatchGenerating(true);

    // 根据模式选择要生成的角色
    let targetCharacters: typeof characters;
    if (regenerateAll) {
      // 重新生成全部：所有角色
      targetCharacters = characters;
    } else {
      // 仅生成待处理：没有图片的角色
      targetCharacters = characters.filter((c) => {
        const frontImagePath = (c as any).front_image_path;
        const frontImageUrl = (c as any).front_image_url;
        const currentImage = c.images?.find((img) => img.is_current);
        const hasImage = frontImagePath || frontImageUrl || currentImage?.path || currentImage?.url;
        return !hasImage;
      });
    }

    const targetIds = targetCharacters.map((c) => c.id);

    if (targetIds.length === 0) {
      setIsBatchGenerating(false);
      return;
    }

    // 设置所有目标角色为生成中状态
    setGeneratingIds(new Set(targetIds));

    try {
      // 使用统一媒体生成接口，并发提交所有任务
      const generatePromises = targetCharacters.map(async (character) => {
        const characterPrompt = (character as any)?.prompt || character?.elementCtx?.prompt || '';

        try {
          const response = await api.generateMedia({
            prompt: characterPrompt || 'Character portrait, high quality, detailed, anime style',
            model: 'seedream-4.5',
            mode: 't2i',
            aspect_ratio: '3:4',
            size: '2K',
            project_id: analysisId,
            entity_type: 'character',
            entity_id: character.id,
            sync: false,  // 异步模式
            priority: 5,
          });

          return { characterId: character.id, success: response.success, taskId: response.task_id };
        } catch (err) {
          console.error(`角色 ${character.id} 生成任务提交失败:`, err);
          return { characterId: character.id, success: false };
        }
      });

      // 等待所有任务提交完成
      const results = await Promise.all(generatePromises);
      const successCount = results.filter(r => r.success).length;

      if (successCount > 0) {
        // 任务提交成功，通过 SSE 事件监听结果
        // 刷新数据以获取最新状态
        setTimeout(() => onRefresh('characters'), 500);
      }

      // 移除提交失败的角色的生成中状态
      const failedIds = results.filter(r => !r.success).map(r => r.characterId);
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
  }, [analysisId, isBatchGenerating, characters, onRefresh]);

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

  // 组件挂载时刷新数据，确保获取最新的 image_status
  useEffect(() => {
    if (analysisId) {
      onRefresh('characters');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [analysisId]);

  // 加载中状态
  if (isLoading && characters.length === 0) {
    return (
      <div className="h-full flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex flex-col items-center gap-4"
        >
          <div className="relative">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-cyan-500/20 to-teal-500/20 flex items-center justify-center">
              <Loader2 className="w-7 h-7 text-cyan-400 animate-spin" />
            </div>
          </div>
          <span className="text-white/40 text-sm">正在提取角色信息...</span>
        </motion.div>
      </div>
    );
  }

  // 空状态 - 提供手动添加入口
  if (characters.length === 0) {
    return (
      <div className="h-full flex flex-col">
        {/* 空状态主体 */}
        <div className="flex-1 flex items-center justify-center">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="text-center"
          >
            <div className="w-20 h-20 rounded-3xl bg-gradient-to-br from-cyan-500/10 to-teal-500/10 border border-white/[0.06] flex items-center justify-center mx-auto mb-6">
              <Users size={32} className="text-cyan-400/40" />
            </div>
            <p className="text-white/40 text-sm mb-6">暂无角色数据</p>
            
            {/* 操作按钮 */}
            <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => setShowAddCharacter(true)}
                className="flex items-center gap-2 px-5 py-2.5 rounded-xl
                         bg-gradient-to-r from-violet-600 to-fuchsia-600 
                         hover:from-violet-500 hover:to-fuchsia-500
                         text-white text-sm font-medium
                         shadow-lg shadow-violet-500/20
                         transition-all duration-200 cursor-pointer"
              >
                <Plus size={18} />
                <span>手动添加角色</span>
              </motion.button>
              
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => setShowImportPublic(true)}
                className="flex items-center gap-2 px-5 py-2.5 rounded-xl
                         bg-white/[0.04] hover:bg-white/[0.08]
                         text-white/70 hover:text-white text-sm font-medium
                         border border-white/[0.06] hover:border-emerald-500/30
                         transition-all duration-200 cursor-pointer"
              >
                <Download size={18} />
                <span>从公共库导入</span>
              </motion.button>
            </div>
            
            <p className="text-white/20 text-xs mt-6">或点击"开始分析"自动提取角色</p>
          </motion.div>
        </div>
        
        {/* 添加角色弹窗 */}
        {analysisId && (
          <AddCharacterModal
            isOpen={showAddCharacter}
            onClose={() => setShowAddCharacter(false)}
            projectId={analysisId}
            hasStyleAnchor={hasStyleAnchor}
            projectStyleName={projectStyleName}
            onSuccess={handleAddCharacterSuccess}
          />
        )}

        {/* 导入公共角色弹窗 */}
        {analysisId && (
          <ImportPublicCharactersModal
            isOpen={showImportPublic}
            onClose={() => setShowImportPublic(false)}
            projectId={analysisId}
            onSuccess={() => onRefresh('characters')}
          />
        )}
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* 精简工具栏 */}
      <div className="flex-shrink-0 px-4 py-2.5 border-b border-white/[0.04] flex items-center justify-between">
        <span className="text-white/50 text-sm">
          共 <span className="text-white/70">{characters.length}</span> 个角色
        </span>

        <div className="relative" ref={batchMenuRef}>
          <motion.button
            whileHover={{ scale: 1.02, y: -1 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => setShowBatchMenu(!showBatchMenu)}
            disabled={isBatchGenerating || characters.length === 0}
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
                    {characters.length}
                  </span>
                </button>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>

      {/* 角色网格 - 优化：减少列数让卡片更大 */}
      <div className="flex-1 overflow-y-auto custom-scrollbar">
        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="show"
          className="grid grid-cols-2 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-5 p-6"
        >
          {filteredCharacters.map((character) => {
            // 优先使用直接字段，兼容 elementCtx
            const name = (character as any).name || character.elementCtx?.name || '未知角色';
            // 使用 prompt 字段作为描述
            const prompt = (character as any).prompt || character.elementCtx?.prompt || '';
            const currentImage = character.images?.find((img) => img.is_current);
            // 尝试多种图片路径
            const frontImagePath = (character as any).front_image_path;
            const frontImageUrl = (character as any).front_image_url;
            const imageUrl = getImageUrl(frontImageUrl, frontImagePath) || getImageUrl(currentImage?.url, currentImage?.path);
            const imageStatus = (character as any).image_status || 'none';
            // pending: 队列等待中，generating: 正在生成，downloading: 正在下载
            const isGenerating = generatingIds.has(character.id) || imageStatus === 'generating' || imageStatus === 'pending';
            const isDownloading = imageStatus === 'downloading';
            const isRedrawing = redrawingIds.has(character.id);
            const isFailed = imageStatus === 'failed';
            const isInProgress = isGenerating || isDownloading;

            // 处理角色聚焦
            const handleCharacterFocus = () => {
              setFocusedCharacterId(character.id);
              onFocusCharacter?.({ id: character.id, name });
            };

            return (
              <motion.div
                key={character.id}
                variants={cardVariants}
                whileHover={{ y: -4 }}
                onClick={handleCharacterFocus}
                className={`group cursor-pointer ${focusedCharacterId === character.id ? 'ring-2 ring-violet-500/50 rounded-xl' : ''}`}
              >
                {/* 更大的卡片，使用 2:3 比例让人物更完整显示 */}
                <div
                  className="group/image relative aspect-[2/3] rounded-xl overflow-hidden bg-gradient-to-br from-white/[0.03] to-white/[0.01] border border-white/[0.06] group-hover:border-violet-500/30 transition-all shadow-lg cursor-pointer"
                  onClick={() => imageUrl && setZoomImageUrl(imageUrl)}
                >
                  {/* 左上角发布按钮 - 悬浮显示 */}
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      setPublishingCharacter({ id: character.id, name });
                    }}
                    className="absolute top-2 left-2 p-1.5 rounded-lg bg-black/60 hover:bg-emerald-600/90 backdrop-blur-sm opacity-0 group-hover:opacity-100 transition-all z-10 duration-200 transform hover:scale-105"
                    title="发布到公共库"
                  >
                    <Share2 size={14} className="text-white/90" />
                  </button>

                  {/* 右上角删除按钮 - 常显 */}
                  {deletingId !== character.id && (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setConfirmDeleteId(character.id);
                      }}
                      className="absolute top-2 right-2 p-1.5 rounded-lg bg-black/60 
                        hover:bg-red-500/80 transition-colors z-10"
                    >
                      <Trash2 size={14} className="text-white/70 hover:text-white" />
                    </button>
                  )}

                  {/* 图片 - 使用 object-top 确保头部优先显示 */}
                  {imageUrl ? (
                    <img
                      src={imageUrl}
                      alt={name}
                      className="absolute inset-0 w-full h-full object-cover object-top cursor-zoom-in"
                    />
                  ) : (
                    <div className="absolute inset-0 flex flex-col items-center justify-center">
                      <User size={48} className="text-white/10 mb-2" />
                      <span className="text-white/20 text-sm">待生成</span>
                    </div>
                  )}

                  {/* 生成中/下载中/重绘中覆盖层 - 居中显示 */}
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
                          className={`w-12 h-12 rounded-full border-2 mb-3 ${
                            isDownloading
                              ? 'border-blue-500/30 border-t-blue-400'
                              : isRedrawing
                                ? 'border-cyan-500/30 border-t-cyan-400'
                                : 'border-violet-500/30 border-t-violet-400'
                          }`}
                        />
                        <span className="text-white/80 text-sm font-medium">
                          {isRedrawing 
                            ? '正在重绘中...' 
                            : isDownloading 
                              ? '正在下载中...' 
                              : '正在急速生成...'}
                        </span>
                        <div className="flex items-center gap-1.5 mt-2">
                          {[0, 1, 2].map((i) => (
                            <motion.div
                              key={i}
                              className={`w-1.5 h-1.5 rounded-full ${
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
                      <XCircle size={32} className="text-red-400 mb-3" />
                      <span className="text-white/80 text-sm font-medium">生成失败</span>
                      <span className="text-white/50 text-xs mt-1">请尝试重新绘制</span>
                    </div>
                  )}

                  {/* 悬浮操作层 - 精简文字按钮 */}
                  <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent opacity-0 group-hover/image:opacity-100 transition-opacity duration-200 flex items-end justify-center pb-3 pointer-events-none group-hover/image:pointer-events-auto">
                    <div className="flex items-center text-xs font-medium">
                      {/* 编辑 */}
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          setEditingCharacter({
                            id: character.id,
                            name,
                            prompt,
                            imageUrl,
                          });
                          setShowEditCharacter(true);
                        }}
                        className="px-3 py-1.5 text-white/70 hover:text-white hover:bg-white/10 rounded-l-md transition-colors cursor-pointer"
                      >
                        编辑
                      </button>
                      <span className="text-white/20">|</span>
                      {/* 重绘 */}
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          handleGenerateImage(character.id);
                        }}
                        disabled={isGenerating}
                        className={`px-3 py-1.5 text-violet-300 hover:text-violet-200 hover:bg-violet-500/10 transition-colors disabled:opacity-50 cursor-pointer ${!imageUrl ? 'rounded-r-md' : ''}`}
                      >
                        重绘
                      </button>
                      {/* 图集 - 仅有图片时显示 */}
                      {imageUrl && (
                        <>
                          <span className="text-white/20">|</span>
                          <button
                            onClick={(e) => {
                              e.stopPropagation();
                              setSelectedCharacter({ id: character.id, name });
                              setShowHistory(true);
                            }}
                            className="px-3 py-1.5 text-white/70 hover:text-white hover:bg-white/10 rounded-r-md transition-colors cursor-pointer relative"
                          >
                            图集
                            {((character as any).image_version_count || 0) > 1 && (
                              <span className="absolute -top-1.5 -right-0.5 min-w-[16px] h-4 px-1 rounded-full bg-violet-500 text-[10px] text-white flex items-center justify-center font-medium">
                                {(character as any).image_version_count}
                              </span>
                            )}
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                </div>


                {/* 角色信息 - 丰富展示 */}
                <div className="mt-3 px-0.5 relative group/info">
                  {/* 名称和角色类型 */}
                  <div className="flex items-center gap-2 mb-1.5">
                    <h3 className="text-sm font-semibold text-white group-hover:text-violet-300 transition-colors truncate flex-1" title={name}>
                      {name}
                    </h3>
                    {/* 角色类型徽章 */}
                    {(character as any).role_type && (
                      <span className={`text-[10px] px-1.5 py-0.5 rounded-full flex-shrink-0 ${
                        (character as any).role_type === 'protagonist' 
                          ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30' 
                          : 'bg-blue-500/20 text-blue-400 border border-blue-500/30'
                      }`}>
                        {(character as any).role_type === 'protagonist' ? '主角' : '配角'}
                      </span>
                    )}
                  </div>
                  
                  {/* 性别 · 年龄 */}
                  {((character as any).gender || (character as any).age) && (
                    <div className="text-[11px] text-white/50 mb-1.5 flex items-center gap-1.5">
                      {(character as any).gender && (
                        <span className={`${(character as any).gender === '男' ? 'text-sky-400' : (character as any).gender === '女' ? 'text-pink-400' : 'text-white/50'}`}>
                          {(character as any).gender}
                        </span>
                      )}
                      {(character as any).gender && (character as any).age && <span className="text-white/20">·</span>}
                      {(character as any).age && <span>{(character as any).age}</span>}
                      {/* 能力标签 */}
                      {(character as any).abilities && (
                        <>
                          <span className="text-white/20">·</span>
                          <span className="text-violet-400 flex items-center gap-0.5">
                            <Wand2 size={10} />
                            {(character as any).abilities.length > 12 ? `${(character as any).abilities.slice(0, 12)}...` : (character as any).abilities}
                          </span>
                        </>
                      )}
                    </div>
                  )}
                  
                  {/* 性格描述 */}
                  <p className="text-xs text-white/40 line-clamp-2 leading-relaxed" title={(character as any).personality || prompt}>
                    {(character as any).personality || prompt || '暂无描述'}
                  </p>
                  
                  {/* 悬浮详情面板 - 仅当有额外信息时显示 */}
                  {((character as any).appearance || (character as any).background) && (
                    <div className="absolute left-0 right-0 top-full mt-2 opacity-0 invisible group-hover/info:opacity-100 group-hover/info:visible transition-all duration-200 z-50">
                      <div className="bg-gray-900/95 backdrop-blur-lg border border-white/10 rounded-xl p-3 shadow-xl">
                        {/* 外观描述 */}
                        {(character as any).appearance && (
                          <div className="mb-2">
                            <div className="flex items-center gap-1.5 text-[10px] text-white/50 uppercase tracking-wider mb-1">
                              <Sparkles size={10} className="text-cyan-400" />
                              外观
                            </div>
                            <p className="text-xs text-white/70 leading-relaxed line-clamp-2">
                              {(character as any).appearance}
                            </p>
                          </div>
                        )}
                        
                        {/* 背景故事 */}
                        {(character as any).background && (
                          <div>
                            <div className="flex items-center gap-1.5 text-[10px] text-white/50 uppercase tracking-wider mb-1">
                              <BookOpen size={10} className="text-amber-400" />
                              背景
                            </div>
                            <p className="text-xs text-white/70 leading-relaxed line-clamp-3">
                              {(character as any).background}
                            </p>
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              </motion.div>
            );
          })}

          {/* 添加角色卡片 - 匹配新的卡片尺寸 */}
          <motion.div
            variants={cardVariants}
            whileHover={{ scale: 1.02 }}
            onClick={() => setShowAddCharacter(true)}
            className="aspect-[2/3] rounded-xl border-2 border-dashed border-white/[0.08] hover:border-violet-500/30 flex flex-col items-center justify-center cursor-pointer transition-all group"
          >
            <div className="w-14 h-14 rounded-xl bg-white/[0.03] group-hover:bg-violet-500/10 flex items-center justify-center mb-3 transition-colors">
              <Plus size={28} className="text-white/20 group-hover:text-violet-400 transition-colors" />
            </div>
            <span className="text-white/30 group-hover:text-violet-300 text-sm transition-colors">
              添加角色
            </span>
          </motion.div>

          {/* 从公共库导入卡片 */}
          <motion.div
            variants={cardVariants}
            whileHover={{ scale: 1.02 }}
            onClick={() => setShowImportPublic(true)}
            className="aspect-[2/3] rounded-xl border-2 border-dashed border-white/[0.08] hover:border-emerald-500/30 flex flex-col items-center justify-center cursor-pointer transition-all group"
          >
            <div className="w-14 h-14 rounded-xl bg-white/[0.03] group-hover:bg-emerald-500/10 flex items-center justify-center mb-3 transition-colors">
              <Download size={28} className="text-white/20 group-hover:text-emerald-400 transition-colors" />
            </div>
            <span className="text-white/30 group-hover:text-emerald-300 text-sm transition-colors text-center px-2">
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
      {
        analysisId && selectedCharacter && (
          <EntityImageHistoryModal
            isOpen={showHistory}
            onClose={() => {
              setShowHistory(false);
              setSelectedCharacter(null);
            }}
            analysisId={analysisId}
            entityType="character"
            entityId={selectedCharacter.id}
            entityName={selectedCharacter.name}
            onVersionChange={onRefresh}
          />
        )
      }

      {/* 添加角色弹窗 */}
      {
        analysisId && (
          <AddCharacterModal
            isOpen={showAddCharacter}
            onClose={() => setShowAddCharacter(false)}
            projectId={analysisId}
            hasStyleAnchor={hasStyleAnchor}
            projectStyleName={projectStyleName}
            onSuccess={handleAddCharacterSuccess}
          />
        )
      }

      {/* 导入公共角色弹窗 */}
      {
        analysisId && (
          <ImportPublicCharactersModal
            isOpen={showImportPublic}
            onClose={() => setShowImportPublic(false)}
            projectId={analysisId}
            onSuccess={() => onRefresh('characters')}
          />
        )
      }

      {/* 编辑角色弹窗 */}
      {
        editingCharacter && (
          <EditCharacterModal
            isOpen={showEditCharacter}
            onClose={() => {
              setShowEditCharacter(false);
              setEditingCharacter(null);
            }}
            characterId={editingCharacter.id}
            initialName={editingCharacter.name}
            initialPrompt={editingCharacter.prompt}
            imageUrl={editingCharacter.imageUrl}
            onSuccess={onRefresh}
          />
        )
      }

      {/* 删除确认弹窗 */}
      <ConfirmModal
        isOpen={confirmDeleteId !== null}
        message="确定要删除该角色吗？此操作无法撤销。"
        confirmText="删除"
        cancelText="取消"
        confirmType="danger"
        onConfirm={confirmDeleteCharacter}
        onCancel={() => setConfirmDeleteId(null)}
      />

      {/* 发布到公共库弹窗 */}
      <AnimatePresence>
        {publishingCharacter && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
            onClick={() => {
              if (!isPublishing) {
                setPublishingCharacter(null);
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
                  <p className="text-sm text-white/50 mt-1">角色已添加到公共角色库</p>
                </div>
              ) : (
                <>
                  <div className="flex items-center gap-3 mb-5">
                    <div className="w-10 h-10 rounded-xl bg-emerald-500/20 flex items-center justify-center">
                      <Share2 size={20} className="text-emerald-400" />
                    </div>
                    <div>
                      <h3 className="text-lg font-semibold text-white">发布到公共库</h3>
                      <p className="text-xs text-white/50">将角色「{publishingCharacter.name}」分享给其他项目使用</p>
                    </div>
                  </div>

                  <div className="mb-5">
                    <label className="block text-sm text-white/70 mb-2">标签（可选，逗号分隔）</label>
                    <input
                      type="text"
                      value={publishTags}
                      onChange={(e) => setPublishTags(e.target.value)}
                      placeholder="如：男主,热血,玄幻"
                      className="w-full px-4 py-2.5 bg-white/5 border border-white/10 rounded-lg text-sm text-white placeholder:text-white/30 focus:outline-none focus:border-emerald-500/50 transition-colors"
                    />
                  </div>

                  <div className="flex gap-3">
                    <button
                      onClick={() => {
                        setPublishingCharacter(null);
                        setPublishTags('');
                      }}
                      disabled={isPublishing}
                      className="flex-1 px-4 py-2.5 bg-white/5 hover:bg-white/10 text-white/70 rounded-lg text-sm font-medium transition-colors disabled:opacity-50"
                    >
                      取消
                    </button>
                    <button
                      onClick={handlePublishCharacter}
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
      {
        typeof document !== 'undefined' && ReactDOM.createPortal(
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
        )
      }
    </div >
  );
}

