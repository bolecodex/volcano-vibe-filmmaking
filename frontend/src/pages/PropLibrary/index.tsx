import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
    Search,
    ChevronLeft,
    Loader2,
    RefreshCw,
    ChevronRight,
    X,
    Trash2,
    Package,
    AlertTriangle
} from 'lucide-react';
import { api } from '@/services/api';
import type {
    PublicPropItem,
    PublicLibraryStatsResponse,
} from '@/types/novelAnalyzer';

const API_BASE = 'http://127.0.0.1:8765';

// 将路径转换为完整 URL
const getImageUrl = (path: string | null | undefined): string | null => {
    if (!path) return null;
    if (path.startsWith('http://') || path.startsWith('https://')) {
        return path;
    }

    // 处理包含 output 的绝对路径或相对路径
    const outputMatch = path.match(/output[/\\](.+)$/);
    if (outputMatch) {
        return `${API_BASE}/static/output/${outputMatch[1].replace(/\\/g, '/')}`;
    }

    // 处理 data 目录
    const dataMatch = path.match(/data[/\\](.+)$/);
    if (dataMatch) {
        return `${API_BASE}/static/data/${dataMatch[1].replace(/\\/g, '/')}`;
    }

    // 处理已经是 /static/ 开头的
    if (path.startsWith('/static/')) {
        return `${API_BASE}${path}`;
    }

    // 默认情况，假设是相对路径，拼接到 /static/ 下
    const cleanPath = path.replace(/^(\/static\/|\/)/, '');
    return `${API_BASE}/static/${cleanPath}`;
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

// 道具分类配置
const propCategories = [
    { value: 'weapon', label: '武器' },
    { value: 'tool', label: '工具' },
    { value: 'artifact', label: '神器' },
    { value: 'vehicle', label: '载具' },
    { value: 'other', label: '其他' },
];

export default function PropLibraryPage() {
    const navigate = useNavigate();

    // 状态
    const [props, setProps] = useState<PublicPropItem[]>([]);
    const [stats, setStats] = useState<PublicLibraryStatsResponse | null>(null);
    const [isLoading, setIsLoading] = useState(true);
    const [total, setTotal] = useState(0);
    const [page, setPage] = useState(1);
    const pageSize = 24;

    // 筛选状态
    const [searchQuery, setSearchQuery] = useState('');
    const [selectedCategory, setSelectedCategory] = useState<string | null>(null);

    // 删除确认状态
    const [deleteConfirm, setDeleteConfirm] = useState<{ id: number; name: string; isBuiltin: boolean } | null>(null);
    const [isDeleting, setIsDeleting] = useState(false);
    const [deleteResult, setDeleteResult] = useState<{ success: boolean; message: string } | null>(null);

    // 加载数据
    const loadData = useCallback(async () => {
        setIsLoading(true);
        try {
            const [propsResult, statsResult] = await Promise.all([
                api.getPublicPropLibrary({
                    page,
                    page_size: pageSize,
                    search: searchQuery || undefined,
                    category: selectedCategory ?? undefined,
                }),
                api.getPublicLibraryStats(),
            ]);

            if (propsResult.success) {
                setProps(propsResult.props);
                setTotal(propsResult.total);
            }
            if (statsResult.success) {
                setStats(statsResult);
            }
        } catch (error) {
            console.error('加载道具库失败:', error);
        } finally {
            setIsLoading(false);
        }
    }, [page, searchQuery, selectedCategory]);

    useEffect(() => {
        loadData();
    }, [loadData]);

    // 重置筛选时回到第一页
    useEffect(() => {
        setPage(1);
    }, [searchQuery, selectedCategory]);

    // 总页数
    const totalPages = Math.ceil(total / pageSize);

    // 清除所有筛选
    const clearFilters = () => {
        setSearchQuery('');
        setSelectedCategory(null);
        setPage(1);
    };

    // 处理删除道具 - 打开确认弹窗
    const handleDeleteProp = (prop: PublicPropItem) => {
        setDeleteConfirm({ id: prop.id, name: prop.name, isBuiltin: prop.is_builtin });
    };

    // 执行删除操作
    const confirmDelete = async () => {
        if (!deleteConfirm || isDeleting) return;
        setIsDeleting(true);
        try {
            const result = await api.deletePublicProp(deleteConfirm.id);
            if (result.success) {
                setDeleteResult({ success: true, message: '道具已从公共库删除' });
                // 从列表中移除
                setProps(prev => prev.filter(p => p.id !== deleteConfirm.id));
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
    const hasFilters = searchQuery || selectedCategory !== null;

    return (
        <div className="h-full flex flex-col bg-[#0a0a0c] overflow-hidden relative">
            {/* 背景装饰 */}
            <div className="absolute inset-0 pointer-events-none overflow-hidden">
                <div className="absolute -top-[300px] left-1/2 -translate-x-1/2 w-[800px] h-[600px] 
                       bg-gradient-to-b from-amber-600/15 via-orange-500/10 to-transparent 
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
                        <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-amber-500 to-orange-600 
                          flex items-center justify-center shadow-lg shadow-amber-500/20">
                            <Package size={18} className="text-white" />
                        </div>
                        <div>
                            <h1 className="text-lg font-semibold text-white">道具库</h1>
                            <p className="text-xs text-gray-500">公共道具资源合集</p>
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
                            <Package size={16} className="text-amber-400" />
                            <span className="text-sm text-gray-300">{stats.props} 个道具</span>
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
                              group-focus-within:text-amber-400 transition-colors" size={14} />
                        <input
                            type="text"
                            placeholder="搜索道具..."
                            value={searchQuery}
                            onChange={(e) => setSearchQuery(e.target.value)}
                            className="w-56 pl-9 pr-3 py-2 bg-white/5 rounded-lg
                        text-sm text-gray-300 placeholder:text-gray-600 
                        border border-transparent focus:border-amber-500/30
                        focus:outline-none focus:bg-white/8 focus:ring-2 focus:ring-amber-500/10
                        transition-all duration-200"
                        />
                    </div>

                    {/* 分类筛选 */}
                    <div className="flex items-center gap-2">
                        {propCategories.map((cat) => (
                            <button
                                key={cat.value}
                                onClick={() => setSelectedCategory(
                                    selectedCategory === cat.value ? null : cat.value
                                )}
                                className={`px-3 py-1.5 text-xs rounded-lg transition-all cursor-pointer ${selectedCategory === cat.value
                                    ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                                    : 'bg-white/5 text-gray-400 border border-transparent hover:bg-white/10 hover:text-white'
                                    }`}
                            >
                                {cat.label}
                            </button>
                        ))}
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
                        共 {total} 个道具
                    </span>
                </div>
            </div>

            {/* 道具网格 */}
            <div className="flex-1 overflow-y-auto px-6 pb-6 custom-scrollbar">
                {isLoading ? (
                    <div className="flex flex-col items-center justify-center py-24 gap-4">
                        <Loader2 className="w-8 h-8 text-amber-500 animate-spin" />
                        <span className="text-sm text-gray-500">加载中...</span>
                    </div>
                ) : props.length === 0 ? (
                    <motion.div
                        initial={{ opacity: 0, y: 20 }}
                        animate={{ opacity: 1, y: 0 }}
                        className="flex flex-col items-center justify-center py-24"
                    >
                        <div className="w-24 h-24 rounded-3xl bg-gradient-to-br from-amber-500/10 to-orange-500/10 
                          flex items-center justify-center mb-6 border border-white/5">
                            <Package size={40} className="text-amber-400/50" />
                        </div>
                        <h3 className="text-lg font-medium text-gray-300 mb-2">
                            {hasFilters ? '没有找到匹配的道具' : '还没有道具'}
                        </h3>
                    </motion.div>
                ) : (
                    <>
                        <motion.div
                            className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6 gap-4"
                            variants={containerVariants}
                            initial="hidden"
                            animate="visible"
                        >
                            {props.map((prop) => (
                                <PropCard
                                    key={prop.id}
                                    prop={prop}
                                    onClick={() => {
                                        // TODO: 打开详情弹窗
                                        console.log('Click prop:', prop.id);
                                    }}
                                    onDelete={() => handleDeleteProp(prop)}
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
                                    内置道具 <span className="text-white font-medium">"{deleteConfirm.name}"</span> 不可删除
                                </p>
                            ) : (
                                <p className="text-sm text-gray-300 mb-6">
                                    确定要从公共道具库删除 <span className="text-white font-medium">"{deleteConfirm.name}"</span> 吗？
                                    <br />
                                    <span className="text-xs text-gray-500 mt-1 block">注意：已导入到项目中的道具不会受影响</span>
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
        </div>
    );
}

function PropCard({ prop, onClick, onDelete }: { prop: PublicPropItem; onClick: () => void; onDelete: () => void }) {
    const imageUrl = getImageUrl(prop.preview_image_path);

    const handleDelete = (e: React.MouseEvent) => {
        e.stopPropagation();
        onDelete();
    };

    // 获取分类标签
    const getCategoryLabel = (category?: string) => {
        const cat = propCategories.find(c => c.value === category);
        return cat?.label || category || '未分类';
    };

    return (
        <motion.div
            variants={itemVariants}
            whileHover={{ y: -4 }}
            onClick={onClick}
            className="group cursor-pointer"
        >
            <div className="aspect-square rounded-xl bg-gradient-to-br from-[#1a1a20] to-[#141418] 
                    overflow-hidden relative border border-white/5 
                    group-hover:border-amber-500/30 transition-all duration-300
                    shadow-lg group-hover:shadow-amber-500/10">
                {imageUrl ? (
                    <img
                        src={imageUrl}
                        alt={prop.name}
                        className="absolute inset-0 w-full h-full object-cover"
                    />
                ) : (
                    <div className="absolute inset-0 flex items-center justify-center bg-white/5">
                        <Package size={32} className="text-gray-600" />
                    </div>
                )}

                {/* 内置标签 */}
                {prop.is_builtin && (
                    <div className="absolute top-2 right-2 px-1.5 py-0.5 rounded bg-amber-500/80 text-[10px] text-white font-medium backdrop-blur-sm">
                        内置
                    </div>
                )}

                {/* 悬浮遮罩 */}
                <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-transparent 
                       opacity-0 group-hover:opacity-100 transition-opacity duration-300 pointer-events-none" />

                {/* 删除按钮 - 只对非内置道具显示 */}
                {!prop.is_builtin && (
                    <button
                        onClick={handleDelete}
                        className="absolute top-2 right-2 p-1.5 bg-red-500/80 hover:bg-red-500 text-white rounded-lg
                                 opacity-0 group-hover:opacity-100 transition-all duration-300 cursor-pointer
                                 shadow-lg hover:scale-110 z-10"
                        title="从公共库删除"
                    >
                        <Trash2 size={14} />
                    </button>
                )}
            </div>

            <div className="mt-2.5 px-0.5">
                <h3 className="text-sm text-gray-200 truncate group-hover:text-white transition-colors font-medium">
                    {prop.name}
                </h3>
                <div className="flex items-center gap-2 mt-1 text-xs text-gray-500">
                    {prop.category && (
                        <span className="px-1.5 py-0.5 bg-white/5 rounded text-gray-400">
                            {getCategoryLabel(prop.category)}
                        </span>
                    )}
                    {prop.usage_count > 0 && (
                        <span>· 使用 {prop.usage_count} 次</span>
                    )}
                </div>
            </div>
        </motion.div>
    );
}
