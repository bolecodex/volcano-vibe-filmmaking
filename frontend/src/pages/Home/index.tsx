import { useState, useEffect, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Search,
  Grid3X3,
  List,
  Play,
  FolderOpen,
  Clock,
  ChevronRight,
  Droplet,
  Film,
  Download,
  Mic,
  Check,
  ArrowUp,
  ArrowDown,
  CheckCircle2,
  AlertCircle,
  Loader2,
  Trash2,
  RefreshCw,
  Settings2,
  Sparkles,
  Wand2,
  BookOpen,
  Users,
  LayoutGrid,
  Package,
} from 'lucide-react';
import TopBar from '@/components/TopBar';
import StatusBar from '@/components/StatusBar';
import CreateDraftModal from '@/components/CreateDraftModal';
import SettingsModal from '@/components/SettingsModal';
import ConfirmModal from '@/components/ConfirmModal';
import { api } from '@/services/api';
import type { ProjectItem } from '@/types/novelAnalyzer';

// 将本地绝对路径转换为后端静态文件服务路径
// 例如: /Users/.../output/character_images/2/xxx.png -> http://127.0.0.1:8765/static/output/character_images/2/xxx.png
const convertToStaticPath = (path: string | null | undefined): string | null => {
  if (!path) return null;
  // 如果已经是 HTTP URL，直接返回
  if (path.startsWith('http://') || path.startsWith('https://')) {
    return path;
  }
  const outputMatch = path.match(/output[/\\](.+)$/);
  if (outputMatch) {
    return `http://127.0.0.1:8765/static/output/${outputMatch[1].replace(/\\/g, '/')}`;
  }
  return null;
};

// 功能按钮配置
const featureButtons = [
  { icon: Users, label: '角色库', color: 'from-indigo-500 to-purple-600', path: '/character-library' },
  { icon: LayoutGrid, label: '场景库', color: 'from-blue-500 to-cyan-600', path: '/scene-library' },
  { icon: Package, label: '道具库', color: 'from-amber-500 to-orange-600', path: '/prop-library' },
  { icon: Droplet, label: '图片去水印', color: 'from-sky-500 to-blue-600' },
  { icon: Film, label: '视频去水印', color: 'from-violet-500 to-purple-600' },
  { icon: Download, label: '视频提取', color: 'from-orange-500 to-amber-600' },
  { icon: Mic, label: 'AI配音', color: 'from-emerald-500 to-green-600' },
];

// 排序选项
type SortField = 'updated_at' | 'created_at' | 'source_file';
type SortOrder = 'asc' | 'desc';

// 动画变体
const containerVariants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: {
      staggerChildren: 0.05,
      delayChildren: 0.1
    }
  }
};

const itemVariants = {
  hidden: { opacity: 0, y: 20 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.4, ease: [0.4, 0, 0.2, 1] }
  }
};

