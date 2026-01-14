/**
 * StyleTab - 美术风格 Tab 组件
 * 
 * 左右布局：左侧当前风格展示（或空状态提示），右侧风格库选择
 * 支持空项目手动选择风格
 */
import React, { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Loader2, Palette, Plus, Trash2, Sparkles } from 'lucide-react';
import { api } from '@/services/api';
import type { StyleTemplateItem } from '@/types/novelAnalyzer';
import AddStyleModal from '@/components/AddStyleModal';
import ConfirmModal from '@/components/ConfirmModal';
import { getImageUrl } from '@/utils/imageUrl';

// 样式数据类型
interface StyleData {
  synopsis?: {
    title?: string;
    genre?: string;
    summary?: string;
  };
  style?: {
    base_style?: string;
    matched_style_name?: string;
    matched_style_description?: string;
    matched_style_image?: string;
    style_keywords?: string[];
    detailed_prompt?: string;
    detailed_description?: string;
    preview_image_path?: string;
    style_prompt?: string;
    negative_prompt?: string;
    art_style?: string;
    template_id?: number;
  };
}

interface StyleTabProps {
  styleData: StyleData | null;
  isLoading: boolean;
  projectId?: string | null;
}

export default function StyleTab({ styleData, isLoading, projectId }: StyleTabProps) {
  const [styleTemplates, setStyleTemplates] = useState<StyleTemplateItem[]>([]);
  const [selectedTemplateId, setSelectedTemplateId] = useState<number | null>(null);
  const [currentStyleData, setCurrentStyleData] = useState<any>(null);
  const [applyingId, setApplyingId] = useState<number | null>(null);
  const [showAddStyle, setShowAddStyle] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [hoveringId, setHoveringId] = useState<number | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [isLoadingTemplates, setIsLoadingTemplates] = useState(false);

  // 加载项目风格（获取 template_id）
  const loadProjectStyle = useCallback(async () => {
    if (!projectId) return;
    try {
      const response = await api.getProjectStyle(projectId);
      if (response.success && response.data) {
        setCurrentStyleData(response.data);
        if (response.data.template_id) {
          setSelectedTemplateId(response.data.template_id);
        }
      }
    } catch (err) {
      console.error('加载项目风格失败:', err);
    }
  }, [projectId]);

  // 加载风格模版
  const loadStyleTemplates = useCallback(async () => {
    setIsLoadingTemplates(true);
    try {
      const response = await api.getStyleTemplates({ limit: 50 });
      if (response.success) {
        setStyleTemplates(response.data || []);
      }
    } catch (err) {
      console.error('加载风格模版失败:', err);
    } finally {
      setIsLoadingTemplates(false);
    }
  }, []);

  // 初始化时始终加载风格库
  useEffect(() => {
    if (projectId) {
      loadStyleTemplates();
      loadProjectStyle();
    }
  }, [projectId, loadStyleTemplates, loadProjectStyle]);

  // 应用风格模版
  const handleApplyTemplate = async (template: StyleTemplateItem) => {
    if (!projectId || applyingId) return;
    
    setApplyingId(template.id);
    try {
      const response = await api.applyStyleTemplate(projectId, template.id);
      if (response.success) {
        setSelectedTemplateId(template.id);
        await loadProjectStyle();
      }
    } catch (err) {
      console.error('应用风格模版失败:', err);
    } finally {
      setApplyingId(null);
    }
  };

  // 转换本地路径为可访问的 URL（使用统一的工具函数）
  const toAccessibleUrl = (path: string | undefined | null): string | null => {
    return getImageUrl(path, path);
  };

  // 获取模板预览图
  const getTemplatePreview = (template: StyleTemplateItem) => {
    const rawPath = template.preview_image_path || 
           template.preview_image || 
           (template.reference_images && template.reference_images[0]) || 
           null;
    return toAccessibleUrl(rawPath);
  };

  // 显示删除确认弹窗
  const handleDeleteStyle = (styleId: number, e: React.MouseEvent) => {
    e.stopPropagation();
    if (deletingId) return;
    setConfirmDeleteId(styleId);
  };

  // 确认删除风格模板
  const confirmDelete = async () => {
    if (!confirmDeleteId || deletingId) return;
    
    setDeletingId(confirmDeleteId);
    setConfirmDeleteId(null);
    
    try {
      const response = await api.deleteStyleTemplate(confirmDeleteId);
      if (response.success) {
        // 重新加载风格列表
        await loadStyleTemplates();
      }
    } catch (err: any) {
      console.error('删除风格失败:', err);
    } finally {
      setDeletingId(null);
    }
  };

  // 添加风格成功回调
  const handleAddStyleSuccess = useCallback(async () => {
    // 重新加载风格列表
    await loadStyleTemplates();
  }, [loadStyleTemplates]);

  // 判断是否有有效的风格数据
  const hasValidStyle = !!(
    currentStyleData?.template_id ||
    currentStyleData?.style_prompt ||
    (styleData?.style && 
      ((styleData.style as any).base_style || 
       (styleData.style as any).matched_style_name || 
       (styleData.style as any).detailed_prompt ||
       (styleData.style as any).style_prompt))
  );

  // 加载中状态（只在初始加载时显示全屏loading）
  if (isLoading && !hasValidStyle && styleTemplates.length === 0) {
    return (
      <div className="h-full flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex flex-col items-center gap-4"
        >
          <div className="relative">
            <div className="w-14 h-14 rounded-2xl bg-white/[0.03] flex items-center justify-center">
              <Loader2 className="w-6 h-6 text-white/40 animate-spin" />
            </div>
          </div>
          <span className="text-white/30 text-sm">正在加载...</span>
        </motion.div>
      </div>
    );
  }

  // 合并风格数据：优先使用 currentStyleData（从 API 获取），其次使用 styleData
  const mergedStyle = currentStyleData || styleData?.style || {};

  const styleName = mergedStyle.template_name || 
                    mergedStyle.matched_style_name || 
                    mergedStyle.base_style || 
                    mergedStyle.art_style || 
                    '未命名风格';
  const stylePrompt = mergedStyle.style_prompt || 
                      mergedStyle.detailed_prompt || 
                      mergedStyle.detailed_description || '';
  const previewImage = toAccessibleUrl(
    mergedStyle.template_preview_image || 
    mergedStyle.preview_image_path || 
    mergedStyle.matched_style_image
  );

  return (
    <div className="h-full overflow-hidden">
      <div className="h-full flex">
        {/* 左侧：当前风格展示 或 空状态提示 */}
        <div className="w-[340px] flex-shrink-0 p-6 border-r border-white/[0.04]">
          <motion.div
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            className="h-full flex flex-col"
          >
            {/* 标签 */}
            <div className="mb-4">
              <span className="text-[10px] font-medium text-white/30 uppercase tracking-widest">
                当前风格
              </span>
            </div>

            {hasValidStyle ? (
              <>
                {/* 预览图 */}
                <div className="relative aspect-[4/5] rounded-xl overflow-hidden bg-white/[0.02] mb-5">
                  {previewImage ? (
                    <>
                      {/* 加载占位符 */}
                      <div className="absolute inset-0 flex items-center justify-center bg-white/[0.02]">
                        <Loader2 size={24} className="text-white/20 animate-spin" />
                      </div>
                      <img
                        src={previewImage}
                        alt={styleName}
                        className="relative w-full h-full object-cover opacity-0 transition-opacity duration-300"
                        loading="lazy"
                        onLoad={(e) => {
                          (e.target as HTMLImageElement).classList.remove('opacity-0');
                          (e.target as HTMLImageElement).classList.add('opacity-100');
                        }}
                      />
                    </>
                  ) : (
                    <div className="w-full h-full flex items-center justify-center">
                      <Palette size={40} className="text-white/10" />
                    </div>
                  )}
                  {/* 底部渐变 */}
                  <div className="absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-[#0a0a0f] to-transparent" />
                </div>

                {/* 风格名称 */}
                <h2 className="text-lg font-semibold text-white mb-3">
                  {styleName}
                </h2>

                {/* 提示词 */}
                {stylePrompt && (
                  <div className="flex-1 min-h-0">
                    <p className="text-[10px] font-medium text-white/30 uppercase tracking-widest mb-2">
                      风格提示词
                    </p>
                    <div className="h-[calc(100%-24px)] overflow-y-auto custom-scrollbar pr-2">
                      <p className="text-xs text-white/40 leading-relaxed">
                        {stylePrompt}
                      </p>
                    </div>
                  </div>
                )}
              </>
            ) : (
              /* 空状态：提示用户从右侧选择风格 */
              <div className="flex-1 flex flex-col items-center justify-center">
                <div className="w-20 h-20 rounded-2xl bg-gradient-to-br from-violet-500/10 to-fuchsia-500/10 
                              border border-white/[0.06] flex items-center justify-center mb-5">
                  <Sparkles size={32} className="text-violet-400/40" />
                </div>
                <h3 className="text-base font-medium text-white/60 mb-2">
                  尚未设置风格
                </h3>
                <p className="text-xs text-white/30 text-center leading-relaxed max-w-[200px]">
                  从右侧风格库中选择一个风格应用到项目
                </p>
                <div className="mt-6 flex items-center gap-2 text-white/20">
                  <div className="w-8 h-px bg-white/10" />
                  <span className="text-[10px]">或</span>
                  <div className="w-8 h-px bg-white/10" />
                </div>
                <motion.button
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  onClick={() => setShowAddStyle(true)}
                  className="mt-4 flex items-center gap-2 px-4 py-2 rounded-lg
                           bg-violet-500/20 hover:bg-violet-500/30 
                           text-violet-300 hover:text-violet-200
                           border border-violet-500/30 hover:border-violet-500/50
                           transition-all duration-200 cursor-pointer"
                >
                  <Plus size={16} />
                  <span className="text-sm font-medium">添加自定义风格</span>
                </motion.button>
              </div>
            )}
          </motion.div>
        </div>

        {/* 右侧：风格库 */}
        <div className="flex-1 min-w-0 p-6 overflow-hidden flex flex-col">
          {/* 标题 */}
          <div className="flex items-center justify-between mb-5">
            <span className="text-[10px] font-medium text-white/30 uppercase tracking-widest">
              风格库
            </span>
            <span className="text-[10px] text-white/20">
              {isLoadingTemplates ? '加载中...' : `${styleTemplates.length} 个风格`}
            </span>
          </div>

          {/* 风格网格 - 添加 padding 防止裁剪 */}
          <div className="flex-1 overflow-y-auto custom-scrollbar -mx-2 px-2 -mt-1 pt-1">
            {isLoadingTemplates && styleTemplates.length === 0 ? (
              <div className="h-full flex items-center justify-center">
                <Loader2 size={24} className="text-white/30 animate-spin" />
              </div>
            ) : (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: 0.1 }}
                className="grid grid-cols-3 xl:grid-cols-4 gap-4 py-1"
              >
                {/* 添加风格卡片 - 固定在第一位 */}
                <motion.div
                  initial={{ opacity: 0, scale: 0.95 }}
                  animate={{ opacity: 1, scale: 1 }}
                  whileHover={{ scale: 1.03 }}
                  onClick={() => setShowAddStyle(true)}
                  className="relative aspect-square rounded-xl cursor-pointer
                    ring-1 ring-dashed ring-white/[0.12] hover:ring-violet-500/40
                    bg-gradient-to-br from-violet-500/[0.04] to-fuchsia-500/[0.02]
                    hover:from-violet-500/[0.08] hover:to-fuchsia-500/[0.04]
                    transition-all duration-300 group"
                >
                  <div className="absolute inset-0 flex flex-col items-center justify-center gap-3">
                    <div className="w-12 h-12 rounded-xl bg-violet-500/10 group-hover:bg-violet-500/20 
                      flex items-center justify-center transition-colors duration-300">
                      <Plus size={24} className="text-violet-400/60 group-hover:text-violet-400" />
                    </div>
                    <span className="text-xs text-white/40 group-hover:text-white/60 font-medium transition-colors">
                      添加风格
                    </span>
                  </div>
                </motion.div>

                {styleTemplates.map((template, index) => {
                  const isSelected = template.id === selectedTemplateId;
                  const isApplying = template.id === applyingId;
                  const isDeleting = template.id === deletingId;
                  const isHovering = template.id === hoveringId;
                  const templatePreview = getTemplatePreview(template);
                  const canDelete = !template.is_builtin;

                  return (
                    <motion.div
                      key={template.id}
                      initial={{ opacity: 0, scale: 0.95 }}
                      animate={{ opacity: 1, scale: 1 }}
                      transition={{ delay: (index + 1) * 0.02 }}
                      whileHover={{ scale: 1.03 }}
                      onClick={() => !isApplying && !isSelected && !isDeleting && handleApplyTemplate(template)}
                      onMouseEnter={() => setHoveringId(template.id)}
                      onMouseLeave={() => setHoveringId(null)}
                      className={`
                        relative aspect-square rounded-xl overflow-visible cursor-pointer
                        transition-all duration-200 group
                      `}
                    >
                      {/* 选中状态的渐变边框 */}
                      <div className={`
                        absolute -inset-[2px] rounded-xl transition-opacity duration-300
                        ${isSelected 
                          ? 'opacity-100 bg-gradient-to-br from-violet-500 via-fuchsia-500 to-violet-500' 
                          : 'opacity-0'
                        }
                      `} />
                      
                      {/* 卡片内容 */}
                      <div className={`
                        relative w-full h-full rounded-xl overflow-hidden
                        ${isSelected 
                          ? 'bg-[#0a0a0f]' 
                          : 'ring-1 ring-white/[0.06] hover:ring-white/[0.12]'
                        }
                      `}>
                        {/* 预览图 */}
                        <div className="absolute inset-0 bg-white/[0.02]">
                          {templatePreview ? (
                            <img
                              src={templatePreview}
                              alt={template.name}
                              className="w-full h-full object-cover"
                              loading="lazy"
                              onLoad={(e) => {
                                // 图片加载完成，移除骨架屏样式
                                (e.target as HTMLImageElement).classList.remove('opacity-0');
                                (e.target as HTMLImageElement).classList.add('opacity-100');
                              }}
                              style={{ transition: 'opacity 0.3s ease' }}
                            />
                          ) : (
                            <div className="w-full h-full flex items-center justify-center bg-gradient-to-br from-white/[0.02] to-white/[0.04]">
                              <span className="text-lg font-bold text-white/10">
                                {template.name.charAt(0)}
                              </span>
                            </div>
                          )}
                        </div>

                        {/* 删除按钮 - 非内置风格时常显 */}
                        {canDelete && !isApplying && !isDeleting && (
                          <button
                            onClick={(e) => handleDeleteStyle(template.id, e)}
                            className="absolute top-2 right-2 p-1.5 rounded-lg bg-black/60 
                              hover:bg-red-500/80 transition-colors z-10"
                          >
                            <Trash2 size={14} className="text-white/70 hover:text-white" />
                          </button>
                        )}

                        {/* 底部渐变遮罩 + 名称 */}
                        <div className="absolute inset-x-0 bottom-0 h-14 bg-gradient-to-t from-black/90 via-black/60 to-transparent flex items-end p-3">
                          <span className="text-xs font-medium text-white/90 truncate">
                            {template.name}
                          </span>
                        </div>

                        {/* 加载状态 */}
                        {(isApplying || isDeleting) && (
                          <div className="absolute inset-0 bg-black/60 flex items-center justify-center rounded-xl">
                            <Loader2 size={20} className="text-white animate-spin" />
                          </div>
                        )}
                      </div>
                    </motion.div>
                  );
                })}
              </motion.div>
            )}
          </div>
        </div>
      </div>

      {/* 添加风格弹窗 */}
      <AddStyleModal
        isOpen={showAddStyle}
        onClose={() => setShowAddStyle(false)}
        onSuccess={handleAddStyleSuccess}
      />

      {/* 删除确认弹窗 */}
      <ConfirmModal
        isOpen={confirmDeleteId !== null}
        message="确定要删除该风格吗？此操作无法撤销。"
        confirmText="删除"
        cancelText="取消"
        confirmType="danger"
        onConfirm={confirmDelete}
        onCancel={() => setConfirmDeleteId(null)}
      />
    </div>
  );
}
