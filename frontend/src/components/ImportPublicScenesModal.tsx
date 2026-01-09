/**
 * ImportPublicScenesModal - 从公共场景库导入场景的弹窗组件
 *
 * 支持搜索、筛选公共场景，并批量或单个导入到当前项目
 */
import { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
    X,
    Search,
    Download,
    Loader2,
    MapPin,
    Check,
    ChevronLeft,
    ChevronRight,
    Filter,
    ChevronDown,
} from 'lucide-react';
import { api } from '@/services/api';

const API_BASE = 'http://127.0.0.1:8765';

// 公共场景类型
interface PublicSceneItem {
    id: number;
    name: string;
    category: string | null;
    location: string | null;
    time_of_day: string | null;
    weather: string | null;
    atmosphere: string | null;
    description: string | null;
    prompt: string | null;
    preview_image_path: string | null;
    tags: string[];
    is_builtin: boolean;
    usage_count: number;
    created_at: string | null;
}

// 将路径转换为完整 URL
const getImageUrl = (path: string | null | undefined): string | null => {
    if (!path) return null;
    if (path.startsWith('http://') || path.startsWith('https://')) {
        return path;
    }
    if (path.startsWith('/static/')) {
        return `${API_BASE}${path}`;
    }
    const outputMatch = path.match(/output[/\\](.+)$/);
    if (outputMatch) {
        const relativePath = outputMatch[1].replace(/\\/g, '/');
        return `${API_BASE}/static/output/${relativePath}`;
    }
    if (!path.startsWith('/')) {
        return `${API_BASE}/static/${path}`;
    }
    return `${API_BASE}${path}`;
};

// 分类配置
const categoryConfig: Record<string, { label: string; color: string; bgColor: string }> = {
    indoor: { label: '室内', color: 'text-amber-300', bgColor: 'bg-amber-500/20' },
    outdoor: { label: '室外', color: 'text-green-300', bgColor: 'bg-green-500/20' },
    urban: { label: '都市', color: 'text-blue-300', bgColor: 'bg-blue-500/20' },
    nature: { label: '自然', color: 'text-emerald-300', bgColor: 'bg-emerald-500/20' },
    fantasy: { label: '奇幻', color: 'text-purple-300', bgColor: 'bg-purple-500/20' },
};

// 时段配置
const timeOfDayConfig: Record<string, { label: string; color: string }> = {
    day: { label: '白天', color: 'text-yellow-400' },
    night: { label: '夜晚', color: 'text-indigo-400' },
    dawn: { label: '黎明', color: 'text-orange-400' },
    dusk: { label: '黄昏', color: 'text-rose-400' },
};

interface ImportPublicScenesModalProps {
    isOpen: boolean;
    onClose: () => void;
    projectId: string;
    onSuccess: () => void;
}

