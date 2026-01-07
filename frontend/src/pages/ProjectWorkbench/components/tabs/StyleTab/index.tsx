/**
 * StyleTab - 美术风格 Tab 组件
 * 
 * 左右布局：左侧当前风格展示，右侧风格库选择
 */
import React, { useState, useEffect, useCallback } from 'react';
import { motion } from 'framer-motion';
import { Loader2, Palette } from 'lucide-react';
import { api } from '@/services/api';
import type { StyleTemplateItem } from '@/types/novelAnalyzer';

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
    try {
      const response = await api.getStyleTemplates({ limit: 50 });
      if (response.success) {
        setStyleTemplates(response.data || []);
      }
    } catch (err) {
      console.error('加载风格模版失败:', err);
    }
  }, []);

  useEffect(() => {
    if (projectId) {
      loadStyleTemplates();
    }
  }, [projectId, loadStyleTemplates]);

  useEffect(() => {
    if (projectId && styleData?.style) {
      loadProjectStyle();
    }
  }, [projectId, styleData?.style, loadProjectStyle]);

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

  // 获取模板预览图
  const getTemplatePreview = (template: StyleTemplateItem) => {
    return template.preview_image_path || 
           template.preview_image || 
           (template.reference_images && template.reference_images[0]) || 
           null;
  };

  // 判断是否有有效的风格数据
  const hasValidStyle = !!(
    styleData?.style && 
    ((styleData.style as any).base_style || 
     (styleData.style as any).matched_style_name || 
     (styleData.style as any).detailed_prompt ||
     (styleData.style as any).style_prompt)
  );

  // 加载中状态
  if (isLoading && !hasValidStyle) {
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
          <span className="text-white/30 text-sm">正在分析美术风格...</span>
        </motion.div>
      </div>
    );
  }

  // 空状态
  if (!hasValidStyle) {
    return (
      <div className="h-full flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-center"
        >
          <div className="w-16 h-16 rounded-2xl bg-white/[0.02] border border-white/[0.06] flex items-center justify-center mx-auto mb-4">
            <Palette size={28} className="text-white/15" />
          </div>
          <p className="text-white/30 text-sm">暂无美术风格数据</p>
          <p className="text-white/20 text-xs mt-1">请点击"开始分析"进行小说分析</p>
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
  const previewImage = mergedStyle.template_preview_image || 
                       mergedStyle.preview_image_path || 
                       mergedStyle.matched_style_image;

  return (
    <div className="h-full overflow-hidden">
      <div className="h-full flex">
        {/* 左侧：当前风格展示 */}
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

            {/* 预览图 */}
            <div className="relative aspect-[4/5] rounded-xl overflow-hidden bg-white/[0.02] mb-5">
              {previewImage ? (
                <img
                  src={previewImage}
                  alt={styleName}
                  className="w-full h-full object-cover"
                />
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
              {styleTemplates.length} 个风格
            </span>
          </div>

          {/* 风格网格 - 添加 padding 防止裁剪 */}
          <div className="flex-1 overflow-y-auto custom-scrollbar -mx-2 px-2 -mt-1 pt-1">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 0.1 }}
              className="grid grid-cols-3 xl:grid-cols-4 gap-4 py-1"
            >
              {styleTemplates.map((template, index) => {
                const isSelected = template.id === selectedTemplateId;
                const isApplying = template.id === applyingId;
                const templatePreview = getTemplatePreview(template);

                return (
                  <motion.div
                    key={template.id}
                    initial={{ opacity: 0, scale: 0.95 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ delay: index * 0.02 }}
                    whileHover={{ scale: 1.03 }}
                    onClick={() => !isApplying && !isSelected && handleApplyTemplate(template)}
                    className={`
                      relative aspect-square rounded-xl overflow-visible cursor-pointer
                      transition-all duration-200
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
                          />
                        ) : (
                          <div className="w-full h-full flex items-center justify-center bg-gradient-to-br from-white/[0.02] to-white/[0.04]">
                            <span className="text-lg font-bold text-white/10">
                              {template.name.charAt(0)}
                            </span>
                          </div>
                        )}
                      </div>

                      {/* 底部渐变遮罩 + 名称 */}
                      <div className="absolute inset-x-0 bottom-0 h-14 bg-gradient-to-t from-black/90 via-black/60 to-transparent flex items-end p-3">
                        <span className="text-xs font-medium text-white/90 truncate">
                          {template.name}
                        </span>
                      </div>

                      {/* 加载状态 */}
                      {isApplying && (
                        <div className="absolute inset-0 bg-black/60 flex items-center justify-center rounded-xl">
                          <Loader2 size={20} className="text-white animate-spin" />
                        </div>
                      )}
                    </div>
                  </motion.div>
                );
              })}
            </motion.div>
          </div>
        </div>
      </div>
    </div>
  );
}
