import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { X, FolderOpen, RotateCcw, Check } from 'lucide-react';

interface SettingsModalProps {
  onClose: () => void;
  onSave: (path: string) => void;
  currentPath: string;
}

export default function SettingsModal({ onClose, onSave, currentPath }: SettingsModalProps) {
  const [draftsPath, setDraftsPath] = useState(currentPath);
  const [defaultPath, setDefaultPath] = useState('');
  const [hasChanges, setHasChanges] = useState(false);

  // 获取默认路径
  useEffect(() => {
    const getDefaultPath = async () => {
      try {
        const userDataPath = await window.electron.app.getPath('userData');
        setDefaultPath(userDataPath);
        if (!currentPath) {
          setDraftsPath(userDataPath);
        }
      } catch (err) {
        console.error('获取默认路径失败:', err);
      }
    };
    getDefaultPath();
  }, [currentPath]);

  // 选择文件夹
  const handleSelectFolder = async () => {
    try {
      const folderPath = await window.electron.file.openFolder();
      if (folderPath) {
        setDraftsPath(folderPath);
        setHasChanges(true);
      }
    } catch (err) {
      console.error('选择文件夹失败:', err);
    }
  };

  // 重置为默认路径
  const handleResetToDefault = () => {
    setDraftsPath(defaultPath);
    setHasChanges(true);
  };

  // 保存设置
  const handleSave = () => {
    onSave(draftsPath);
  };

  // 在文件管理器中显示
  const handleShowInFinder = () => {
    if (draftsPath) {
      window.electron.shell.showItemInFolder(draftsPath);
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
        initial={{ scale: 0.95, opacity: 0, y: 10 }}
        animate={{ scale: 1, opacity: 1, y: 0 }}
        exit={{ scale: 0.95, opacity: 0, y: 10 }}
        transition={{ type: 'spring', duration: 0.3 }}
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-md bg-[#18181c] rounded-2xl shadow-2xl border border-white/[0.06] overflow-hidden"
      >
        {/* 标题栏 */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-white/[0.06]">
          <h2 className="text-base font-medium text-white">设置</h2>
          <button
            onClick={onClose}
            className="p-1.5 text-gray-500 hover:text-white hover:bg-white/[0.06] rounded-lg transition-all"
          >
            <X size={18} />
          </button>
        </div>

        {/* 内容区 */}
        <div className="p-5">
          {/* 草稿储存路径 */}
          <div className="space-y-3">
            <label className="text-sm font-medium text-gray-300">草稿储存路径</label>
            
            {/* 路径显示 */}
            <div 
              onClick={handleShowInFinder}
              className="p-3.5 bg-[#0d0d0f] border border-white/[0.06] rounded-xl cursor-pointer
                        hover:border-violet-500/30 hover:bg-[#101014] transition-all group"
            >
              <p className="text-sm text-gray-400 group-hover:text-gray-300 truncate transition-colors">
                {draftsPath || defaultPath || '加载中...'}
              </p>
            </div>

            {/* 操作按钮 */}
            <div className="flex gap-2">
              <button
                onClick={handleSelectFolder}
                className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 
                          bg-[#1e1e24] hover:bg-[#252530] border border-white/[0.06]
                          text-sm text-gray-300 rounded-xl transition-all"
              >
                <FolderOpen size={16} />
                选择文件夹
              </button>
              <button
                onClick={handleResetToDefault}
                className="flex items-center justify-center gap-2 px-4 py-2.5 
                          bg-[#1e1e24] hover:bg-[#252530] border border-white/[0.06]
                          text-sm text-gray-300 rounded-xl transition-all"
              >
                <RotateCcw size={16} />
                重置
              </button>
            </div>
          </div>
        </div>

        {/* 底部按钮 */}
        <div className="flex gap-3 px-5 py-4 border-t border-white/[0.06] bg-[#141417]">
          <button
            onClick={onClose}
            className="flex-1 py-2.5 bg-transparent hover:bg-white/[0.04] border border-white/[0.08]
                      text-sm text-gray-400 rounded-xl transition-all"
          >
            取消
          </button>
          <button
            onClick={handleSave}
            disabled={!hasChanges && draftsPath === currentPath}
            className="flex-1 py-2.5 bg-gradient-to-r from-violet-600 to-purple-600 
                       hover:from-violet-500 hover:to-purple-500 
                       text-sm text-white font-medium rounded-xl transition-all
                       disabled:opacity-40 disabled:cursor-not-allowed
                       flex items-center justify-center gap-2
                       shadow-lg shadow-violet-500/20"
          >
            <Check size={16} />
            保存
          </button>
        </div>
      </motion.div>
    </motion.div>
  );
}
