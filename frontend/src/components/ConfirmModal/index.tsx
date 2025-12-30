/**
 * 确认弹窗组件
 * 极简风格设计
 */
import { motion, AnimatePresence } from 'framer-motion';
import { Loader2 } from 'lucide-react';

interface ConfirmModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void;
  title: string;
  message: string;
  confirmText?: string;
  cancelText?: string;
  type?: 'warning' | 'danger' | 'info';
  isLoading?: boolean;
}

export default function ConfirmModal({
  isOpen,
  onClose,
  onConfirm,
  title,
  message,
  confirmText = '确认',
  cancelText = '取消',
  type = 'warning',
  isLoading = false,
}: ConfirmModalProps) {
  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.15 }}
          className="fixed inset-0 z-[200] flex items-center justify-center p-4"
        >
          {/* 背景遮罩 */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute inset-0 bg-black/60 backdrop-blur-sm"
            onClick={isLoading ? undefined : onClose}
          />

          {/* 弹窗内容 */}
          <motion.div
            initial={{ opacity: 0, scale: 0.96 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.96 }}
            transition={{ duration: 0.15 }}
            className="relative w-full max-w-sm bg-[#1c1c1f] rounded-xl overflow-hidden"
            style={{
              boxShadow: '0 0 0 1px rgba(255,255,255,0.06), 0 20px 40px rgba(0,0,0,0.4)',
            }}
          >
            {/* 内容区 */}
            <div className="p-5">
              <h3 className="text-[15px] font-medium text-white mb-2">
                {title}
              </h3>
              <p className="text-[13px] text-zinc-400 leading-relaxed">
                {message}
              </p>
            </div>

            {/* 操作按钮 */}
            <div className="px-5 pb-5 flex items-center justify-end gap-2">
              <button
                onClick={onClose}
                disabled={isLoading}
                className="px-4 py-2 text-[13px] text-zinc-400 hover:text-white rounded-lg
                         hover:bg-white/[0.05] transition-all disabled:opacity-50"
              >
                {cancelText}
              </button>
              <button
                onClick={onConfirm}
                disabled={isLoading}
                className="px-4 py-2 text-[13px] text-white rounded-lg transition-all
                         disabled:opacity-60 flex items-center gap-1.5 font-medium"
                style={{
                  background: 'linear-gradient(135deg, #8b5cf6, #a78bfa)',
                }}
              >
                {isLoading ? (
                  <>
                    <Loader2 size={13} className="animate-spin" />
                    <span>处理中</span>
                  </>
                ) : (
                  <span>{confirmText}</span>
                )}
              </button>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
