import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
    Search,
    ChevronLeft,
    Filter,
    Image as ImageIcon,
    MapPin,
    Loader2,
    RefreshCw,
    ChevronRight,
    X,
    ChevronDown,
    LayoutGrid,
    Sun,
    Moon,
    Cloud,
    CloudRain,
    Wind,
    Check,
    Trash2,
    AlertTriangle,
    Plus,
    Bot,
    Sparkles,
    Pencil,
    Images,
} from 'lucide-react';
import { api } from '@/services/api';
import type {
    PublicSceneItem,
    PublicLibraryStatsResponse,
} from '@/types/novelAnalyzer';
import { getImageUrl as getImageUrlUtil } from '@/utils/imageUrl';
import PublicLibraryAddModal from '@/components/PublicLibraryAddModal';
import PublicLibraryAgentPanel from '@/components/PublicLibraryAgentPanel';
import PublicLibraryGalleryModal from '@/components/PublicLibraryGalleryModal';
import { usePublicSceneAgent } from '@/contexts/PublicLibraryAgentContext';

// 将路径转换为完整 URL（使用统一的工具函数）
const getImageUrl = (path: string | null | undefined): string | null => {
    return getImageUrlUtil(path, path);
};

// 场景分类配置
const sceneCategories = [
    { value: 'indoor', label: '室内' },
    { value: 'outdoor', label: '室外' },
    { value: 'urban', label: '都市' },
    { value: 'nature', label: '自然' },
    { value: 'fantasy', label: '幻想' },
];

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

