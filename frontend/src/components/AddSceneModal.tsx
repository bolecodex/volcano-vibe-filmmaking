/**
 * AddSceneModal - 添加场景弹窗组件
 * 
 * 使用 Portal 渲染到 body 最顶层
 * 左右布局：左侧图片上传（16:9），右侧名称和风格选项
 */
import React, { useState, useCallback, useRef } from 'react';
import ReactDOM from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  X,
  Upload,
  Sparkles,
  Image as ImageIcon,
  Loader2,
} from 'lucide-react';

interface AddSceneModalProps {
  isOpen: boolean;
  onClose: () => void;
  projectId: string;
  hasStyleAnchor: boolean;
  projectStyleName?: string;
  onSuccess: (sceneId: number, isRedrawing: boolean) => void;
}

export default function AddSceneModal({
  isOpen,
  onClose,
  projectId,
  hasStyleAnchor,
  projectStyleName = '',
  onSuccess,
}: AddSceneModalProps) {
  const [name, setName] = useState('');
  const [useProjectStyle, setUseProjectStyle] = useState(hasStyleAnchor);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  
  const fileInputRef = useRef<HTMLInputElement>(null);
  const isSubmittingRef = useRef(false);  // 防止重复提交

  const resetForm = useCallback(() => {
    setName('');
    setUseProjectStyle(hasStyleAnchor);
    setSelectedFile(null);
    setPreviewUrl(null);
    setError(null);
    setIsSubmitting(false);
    isSubmittingRef.current = false;
  }, [hasStyleAnchor]);

  const handleClose = useCallback(() => {
    resetForm();
    onClose();
  }, [resetForm, onClose]);

  const handleFileSelect = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
      setError('只支持 JPG、PNG、WebP 格式');
      return;
    }

    setSelectedFile(file);
    setError(null);

    const reader = new FileReader();
    reader.onload = (event) => {
      setPreviewUrl(event.target?.result as string);
    };
    reader.readAsDataURL(file);
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (!file) return;

    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
      setError('只支持 JPG、PNG、WebP 格式');
      return;
    }

    setSelectedFile(file);
    setError(null);

    const reader = new FileReader();
    reader.onload = (event) => {
      setPreviewUrl(event.target?.result as string);
    };
    reader.readAsDataURL(file);
  }, []);

  const handleNameChange = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    setName(e.target.value);
  }, []);

  const handleSubmit = useCallback(async () => {
    // 防止重复提交
    if (isSubmittingRef.current) {
      console.log('⚠️ AddSceneModal: 正在提交中，忽略重复点击');
      return;
    }
    
    if (!name.trim()) {
      setError('请输入场景名称');
      return;
    }
    if (!selectedFile) {
      setError('请上传场景图片');
      return;
    }

    isSubmittingRef.current = true;
    setIsSubmitting(true);
    setError(null);

    try {
      const formData = new FormData();
      formData.append('name', name.trim());
      formData.append('use_project_style', String(useProjectStyle));
      formData.append('file', selectedFile);

      const response = await fetch(
        `http://127.0.0.1:8765/api/projects/${projectId}/scenes/with-image`,
        {
          method: 'POST',
          body: formData,
        }
      );

      const result = await response.json();

      if (result.success) {
        onSuccess(result.scene_id, result.is_redrawing);
        handleClose();
      } else {
        setError(result.message || '创建失败');
        isSubmittingRef.current = false;  // 失败后允许重试
      }
    } catch (err) {
      setError('网络错误，请重试');
      console.error('创建场景失败:', err);
      isSubmittingRef.current = false;  // 失败后允许重试
    } finally {
      setIsSubmitting(false);
    }
  }, [name, selectedFile, useProjectStyle, projectId, onSuccess, handleClose]);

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
              width: '620px',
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
              }}>添加场景</h2>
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
              {/* 左侧 - 图片上传（16:9 比例） */}
              <div style={{ flex: '0 0 280px' }}>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={handleFileSelect}
                  style={{ display: 'none' }}
                />
                
                <div
                  onClick={() => fileInputRef.current?.click()}
                  onDrop={handleDrop}
                  onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
                  onDragLeave={() => setIsDragging(false)}
                  style={{
                    width: '280px',
                    height: '157px', // 16:9 比例
                    borderRadius: '12px',
                    cursor: 'pointer',
                    transition: 'all 0.3s',
                    overflow: 'hidden',
                    position: 'relative',
                    background: previewUrl 
                      ? 'transparent' 
                      : 'linear-gradient(135deg, rgba(168, 85, 247, 0.1), rgba(6, 182, 212, 0.1))',
                    border: previewUrl 
                      ? '2px solid rgba(168, 85, 247, 0.5)' 
                      : isDragging 
                        ? '2px dashed rgba(168, 85, 247, 0.6)' 
                        : '2px dashed rgba(255, 255, 255, 0.15)',
                  }}
                >
                  {previewUrl ? (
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
                        background: 'rgba(255, 255, 255, 0.05)',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        marginBottom: '12px',
                      }}>
                        <Upload size={22} color="rgba(255, 255, 255, 0.4)" />
                      </div>
                      <span style={{
                        color: 'rgba(255, 255, 255, 0.5)',
                        fontSize: '12px',
                        marginBottom: '4px',
                      }}>点击或拖拽上传</span>
                      <span style={{
                        color: 'rgba(255, 255, 255, 0.3)',
                        fontSize: '11px',
                      }}>JPG / PNG / WebP</span>
                    </div>
                  )}
                </div>
              </div>

              {/* 右侧 - 名称和风格选项 */}
              <div style={{ 
                flex: 1,
                display: 'flex',
                flexDirection: 'column',
                gap: '18px',
              }}>
                {/* 场景名称 */}
                <div>
                  <label style={{
                    display: 'block',
                    fontSize: '12px',
                    color: 'rgba(255, 255, 255, 0.5)',
                    marginBottom: '8px',
                  }}>
                    场景名称 <span style={{ color: '#f87171' }}>*</span>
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

                {/* 风格选项 - 简约切换按钮 */}
                <div>
                  <label style={{
                    display: 'block',
                    fontSize: '12px',
                    color: 'rgba(255, 255, 255, 0.5)',
                    marginBottom: '10px',
                  }}>
                    图片处理
                  </label>
                  
                  <div style={{
                    display: 'flex',
                    background: 'rgba(255, 255, 255, 0.04)',
                    borderRadius: '10px',
                    padding: '4px',
                    gap: '4px',
                  }}>
                    {/* 风格重绘 */}
                    <button
                      onClick={() => hasStyleAnchor && setUseProjectStyle(true)}
                      disabled={!hasStyleAnchor}
                      style={{
                        flex: 1,
                        padding: '10px 12px',
                        borderRadius: '8px',
                        border: 'none',
                        cursor: hasStyleAnchor ? 'pointer' : 'not-allowed',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        gap: '6px',
                        fontSize: '13px',
                        fontWeight: 500,
                        transition: 'all 0.2s',
                        background: useProjectStyle && hasStyleAnchor 
                          ? 'linear-gradient(135deg, rgba(168, 85, 247, 0.3), rgba(192, 132, 252, 0.2))' 
                          : 'transparent',
                        color: useProjectStyle && hasStyleAnchor 
                          ? '#d8b4fe' 
                          : hasStyleAnchor 
                            ? 'rgba(255, 255, 255, 0.5)' 
                            : 'rgba(255, 255, 255, 0.25)',
                        boxShadow: useProjectStyle && hasStyleAnchor 
                          ? '0 0 0 1px rgba(168, 85, 247, 0.3)' 
                          : 'none',
                      }}
                    >
                      <Sparkles size={14} />
                      <span>风格重绘</span>
                    </button>

                    {/* 使用原图 */}
                    <button
                      onClick={() => setUseProjectStyle(false)}
                      style={{
                        flex: 1,
                        padding: '10px 12px',
                        borderRadius: '8px',
                        border: 'none',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        gap: '6px',
                        fontSize: '13px',
                        fontWeight: 500,
                        transition: 'all 0.2s',
                        background: !useProjectStyle 
                          ? 'linear-gradient(135deg, rgba(6, 182, 212, 0.3), rgba(34, 211, 238, 0.2))' 
                          : 'transparent',
                        color: !useProjectStyle 
                          ? '#67e8f9' 
                          : 'rgba(255, 255, 255, 0.5)',
                        boxShadow: !useProjectStyle 
                          ? '0 0 0 1px rgba(6, 182, 212, 0.3)' 
                          : 'none',
                      }}
                    >
                      <ImageIcon size={14} />
                      <span>使用原图</span>
                    </button>
                  </div>

                  {/* 风格说明 */}
                  <p style={{
                    margin: '10px 0 0',
                    fontSize: '11px',
                    color: 'rgba(255, 255, 255, 0.35)',
                    lineHeight: 1.5,
                  }}>
                    {useProjectStyle && hasStyleAnchor ? (
                      <>使用「<span style={{ color: '#d8b4fe' }}>{projectStyleName || '项目风格'}</span>」重绘，保持画风统一</>
                    ) : !hasStyleAnchor ? (
                      <>项目暂未设置风格，将使用原图</>
                    ) : (
                      <>保持上传图片的原始风格</>
                    )}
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
                disabled={isSubmitting || !name.trim() || !selectedFile}
                style={{
                  padding: '10px 20px',
                  borderRadius: '8px',
                  border: 'none',
                  background: isSubmitting || !name.trim() || !selectedFile
                    ? 'rgba(168, 85, 247, 0.25)'
                    : 'linear-gradient(135deg, #a855f7, #c084fc)',
                  color: isSubmitting || !name.trim() || !selectedFile
                    ? 'rgba(255, 255, 255, 0.4)'
                    : '#fff',
                  fontSize: '13px',
                  fontWeight: 500,
                  cursor: isSubmitting || !name.trim() || !selectedFile 
                    ? 'not-allowed' 
                    : 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                  transition: 'all 0.2s',
                  boxShadow: isSubmitting || !name.trim() || !selectedFile
                    ? 'none'
                    : '0 4px 12px rgba(168, 85, 247, 0.3)',
                }}
              >
                {isSubmitting ? (
                  <>
                    <Loader2 size={14} className="animate-spin" />
                    <span>创建中</span>
                  </>
                ) : (
                  <span>创建场景</span>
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

