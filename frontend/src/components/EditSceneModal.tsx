/**
 * EditSceneModal - 编辑场景弹窗组件
 * 
 * 使用 Portal 渲染到 body 最顶层
 * 支持编辑场景主图或角度图的名称和描述词
 */
import React, { useState, useCallback, useEffect } from 'react';
import ReactDOM from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  X,
  Loader2,
  MapPin,
} from 'lucide-react';

interface EditSceneModalProps {
  isOpen: boolean;
  onClose: () => void;
  sceneId: number;
  initialName: string;
  initialPrompt: string;
  imageUrl?: string | null;
  angleIndex: number;  // -1 = 主图, >=0 = 角度图
  angleName?: string;  // 角度名称（仅角度图时使用）
  onSuccess: () => void;
}

export default function EditSceneModal({
  isOpen,
  onClose,
  sceneId,
  initialName,
  initialPrompt,
  imageUrl,
  angleIndex,
  angleName = '',
  onSuccess,
}: EditSceneModalProps) {
  const [name, setName] = useState(initialName);
  const [prompt, setPrompt] = useState(initialPrompt);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const isMainImage = angleIndex === -1;
  const title = isMainImage ? '编辑场景' : `编辑角度 · ${angleName}`;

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
      setError(isMainImage ? '请输入场景名称' : '请输入角度名称');
      return;
    }

    setIsSubmitting(true);
    setError(null);

    try {
      // 根据是主图还是角度图调用不同接口
      const url = isMainImage
        ? `http://127.0.0.1:8765/api/projects/scenes/${sceneId}`
        : `http://127.0.0.1:8765/api/projects/scenes/${sceneId}/angles/${angleIndex}`;

      const body = isMainImage
        ? { name: name.trim(), prompt: prompt.trim() }
        : { angle_name: name.trim(), prompt: prompt.trim() };

      const response = await fetch(url, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(body),
      });

      const result = await response.json();

      if (result.success) {
        onSuccess();
        handleClose();
      } else {
        setError(result.message || '更新失败');
      }
    } catch (err) {
      setError('网络错误，请重试');
      console.error('更新场景失败:', err);
    } finally {
      setIsSubmitting(false);
    }
  }, [name, prompt, sceneId, angleIndex, isMainImage, onSuccess, handleClose]);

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
              width: '520px',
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
              }}>{title}</h2>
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
              {/* 左侧 - 图片预览（16:9） */}
              <div style={{ 
                flex: '0 0 200px',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
              }}>
                <div style={{
                  width: '200px',
                  height: '112px', // 16:9 比例
                  borderRadius: '10px',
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
                      }}
                    />
                  ) : (
                    <MapPin size={32} color="rgba(255, 255, 255, 0.15)" />
                  )}
                </div>
                {/* 当前视图标签 */}
                <span style={{
                  marginTop: '10px',
                  fontSize: '11px',
                  color: 'rgba(255, 255, 255, 0.4)',
                  padding: '4px 10px',
                  background: 'rgba(255, 255, 255, 0.04)',
                  borderRadius: '6px',
                }}>
                  {isMainImage ? '主图' : angleName}
                </span>
              </div>

              {/* 右侧 - 编辑表单 */}
              <div style={{ 
                flex: 1,
                display: 'flex',
                flexDirection: 'column',
                gap: '18px',
              }}>
                {/* 名称 */}
                <div>
                  <label style={{
                    display: 'block',
                    fontSize: '12px',
                    color: 'rgba(255, 255, 255, 0.5)',
                    marginBottom: '8px',
                  }}>
                    {isMainImage ? '场景名称' : '角度名称'} <span style={{ color: '#f87171' }}>*</span>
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
                      e.currentTarget.style.borderColor = 'rgba(168, 85, 247, 0.5)';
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
                    placeholder={isMainImage 
                      ? "场景的环境、氛围、光线等描述，用于生成图片..." 
                      : "该角度的视角、构图描述..."
                    }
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
                      e.currentTarget.style.borderColor = 'rgba(168, 85, 247, 0.5)';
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
                    ? 'rgba(168, 85, 247, 0.25)'
                    : 'linear-gradient(135deg, #a855f7, #c084fc)',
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
                    : '0 4px 12px rgba(168, 85, 247, 0.3)',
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

