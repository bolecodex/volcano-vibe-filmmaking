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
  MoreHorizontal,
  ChevronRight,
  Droplet,
  Film,
  Download,
  Mic,
  Check,
  ArrowUp,
  ArrowDown,
  BookOpen,
  CheckCircle2,
  AlertCircle,
  Loader2,
  Trash2,
  RefreshCw,
  Settings2
} from 'lucide-react';
import TopBar from '@/components/TopBar';
import StatusBar from '@/components/StatusBar';
import CreateProjectModal from '@/components/CreateProjectModal';
import SettingsModal from '@/components/SettingsModal';
import { api } from '@/services/api';
import type { ExecutionRecordSummary } from '@/types/novelAnalyzer';

// 功能按钮配置
const featureButtons = [
  { icon: BookOpen, label: '小说分析', path: '/novel-analyzer', highlight: true },
  { icon: Droplet, label: '图片去水印' },
  { icon: Film, label: '视频去水印' },
  { icon: Download, label: '视频提取' },
  { icon: Mic, label: 'AI配音' },
];

// 排序选项
type SortField = 'updated_at' | 'created_at' | 'source_file';
type SortOrder = 'asc' | 'desc';

export default function HomePage() {
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState('');
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('list');
  const [executions, setExecutions] = useState<ExecutionRecordSummary[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showSettingsModal, setShowSettingsModal] = useState(false);
  const [showCleanupModal, setShowCleanupModal] = useState(false);
  const [includeCompleted, setIncludeCompleted] = useState(true);
  const [isCleaningUp, setIsCleaningUp] = useState(false);
  const [cleanupDays, setCleanupDays] = useState(7);

  // 下拉菜单状态
  const [showViewMenu, setShowViewMenu] = useState(false);
  const [showSortMenu, setShowSortMenu] = useState(false);
  const [sortField, setSortField] = useState<SortField>('updated_at');
  const [sortOrder, setSortOrder] = useState<SortOrder>('desc');

  // 操作菜单
  const [activeMenuId, setActiveMenuId] = useState<string | null>(null);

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
      setActiveMenuId(null);
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // 加载执行记录列表
  const loadExecutions = useCallback(async () => {
    setIsLoading(true);
    try {
      const result = await api.getCheckpointsList(includeCompleted);
      if (result.success && result.data) {
        setExecutions(result.data);
      } else {
        console.error('加载执行记录失败:', result.message);
        setExecutions([]);
      }
    } catch (error) {
      console.error('加载执行记录失败:', error);
      setExecutions([]);
    } finally {
      setIsLoading(false);
    }
  }, [includeCompleted]);

  useEffect(() => {
    loadExecutions();
  }, [loadExecutions]);

  // 过滤和排序
  const filteredExecutions = executions
    .filter((e) => {
      const fileName = getFileName(e.source_file);
      const query = searchQuery.toLowerCase();
      return fileName.toLowerCase().includes(query) ||
        e.execution_id.toLowerCase().includes(query) ||
        (e.story_title && e.story_title.toLowerCase().includes(query)) ||
        (e.story_summary && e.story_summary.toLowerCase().includes(query));
    })
    .sort((a, b) => {
      let comparison = 0;
      if (sortField === 'updated_at') {
        comparison = new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime();
      } else if (sortField === 'created_at') {
        comparison = new Date(b.created_at).getTime() - new Date(a.created_at).getTime();
      } else if (sortField === 'source_file') {
        comparison = (a.source_file || '').localeCompare(b.source_file || '');
      }
      return sortOrder === 'asc' ? -comparison : comparison;
    });

  // 打开执行记录详情
  const handleOpenExecution = (execution: ExecutionRecordSummary) => {
    navigate(`/execution/${execution.execution_id}`);
  };

  // 恢复执行
  const handleResumeExecution = async (e: React.MouseEvent, execution: ExecutionRecordSummary) => {
    e.stopPropagation();
    try {
      const response = await api.resumeCheckpoint({ execution_id: execution.execution_id });
      if (response.success && response.task_id) {
        navigate(`/novel-analyzer?task_id=${response.task_id}`);
      } else {
        alert(response.message || '恢复失败');
      }
    } catch (error) {
      alert((error as Error).message || '恢复失败');
    }
  };

  // 删除执行记录
  const handleDeleteExecution = async (e: React.MouseEvent, execution: ExecutionRecordSummary) => {
    e.stopPropagation();
    if (!confirm('确定要删除此执行记录吗？')) return;

    try {
      const response = await api.deleteCheckpoint(execution.execution_id);
      if (response.success) {
        loadExecutions();
      } else {
        alert(response.message || '删除失败');
      }
    } catch (error) {
      alert((error as Error).message || '删除失败');
    }
  };

  // 清理旧记录
  const handleCleanup = async () => {
    setIsCleaningUp(true);
    try {
      const response = await api.cleanupCheckpoints({ older_than_days: cleanupDays });
      if (response.success) {
        alert(`已清理 ${response.cleaned_count} 条执行记录`);
        loadExecutions();
      } else {
        alert(response.message || '清理失败');
      }
    } catch (error) {
      alert((error as Error).message || '清理失败');
    } finally {
      setIsCleaningUp(false);
      setShowCleanupModal(false);
    }
  };

  const handleProjectCreated = (projectPath: string) => {
    setShowCreateModal(false);
    navigate(`/workspace?path=${encodeURIComponent(projectPath)}`);
  };

  return (
    <div className="h-full flex flex-col bg-[#1a1a1d] overflow-hidden">
      {/* 顶部导航栏 */}
      <TopBar onSettingsClick={() => setShowSettingsModal(true)} />

      {/* 主内容区 */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* 开始创作按钮 */}
        <div className="px-4 pt-4 pb-6 flex-shrink-0">
          <motion.button
            whileHover={{ scale: 1.005 }}
            whileTap={{ scale: 0.995 }}
            onClick={() => navigate('/novel-analyzer')}
            className="w-full py-10 rounded-xl relative overflow-hidden group"
            style={{
              background: 'linear-gradient(135deg, #0ea5e9 0%, #06b6d4 25%, #14b8a6 50%, #10b981 75%, #22c55e 100%)',
            }}
          >
            <div className="absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-500"
              style={{
                background: 'linear-gradient(135deg, rgba(255,255,255,0.15) 0%, transparent 50%, rgba(255,255,255,0.1) 100%)',
              }} />

            <div className="relative flex items-center justify-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-white/20 backdrop-blur-sm flex items-center justify-center">
                <BookOpen size={20} className="text-white" />
              </div>
              <span className="text-xl font-medium text-white">开始小说分析</span>
            </div>
          </motion.button>
        </div>

        {/* 功能按钮区 */}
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
                               border transition-all duration-200 ${btn.highlight
                    ? 'bg-gradient-to-br from-cyan-500/20 to-emerald-500/20 border-cyan-500/40 group-hover:border-cyan-400/60 group-hover:from-cyan-500/30 group-hover:to-emerald-500/30'
                    : 'bg-[#2a2a2e] border-white/[0.06] group-hover:border-white/[0.15] group-hover:bg-[#333338]'
                  }`}>
                  <btn.icon size={20} className={`transition-colors ${btn.highlight
                      ? 'text-cyan-400 group-hover:text-cyan-300'
                      : 'text-gray-400 group-hover:text-white'
                    }`} />
                </div>
                <span className={`text-xs whitespace-nowrap transition-colors ${btn.highlight
                    ? 'text-cyan-400/80 group-hover:text-cyan-300'
                    : 'text-gray-500 group-hover:text-gray-300'
                  }`}>
                  {btn.label}
                </span>
              </motion.button>
            ))}
          </div>
        </div>

        {/* 执行记录区 */}
        <div className="flex-1 flex flex-col overflow-hidden px-4">
          {/* 标题栏 */}
          <div className="flex items-center justify-between pb-4 flex-shrink-0">
            <div className="flex items-center gap-3">
              <h2 className="text-sm font-medium text-white">分析记录</h2>
              <span className="text-sm text-gray-500">({filteredExecutions.length})</span>
              <label className="flex items-center gap-2 text-xs text-gray-500 ml-2">
                <input
                  type="checkbox"
                  checked={includeCompleted}
                  onChange={(e) => setIncludeCompleted(e.target.checked)}
                  className="w-3 h-3 rounded bg-white/10 border-white/20 text-cyan-400"
                />
                包含已完成
              </label>
            </div>

            {/* 工具栏 */}
            <div className="flex items-center gap-2">
              {/* 搜索框 */}
              <div className="relative">
                <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 text-gray-500" size={12} />
                <input
                  type="text"
                  placeholder="搜索文件名或ID"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-40 pl-7 pr-2 py-1.5 bg-[#28282c] rounded-md
                            text-xs text-gray-300 placeholder:text-gray-600 
                            focus:outline-none focus:bg-[#2e2e32] transition-all"
                />
              </div>

              {/* 刷新按钮 */}
              <button
                onClick={loadExecutions}
                className="p-1.5 text-gray-400 hover:text-white transition-all"
                title="刷新"
              >
                <RefreshCw size={14} />
              </button>

              {/* 视图切换下拉 */}
              <div className="relative" ref={viewMenuRef}>
                <button
                  onClick={() => { setShowViewMenu(!showViewMenu); setShowSortMenu(false); }}
                  className="flex items-center gap-1 px-2 py-1.5 text-gray-400 hover:text-white transition-all"
                >
                  {viewMode === 'grid' ? <Grid3X3 size={16} /> : <List size={16} />}
                  <svg width="8" height="8" viewBox="0 0 8 8" fill="currentColor">
                    <path d="M4 6L1 2h6L4 6z" />
                  </svg>
                </button>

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
                  {sortOrder === 'desc' ? <ArrowDown size={16} /> : <ArrowUp size={16} />}
                  <svg width="8" height="8" viewBox="0 0 8 8" fill="currentColor">
                    <path d="M4 6L1 2h6L4 6z" />
                  </svg>
                </button>

                <AnimatePresence>
                  {showSortMenu && (
                    <motion.div
                      initial={{ opacity: 0, y: -5 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -5 }}
                      className="absolute top-full right-0 mt-1 w-32 bg-[#2a2a2e] rounded-lg shadow-xl 
                                border border-white/[0.08] overflow-hidden z-50"
                    >
                      <button
                        onClick={() => setSortField('updated_at')}
                        className="w-full flex items-center gap-2 px-3 py-2 text-xs text-left hover:bg-white/[0.06] transition-colors"
                      >
                        <span className="w-4">
                          {sortField === 'updated_at' && <Check size={12} className="text-cyan-400" />}
                        </span>
                        <span className={sortField === 'updated_at' ? 'text-cyan-400' : 'text-gray-300'}>更新时间</span>
                      </button>
                      <button
                        onClick={() => setSortField('created_at')}
                        className="w-full flex items-center gap-2 px-3 py-2 text-xs text-left hover:bg-white/[0.06] transition-colors"
                      >
                        <span className="w-4">
                          {sortField === 'created_at' && <Check size={12} className="text-cyan-400" />}
                        </span>
                        <span className={sortField === 'created_at' ? 'text-cyan-400' : 'text-gray-300'}>创建时间</span>
                      </button>
                      <button
                        onClick={() => setSortField('source_file')}
                        className="w-full flex items-center gap-2 px-3 py-2 text-xs text-left hover:bg-white/[0.06] transition-colors"
                      >
                        <span className="w-4">
                          {sortField === 'source_file' && <Check size={12} className="text-cyan-400" />}
                        </span>
                        <span className={sortField === 'source_file' ? 'text-cyan-400' : 'text-gray-300'}>文件名称</span>
                      </button>

                      <div className="h-px bg-white/[0.08] my-1" />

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

              {/* 清理按钮 */}
              <button
                onClick={() => setShowCleanupModal(true)}
                className="flex items-center gap-1.5 px-2 py-1.5 text-xs text-gray-400 hover:text-white transition-all"
                title="清理旧记录"
              >
                <Settings2 size={14} />
                <span>清理</span>
              </button>
            </div>
          </div>

          {/* 记录滚动区域 */}
          <div className="flex-1 overflow-hidden relative">
            <div className="absolute top-0 left-0 right-0 h-8 bg-gradient-to-b from-[#1a1a1d] to-transparent z-10 pointer-events-none" />

            <div className="h-full overflow-y-auto custom-scrollbar pt-2">
              {isLoading ? (
                <div className="flex items-center justify-center py-24">
                  <div className="w-8 h-8 border-2 border-cyan-500/30 border-t-cyan-500 rounded-full animate-spin" />
                </div>
              ) : filteredExecutions.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-24">
                  <div className="w-20 h-20 rounded-2xl bg-[#222225] flex items-center justify-center mb-5">
                    <FolderOpen size={32} className="text-gray-600" />
                  </div>
                  <p className="text-gray-500 text-sm">
                    {searchQuery ? '没有找到匹配的记录' : '暂无分析记录，开始分析吧'}
                  </p>
                  <button
                    onClick={() => navigate('/novel-analyzer')}
                    className="mt-4 px-4 py-2 bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-400 text-sm rounded-lg transition-all"
                  >
                    开始分析
                  </button>
                </div>
              ) : viewMode === 'grid' ? (
                <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-3 pb-4">
                  {filteredExecutions.map((execution) => (
                    <ExecutionGridItem
                      key={execution.execution_id}
                      execution={execution}
                      onClick={() => handleOpenExecution(execution)}
                      onResume={(e) => handleResumeExecution(e, execution)}
                      onDelete={(e) => handleDeleteExecution(e, execution)}
                    />
                  ))}
                </div>
              ) : (
                <div className="space-y-2 pb-4">
                  {filteredExecutions.map((execution) => (
                    <ExecutionListItem
                      key={execution.execution_id}
                      execution={execution}
                      onClick={() => handleOpenExecution(execution)}
                      onResume={(e) => handleResumeExecution(e, execution)}
                      onDelete={(e) => handleDeleteExecution(e, execution)}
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
            draftsPath=""
          />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {showSettingsModal && (
          <SettingsModal
            onClose={() => setShowSettingsModal(false)}
            onSave={() => setShowSettingsModal(false)}
            currentPath=""
          />
        )}
      </AnimatePresence>

      {/* 清理弹窗 */}
      <AnimatePresence>
        {showCleanupModal && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50"
            onClick={() => setShowCleanupModal(false)}
          >
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="bg-[#1e1e22] border border-white/10 rounded-2xl p-6 max-w-md mx-4"
              onClick={(e) => e.stopPropagation()}
            >
              <h3 className="text-lg font-bold text-white mb-4">清理旧记录</h3>
              <p className="text-white/50 text-sm mb-4">
                删除指定天数前已完成的执行记录，释放存储空间。
              </p>
              <div className="flex items-center gap-3 mb-6">
                <span className="text-white/70 text-sm">清理</span>
                <input
                  type="number"
                  value={cleanupDays}
                  onChange={(e) => setCleanupDays(parseInt(e.target.value) || 7)}
                  min={1}
                  className="w-20 px-3 py-2 bg-white/10 border border-white/20 rounded-lg text-white text-center"
                />
                <span className="text-white/70 text-sm">天前的记录</span>
              </div>
              <div className="flex gap-3 justify-end">
                <button
                  onClick={() => setShowCleanupModal(false)}
                  className="px-4 py-2 bg-white/10 hover:bg-white/20 text-white text-sm rounded-lg transition-all"
                >
                  取消
                </button>
                <button
                  onClick={handleCleanup}
                  disabled={isCleaningUp}
                  className="px-4 py-2 bg-cyan-500 hover:bg-cyan-400 text-white text-sm rounded-lg 
                           transition-all disabled:opacity-50 flex items-center gap-2"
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

// 获取状态信息
function getStatusInfo(execution: ExecutionRecordSummary): {
  icon: React.ReactNode;
  label: string;
  color: string;
} {
  if (execution.is_completed) {
    return {
      icon: <CheckCircle2 size={14} />,
      label: '已完成',
      color: 'text-emerald-400',
    };
  }
  if (execution.error) {
    return {
      icon: <AlertCircle size={14} />,
      label: '失败',
      color: 'text-red-400',
    };
  }
  return {
    icon: <Clock size={14} />,
    label: '进行中',
    color: 'text-amber-400',
  };
}

// 执行记录网格项
interface ExecutionItemProps {
  execution: ExecutionRecordSummary;
  onClick: () => void;
  onResume: (e: React.MouseEvent) => void;
  onDelete: (e: React.MouseEvent) => void;
}

function ExecutionGridItem({ execution, onClick, onResume, onDelete }: ExecutionItemProps) {
  const status = getStatusInfo(execution);
  const fileName = getFileName(execution.source_file);
  // 优先显示故事标题，如果没有则显示文件名
  const displayTitle = execution.story_title || fileName;

  return (
    <motion.div
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      onClick={onClick}
      className="group cursor-pointer"
    >
      <div className="aspect-[4/3] rounded-lg bg-gradient-to-br from-slate-800 to-slate-900 mb-2 overflow-hidden relative
                    border border-white/[0.06] group-hover:border-cyan-500/30 transition-all">
        {/* 状态图标 */}
        <div className={`absolute top-2 right-2 flex items-center gap-1 px-2 py-1 rounded-full 
                        bg-black/40 backdrop-blur-sm ${status.color}`}>
          {status.icon}
        </div>

        {/* 故事概要（如果有） */}
        {execution.story_summary && (
          <div className="absolute inset-0 p-3 flex items-center justify-center">
            <p className="text-[10px] text-gray-400 text-center line-clamp-3 leading-relaxed">
              {execution.story_summary}
            </p>
          </div>
        )}

        {/* 阶段进度 */}
        <div className="absolute bottom-2 left-2 right-2">
          <div className="flex gap-1">
            {['phase1', 'phase2', 'phase3', 'phase4'].map((phase) => (
              <div
                key={phase}
                className={`h-1 flex-1 rounded-full ${
                  execution.completed_phases.includes(phase)
                    ? 'bg-emerald-400'
                    : execution.current_phase === phase
                    ? 'bg-amber-400'
                    : 'bg-white/10'
                }`}
              />
            ))}
          </div>
        </div>

        {/* 悬浮操作 */}
        <div className="absolute inset-0 bg-black/40 opacity-0 group-hover:opacity-100 
                       flex items-center justify-center gap-2 transition-all">
          {!execution.is_completed && !execution.error && (
            <button
              onClick={onResume}
              className="p-2 bg-cyan-500 hover:bg-cyan-400 text-white rounded-full transition-all"
              title="恢复执行"
            >
              <Play size={16} />
            </button>
          )}
          <button
            onClick={onDelete}
            className="p-2 bg-red-500/80 hover:bg-red-500 text-white rounded-full transition-all"
            title="删除"
          >
            <Trash2 size={16} />
          </button>
        </div>
      </div>

      <div>
        <h3 className="text-xs text-gray-300 truncate group-hover:text-white transition-colors">
          {displayTitle}
        </h3>
        <p className="text-[10px] text-gray-600 mt-0.5">
          {formatTime(execution.updated_at)}
        </p>
      </div>
    </motion.div>
  );
}

// 执行记录列表项
function ExecutionListItem({ execution, onClick, onResume, onDelete }: ExecutionItemProps) {
  const status = getStatusInfo(execution);
  const fileName = getFileName(execution.source_file);
  // 优先显示故事标题，如果没有则显示文件名
  const displayTitle = execution.story_title || fileName;

  return (
    <motion.div
      whileHover={{ backgroundColor: 'rgba(255,255,255,0.02)' }}
      onClick={onClick}
      className="flex items-center gap-4 p-3 rounded-lg cursor-pointer group transition-all
                 border border-transparent hover:border-white/[0.06]"
    >
      {/* 状态图标 */}
      <div className={`w-10 h-10 rounded-lg bg-white/[0.03] flex items-center justify-center ${status.color}`}>
        {status.icon}
      </div>

      {/* 信息 */}
      <div className="flex-1 min-w-0">
        <h3 className="text-sm text-gray-300 truncate group-hover:text-white transition-colors">
          {displayTitle}
        </h3>
        {/* 显示故事概要（如果有） */}
        {execution.story_summary && (
          <p className="text-xs text-gray-500 truncate mt-0.5 max-w-md">
            {execution.story_summary}
          </p>
        )}
        <div className="flex items-center gap-3 text-[11px] text-gray-600 mt-1">
          <span className={status.color}>{status.label}</span>
          <span>•</span>
          <span>{execution.completed_phases.length}/4 阶段</span>
          <span>•</span>
          <span className="flex items-center gap-1">
            <Clock size={10} />
            {formatTime(execution.updated_at)}
          </span>
        </div>
      </div>

      {/* 阶段进度条 */}
      <div className="hidden md:flex gap-1 w-24">
        {['phase1', 'phase2', 'phase3', 'phase4'].map((phase) => (
          <div
            key={phase}
            className={`h-1.5 flex-1 rounded-full ${
              execution.completed_phases.includes(phase)
                ? 'bg-emerald-400'
                : execution.current_phase === phase
                ? 'bg-amber-400'
                : 'bg-white/10'
            }`}
          />
        ))}
      </div>

      {/* 操作按钮 */}
      <div className="flex items-center gap-2 opacity-0 group-hover:opacity-100 transition-all">
        {!execution.is_completed && !execution.error && (
          <button
            onClick={onResume}
            className="p-2 text-cyan-400 hover:bg-cyan-500/20 rounded-lg transition-all"
            title="恢复执行"
          >
            <Play size={14} />
          </button>
        )}
        <button
          onClick={onDelete}
          className="p-2 text-red-400/70 hover:text-red-400 hover:bg-red-500/10 rounded-lg transition-all"
          title="删除"
        >
          <Trash2 size={14} />
        </button>
        <ChevronRight size={14} className="text-gray-600" />
      </div>
    </motion.div>
  );
}
