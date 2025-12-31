import { useState, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { useDropzone } from 'react-dropzone';
import { X, Upload, FileText, AlertCircle, Loader2 } from 'lucide-react';
import { api } from '@/services/api';

interface CreateProjectModalProps {
  onClose: () => void;
  onSuccess: (projectPath: string) => void;
  draftsPath: string;
}

type NovelType = 'short' | 'long';

export default function CreateProjectModal({ onClose, onSuccess: _onSuccess, draftsPath: _draftsPath }: CreateProjectModalProps) {
  const navigate = useNavigate();
  const [novelType, setNovelType] = useState<NovelType>('short');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [textContent, setTextContent] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string>('');
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Tooltip state for long tab
  const [showTooltip, setShowTooltip] = useState(false);

  // 文件拖放处理
  const onDrop = useCallback((acceptedFiles: File[]) => {
    if (acceptedFiles.length > 0) {
      const file = acceptedFiles[0];
      const validExtensions = ['.txt', '.md'];
      const ext = file.name.toLowerCase().substring(file.name.lastIndexOf('.'));

      if (!validExtensions.includes(ext)) {
        setError('请选择 .txt 或 .md 格式的文件');
        return;
      }

      setSelectedFile(file);
      setError('');

      // 读取文件内容
      const reader = new FileReader();
      reader.onload = (e) => {
        setTextContent(e.target?.result as string || '');
      };
      reader.readAsText(file);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'text/plain': ['.txt'],
      'text/markdown': ['.md'],
    },
    maxFiles: 1,
    noClick: true,
  });

  // 选择文件
  const handleSelectFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setSelectedFile(file);
    setError('');

    // 读取文件内容
    const reader = new FileReader();
    reader.onload = (ev) => {
      setTextContent(ev.target?.result as string || '');
    };
    reader.readAsText(file);
  };

  // 开始智能分析（短篇）
  const handleStartAnalysis = async () => {
    const content = textContent.trim();
    if (!content) {
      setError('请输入或选择小说内容');
      return;
    }

    setLoading(true);
    setError('');

    try {
      // 调用小说分析 API
      const response = await api.runNovelAnalysis({
        content,
        enable_storyboard: true,
      });

      if (response.success && response.task_id) {
        // 关闭弹窗并跳转到分析页面
        onClose();
        navigate(`/novel-analyzer?task=${response.task_id}`);
      } else {
        setError(response.message || '提交失败');
      }
    } catch (err: any) {
      console.error('提交分析失败:', err);
      setError(err.message || '提交失败，请重试');
    } finally {
      setLoading(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm"
      onClick={onClose}
    >
      <motion.div
        initial={{ scale: 0.95, opacity: 0, y: 20 }}
        animate={{ scale: 1, opacity: 1, y: 0 }}
        exit={{ scale: 0.95, opacity: 0, y: 20 }}
        transition={{ type: 'spring', duration: 0.3 }}
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-2xl bg-[#1a1a1e] rounded-2xl shadow-2xl overflow-hidden border border-white/10"
      >
        {/* 标题栏 */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-white/10">
          <h2 className="text-lg font-medium text-white">导入小说</h2>
          <button
            onClick={onClose}
            disabled={loading}
            className="p-1.5 text-gray-400 hover:text-white hover:bg-white/10 rounded-lg transition-colors disabled:opacity-50"
          >
            <X size={20} />
          </button>
        </div>

        {/* Tab 切换 */}
        <div className="px-6 pt-4">
          <div className="flex border-b border-white/10">
            {/* 短篇 Tab */}
            <button
              onClick={() => setNovelType('short')}
              className={`relative px-6 py-3 text-sm font-medium transition-colors ${novelType === 'short'
                ? 'text-emerald-400'
                : 'text-white/60 hover:text-white'
                }`}
            >
              短篇
              {novelType === 'short' && (
                <motion.div
                  layoutId="tab-indicator"
                  className="absolute bottom-0 left-0 right-0 h-0.5 bg-emerald-400"
                />
              )}
            </button>

            {/* 长篇 Tab (置灰) */}
            <div className="relative">
              <button
                disabled
                onMouseEnter={() => setShowTooltip(true)}
                onMouseLeave={() => setShowTooltip(false)}
                className="px-6 py-3 text-sm font-medium text-white/30 cursor-not-allowed"
              >
                长篇
              </button>

              {/* Tooltip */}
              {showTooltip && (
                <motion.div
                  initial={{ opacity: 0, y: 5 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="absolute top-full left-1/2 -translate-x-1/2 mt-2 px-3 py-1.5 bg-black/90 text-white/80 text-xs rounded-lg whitespace-nowrap z-10"
                >
                  正在研发中
                  <div className="absolute -top-1 left-1/2 -translate-x-1/2 w-2 h-2 bg-black/90 rotate-45" />
                </motion.div>
              )}
            </div>
          </div>
        </div>

        {/* 内容区 */}
        <div className="p-6 space-y-5" {...getRootProps()}>
          {/* 文件上传区 / 文本输入区 */}
          <div className="grid lg:grid-cols-3 gap-4">
            {/* 左侧：文件选择 */}
            <div className="lg:col-span-1">
              <div
                className={`h-40 border border-dashed rounded-xl flex flex-col items-center justify-center cursor-pointer transition-all ${isDragActive
                  ? 'border-emerald-500 bg-emerald-500/10'
                  : selectedFile
                    ? 'border-emerald-500/50 bg-emerald-500/5'
                    : 'border-white/20 hover:border-emerald-500/50 hover:bg-white/5'
                  }`}
                onClick={() => fileInputRef.current?.click()}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".txt,.md"
                  onChange={handleSelectFile}
                  className="hidden"
                />
                <input {...getInputProps()} />

                {selectedFile ? (
                  <>
                    <FileText size={28} className="text-emerald-500 mb-2" />
                    <p className="text-white/80 text-sm text-center px-2 truncate max-w-full">
                      {selectedFile.name}
                    </p>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedFile(null);
                        setTextContent('');
                      }}
                      className="mt-2 text-xs text-white/40 hover:text-white"
                    >
                      重新选择
                    </button>
                  </>
                ) : (
                  <>
                    <Upload size={28} className="text-white/40 mb-2" />
                    <p className="text-white/60 text-sm text-center">
                      {isDragActive ? '松开导入' : '点击选择文件'}
                    </p>
                    <p className="text-white/30 text-xs mt-1">.txt, .md</p>
                  </>
                )}
              </div>
            </div>

            {/* 右侧：文本输入 */}
            <div className="lg:col-span-2">
              <div className="relative h-40">
                <textarea
                  value={textContent}
                  onChange={(e) => setTextContent(e.target.value)}
                  placeholder="或在此粘贴小说内容..."
                  disabled={loading}
                  className="w-full h-full p-4 bg-black/30 border border-white/10 rounded-xl text-white/90 placeholder-white/30 resize-none focus:outline-none focus:border-emerald-500/50 transition-all text-sm disabled:opacity-50"
                />
                <div className="absolute bottom-2 right-3 text-xs text-white/30">
                  {textContent.length.toLocaleString()} 字符
                </div>
              </div>
            </div>
          </div>

          {/* 错误信息 */}
          {error && (
            <div className="flex items-center gap-2 p-3 bg-red-500/10 border border-red-500/20 rounded-lg">
              <AlertCircle size={16} className="text-red-500" />
              <span className="text-red-400 text-sm">{error}</span>
            </div>
          )}

          {/* 提示信息 */}
          <p className="text-xs text-white/40 text-center">
            上传小说后，AI 将自动分析并提取美术风格、角色和场景信息
          </p>
        </div>

        {/* 底部按钮 */}
        <div className="flex gap-3 px-6 py-4 border-t border-white/10 bg-black/20">
          <button
            onClick={onClose}
            disabled={loading}
            className="flex-1 py-3 bg-white/5 hover:bg-white/10 text-white/70 rounded-xl transition-colors disabled:opacity-50"
          >
            取消
          </button>
          <button
            onClick={handleStartAnalysis}
            disabled={!textContent.trim() || loading}
            className="flex-1 py-3 bg-gradient-to-r from-emerald-500 to-cyan-500 
                       hover:from-emerald-400 hover:to-cyan-400 
                       text-white font-medium rounded-xl transition-colors
                       disabled:opacity-50 disabled:cursor-not-allowed
                       flex items-center justify-center gap-2"
          >
            {loading ? (
              <>
                <Loader2 size={18} className="animate-spin" />
                提交中...
              </>
            ) : (
              '🚀 开始智能分析'
            )}
          </button>
        </div>
      </motion.div>
    </motion.div>
  );
}
