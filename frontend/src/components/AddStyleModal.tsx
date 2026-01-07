/**
 * AddStyleModal - 添加风格弹窗组件
 * 
 * 使用 Portal 渲染到 body 最顶层
 * 左右布局：左侧预览图上传/生成，右侧名称和提示词
 */
import React, { useState, useCallback, useRef, useEffect } from 'react';
import ReactDOM from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  X,
  Upload,
  Sparkles,
  Loader2,
  Wand2,
  Palette,
  ImageIcon,
} from 'lucide-react';
import { api } from '@/services/api';
import { useNotificationContext } from '@/contexts/NotificationContext';
import { SSE_EVENTS, type AssetGeneratedPayload, type AssetFailedPayload } from '@/constants/sseEvents';

interface AddStyleModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (styleId: number) => void;
}

export default function AddStyleModal({
  isOpen,
  onClose,
  onSuccess,
}: AddStyleModalProps) {
  const [name, setName] = useState('');
  const [stylePrompt, setStylePrompt] = useState('');
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewPath, setPreviewPath] = useState<string>('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [generateProgress, setGenerateProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  
  const fileInputRef = useRef<HTMLInputElement>(null);
  const generateTaskIdRef = useRef<string | null>(null);
  
  // SSE 通知订阅
  const { subscribe } = useNotificationContext();

  const resetForm = useCallback(() => {
    setName('');
    setStylePrompt('');
    setPreviewUrl(null);
    setPreviewPath('');
    setError(null);
    setIsSubmitting(false);
    setIsGenerating(false);
    setGenerateProgress(0);
    generateTaskIdRef.current = null;
  }, []);

  // SSE 事件监听 - 监听风格预览图生成完成
  useEffect(() => {
    if (!isOpen) return;

    // 订阅素材生成完成事件
    const unsubGenerated = subscribe(SSE_EVENTS.ASSET.GENERATED, (payload) => {
      const { entity_type, entity_id, image_url, image_path } = payload as AssetGeneratedPayload;
      
      // 处理风格预览图生成（entity_type 可能是 'style' 或 'style_preview'）
      if (entity_type === 'style' || entity_type === 'style_preview') {
        console.log('📸 AddStyleModal: 收到风格预览图生成完成', entity_id);
        
        if (image_url) {
          setPreviewUrl(image_url);
        }
        if (image_path) {
          setPreviewPath(image_path);
        }
        setIsGenerating(false);
        setGenerateProgress(100);
      }
    });

    // 订阅素材生成失败事件
    const unsubFailed = subscribe(SSE_EVENTS.ASSET.FAILED, (payload) => {
      const { entity_type, error: errorMsg } = payload as AssetFailedPayload;
      
      if (entity_type === 'style' || entity_type === 'style_preview') {
        console.warn('❌ AddStyleModal: 风格预览图生成失败', errorMsg);
        setError('生成预览图失败，请重试');
        setIsGenerating(false);
        setGenerateProgress(0);
      }
    });

    return () => {
      unsubGenerated();
      unsubFailed();
    };
  }, [isOpen, subscribe]);

  const handleClose = useCallback(() => {
    resetForm();
    onClose();
  }, [resetForm, onClose]);

  const handleFileSelect = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
      setError('只支持 JPG、PNG、WebP 格式');
      return;
    }

    setError(null);

    // 预览
    const reader = new FileReader();
    reader.onload = (event) => {
      setPreviewUrl(event.target?.result as string);
    };
    reader.readAsDataURL(file);

    // 上传
    try {
      const result = await api.uploadStylePreview(file);
      if (result.success && result.image_path) {
        setPreviewPath(result.image_path);
      }
    } catch (err) {
      console.error('上传预览图失败:', err);
    }
  }, []);

  const handleDrop = useCallback(async (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (!file) return;

    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
      setError('只支持 JPG、PNG、WebP 格式');
      return;
    }

    setError(null);

    // 预览
    const reader = new FileReader();
    reader.onload = (event) => {
      setPreviewUrl(event.target?.result as string);
    };
    reader.readAsDataURL(file);

    // 上传
    try {
      const result = await api.uploadStylePreview(file);
      if (result.success && result.image_path) {
        setPreviewPath(result.image_path);
      }
    } catch (err) {
      console.error('上传预览图失败:', err);
    }
  }, []);

  // AI 生成预览图
  const handleGeneratePreview = useCallback(async () => {
    if (!stylePrompt.trim()) {
      setError('请先输入风格提示词');
      return;
    }

    setIsGenerating(true);
    setError(null);
    setGenerateProgress(0);

    // 模拟进度（因为后端是同步生成，前端模拟进度条）
    const progressInterval = setInterval(() => {
      setGenerateProgress((prev) => {
        if (prev >= 90) {
          clearInterval(progressInterval);
          return prev;
        }
        // 非线性增长，开始快后面慢
        const increment = Math.max(1, Math.floor((90 - prev) / 10));
        return prev + increment;
      });
    }, 500);

    try {
      const result = await api.generateStylePreview(stylePrompt);
      clearInterval(progressInterval);
      
      if (result.success) {
        setGenerateProgress(100);
        if (result.image_path) {
          setPreviewPath(result.image_path);
        }
        if (result.image_url) {
          setPreviewUrl(result.image_url);
        }
      } else {
        setError('生成预览图失败，请重试');
        setGenerateProgress(0);
      }
    } catch (err: any) {
      clearInterval(progressInterval);
      const errorMsg = err?.response?.data?.detail || '生成预览图失败，请重试';
      setError(errorMsg);
      setGenerateProgress(0);
      console.error('生成预览图失败:', err);
    } finally {
      setIsGenerating(false);
    }
  }, [stylePrompt]);

  const handleSubmit = useCallback(async () => {
    if (!name.trim()) {
      setError('请输入风格名称');
      return;
    }
    if (!stylePrompt.trim()) {
      setError('请输入风格提示词');
      return;
    }
    // 预览图必填验证
    if (!previewUrl && !previewPath) {
      setError('请上传或生成预览图');
      return;
    }

    setIsSubmitting(true);
    setError(null);

    try {
      const result = await api.createStyleTemplate({
        name: name.trim(),
        style_prompt: stylePrompt.trim(),
        description: stylePrompt.trim(),
        preview_image_path: previewPath || previewUrl || '',
      });

      if (result.success && result.data) {
        onSuccess(result.data.id);
        handleClose();
      } else {
        setError(result.message || '创建失败');
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail || '创建失败，请重试');
      console.error('创建风格失败:', err);
    } finally {
      setIsSubmitting(false);
    }
  }, [name, stylePrompt, previewPath, previewUrl, onSuccess, handleClose]);

  // 检查表单是否可提交
  const canSubmit = name.trim() && stylePrompt.trim() && (previewUrl || previewPath);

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
              width: '640px',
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
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                <div style={{
                  width: '32px',
                  height: '32px',
                  borderRadius: '8px',
                  background: 'linear-gradient(135deg, rgba(139, 92, 246, 0.2), rgba(167, 139, 250, 0.1))',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}>
                  <Palette size={16} color="#a78bfa" />
                </div>
                <h2 style={{
                  margin: 0,
                  fontSize: '16px',
                  fontWeight: 600,
                  color: '#fff',
                }}>添加风格</h2>
              </div>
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
              gap: '28px',
            }}>
              {/* 左侧 - 预览图上传/生成 */}
              <div style={{ flex: '0 0 200px' }}>
                <label style={{
                  display: 'block',
                  fontSize: '12px',
                  color: 'rgba(255, 255, 255, 0.5)',
                  marginBottom: '10px',
                }}>
                  预览图 <span style={{ color: '#f87171' }}>*</span>
                </label>
                
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={handleFileSelect}
                  style={{ display: 'none' }}
                />
                
                <div
                  onClick={() => !isGenerating && fileInputRef.current?.click()}
                  onDrop={handleDrop}
                  onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
                  onDragLeave={() => setIsDragging(false)}
                  style={{
                    width: '200px',
                    height: '200px',
                    borderRadius: '12px',
                    cursor: isGenerating ? 'wait' : 'pointer',
                    transition: 'all 0.3s',
                    overflow: 'hidden',
                    position: 'relative',
                    background: previewUrl 
                      ? 'transparent' 
                      : 'linear-gradient(135deg, rgba(139, 92, 246, 0.08), rgba(167, 139, 250, 0.05))',
                    border: previewUrl 
                      ? '2px solid rgba(139, 92, 246, 0.4)' 
                      : isDragging 
                        ? '2px dashed rgba(139, 92, 246, 0.6)' 
                        : '2px dashed rgba(255, 255, 255, 0.12)',
                  }}
                >
                  {isGenerating ? (
                    <div style={{
                      height: '100%',
                      display: 'flex',
                      flexDirection: 'column',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: '12px',
                      padding: '20px',
                    }}>
                      <div style={{
                        width: '48px',
                        height: '48px',
                        borderRadius: '50%',
                        border: '3px solid rgba(139, 92, 246, 0.2)',
                        borderTopColor: '#a78bfa',
                        animation: 'spin 1s linear infinite',
                      }} />
                      <span style={{
                        color: 'rgba(255, 255, 255, 0.7)',
                        fontSize: '12px',
                        fontWeight: 500,
                      }}>正在生成预览图...</span>
                      {/* 进度条 */}
                      <div style={{
                        width: '100%',
                        height: '4px',
                        background: 'rgba(255, 255, 255, 0.1)',
                        borderRadius: '2px',
                        overflow: 'hidden',
                      }}>
                        <div style={{
                          width: `${generateProgress}%`,
                          height: '100%',
                          background: 'linear-gradient(90deg, #8b5cf6, #a78bfa)',
                          borderRadius: '2px',
                          transition: 'width 0.3s ease',
                        }} />
                      </div>
                      <span style={{
                        color: 'rgba(255, 255, 255, 0.4)',
                        fontSize: '11px',
                      }}>{generateProgress}%</span>
                      <style>{`
                        @keyframes spin {
                          from { transform: rotate(0deg); }
                          to { transform: rotate(360deg); }
                        }
                      `}</style>
                    </div>
                  ) : previewUrl ? (
                    <>
                      <img
                        src={previewUrl}
                        alt="预览"
                        style={{
                          width: '100%',
                          height: '100%',
                          objectFit: 'cover',
                        }}
                      />
                      {/* 悬浮更换提示 */}
                      <div
                        style={{
                          position: 'absolute',
                          inset: 0,
                          background: 'rgba(0, 0, 0, 0.6)',
                          display: 'flex',
                          flexDirection: 'column',
                          alignItems: 'center',
                          justifyContent: 'center',
                          opacity: 0,
                          transition: 'opacity 0.2s',
                        }}
                        onMouseEnter={(e) => e.currentTarget.style.opacity = '1'}
                        onMouseLeave={(e) => e.currentTarget.style.opacity = '0'}
                      >
                        <Upload size={24} color="#fff" />
                        <span style={{ 
                          color: '#fff', 
                          fontSize: '12px', 
                          marginTop: '8px',
                          fontWeight: 500,
                        }}>点击更换</span>
                      </div>
                    </>
                  ) : (
                    <div style={{
                      height: '100%',
                      display: 'flex',
                      flexDirection: 'column',
                      alignItems: 'center',
                      justifyContent: 'center',
                      padding: '20px',
                    }}>
                      <div style={{
                        width: '48px',
                        height: '48px',
                        borderRadius: '12px',
                        background: 'rgba(255, 255, 255, 0.04)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        marginBottom: '12px',
                      }}>
                        <Upload size={22} color="rgba(255, 255, 255, 0.3)" />
                      </div>
                      <span style={{
                        color: 'rgba(255, 255, 255, 0.4)',
                        fontSize: '12px',
                        textAlign: 'center',
                      }}>点击或拖拽上传</span>
                    </div>
                  )}
                </div>

                {/* AI 生成按钮 */}
                <button
                  onClick={handleGeneratePreview}
                  disabled={isGenerating || !stylePrompt.trim()}
                  style={{
                    width: '100%',
                    marginTop: '12px',
                    padding: '10px 14px',
                    borderRadius: '10px',
                    border: 'none',
                    cursor: isGenerating || !stylePrompt.trim() ? 'not-allowed' : 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    gap: '8px',
                    fontSize: '13px',
                    fontWeight: 500,
                    transition: 'all 0.2s',
                    background: isGenerating || !stylePrompt.trim()
                      ? 'rgba(139, 92, 246, 0.15)'
                      : 'linear-gradient(135deg, rgba(139, 92, 246, 0.2), rgba(167, 139, 250, 0.15))',
                    color: isGenerating || !stylePrompt.trim()
                      ? 'rgba(255, 255, 255, 0.3)'
                      : '#c4b5fd',
                    boxShadow: isGenerating || !stylePrompt.trim()
                      ? 'none'
                      : '0 0 0 1px rgba(139, 92, 246, 0.2)',
                  }}
                >
                  {isGenerating ? (
                    <>
                      <Loader2 size={14} className="animate-spin" />
                      <span>生成中...</span>
                    </>
                  ) : (
                    <>
                      <Wand2 size={14} />
                      <span>AI 生成预览图</span>
                    </>
                  )}
                </button>
              </div>

              {/* 右侧 - 名称和提示词 */}
              <div style={{ 
                flex: 1,
                display: 'flex',
                flexDirection: 'column',
                gap: '18px',
              }}>
                {/* 风格名称 */}
                <div>
                  <label style={{
                    display: 'block',
                    fontSize: '12px',
                    color: 'rgba(255, 255, 255, 0.5)',
                    marginBottom: '8px',
                  }}>
                    风格名称 <span style={{ color: '#f87171' }}>*</span>
                  </label>
                  <input
                    type="text"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="例如：赛博朋克风格"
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

                {/* 风格提示词 */}
                <div style={{ flex: 1, display: 'flex', flexDirection: 'column' }}>
                  <label style={{
                    display: 'block',
                    fontSize: '12px',
                    color: 'rgba(255, 255, 255, 0.5)',
                    marginBottom: '8px',
                  }}>
                    风格提示词 <span style={{ color: '#f87171' }}>*</span>
                  </label>
                  <textarea
                    value={stylePrompt}
                    onChange={(e) => setStylePrompt(e.target.value)}
                    placeholder="描述风格特点，例如：霓虹灯光效果，深蓝紫色调，高对比度，未来科技感，赛博朋克城市氛围，电子元素，高清细节"
                    style={{
                      flex: 1,
                      minHeight: '140px',
                      padding: '12px 14px',
                      background: 'rgba(255, 255, 255, 0.04)',
                      border: '1px solid rgba(255, 255, 255, 0.1)',
                      borderRadius: '10px',
                      color: '#fff',
                      fontSize: '13px',
                      lineHeight: 1.6,
                      outline: 'none',
                      resize: 'none',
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
                  <p style={{
                    margin: '8px 0 0',
                    fontSize: '11px',
                    color: 'rgba(255, 255, 255, 0.3)',
                  }}>
                    详细描述风格特征，将用于 AI 生成图片时作为风格参考
                  </p>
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
                disabled={isSubmitting || !canSubmit}
                style={{
                  padding: '10px 20px',
                  borderRadius: '8px',
                  border: 'none',
                  background: isSubmitting || !canSubmit
                    ? 'rgba(139, 92, 246, 0.25)'
                    : 'linear-gradient(135deg, #8b5cf6, #a78bfa)',
                  color: isSubmitting || !canSubmit
                    ? 'rgba(255, 255, 255, 0.4)'
                    : '#fff',
                  fontSize: '13px',
                  fontWeight: 500,
                  cursor: isSubmitting || !canSubmit 
                    ? 'not-allowed' 
                    : 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                  transition: 'all 0.2s',
                  boxShadow: isSubmitting || !canSubmit
                    ? 'none'
                    : '0 4px 12px rgba(139, 92, 246, 0.3)',
                }}
              >
                {isSubmitting ? (
                  <>
                    <Loader2 size={14} className="animate-spin" />
                    <span>创建中</span>
                  </>
                ) : (
                  <>
                    <Sparkles size={14} />
                    <span>添加风格</span>
                  </>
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

