import { useState } from 'react';
import { HelpCircle, Settings, Sparkles } from 'lucide-react';
import { AnimatePresence } from 'framer-motion';
import UpdateModal from '@/components/UpdateModal';

interface TopBarProps {
  onSettingsClick?: () => void;
}

export default function TopBar({ onSettingsClick }: TopBarProps) {
  const [showUpdateModal, setShowUpdateModal] = useState(false);

  const handleHelpClick = () => {
    // 打开帮助中心
    window.electron?.shell?.openExternal?.('https://help.example.com');
  };

  return (
    <>
      <div className="h-10 bg-[#1a1a1d] flex items-center justify-between px-4 window-drag-region">
        {/* 左侧 - macOS 窗口控制按钮区域（留空） */}
        <div className="w-20" />

        {/* 中间 - 可以放logo或标题 */}
        <div className="flex-1" />

        {/* 右侧 - 功能按钮 */}
        <div className="flex items-center gap-2 window-no-drag">
          {/* 发现新版本 */}
          <button
            onClick={() => setShowUpdateModal(true)}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium
                      text-emerald-400 border border-emerald-500/50 rounded-md
                      hover:bg-emerald-500/10 transition-all"
          >
            <Sparkles size={12} />
            <span>发现新版本</span>
          </button>

          {/* 帮助中心 */}
          <button
            onClick={handleHelpClick}
            className="p-2 text-gray-500 hover:text-gray-300 hover:bg-white/[0.04] rounded-lg transition-all"
            title="帮助中心"
          >
            <HelpCircle size={18} />
          </button>

          {/* 设置 */}
          <button
            onClick={onSettingsClick}
            className="p-2 text-gray-500 hover:text-gray-300 hover:bg-white/[0.04] rounded-lg transition-all"
            title="设置"
          >
            <Settings size={18} />
          </button>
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

