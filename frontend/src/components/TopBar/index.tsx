import { useState } from 'react';
import { FileText, Settings } from 'lucide-react';
import { AnimatePresence, motion } from 'framer-motion';
import { useUpdateChecker } from '@/hooks/useUpdateChecker';
import UpdateModal from '@/components/UpdateModal';

interface TopBarProps {
  onSettingsClick?: () => void;
}

export default function TopBar({ onSettingsClick }: TopBarProps) {
  const [showUpdateModal, setShowUpdateModal] = useState(false);
  
  // 使用版本检查 Hook
  const { 
    hasUpdate, 
    currentVersion, 
    latestVersion, 
    updateInfo, 
    openDownloadUrl,
    isLoading 
  } = useUpdateChecker();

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
          
          {/* 版本/更新按钮 */}
          {!isLoading && (
            hasUpdate ? (
              // 有新版本：简洁的提示
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => setShowUpdateModal(true)}
                className="flex items-center px-3 py-1.5 text-xs font-medium
                          bg-emerald-500/10 text-emerald-400 
                          border border-emerald-500/20 rounded-lg
                          hover:bg-emerald-500/15 hover:border-emerald-500/30
                          transition-all cursor-pointer"
              >
                新版本可用
              </motion.button>
            ) : (
              // 已是最新：显示当前版本号
              <motion.button
                whileHover={{ scale: 1.02 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => setShowUpdateModal(true)}
                className="flex items-center px-2.5 py-1.5 text-xs
                          text-gray-500 hover:text-gray-400
                          hover:bg-white/5 rounded-lg
                          transition-all cursor-pointer"
                title="点击查看版本信息"
              >
                v{currentVersion}
              </motion.button>
            )
          )}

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
          <UpdateModal 
            onClose={() => setShowUpdateModal(false)}
            hasUpdate={hasUpdate}
            currentVersion={currentVersion}
            latestVersion={latestVersion}
            updateInfo={updateInfo}
            onUpdate={openDownloadUrl}
          />
        )}
      </AnimatePresence>
    </>
  );
}
