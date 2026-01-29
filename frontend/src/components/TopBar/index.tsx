import { FileText, Settings } from 'lucide-react';
import { motion } from 'framer-motion';

interface TopBarProps {
  onSettingsClick?: () => void;
}

export default function TopBar({ onSettingsClick }: TopBarProps) {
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
    </>
  );
}
