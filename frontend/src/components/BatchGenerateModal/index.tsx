/**
 * BatchGenerateModal - 批量生成进度弹窗
 * 
 * 用于显示批量生成任务的提交状态
 * 使用 Portal 渲染到 body，确保弹窗居中显示
 */
import React from 'react';
import { createPortal } from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { Loader2, CheckCircle, XCircle } from 'lucide-react';

export type BatchGenerateStatus = 'submitting' | 'success' | 'error';

interface BatchGenerateModalProps {
  isOpen: boolean;
  status: BatchGenerateStatus;
  title: string;
  message: string;
  onClose: () => void;
}

export default function BatchGenerateModal({
  isOpen,
  status,
  title,
  message,
  onClose,
}: BatchGenerateModalProps) {
  // 自动关闭成功/错误状态
  React.useEffect(() => {
    if (status === 'success' || status === 'error') {
      const timer = setTimeout(onClose, 2000);
      return () => clearTimeout(timer);
    }
  }, [status, onClose]);

  // 使用 Portal 渲染到 body，避免被父容器的 transform 影响定位
  return createPortal(
    <AnimatePresence>
      {isOpen && (
        <>
          {/* 遮罩层 */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black/60 backdrop-blur-sm z-[9999]"
            onClick={status !== 'submitting' ? onClose : undefined}
          />

          {/* 弹窗内容 */}
          <motion.div
            initial={{ opacity: 0, scale: 0.9, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.9, y: 20 }}
            transition={{ type: 'spring', stiffness: 300, damping: 25 }}
            className="fixed top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 z-[9999]"
          >
            <div className="w-[280px] bg-[#1a1a1f] border border-white/[0.08] rounded-2xl shadow-2xl shadow-black/50 overflow-hidden">
              {/* 顶部渐变装饰 */}
              <div className="h-1 bg-gradient-to-r from-violet-500 via-fuchsia-500 to-violet-500" />

              <div className="p-6 flex flex-col items-center text-center">
                {/* 状态图标 */}
                <div className="mb-4">
                  {status === 'submitting' && (
                    <motion.div
                      animate={{ rotate: 360 }}
                      transition={{ duration: 1, repeat: Infinity, ease: 'linear' }}
                      className="w-14 h-14 rounded-full bg-gradient-to-br from-violet-500/20 to-fuchsia-500/20 flex items-center justify-center"
                    >
                      <Loader2 size={28} className="text-violet-400" />
                    </motion.div>
                  )}
                  {status === 'success' && (
                    <motion.div
                      initial={{ scale: 0 }}
                      animate={{ scale: 1 }}
                      transition={{ type: 'spring', stiffness: 400, damping: 15 }}
                      className="w-14 h-14 rounded-full bg-emerald-500/20 flex items-center justify-center"
                    >
                      <CheckCircle size={28} className="text-emerald-400" />
                    </motion.div>
                  )}
                  {status === 'error' && (
                    <motion.div
                      initial={{ scale: 0 }}
                      animate={{ scale: 1 }}
                      transition={{ type: 'spring', stiffness: 400, damping: 15 }}
                      className="w-14 h-14 rounded-full bg-red-500/20 flex items-center justify-center"
                    >
                      <XCircle size={28} className="text-red-400" />
                    </motion.div>
                  )}
                </div>

                {/* 标题 */}
                <h3 className="text-white font-medium mb-1">{title}</h3>

                {/* 消息 */}
                <p className="text-white/50 text-sm">{message}</p>

                {/* 提交中的脉冲动画 */}
                {status === 'submitting' && (
                  <div className="mt-4 flex items-center gap-1">
                    {[0, 1, 2].map((i) => (
                      <motion.div
                        key={i}
                        className="w-1.5 h-1.5 rounded-full bg-violet-400"
                        animate={{ opacity: [0.3, 1, 0.3] }}
                        transition={{
                          duration: 1,
                          repeat: Infinity,
                          delay: i * 0.2,
                        }}
                      />
                    ))}
                  </div>
                )}
              </div>
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>,
    document.body
  );
}

