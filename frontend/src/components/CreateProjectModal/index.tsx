import { useState, useCallback } from 'react';
import { motion } from 'framer-motion';
import { useDropzone } from 'react-dropzone';
import { X, Upload, FileText, AlertCircle, Check, Loader2 } from 'lucide-react';
import { api } from '@/services/api';

interface CreateProjectModalProps {
    onClose: () => void;
    onSuccess: (projectPath: string) => void;
    draftsPath: string;
}

type UploadStatus = 'idle' | 'uploading' | 'splitting' | 'success' | 'error';

export default function CreateProjectModal({ onClose, onSuccess, draftsPath }: CreateProjectModalProps) {
    const [selectedFile, setSelectedFile] = useState<File | null>(null);
    const [encoding, setEncoding] = useState<string>('utf-8');
    const [status, setStatus] = useState<UploadStatus>('idle');
    const [statusMessage, setStatusMessage] = useState<string>('');
    const [error, setError] = useState<string>('');

    // 文件拖放处理
    const onDrop = useCallback((acceptedFiles: File[]) => {
        if (acceptedFiles.length > 0) {
            const file = acceptedFiles[0];
            // 验证文件类型
            const validExtensions = ['.txt', '.md'];
            const ext = file.name.toLowerCase().substring(file.name.lastIndexOf('.'));

            if (!validExtensions.includes(ext)) {
                setError('请选择 .txt 或 .md 格式的文件');
                return;
            }

            setSelectedFile(file);
            setError('');
        }
    }, []);

    const { getRootProps, getInputProps, isDragActive } = useDropzone({
        onDrop,
        accept: {
            'text/plain': ['.txt'],
            'text/markdown': ['.md'],
        },
        maxFiles: 1,
    });

    // 选择文件（通过系统对话框）
    const handleSelectFile = async () => {
        try {
            const filePath = await window.electron.file.openFile({
                filters: [
                    { name: '小说文件', extensions: ['txt', 'md'] },
                    { name: '所有文件', extensions: ['*'] },
                ],
            });

            if (filePath) {
                // 从路径获取文件名
                const fileName = filePath.split('/').pop() || filePath.split('\\').pop() || 'novel.txt';
                // 创建一个假的 File 对象来存储路径信息
                const file = new File([], fileName);
                // 存储完整路径用于后续处理
                (file as any).fullPath = filePath;
                setSelectedFile(file);
                setError('');
            }
        } catch (err) {
            console.error('选择文件失败:', err);
            setError('选择文件失败');
        }
    };

    // 开始创建项目
    const handleCreate = async () => {
        if (!selectedFile) {
            setError('请先选择小说文件');
            return;
        }

        setStatus('uploading');
        setStatusMessage('正在创建项目...');
        setError('');

        try {
            // 步骤1: 创建项目目录
            // 使用文件名（去掉扩展名）作为项目名，并添加日期和随机数避免重复
            const fileName = selectedFile.name;
            const baseName = fileName.replace(/\.(txt|md)$/i, '');

            // 生成日期字符串 MMDD
            const now = new Date();
            const dateStr = `${String(now.getMonth() + 1).padStart(2, '0')}${String(now.getDate()).padStart(2, '0')}`;

            // 生成2位随机数 00-99
            const randomNum = String(Math.floor(Math.random() * 100)).padStart(2, '0');

            // 组合项目名：小说名_日期_随机数
            const projectName = `${baseName}_${dateStr}_${randomNum}`;

            // 确定项目路径
            let projectPath: string;
            if (draftsPath) {
                // 如果有草稿目录，在草稿目录下创建
                projectPath = `${draftsPath}/${projectName}`;
            } else {
                // 否则尝试获取默认草稿目录
                const defaultPath = await window.electron?.app?.getDefaultDraftsPath?.();
                if (defaultPath) {
                    projectPath = `${defaultPath}/${projectName}`;
                } else {
                    // 最后的备选方案
                    const homeDir = await window.electron?.app?.getPath?.('documents') || '/tmp';
                    projectPath = `${homeDir}/NovelProjects/${projectName}`;
                }
            }

            // 打开/创建项目
            const openResult = await api.openProject(projectPath);
            if (!openResult.success) {
                throw new Error(openResult.message || '创建项目失败');
            }

            setStatusMessage('正在上传小说文件...');

            // 步骤2: 上传文件
            let uploadResult;

            if ((selectedFile as any).fullPath) {
                // 如果是通过系统对话框选择的文件，使用路径
                uploadResult = await api.uploadNovelByPath((selectedFile as any).fullPath, encoding);
            } else {
                // 如果是拖放的文件，使用 File 对象
                uploadResult = await api.uploadNovel(selectedFile, encoding);
            }

            if (!uploadResult.success) {
                throw new Error(uploadResult.message || '上传失败');
            }

            setStatus('splitting');
            setStatusMessage('正在切割章节，请稍候...');

            // 步骤3: 切割章节
            const splitResult = await api.splitChapters();

            if (!splitResult.success) {
                throw new Error(splitResult.message || '章节切割失败');
            }

            setStatus('success');
            setStatusMessage(`创建成功！共切割 ${splitResult.chapter_count || 0} 个章节`);

            // 延迟后跳转
            setTimeout(() => {
                onSuccess(projectPath);
            }, 1500);

        } catch (err: any) {
            console.error('创建项目失败:', err);
            setStatus('error');
            setError(err.response?.data?.detail || err.message || '创建项目失败，请重试');
        }
    };

    // 格式化文件大小
    const formatFileSize = (bytes: number) => {
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    };

    const isProcessing = status === 'uploading' || status === 'splitting';

    return (
        <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
            onClick={onClose}
        >
            <motion.div
                initial={{ scale: 0.95, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                exit={{ scale: 0.95, opacity: 0 }}
                transition={{ type: 'spring', duration: 0.3 }}
                onClick={(e) => e.stopPropagation()}
                className="w-full max-w-lg bg-[#242428] rounded-2xl shadow-2xl overflow-hidden"
            >
                {/* 标题栏 */}
                <div className="flex items-center justify-between px-6 py-4 border-b border-white/10">
                    <h2 className="text-lg font-medium text-white">导入小说</h2>
                    <button
                        onClick={onClose}
                        disabled={isProcessing}
                        className="p-1.5 text-gray-400 hover:text-white hover:bg-white/10 rounded-lg transition-colors disabled:opacity-50"
                    >
                        <X size={20} />
                    </button>
                </div>

                {/* 内容区 */}
                <div className="p-6 space-y-5">
                    {/* 文件上传区 */}
                    <div
                        {...getRootProps()}
                        className={`
              relative border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all
              ${isDragActive
                                ? 'border-purple-500 bg-purple-500/10'
                                : 'border-gray-600 hover:border-gray-500 hover:bg-white/5'
                            }
              ${selectedFile ? 'border-green-500/50 bg-green-500/5' : ''}
              ${isProcessing ? 'pointer-events-none opacity-50' : ''}
            `}
                    >
                        <input {...getInputProps()} />

                        {selectedFile ? (
                            <div className="flex flex-col items-center">
                                <div className="w-14 h-14 rounded-xl bg-green-500/20 flex items-center justify-center mb-3">
                                    <FileText size={28} className="text-green-500" />
                                </div>
                                <p className="text-white font-medium mb-1">{selectedFile.name}</p>
                                <p className="text-gray-400 text-sm">
                                    {selectedFile.size > 0 ? formatFileSize(selectedFile.size) : '已选择文件'}
                                </p>
                                {!isProcessing && (
                                    <button
                                        onClick={(e) => {
                                            e.stopPropagation();
                                            setSelectedFile(null);
                                        }}
                                        className="mt-3 text-sm text-gray-400 hover:text-white transition-colors"
                                    >
                                        重新选择
                                    </button>
                                )}
                            </div>
                        ) : (
                            <div className="flex flex-col items-center">
                                <div className="w-14 h-14 rounded-xl bg-gray-700 flex items-center justify-center mb-3">
                                    <Upload size={28} className="text-gray-400" />
                                </div>
                                <p className="text-white font-medium mb-1">
                                    {isDragActive ? '松开以导入文件' : '拖拽小说文件到此处'}
                                </p>
                                <p className="text-gray-400 text-sm">
                                    支持 .txt、.md 格式
                                </p>
                            </div>
                        )}
                    </div>

                    {/* 选择文件按钮 */}
                    {!selectedFile && !isProcessing && (
                        <button
                            onClick={handleSelectFile}
                            className="w-full py-3 bg-[#2a2a30] hover:bg-[#3a3a40] text-gray-300 rounded-xl transition-colors flex items-center justify-center gap-2"
                        >
                            <FileText size={18} />
                            从电脑选择文件
                        </button>
                    )}

                    {/* 编码选择 */}
                    <div className="flex items-center gap-4">
                        <span className="text-sm text-gray-400">文件编码:</span>
                        <div className="flex gap-2">
                            {['utf-8', 'gbk', 'gb2312'].map((enc) => (
                                <button
                                    key={enc}
                                    onClick={() => setEncoding(enc)}
                                    disabled={isProcessing}
                                    className={`
                    px-3 py-1.5 rounded-lg text-sm transition-colors
                    ${encoding === enc
                                            ? 'bg-purple-600 text-white'
                                            : 'bg-[#2a2a30] text-gray-400 hover:text-white hover:bg-[#3a3a40]'
                                        }
                    disabled:opacity-50
                  `}
                                >
                                    {enc.toUpperCase()}
                                </button>
                            ))}
                        </div>
                    </div>

                    {/* 状态信息 */}
                    {statusMessage && status !== 'error' && (
                        <div className={`
              flex items-center gap-3 p-4 rounded-xl
              ${status === 'success' ? 'bg-green-500/10' : 'bg-purple-500/10'}
            `}>
                            {status === 'success' ? (
                                <Check size={20} className="text-green-500" />
                            ) : (
                                <Loader2 size={20} className="text-purple-500 animate-spin" />
                            )}
                            <span className={status === 'success' ? 'text-green-400' : 'text-purple-400'}>
                                {statusMessage}
                            </span>
                        </div>
                    )}

                    {/* 错误信息 */}
                    {error && (
                        <div className="flex items-center gap-3 p-4 bg-red-500/10 rounded-xl">
                            <AlertCircle size={20} className="text-red-500" />
                            <span className="text-red-400">{error}</span>
                        </div>
                    )}

                    {/* 输出路径提示 */}
                    {draftsPath && (
                        <p className="text-xs text-gray-500 text-center">
                            项目将保存到: {draftsPath}
                        </p>
                    )}
                </div>

                {/* 底部按钮 */}
                <div className="flex gap-3 px-6 py-4 border-t border-white/10 bg-[#1e1e22]">
                    <button
                        onClick={onClose}
                        disabled={isProcessing}
                        className="flex-1 py-3 bg-[#2a2a30] hover:bg-[#3a3a40] text-gray-300 rounded-xl transition-colors disabled:opacity-50"
                    >
                        取消
                    </button>
                    <button
                        onClick={handleCreate}
                        disabled={!selectedFile || isProcessing || status === 'success'}
                        className="flex-1 py-3 bg-gradient-to-r from-purple-600 to-fuchsia-600 
                       hover:from-purple-500 hover:to-fuchsia-500 
                       text-white rounded-xl transition-colors
                       disabled:opacity-50 disabled:cursor-not-allowed
                       flex items-center justify-center gap-2"
                    >
                        {isProcessing ? (
                            <>
                                <Loader2 size={18} className="animate-spin" />
                                处理中...
                            </>
                        ) : status === 'success' ? (
                            <>
                                <Check size={18} />
                                创建成功
                            </>
                        ) : (
                            '开始创建'
                        )}
                    </button>
                </div>
            </motion.div>
        </motion.div>
    );
}
