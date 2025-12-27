import { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import { X, FolderOpen } from 'lucide-react';

interface SettingsModalProps {
  onClose: () => void;
  onSave: (path: string) => void;
  currentPath: string;
}

export default function SettingsModal({ onClose, onSave, currentPath }: SettingsModalProps) {
  const [draftsPath, setDraftsPath] = useState(currentPath);
  const [defaultPath, setDefaultPath] = useState('');

  // 获取默认路径
  useEffect(() => {
    const getDefaultPath = async () => {
      try {
        // 使用新的 API 获取默认草稿路径
        const path = await window.electron.app.getDefaultDraftsPath();
        setDefaultPath(path);
        if (!currentPath) {
          setDraftsPath(path);
        }
      } catch (err) {
        console.error('获取默认路径失败:', err);
        // 降级方案
        try {
          const userDataPath = await window.electron.app.getPath('userData');
          const fallbackPath = `${userDataPath}/Drafts`;
          setDefaultPath(fallbackPath);
          if (!currentPath) {
            setDraftsPath(fallbackPath);
          }
        } catch (e) {
          console.error('降级获取路径也失败:', e);
        }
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
      }
    } catch (err) {
      console.error('选择文件夹失败:', err);
    }
  };

  // 保存设置
  const handleSave = () => {
    onSave(draftsPath);
  };

  // 截断路径显示
  const truncatePath = (path: string) => {
    if (!path) return '';
    if (path.length <= 35) return path;
    const parts = path.split('/');
    if (parts.length <= 2) return path;
    return `${parts[0]}/${parts[1]}/...${parts[parts.length - 1]}`;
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
        className="w-full max-w-md bg-[#1e1e22] rounded-xl shadow-2xl overflow-hidden"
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
          {/* 草稿位置 */}
          <div className="flex items-center gap-3">
            <label className="text-sm text-gray-400 whitespace-nowrap">草稿位置</label>
            
            {/* 路径输入框 */}
            <div className="flex-1 flex items-center gap-2">
              <div className="flex-1 px-3 py-2 bg-[#2a2a2e] rounded-md">
                <p className="text-sm text-gray-300 truncate" title={draftsPath || defaultPath}>
                  {truncatePath(draftsPath || defaultPath || '加载中...')}
                </p>
              </div>
              
              {/* 选择文件夹按钮 */}
              <button
                onClick={handleSelectFolder}
                className="p-2 text-gray-400 hover:text-white hover:bg-white/[0.06] rounded-md transition-all"
                title="选择文件夹"
              >
                <FolderOpen size={18} />
              </button>
            </div>
          </div>
        </div>

        {/* 底部按钮 */}
        <div className="flex gap-3 px-5 py-4 border-t border-white/[0.06]">
          <button
            onClick={onClose}
            className="flex-1 py-2.5 bg-[#2a2a2e] hover:bg-[#333338] 
                      border border-white/[0.08] hover:border-white/[0.12]
                      text-sm text-gray-300 rounded-md transition-all"
          >
            取消
          </button>
          <button
            onClick={handleSave}
            className="flex-1 py-2.5 bg-[#2dd4bf] hover:bg-[#14b8a6]
                      text-sm text-black font-medium rounded-md transition-all"
          >
            保存
          </button>
        </div>
      </motion.div>
    </motion.div>
  );
}