export default function HomePage() {
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState('');
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [showCreateDraftModal, setShowCreateDraftModal] = useState(false);
  const [showSettingsModal, setShowSettingsModal] = useState(false);
  const [showCleanupModal, setShowCleanupModal] = useState(false);
  const [statusFilter, setStatusFilter] = useState<string | undefined>(undefined);
  const [isCleaningUp, setIsCleaningUp] = useState(false);
  const [cleanupDays, setCleanupDays] = useState(7);

  // 下拉菜单状态
  const [showViewMenu, setShowViewMenu] = useState(false);
  const [showSortMenu, setShowSortMenu] = useState(false);
  const [sortField, setSortField] = useState<SortField>('updated_at');
  const [sortOrder, setSortOrder] = useState<SortOrder>('desc');

  // 删除确认弹窗状态
  const [deleteTarget, setDeleteTarget] = useState<ProjectItem | null>(null);

  const viewMenuRef = useRef<HTMLDivElement>(null);
  const sortMenuRef = useRef<HTMLDivElement>(null);

  // 点击外部关闭菜单
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (viewMenuRef.current && !viewMenuRef.current.contains(event.target as Node)) {
        setShowViewMenu(false);
      }
      if (sortMenuRef.current && !sortMenuRef.current.contains(event.target as Node)) {
        setShowSortMenu(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // 加载项目列表
  const loadProjects = useCallback(async () => {
    setIsLoading(true);
    try {
      const result = await api.getProjectsList(statusFilter, 50);
      if (result.success && result.data) {
        setProjects(result.data);
      } else {
        console.error('加载项目列表失败:', result.message);
        setProjects([]);
      }
    } catch (error) {
      console.error('加载项目列表失败:', error);
      setProjects([]);
    } finally {
      setIsLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    loadProjects();
  }, [loadProjects]);

  // 过滤和排序
  const filteredProjects = projects
    .filter((p) => {
      const query = searchQuery.toLowerCase();
      return p.name.toLowerCase().includes(query) ||
        p.project_id.toLowerCase().includes(query) ||
        (p.description && p.description.toLowerCase().includes(query)) ||
        (p.synopsis && p.synopsis.toLowerCase().includes(query));
    })
    .sort((a, b) => {
      let comparison = 0;
      if (sortField === 'updated_at') {
        comparison = new Date(b.updated_at || 0).getTime() - new Date(a.updated_at || 0).getTime();
      } else if (sortField === 'created_at') {
        comparison = new Date(b.created_at || 0).getTime() - new Date(a.created_at || 0).getTime();
      } else if (sortField === 'source_file') {
        comparison = (a.source_file || '').localeCompare(b.source_file || '');
      }
      return sortOrder === 'asc' ? -comparison : comparison;
    });

  // 打开项目详情（跳转到项目工作台页面）
  const handleOpenProject = (project: ProjectItem) => {
    navigate(`/project/${project.project_id}`);
  };

  // 继续项目（跳转到项目工作台页面）
  const handleResumeProject = async (e: React.MouseEvent, project: ProjectItem) => {
    e.stopPropagation();
    navigate(`/project/${project.project_id}`);
  };

  // 删除项目 - 打开确认弹窗
  const handleDeleteProject = (e: React.MouseEvent, project: ProjectItem) => {
    e.stopPropagation();
    setDeleteTarget(project);
  };

  // 确认删除项目
  const confirmDeleteProject = async () => {
    if (!deleteTarget) return;

    try {
      const response = await api.deleteProject(deleteTarget.project_id, true);
      if (response.success) {
        loadProjects();
      } else {
        alert(response.message || '删除失败');
      }
    } catch (error) {
      alert((error as Error).message || '删除失败');
    } finally {
      setDeleteTarget(null);
    }
  };

  // 清理/归档旧项目
  const handleCleanup = async () => {
    setIsCleaningUp(true);
    try {
      // 暂时只关闭弹窗，后续可实现批量归档功能
      alert('批量归档功能开发中...');
      loadProjects();
    } catch (error) {
      alert((error as Error).message || '操作失败');
    } finally {
      setIsCleaningUp(false);
      setShowCleanupModal(false);
    }
  };

  return (
    <div className="h-full flex flex-col bg-[#0a0a0c] overflow-hidden relative">
      {/* 背景装饰 */}
      <div className="absolute inset-0 pointer-events-none overflow-hidden">
        {/* 顶部渐变光晕 */}
        <div className="absolute -top-[300px] left-1/2 -translate-x-1/2 w-[800px] h-[600px] 
                       bg-gradient-to-b from-purple-600/20 via-pink-500/10 to-transparent 
                       rounded-full blur-3xl animate-pulse-glow" />
        {/* 左侧光晕 */}
        <div className="absolute top-1/3 -left-[200px] w-[400px] h-[400px] 
                       bg-purple-500/10 rounded-full blur-3xl" />
        {/* 右侧光晕 */}
        <div className="absolute bottom-1/4 -right-[200px] w-[400px] h-[400px] 
                       bg-pink-500/10 rounded-full blur-3xl" />
        {/* 网格背景 */}
        <div className="absolute inset-0 bg-grid opacity-30" />
      </div>

      {/* 顶部导航栏 */}
      <TopBar onSettingsClick={() => setShowSettingsModal(true)} />

      {/* 主内容区 */}
      <motion.div
        className="flex-1 flex flex-col overflow-hidden relative z-10"
        variants={containerVariants}
        initial="hidden"
        animate="visible"
      >
        {/* 主创作按钮 - Hero Section */}
        <motion.div className="px-6 pt-6 pb-8 flex-shrink-0" variants={itemVariants}>
          <motion.button
            whileHover={{ scale: 1.01, y: -2 }}
            whileTap={{ scale: 0.99 }}
            onClick={() => setShowCreateDraftModal(true)}
            className="w-full py-14 rounded-2xl relative overflow-hidden group cursor-pointer"
          >
            {/* 渐变背景 */}
            <div className="absolute inset-0 bg-gradient-to-r from-purple-600 via-pink-500 to-rose-400" />

            {/* 动态光效 */}
            <div className="absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-700">
              <div className="absolute inset-0 bg-gradient-to-r from-purple-400/30 via-transparent to-pink-400/30 
                            animate-shimmer" style={{ backgroundSize: '200% 100%' }} />
            </div>

            {/* 网格纹理 */}
            <div className="absolute inset-0 bg-grid opacity-10" />

            {/* 边缘光晕 */}
            <div className="absolute inset-0 rounded-2xl shadow-[inset_0_1px_1px_rgba(255,255,255,0.3)]" />

            <div className="relative flex items-center justify-center gap-4">
              <motion.div
                className="w-14 h-14 rounded-xl bg-white/20 backdrop-blur-sm flex items-center justify-center
                          border border-white/20 shadow-lg"
                whileHover={{ rotate: 5, scale: 1.05 }}
                transition={{ type: "spring", stiffness: 400 }}
              >
                <Wand2 size={26} className="text-white" />
              </motion.div>
              <div className="text-left">
                <span className="text-2xl font-semibold text-white tracking-tight block">
                  开始创作
                </span>
                <span className="text-sm text-white/70 mt-1 block">
                  将你的小说转化为精彩的短剧剧本
                </span>
              </div>
            </div>

            {/* 右侧装饰 */}
            <div className="absolute right-8 top-1/2 -translate-y-1/2 opacity-20 group-hover:opacity-40 transition-opacity">
              <Sparkles size={64} className="text-white" />
            </div>
          </motion.button>
        </motion.div>

        {/* 功能按钮区 */}
        <motion.div className="px-6 pb-8 flex-shrink-0" variants={itemVariants}>
          <div className="flex items-center gap-6">
            {featureButtons.map((btn, index) => (
              <motion.button
                key={index}
                whileHover={{ scale: 1.08, y: -4 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => btn.path && navigate(btn.path)}
                className="flex flex-col items-center gap-3 group cursor-pointer"
              >
                <div className={`w-14 h-14 rounded-2xl flex items-center justify-center
                               bg-gradient-to-br ${btn.color} shadow-lg
                               group-hover:shadow-xl transition-shadow duration-300`}>
                  <btn.icon size={24} className="text-white" />
                </div>
                <span className="text-xs text-gray-400 group-hover:text-white transition-colors font-medium">
                  {btn.label}
                </span>
              </motion.button>
            ))}
          </div>
        </motion.div>

        {/* 执行记录区 */}
        <motion.div className="flex-1 flex flex-col overflow-hidden px-6" variants={itemVariants}>
          {/* 标题栏 */}
          <div className="flex items-center justify-between pb-5 flex-shrink-0">
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2">
                <h2 className="text-base font-semibold text-white">我的草稿</h2>
              </div>
              <span className="text-sm text-gray-500 bg-white/5 px-2 py-0.5 rounded-full">
                {filteredProjects.length}
              </span>
            </div>

            {/* 工具栏 */}
            <div className="flex items-center gap-3">
              {/* 搜索框 */}
              <div className="relative group">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500 
                                  group-focus-within:text-purple-400 transition-colors" size={14} />
                <input
                  type="text"
                  placeholder="搜索草稿..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-48 pl-9 pr-3 py-2 bg-white/5 rounded-lg
                            text-sm text-gray-300 placeholder:text-gray-600 
                            border border-transparent focus:border-purple-500/30
                            focus:outline-none focus:bg-white/8 focus:ring-2 focus:ring-purple-500/10
                            transition-all duration-200"
                />
              </div>

              {/* 分隔线 */}
              <div className="h-5 w-px bg-white/10" />

              {/* 刷新按钮 */}
              <motion.button
                whileHover={{ rotate: 180 }}
                transition={{ duration: 0.3 }}
                onClick={loadProjects}
                className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors cursor-pointer"
                title="刷新"
              >
                <RefreshCw size={16} />
              </motion.button>

              {/* 视图切换下拉 */}
              <div className="relative" ref={viewMenuRef}>
                <button
                  onClick={() => { setShowViewMenu(!showViewMenu); setShowSortMenu(false); }}
                  className="flex items-center gap-1.5 px-2.5 py-2 text-gray-400 hover:text-white 
                            hover:bg-white/5 rounded-lg transition-colors cursor-pointer"
                >
                  {viewMode === 'grid' ? <Grid3X3 size={16} /> : <List size={16} />}
                  <svg width="10" height="10" viewBox="0 0 10 10" fill="currentColor" className="opacity-50">
                    <path d="M5 7L2 3h6L5 7z" />
                  </svg>
                </button>

                <AnimatePresence>
                  {showViewMenu && (
                    <motion.div
                      initial={{ opacity: 0, y: -8, scale: 0.95 }}
                      animate={{ opacity: 1, y: 0, scale: 1 }}
                      exit={{ opacity: 0, y: -8, scale: 0.95 }}
                      transition={{ duration: 0.15 }}
                      className="absolute top-full right-0 mt-2 w-32 glass-elevated rounded-xl 
                                shadow-xl overflow-hidden z-50"
                    >
                      <button
                        onClick={() => { setViewMode('grid'); setShowViewMenu(false); }}
                        className="w-full flex items-center gap-3 px-4 py-2.5 text-sm text-left 
                                  hover:bg-white/5 transition-colors cursor-pointer"
                      >
                        <Grid3X3 size={14} className={viewMode === 'grid' ? 'text-purple-400' : 'text-gray-500'} />
                        <span className={viewMode === 'grid' ? 'text-purple-400' : 'text-gray-300'}>宫格视图</span>
                        {viewMode === 'grid' && <Check size={14} className="text-purple-400 ml-auto" />}
                      </button>
                      <button
                        onClick={() => { setViewMode('list'); setShowViewMenu(false); }}
                        className="w-full flex items-center gap-3 px-4 py-2.5 text-sm text-left 
                                  hover:bg-white/5 transition-colors cursor-pointer"
                      >
                        <List size={14} className={viewMode === 'list' ? 'text-purple-400' : 'text-gray-500'} />
                        <span className={viewMode === 'list' ? 'text-purple-400' : 'text-gray-300'}>列表视图</span>
                        {viewMode === 'list' && <Check size={14} className="text-purple-400 ml-auto" />}
                      </button>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>

              {/* 排序下拉 */}
              <div className="relative" ref={sortMenuRef}>
                <button
                  onClick={() => { setShowSortMenu(!showSortMenu); setShowViewMenu(false); }}
                  className="flex items-center gap-1.5 px-2.5 py-2 text-gray-400 hover:text-white 
                            hover:bg-white/5 rounded-lg transition-colors cursor-pointer"
                >
                  {sortOrder === 'desc' ? <ArrowDown size={16} /> : <ArrowUp size={16} />}
                  <svg width="10" height="10" viewBox="0 0 10 10" fill="currentColor" className="opacity-50">
                    <path d="M5 7L2 3h6L5 7z" />
                  </svg>
                </button>

                <AnimatePresence>
                  {showSortMenu && (
                    <motion.div
                      initial={{ opacity: 0, y: -8, scale: 0.95 }}
                      animate={{ opacity: 1, y: 0, scale: 1 }}
                      exit={{ opacity: 0, y: -8, scale: 0.95 }}
                      transition={{ duration: 0.15 }}
                      className="absolute top-full right-0 mt-2 w-36 glass-elevated rounded-xl 
                                shadow-xl overflow-hidden z-50"
                    >
                      <div className="py-1">
                        <button
                          onClick={() => setSortField('updated_at')}
                          className="w-full flex items-center gap-3 px-4 py-2.5 text-sm text-left 
                                    hover:bg-white/5 transition-colors cursor-pointer"
                        >
                          <span className={sortField === 'updated_at' ? 'text-purple-400' : 'text-gray-300'}>更新时间</span>
                          {sortField === 'updated_at' && <Check size={14} className="text-purple-400 ml-auto" />}
                        </button>
                        <button
                          onClick={() => setSortField('created_at')}
                          className="w-full flex items-center gap-3 px-4 py-2.5 text-sm text-left 
                                    hover:bg-white/5 transition-colors cursor-pointer"
                        >
                          <span className={sortField === 'created_at' ? 'text-purple-400' : 'text-gray-300'}>创建时间</span>
                          {sortField === 'created_at' && <Check size={14} className="text-purple-400 ml-auto" />}
                        </button>
                        <button
                          onClick={() => setSortField('source_file')}
                          className="w-full flex items-center gap-3 px-4 py-2.5 text-sm text-left 
                                    hover:bg-white/5 transition-colors cursor-pointer"
                        >
                          <span className={sortField === 'source_file' ? 'text-purple-400' : 'text-gray-300'}>文件名称</span>
                          {sortField === 'source_file' && <Check size={14} className="text-purple-400 ml-auto" />}
                        </button>

                        <div className="h-px bg-white/5 my-1 mx-3" />

                        <button
                          onClick={() => setSortOrder('asc')}
                          className="w-full flex items-center gap-3 px-4 py-2.5 text-sm text-left 
                                    hover:bg-white/5 transition-colors cursor-pointer"
                        >
                          <ArrowUp size={14} className={sortOrder === 'asc' ? 'text-purple-400' : 'text-gray-500'} />
                          <span className={sortOrder === 'asc' ? 'text-purple-400' : 'text-gray-300'}>升序</span>
                          {sortOrder === 'asc' && <Check size={14} className="text-purple-400 ml-auto" />}
                        </button>
                        <button
                          onClick={() => setSortOrder('desc')}
                          className="w-full flex items-center gap-3 px-4 py-2.5 text-sm text-left 
                                    hover:bg-white/5 transition-colors cursor-pointer"
                        >
                          <ArrowDown size={14} className={sortOrder === 'desc' ? 'text-purple-400' : 'text-gray-500'} />
                          <span className={sortOrder === 'desc' ? 'text-purple-400' : 'text-gray-300'}>降序</span>
                          {sortOrder === 'desc' && <Check size={14} className="text-purple-400 ml-auto" />}
                        </button>
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>

              {/* 清理按钮 */}
              <button
                onClick={() => setShowCleanupModal(true)}
                className="flex items-center gap-2 px-3 py-2 text-sm text-gray-400 hover:text-white 
                          hover:bg-white/5 rounded-lg transition-colors cursor-pointer"
                title="清理旧记录"
              >
                <Settings2 size={14} />
                <span>清理</span>
              </button>
            </div>
          </div>

          {/* 记录滚动区域 */}
          <div className="flex-1 overflow-hidden relative">
            <div className="h-full overflow-y-auto custom-scrollbar pt-3 pb-4">
              {isLoading ? (
                <div className="flex flex-col items-center justify-center py-24 gap-4">
                  <div className="relative">
                    <div className="w-12 h-12 border-2 border-purple-500/20 rounded-full" />
                    <div className="absolute inset-0 w-12 h-12 border-2 border-transparent border-t-purple-500 
                                  rounded-full animate-spin" />
                  </div>
                  <span className="text-sm text-gray-500">加载中...</span>
                </div>
              ) : filteredProjects.length === 0 ? (
                <motion.div
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="flex flex-col items-center justify-center py-24"
                >
                  <div className="w-24 h-24 rounded-3xl bg-gradient-to-br from-purple-500/10 to-pink-500/10 
                                flex items-center justify-center mb-6 border border-white/5">
                    <BookOpen size={40} className="text-purple-400/50" />
                  </div>
                  <h3 className="text-lg font-medium text-gray-300 mb-2">
                    {searchQuery ? '没有找到匹配的草稿' : '还没有草稿'}
                  </h3>
                  <p className="text-sm text-gray-500 mb-6">
                    {searchQuery ? '尝试使用其他关键词搜索' : '点击上方按钮开始创作你的第一个作品'}
                  </p>
                  {!searchQuery && (
                    <motion.button
                      whileHover={{ scale: 1.02 }}
                      whileTap={{ scale: 0.98 }}
                      onClick={() => setShowCreateDraftModal(true)}
                      className="px-6 py-3 bg-gradient-to-r from-purple-500 to-pink-500 
                                text-white text-sm font-medium rounded-xl transition-all
                                shadow-lg shadow-purple-500/20 hover:shadow-purple-500/30 cursor-pointer"
                    >
                      创建第一个草稿
                    </motion.button>
                  )}
                </motion.div>
              ) : viewMode === 'grid' ? (
                <motion.div
                  className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4"
                  variants={containerVariants}
                  initial="hidden"
                  animate="visible"
                >
                  {filteredProjects.map((project) => (
                    <ProjectGridItem
                      key={project.project_id}
                      project={project}
                      onClick={() => handleOpenProject(project)}
                      onResume={(e) => handleResumeProject(e, project)}
                      onDelete={(e) => handleDeleteProject(e, project)}
                    />
                  ))}
                </motion.div>
              ) : (
                <motion.div
                  className="space-y-2"
                  variants={containerVariants}
                  initial="hidden"
                  animate="visible"
                >
                  {filteredProjects.map((project) => (
                    <ProjectListItem
                      key={project.project_id}
                      project={project}
                      onClick={() => handleOpenProject(project)}
                      onResume={(e) => handleResumeProject(e, project)}
                      onDelete={(e) => handleDeleteProject(e, project)}
                    />
                  ))}
                </motion.div>
              )}
            </div>
          </div>
        </motion.div>
      </motion.div>

      {/* 底部状态栏 */}
      <StatusBar />

      {/* 弹窗 */}
      <AnimatePresence>
        {showSettingsModal && (
          <SettingsModal
            onClose={() => setShowSettingsModal(false)}
            onSave={() => setShowSettingsModal(false)}
            currentPath=""
          />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {showCreateDraftModal && (
          <CreateDraftModal
            onClose={() => setShowCreateDraftModal(false)}
          />
        )}
      </AnimatePresence>

      {/* 删除确认弹窗 */}
      <ConfirmModal
        isOpen={deleteTarget !== null}
        message={`确定要删除「${deleteTarget?.name || ''}」吗？此操作无法撤销。`}
        confirmText="删除"
        cancelText="取消"
        confirmType="danger"
        onConfirm={confirmDeleteProject}
        onCancel={() => setDeleteTarget(null)}
      />

      {/* 清理弹窗 */}
      <AnimatePresence>
        {showCleanupModal && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center z-50"
            onClick={() => setShowCleanupModal(false)}
          >
            <motion.div
              initial={{ scale: 0.9, opacity: 0, y: 20 }}
              animate={{ scale: 1, opacity: 1, y: 0 }}
              exit={{ scale: 0.9, opacity: 0, y: 20 }}
              transition={{ type: "spring", duration: 0.3 }}
              className="glass-elevated rounded-2xl p-6 max-w-md mx-4 border border-white/10"
              onClick={(e) => e.stopPropagation()}
            >
              <h3 className="text-lg font-semibold text-white mb-3">清理旧记录</h3>
              <p className="text-gray-400 text-sm mb-5 leading-relaxed">
                删除指定天数前已完成的执行记录，释放存储空间。
              </p>
              <div className="flex items-center gap-3 mb-6 p-4 bg-white/5 rounded-xl">
                <span className="text-gray-300 text-sm">清理</span>
                <input
                  type="number"
                  value={cleanupDays}
                  onChange={(e) => setCleanupDays(parseInt(e.target.value) || 7)}
                  min={1}
                  className="w-20 px-3 py-2 bg-white/10 border border-white/10 rounded-lg 
                            text-white text-center focus:outline-none focus:border-purple-500/50
                            transition-colors"
                />
                <span className="text-gray-300 text-sm">天前的记录</span>
              </div>
              <div className="flex gap-3 justify-end">
                <button
                  onClick={() => setShowCleanupModal(false)}
                  className="px-5 py-2.5 bg-white/10 hover:bg-white/15 text-white text-sm 
                            rounded-lg transition-colors cursor-pointer"
                >
                  取消
                </button>
                <button
                  onClick={handleCleanup}
                  disabled={isCleaningUp}
                  className="px-5 py-2.5 bg-gradient-to-r from-purple-500 to-pink-500 
                            hover:from-purple-400 hover:to-pink-400 text-white text-sm rounded-lg 
                            transition-all disabled:opacity-50 flex items-center gap-2 cursor-pointer
                            shadow-lg shadow-purple-500/20"
                >
                  {isCleaningUp && <Loader2 size={14} className="animate-spin" />}
                  确认清理
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// 从文件路径提取文件名
function getFileName(path?: string): string {
  if (!path) return '未知来源';
  const parts = path.split(/[/\\]/);
  return parts[parts.length - 1] || path;
}

// 格式化时间
function formatTime(timeStr: string): string {
  try {
    const date = new Date(timeStr);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / (1000 * 60));
    const diffHours = Math.floor(diffMs / (1000 * 60 * 60));
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

    if (diffMins < 1) return '刚刚';
    if (diffMins < 60) return `${diffMins}分钟前`;
    if (diffHours < 24) return `${diffHours}小时前`;
    if (diffDays < 7) return `${diffDays}天前`;

    return date.toLocaleDateString('zh-CN', {
      month: 'short',
      day: 'numeric',
    });
  } catch {
    return timeStr;
  }
}

// 获取项目状态信息
function getStatusInfo(project: ProjectItem): {
  icon: React.ReactNode;
  label: string;
  color: string;
  bgColor: string;
} {
  if (project.status === 'completed') {
    return {
      icon: <CheckCircle2 size={14} />,
      label: '已完成',
      color: 'text-emerald-400',
      bgColor: 'bg-emerald-500/10',
    };
  }
  if (project.status === 'archived') {
    return {
      icon: <FolderOpen size={14} />,
      label: '已归档',
      color: 'text-gray-400',
      bgColor: 'bg-gray-500/10',
    };
  }
  if (project.status === 'active') {
    return {
      icon: <Play size={14} />,
      label: '进行中',
      color: 'text-amber-400',
      bgColor: 'bg-amber-500/10',
    };
  }
  return {
    icon: <Clock size={14} />,
    label: '草稿',
    color: 'text-purple-400',
    bgColor: 'bg-purple-500/10',
  };
}

// 项目卡片接口
interface ProjectItemProps {
  project: ProjectItem;
  onClick: () => void;
  onResume: (e: React.MouseEvent) => void;
  onDelete: (e: React.MouseEvent) => void;
}

function ProjectGridItem({ project, onClick, onResume, onDelete }: ProjectItemProps) {
  const coverImageUrl = convertToStaticPath(project.cover_image_path) || project.cover_image_url;

  return (
    <motion.div
      variants={itemVariants}
      whileHover={{ y: -4 }}
      onClick={onClick}
      className="group cursor-pointer"
    >
      <div className="aspect-[4/3] rounded-xl bg-gradient-to-br from-[#1a1a20] to-[#141418] mb-3 
                    overflow-hidden relative border border-white/5 
                    group-hover:border-purple-500/30 transition-all duration-300
                    shadow-lg group-hover:shadow-purple-500/10">
        {/* 封面图片 */}
        {coverImageUrl ? (
          <img
            src={coverImageUrl}
            alt={project.name}
            className="absolute inset-0 w-full h-full object-cover"
            onError={(e) => {
              // 图片加载失败时隐藏
              (e.target as HTMLImageElement).style.display = 'none';
            }}
          />
        ) : (
          /* 无封面时显示故事概要或统计信息 */
          <div className="absolute inset-0 p-4 pt-10 flex flex-col items-center justify-center gap-2">
            {project.synopsis ? (
              <p className="text-xs text-gray-500 text-center line-clamp-3 leading-relaxed">
                {project.synopsis}
              </p>
            ) : (
              <div className="text-xs text-gray-600 space-y-1 text-center">
                <div className="flex items-center justify-center gap-1">
                  <Users size={10} />
                  <span>{project.character_count} 角色</span>
                </div>
                <div className="flex items-center justify-center gap-1">
                  <BookOpen size={10} />
                  <span>{project.scene_count} 场景</span>
                </div>
                <div className="flex items-center justify-center gap-1">
                  <Film size={10} />
                  <span>{project.shot_count} 分镜</span>
                </div>
              </div>
            )}
          </div>
        )}

        {/* 类型标签 - 右上角精致标签 */}
        {project.genre && (
          <div className="absolute top-2 right-2 px-1.5 py-0.5 rounded 
                          bg-black/40 backdrop-blur-sm">
            <span className="text-[10px] text-white/70">{project.genre}</span>
          </div>
        )}
      </div>

      {/* 标题区域 */}
      <div className="flex items-start gap-2">
        <div className="flex-1 min-w-0">
          <h3 className="text-sm text-gray-200 truncate group-hover:text-white transition-colors font-medium">
            {project.name}
          </h3>
          <p className="text-xs text-gray-600 mt-1 flex items-center gap-1.5">
            <Clock size={10} />
            {formatTime(project.updated_at || '')}
          </p>
        </div>
        {/* 删除按钮 */}
        <motion.button
          whileHover={{ scale: 1.1 }}
          whileTap={{ scale: 0.9 }}
          onClick={onDelete}
          className="flex-shrink-0 p-1.5 text-transparent group-hover:text-red-400/60 
                    hover:!text-red-400 hover:bg-red-500/10 rounded-lg transition-all cursor-pointer"
          title="删除"
        >
          <Trash2 size={14} />
        </motion.button>
      </div>
    </motion.div>
  );
}

// 项目列表项
function ProjectListItem({ project, onClick, onResume, onDelete }: ProjectItemProps) {
  const status = getStatusInfo(project);
  const coverImageUrl = convertToStaticPath(project.cover_image_path) || project.cover_image_url;

  return (
    <motion.div
      variants={itemVariants}
      whileHover={{ x: 4 }}
      onClick={onClick}
      className="flex items-center gap-4 p-4 rounded-xl cursor-pointer group transition-all
                 bg-white/[0.02] hover:bg-white/[0.04] border border-transparent 
                 hover:border-white/5"
    >
      {/* 封面缩略图 / 状态图标 */}
      {coverImageUrl ? (
        <div className="w-11 h-11 rounded-xl overflow-hidden flex-shrink-0 relative border border-white/10">
          <img
            src={coverImageUrl}
            alt={project.name}
            className="w-full h-full object-cover"
            onError={(e) => {
              // 图片加载失败时显示状态图标
              (e.target as HTMLImageElement).parentElement!.innerHTML = `
                <div class="w-full h-full ${status.bgColor} flex items-center justify-center ${status.color}">
                </div>
              `;
            }}
          />
          {/* 状态指示点 */}
          <div className={`absolute bottom-0.5 right-0.5 w-2.5 h-2.5 rounded-full border border-[#0a0a0c] ${project.status === 'completed' ? 'bg-emerald-400' :
            project.status === 'archived' ? 'bg-gray-400' :
              project.status === 'active' ? 'bg-amber-400' : 'bg-purple-400'
            }`} />
        </div>
      ) : (
        <div className={`w-11 h-11 rounded-xl ${status.bgColor} flex items-center justify-center ${status.color} flex-shrink-0`}>
          {status.icon}
        </div>
      )}

      {/* 信息 */}
      <div className="flex-1 min-w-0">
        <h3 className="text-sm text-gray-200 truncate group-hover:text-white transition-colors font-medium">
          {project.name}
        </h3>
        {(project.description || project.synopsis) && (
          <p className="text-xs text-gray-600 truncate mt-1 max-w-lg">
            {project.synopsis || project.description}
          </p>
        )}
        <div className="flex items-center gap-3 text-xs text-gray-600 mt-1.5">
          <span className={`${status.color} font-medium`}>{status.label}</span>
          <span className="text-gray-700">•</span>
          <span className="flex items-center gap-1">
            <Users size={10} />
            {project.character_count}
          </span>
          <span className="flex items-center gap-1">
            <BookOpen size={10} />
            {project.scene_count}
          </span>
          <span className="flex items-center gap-1">
            <Film size={10} />
            {project.shot_count}
          </span>
          <span className="text-gray-700">•</span>
          <span className="flex items-center gap-1">
            <Clock size={10} />
            {formatTime(project.updated_at || '')}
          </span>
        </div>
      </div>

      {/* 类型标签 */}
      {project.genre && (
        <div className="hidden md:block px-2.5 py-1 rounded-full bg-white/5 border border-white/10">
          <span className="text-xs text-gray-400">{project.genre}</span>
        </div>
      )}

      {/* 操作按钮 */}
      <div className="flex items-center gap-2 opacity-0 group-hover:opacity-100 transition-all">
        {project.status === 'draft' && (
          <motion.button
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.95 }}
            onClick={onResume}
            className="p-2 text-purple-400 hover:bg-purple-500/10 rounded-lg transition-all cursor-pointer"
            title="继续编辑"
          >
            <Play size={16} />
          </motion.button>
        )}
        <motion.button
          whileHover={{ scale: 1.1 }}
          whileTap={{ scale: 0.95 }}
          onClick={onDelete}
          className="p-2 text-red-400/60 hover:text-red-400 hover:bg-red-500/10 rounded-lg transition-all cursor-pointer"
          title="删除"
        >
          <Trash2 size={16} />
        </motion.button>
        <ChevronRight size={16} className="text-gray-700" />
      </div>
    </motion.div>
  );
}
