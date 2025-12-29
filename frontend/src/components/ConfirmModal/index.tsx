/**
 * 确认弹窗组件
 * 用于二次确认操作，如重新执行任务
 */
import { motion, AnimatePresence } from 'framer-motion';
import { AlertTriangle, X, RefreshCw, Loader2, Info, AlertOctagon } from 'lucide-react';
import type { ReactNode } from 'react';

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
  /** 自定义图标 */
  icon?: ReactNode;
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
  icon,
}: ConfirmModalProps) {
  const colorMap = {
    warning: {
      icon: 'text-amber-400',
      iconBg: 'bg-amber-500/10 border border-amber-500/20',
      button: 'bg-amber-500 hover:bg-amber-600',
      glow: 'shadow-amber-500/10',
    },
    danger: {
      icon: 'text-red-400',
      iconBg: 'bg-red-500/10 border border-red-500/20',
      button: 'bg-red-500 hover:bg-red-600',
      glow: 'shadow-red-500/10',
    },
    info: {
      icon: 'text-violet-400',
      iconBg: 'bg-violet-500/10 border border-violet-500/20',
      button: 'bg-violet-500 hover:bg-violet-600',
      glow: 'shadow-violet-500/10',
    },
  };

  const colors = colorMap[type];

  // 默认图标
  const defaultIcons = {
    warning: <AlertTriangle size={24} className={colors.icon} />,
    danger: <AlertOctagon size={24} className={colors.icon} />,
    info: <Info size={24} className={colors.icon} />,
  };

  const displayIcon = icon || defaultIcons[type];

  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-[200] flex items-center justify-center p-4"
        >
          {/* 背景遮罩 */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute inset-0 bg-black/70 backdrop-blur-sm"
            onClick={isLoading ? undefined : onClose}
          />

          {/* 弹窗内容 */}
          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 20 }}
            transition={{ type: 'spring', duration: 0.35, bounce: 0.25 }}
            className={`relative w-full max-w-md bg-[#222225] rounded-2xl border border-white/[0.08] 
                       shadow-2xl ${colors.glow} overflow-hidden`}
          >
            {/* 顶部装饰条 */}
            <div className={`h-1 w-full ${colors.button.replace('hover:bg-', 'bg-').split(' ')[0]}`} />
            
            {/* 关闭按钮 */}
            <button
              onClick={onClose}
              disabled={isLoading}
              className="absolute top-4 right-4 p-1.5 rounded-lg text-zinc-500 hover:text-white 
                       hover:bg-white/[0.05] transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <X size={18} />
            </button>

            {/* 内容区 */}
            <div className="p-6 pt-5">
              {/* 图标和标题 */}
              <div className="flex items-start gap-4">
                <motion.div 
                  initial={{ scale: 0.8, opacity: 0 }}
                  animate={{ scale: 1, opacity: 1 }}
                  transition={{ delay: 0.1 }}
                  className={`flex-shrink-0 w-12 h-12 rounded-xl ${colors.iconBg} flex items-center justify-center`}
                >
                  {displayIcon}
                </motion.div>
                <div className="flex-1 min-w-0 pt-0.5">
                  <motion.h3 
                    initial={{ opacity: 0, x: -10 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: 0.15 }}
                    className="text-lg font-semibold text-white mb-2"
                  >
                    {title}
                  </motion.h3>
                  <motion.p 
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    transition={{ delay: 0.2 }}
                    className="text-sm text-zinc-400 leading-relaxed"
                  >
                    {message}
                  </motion.p>
                </div>
              </div>
            </div>

            {/* 操作按钮 */}
            <motion.div 
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.25 }}
              className="px-6 py-4 bg-[#1a1a1d]/50 border-t border-white/[0.05] flex items-center justify-end gap-3"
            >
              <button
                onClick={onClose}
                disabled={isLoading}
                className="px-4 py-2.5 text-sm text-zinc-400 hover:text-white rounded-lg
                         hover:bg-white/[0.05] transition-all disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {cancelText}
              </button>
              <button
                onClick={onConfirm}
                disabled={isLoading}
                className={`px-5 py-2.5 text-sm text-white rounded-lg ${colors.button}
                         transition-all disabled:opacity-70 disabled:cursor-not-allowed 
                         flex items-center gap-2 font-medium shadow-lg`}
              >
                {isLoading ? (
                  <>
                    <Loader2 size={14} className="animate-spin" />
                    <span>处理中...</span>
                  </>
                ) : (
                  <>
                    <RefreshCw size={14} />
                    <span>{confirmText}</span>
                  </>
                )}
              </button>
            </motion.div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

