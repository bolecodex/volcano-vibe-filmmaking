import { useState } from 'react';
import { FileText, Settings, Sparkles } from 'lucide-react';
import { AnimatePresence, motion } from 'framer-motion';
import UpdateModal from '@/components/UpdateModal';

interface TopBarProps {
  onSettingsClick?: () => void;
}

export default function TopBar({ onSettingsClick }: TopBarProps) {
  const [showUpdateModal, setShowUpdateModal] = useState(false);

  const handleDocsClick = () => {
    window.electron?.shell?.openExternal?.('https://dcnhbt3frs1a.feishu.cn/wiki/Ckcgw781niHIxbk5DOfcnJHsn2C?from=from_copylink');
  };

  return (
    <>
      <div className="h-12 bg-transparent flex items-center justify-between px-6 window-drag-region relative z-20">
        {/* 左侧 - macOS 窗口控制按钮区域 */}
        <div className="w-20" />

        {/* 中间 - 留白 */}
        <div className="flex-1" />

        {/* 右侧 - 功能按钮 */}
        <div className="flex items-center gap-1 window-no-drag">
          {/* 发现新版本 */}
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => setShowUpdateModal(true)}
            className="flex items-center gap-2 px-3 py-1.5 text-xs font-medium
                      bg-gradient-to-r from-emerald-500/20 to-teal-500/20
                      text-emerald-400 border border-emerald-500/30 rounded-lg
                      hover:border-emerald-400/50 hover:from-emerald-500/25 hover:to-teal-500/25
                      transition-all cursor-pointer shadow-sm"
          >
            <Sparkles size={12} />
            <span>发现新版本</span>
          </motion.button>

          {/* 文档 */}
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={handleDocsClick}
            className="p-2 text-gray-500 hover:text-gray-300 hover:bg-white/5 
                      rounded-lg transition-all cursor-pointer"
            title="文档"
            data-onboarding="docs-button"
          >
            <FileText size={18} />
          </motion.button>

          {/* 设置 */}
          <motion.button
            whileHover={{ scale: 1.05, rotate: 45 }}
            whileTap={{ scale: 0.95 }}
            transition={{ type: "spring", stiffness: 400 }}
            onClick={onSettingsClick}
            className="p-2 text-gray-500 hover:text-gray-300 hover:bg-white/5 
                      rounded-lg transition-colors cursor-pointer"
            title="设置"
            data-onboarding="settings-button"
          >
            <Settings size={18} />
          </motion.button>
        </div>
      </div>

      {/* 版本更新弹窗 */}
      <AnimatePresence>
        {showUpdateModal && (
          <UpdateModal onClose={() => setShowUpdateModal(false)} />
        )}
      </AnimatePresence>
    </>
  );
}
