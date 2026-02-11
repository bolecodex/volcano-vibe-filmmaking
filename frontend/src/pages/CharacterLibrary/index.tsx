import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Search,
  ChevronLeft,
  Filter,
  Users,
  User,
  X,
  ChevronDown,
  Loader2,
  RefreshCw,
  ChevronRight,
  Sparkles,
  Trash2,
  Bot,
  AlertTriangle,
  Plus,
} from 'lucide-react';
import { api } from '@/services/api';
import type {
  PublicCharacterItem,
  PublicLibraryStatsResponse,
} from '@/types/novelAnalyzer';
import { getImageUrl as getImageUrlUtil } from '@/utils/imageUrl';
import PublicCharacterAgentPanel from './PublicCharacterAgentPanel';
import PublicLibraryAddModal from '@/components/PublicLibraryAddModal';
import { usePublicCharacterAgent } from '@/contexts/PublicCharacterAgentContext';
import { useNotificationContext } from '@/contexts/NotificationContext';
import { SSE_EVENTS, type PublicCharacterImageCompletedPayload } from '@/constants/sseEvents';

// 将路径转换为完整 URL（使用统一的工具函数）
const getImageUrl = (path: string | null | undefined): string | null => {
  return getImageUrlUtil(path, path);
};

// 角色分类标签配置
const categoryConfig: Record<string, { label: string; color: string; bgColor: string }> = {
  protagonist: { label: '主角', color: 'text-purple-300', bgColor: 'bg-purple-500/20 border-purple-500/30' },
  supporting: { label: '配角', color: 'text-blue-300', bgColor: 'bg-blue-500/20 border-blue-500/30' },
  villain: { label: '反派', color: 'text-red-300', bgColor: 'bg-red-500/20 border-red-500/30' },
  minor: { label: '路人', color: 'text-gray-400', bgColor: 'bg-gray-500/20 border-gray-500/30' },
};

// 性别配置
const genderConfig: Record<string, { label: string; color: string }> = {
  '男': { label: '♂ 男', color: 'text-blue-400' },
  '女': { label: '♀ 女', color: 'text-pink-400' },
  '男性': { label: '♂ 男', color: 'text-blue-400' },
  '女性': { label: '♀ 女', color: 'text-pink-400' },
  male: { label: '♂ 男', color: 'text-blue-400' },
  female: { label: '♀ 女', color: 'text-pink-400' },
};

// 动画变体
const containerVariants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: { staggerChildren: 0.03, delayChildren: 0.1 }
  }
};

const itemVariants = {
  hidden: { opacity: 0, y: 20, scale: 0.95 },
  visible: {
    opacity: 1,
    y: 0,
    scale: 1,
    transition: { duration: 0.3, ease: [0.4, 0, 0.2, 1] }
  }
};

