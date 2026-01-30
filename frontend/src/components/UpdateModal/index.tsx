import { motion } from 'framer-motion';
import { X } from 'lucide-react';
import logoImg from '@/assets/logo/logo.png';

interface UpdateInfo {
  title: string;
  notes: string[];
}

interface UpdateModalProps {
  onClose: () => void;
  hasUpdate: boolean;
  currentVersion: string;
  latestVersion: string;
  updateInfo: UpdateInfo | null;
  onUpdate: () => void;
}

export default function UpdateModal({ 
  onClose, 
  hasUpdate,
  currentVersion, 
  latestVersion,
  updateInfo,
  onUpdate,
}: UpdateModalProps) {

  const handleUpdate = () => {
    onUpdate();
    onClose();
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
        className="w-full max-w-sm bg-[#1c1c1e] rounded-xl shadow-2xl overflow-hidden"
      >
        {/* 标题栏 */}
        <div className="flex items-center justify-center py-3 border-b border-white/[0.06] relative">
          <span className="text-sm font-medium text-gray-300">
            {hasUpdate ? '版本更新' : '版本信息'}
          </span>
          <button
            onClick={onClose}
            className="absolute right-3 top-1/2 -translate-y-1/2 p-1 text-gray-500 
                      hover:text-white hover:bg-white/[0.06] rounded-md transition-all"
          >
            <X size={16} />
          </button>
        </div>

        {/* 内容区 */}
        <div className="p-5">
          {/* Logo和应用信息 */}
          <div className="flex items-center gap-4 mb-5">
            <div className="w-14 h-14 rounded-xl overflow-hidden bg-[#0d0d0f] flex items-center justify-center p-1">
              <img src={logoImg} alt="速推AI" className="w-full h-full object-contain" />
            </div>
            <div>
              <h3 className="text-base font-semibold text-white">速推AI</h3>
              <p className="text-xs text-gray-500 mt-0.5">当前版本 v{currentVersion}</p>
            </div>
          </div>

          {hasUpdate ? (
            <>
              {/* 新版本信息 */}
              <div className="mb-5">
                {/* 更新说明 */}
                <div className="p-3 bg-[#0d0d0f] rounded-lg">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-sm text-gray-300">更新至</span>
                    <span className="text-sm font-medium text-emerald-400">v{latestVersion}</span>
                  </div>
                  {updateInfo?.notes?.map((note, index) => (
                    <p key={index} className="text-xs text-gray-500 leading-relaxed">{note}</p>
                  ))}
                </div>
              </div>

              {/* 更新按钮 */}
              <button
                onClick={handleUpdate}
                className="w-full py-2.5 bg-gradient-to-r from-emerald-500 to-teal-500 
                          hover:from-emerald-400 hover:to-teal-400
                          text-white text-sm font-medium rounded-lg transition-all"
              >
                立即更新
              </button>

              {/* 稍后提醒 */}
              <button
                onClick={onClose}
                className="w-full mt-2 py-2 text-xs text-gray-500 hover:text-gray-400 transition-colors"
              >
                稍后提醒
              </button>
            </>
          ) : (
            // 已是最新版本
            <div className="text-center py-6">
              <p className="text-sm text-gray-400">已是最新版本</p>
            </div>
          )}
        </div>
      </motion.div>
    </motion.div>
  );
}

