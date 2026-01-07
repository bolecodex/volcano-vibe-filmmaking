/**
 * EditCharacterModal - 编辑角色弹窗组件
 * 
 * 使用 Portal 渲染到 body 最顶层
 * 简洁布局：编辑名字和描述词
 */
import React, { useState, useCallback, useEffect } from 'react';
import ReactDOM from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  X,
  Loader2,
  User,
} from 'lucide-react';

interface EditCharacterModalProps {
  isOpen: boolean;
  onClose: () => void;
  characterId: number;
  initialName: string;
  initialPrompt: string;
  imageUrl?: string | null;
  onSuccess: () => void;
}

export default function EditCharacterModal({
  isOpen,
  onClose,
  characterId,
  initialName,
  initialPrompt,
  imageUrl,
  onSuccess,
}: EditCharacterModalProps) {
  const [name, setName] = useState(initialName);
  const [prompt, setPrompt] = useState(initialPrompt);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // 重置表单
  useEffect(() => {
    if (isOpen) {
      setName(initialName);
      setPrompt(initialPrompt);
      setError(null);
    }
  }, [isOpen, initialName, initialPrompt]);

  const handleClose = useCallback(() => {
    onClose();
  }, [onClose]);

  const handleNameChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    setName(e.target.value);
  }, []);

  const handleSubmit = useCallback(async () => {
    if (!name.trim()) {
      setError('请输入角色名称');
      return;
    }

    setIsSubmitting(true);
    setError(null);

    try {
      // 使用独立路由更新角色，不需要 project_id
      const response = await fetch(
        `http://127.0.0.1:8765/api/characters/${characterId}`,
        {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            name: name.trim(),
            prompt: prompt.trim(),
          }),
        }
      );

      const result = await response.json();

      if (result.success) {
        onSuccess();
        handleClose();
      } else {
        setError(result.message || '更新失败');
      }
    } catch (err) {
      setError('网络错误，请重试');
      console.error('更新角色失败:', err);
    } finally {
      setIsSubmitting(false);
    }
  }, [name, prompt, characterId, onSuccess, handleClose]);

  const handleBackdropClick = useCallback((e: React.MouseEvent) => {
    if (e.target === e.currentTarget) {
      handleClose();
    }
  }, [handleClose]);

  if (!isOpen) return null;

  const modalContent = (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2 }}
          onClick={handleBackdropClick}
          style={{
            position: 'fixed',
            inset: 0,
            zIndex: 9999,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            background: 'rgba(0, 0, 0, 0.85)',
            backdropFilter: 'blur(8px)',
          }}
        >
          <motion.div
            initial={{ scale: 0.9, opacity: 0, y: 20 }}
            animate={{ scale: 1, opacity: 1, y: 0 }}
            exit={{ scale: 0.9, opacity: 0, y: 20 }}
            transition={{ type: 'spring', damping: 25, stiffness: 300 }}
            onClick={(e) => e.stopPropagation()}
            style={{
              width: '480px',
              maxWidth: '90vw',
              background: 'linear-gradient(145deg, #1a1a2e, #16162a)',
              borderRadius: '16px',
              border: '1px solid rgba(255, 255, 255, 0.1)',
              boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.5)',
              overflow: 'hidden',
            }}
          >
            {/* 标题栏 */}
            <div style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              padding: '16px 20px',
              borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
            }}>
              <h2 style={{
                margin: 0,
                fontSize: '16px',
                fontWeight: 600,
                color: '#fff',
              }}>编辑角色</h2>
              <button
                onClick={handleClose}
                style={{
                  background: 'none',
                  border: 'none',
                  padding: '6px',
                  borderRadius: '8px',
                  color: 'rgba(255, 255, 255, 0.5)',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  transition: 'all 0.2s',
                }}
                onMouseEnter={(e) => {
                  e.currentTarget.style.background = 'rgba(255, 255, 255, 0.1)';
                  e.currentTarget.style.color = '#fff';
                }}
                onMouseLeave={(e) => {
                  e.currentTarget.style.background = 'none';
                  e.currentTarget.style.color = 'rgba(255, 255, 255, 0.5)';
                }}
              >
                <X size={18} />
              </button>
            </div>

            {/* 内容区 - 左右布局 */}
            <div style={{
              display: 'flex',
              padding: '24px',
              gap: '24px',
            }}>
              {/* 左侧 - 角色头像预览 */}
              <div style={{ 
                flex: '0 0 120px',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
              }}>
                <div style={{
                  width: '120px',
                  height: '150px',
                  borderRadius: '12px',
                  overflow: 'hidden',
                  background: 'rgba(255, 255, 255, 0.03)',
                  border: '1px solid rgba(255, 255, 255, 0.1)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}>
                  {imageUrl ? (
                    <img
                      src={imageUrl}
                      alt={name}
                      style={{
                        width: '100%',
                        height: '100%',
                        objectFit: 'cover',
                        objectPosition: 'top',
                      }}
                    />
                  ) : (
                    <User size={40} color="rgba(255, 255, 255, 0.15)" />
                  )}
                </div>
              </div>

              {/* 右侧 - 编辑表单 */}
              <div style={{ 
                flex: 1,
                display: 'flex',
                flexDirection: 'column',
                gap: '18px',
              }}>
                {/* 角色名称 */}
                <div>
                  <label style={{
                    display: 'block',
                    fontSize: '12px',
                    color: 'rgba(255, 255, 255, 0.5)',
                    marginBottom: '8px',
                  }}>
                    角色名称 <span style={{ color: '#f87171' }}>*</span>
                  </label>
                  <input
                    type="text"
                    value={name}
                    onChange={handleNameChange}
                    placeholder="输入名称"
                    style={{
                      width: '100%',
                      padding: '12px 14px',
                      background: 'rgba(255, 255, 255, 0.04)',
                      border: '1px solid rgba(255, 255, 255, 0.1)',
                      borderRadius: '10px',
                      color: '#fff',
                      fontSize: '14px',
                      outline: 'none',
                      transition: 'all 0.2s',
                      boxSizing: 'border-box',
                    }}
                    onFocus={(e) => {
                      e.currentTarget.style.borderColor = 'rgba(139, 92, 246, 0.5)';
                      e.currentTarget.style.background = 'rgba(255, 255, 255, 0.06)';
                    }}
                    onBlur={(e) => {
                      e.currentTarget.style.borderColor = 'rgba(255, 255, 255, 0.1)';
                      e.currentTarget.style.background = 'rgba(255, 255, 255, 0.04)';
                    }}
                  />
                </div>

                {/* 描述词 */}
                <div>
                  <label style={{
                    display: 'block',
                    fontSize: '12px',
                    color: 'rgba(255, 255, 255, 0.5)',
                    marginBottom: '8px',
                  }}>
                    描述词
                  </label>
                  <textarea
                    value={prompt}
                    onChange={(e) => setPrompt(e.target.value)}
                    placeholder="角色的外观、性格等描述，用于生成图片..."
                    rows={4}
                    style={{
                      width: '100%',
                      padding: '12px 14px',
                      background: 'rgba(255, 255, 255, 0.04)',
                      border: '1px solid rgba(255, 255, 255, 0.1)',
                      borderRadius: '10px',
                      color: '#fff',
                      fontSize: '13px',
                      outline: 'none',
                      transition: 'all 0.2s',
                      boxSizing: 'border-box',
                      resize: 'none',
                      lineHeight: 1.6,
                    }}
                    onFocus={(e) => {
                      e.currentTarget.style.borderColor = 'rgba(139, 92, 246, 0.5)';
                      e.currentTarget.style.background = 'rgba(255, 255, 255, 0.06)';
                    }}
                    onBlur={(e) => {
                      e.currentTarget.style.borderColor = 'rgba(255, 255, 255, 0.1)';
                      e.currentTarget.style.background = 'rgba(255, 255, 255, 0.04)';
                    }}
                  />
                </div>

                {/* 错误提示 */}
                {error && (
                  <div style={{
                    padding: '10px 12px',
                    background: 'rgba(248, 113, 113, 0.1)',
                    borderRadius: '8px',
                    fontSize: '12px',
                    color: '#fca5a5',
                  }}>
                    {error}
                  </div>
                )}
              </div>
            </div>

            {/* 底部按钮 */}
            <div style={{
              display: 'flex',
              justifyContent: 'flex-end',
              gap: '10px',
              padding: '16px 24px',
              borderTop: '1px solid rgba(255, 255, 255, 0.06)',
            }}>
              <button
                onClick={handleClose}
                disabled={isSubmitting}
                style={{
                  padding: '10px 18px',
                  borderRadius: '8px',
                  border: 'none',
                  background: 'transparent',
                  color: 'rgba(255, 255, 255, 0.5)',
                  fontSize: '13px',
                  cursor: 'pointer',
                  transition: 'all 0.2s',
                }}
                onMouseEnter={(e) => {
                  e.currentTarget.style.background = 'rgba(255, 255, 255, 0.05)';
                  e.currentTarget.style.color = '#fff';
                }}
                onMouseLeave={(e) => {
                  e.currentTarget.style.background = 'transparent';
                  e.currentTarget.style.color = 'rgba(255, 255, 255, 0.5)';
                }}
              >
                取消
              </button>
              <button
                onClick={handleSubmit}
                disabled={isSubmitting || !name.trim()}
                style={{
                  padding: '10px 20px',
                  borderRadius: '8px',
                  border: 'none',
                  background: isSubmitting || !name.trim()
                    ? 'rgba(139, 92, 246, 0.25)'
                    : 'linear-gradient(135deg, #8b5cf6, #a78bfa)',
                  color: isSubmitting || !name.trim()
                    ? 'rgba(255, 255, 255, 0.4)'
                    : '#fff',
                  fontSize: '13px',
                  fontWeight: 500,
                  cursor: isSubmitting || !name.trim() 
                    ? 'not-allowed' 
                    : 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                  transition: 'all 0.2s',
                  boxShadow: isSubmitting || !name.trim()
                    ? 'none'
                    : '0 4px 12px rgba(139, 92, 246, 0.3)',
                }}
              >
                {isSubmitting ? (
                  <>
                    <Loader2 size={14} className="animate-spin" />
                    <span>保存中</span>
                  </>
                ) : (
                  <span>保存更改</span>
                )}
              </button>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );

  // 使用 Portal 渲染到 body 最顶层
  return ReactDOM.createPortal(modalContent, document.body);
}

