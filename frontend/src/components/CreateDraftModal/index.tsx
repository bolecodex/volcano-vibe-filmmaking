import { useState, useCallback, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, Link2, Sparkles, FileText, Loader2, Wand2, PenTool } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { api } from '@/services/api';

interface CreateDraftModalProps {
    onClose: () => void;
}

type CreateMode = 'auto' | 'manual';

export default function CreateDraftModal({ onClose }: CreateDraftModalProps) {
    const navigate = useNavigate();
    const [novelContent, setNovelContent] = useState('');
    const [fileName, setFileName] = useState<string | null>(null);
    const [isCreating, setIsCreating] = useState(false);
    const [error, setError] = useState('');
    const [createMode, setCreateMode] = useState<CreateMode>('auto');
    const fileInputRef = useRef<HTMLInputElement>(null);

    // 处理文件上传
    const handleFileSelect = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        if (!file) return;

        // 验证文件类型
        const validExtensions = ['.txt', '.md'];
        const ext = file.name.toLowerCase().substring(file.name.lastIndexOf('.'));

        if (!validExtensions.includes(ext)) {
            setError('请选择 .txt 或 .md 格式的文件');
            return;
        }

        try {
            const content = await file.text();
            setNovelContent(content);
            setFileName(file.name);
            setError('');
        } catch (err) {
            setError('读取文件失败，请重试');
        }
    }, []);

    // 点击上传图标
    const handleUploadClick = () => {
        fileInputRef.current?.click();
    };

    // 开始创建
    const handleCreate = async () => {
        setIsCreating(true);
        setError('');

        const skipAnalysis = createMode === 'manual';

        try {
            // 调用项目创建接口（name 由后端自动从小说内容生成）
            const response = await api.createProject({
                description: `小说内容：${novelContent.slice(0, 100)}...`,
                source_type: 'novel',
                source_content: novelContent.trim(),
                skip_analysis: skipAnalysis,
            });

            if (response.success && response.project_id) {
                onClose();
                if (skipAnalysis) {
                    // 跳过分析模式：直接进入项目工作台，不触发自动分析
                    navigate(`/project/${response.project_id}`);
                } else {
                    // 自动分析模式：带 autoAnalyze 参数自动启动分析
                    navigate(`/project/${response.project_id}?autoAnalyze=true`);
                }
            } else {
                throw new Error(response.message || '创建项目失败');
            }

        } catch (err: any) {
            console.error('创建项目失败:', err);
            setError(err.message || '创建失败，请重试');
        } finally {
            setIsCreating(false);
        }
    };

    const canCreate = !isCreating && novelContent.trim().length > 0;  // 小说内容为必填

    return (
        <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center px-4"
            onClick={onClose}
        >
            {/* 背景遮罩 */}
            <div className="absolute inset-0 bg-black/70 backdrop-blur-md" />

            {/* 弹窗主体 */}
            <motion.div
                initial={{ scale: 0.9, opacity: 0, y: 20 }}
                animate={{ scale: 1, opacity: 1, y: 0 }}
                exit={{ scale: 0.9, opacity: 0, y: 20 }}
                transition={{ type: 'spring', damping: 25, stiffness: 300 }}
                onClick={(e) => e.stopPropagation()}
                className="relative w-full max-w-2xl"
            >
                {/* 渐变边框效果 */}
                <div className="absolute -inset-[1px] rounded-2xl bg-gradient-to-br from-purple-500/50 via-fuchsia-500/30 to-cyan-500/50 opacity-60 blur-sm" />

                {/* 内容容器 */}
                <div className="relative bg-[#1a1a1d]/95 backdrop-blur-xl rounded-2xl overflow-hidden border border-white/[0.08]">
                    {/* 顶部装饰条 */}
                    <div className="h-1 bg-gradient-to-r from-purple-500 via-fuchsia-500 to-cyan-500" />

                    {/* 标题栏 */}
                    <div className="flex items-center justify-between px-6 py-4">
                        <div className="flex items-center gap-3">
                            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-purple-500/20 to-fuchsia-500/20 flex items-center justify-center">
                                <Sparkles size={16} className="text-purple-400" />
                            </div>
                            <h2 className="text-lg font-medium text-white">创建草稿</h2>
                        </div>
                        <button
                            onClick={onClose}
                            disabled={isCreating}
                            className="p-2 text-gray-400 hover:text-white hover:bg-white/10 rounded-lg transition-all disabled:opacity-50"
                        >
                            <X size={18} />
                        </button>
                    </div>

                    {/* 内容区 */}
                    <div className="px-6 pb-6 space-y-4">
                        {/* 模式选择 */}
                        <div className="mb-2">
                            <div className="flex items-center gap-2 mb-3">
                                <span className="text-sm text-gray-300">创建模式</span>
                            </div>
                            <div className="grid grid-cols-2 gap-3">
                                {/* 自动分析模式 */}
                                <button
                                    type="button"
                                    onClick={() => setCreateMode('auto')}
                                    disabled={isCreating}
                                    className={`relative p-4 rounded-xl border transition-all text-left
                                        ${createMode === 'auto'
                                            ? 'border-purple-500/50 bg-purple-500/10'
                                            : 'border-white/[0.06] bg-[#242428] hover:border-white/20'
                                        }
                                        disabled:opacity-50 disabled:cursor-not-allowed`}
                                >
                                    <div className="flex items-center gap-3 mb-2">
                                        <div className={`w-8 h-8 rounded-lg flex items-center justify-center
                                            ${createMode === 'auto' ? 'bg-purple-500/20' : 'bg-white/5'}`}>
                                            <Wand2 size={16} className={createMode === 'auto' ? 'text-purple-400' : 'text-gray-500'} />
                                        </div>
                                        <span className={`text-sm font-medium ${createMode === 'auto' ? 'text-purple-300' : 'text-gray-300'}`}>
                                            自动分析
                                        </span>
                                    </div>
                                    <p className="text-xs text-gray-500 leading-relaxed">
                                        AI 自动提取角色、场景、分镜
                                    </p>
                                    {createMode === 'auto' && (
                                        <div className="absolute top-2 right-2 w-2 h-2 rounded-full bg-purple-400" />
                                    )}
                                </button>

                                {/* 手动创建模式 */}
                                <button
                                    type="button"
                                    onClick={() => setCreateMode('manual')}
                                    disabled={isCreating}
                                    className={`relative p-4 rounded-xl border transition-all text-left
                                        ${createMode === 'manual'
                                            ? 'border-cyan-500/50 bg-cyan-500/10'
                                            : 'border-white/[0.06] bg-[#242428] hover:border-white/20'
                                        }
                                        disabled:opacity-50 disabled:cursor-not-allowed`}
                                >
                                    <div className="flex items-center gap-3 mb-2">
                                        <div className={`w-8 h-8 rounded-lg flex items-center justify-center
                                            ${createMode === 'manual' ? 'bg-cyan-500/20' : 'bg-white/5'}`}>
                                            <PenTool size={16} className={createMode === 'manual' ? 'text-cyan-400' : 'text-gray-500'} />
                                        </div>
                                        <span className={`text-sm font-medium ${createMode === 'manual' ? 'text-cyan-300' : 'text-gray-300'}`}>
                                            跳过分析
                                        </span>
                                    </div>
                                    <p className="text-xs text-gray-500 leading-relaxed">
                                        仅保存小说，手动添加内容
                                    </p>
                                    {createMode === 'manual' && (
                                        <div className="absolute top-2 right-2 w-2 h-2 rounded-full bg-cyan-400" />
                                    )}
                                </button>
                            </div>
                        </div>

                        {/* 小说内容输入区域（必填） */}
                        <div className="relative group">
                            <div className="flex items-center gap-2 mb-2">
                                <FileText size={14} className="text-purple-400" />
                                <label className="text-sm text-gray-300">小说内容 <span className="text-red-400">*</span></label>
                            </div>
                            <textarea
                                value={novelContent}
                                onChange={(e) => {
                                    setNovelContent(e.target.value);
                                    setError('');
                                }}
                                placeholder="在此输入或粘贴小说内容..."
                                disabled={isCreating}
                                className="w-full h-48 px-4 py-4 pb-14 bg-[#242428] rounded-xl resize-none
                          text-gray-200 text-sm leading-relaxed placeholder:text-gray-600
                          border border-white/[0.06] focus:border-purple-500/50 focus:ring-1 focus:ring-purple-500/20
                          transition-all outline-none custom-scrollbar
                          disabled:opacity-50 disabled:cursor-not-allowed"
                            />

                            {/* 底部渐变遮罩 - 让文案滑动到底部时隐藏 */}
                            <div className="absolute left-[1px] right-[1px] bottom-[1px] h-14 rounded-b-xl pointer-events-none
                                bg-gradient-to-t from-[#242428] via-[#242428]/95 to-transparent" />

                            {/* 底部工具栏容器 */}
                            <div className="absolute left-0 right-0 bottom-0 h-12 flex items-center justify-between px-3">
                                {/* 左下角上传按钮 */}
                                <div className="relative group/upload">
                                    <button
                                        onClick={handleUploadClick}
                                        disabled={isCreating}
                                        className="p-2 text-gray-500 hover:text-purple-400 hover:bg-purple-500/10 
                              rounded-lg transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                                    >
                                        <Link2 size={18} />
                                    </button>

                                    {/* Tooltip */}
                                    <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 px-3 py-1.5
                                  bg-[#2a2a30] text-xs text-gray-300 rounded-lg whitespace-nowrap
                                  opacity-0 group-hover/upload:opacity-100 transition-opacity
                                  pointer-events-none shadow-lg border border-white/10">
                                        上传小说
                                        <div className="absolute top-full left-1/2 -translate-x-1/2 -mt-1
                                    border-4 border-transparent border-t-[#2a2a30]" />
                                    </div>
                                </div>

                                {/* 已选择文件提示 */}
                                {fileName && (
                                    <div className="flex items-center gap-2 px-3 py-1.5
                              bg-purple-500/10 rounded-lg border border-purple-500/20">
                                        <FileText size={14} className="text-purple-400" />
                                        <span className="text-xs text-purple-300 max-w-32 truncate">{fileName}</span>
                                        <button
                                            onClick={() => {
                                                setFileName(null);
                                                setNovelContent('');
                                            }}
                                            className="text-purple-400 hover:text-purple-300 transition-colors"
                                        >
                                            <X size={12} />
                                        </button>
                                    </div>
                                )}
                            </div>

                            {/* 隐藏的文件输入 */}
                            <input
                                ref={fileInputRef}
                                type="file"
                                accept=".txt,.md"
                                onChange={handleFileSelect}
                                className="hidden"
                            />
                        </div>

                        {/* 错误提示 */}
                        <AnimatePresence>
                            {error && (
                                <motion.div
                                    initial={{ opacity: 0, y: -10 }}
                                    animate={{ opacity: 1, y: 0 }}
                                    exit={{ opacity: 0, y: -10 }}
                                    className="mt-3 px-4 py-2.5 bg-red-500/10 border border-red-500/20 rounded-lg"
                                >
                                    <p className="text-sm text-red-400">{error}</p>
                                </motion.div>
                            )}
                        </AnimatePresence>

                        {/* 字数统计 */}
                        <div className="mt-3 flex items-center justify-between text-xs text-gray-500">
                            <span>支持 .txt、.md 格式</span>
                            <span>{novelContent.length.toLocaleString()} 字</span>
                        </div>

                        {/* 创建按钮 */}
                        <motion.button
                            whileHover={{ scale: canCreate ? 1.01 : 1 }}
                            whileTap={{ scale: canCreate ? 0.99 : 1 }}
                            onClick={handleCreate}
                            disabled={!canCreate}
                            className={`w-full mt-5 py-3.5 rounded-xl font-medium text-white
                        bg-gradient-to-r ${createMode === 'auto' 
                            ? 'from-purple-600 via-fuchsia-600 to-purple-600 shadow-purple-500/20' 
                            : 'from-cyan-600 via-teal-600 to-cyan-600 shadow-cyan-500/20'}
                        bg-[length:200%_100%] hover:bg-right
                        transition-all duration-500 ease-out
                        disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:bg-left
                        flex items-center justify-center gap-2 shadow-lg`}
                        >
                            {isCreating ? (
                                <>
                                    <Loader2 size={18} className="animate-spin" />
                                    <span>{createMode === 'auto' ? '分析中...' : '创建中...'}</span>
                                </>
                            ) : (
                                <>
                                    {createMode === 'auto' ? <Sparkles size={18} /> : <PenTool size={18} />}
                                    <span>{createMode === 'auto' ? '开始分析' : '直接创建'}</span>
                                </>
                            )}
                        </motion.button>
                    </div>
                </div>
            </motion.div>
        </motion.div>
    );
}
