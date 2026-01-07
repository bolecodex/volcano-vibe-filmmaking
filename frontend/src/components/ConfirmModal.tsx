/**
 * ConfirmModal - 自定义确认弹窗组件
 * 
 * 深色风格，精简高级，无 icon
 */
import React, { useCallback } from 'react';
import ReactDOM from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';

interface ConfirmModalProps {
  isOpen: boolean;
  title?: string;
  message: string;
  confirmText?: string;
  cancelText?: string;
  confirmType?: 'danger' | 'primary';
  onConfirm: () => void;
  onCancel: () => void;
}

export default function ConfirmModal({
  isOpen,
  title,
  message,
  confirmText = '确定',
  cancelText = '取消',
  confirmType = 'danger',
  onConfirm,
  onCancel,
}: ConfirmModalProps) {
  const handleBackdropClick = useCallback((e: React.MouseEvent) => {
    if (e.target === e.currentTarget) {
      onCancel();
    }
  }, [onCancel]);

  const handleKeyDown = useCallback((e: React.KeyboardEvent) => {
    if (e.key === 'Escape') {
      onCancel();
    }
  }, [onCancel]);

  if (!isOpen) return null;

  const confirmButtonStyles = confirmType === 'danger'
    ? 'bg-red-500/90 hover:bg-red-500 text-white'
    : 'bg-violet-500/90 hover:bg-violet-500 text-white';

  const modalContent = (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.15 }}
          onClick={handleBackdropClick}
          onKeyDown={handleKeyDown}
          tabIndex={-1}
          className="fixed inset-0 z-[9999] flex items-center justify-center"
          style={{ backgroundColor: 'rgba(0, 0, 0, 0.7)' }}
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 10 }}
            transition={{ duration: 0.15, ease: 'easeOut' }}
            className="relative w-full max-w-[320px] mx-4"
            onClick={(e) => e.stopPropagation()}
          >
            {/* 弹窗主体 */}
            <div 
              className="rounded-2xl overflow-hidden"
              style={{
                background: 'linear-gradient(145deg, rgba(30, 30, 40, 0.98), rgba(15, 15, 20, 0.98))',
                boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.5), 0 0 0 1px rgba(255, 255, 255, 0.05)',
              }}
            >
              {/* 内容区域 */}
              <div className="px-6 pt-6 pb-5">
                {title && (
                  <h3 className="text-base font-medium text-white/90 mb-2">
                    {title}
                  </h3>
                )}
                <p className="text-sm text-white/50 leading-relaxed">
                  {message}
                </p>
              </div>

              {/* 分割线 */}
              <div className="h-px bg-white/[0.06]" />

              {/* 按钮区域 */}
              <div className="flex">
                <button
                  onClick={onCancel}
                  className="flex-1 py-3.5 text-sm font-medium text-white/60 
                    hover:text-white/80 hover:bg-white/[0.03]
                    transition-colors duration-150 cursor-pointer"
                >
                  {cancelText}
                </button>
                <div className="w-px bg-white/[0.06]" />
                <button
                  onClick={onConfirm}
                  className={`flex-1 py-3.5 text-sm font-medium 
                    transition-colors duration-150 cursor-pointer
                    ${confirmType === 'danger' 
                      ? 'text-red-400 hover:text-red-300 hover:bg-red-500/10' 
                      : 'text-violet-400 hover:text-violet-300 hover:bg-violet-500/10'
                    }`}
                >
                  {confirmText}
                </button>
              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );

  return ReactDOM.createPortal(modalContent, document.body);
}

