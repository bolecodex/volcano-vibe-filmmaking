import { useState, useEffect, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  Search, 
  Grid3X3, 
  List, 
  FolderInput, 
  Play,
  FolderOpen,
  Clock,
  MoreHorizontal,
  ChevronRight,
  Droplet,
  Film,
  Download,
  Mic,
  Check,
  ArrowUp,
  ArrowDown,
  BookOpen
} from 'lucide-react';
import TopBar from '@/components/TopBar';
import StatusBar from '@/components/StatusBar';
import CreateProjectModal from '@/components/CreateProjectModal';
import SettingsModal from '@/components/SettingsModal';
import type { ProjectInfo } from '@/types/project';
import { api } from '@/services/api';

// 草稿项类型
interface DraftItem {
  id: string;
  name: string;
  thumbnail?: string;
  size: string;
  duration: string;
  createdAt: Date;
  path: string;
}

// 功能按钮配置
const featureButtons = [
  { icon: BookOpen, label: '小说分析', path: '/novel-analyzer', highlight: true },
  { icon: Droplet, label: '图片去水印' },
  { icon: Film, label: '视频去水印' },
  { icon: Download, label: '视频提取' },
  { icon: Mic, label: 'AI配音' },
];

// 排序选项
type SortField = 'updatedAt' | 'createdAt' | 'name' | 'size';
type SortOrder = 'asc' | 'desc';

