import { useState } from 'react';
import { motion } from 'framer-motion';
import { X } from 'lucide-react';
import logoImg from '@/assets/logo/logo.png';

interface UpdateModalProps {
  onClose: () => void;
}

export default function UpdateModal({ onClose }: UpdateModalProps) {
  const [autoUpdate, setAutoUpdate] = useState(false);
  
  // 当前版本和新版本信息
  const currentVersion = '1.0.0-beta1';
  const newVersion = '1.0.1';
  const updateNotes = [
    '- 优化了用户界面体验',
    '- 修复了一些已知问题',
    '- 提升了整体性能和稳定性',
  ];

  const handleUpdate = () => {
    // 触发更新逻辑
    console.log('开始更新...');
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
          <span className="text-sm font-medium text-gray-300">版本更新</span>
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
            <div className="w-16 h-16 rounded-xl overflow-hidden bg-[#0d0d0f] flex items-center justify-center p-1">
              <img src={logoImg} alt="AI影视" className="w-full h-full object-contain" />
            </div>
            <div>
              <h3 className="text-lg font-semibold text-white">AI影视</h3>
              <p className="text-xs text-gray-500 mt-0.5">当前版本 {currentVersion}</p>
            </div>
          </div>

          {/* 新版本信息 */}
          <div className="mb-5">
            <div className="flex items-center gap-2 mb-3">
              <span className="text-sm text-gray-300">更新版本：</span>
              <span className="text-sm font-medium text-cyan-400">{newVersion}</span>
            </div>
            
            {/* 更新说明 */}
            <div className="p-3 bg-[#0d0d0f] rounded-lg">
              <p className="text-sm text-gray-400 mb-2">AI影视 {newVersion} 最新版来啦！</p>
              {updateNotes.map((note, index) => (
                <p key={index} className="text-xs text-gray-500 leading-relaxed">{note}</p>
              ))}
            </div>
          </div>

          {/* 更新按钮 */}
          <button
            onClick={handleUpdate}
            className="w-full py-3 bg-gradient-to-r from-cyan-500 to-blue-500 
                      hover:from-cyan-400 hover:to-blue-400
                      text-white font-medium rounded-lg transition-all
                      shadow-lg shadow-cyan-500/20"
          >
            立即更新
          </button>

          {/* 下次自动升级 */}
          <div className="flex items-center justify-center gap-2 mt-4">
            <label className="flex items-center gap-2 cursor-pointer">
              <div 
                onClick={() => setAutoUpdate(!autoUpdate)}
                className={`w-4 h-4 rounded border flex items-center justify-center transition-all
                          ${autoUpdate 
                            ? 'bg-cyan-500 border-cyan-500' 
                            : 'border-gray-600 hover:border-gray-500'
                          }`}
              >
                {autoUpdate && (
                  <svg className="w-3 h-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                  </svg>
                )}
              </div>
              <span className="text-xs text-gray-500">下次自动升级</span>
            </label>
          </div>
        </div>
      </motion.div>
    </motion.div>
  );
}

