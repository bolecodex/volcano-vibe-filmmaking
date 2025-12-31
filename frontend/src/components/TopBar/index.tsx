import { useState } from 'react';
import { HelpCircle, Settings, Sparkles } from 'lucide-react';
import { AnimatePresence, motion } from 'framer-motion';
import UpdateModal from '@/components/UpdateModal';

interface TopBarProps {
  onSettingsClick?: () => void;
}

export default function TopBar({ onSettingsClick }: TopBarProps) {
  const [showUpdateModal, setShowUpdateModal] = useState(false);

  const handleHelpClick = () => {
    window.electron?.shell?.openExternal?.('https://help.example.com');
  };

  return (
    <>
      <div className="h-12 bg-transparent flex items-center justify-between px-6 window-drag-region relative z-20">
        {/* 左侧 - macOS 窗口控制按钮区域 */}
        <div className="w-20" />

        {/* 中间 - Logo 或品牌 */}
        <div className="flex-1 flex items-center justify-center">
          <motion.div 
            className="flex items-center gap-2 opacity-60 hover:opacity-100 transition-opacity"
            whileHover={{ scale: 1.02 }}
          >
            <div className="w-6 h-6 rounded-lg bg-gradient-to-br from-purple-500 to-pink-500 
                          flex items-center justify-center shadow-lg shadow-purple-500/20">
              <Sparkles size={14} className="text-white" />
            </div>
            <span className="text-sm font-semibold text-gray-300 tracking-tight">
              NovelStudio
            </span>
          </motion.div>
        </div>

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

          {/* 帮助中心 */}
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={handleHelpClick}
            className="p-2 text-gray-500 hover:text-gray-300 hover:bg-white/5 
                      rounded-lg transition-all cursor-pointer"
            title="帮助中心"
          >
            <HelpCircle size={18} />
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
