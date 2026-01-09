import { useState, useEffect, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Search,
  ChevronLeft,
  Filter,
  Users,
  Image as ImageIcon,
  User,
  X,
  ChevronDown,
  Loader2,
  BookOpen,
  RefreshCw,
  ChevronRight,
  Layers,
  Camera,
  Film,
  MessageCircle,
  Send,
  Sparkles,
  Bot,
  Minimize2,
  Maximize2,
  Trash2,
  AlertTriangle,
} from 'lucide-react';
import { api } from '@/services/api';
import type {
  CharacterLibraryItem,
  CharacterLibraryProjectInfo,
  CharacterLibraryStatsResponse,
  CharacterAssetView,
  AssetInfo,
} from '@/types/novelAnalyzer';

const API_BASE = 'http://127.0.0.1:8765';

// 将路径转换为完整 URL
const getImageUrl = (path: string | null | undefined): string | null => {
  if (!path) return null;
  if (path.startsWith('http://') || path.startsWith('https://')) {
    return path;
  }
  if (path.startsWith('/static/')) {
    return `${API_BASE}${path}`;
  }
  return null;
};

// 角色类型标签配置
const typeConfig: Record<string, { label: string; color: string; bgColor: string }> = {
  main: { label: '主角', color: 'text-purple-300', bgColor: 'bg-purple-500/20 border-purple-500/30' },
  supporting: { label: '配角', color: 'text-blue-300', bgColor: 'bg-blue-500/20 border-blue-500/30' },
  minor: { label: '路人', color: 'text-gray-400', bgColor: 'bg-gray-500/20 border-gray-500/30' },
  human: { label: '人类', color: 'text-cyan-300', bgColor: 'bg-cyan-500/20 border-cyan-500/30' },
  'non-human': { label: '非人类', color: 'text-orange-300', bgColor: 'bg-orange-500/20 border-orange-500/30' },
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

  // 状态
  const [characters, setCharacters] = useState<CharacterLibraryItem[]>([]);
  const [projects, setProjects] = useState<CharacterLibraryProjectInfo[]>([]);
  const [stats, setStats] = useState<CharacterLibraryStatsResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 24;

  // 筛选状态
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedProject, setSelectedProject] = useState<number | null>(null);
  const [selectedGender, setSelectedGender] = useState<string | null>(null);
  const [selectedType, setSelectedType] = useState<string | null>(null);
  const [hasImage, setHasImage] = useState<boolean | null>(null);

  // 下拉菜单状态
  const [showProjectFilter, setShowProjectFilter] = useState(false);
  const [showGenderFilter, setShowGenderFilter] = useState(false);
  const [showTypeFilter, setShowTypeFilter] = useState(false);
  const [showImageFilter, setShowImageFilter] = useState(false);

  // 角色详情弹窗
  const [selectedCharacter, setSelectedCharacter] = useState<CharacterLibraryItem | null>(null);

  // 角色创建助手状态
  const [showChatPanel, setShowChatPanel] = useState(false);
  const [isChatMaximized, setIsChatMaximized] = useState(false);

  // 删除状态
  const [deleteConfirm, setDeleteConfirm] = useState<{ id: number; name: string } | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteResult, setDeleteResult] = useState<{ success: boolean; message: string } | null>(null);

  // 加载数据
  const loadData = useCallback(async () => {
    setIsLoading(true);
    try {
      const [charResult, projectsResult, statsResult] = await Promise.all([
        api.getCharacterLibrary({
          page,
          page_size: pageSize,
          search: searchQuery || undefined,
          project_id: selectedProject ?? undefined,
          gender: selectedGender ?? undefined,
          character_type: selectedType ?? undefined,
          has_image: hasImage ?? undefined,
        }),
        api.getCharacterLibraryProjects(),
        api.getCharacterLibraryStats(),
      ]);

      if (charResult.success) {
        setCharacters(charResult.characters);
        setTotal(charResult.total);
      }
      if (projectsResult.success) {
        setProjects(projectsResult.projects);
      }
      if (statsResult.success) {
        setStats(statsResult);
      }
    } catch (error) {
      console.error('加载角色库失败:', error);
    } finally {
      setIsLoading(false);
    }
  }, [page, searchQuery, selectedProject, selectedGender, selectedType, hasImage]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // 重置筛选时回到第一页
  useEffect(() => {
    setPage(1);
  }, [searchQuery, selectedProject, selectedGender, selectedType, hasImage]);

  // 总页数
  const totalPages = Math.ceil(total / pageSize);

  // 清除所有筛选
  const clearFilters = () => {
    setSearchQuery('');
    setSelectedProject(null);
    setSelectedGender(null);
    setSelectedType(null);
    setHasImage(null);
    setPage(1);
  };

  // 是否有筛选条件
  const hasFilters = searchQuery || selectedProject !== null || selectedGender !== null ||
    selectedType !== null || hasImage !== null;

  return (
    <div className="h-full flex flex-col bg-[#0a0a0c] overflow-hidden relative">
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
              <h1 className="text-lg font-semibold text-white">角色库</h1>
              <p className="text-xs text-gray-500">所有项目的角色合集</p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2 window-no-drag">
          {/* 角色创建助手按钮 */}
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={() => setShowChatPanel(!showChatPanel)}
            className={`flex items-center gap-2 px-3 py-2 rounded-lg transition-colors cursor-pointer
              ${showChatPanel
                ? 'bg-indigo-500/20 text-indigo-400 border border-indigo-500/30'
                : 'bg-white/5 text-gray-400 hover:text-white hover:bg-white/10 border border-white/10'}`}
            title="角色创建助手"
          >
            <Sparkles size={16} />
            <span className="text-sm font-medium">创建助手</span>
          </motion.button>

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
              <span className="text-sm text-gray-300">{stats.total_characters} 个角色</span>
            </div>
            <div className="flex items-center gap-2 px-4 py-2 bg-white/5 rounded-xl border border-white/5">
              <BookOpen size={16} className="text-purple-400" />
              <span className="text-sm text-gray-300">{stats.total_projects} 个项目</span>
            </div>
            <div className="flex items-center gap-2 px-4 py-2 bg-white/5 rounded-xl border border-white/5">
              <ImageIcon size={16} className="text-emerald-400" />
              <span className="text-sm text-gray-300">{stats.with_image_count} 张图片</span>
            </div>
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

          {/* 项目筛选 */}
          <div className="relative">
            <button
              onClick={() => { setShowProjectFilter(!showProjectFilter); setShowGenderFilter(false); setShowTypeFilter(false); setShowImageFilter(false); }}
              className={`flex items-center gap-2 px-3 py-2 rounded-lg border transition-colors cursor-pointer
                ${selectedProject !== null
                  ? 'bg-indigo-500/20 border-indigo-500/30 text-indigo-300'
                  : 'bg-white/5 border-white/10 text-gray-400 hover:text-white hover:border-white/20'}`}
            >
              <Filter size={14} />
              <span className="text-sm">
                {selectedProject !== null
                  ? projects.find(p => p.id === selectedProject)?.name || '项目'
                  : '项目'}
              </span>
              <ChevronDown size={14} />
            </button>
            <AnimatePresence>
              {showProjectFilter && (
                <motion.div
                  initial={{ opacity: 0, y: -8, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -8, scale: 0.95 }}
                  className="absolute top-full left-0 mt-2 w-64 max-h-72 overflow-y-auto 
                            bg-[#1a1a20] border border-white/10 rounded-xl shadow-xl z-50"
                >
                  <button
                    onClick={() => { setSelectedProject(null); setShowProjectFilter(false); }}
                    className="w-full px-4 py-2.5 text-left text-sm text-gray-300 hover:bg-white/5 cursor-pointer"
                  >
                    全部项目
                  </button>
                  {projects.map(project => (
                    <button
                      key={project.id}
                      onClick={() => { setSelectedProject(project.id); setShowProjectFilter(false); }}
                      className={`w-full px-4 py-2.5 text-left text-sm hover:bg-white/5 cursor-pointer flex items-center justify-between
                        ${selectedProject === project.id ? 'text-indigo-400' : 'text-gray-300'}`}
                    >
                      <span className="truncate">{project.name}</span>
                      <span className="text-xs text-gray-500 ml-2">{project.character_count}</span>
                    </button>
                  ))}
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* 性别筛选 */}
          <div className="relative">
            <button
              onClick={() => { setShowGenderFilter(!showGenderFilter); setShowProjectFilter(false); setShowTypeFilter(false); setShowImageFilter(false); }}
              className={`flex items-center gap-2 px-3 py-2 rounded-lg border transition-colors cursor-pointer
                ${selectedGender !== null
                  ? 'bg-indigo-500/20 border-indigo-500/30 text-indigo-300'
                  : 'bg-white/5 border-white/10 text-gray-400 hover:text-white hover:border-white/20'}`}
            >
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

          {/* 类型筛选 */}
          <div className="relative">
            <button
              onClick={() => { setShowTypeFilter(!showTypeFilter); setShowProjectFilter(false); setShowGenderFilter(false); setShowImageFilter(false); }}
              className={`flex items-center gap-2 px-3 py-2 rounded-lg border transition-colors cursor-pointer
                ${selectedType !== null
                  ? 'bg-indigo-500/20 border-indigo-500/30 text-indigo-300'
                  : 'bg-white/5 border-white/10 text-gray-400 hover:text-white hover:border-white/20'}`}
            >
              <span className="text-sm">{selectedType ? (typeConfig[selectedType]?.label || selectedType) : '类型'}</span>
              <ChevronDown size={14} />
            </button>
            <AnimatePresence>
              {showTypeFilter && (
                <motion.div
                  initial={{ opacity: 0, y: -8, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -8, scale: 0.95 }}
                  className="absolute top-full left-0 mt-2 w-32 bg-[#1a1a20] border border-white/10 rounded-xl shadow-xl z-50"
                >
                  <button
                    onClick={() => { setSelectedType(null); setShowTypeFilter(false); }}
                    className="w-full px-4 py-2.5 text-left text-sm text-gray-300 hover:bg-white/5 cursor-pointer"
                  >
                    全部
                  </button>
                  {['main', 'supporting', 'minor'].map(t => (
                    <button
                      key={t}
                      onClick={() => { setSelectedType(t); setShowTypeFilter(false); }}
                      className={`w-full px-4 py-2.5 text-left text-sm hover:bg-white/5 cursor-pointer
                        ${selectedType === t ? 'text-indigo-400' : 'text-gray-300'}`}
                    >
                      {typeConfig[t]?.label || t}
                    </button>
                  ))}
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* 图片状态筛选 */}
          <div className="relative">
            <button
              onClick={() => { setShowImageFilter(!showImageFilter); setShowProjectFilter(false); setShowGenderFilter(false); setShowTypeFilter(false); }}
              className={`flex items-center gap-2 px-3 py-2 rounded-lg border transition-colors cursor-pointer
                ${hasImage !== null
                  ? 'bg-indigo-500/20 border-indigo-500/30 text-indigo-300'
                  : 'bg-white/5 border-white/10 text-gray-400 hover:text-white hover:border-white/20'}`}
            >
              <ImageIcon size={14} />
              <span className="text-sm">{hasImage === true ? '有图片' : hasImage === false ? '无图片' : '图片'}</span>
              <ChevronDown size={14} />
            </button>
            <AnimatePresence>
              {showImageFilter && (
                <motion.div
                  initial={{ opacity: 0, y: -8, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -8, scale: 0.95 }}
                  className="absolute top-full left-0 mt-2 w-32 bg-[#1a1a20] border border-white/10 rounded-xl shadow-xl z-50"
                >
                  <button
                    onClick={() => { setHasImage(null); setShowImageFilter(false); }}
                    className="w-full px-4 py-2.5 text-left text-sm text-gray-300 hover:bg-white/5 cursor-pointer"
                  >
                    全部
                  </button>
                  <button
                    onClick={() => { setHasImage(true); setShowImageFilter(false); }}
                    className={`w-full px-4 py-2.5 text-left text-sm hover:bg-white/5 cursor-pointer
                      ${hasImage === true ? 'text-indigo-400' : 'text-gray-300'}`}
                  >
                    有图片
                  </button>
                  <button
                    onClick={() => { setHasImage(false); setShowImageFilter(false); }}
                    className={`w-full px-4 py-2.5 text-left text-sm hover:bg-white/5 cursor-pointer
                      ${hasImage === false ? 'text-indigo-400' : 'text-gray-300'}`}
                  >
                    无图片
                  </button>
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
        ) : characters.length === 0 ? (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="flex flex-col items-center justify-center py-24"
          >
            <div className="w-24 h-24 rounded-3xl bg-gradient-to-br from-indigo-500/10 to-purple-500/10 
                          flex items-center justify-center mb-6 border border-white/5">
              <Users size={40} className="text-indigo-400/50" />
            </div>
            <h3 className="text-lg font-medium text-gray-300 mb-2">
              {hasFilters ? '没有找到匹配的角色' : '还没有角色'}
            </h3>
            <p className="text-sm text-gray-500">
              {hasFilters ? '尝试调整筛选条件' : '开始创作，分析你的第一部小说'}
            </p>
          </motion.div>
        ) : (
          <>
            <motion.div
              className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 2xl:grid-cols-8 gap-4"
              variants={containerVariants}
              initial="hidden"
              animate="visible"
            >
              {characters.map((char) => (
                <CharacterCard
                  key={char.id}
                  character={char}
                  onClick={() => setSelectedCharacter(char)}
                  onDelete={() => setDeleteConfirm({ id: char.id, name: char.name })}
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
          <CharacterDetailModal
            character={selectedCharacter}
            onClose={() => setSelectedCharacter(null)}
            onNavigateToProject={(projectId) => {
              // TODO: 跳转到项目详情
              console.log('Navigate to project:', projectId);
            }}
          />
        )}
      </AnimatePresence>

      {/* 角色创建助手聊天面板 */}
      <AnimatePresence>
        {showChatPanel && (
          <CharacterCreatorChatPanel
            isMaximized={isChatMaximized}
            onMaximize={() => setIsChatMaximized(!isChatMaximized)}
            onClose={() => setShowChatPanel(false)}
            onCharacterCreated={loadData}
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
              <p className="text-sm text-gray-300 mb-6">
                确定要删除角色 <span className="text-white font-medium">"{deleteConfirm.name}"</span> 吗？
              </p>
              <div className="flex gap-3">
                <button
                  onClick={() => setDeleteConfirm(null)}
                  className="flex-1 py-2 bg-white/5 hover:bg-white/10 text-gray-300 text-sm font-medium rounded-lg transition-colors cursor-pointer"
                >
                  取消
                </button>
                <button
                  onClick={async () => {
                    if (!deleteConfirm || isDeleting) return;
                    setIsDeleting(true);
                    try {
                      const result = await api.deleteCharacterFromLibrary(deleteConfirm.id);
                      if (result.success) {
                        setDeleteResult({ success: true, message: '角色删除成功' });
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
  );
}

// 角色卡片组件
function CharacterCard({
  character,
  onClick,
  onDelete,
}: {
  character: CharacterLibraryItem;
  onClick: () => void;
  onDelete: () => void;
}) {
  const imageUrl = getImageUrl(character.image_url);
  const typeInfo = typeConfig[character.character_type || ''] || typeConfig.minor;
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

        {/* 类型标签 */}
        <div className={`absolute top-2 left-2 px-2 py-0.5 rounded-full text-[10px] font-medium border
                        ${typeInfo.bgColor} ${typeInfo.color}`}>
          {typeInfo.label}
        </div>

        {/* 悬浮时显示项目名和删除按钮 */}
        <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent 
                       opacity-0 group-hover:opacity-100 transition-opacity duration-300" />

        {/* 删除按钮 */}
        <button
          onClick={(e) => {
            e.stopPropagation();
            onDelete();
          }}
          className="absolute top-2 right-2 p-1.5 bg-red-500/80 hover:bg-red-500 text-white rounded-lg
                   opacity-0 group-hover:opacity-100 transition-all duration-300 cursor-pointer
                   shadow-lg hover:scale-110"
          title="删除角色"
        >
          <Trash2 size={14} />
        </button>
      </div>

      {/* 信息区域 */}
      <div className="mt-2.5 px-0.5">
        <h3 className="text-sm text-gray-200 truncate group-hover:text-white transition-colors font-medium">
          {character.name}
        </h3>
        <div className="flex items-center gap-2 mt-1">
          {genderInfo && (
            <span className={`text-xs ${genderInfo.color}`}>{character.gender}</span>
          )}
          <span className="text-xs text-gray-600 truncate">{character.project.name}</span>
        </div>
      </div>
    </motion.div>
  );
}

// 素材类别标签配置
const categoryLabels: Record<string, string> = {
  portrait: '头像',
  full_body: '全身',
  half_body: '半身',
  expression: '表情',
  pose: '姿态',
  costume: '服装',
  accessory: '配饰',
  keyframe: '关键帧',
};

// 角色详情弹窗
function CharacterDetailModal({
  character,
  onClose,
  onNavigateToProject,
}: {
  character: CharacterLibraryItem;
  onClose: () => void;
  onNavigateToProject: (projectId: number) => void;
}) {
  const imageUrl = getImageUrl(character.image_url);
  const typeInfo = typeConfig[character.character_type || ''] || typeConfig.minor;

  // 素材相关状态
  const [activeTab, setActiveTab] = useState<'info' | 'assets'>('info');
  const [assetsData, setAssetsData] = useState<CharacterAssetView | null>(null);
  const [isLoadingAssets, setIsLoadingAssets] = useState(false);
  const [assetsError, setAssetsError] = useState<string>('');

  // 加载素材数据
  const loadAssets = useCallback(async () => {
    if (!character.id) return;

    setIsLoadingAssets(true);
    setAssetsError('');

    try {
      const response = await api.getCharacterAllAssets(character.id);
      if (response.success && response.data) {
        setAssetsData(response.data);
      } else {
        setAssetsError(response.message || '加载素材失败');
      }
    } catch (err) {
      console.error('Failed to load character assets:', err);
      setAssetsError('加载素材失败');
    } finally {
      setIsLoadingAssets(false);
    }
  }, [character.id]);

  // 切换到素材标签时加载
  useEffect(() => {
    if (activeTab === 'assets' && !assetsData && !isLoadingAssets) {
      loadAssets();
    }
  }, [activeTab, assetsData, isLoadingAssets, loadAssets]);

  // 获取素材的图片 URL
  const getAssetImageUrl = (asset: AssetInfo): string | null => {
    if (asset.file_url) return asset.file_url;
    if (asset.file_path) {
      const outputMatch = asset.file_path.match(/output[/\\](.+)$/);
      if (outputMatch) {
        return `${API_BASE}/static/output/${outputMatch[1].replace(/\\/g, '/')}`;
      }
    }
    return null;
  };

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
        className="bg-[#1a1a20] rounded-2xl max-w-4xl w-full max-h-[85vh] overflow-hidden 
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
            <div className="p-6 pb-0">
              <div className="flex items-center gap-2 mb-2">
                <h2 className="text-2xl font-bold text-white">{character.name}</h2>
                <span className={`px-2 py-0.5 rounded-full text-xs font-medium border ${typeInfo.bgColor} ${typeInfo.color}`}>
                  {typeInfo.label}
                </span>
              </div>
              <p className="text-sm text-gray-400">
                {character.gender && `${character.gender}`}
                {character.age_group && ` · ${character.age_group}`}
              </p>
            </div>

            {/* Tab 切换 */}
            <div className="flex items-center gap-1 px-6 pt-4 border-b border-white/5">
              <button
                onClick={() => setActiveTab('info')}
                className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium rounded-t-lg transition-colors cursor-pointer
                  ${activeTab === 'info'
                    ? 'text-indigo-400 bg-indigo-500/10 border-b-2 border-indigo-500'
                    : 'text-gray-400 hover:text-white hover:bg-white/5'}`}
              >
                <User size={16} />
                基本信息
              </button>
              <button
                onClick={() => setActiveTab('assets')}
                className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium rounded-t-lg transition-colors cursor-pointer
                  ${activeTab === 'assets'
                    ? 'text-indigo-400 bg-indigo-500/10 border-b-2 border-indigo-500'
                    : 'text-gray-400 hover:text-white hover:bg-white/5'}`}
              >
                <Layers size={16} />
                所有素材
                {assetsData && (
                  <span className="ml-1 px-1.5 py-0.5 text-xs bg-indigo-500/20 rounded-full">
                    {assetsData.statistics.total_own || 0}
                  </span>
                )}
              </button>
            </div>

            {/* 内容区 */}
            <div className="flex-1 overflow-y-auto p-6 custom-scrollbar">
              {activeTab === 'info' ? (
                <>
                  {/* 项目信息 */}
                  <div className="mb-6 p-4 bg-white/5 rounded-xl border border-white/5">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-xs text-gray-500 mb-1">所属项目</p>
                        <p className="text-sm text-gray-200">{character.project.name}</p>
                      </div>
                      <button
                        onClick={() => onNavigateToProject(character.project.id)}
                        className="flex items-center gap-1 px-3 py-1.5 text-xs text-indigo-400 
                                  hover:bg-indigo-500/10 rounded-lg transition-colors cursor-pointer"
                      >
                        查看项目
                        <ChevronRight size={14} />
                      </button>
                    </div>
                  </div>

                  {/* 提示词 */}
                  {character.prompt && (
                    <div className="mb-4">
                      <p className="text-xs text-gray-500 mb-2">角色描述</p>
                      <p className="text-sm text-gray-300 leading-relaxed whitespace-pre-wrap">
                        {character.prompt}
                      </p>
                    </div>
                  )}
                </>
              ) : (
                <div className="space-y-6">
                  {isLoadingAssets ? (
                    <div className="flex flex-col items-center justify-center py-12">
                      <Loader2 className="w-8 h-8 text-indigo-400 animate-spin mb-3" />
                      <span className="text-sm text-gray-400">加载素材中...</span>
                    </div>
                  ) : assetsError ? (
                    <div className="flex flex-col items-center justify-center py-12">
                      <p className="text-sm text-red-400 mb-3">{assetsError}</p>
                      <button
                        onClick={loadAssets}
                        className="flex items-center gap-2 px-4 py-2 text-sm text-indigo-400 
                                  hover:bg-indigo-500/10 rounded-lg transition-colors cursor-pointer"
                      >
                        <RefreshCw size={14} />
                        重试
                      </button>
                    </div>
                  ) : assetsData ? (
                    <>
                      {/* 统计信息 */}
                      <div className="flex items-center gap-4 flex-wrap">
                        <div className="flex items-center gap-2 px-3 py-1.5 bg-white/5 rounded-lg border border-white/5">
                          <Camera size={14} className="text-indigo-400" />
                          <span className="text-xs text-gray-300">
                            {assetsData.statistics.total_own || 0} 张直属素材
                          </span>
                        </div>
                        <div className="flex items-center gap-2 px-3 py-1.5 bg-white/5 rounded-lg border border-white/5">
                          <Film size={14} className="text-purple-400" />
                          <span className="text-xs text-gray-300">
                            {assetsData.appearances.length} 张出镜素材
                          </span>
                        </div>
                      </div>

                      {/* 直属素材 - 按类别分组 */}
                      {Object.keys(assetsData.own_assets).length > 0 && (
                        <div>
                          <h4 className="text-sm font-medium text-gray-200 mb-3 flex items-center gap-2">
                            <Camera size={14} className="text-indigo-400" />
                            直属素材
                          </h4>
                          <div className="space-y-4">
                            {Object.entries(assetsData.own_assets).map(([category, assets]) => (
                              <div key={category}>
                                <p className="text-xs text-gray-500 mb-2">
                                  {categoryLabels[category] || category} ({assets.length})
                                </p>
                                <div className="grid grid-cols-3 sm:grid-cols-4 gap-2">
                                  {assets.map((asset) => {
                                    const assetUrl = getAssetImageUrl(asset);
                                    return (
                                      <motion.div
                                        key={asset.id}
                                        className={`aspect-square rounded-lg overflow-hidden border-2 transition-all
                                          ${asset.is_current
                                            ? 'border-indigo-500/60 ring-2 ring-indigo-500/20'
                                            : 'border-white/10 hover:border-white/20'}`}
                                        whileHover={{ scale: 1.03 }}
                                      >
                                        {assetUrl ? (
                                          <img
                                            src={assetUrl}
                                            alt={`${category} v${asset.version}`}
                                            className="w-full h-full object-cover"
                                            onError={(e) => {
                                              (e.target as HTMLImageElement).style.display = 'none';
                                            }}
                                          />
                                        ) : (
                                          <div className="w-full h-full flex items-center justify-center bg-white/5">
                                            <ImageIcon size={20} className="text-gray-600" />
                                          </div>
                                        )}
                                        {asset.is_current && (
                                          <div className="absolute top-1 left-1 px-1.5 py-0.5 bg-indigo-500 
                                                        rounded text-[10px] text-white font-medium">
                                            当前
                                          </div>
                                        )}
                                      </motion.div>
                                    );
                                  })}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* 出镜素材 */}
                      {assetsData.appearances.length > 0 && (
                        <div>
                          <h4 className="text-sm font-medium text-gray-200 mb-3 flex items-center gap-2">
                            <Film size={14} className="text-purple-400" />
                            出镜素材
                            <span className="text-xs text-gray-500">（该角色出现的镜头）</span>
                          </h4>
                          <div className="grid grid-cols-3 sm:grid-cols-4 gap-2">
                            {assetsData.appearances.map((asset) => {
                              const assetUrl = getAssetImageUrl(asset);
                              return (
                                <motion.div
                                  key={asset.id}
                                  className="aspect-video rounded-lg overflow-hidden border border-white/10 
                                            hover:border-purple-500/30 transition-all"
                                  whileHover={{ scale: 1.03 }}
                                >
                                  {assetUrl ? (
                                    <img
                                      src={assetUrl}
                                      alt={`出镜 ${asset.id}`}
                                      className="w-full h-full object-cover"
                                      onError={(e) => {
                                        (e.target as HTMLImageElement).style.display = 'none';
                                      }}
                                    />
                                  ) : (
                                    <div className="w-full h-full flex items-center justify-center bg-white/5">
                                      <ImageIcon size={20} className="text-gray-600" />
                                    </div>
                                  )}
                                </motion.div>
                              );
                            })}
                          </div>
                        </div>
                      )}

                      {/* 无素材提示 */}
                      {Object.keys(assetsData.own_assets).length === 0 && assetsData.appearances.length === 0 && (
                        <div className="flex flex-col items-center justify-center py-12">
                          <div className="w-16 h-16 rounded-2xl bg-white/5 flex items-center justify-center mb-4">
                            <Layers size={28} className="text-gray-600" />
                          </div>
                          <p className="text-sm text-gray-400">暂无素材</p>
                          <p className="text-xs text-gray-600 mt-1">生成图片后将显示在这里</p>
                        </div>
                      )}
                    </>
                  ) : null}
                </div>
              )}
            </div>
          </div>
        </div>
      </motion.div>
    </motion.div>
  );
}

// 聊天消息类型
interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
}

// Markdown 渲染组件 - 用于聊天消息的格式化展示
function ChatMarkdownRenderer({ content, isStreaming = false }: { content: string; isStreaming?: boolean }) {
  // 解析并渲染简单的 Markdown 格式
  const renderContent = () => {
    const lines = content.split('\n');
    const elements: JSX.Element[] = [];
    let currentList: string[] = [];
    let listType: 'bullet' | 'number' | null = null;

    const flushList = () => {
      if (currentList.length > 0 && listType) {
        elements.push(
          <div key={`list-${elements.length}`} className="my-2 space-y-1">
            {currentList.map((item, idx) => (
              <div key={idx} className="flex items-start gap-2 text-sm">
                <span className="text-indigo-400/70 flex-shrink-0 w-5 text-right">
                  {listType === 'number' ? `${idx + 1}.` : '•'}
                </span>
                <span className="flex-1">{parseInlineFormatting(item)}</span>
              </div>
            ))}
          </div>
        );
        currentList = [];
        listType = null;
      }
    };

    // 解析行内格式（粗体等）
    const parseInlineFormatting = (text: string): (string | JSX.Element)[] => {
      const result: (string | JSX.Element)[] = [];
      let remaining = text;
      let keyIndex = 0;

      // 处理粗体 **text**
      while (remaining.length > 0) {
        const boldMatch = remaining.match(/\*\*(.+?)\*\*/);
        if (boldMatch && boldMatch.index !== undefined) {
          // 添加粗体之前的文本
          if (boldMatch.index > 0) {
            result.push(remaining.slice(0, boldMatch.index));
          }
          // 添加粗体文本
          result.push(
            <span key={`bold-${keyIndex++}`} className="font-semibold text-white">
              {boldMatch[1]}
            </span>
          );
          remaining = remaining.slice(boldMatch.index + boldMatch[0].length);
        } else {
          result.push(remaining);
          break;
        }
      }

      return result;
    };

    lines.forEach((line, idx) => {
      const trimmedLine = line.trim();

      // 空行
      if (trimmedLine === '') {
        flushList();
        elements.push(<div key={`empty-${idx}`} className="h-2" />);
        return;
      }

      // ### 标题（大分类）
      if (trimmedLine.startsWith('### ')) {
        flushList();
        const title = trimmedLine.slice(4);
        elements.push(
          <div key={`h3-${idx}`} className="text-base font-semibold text-white mt-4 mb-2 pb-1 border-b border-white/10">
            {parseInlineFormatting(title)}
          </div>
        );
        return;
      }

      // #### 标题（小分类）
      if (trimmedLine.startsWith('#### ')) {
        flushList();
        const title = trimmedLine.slice(5);
        elements.push(
          <div key={`h4-${idx}`} className="text-sm font-medium text-indigo-300 mt-3 mb-1.5">
            {parseInlineFormatting(title)}
          </div>
        );
        return;
      }

      // 数字列表项 (1. 2. 等)
      const numberMatch = trimmedLine.match(/^(\d+)\.\s+(.+)$/);
      if (numberMatch) {
        if (listType !== 'number') {
          flushList();
          listType = 'number';
        }
        currentList.push(numberMatch[2]);
        return;
      }

      // 无序列表项 (- 或 •)
      if (trimmedLine.startsWith('- ') || trimmedLine.startsWith('• ')) {
        if (listType !== 'bullet') {
          flushList();
          listType = 'bullet';
        }
        currentList.push(trimmedLine.slice(2));
        return;
      }

      // 普通文本行
      flushList();
      elements.push(
        <div key={`p-${idx}`} className="text-sm leading-relaxed">
          {parseInlineFormatting(trimmedLine)}
        </div>
      );
    });

    // 最后刷新剩余列表
    flushList();

    return elements;
  };

  return (
    <div className="chat-markdown space-y-0.5">
      {renderContent()}
      {isStreaming && (
        <span className="inline-block w-2 h-4 bg-indigo-400 ml-1 animate-pulse align-middle" />
      )}
    </div>
  );
}

// 角色创建助手聊天面板组件
function CharacterCreatorChatPanel({
  isMaximized,
  onMaximize,
  onClose,
  onCharacterCreated,
}: {
  isMaximized: boolean;
  onMaximize: () => void;
  onClose: () => void;
  onCharacterCreated: () => void;
}) {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isCreatingSession, setIsCreatingSession] = useState(false);
  const [currentResponse, setCurrentResponse] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  // 滚动到底部
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, currentResponse]);

  // 创建会话
  const createSession = async () => {
    setIsCreatingSession(true);
    try {
      const response = await api.createCharacterCreatorSession();
      if (response.success) {
        setSessionId(response.session_id);
        // 添加欢迎消息
        setMessages([{
          id: 'welcome',
          role: 'assistant',
          content: '👋 你好！我是角色创建助手，可以帮助你创建和管理角色。\n\n你可以告诉我想创建什么样的角色，比如：\n- "帮我创建一个女剑客角色"\n- "创建一个神秘的老法师"\n- "查看角色库中的所有角色"\n\n有什么我可以帮你的吗？',
          timestamp: new Date(),
        }]);
      }
    } catch (error) {
      console.error('创建会话失败:', error);
    } finally {
      setIsCreatingSession(false);
    }
  };

  // 初始化时创建会话
  useEffect(() => {
    createSession();

    // 清理函数
    return () => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
      if (sessionId) {
        api.deleteCharacterCreatorSession(sessionId).catch(() => { });
      }
    };
  }, []);

  // 发送消息
  const sendMessage = async () => {
    if (!inputValue.trim() || !sessionId || isLoading) return;

    const userMessage: ChatMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: inputValue.trim(),
      timestamp: new Date(),
    };

    setMessages(prev => [...prev, userMessage]);
    setInputValue('');
    setIsLoading(true);
    setCurrentResponse('');

    // 使用流式响应
    abortControllerRef.current = api.streamChatWithCharacterCreator(
      sessionId,
      userMessage.content,
      {
        onChunk: (content) => {
          setCurrentResponse(prev => prev + content);
        },
        onDone: () => {
          setCurrentResponse(prev => {
            if (prev) {
              const assistantMessage: ChatMessage = {
                id: `assistant-${Date.now()}`,
                role: 'assistant',
                content: prev,
                timestamp: new Date(),
              };
              setMessages(msgs => [...msgs, assistantMessage]);

              // 检查是否创建了角色，刷新列表
              if (prev.includes('角色创建成功') || prev.includes('✅')) {
                onCharacterCreated();
              }
            }
            return '';
          });
          setIsLoading(false);
        },
        onError: (error) => {
          console.error('对话错误:', error);
          setMessages(prev => [...prev, {
            id: `error-${Date.now()}`,
            role: 'assistant',
            content: `❌ 发生错误: ${error}`,
            timestamp: new Date(),
          }]);
          setCurrentResponse('');
          setIsLoading(false);
        },
      }
    );
  };

  // 新会话
  const startNewSession = async () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    if (sessionId) {
      await api.deleteCharacterCreatorSession(sessionId).catch(() => { });
    }
    setMessages([]);
    setCurrentResponse('');
    setSessionId(null);
    await createSession();
  };

  // 处理按键
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  // 面板尺寸
  const panelSize = isMaximized
    ? 'fixed inset-4 z-50'
    : 'fixed bottom-4 right-4 w-[420px] h-[600px] z-50';

  return (
    <motion.div
      initial={{ opacity: 0, y: 20, scale: 0.95 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, y: 20, scale: 0.95 }}
      transition={{ duration: 0.2 }}
      className={`${panelSize} bg-[#1a1a20] rounded-2xl border border-white/10 
                 shadow-2xl flex flex-col overflow-hidden`}
    >
      {/* 头部 */}
      <div className="h-14 flex items-center justify-between px-4 border-b border-white/5 flex-shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 
                        flex items-center justify-center">
            <Bot size={18} className="text-white" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-white">角色创建助手</h3>
            <p className="text-xs text-gray-500">智能创建和管理角色</p>
          </div>
        </div>
        <div className="flex items-center gap-1">
          <motion.button
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
            onClick={startNewSession}
            className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors cursor-pointer"
            title="新会话"
          >
            <RefreshCw size={16} />
          </motion.button>
          <motion.button
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
            onClick={onMaximize}
            className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors cursor-pointer"
            title={isMaximized ? '缩小' : '放大'}
          >
            {isMaximized ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
          </motion.button>
          <motion.button
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
            onClick={onClose}
            className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors cursor-pointer"
            title="关闭"
          >
            <X size={16} />
          </motion.button>
        </div>
      </div>

      {/* 消息区域 */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4 custom-scrollbar">
        {isCreatingSession ? (
          <div className="flex items-center justify-center h-full">
            <div className="flex flex-col items-center gap-3">
              <Loader2 className="w-8 h-8 text-indigo-400 animate-spin" />
              <span className="text-sm text-gray-400">初始化会话中...</span>
            </div>
          </div>
        ) : (
          <>
            {messages.map((msg) => (
              <motion.div
                key={msg.id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div className={`max-w-[85%] rounded-2xl px-4 py-3 ${msg.role === 'user'
                  ? 'bg-indigo-500 text-white'
                  : 'bg-white/5 text-gray-200 border border-white/5'
                  }`}>
                  {msg.role === 'user' ? (
                    <div className="text-sm whitespace-pre-wrap break-words leading-relaxed">
                      {msg.content}
                    </div>
                  ) : (
                    <ChatMarkdownRenderer content={msg.content} />
                  )}
                </div>
              </motion.div>
            ))}

            {/* 流式响应显示 */}
            {currentResponse && (
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className="flex justify-start"
              >
                <div className="max-w-[85%] rounded-2xl px-4 py-3 bg-white/5 text-gray-200 border border-white/5">
                  <ChatMarkdownRenderer content={currentResponse} isStreaming={true} />
                </div>
              </motion.div>
            )}

            {/* 加载指示器 */}
            {isLoading && !currentResponse && (
              <div className="flex justify-start">
                <div className="bg-white/5 rounded-2xl px-4 py-3 border border-white/5">
                  <div className="flex items-center gap-2">
                    <Loader2 className="w-4 h-4 text-indigo-400 animate-spin" />
                    <span className="text-sm text-gray-400">思考中...</span>
                  </div>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </>
        )}
      </div>

      {/* 输入区域 */}
      <div className="p-4 border-t border-white/5 flex-shrink-0">
        <div className="flex items-end gap-2">
          <div className="flex-1 relative">
            <textarea
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="输入消息，按 Enter 发送..."
              rows={1}
              disabled={isLoading || !sessionId}
              className="w-full px-4 py-3 bg-white/5 rounded-xl text-sm text-gray-200 
                       placeholder:text-gray-500 border border-white/5 
                       focus:border-indigo-500/30 focus:outline-none focus:ring-2 focus:ring-indigo-500/10
                       resize-none transition-all disabled:opacity-50"
              style={{ minHeight: '44px', maxHeight: '120px' }}
            />
          </div>
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={sendMessage}
            disabled={!inputValue.trim() || isLoading || !sessionId}
            className="p-3 bg-indigo-500 hover:bg-indigo-600 text-white rounded-xl 
                     transition-colors disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
          >
            <Send size={18} />
          </motion.button>
        </div>
        <p className="text-xs text-gray-600 mt-2 text-center">
          试试说 "帮我创建一个角色" 或 "查看模板"
        </p>
      </div>
    </motion.div>
  );
}