export default function ImportPublicScenesModal({
    isOpen,
    onClose,
    projectId,
    onSuccess,
}: ImportPublicScenesModalProps) {
    const [scenes, setScenes] = useState<PublicSceneItem[]>([]);
    const [isLoading, setIsLoading] = useState(false);
    const [total, setTotal] = useState(0);
    const [page, setPage] = useState(1);
    const pageSize = 12;

    const [searchQuery, setSearchQuery] = useState('');
    const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
    const [showCategoryFilter, setShowCategoryFilter] = useState(false);

    const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set());

    const [isImporting, setIsImporting] = useState(false);
    const [importResult, setImportResult] = useState<{
        success: boolean;
        count: number;
        message: string;
    } | null>(null);

    const loadScenes = useCallback(async () => {
        setIsLoading(true);
        try {
            const result = await api.getPublicSceneLibrary({
                page,
                page_size: pageSize,
                search: searchQuery || undefined,
                category: selectedCategory ?? undefined,
            });

            if (result.success) {
                setScenes(result.scenes);
                setTotal(result.total);
            }
        } catch (error) {
            console.error('加载公共场景库失败:', error);
        } finally {
            setIsLoading(false);
        }
    }, [page, searchQuery, selectedCategory]);

    useEffect(() => {
        if (isOpen) {
            loadScenes();
        }
    }, [isOpen, loadScenes]);

    useEffect(() => {
        setPage(1);
    }, [searchQuery, selectedCategory]);

    useEffect(() => {
        if (!isOpen) {
            setSelectedIds(new Set());
            setImportResult(null);
            setSearchQuery('');
            setSelectedCategory(null);
            setPage(1);
        }
    }, [isOpen]);

    const totalPages = Math.ceil(total / pageSize);

    const toggleSelect = (id: number) => {
        setSelectedIds((prev) => {
            const next = new Set(prev);
            if (next.has(id)) {
                next.delete(id);
            } else {
                next.add(id);
            }
            return next;
        });
    };

    const handleImport = async () => {
        if (selectedIds.size === 0 || isImporting) return;

        setIsImporting(true);
        let successCount = 0;
        const failedIds: number[] = [];

        try {
            for (const id of selectedIds) {
                try {
                    const result = await api.importSceneFromPublic(projectId, id);
                    if (result.success) {
                        successCount++;
                    } else {
                        failedIds.push(id);
                    }
                } catch {
                    failedIds.push(id);
                }
            }

            setImportResult({
                success: failedIds.length === 0,
                count: successCount,
                message:
                    failedIds.length === 0
                        ? `成功导入 ${successCount} 个场景`
                        : `成功导入 ${successCount} 个场景，${failedIds.length} 个失败`,
            });

            if (successCount > 0) {
                setTimeout(() => {
                    onSuccess();
                    onClose();
                }, 1500);
            }
        } catch (error) {
            console.error('导入失败:', error);
            setImportResult({
                success: false,
                count: 0,
                message: '导入失败，请重试',
            });
        } finally {
            setIsImporting(false);
        }
    };

    const handleQuickImport = async (sceneId: number) => {
        if (isImporting) return;

        setIsImporting(true);
        try {
            const result = await api.importSceneFromPublic(projectId, sceneId);
            if (result.success) {
                setImportResult({
                    success: true,
                    count: 1,
                    message: '场景导入成功',
                });
                setTimeout(() => {
                    onSuccess();
                    onClose();
                }, 1500);
            } else {
                setImportResult({
                    success: false,
                    count: 0,
                    message: result.message || '导入失败',
                });
            }
        } catch (error) {
            console.error('导入失败:', error);
            setImportResult({
                success: false,
                count: 0,
                message: '导入失败，请重试',
            });
        } finally {
            setIsImporting(false);
        }
    };

    if (!isOpen) return null;

    return (
        <AnimatePresence>
            <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="fixed inset-0 z-50 flex items-center justify-start pointer-events-none"
            >
                <div
                    className="absolute inset-0 bg-black/60 backdrop-blur-sm pointer-events-auto"
                    onClick={onClose}
                />

                <motion.div
                    initial={{ x: -20, opacity: 0 }}
                    animate={{ x: 0, opacity: 1 }}
                    exit={{ x: -20, opacity: 0 }}
                    transition={{ type: 'spring', duration: 0.4, bounce: 0.3 }}
                    className="relative ml-24 my-auto bg-[#121216] rounded-2xl w-[720px] h-[75vh] overflow-hidden 
                             border border-white/10 shadow-2xl flex flex-col pointer-events-auto"
                    onClick={(e) => e.stopPropagation()}
                >
                    <div className="absolute top-0 right-0 w-[300px] h-[300px] bg-teal-500/5 rounded-full blur-[80px] pointer-events-none" />
                    <div className="absolute bottom-0 left-0 w-[200px] h-[200px] bg-cyan-500/5 rounded-full blur-[80px] pointer-events-none" />

                    {/* Header */}
                    <div className="flex items-center justify-between px-5 py-4 border-b border-white/5 flex-shrink-0 z-10 bg-[#121216]/50 backdrop-blur-sm">
                        <div className="flex items-center gap-3">
                            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-teal-500/20 to-cyan-500/20 
                                          border border-teal-500/20 flex items-center justify-center shadow-lg shadow-teal-500/10">
                                <MapPin size={18} className="text-teal-400" />
                            </div>
                            <div>
                                <h2 className="text-lg font-bold text-white tracking-tight">公共场景库</h2>
                                <p className="text-xs text-gray-500 mt-0.5">导入或管理公共场景</p>
                            </div>
                        </div>
                        <button
                            onClick={onClose}
                            className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-xl transition-all duration-200"
                        >
                            <X size={20} />
                        </button>
                    </div>

                    {/* Search and Filter */}
                    <div className="px-5 py-3 flex-shrink-0 z-10 flex items-center gap-2">
                        <div className="relative flex-1 group">
                            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500 group-focus-within:text-teal-400 transition-colors" size={14} />
                            <input
                                type="text"
                                placeholder="搜索..."
                                value={searchQuery}
                                onChange={(e) => setSearchQuery(e.target.value)}
                                className="w-full pl-9 pr-3 py-2 bg-white/5 rounded-xl text-sm text-gray-200 
                                         placeholder:text-gray-600 border border-white/5 
                                         focus:border-teal-500/30 focus:outline-none focus:bg-white/8 
                                         focus:ring-2 focus:ring-teal-500/10 transition-all duration-200"
                            />
                        </div>

                        <div className="relative">
                            <button
                                onClick={() => setShowCategoryFilter(!showCategoryFilter)}
                                className={`flex items-center gap-1.5 px-3 py-2 rounded-xl border transition-all duration-200 cursor-pointer 
                                    ${selectedCategory !== null
                                        ? 'bg-teal-500/10 border-teal-500/30 text-teal-400'
                                        : 'bg-white/5 border-white/5 text-gray-400 hover:text-white hover:bg-white/10 hover:border-white/10'
                                    }`}
                            >
                                <Filter size={14} />
                                <span className="text-xs font-medium">
                                    {selectedCategory ? (categoryConfig[selectedCategory]?.label || selectedCategory) : '分类'}
                                </span>
                                <ChevronDown size={14} className={`transition-transform duration-200 ${showCategoryFilter ? 'rotate-180' : ''}`} />
                            </button>
                            <AnimatePresence>
                                {showCategoryFilter && (
                                    <motion.div
                                        initial={{ opacity: 0, y: -8, scale: 0.95 }}
                                        animate={{ opacity: 1, y: 0, scale: 1 }}
                                        exit={{ opacity: 0, y: -8, scale: 0.95 }}
                                        className="absolute top-full right-0 mt-2 w-32 bg-[#1e1e24] border border-white/10 
                                                 rounded-xl shadow-2xl z-50 overflow-hidden"
                                    >
                                        <button
                                            onClick={() => { setSelectedCategory(null); setShowCategoryFilter(false); }}
                                            className="w-full px-3 py-2 text-left text-xs text-gray-300 hover:bg-white/5 cursor-pointer"
                                        >
                                            全部
                                        </button>
                                        {Object.entries(categoryConfig).map(([key, cfg]) => (
                                            <button
                                                key={key}
                                                onClick={() => { setSelectedCategory(key); setShowCategoryFilter(false); }}
                                                className={`w-full px-3 py-2 text-left text-xs hover:bg-white/5 cursor-pointer 
                                                    ${selectedCategory === key ? 'text-teal-400 bg-teal-500/5' : 'text-gray-300'}`}
                                            >
                                                {cfg.label}
                                            </button>
                                        ))}
                                    </motion.div>
                                )}
                            </AnimatePresence>
                        </div>
                    </div>

                    {/* Batch Import Bar */}
                    {selectedIds.size > 0 && (
                        <div className="px-5 pb-3 flex justify-between items-center z-10 border-b border-white/5">
                            <span className="text-xs text-teal-400 font-medium">
                                已选 {selectedIds.size} 个
                            </span>
                            <motion.button
                                whileHover={{ scale: 1.02 }}
                                whileTap={{ scale: 0.98 }}
                                onClick={handleImport}
                                disabled={isImporting}
                                className="flex items-center gap-1.5 px-3 py-1.5 bg-gradient-to-r from-teal-600 to-cyan-600 
                                         hover:from-teal-500 hover:to-cyan-500 text-white text-xs font-semibold rounded-lg 
                                         shadow-lg shadow-teal-500/20 disabled:opacity-40 disabled:cursor-not-allowed 
                                         disabled:shadow-none transition-all duration-200"
                            >
                                {isImporting ? (
                                    <>
                                        <Loader2 size={12} className="animate-spin" />
                                        <span>导入中...</span>
                                    </>
                                ) : (
                                    <>
                                        <Download size={12} />
                                        <span>导入选中</span>
                                    </>
                                )}
                            </motion.button>
                        </div>
                    )}

                    {/* Scenes Grid */}
                    <div className="flex-1 min-h-0 overflow-y-auto px-5 pb-5 custom-scrollbar relative z-0">
                        {isLoading ? (
                            <div className="flex flex-col items-center justify-center py-20">
                                <Loader2 className="w-8 h-8 text-teal-400 animate-spin mb-3" />
                                <span className="text-xs text-gray-400">加载中...</span>
                            </div>
                        ) : scenes.length === 0 ? (
                            <div className="flex flex-col items-center justify-center py-20">
                                <div className="w-16 h-16 rounded-2xl bg-white/5 flex items-center justify-center mb-4 border border-white/5">
                                    <MapPin size={32} className="text-gray-600" />
                                </div>
                                <h3 className="text-sm font-medium text-gray-300 mb-1">暂无场景</h3>
                                <p className="text-xs text-gray-500">未找到匹配的场景</p>
                            </div>
                        ) : (
                            <>
                                <div className="grid grid-cols-3 gap-3">
                                    {scenes.map((scene) => {
                                        const imageUrl = getImageUrl(scene.preview_image_path);
                                        const isSelected = selectedIds.has(scene.id);
                                        const categoryInfo = scene.category ? categoryConfig[scene.category] : null;
                                        const timeInfo = scene.time_of_day ? timeOfDayConfig[scene.time_of_day] : null;

                                        return (
                                            <motion.div
                                                key={scene.id}
                                                whileHover={{ y: -4 }}
                                                className="group cursor-pointer relative"
                                                onClick={() => toggleSelect(scene.id)}
                                            >
                                                <div
                                                    className={`aspect-[16/10] rounded-xl overflow-hidden relative border transition-all duration-300 shadow-lg ${isSelected
                                                        ? 'border-teal-500 ring-1 ring-teal-500/20 shadow-teal-500/10'
                                                        : 'border-white/5 hover:border-teal-500/30 hover:shadow-teal-500/5'
                                                        }`}
                                                >
                                                    {imageUrl ? (
                                                        <img
                                                            src={imageUrl}
                                                            alt={scene.name}
                                                            className="absolute inset-0 w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
                                                            onError={(e) => {
                                                                (e.target as HTMLImageElement).style.display = 'none';
                                                            }}
                                                        />
                                                    ) : (
                                                        <div className="absolute inset-0 flex items-center justify-center bg-gradient-to-br from-[#1e1e24] to-[#121216]">
                                                            <MapPin size={32} className="text-white/10 group-hover:text-white/20 transition-colors" />
                                                        </div>
                                                    )}

                                                    {/* Selection indicator */}
                                                    <div
                                                        className={`absolute top-2 right-2 w-5 h-5 rounded-full flex items-center justify-center transition-all duration-200 border ${isSelected
                                                            ? 'bg-teal-500 border-teal-400 text-white scale-100 opacity-100'
                                                            : 'bg-black/40 border-white/20 text-white/50 scale-90 opacity-0 group-hover:opacity-100'
                                                            }`}
                                                    >
                                                        <Check size={10} strokeWidth={3} />
                                                    </div>

                                                    {/* Category badge */}
                                                    {categoryInfo && (
                                                        <div className={`absolute top-2 left-2 px-1.5 py-0.5 rounded text-[9px] font-medium border backdrop-blur-md
                                                                       ${categoryInfo.bgColor} ${categoryInfo.color} border-white/10`}>
                                                            {categoryInfo.label}
                                                        </div>
                                                    )}

                                                    {/* Quick import button */}
                                                    <div className="absolute bottom-2 left-2 right-2 transform translate-y-2 opacity-0 group-hover:translate-y-0 group-hover:opacity-100 transition-all duration-300">
                                                        <button
                                                            onClick={(e) => {
                                                                e.stopPropagation();
                                                                handleQuickImport(scene.id);
                                                            }}
                                                            className="w-full py-1 bg-teal-500/90 hover:bg-teal-500 text-white text-[10px] font-semibold rounded 
                                                                     backdrop-blur-sm shadow flex items-center justify-center gap-1 transition-colors"
                                                        >
                                                            <Download size={10} />
                                                            导入
                                                        </button>
                                                    </div>
                                                </div>

                                                <div className="mt-2 px-0.5">
                                                    <div className="flex items-center justify-between mb-0.5">
                                                        <h3 className="text-xs font-semibold text-gray-200 truncate group-hover:text-teal-300 transition-colors">
                                                            {scene.name}
                                                        </h3>
                                                        {scene.is_builtin && (
                                                            <span className="text-[8px] px-1 py-0.5 bg-indigo-500/20 text-indigo-300 rounded">内置</span>
                                                        )}
                                                    </div>
                                                    <div className="flex items-center gap-1.5">
                                                        {timeInfo && (
                                                            <span className={`text-[10px] font-medium ${timeInfo.color}`}>{timeInfo.label}</span>
                                                        )}
                                                        {scene.location && (
                                                            <span className="text-[10px] text-gray-500 truncate">{scene.location}</span>
                                                        )}
                                                    </div>
                                                </div>
                                            </motion.div>
                                        );
                                    })}
                                </div>

                                {/* Pagination */}
                                {totalPages > 1 && (
                                    <div className="flex items-center justify-center gap-2 mt-6 pt-3 border-t border-white/5">
                                        <button
                                            onClick={() => setPage((p) => Math.max(1, p - 1))}
                                            disabled={page === 1}
                                            className="p-1.5 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
                                        >
                                            <ChevronLeft size={14} />
                                        </button>

                                        <span className="text-xs text-gray-500">
                                            {page} / {totalPages}
                                        </span>

                                        <button
                                            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                                            disabled={page === totalPages}
                                            className="p-1.5 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
                                        >
                                            <ChevronRight size={14} />
                                        </button>
                                    </div>
                                )}
                            </>
                        )}
                    </div>

                    {/* Import Result Toast */}
                    <AnimatePresence>
                        {importResult && (
                            <motion.div
                                initial={{ opacity: 0, y: 50, scale: 0.9 }}
                                animate={{ opacity: 1, y: 0, scale: 1 }}
                                exit={{ opacity: 0, y: 50, scale: 0.9 }}
                                className={`absolute bottom-6 left-1/2 -translate-x-1/2 px-4 py-2 rounded-xl shadow-2xl flex items-center gap-2 backdrop-blur-md border z-50 ${importResult.success
                                    ? 'bg-teal-600/90 border-teal-500/50 text-white'
                                    : 'bg-red-600/90 border-red-500/50 text-white'
                                    }`}
                            >
                                <div className={`w-5 h-5 rounded-full flex items-center justify-center ${importResult.success ? 'bg-teal-500' : 'bg-red-500'
                                    }`}>
                                    {importResult.success ? <Check size={12} strokeWidth={3} /> : <X size={12} strokeWidth={3} />}
                                </div>
                                <span className="text-xs font-semibold tracking-wide">{importResult.message}</span>
                            </motion.div>
                        )}
                    </AnimatePresence>
                </motion.div>
            </motion.div>
        </AnimatePresence>
    );
}