export default function CharacterLibraryPage() {
  const navigate = useNavigate();
  
  // 获取智能体上下文，用于设置页面上下文
  const { setPageContext } = usePublicCharacterAgent();

  // 状态 - 使用公共角色库数据
  const [characters, setCharacters] = useState<PublicCharacterItem[]>([]);
  const [stats, setStats] = useState<PublicLibraryStatsResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 24;

  // 筛选状态
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedGender, setSelectedGender] = useState<string | null>(null);
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);

  // 下拉菜单状态
  const [showGenderFilter, setShowGenderFilter] = useState(false);
  const [showCategoryFilter, setShowCategoryFilter] = useState(false);

  // 角色详情弹窗
  const [selectedCharacter, setSelectedCharacter] = useState<PublicCharacterItem | null>(null);

  // 删除状态
  const [deleteConfirm, setDeleteConfirm] = useState<{ id: number; name: string; isBuiltin: boolean } | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteResult, setDeleteResult] = useState<{ success: boolean; message: string } | null>(null);

  // 图片生成状态
  const [generatingIds, setGeneratingIds] = useState<Set<number>>(new Set());

  // 手动添加弹窗
  const [showAddModal, setShowAddModal] = useState(false);

  // 智能体助手状态
  const [isChatCollapsed, setIsChatCollapsed] = useState(false);
  const [isChatMaximized, setIsChatMaximized] = useState(false);
  
  // 设置页面上下文 - 当页面加载时
  useEffect(() => {
    setPageContext({
      page: 'character-library',
      tab: 'public-characters',
    });
    
    // 清理：离开页面时清空上下文
    return () => {
      setPageContext(null);
    };
  }, [setPageContext]);
  
  // 当选中角色变化时，更新聚焦实体
  useEffect(() => {
    if (selectedCharacter) {
      setPageContext({
        page: 'character-library',
        tab: 'public-characters',
        focus: {
          type: 'public_character',
          id: selectedCharacter.id,
          name: selectedCharacter.name,
          context: {
            category: selectedCharacter.category,
            gender: selectedCharacter.gender,
          },
        },
      });
    } else {
      // 没有选中角色时，只保留页面信息
      setPageContext({
        page: 'character-library',
        tab: 'public-characters',
      });
    }
  }, [selectedCharacter, setPageContext]);

  // 生成图片
  const handleGenerateImage = async (characterId: number) => {
    setGeneratingIds(prev => new Set(prev).add(characterId));
    try {
      const result = await api.generatePublicCharacterImage(characterId);
      if (result.success) {
        setDeleteResult({ success: true, message: '图片生成成功' });
        loadData();
      } else {
        setDeleteResult({ success: false, message: result.message || '生成失败' });
      }
    } catch (error) {
      console.error('生成图片失败:', error);
      setDeleteResult({ success: false, message: '生成失败' });
    } finally {
      setGeneratingIds(prev => {
        const next = new Set(prev);
        next.delete(characterId);
        return next;
      });
      setTimeout(() => setDeleteResult(null), 2000);
    }
  };

  // 加载数据 - 从公共角色库获取
  const loadData = useCallback(async () => {
    setIsLoading(true);
    try {
      const [charResult, statsResult] = await Promise.all([
        api.getPublicCharacterLibrary({
          page,
          page_size: pageSize,
          search: searchQuery || undefined,
          gender: selectedGender ?? undefined,
          category: selectedCategory ?? undefined,
        }),
        api.getPublicLibraryStats(),
      ]);

      if (charResult.success) {
        setCharacters(charResult.characters);
        setTotal(charResult.total);
      }
      if (statsResult.success) {
        setStats(statsResult);
      }
    } catch (error) {
      console.error('加载公共角色库失败:', error);
    } finally {
      setIsLoading(false);
    }
  }, [page, searchQuery, selectedGender, selectedCategory]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // 订阅 SSE 事件 - 公共角色图片生成完成时更新图片
  const { subscribe } = useNotificationContext();
  
  useEffect(() => {
    // 订阅图片生成完成事件
    const unsubscribe = subscribe(
      SSE_EVENTS.PUBLIC_CHARACTER.IMAGE_COMPLETED,
      (payload) => {
        const data = payload as PublicCharacterImageCompletedPayload;
        // 更新对应角色的图片
        setCharacters(prev => 
          prev.map(char => 
            char.id === data.id 
              ? { ...char, preview_image_path: data.image_path }
              : char
          )
        );
        // 如果当前选中的角色就是这个，也更新详情
        setSelectedCharacter(prev => 
          prev && prev.id === data.id 
            ? { ...prev, preview_image_path: data.image_path }
            : prev
        );
      }
    );
    
    return unsubscribe;
  }, [subscribe]);

  // 重置筛选时回到第一页
  useEffect(() => {
    setPage(1);
  }, [searchQuery, selectedGender, selectedCategory]);

  // 总页数
  const totalPages = Math.ceil(total / pageSize);

  // 清除所有筛选
  const clearFilters = () => {
    setSearchQuery('');
    setSelectedGender(null);
    setSelectedCategory(null);
    setPage(1);
  };

  // 是否有筛选条件
  const hasFilters = searchQuery || selectedGender !== null || selectedCategory !== null;

  return (
    <div className="h-full flex bg-[#0a0a0c] overflow-hidden relative">
      {/* 左侧主内容区 */}
      <div className={`flex-1 flex flex-col min-w-0 transition-all duration-300 ${
        isChatCollapsed ? 'mr-0' : 'mr-[400px]'
      }`}>
      {/* 背景装饰 */}
      <div className="absolute inset-0 pointer-events-none overflow-hidden">
        <div className="absolute -top-[300px] left-1/2 -translate-x-1/2 w-[800px] h-[600px] 
                       bg-gradient-to-b from-indigo-600/15 via-purple-500/10 to-transparent 
                       rounded-full blur-3xl" />
        <div className="absolute inset-0 bg-grid opacity-20" />
      </div>

      {/* 顶部导航栏 - 适配 macOS 窗口控制区域 */}
      <div className="pt-10 pb-3 px-6 flex items-center justify-between relative z-20 border-b border-white/5 window-drag-region bg-[#0a0a0c]/80 backdrop-blur-md">
        <div className="flex items-center gap-4">

          <motion.button


            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={() => navigate('/')}
            className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors cursor-pointer window-no-drag"
          >
            <ChevronLeft size={20} />
          </motion.button>
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 
                          flex items-center justify-center shadow-lg shadow-indigo-500/20">
              <Users size={18} className="text-white" />
            </div>
            <div>
              <h1 className="text-lg font-semibold text-white">公共角色库</h1>
              <p className="text-xs text-gray-500">分享发布的角色合集</p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2 window-no-drag">
          <motion.button
            whileHover={{ rotate: 180 }}
            transition={{ duration: 0.3 }}
            onClick={loadData}
            className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors cursor-pointer"
            title="刷新"
          >
            <RefreshCw size={18} />
          </motion.button>
        </div>
      </div>

      {/* 统计卡片 */}
      {stats && (
        <div className="px-6 py-4 flex-shrink-0">
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2 px-4 py-2 bg-white/5 rounded-xl border border-white/5">
              <Users size={16} className="text-indigo-400" />
              <span className="text-sm text-gray-300">{stats.characters} 个角色</span>
            </div>
            {stats.builtin_characters > 0 && (
              <div className="flex items-center gap-2 px-4 py-2 bg-white/5 rounded-xl border border-white/5">
                <Sparkles size={16} className="text-amber-400" />
                <span className="text-sm text-gray-300">{stats.builtin_characters} 个内置</span>
              </div>
            )}
          </div>
        </div>
      )}

      {/* 筛选栏 */}
      <div className="px-6 pb-4 flex-shrink-0">
        <div className="flex items-center gap-3 flex-wrap">
          {/* 搜索框 */}
          <div className="relative group">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500 
                              group-focus-within:text-indigo-400 transition-colors" size={14} />
            <input
              type="text"
              placeholder="搜索角色名..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-56 pl-9 pr-3 py-2 bg-white/5 rounded-lg
                        text-sm text-gray-300 placeholder:text-gray-600 
                        border border-transparent focus:border-indigo-500/30
                        focus:outline-none focus:bg-white/8 focus:ring-2 focus:ring-indigo-500/10
                        transition-all duration-200"
            />
          </div>

          {/* 性别筛选 */}
          <div className="relative">
            <button
              onClick={() => { setShowGenderFilter(!showGenderFilter); setShowCategoryFilter(false); }}
              className={`flex items-center gap-2 px-3 py-2 rounded-lg border transition-colors cursor-pointer
                ${selectedGender !== null
                  ? 'bg-indigo-500/20 border-indigo-500/30 text-indigo-300'
                  : 'bg-white/5 border-white/10 text-gray-400 hover:text-white hover:border-white/20'}`}
            >
              <Filter size={14} />
              <span className="text-sm">{selectedGender || '性别'}</span>
              <ChevronDown size={14} />
            </button>
            <AnimatePresence>
              {showGenderFilter && (
                <motion.div
                  initial={{ opacity: 0, y: -8, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -8, scale: 0.95 }}
                  className="absolute top-full left-0 mt-2 w-32 bg-[#1a1a20] border border-white/10 rounded-xl shadow-xl z-50"
                >
                  <button
                    onClick={() => { setSelectedGender(null); setShowGenderFilter(false); }}
                    className="w-full px-4 py-2.5 text-left text-sm text-gray-300 hover:bg-white/5 cursor-pointer"
                  >
                    全部
                  </button>
                  {[{ value: '男性', label: '♂ 男性' }, { value: '女性', label: '♀ 女性' }].map(g => (
                    <button
                      key={g.value}
                      onClick={() => { setSelectedGender(g.value); setShowGenderFilter(false); }}
                      className={`w-full px-4 py-2.5 text-left text-sm hover:bg-white/5 cursor-pointer
                        ${selectedGender === g.value ? 'text-indigo-400' : 'text-gray-300'}`}
                    >
                      {g.label}
                    </button>
                  ))}
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* 分类筛选 */}
          <div className="relative">
            <button
              onClick={() => { setShowCategoryFilter(!showCategoryFilter); setShowGenderFilter(false); }}
              className={`flex items-center gap-2 px-3 py-2 rounded-lg border transition-colors cursor-pointer
                ${selectedCategory !== null
                  ? 'bg-indigo-500/20 border-indigo-500/30 text-indigo-300'
                  : 'bg-white/5 border-white/10 text-gray-400 hover:text-white hover:border-white/20'}`}
            >
              <span className="text-sm">{selectedCategory ? (categoryConfig[selectedCategory]?.label || selectedCategory) : '分类'}</span>
              <ChevronDown size={14} />
            </button>
            <AnimatePresence>
              {showCategoryFilter && (
                <motion.div
                  initial={{ opacity: 0, y: -8, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -8, scale: 0.95 }}
                  className="absolute top-full left-0 mt-2 w-32 bg-[#1a1a20] border border-white/10 rounded-xl shadow-xl z-50"
                >
                  <button
                    onClick={() => { setSelectedCategory(null); setShowCategoryFilter(false); }}
                    className="w-full px-4 py-2.5 text-left text-sm text-gray-300 hover:bg-white/5 cursor-pointer"
                  >
                    全部
                  </button>
                  {['protagonist', 'supporting', 'villain', 'minor'].map(c => (
                    <button
                      key={c}
                      onClick={() => { setSelectedCategory(c); setShowCategoryFilter(false); }}
                      className={`w-full px-4 py-2.5 text-left text-sm hover:bg-white/5 cursor-pointer
                        ${selectedCategory === c ? 'text-indigo-400' : 'text-gray-300'}`}
                    >
                      {categoryConfig[c]?.label || c}
                    </button>
                  ))}
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* 清除筛选 */}
          {hasFilters && (
            <motion.button
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={clearFilters}
              className="flex items-center gap-1.5 px-3 py-2 text-sm text-red-400 hover:text-red-300 
                        hover:bg-red-500/10 rounded-lg transition-colors cursor-pointer"
            >
              <X size={14} />
              清除筛选
            </motion.button>
          )}

          {/* 结果数 */}
          <span className="text-sm text-gray-500 ml-auto">
            共 {total} 个角色
          </span>
        </div>
      </div>

      {/* 角色网格 */}
      <div className="flex-1 overflow-y-auto px-6 pb-6 custom-scrollbar">
        {isLoading ? (
          <div className="flex flex-col items-center justify-center py-24 gap-4">
            <div className="relative">
              <div className="w-12 h-12 border-2 border-indigo-500/20 rounded-full" />
              <div className="absolute inset-0 w-12 h-12 border-2 border-transparent border-t-indigo-500 
                            rounded-full animate-spin" />
            </div>
            <span className="text-sm text-gray-500">加载中...</span>
          </div>
        ) : (
          <>
            <motion.div
              className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 2xl:grid-cols-8 gap-4"
              variants={containerVariants}
              initial="hidden"
              animate="visible"
            >
              {/* 添加角色卡片 */}
              <motion.div
                variants={itemVariants}
                whileHover={{ y: -4 }}
                onClick={() => setShowAddModal(true)}
                className="group cursor-pointer"
              >
                <div className="aspect-[3/4] rounded-xl border-2 border-dashed border-white/[0.08] 
                              group-hover:border-indigo-500/40 transition-all duration-300
                              flex flex-col items-center justify-center gap-3 bg-[#111116]">
                  <div className="w-12 h-12 rounded-xl bg-white/[0.04] group-hover:bg-indigo-500/10 
                                flex items-center justify-center transition-colors duration-300">
                    <Plus size={22} className="text-white/20 group-hover:text-indigo-400 transition-colors duration-300" />
                  </div>
                  <span className="text-sm text-white/25 group-hover:text-white/50 transition-colors duration-300">添加角色</span>
                </div>
              </motion.div>
              {characters.map((char) => (
                <PublicCharacterCard
                  key={char.id}
                  character={char}
                  onClick={() => navigate(`/character-library/${char.id}`)}
                  onDelete={() => setDeleteConfirm({ id: char.id, name: char.name, isBuiltin: char.is_builtin })}
                  onGenerate={() => handleGenerateImage(char.id)}
                  isGenerating={generatingIds.has(char.id)}
                />
              ))}
            </motion.div>

            {/* 分页 */}
            {totalPages > 1 && (
              <div className="flex items-center justify-center gap-2 mt-8">
                <button
                  onClick={() => setPage(p => Math.max(1, p - 1))}
                  disabled={page === 1}
                  className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg 
                            transition-colors disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer"
                >
                  <ChevronLeft size={18} />
                </button>

                <div className="flex items-center gap-1">
                  {Array.from({ length: Math.min(7, totalPages) }, (_, i) => {
                    let pageNum: number;
                    if (totalPages <= 7) {
                      pageNum = i + 1;
                    } else if (page <= 4) {
                      pageNum = i + 1;
                    } else if (page >= totalPages - 3) {
                      pageNum = totalPages - 6 + i;
                    } else {
                      pageNum = page - 3 + i;
                    }

                    return (
                      <button
                        key={pageNum}
                        onClick={() => setPage(pageNum)}
                        className={`min-w-[36px] h-9 px-3 rounded-lg text-sm font-medium transition-colors cursor-pointer
                          ${page === pageNum
                            ? 'bg-indigo-500 text-white'
                            : 'text-gray-400 hover:text-white hover:bg-white/5'}`}
                      >
                        {pageNum}
                      </button>
                    );
                  })}
                </div>

                <button
                  onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                  disabled={page === totalPages}
                  className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg 
                            transition-colors disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer"
                >
                  <ChevronRight size={18} />
                </button>
              </div>
            )}
          </>
        )}
      </div>

      {/* 角色详情弹窗 */}
      <AnimatePresence>
        {selectedCharacter && (
          <PublicCharacterDetailModal
            character={selectedCharacter}
            onClose={() => setSelectedCharacter(null)}
          />
        )}
      </AnimatePresence>

      {/* 删除确认对话框 */}
      <AnimatePresence>
        {deleteConfirm && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-[100] flex items-center justify-center bg-black/70 backdrop-blur-sm"
            onClick={() => setDeleteConfirm(null)}
          >
            <motion.div
              initial={{ scale: 0.9, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.9, opacity: 0 }}
              className="bg-[#1a1a20] rounded-2xl p-6 w-80 border border-white/10 shadow-2xl"
              onClick={(e) => e.stopPropagation()}
            >
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 rounded-full bg-red-500/20 flex items-center justify-center">
                  <AlertTriangle size={20} className="text-red-400" />
                </div>
                <div>
                  <h3 className="text-base font-semibold text-white">确认删除</h3>
                  <p className="text-xs text-gray-400">此操作不可撤销</p>
                </div>
              </div>
              {deleteConfirm.isBuiltin ? (
                <p className="text-sm text-amber-400 mb-6">
                  内置角色 <span className="text-white font-medium">"{deleteConfirm.name}"</span> 不可删除
                </p>
              ) : (
                <p className="text-sm text-gray-300 mb-6">
                  确定要从公共角色库删除 <span className="text-white font-medium">"{deleteConfirm.name}"</span> 吗？
                  <br />
                  <span className="text-xs text-gray-500 mt-1 block">注意：已导入到项目中的角色不会受影响</span>
                </p>
              )}
              <div className="flex gap-3">
                <button
                  onClick={() => setDeleteConfirm(null)}
                  className="flex-1 py-2 bg-white/5 hover:bg-white/10 text-gray-300 text-sm font-medium rounded-lg transition-colors cursor-pointer"
                >
                  {deleteConfirm.isBuiltin ? '知道了' : '取消'}
                </button>
                {!deleteConfirm.isBuiltin && (
                  <button
                    onClick={async () => {
                      if (!deleteConfirm || isDeleting) return;
                      setIsDeleting(true);
                      try {
                        const result = await api.deletePublicCharacter(deleteConfirm.id);
                        if (result.success) {
                          setDeleteResult({ success: true, message: '角色已从公共库删除' });
                          loadData();
                        } else {
                          setDeleteResult({ success: false, message: result.message || '删除失败' });
                        }
                      } catch (error) {
                        console.error('删除失败:', error);
                        setDeleteResult({ success: false, message: '删除失败' });
                      } finally {
                        setIsDeleting(false);
                        setDeleteConfirm(null);
                        setTimeout(() => setDeleteResult(null), 2000);
                      }
                    }}
                    disabled={isDeleting}
                    className="flex-1 py-2 bg-red-600 hover:bg-red-500 text-white text-sm font-medium rounded-lg transition-colors 
                             disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2 cursor-pointer"
                  >
                    {isDeleting ? (
                      <>
                        <Loader2 size={14} className="animate-spin" />
                        删除中...
                      </>
                    ) : (
                      '确认删除'
                    )}
                  </button>
                )}
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 删除结果提示 */}
      <AnimatePresence>
        {deleteResult && (
          <motion.div
            initial={{ opacity: 0, y: 50, scale: 0.9 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 50, scale: 0.9 }}
            className={`fixed bottom-8 left-1/2 -translate-x-1/2 px-5 py-3 rounded-xl shadow-2xl flex items-center gap-2 backdrop-blur-md border z-[100] ${deleteResult.success
                ? 'bg-emerald-600/90 border-emerald-500/50 text-white'
                : 'bg-red-600/90 border-red-500/50 text-white'
              }`}
          >
            <span className="text-sm font-semibold">{deleteResult.message}</span>
          </motion.div>
        )}
      </AnimatePresence>
      </div>

      {/* 右侧智能体助手面板 */}
      <AnimatePresence>
        {!isChatCollapsed && (
          <div className={isChatMaximized 
            ? 'fixed inset-4 z-50 rounded-2xl overflow-hidden' 
            : 'fixed right-0 top-[52px] bottom-0 w-[400px] z-40'
          }>
            <PublicCharacterAgentPanel
              isMaximized={isChatMaximized}
              onMaximize={() => setIsChatMaximized(!isChatMaximized)}
              onClose={() => setIsChatCollapsed(true)}
              onDataUpdated={loadData}
            />
          </div>
        )}
      </AnimatePresence>

      {/* 折叠时的迷你助手入口 */}
      <AnimatePresence>
        {isChatCollapsed && (
          <motion.div
            initial={{ x: 100, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            exit={{ x: 100, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="fixed right-0 top-1/2 -translate-y-1/2 z-50"
          >
            <motion.button
              whileHover={{ x: -4 }}
              onClick={() => setIsChatCollapsed(false)}
              className="flex items-center gap-2 px-3 py-4 bg-gradient-to-l from-indigo-600 to-purple-700 
                       text-white rounded-l-xl shadow-lg cursor-pointer border-l border-t border-b border-indigo-500/30"
            >
              <Bot size={20} />
              <div className="flex flex-col items-start">
                <span className="text-xs font-medium">角色助手</span>
                <span className="text-[10px] text-indigo-200/70">AI 创建</span>
              </div>
            </motion.button>
          </motion.div>
        )}
      </AnimatePresence>

      {/* 手动添加弹窗 */}
      <PublicLibraryAddModal
        isOpen={showAddModal}
        onClose={() => setShowAddModal(false)}
        resourceType="character"
        onSuccess={loadData}
      />
    </div>
  );
}

// 公共角色卡片组件
function PublicCharacterCard({
  character,
  onClick,
  onDelete,
  onGenerate,
  isGenerating,
}: {
  character: PublicCharacterItem;
  onClick: () => void;
  onDelete: () => void;
  onGenerate: () => void;
  isGenerating: boolean;
}) {
  const imageUrl = getImageUrl(character.preview_image_path);
  const catInfo = categoryConfig[character.category || ''] || categoryConfig.minor;
  const genderInfo = genderConfig[character.gender || ''];

  return (
    <motion.div
      variants={itemVariants}
      whileHover={{ y: -4 }}
      onClick={onClick}
      className="group cursor-pointer"
    >
      <div className="aspect-[3/4] rounded-xl bg-gradient-to-br from-[#1a1a20] to-[#141418] 
                    overflow-hidden relative border border-white/5 
                    group-hover:border-indigo-500/30 transition-all duration-300
                    shadow-lg group-hover:shadow-indigo-500/10">
        {/* 图片或占位符 */}
        {imageUrl ? (
          <img
            src={imageUrl}
            alt={character.name}
            className="absolute inset-0 w-full h-full object-cover"
            onError={(e) => {
              (e.target as HTMLImageElement).style.display = 'none';
            }}
          />
        ) : (
          <div className="absolute inset-0 flex items-center justify-center bg-gradient-to-br from-indigo-500/10 to-purple-500/10">
            <User size={48} className="text-gray-600" />
          </div>
        )}

        {/* 分类标签 */}
        {character.category && (
          <div className={`absolute top-2 left-2 px-2 py-0.5 rounded-full text-[10px] font-medium border
                          ${catInfo.bgColor} ${catInfo.color}`}>
            {catInfo.label}
          </div>
        )}

        {/* 内置标签 */}
        {character.is_builtin && (
          <div className="absolute top-2 left-2 px-2 py-0.5 rounded-full text-[10px] font-medium 
                         bg-amber-500/20 border-amber-500/30 text-amber-300 border">
            内置
          </div>
        )}

        {/* 悬浮时显示删除按钮 */}
        <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent 
                       opacity-0 group-hover:opacity-100 transition-opacity duration-300" />

        {/* 操作按钮组 */}
        <div className="absolute top-2 right-2 flex gap-1.5 opacity-0 group-hover:opacity-100 transition-all duration-300">
          {/* 生成图片按钮 */}
          <button
            onClick={(e) => {
              e.stopPropagation();
              onGenerate();
            }}
            disabled={isGenerating}
            className="p-1.5 bg-indigo-500/80 hover:bg-indigo-500 text-white rounded-lg cursor-pointer
                     shadow-lg hover:scale-110 disabled:opacity-50"
            title="生成预览图"
          >
            {isGenerating ? (
              <Loader2 size={14} className="animate-spin" />
            ) : (
              <Sparkles size={14} />
            )}
          </button>
          
          {/* 删除按钮 - 内置角色不显示 */}
          {!character.is_builtin && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onDelete();
              }}
              className="p-1.5 bg-red-500/80 hover:bg-red-500 text-white rounded-lg cursor-pointer
                       shadow-lg hover:scale-110"
              title="从公共库删除"
            >
              <Trash2 size={14} />
            </button>
          )}
        </div>
      </div>

      {/* 信息区域 */}
      <div className="mt-2.5 px-0.5">
        <h3 className="text-sm text-gray-200 truncate group-hover:text-white transition-colors font-medium">
          {character.name}
        </h3>
        <div className="flex items-center gap-2 mt-1">
          {genderInfo && (
            <span className={`text-xs ${genderInfo.color}`}>{genderInfo.label}</span>
          )}
          {character.usage_count > 0 && (
            <span className="text-xs text-gray-600">已使用 {character.usage_count} 次</span>
          )}
        </div>
      </div>
    </motion.div>
  );
}

// 公共角色详情弹窗
function PublicCharacterDetailModal({
  character,
  onClose,
}: {
  character: PublicCharacterItem;
  onClose: () => void;
}) {
  const imageUrl = getImageUrl(character.preview_image_path);
  const catInfo = categoryConfig[character.category || ''] || categoryConfig.minor;
  const genderInfo = genderConfig[character.gender || ''];

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center z-50 p-6"
      onClick={onClose}
    >
      <motion.div
        initial={{ scale: 0.9, opacity: 0, y: 20 }}
        animate={{ scale: 1, opacity: 1, y: 0 }}
        exit={{ scale: 0.9, opacity: 0, y: 20 }}
        transition={{ type: "spring", duration: 0.3 }}
        className="bg-[#1a1a20] rounded-2xl max-w-3xl w-full max-h-[85vh] overflow-hidden 
                  border border-white/10 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex flex-col md:flex-row h-full">
          {/* 图片区域 */}
          <div className="w-full md:w-2/5 aspect-[3/4] md:aspect-auto relative bg-gradient-to-br from-indigo-500/10 to-purple-500/10 flex-shrink-0">
            {imageUrl ? (
              <img
                src={imageUrl}
                alt={character.name}
                className="w-full h-full object-cover"
              />
            ) : (
              <div className="w-full h-full flex items-center justify-center">
                <User size={80} className="text-gray-600" />
              </div>
            )}

            {/* 关闭按钮 */}
            <button
              onClick={onClose}
              className="absolute top-4 right-4 p-2 bg-black/50 hover:bg-black/70 
                        rounded-full text-white transition-colors cursor-pointer"
            >
              <X size={18} />
            </button>
          </div>

          {/* 信息区域 */}
          <div className="w-full md:w-3/5 flex flex-col overflow-hidden">
            {/* 标题区 */}
            <div className="p-6 pb-4">
              <div className="flex items-center gap-2 mb-2">
                <h2 className="text-2xl font-bold text-white">{character.name}</h2>
                {character.category && (
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium border ${catInfo.bgColor} ${catInfo.color}`}>
                    {catInfo.label}
                  </span>
                )}
                {character.is_builtin && (
                  <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-amber-500/20 border-amber-500/30 text-amber-300 border">
                    内置
                  </span>
                )}
              </div>
              <div className="flex items-center gap-3 text-sm text-gray-400">
                {genderInfo && <span className={genderInfo.color}>{genderInfo.label}</span>}
                {character.age && <span>· {character.age}</span>}
                {character.usage_count > 0 && (
                  <span className="text-gray-500">· 已使用 {character.usage_count} 次</span>
                )}
              </div>
            </div>

            {/* 内容区 */}
            <div className="flex-1 overflow-y-auto px-6 pb-6 custom-scrollbar space-y-4">
              {/* 性格特点 */}
              {character.personality && (
                <div>
                  <p className="text-xs text-gray-500 mb-2">性格特点</p>
                  <p className="text-sm text-gray-300 leading-relaxed whitespace-pre-wrap">
                    {character.personality}
                  </p>
                </div>
              )}

              {/* 外貌描述 */}
              {character.appearance && (
                <div>
                  <p className="text-xs text-gray-500 mb-2">外貌描述</p>
                  <p className="text-sm text-gray-300 leading-relaxed whitespace-pre-wrap">
                    {character.appearance}
                  </p>
                </div>
              )}

              {/* 绘画提示词 */}
              {character.prompt && (
                <div>
                  <p className="text-xs text-gray-500 mb-2">绘画提示词</p>
                  <p className="text-sm text-gray-300 leading-relaxed whitespace-pre-wrap bg-white/5 p-3 rounded-lg border border-white/5">
                    {character.prompt}
                  </p>
                </div>
              )}

              {/* 标签 */}
              {character.tags && character.tags.length > 0 && (
                <div>
                  <p className="text-xs text-gray-500 mb-2">标签</p>
                  <div className="flex flex-wrap gap-2">
                    {character.tags.map((tag, idx) => (
                      <span
                        key={idx}
                        className="px-2 py-1 text-xs bg-indigo-500/10 text-indigo-300 rounded-lg border border-indigo-500/20"
                      >
                        {tag}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </motion.div>
    </motion.div>
  );
}
