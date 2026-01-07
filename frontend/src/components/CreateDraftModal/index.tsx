import { useState, useCallback, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, Link2, Sparkles, FileText, Loader2, Edit3 } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { api } from '@/services/api';

interface CreateDraftModalProps {
    onClose: () => void;
}

export default function CreateDraftModal({ onClose }: CreateDraftModalProps) {
    const navigate = useNavigate();
    const [projectName, setProjectName] = useState('');
    const [novelContent, setNovelContent] = useState('');
    const [fileName, setFileName] = useState<string | null>(null);
    const [isCreating, setIsCreating] = useState(false);
    const [error, setError] = useState('');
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
        // 项目名称必填
        if (!projectName.trim()) {
            setError('请输入项目名称');
            return;
        }

        setIsCreating(true);
        setError('');

        try {
            // 调用新的项目创建接口
            const response = await api.createProject({
                name: projectName.trim(),
                description: novelContent.trim() ? `小说内容：${novelContent.slice(0, 100)}...` : '',
                source_type: novelContent.trim() ? 'novel' : 'original',
                source_content: novelContent.trim() || undefined,
            });

            if (response.success && response.project_id) {
                onClose();
                // 跳转到项目工作台页面，带 autoAnalyze 参数自动启动分析
                const hasNovelContent = novelContent.trim().length > 0;
                const url = hasNovelContent 
                    ? `/project/${response.project_id}?autoAnalyze=true`
                    : `/project/${response.project_id}`;
                navigate(url);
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

    const canCreate = projectName.trim().length > 0 && !isCreating;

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
                        {/* 项目名称输入 */}
                        <div className="relative">
                            <div className="flex items-center gap-2 mb-2">
                                <Edit3 size={14} className="text-purple-400" />
                                <label className="text-sm text-gray-300">项目名称 <span className="text-red-400">*</span></label>
                            </div>
                            <input
                                type="text"
                                value={projectName}
                                onChange={(e) => {
                                    setProjectName(e.target.value);
                                    setError('');
                                }}
                                placeholder="给你的项目起个名字..."
                                disabled={isCreating}
                                maxLength={128}
                                className="w-full px-4 py-3 bg-[#242428] rounded-xl
                                    text-gray-200 text-sm placeholder:text-gray-600
                                    border border-white/[0.06] focus:border-purple-500/50 focus:ring-1 focus:ring-purple-500/20
                                    transition-all outline-none
                                    disabled:opacity-50 disabled:cursor-not-allowed"
                            />
                        </div>

                        {/* 小说内容输入区域（可选） */}
                        <div className="relative group">
                            <div className="flex items-center gap-2 mb-2">
                                <FileText size={14} className="text-gray-400" />
                                <label className="text-sm text-gray-400">小说内容 <span className="text-gray-600">(可选)</span></label>
                            </div>
                            <textarea
                                value={novelContent}
                                onChange={(e) => {
                                    setNovelContent(e.target.value);
                                    setError('');
                                }}
                                placeholder="在此输入或粘贴小说内容，也可以稍后添加..."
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
                            className="w-full mt-5 py-3.5 rounded-xl font-medium text-white
                        bg-gradient-to-r from-purple-600 via-fuchsia-600 to-purple-600
                        bg-[length:200%_100%] hover:bg-right
                        transition-all duration-500 ease-out
                        disabled:opacity-40 disabled:cursor-not-allowed disabled:hover:bg-left
                        flex items-center justify-center gap-2 shadow-lg shadow-purple-500/20"
                        >
                            {isCreating ? (
                                <>
                                    <Loader2 size={18} className="animate-spin" />
                                    <span>创建中...</span>
                                </>
                            ) : (
                                <>
                                    <Sparkles size={18} />
                                    <span>开始创建</span>
                                </>
                            )}
                        </motion.button>
                    </div>
                </div>
            </motion.div>
        </motion.div>
    );
}