export default function HomePage() {
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState('');
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');
  const [drafts, setDrafts] = useState<DraftItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showSettingsModal, setShowSettingsModal] = useState(false);
  const [draftsPath, setDraftsPath] = useState<string>('');
  
  // 下拉菜单状态
  const [showViewMenu, setShowViewMenu] = useState(false);
  const [showSortMenu, setShowSortMenu] = useState(false);
  const [sortField, setSortField] = useState<SortField>('updatedAt');
  const [sortOrder, setSortOrder] = useState<SortOrder>('desc');
  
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

  // 加载草稿列表
  const loadDrafts = useCallback(async () => {
    setIsLoading(true);
    try {
      const result = await api.getRecentProjects(50);
      const projects = result.projects || [];
      
      const draftItems: DraftItem[] = projects.map((p: ProjectInfo, index: number) => ({
        id: `draft-${index}`,
        name: p.name,
        thumbnail: undefined,
        size: '0M',
        duration: '00:00',
        createdAt: new Date(p.created_at || Date.now()),
        path: p.path,
      }));
      
      setDrafts(draftItems);
    } catch (error) {
      console.error('加载草稿失败:', error);
      setDrafts([]);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDrafts();
    const savedPath = localStorage.getItem('draftsPath');
    if (savedPath) {
      setDraftsPath(savedPath);
    }
  }, [loadDrafts]);

  const filteredDrafts = drafts.filter((d) =>
    d.name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const handleOpenDraft = async (draft: DraftItem) => {
    try {
      const result = await api.openProject(draft.path);
      if (result.success) {
        navigate(`/workspace?path=${encodeURIComponent(draft.path)}`);
      } else {
        alert(`打开项目失败: ${result.message}`);
      }
    } catch (error) {
      console.error('打开项目失败:', error);
      alert('打开项目失败，请检查后端服务是否运行');
    }
  };

  const handleProjectCreated = (projectPath: string) => {
    setShowCreateModal(false);
    navigate(`/workspace?path=${encodeURIComponent(projectPath)}`);
  };

  const handleSaveSettings = (newPath: string) => {
    setDraftsPath(newPath);
    localStorage.setItem('draftsPath', newPath);
    setShowSettingsModal(false);
    loadDrafts();
  };

  return (
    <div className="h-full flex flex-col bg-[#1a1a1d] overflow-hidden">
      {/* 顶部导航栏 */}
      <TopBar onSettingsClick={() => setShowSettingsModal(true)} />
      
      {/* 主内容区 */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* 开始创作按钮 - 高度增加三分之一 */}
        <div className="px-4 pt-4 pb-6 flex-shrink-0">
          <motion.button
            whileHover={{ scale: 1.005 }}
            whileTap={{ scale: 0.995 }}
            onClick={() => setShowCreateModal(true)}
            className="w-full py-10 rounded-xl relative overflow-hidden group"
            style={{
              background: 'linear-gradient(135deg, #6366f1 0%, #8b5cf6 25%, #a855f7 50%, #d946ef 75%, #ec4899 100%)',
            }}
          >
            <div className="absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-500"
                 style={{
                   background: 'linear-gradient(135deg, rgba(255,255,255,0.15) 0%, transparent 50%, rgba(255,255,255,0.1) 100%)',
                 }} />
            
            <div className="relative flex items-center justify-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-white/20 backdrop-blur-sm flex items-center justify-center">
                <Play size={20} className="text-white ml-0.5" fill="white" fillOpacity={0.9} />
              </div>
              <span className="text-xl font-medium text-white">开始创作</span>
            </div>
          </motion.button>
        </div>

        {/* 功能按钮区 - 左对齐，无展开按钮 */}
        <div className="px-4 pb-6 flex-shrink-0">
          <div className="flex items-center gap-8">
            {featureButtons.map((btn, index) => (
              <motion.button
                key={index}
                whileHover={{ scale: 1.05, y: -2 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => btn.path && navigate(btn.path)}
                className="flex flex-col items-center gap-2 group"
              >
                <div className={`w-12 h-12 rounded-full flex items-center justify-center
                               border transition-all duration-200 ${
                                 btn.highlight 
                                   ? 'bg-gradient-to-br from-cyan-500/20 to-purple-500/20 border-cyan-500/40 group-hover:border-cyan-400/60 group-hover:from-cyan-500/30 group-hover:to-purple-500/30' 
                                   : 'bg-[#2a2a2e] border-white/[0.06] group-hover:border-white/[0.15] group-hover:bg-[#333338]'
                               }`}>
                  <btn.icon size={20} className={`transition-colors ${
                    btn.highlight 
                      ? 'text-cyan-400 group-hover:text-cyan-300' 
                      : 'text-gray-400 group-hover:text-white'
                  }`} />
                </div>
                <span className={`text-xs whitespace-nowrap transition-colors ${
                  btn.highlight 
                    ? 'text-cyan-400/80 group-hover:text-cyan-300' 
                    : 'text-gray-500 group-hover:text-gray-300'
                }`}>
                  {btn.label}
                </span>
              </motion.button>
            ))}
          </div>
        </div>

        {/* 本地草稿区 */}
        <div className="flex-1 flex flex-col overflow-hidden px-4">
          {/* 标题栏 */}
          <div className="flex items-center justify-between pb-4 flex-shrink-0">
            <div className="flex items-center gap-1">
              <h2 className="text-sm font-medium text-white">本地草稿</h2>
              <span className="text-sm text-gray-500">({filteredDrafts.length})</span>
            </div>
            
            {/* 工具栏 */}
            <div className="flex items-center gap-2">
              {/* 搜索框 - 更小 */}
              <div className="relative">
                <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 text-gray-500" size={12} />
                <input
                  type="text"
                  placeholder="搜索草稿名称"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-36 pl-7 pr-2 py-1.5 bg-[#28282c] rounded-md
                            text-xs text-gray-300 placeholder:text-gray-600 
                            focus:outline-none focus:bg-[#2e2e32] transition-all"
                />
              </div>

              {/* 视图切换下拉 */}
              <div className="relative" ref={viewMenuRef}>
                <button
                  onClick={() => { setShowViewMenu(!showViewMenu); setShowSortMenu(false); }}
                  className="flex items-center gap-1 px-2 py-1.5 text-gray-400 hover:text-white transition-all"
                >
                  <Grid3X3 size={16} />
                  <svg width="8" height="8" viewBox="0 0 8 8" fill="currentColor">
                    <path d="M4 6L1 2h6L4 6z" />
                  </svg>
                </button>
                
                {/* 视图菜单 */}
                <AnimatePresence>
                  {showViewMenu && (
                    <motion.div
                      initial={{ opacity: 0, y: -5 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -5 }}
                      className="absolute top-full right-0 mt-1 w-28 bg-[#2a2a2e] rounded-lg shadow-xl 
                                border border-white/[0.08] overflow-hidden z-50"
                    >
                      <button
                        onClick={() => { setViewMode('grid'); setShowViewMenu(false); }}
                        className="w-full flex items-center gap-2 px-3 py-2 text-xs text-left hover:bg-white/[0.06] transition-colors"
                      >
                        <span className="w-4">
                          {viewMode === 'grid' && <Check size={12} className="text-cyan-400" />}
                        </span>
                        <span className={viewMode === 'grid' ? 'text-cyan-400' : 'text-gray-300'}>宫格</span>
                      </button>
                      <button
                        onClick={() => { setViewMode('list'); setShowViewMenu(false); }}
                        className="w-full flex items-center gap-2 px-3 py-2 text-xs text-left hover:bg-white/[0.06] transition-colors"
                      >
                        <span className="w-4">
                          {viewMode === 'list' && <Check size={12} className="text-cyan-400" />}
                        </span>
                        <span className={viewMode === 'list' ? 'text-cyan-400' : 'text-gray-300'}>列表</span>
                      </button>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>

              {/* 排序下拉 */}
              <div className="relative" ref={sortMenuRef}>
                <button
                  onClick={() => { setShowSortMenu(!showSortMenu); setShowViewMenu(false); }}
                  className="flex items-center gap-1 px-2 py-1.5 text-gray-400 hover:text-white transition-all"
                >
                  <List size={16} />
                  <svg width="8" height="8" viewBox="0 0 8 8" fill="currentColor">
                    <path d="M4 6L1 2h6L4 6z" />
                  </svg>
                </button>
                
                {/* 排序菜单 */}
                <AnimatePresence>
                  {showSortMenu && (
                    <motion.div
                      initial={{ opacity: 0, y: -5 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -5 }}
                      className="absolute top-full right-0 mt-1 w-32 bg-[#2a2a2e] rounded-lg shadow-xl 
                                border border-white/[0.08] overflow-hidden z-50"
                    >
                      {/* 排序字段 */}
                      <button
                        onClick={() => setSortField('updatedAt')}
                        className="w-full flex items-center gap-2 px-3 py-2 text-xs text-left hover:bg-white/[0.06] transition-colors"
                      >
                        <span className="w-4">
                          {sortField === 'updatedAt' && <Check size={12} className="text-cyan-400" />}
                        </span>
                        <span className={sortField === 'updatedAt' ? 'text-cyan-400' : 'text-gray-300'}>修改时间</span>
                      </button>
                      <button
                        onClick={() => setSortField('createdAt')}
                        className="w-full flex items-center gap-2 px-3 py-2 text-xs text-left hover:bg-white/[0.06] transition-colors"
                      >
                        <span className="w-4">
                          {sortField === 'createdAt' && <Check size={12} className="text-cyan-400" />}
                        </span>
                        <span className={sortField === 'createdAt' ? 'text-cyan-400' : 'text-gray-300'}>创建时间</span>
                      </button>
                      <button
                        onClick={() => setSortField('name')}
                        className="w-full flex items-center gap-2 px-3 py-2 text-xs text-left hover:bg-white/[0.06] transition-colors"
                      >
                        <span className="w-4">
                          {sortField === 'name' && <Check size={12} className="text-cyan-400" />}
                        </span>
                        <span className={sortField === 'name' ? 'text-cyan-400' : 'text-gray-300'}>文件名称</span>
                      </button>
                      <button
                        onClick={() => setSortField('size')}
                        className="w-full flex items-center gap-2 px-3 py-2 text-xs text-left hover:bg-white/[0.06] transition-colors"
                      >
                        <span className="w-4">
                          {sortField === 'size' && <Check size={12} className="text-cyan-400" />}
                        </span>
                        <span className={sortField === 'size' ? 'text-cyan-400' : 'text-gray-300'}>文件大小</span>
                      </button>
                      
                      {/* 分隔线 */}
                      <div className="h-px bg-white/[0.08] my-1" />
                      
                      {/* 排序方向 */}
                      <button
                        onClick={() => setSortOrder('asc')}
                        className="w-full flex items-center gap-2 px-3 py-2 text-xs text-left hover:bg-white/[0.06] transition-colors"
                      >
                        <span className="w-4">
                          {sortOrder === 'asc' && <Check size={12} className="text-cyan-400" />}
                        </span>
                        <ArrowUp size={12} className={sortOrder === 'asc' ? 'text-cyan-400' : 'text-gray-500'} />
                        <span className={sortOrder === 'asc' ? 'text-cyan-400' : 'text-gray-300'}>升序</span>
                      </button>
                      <button
                        onClick={() => setSortOrder('desc')}
                        className="w-full flex items-center gap-2 px-3 py-2 text-xs text-left hover:bg-white/[0.06] transition-colors"
                      >
                        <span className="w-4">
                          {sortOrder === 'desc' && <Check size={12} className="text-cyan-400" />}
                        </span>
                        <ArrowDown size={12} className={sortOrder === 'desc' ? 'text-cyan-400' : 'text-gray-500'} />
                        <span className={sortOrder === 'desc' ? 'text-cyan-400' : 'text-gray-300'}>降序</span>
                      </button>
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>

              {/* 导入工程 */}
              <button className="flex items-center gap-1.5 px-2 py-1.5 text-xs text-gray-400 
                                hover:text-white transition-all">
                <FolderInput size={14} />
                <span>导入工程</span>
              </button>
            </div>
          </div>

          {/* 草稿滚动区域 */}
          <div className="flex-1 overflow-hidden relative">
            {/* 顶部阴影遮罩 */}
            <div className="absolute top-0 left-0 right-0 h-8 bg-gradient-to-b from-[#1a1a1d] to-transparent z-10 pointer-events-none" />
            
            {/* 草稿内容 */}
            <div className="h-full overflow-y-auto custom-scrollbar pt-2">
              {isLoading ? (
                <div className="flex items-center justify-center py-24">
                  <div className="w-8 h-8 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin" />
                </div>
              ) : filteredDrafts.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-24">
                  <div className="w-20 h-20 rounded-2xl bg-[#222225] flex items-center justify-center mb-5">
                    <FolderOpen size={32} className="text-gray-600" />
                  </div>
                  <p className="text-gray-500 text-sm">
                    {searchQuery ? '没有找到匹配的草稿' : '草稿会自动保存，开始创作吧'}
                  </p>
                </div>
              ) : viewMode === 'grid' ? (
                <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 lg:grid-cols-8 xl:grid-cols-10 gap-3 pb-4">
                  {filteredDrafts.map((draft) => (
                    <DraftGridItem 
                      key={draft.id} 
                      draft={draft} 
                      onClick={() => handleOpenDraft(draft)} 
                    />
                  ))}
                </div>
              ) : (
                <div className="space-y-2 pb-4">
                  {filteredDrafts.map((draft) => (
                    <DraftListItem 
                      key={draft.id} 
                      draft={draft} 
                      onClick={() => handleOpenDraft(draft)} 
                    />
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* 底部状态栏 */}
      <StatusBar />

      {/* 弹窗 */}
      <AnimatePresence>
        {showCreateModal && (
          <CreateProjectModal 
            onClose={() => setShowCreateModal(false)} 
            onSuccess={handleProjectCreated}
            draftsPath={draftsPath}
          />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {showSettingsModal && (
          <SettingsModal 
            onClose={() => setShowSettingsModal(false)}
            onSave={handleSaveSettings}
            currentPath={draftsPath}
          />
        )}
      </AnimatePresence>
    </div>
  );
}

// 草稿网格项
function DraftGridItem({ draft, onClick }: { draft: DraftItem; onClick: () => void }) {
  return (
    <motion.div
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      onClick={onClick}
      className="group cursor-pointer"
    >
      <div className="aspect-[4/3] rounded-lg bg-black mb-2 overflow-hidden relative
                    group-hover:ring-1 group-hover:ring-white/20 transition-all">
        {draft.thumbnail && (
          <img src={draft.thumbnail} alt={draft.name} className="w-full h-full object-cover" />
        )}
        <div className="absolute inset-0 bg-black/40 opacity-0 group-hover:opacity-100 
                       flex items-center justify-center transition-all">
          <div className="w-10 h-10 rounded-full bg-white/20 backdrop-blur-sm flex items-center justify-center">
            <Play size={18} className="text-white ml-0.5" fill="white" />
          </div>
        </div>
      </div>
      
      <div>
        <h3 className="text-xs text-gray-300 truncate group-hover:text-white transition-colors">
          {draft.name}
        </h3>
        <p className="text-[10px] text-gray-600 mt-0.5">
          {draft.size} | {draft.duration}
        </p>
      </div>
    </motion.div>
  );
}

// 草稿列表项
function DraftListItem({ draft, onClick }: { draft: DraftItem; onClick: () => void }) {
  const formatDate = (date: Date) => {
    return date.toLocaleDateString('zh-CN', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  };

  return (
    <motion.div
      whileHover={{ backgroundColor: 'rgba(255,255,255,0.02)' }}
      onClick={onClick}
      className="flex items-center gap-4 p-3 rounded-lg cursor-pointer group transition-all"
    >
      <div className="w-20 h-12 rounded-md bg-black overflow-hidden flex-shrink-0">
        {draft.thumbnail && (
          <img src={draft.thumbnail} alt={draft.name} className="w-full h-full object-cover" />
        )}
      </div>
      
      <div className="flex-1 min-w-0">
        <h3 className="text-sm text-gray-300 truncate group-hover:text-white transition-colors">
          {draft.name}
        </h3>
        <div className="flex items-center gap-3 text-[11px] text-gray-600 mt-1">
          <span>{draft.size}</span>
          <span>{draft.duration}</span>
          <span className="flex items-center gap-1">
            <Clock size={10} />
            {formatDate(draft.createdAt)}
          </span>
        </div>
      </div>
      
      <div className="flex items-center gap-2 opacity-0 group-hover:opacity-100 transition-all">
        <button className="p-2 text-gray-600 hover:text-gray-400 rounded-lg hover:bg-white/[0.04]">
          <MoreHorizontal size={14} />
        </button>
        <ChevronRight size={14} className="text-gray-600" />
      </div>
    </motion.div>
  );
}