export default function SceneLibraryPage() {
    const navigate = useNavigate();

    // 状态
    const [scenes, setScenes] = useState<PublicSceneItem[]>([]);
    const [stats, setStats] = useState<PublicLibraryStatsResponse | null>(null);
    const [isLoading, setIsLoading] = useState(true);
    const [total, setTotal] = useState(0);
    const [page, setPage] = useState(1);
    const pageSize = 24;

    // 筛选状态
    const [searchQuery, setSearchQuery] = useState('');
    const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
    const [selectedLocation, setSelectedLocation] = useState<string | null>(null);
    const [selectedTime, setSelectedTime] = useState<string | null>(null);
    const [selectedWeather, setSelectedWeather] = useState<string | null>(null);

    // 下拉菜单状态
    const [showCategoryFilter, setShowCategoryFilter] = useState(false);
    const [showLocationFilter, setShowLocationFilter] = useState(false);
    const [showTimeFilter, setShowTimeFilter] = useState(false);
    const [showWeatherFilter, setShowWeatherFilter] = useState(false);

    // 详情弹窗
    const [selectedScene, setSelectedScene] = useState<PublicSceneItem | null>(null);

    // 图集弹窗
    const [galleryScene, setGalleryScene] = useState<PublicSceneItem | null>(null);

    // 删除确认状态
    const [deleteConfirm, setDeleteConfirm] = useState<{ id: number; name: string; isBuiltin: boolean } | null>(null);
    const [isDeleting, setIsDeleting] = useState(false);
    const [deleteResult, setDeleteResult] = useState<{ success: boolean; message: string } | null>(null);

    // 添加弹窗
    const [showAddModal, setShowAddModal] = useState(false);

    // 图片生成状态
    const [generatingIds, setGeneratingIds] = useState<Set<number>>(new Set());

    // 智能体助手状态
    const [isChatCollapsed, setIsChatCollapsed] = useState(true);
    const [isChatMaximized, setIsChatMaximized] = useState(false);
    const sceneAgent = usePublicSceneAgent();

    // 生成图片
    const handleGenerateImage = async (sceneId: number) => {
        setGeneratingIds(prev => new Set(prev).add(sceneId));
        try {
            const result = await api.generatePublicSceneImage(sceneId);
            if (result.success) {
                setDeleteResult({ success: true, message: '图片生成任务已提交' });
            } else {
                setDeleteResult({ success: false, message: result.message || '生成失败' });
            }
        } catch (error: unknown) {
            setDeleteResult({ success: false, message: error instanceof Error ? error.message : '生成失败' });
        } finally {
            setGeneratingIds(prev => { const s = new Set(prev); s.delete(sceneId); return s; });
            setTimeout(() => setDeleteResult(null), 3000);
            loadData();
        }
    };

    // 加载数据
    const loadData = useCallback(async () => {
        setIsLoading(true);
        try {
            const [scenesResult, statsResult] = await Promise.all([
                api.getPublicSceneLibrary({
                    page,
                    page_size: pageSize,
                    search: searchQuery || undefined,
                    category: selectedCategory ?? undefined,
                    location: selectedLocation ?? undefined,
                    time_of_day: selectedTime ?? undefined,
                    weather: selectedWeather ?? undefined,
                }),
                api.getPublicLibraryStats(),
            ]);

            if (scenesResult.success) {
                setScenes(scenesResult.scenes);
                setTotal(scenesResult.total);
            }
            if (statsResult.success) {
                setStats(statsResult);
            }
        } catch (error) {
            console.error('加载场景库失败:', error);
        } finally {
            setIsLoading(false);
        }
    }, [page, searchQuery, selectedCategory, selectedLocation, selectedTime, selectedWeather]);

    useEffect(() => {
        loadData();
    }, [loadData]);

    // 重置筛选时回到第一页
    useEffect(() => {
        setPage(1);
    }, [searchQuery, selectedCategory, selectedLocation, selectedTime, selectedWeather]);

    // 总页数
    const totalPages = Math.ceil(total / pageSize);

    // 清除所有筛选
    const clearFilters = () => {
        setSearchQuery('');
        setSelectedCategory(null);
        setSelectedLocation(null);
        setSelectedTime(null);
        setSelectedWeather(null);
        setPage(1);
    };

    // 处理删除场景 - 打开确认弹窗
    const handleDeleteScene = (scene: PublicSceneItem) => {
        setDeleteConfirm({ id: scene.id, name: scene.name, isBuiltin: scene.is_builtin });
    };

    // 执行删除操作
    const confirmDelete = async () => {
        if (!deleteConfirm || isDeleting) return;
        setIsDeleting(true);
        try {
            const result = await api.deletePublicScene(deleteConfirm.id);
            if (result.success) {
                setDeleteResult({ success: true, message: '场景已从公共库删除' });
                // 从列表中移除
                setScenes(prev => prev.filter(s => s.id !== deleteConfirm.id));
                setTotal(prev => prev - 1);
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
    };

    // 是否有筛选条件
    const hasFilters = searchQuery || selectedCategory !== null || selectedLocation !== null ||
        selectedTime !== null || selectedWeather !== null;

    return (
        <div className="h-full flex bg-[#0a0a0c] overflow-hidden relative">
          {/* 左侧主内容区 */}
          <div className={`flex-1 flex flex-col min-w-0 transition-all duration-300 ${
            isChatCollapsed ? 'mr-0' : 'mr-[400px]'
          }`}>
            {/* 背景装饰 */}
            <div className="absolute inset-0 pointer-events-none overflow-hidden">
                <div className="absolute -top-[300px] left-1/2 -translate-x-1/2 w-[800px] h-[600px] 
                       bg-gradient-to-b from-blue-600/15 via-cyan-500/10 to-transparent 
                       rounded-full blur-3xl" />
                <div className="absolute inset-0 bg-grid opacity-20" />
            </div>

            {/* 顶部导航栏 */}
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
                        <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-blue-500 to-cyan-600 
                          flex items-center justify-center shadow-lg shadow-blue-500/20">
                            <LayoutGrid size={18} className="text-white" />
                        </div>
                        <div>
                            <h1 className="text-lg font-semibold text-white">场景库</h1>
                            <p className="text-xs text-gray-500">公共场景资源合集</p>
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
                            <LayoutGrid size={16} className="text-blue-400" />
                            <span className="text-sm text-gray-300">{stats.scenes} 个场景</span>
                        </div>
                        {/* 可以在这里添加更多统计 */}
                    </div>
                </div>
            )}

            {/* 筛选栏 */}
            <div className="px-6 pb-4 flex-shrink-0">
                <div className="flex items-center gap-3 flex-wrap">
                    {/* 搜索框 */}
                    <div className="relative group">
                        <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500 
                              group-focus-within:text-blue-400 transition-colors" size={14} />
                        <input
                            type="text"
                            placeholder="搜索场景..."
                            value={searchQuery}
                            onChange={(e) => setSearchQuery(e.target.value)}
                            className="w-56 pl-9 pr-3 py-2 bg-white/5 rounded-lg
                        text-sm text-gray-300 placeholder:text-gray-600 
                        border border-transparent focus:border-blue-500/30
                        focus:outline-none focus:bg-white/8 focus:ring-2 focus:ring-blue-500/10
                        transition-all duration-200"
                        />
                    </div>

                    {/* 简单筛选按钮示例 - 实际项目中可以从后端获取选项 */}

                    {/* 这里可以添加 Category, Location, Time, Weather 等筛选 dropdown */}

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
                        共 {total} 个场景
                    </span>
                </div>
            </div>

            {/* 场景网格 */}
            <div className="flex-1 overflow-y-auto px-6 pb-6 custom-scrollbar">
                {isLoading ? (
                    <div className="flex flex-col items-center justify-center py-24 gap-4">
                        <Loader2 className="w-8 h-8 text-blue-500 animate-spin" />
                        <span className="text-sm text-gray-500">加载中...</span>
                    </div>
                ) : (
                    <>
                        <motion.div
                            className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6 gap-4"
                            variants={containerVariants}
                            initial="hidden"
                            animate="visible"
                        >
                            {/* 添加场景卡片 */}
                            <motion.div
                                variants={itemVariants}
                                whileHover={{ y: -4 }}
                                onClick={() => setShowAddModal(true)}
                                className="group cursor-pointer"
                            >
                                <div className="aspect-[3/4] rounded-xl border-2 border-dashed border-white/[0.08] 
                                              group-hover:border-blue-500/40 transition-all duration-300
                                              flex flex-col items-center justify-center gap-3 bg-[#111116]">
                                    <div className="w-12 h-12 rounded-xl bg-white/[0.04] group-hover:bg-blue-500/10 
                                                  flex items-center justify-center transition-colors duration-300">
                                        <Plus size={22} className="text-white/20 group-hover:text-blue-400 transition-colors duration-300" />
                                    </div>
                                    <span className="text-sm text-white/25 group-hover:text-white/50 transition-colors duration-300">添加场景</span>
                                </div>
                            </motion.div>
                            {scenes.map((scene) => (
                                <SceneCard
                                    key={scene.id}
                                    scene={scene}
                                    onClick={() => setSelectedScene(scene)}
                                    onGenerate={() => handleGenerateImage(scene.id)}
                                    onGallery={() => setGalleryScene(scene)}
                                    isGenerating={generatingIds.has(scene.id)}
                                    onDelete={() => handleDeleteScene(scene)}
                                />
                            ))}
                        </motion.div>

                        {/* 分页组件 */}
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
                                <span className="text-sm text-gray-400">
                                    {page} / {totalPages}
                                </span>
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
                                    内置场景 <span className="text-white font-medium">"{deleteConfirm.name}"</span> 不可删除
                                </p>
                            ) : (
                                <p className="text-sm text-gray-300 mb-6">
                                    确定要从公共场景库删除 <span className="text-white font-medium">"{deleteConfirm.name}"</span> 吗？
                                    <br />
                                    <span className="text-xs text-gray-500 mt-1 block">注意：已导入到项目中的场景不会受影响</span>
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
                                        onClick={confirmDelete}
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

            {/* 详情弹窗 */}
            <AnimatePresence>
                {selectedScene && (
                    <SceneDetailModal
                        scene={selectedScene}
                        onClose={() => setSelectedScene(null)}
                        onGenerate={() => { handleGenerateImage(selectedScene.id); setSelectedScene(null); }}
                    />
                )}
            </AnimatePresence>

            {/* 添加弹窗 */}
            <PublicLibraryAddModal
                isOpen={showAddModal}
                onClose={() => setShowAddModal(false)}
                resourceType="scene"
                onSuccess={loadData}
            />

            {/* 图集弹窗 */}
            <PublicLibraryGalleryModal
                isOpen={!!galleryScene}
                onClose={() => setGalleryScene(null)}
                entityType="scene"
                entityId={galleryScene?.id ?? 0}
                entityName={galleryScene?.name ?? ''}
                onVersionChange={loadData}
            />
          </div>

          {/* 右侧智能体助手面板 */}
          <AnimatePresence>
            {!isChatCollapsed && (
              <div className={isChatMaximized
                ? 'fixed inset-4 z-50 rounded-2xl overflow-hidden'
                : 'fixed right-0 top-[52px] bottom-0 w-[400px] z-40'
              }>
                <PublicLibraryAgentPanel
                  agentType="scene"
                  isMaximized={isChatMaximized}
                  onMaximize={() => setIsChatMaximized(!isChatMaximized)}
                  onClose={() => setIsChatCollapsed(true)}
                  onDataUpdated={loadData}
                  {...sceneAgent}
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
                className="fixed right-0 top-1/2 -translate-y-1/2 z-40"
              >
                <motion.button
                  whileHover={{ x: -4 }}
                  onClick={() => setIsChatCollapsed(false)}
                  className="flex items-center gap-2 px-3 py-4 bg-gradient-to-l from-blue-600 to-cyan-700
                           text-white rounded-l-xl shadow-lg cursor-pointer border-l border-t border-b border-blue-500/30"
                >
                  <Bot size={20} />
                  <div className="flex flex-col items-start">
                    <span className="text-xs font-medium">场景助手</span>
                    <span className="text-[10px] text-blue-200/70">AI 创建</span>
                  </div>
                </motion.button>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
    );
}

function SceneCard({ scene, onClick, onDelete, onGenerate, onGallery, isGenerating }: {
    scene: PublicSceneItem;
    onClick: () => void;
    onDelete: () => void;
    onGenerate: () => void;
    onGallery: () => void;
    isGenerating: boolean;
}) {
    const imageUrl = getImageUrl(scene.preview_image_path);

    return (
        <motion.div
            variants={itemVariants}
            whileHover={{ y: -4 }}
            onClick={onClick}
            className="group cursor-pointer"
        >
            <div className="aspect-video rounded-xl bg-gradient-to-br from-[#1a1a20] to-[#141418] 
                    overflow-hidden relative border border-white/5 
                    group-hover:border-blue-500/30 transition-all duration-300
                    shadow-lg group-hover:shadow-blue-500/10">
                {/* 图片或占位符 */}
                {imageUrl ? (
                    <img
                        src={imageUrl}
                        alt={scene.name}
                        className="absolute inset-0 w-full h-full object-cover"
                        onError={(e) => { (e.target as HTMLImageElement).style.display = 'none'; }}
                    />
                ) : (
                    <div className="absolute inset-0 flex items-center justify-center bg-gradient-to-br from-blue-500/10 to-cyan-500/10">
                        <LayoutGrid size={48} className="text-gray-600" />
                    </div>
                )}

                {/* 分类标签 */}
                {scene.category && (
                    <div className="absolute top-2 left-2 px-2 py-0.5 rounded-full text-[10px] font-medium border
                                  bg-white/10 border-white/20 text-white/80 backdrop-blur-sm">
                        {sceneCategories.find((c: {value: string; label: string}) => c.value === scene.category)?.label || scene.category}
                    </div>
                )}

                {/* 悬浮遮罩 */}
                <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20 to-transparent 
                       opacity-0 group-hover:opacity-100 transition-opacity duration-300" />

                {/* 顶部操作按钮 */}
                <div className="absolute top-2 right-2 flex gap-1.5 opacity-0 group-hover:opacity-100 transition-all duration-300 z-10">
                    {!scene.is_builtin && (
                        <button
                            onClick={(e) => { e.stopPropagation(); onDelete(); }}
                            className="p-1.5 bg-black/60 hover:bg-red-500/80 text-white/70 hover:text-white rounded-full
                                     backdrop-blur-sm cursor-pointer shadow-lg hover:scale-110 transition-all"
                            title="删除"
                        >
                            <Trash2 size={14} />
                        </button>
                    )}
                </div>

                {/* 底部操作栏 - 编辑 | 重绘 | 图集 */}
                <div className="absolute bottom-0 left-0 right-0 opacity-0 group-hover:opacity-100 transition-all duration-300 z-10">
                    <div className="flex items-center justify-center gap-0 bg-black/50 backdrop-blur-sm border-t border-white/10">
                        <button
                            onClick={(e) => { e.stopPropagation(); onClick(); }}
                            className="flex-1 py-2 text-xs text-white/70 hover:text-white hover:bg-white/10 
                                     transition-colors cursor-pointer text-center"
                        >
                            <span className="flex items-center justify-center gap-1">
                                <Pencil size={12} />
                                编辑
                            </span>
                        </button>
                        <div className="w-px h-4 bg-white/20" />
                        <button
                            onClick={(e) => { e.stopPropagation(); onGenerate(); }}
                            disabled={isGenerating}
                            className="flex-1 py-2 text-xs text-white/70 hover:text-blue-300 hover:bg-white/10 
                                     transition-colors cursor-pointer disabled:opacity-50 text-center"
                        >
                            <span className="flex items-center justify-center gap-1">
                                {isGenerating ? <Loader2 size={12} className="animate-spin" /> : <Sparkles size={12} />}
                                重绘
                            </span>
                        </button>
                        <div className="w-px h-4 bg-white/20" />
                        <button
                            onClick={(e) => { e.stopPropagation(); onGallery(); }}
                            className="flex-1 py-2 text-xs text-white/70 hover:text-white hover:bg-white/10 
                                     transition-colors cursor-pointer text-center"
                        >
                            <span className="flex items-center justify-center gap-1">
                                <Images size={12} />
                                图集
                            </span>
                        </button>
                    </div>
                </div>
            </div>

            {/* 信息区域 */}
            <div className="mt-2.5 px-0.5">
                <h3 className="text-sm text-gray-200 truncate group-hover:text-white transition-colors font-medium">
                    {scene.name}
                </h3>
                {(scene.prompt || scene.description || scene.atmosphere) && (
                    <p className="text-xs text-gray-500 mt-1 line-clamp-1">
                        {scene.prompt ? `风格：${scene.prompt}` : scene.description || scene.atmosphere}
                    </p>
                )}
            </div>
        </motion.div>
    );
}

// 场景详情弹窗
function SceneDetailModal({
    scene,
    onClose,
    onGenerate,
}: {
    scene: PublicSceneItem;
    onClose: () => void;
    onGenerate: () => void;
}) {
    const imageUrl = getImageUrl(scene.preview_image_path);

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
                <div className="flex flex-col h-full">
                    {/* 图片区域 */}
                    <div className="w-full aspect-video relative bg-gradient-to-br from-blue-500/10 to-cyan-500/10 flex-shrink-0">
                        {imageUrl ? (
                            <img src={imageUrl} alt={scene.name} className="w-full h-full object-cover" />
                        ) : (
                            <div className="w-full h-full flex items-center justify-center">
                                <LayoutGrid size={80} className="text-gray-600" />
                            </div>
                        )}
                        <button
                            onClick={onClose}
                            className="absolute top-4 right-4 p-2 bg-black/50 hover:bg-black/70 rounded-full text-white transition-colors cursor-pointer"
                        >
                            <X size={18} />
                        </button>
                        {scene.category && (
                            <div className="absolute top-4 left-4 px-3 py-1 rounded-full text-xs font-medium bg-blue-500/20 border border-blue-500/30 text-blue-300 backdrop-blur-sm">
                                {sceneCategories.find((c: {value: string; label: string}) => c.value === scene.category)?.label || scene.category}
                            </div>
                        )}
                    </div>

                    {/* 信息区域 */}
                    <div className="flex flex-col overflow-hidden">
                        <div className="p-6 pb-4">
                            <h2 className="text-2xl font-bold text-white mb-2">{scene.name}</h2>
                            <div className="flex items-center gap-3 text-sm text-gray-400 flex-wrap">
                                {scene.location && <span className="flex items-center gap-1"><MapPin size={14} />{scene.location}</span>}
                                {scene.time_of_day && <span>· {scene.time_of_day}</span>}
                                {scene.weather && <span>· {scene.weather}</span>}
                            </div>
                        </div>

                        <div className="flex-1 overflow-y-auto px-6 pb-4 custom-scrollbar space-y-4 max-h-[30vh]">
                            {scene.atmosphere && (
                                <div>
                                    <p className="text-xs text-gray-500 mb-2">氛围</p>
                                    <p className="text-sm text-gray-300 leading-relaxed">{scene.atmosphere}</p>
                                </div>
                            )}
                            {scene.description && (
                                <div>
                                    <p className="text-xs text-gray-500 mb-2">描述</p>
                                    <p className="text-sm text-gray-300 leading-relaxed whitespace-pre-wrap">{scene.description}</p>
                                </div>
                            )}
                            {scene.prompt && (
                                <div>
                                    <p className="text-xs text-gray-500 mb-2">绘画提示词</p>
                                    <p className="text-sm text-gray-300 leading-relaxed whitespace-pre-wrap bg-white/5 p-3 rounded-lg border border-white/5">{scene.prompt}</p>
                                </div>
                            )}
                            {scene.tags && scene.tags.length > 0 && (
                                <div>
                                    <p className="text-xs text-gray-500 mb-2">标签</p>
                                    <div className="flex flex-wrap gap-2">
                                        {scene.tags.map((tag, idx) => (
                                            <span key={idx} className="px-2 py-1 text-xs bg-blue-500/10 text-blue-300 rounded-lg border border-blue-500/20">{tag}</span>
                                        ))}
                                    </div>
                                </div>
                            )}
                        </div>

                        <div className="flex-shrink-0 p-4 border-t border-white/5 flex gap-3">
                            <button
                                onClick={onGenerate}
                                className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-sm font-medium transition-colors cursor-pointer"
                            >
                                <Sparkles size={16} />
                                生成预览图
                            </button>
                        </div>
                    </div>
                </div>
            </motion.div>
        </motion.div>
    );
}
