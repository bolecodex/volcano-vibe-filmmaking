/**
 * CharactersTab - 角色列表 Tab 组件
 * 
 * 展示角色列表，支持生成图片、编辑角色信息等功能
 */
import React, { useState, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Loader2,
  Users,
  Wand2,
  RefreshCw,
  Search,
  Plus,
  User,
  Sparkles,
} from 'lucide-react';
import { api } from '@/services/api';
import type { CharacterWithImages } from '@/types/novelAnalyzer';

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

interface CharactersTabProps {
  analysisId: string | null;
  characters: CharacterWithImages[];
  setCharacters: React.Dispatch<React.SetStateAction<CharacterWithImages[]>>;
  isLoading: boolean;
  onRefresh: () => void;
}

export default function CharactersTab({
  analysisId,
  characters,
  setCharacters,
  isLoading,
  onRefresh,
}: CharactersTabProps) {
  const [searchQuery, setSearchQuery] = useState('');
  const [generatingIds, setGeneratingIds] = useState<Set<number>>(new Set());
  const [isBatchGenerating, setIsBatchGenerating] = useState(false);

  // 过滤角色
  const filteredCharacters = characters.filter((char) => {
    const name = char.elementCtx?.name || '';
    return name.toLowerCase().includes(searchQuery.toLowerCase());
  });

  // 获取待生成角色数量
  const pendingCount = characters.filter(
    (c) => !c.images?.length || c.images.every((img) => !img.path && !img.url)
  ).length;

  // 生成单个角色图片
  const handleGenerateImage = useCallback(
    async (characterId: number) => {
      if (!analysisId || generatingIds.has(characterId)) return;

      setGeneratingIds((prev) => new Set(prev).add(characterId));

      try {
        const response = await api.generateCharacterImage(analysisId, characterId, {
          size: '2K',
        });

        if (response.success) {
          // 更新角色图片
          setCharacters((prev) =>
            prev.map((c) =>
              c.id === characterId
                ? {
                    ...c,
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
                : c
            )
          );
        }
      } catch (err) {
        console.error('生成图片失败:', err);
      } finally {
        setGeneratingIds((prev) => {
          const next = new Set(prev);
          next.delete(characterId);
          return next;
        });
      }
    },
    [analysisId, generatingIds, setCharacters]
  );

  // 批量生成
  const handleBatchGenerate = useCallback(async () => {
    if (!analysisId || isBatchGenerating) return;

    setIsBatchGenerating(true);

    try {
      const response = await api.batchGenerateCharacterImages(analysisId, {
        pending_only: true,
        size: '2K',
        concurrency: 3,
      });

      if (response.success) {
        // 刷新数据
        onRefresh();
      }
    } catch (err) {
      console.error('批量生成失败:', err);
    } finally {
      setIsBatchGenerating(false);
    }
  }, [analysisId, isBatchGenerating, onRefresh]);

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

  // 空状态
  if (characters.length === 0) {
    return (
      <div className="h-full flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-center"
        >
          <div className="w-20 h-20 rounded-3xl bg-white/[0.02] border border-white/[0.06] flex items-center justify-center mx-auto mb-6">
            <Users size={32} className="text-white/15" />
          </div>
          <p className="text-white/30 text-sm">暂无角色数据</p>
          <p className="text-white/20 text-xs mt-2">角色将在分析完成后显示</p>
        </motion.div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* 工具栏 */}
      <div className="flex-shrink-0 px-6 py-4 border-b border-white/[0.06] bg-black/20">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-4">
            {/* 搜索框 */}
            <div className="relative">
              <Search
                size={14}
                className="absolute left-3 top-1/2 -translate-y-1/2 text-white/30"
              />
              <input
                type="text"
                placeholder="搜索角色..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-48 pl-9 pr-3 py-2 bg-white/[0.03] border border-white/[0.06] rounded-lg text-sm text-white placeholder-white/30 focus:outline-none focus:border-white/[0.15] transition-colors"
              />
            </div>

            {/* 角色数量 */}
            <span className="text-white/40 text-sm">
              共 {characters.length} 个角色
            </span>
          </div>

          <div className="flex items-center gap-3">
            {/* 刷新按钮 */}
            <motion.button
              whileHover={{ scale: 1.05, rotate: 180 }}
              whileTap={{ scale: 0.95 }}
              transition={{ rotate: { duration: 0.3 } }}
              onClick={onRefresh}
              className="p-2 rounded-lg bg-white/[0.03] hover:bg-white/[0.08] text-white/40 hover:text-white/80 transition-all border border-white/[0.06] cursor-pointer"
            >
              <RefreshCw size={16} />
            </motion.button>

            {/* 批量生成按钮 */}
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={handleBatchGenerate}
              disabled={isBatchGenerating || pendingCount === 0}
              className="flex items-center gap-2 px-4 py-2 bg-gradient-to-r from-cyan-500/20 to-teal-500/20 hover:from-cyan-500/30 hover:to-teal-500/30 text-cyan-300 text-sm rounded-lg border border-cyan-500/20 disabled:opacity-40 disabled:cursor-not-allowed transition-all cursor-pointer"
            >
              {isBatchGenerating ? (
                <Loader2 size={14} className="animate-spin" />
              ) : (
                <Wand2 size={14} />
              )}
              <span>批量生成</span>
              {pendingCount > 0 && (
                <span className="px-1.5 py-0.5 bg-cyan-500/30 rounded text-[10px]">
                  {pendingCount}
                </span>
              )}
            </motion.button>

            {/* 添加角色按钮 */}
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              className="flex items-center gap-2 px-4 py-2 bg-white/[0.05] hover:bg-white/[0.08] text-white/70 text-sm rounded-lg border border-white/[0.06] transition-all cursor-pointer"
            >
              <Plus size={14} />
              <span>添加角色</span>
            </motion.button>
          </div>
        </div>
      </div>

      {/* 角色网格 */}
      <div className="flex-1 overflow-y-auto custom-scrollbar">
        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="show"
          className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4 p-6"
        >
          {filteredCharacters.map((character) => {
            const name = character.elementCtx?.name || '未知角色';
            const gender = character.elementCtx?.gender || '';
            const ageGroup = character.elementCtx?.ageGroup || '';
            const prompt = character.elementCtx?.prompt || '';
            const currentImage = character.images?.find((img) => img.is_current);
            const imageUrl = convertToStaticPath(currentImage?.path) || currentImage?.url;
            const isGenerating = generatingIds.has(character.id);

            return (
              <motion.div
                key={character.id}
                variants={cardVariants}
                whileHover={{ y: -4 }}
                className="group cursor-pointer"
              >
                <div className="relative aspect-[3/4] rounded-xl overflow-hidden bg-gradient-to-br from-white/[0.03] to-white/[0.01] border border-white/[0.06] group-hover:border-cyan-500/30 transition-all">
                  {/* 图片 */}
                  {imageUrl ? (
                    <img
                      src={imageUrl}
                      alt={name}
                      className="absolute inset-0 w-full h-full object-cover"
                    />
                  ) : (
                    <div className="absolute inset-0 flex flex-col items-center justify-center">
                      <User size={32} className="text-white/10 mb-2" />
                      <span className="text-white/20 text-xs">待生成</span>
                    </div>
                  )}

                  {/* 生成中覆盖层 */}
                  <AnimatePresence>
                    {isGenerating && (
                      <motion.div
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        className="absolute inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center"
                      >
                        <div className="flex flex-col items-center gap-2">
                          <Loader2 size={24} className="text-cyan-400 animate-spin" />
                          <span className="text-white/70 text-xs">生成中...</span>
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
                          handleGenerateImage(character.id);
                        }}
                        disabled={isGenerating}
                        className="flex-1 py-1.5 bg-cyan-500/80 hover:bg-cyan-500 text-white text-xs rounded-lg flex items-center justify-center gap-1.5 disabled:opacity-50 cursor-pointer"
                      >
                        <Sparkles size={12} />
                        生成
                      </motion.button>
                    </div>
                  </div>

                  {/* 性别/年龄标签 */}
                  {(gender || ageGroup) && (
                    <div className="absolute top-2 right-2 flex gap-1">
                      {gender && (
                        <span className="px-1.5 py-0.5 bg-black/60 backdrop-blur-sm text-[10px] text-white/70 rounded">
                          {gender}
                        </span>
                      )}
                      {ageGroup && (
                        <span className="px-1.5 py-0.5 bg-black/60 backdrop-blur-sm text-[10px] text-white/70 rounded">
                          {ageGroup}
                        </span>
                      )}
                    </div>
                  )}
                </div>

                {/* 角色信息 */}
                <div className="mt-3">
                  <h3 className="text-sm font-medium text-white truncate group-hover:text-cyan-300 transition-colors">
                    {name}
                  </h3>
                  <p className="text-xs text-white/40 mt-1 line-clamp-2">{prompt}</p>
                </div>
              </motion.div>
            );
          })}

          {/* 添加角色卡片 */}
          <motion.div
            variants={cardVariants}
            whileHover={{ scale: 1.02 }}
            className="aspect-[3/4] rounded-xl border-2 border-dashed border-white/[0.08] hover:border-cyan-500/30 flex flex-col items-center justify-center cursor-pointer transition-all group"
          >
            <div className="w-12 h-12 rounded-xl bg-white/[0.03] group-hover:bg-cyan-500/10 flex items-center justify-center mb-3 transition-colors">
              <Plus size={24} className="text-white/20 group-hover:text-cyan-400 transition-colors" />
            </div>
            <span className="text-white/30 group-hover:text-cyan-300 text-sm transition-colors">
              添加角色
            </span>
          </motion.div>
        </motion.div>
      </div>
    </div>
  );
}

