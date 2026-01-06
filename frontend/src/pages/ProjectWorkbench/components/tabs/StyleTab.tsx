/**
 * StyleTab - 美术风格 Tab 组件
 * 
 * 展示故事梗概和美术风格分析结果，支持风格编辑
 */
import React, { useState, useEffect, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Loader2,
  Palette,
  Tag,
  Sparkles,
  BookOpen,
  Edit3,
  Check,
  X,
  RefreshCw,
  Layers,
} from 'lucide-react';
import { api } from '@/services/api';
import type { ProjectDetail, StyleTemplateItem } from '@/types/novelAnalyzer';

// 样式数据类型（旧格式兼容）
interface StyleData {
  synopsis?: {
    title?: string;
    genre?: string;
    summary?: string;
    core_conflict?: string;
    themes?: string[];
  };
  style?: {
    base_style?: string;
    matched_style_name?: string;
    matched_style_description?: string;
    matched_style_image?: string;
    style_keywords?: string[];
    detailed_prompt?: string;
    detailed_description?: string;
    mood?: string;
  };
}

interface StyleTabProps {
  styleData: StyleData | null;
  isLoading: boolean;
  projectId?: string | null;
}

export default function StyleTab({ styleData, isLoading, projectId }: StyleTabProps) {
  const [projectDetail, setProjectDetail] = useState<ProjectDetail | null>(null);
  const [styleTemplates, setStyleTemplates] = useState<StyleTemplateItem[]>([]);
  const [isLoadingDetail, setIsLoadingDetail] = useState(false);
  const [isEditing, setIsEditing] = useState(false);
  const [editingStyle, setEditingStyle] = useState<{
    base_style?: string;
    art_style?: string;
    style_prompt?: string;
    negative_prompt?: string;
  }>({});
  const [isSaving, setIsSaving] = useState(false);
  const [showTemplates, setShowTemplates] = useState(false);

  // 加载项目详情（包含风格数据）
  const loadProjectDetail = useCallback(async () => {
    if (!projectId) return;
    
    setIsLoadingDetail(true);
    try {
      const response = await api.getProjectDetail(projectId);
      if (response.success && response.data) {
        setProjectDetail(response.data);
      }
    } catch (err) {
      console.error('加载项目详情失败:', err);
    } finally {
      setIsLoadingDetail(false);
    }
  }, [projectId]);

  // 加载风格模版
  const loadStyleTemplates = useCallback(async () => {
    try {
      const response = await api.getStyleTemplates({ limit: 20 });
      if (response.success) {
        setStyleTemplates(response.data || []);
      }
    } catch (err) {
      console.error('加载风格模版失败:', err);
    }
  }, []);

  // 初始化加载风格模版（不再自动加载 projectDetail，等待 Agent 完成后由父组件传入 styleData）
  useEffect(() => {
    if (projectId) {
      loadStyleTemplates();
    }
  }, [projectId, loadStyleTemplates]);

  // 当 styleData 有数据时，才加载项目详情获取统计信息
  useEffect(() => {
    if (projectId && (styleData?.synopsis || styleData?.style)) {
      loadProjectDetail();
    }
  }, [projectId, styleData?.synopsis, styleData?.style, loadProjectDetail]);

  // 开始编辑
  const handleStartEdit = () => {
    const style = projectDetail?.style_anchor || {};
    setEditingStyle({
      base_style: style.base_style || '',
      art_style: style.art_style || '',
      style_prompt: style.style_prompt || '',
      negative_prompt: style.negative_prompt || '',
    });
    setIsEditing(true);
  };

  // 保存风格
  const handleSaveStyle = async () => {
    if (!projectId) return;
    
    setIsSaving(true);
    try {
      const response = await api.updateProjectStyle(projectId, editingStyle);
      if (response.success) {
        await loadProjectDetail();
        setIsEditing(false);
      }
    } catch (err) {
      console.error('保存风格失败:', err);
    } finally {
      setIsSaving(false);
    }
  };

  // 应用风格模版
  const handleApplyTemplate = async (templateId: number) => {
    if (!projectId) return;
    
    try {
      const response = await api.applyStyleTemplate(projectId, templateId);
      if (response.success) {
        await loadProjectDetail();
        setShowTemplates(false);
      }
    } catch (err) {
      console.error('应用风格模版失败:', err);
    }
  };

  // 取消编辑
  const handleCancelEdit = () => {
    setIsEditing(false);
    setEditingStyle({});
  };

  // 判断是否有有效的 styleData（Agent 分析结果）
  const hasValidStyleData = !!(styleData?.synopsis || styleData?.style);

  // 加载中状态：当 isLoading 为 true 且没有有效的 styleData 时显示
  if (isLoading && !hasValidStyleData) {
    return (
      <div className="h-full flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex flex-col items-center gap-4"
        >
          <div className="relative">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-violet-500/20 to-fuchsia-500/20 flex items-center justify-center">
              <Loader2 className="w-7 h-7 text-violet-400 animate-spin" />
            </div>
            <div className="absolute -inset-2 rounded-3xl bg-gradient-to-r from-violet-500/10 to-fuchsia-500/10 blur-xl animate-pulse" />
          </div>
          <span className="text-white/40 text-sm">正在分析美术风格...</span>
        </motion.div>
      </div>
    );
  }

  // 空状态：没有有效的 styleData 且不在加载中
  if (!hasValidStyleData) {
    return (
      <div className="h-full flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-center"
        >
          <div className="w-20 h-20 rounded-3xl bg-white/[0.02] border border-white/[0.06] flex items-center justify-center mx-auto mb-6">
            <Palette size={32} className="text-white/15" />
          </div>
          <p className="text-white/30 text-sm">暂无美术风格数据</p>
          <p className="text-white/20 text-xs mt-2">请点击"开始分析"进行小说分析</p>
        </motion.div>
      </div>
    );
  }

  // 数据源：优先使用 styleData（Agent 分析结果），projectDetail 仅用于获取统计信息和编辑功能
  const synopsis = styleData?.synopsis;
  const style = styleData?.style || projectDetail?.style_anchor;
  // 统计信息从 projectDetail 获取
  const stats = projectDetail?.stats || (projectDetail ? {
    character_count: projectDetail.character_count || 0,
    prop_count: projectDetail.prop_count || 0,
    scene_count: projectDetail.scene_count || 0,
    shot_count: projectDetail.shot_count || 0,
  } : undefined);

  return (
    <div className="h-full overflow-y-auto custom-scrollbar">
      <div className="max-w-5xl mx-auto px-8 py-8">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="space-y-8"
        >
          {/* 故事梗概部分 */}
          {synopsis && (
            <div className="relative group">
              <div className="absolute -inset-px rounded-2xl bg-gradient-to-br from-violet-500/20 via-fuchsia-500/10 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-500" />
              <div className="relative bg-white/[0.02] backdrop-blur-sm border border-white/[0.06] rounded-2xl p-6 hover:border-white/[0.12] transition-all duration-300">
                {/* 标题区域 */}
                <div className="flex items-start justify-between mb-6">
                  <div className="flex-1">
                    <div className="flex items-center gap-3 mb-3">
                      <div className="p-2 rounded-xl bg-gradient-to-br from-violet-500/10 to-fuchsia-500/10 border border-violet-500/20">
                        <BookOpen size={16} className="text-violet-400" />
                      </div>
                      <h2 className="text-xl font-bold text-white">
                        {(synopsis as any).title || projectDetail?.name || '无标题'}
                      </h2>
                    </div>

                    {/* 标签 */}
                    <div className="flex flex-wrap gap-2">
                      {(synopsis as any).genre && (
                        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium bg-gradient-to-r from-cyan-500/10 to-teal-500/10 text-cyan-300 border border-cyan-500/20">
                          <Tag size={10} />
                          {(synopsis as any).genre}
                        </span>
                      )}
                      {(style as any)?.mood && (
                        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium bg-gradient-to-r from-purple-500/10 to-pink-500/10 text-purple-300 border border-purple-500/20">
                          <Sparkles size={10} />
                          {(style as any).mood}
                        </span>
                      )}
                      {((synopsis as any).themes || []).map((theme: string, idx: number) => (
                        <span
                          key={idx}
                          className="px-2.5 py-1 rounded-lg text-xs bg-white/[0.03] text-white/50 border border-white/[0.06]"
                        >
                          {theme}
                        </span>
                      ))}
                    </div>
                  </div>

                  {/* 统计信息 */}
                  {stats && (
                    <div className="flex gap-4 text-xs text-white/40">
                      <div className="text-center">
                        <div className="text-lg font-semibold text-white/70">{stats.character_count}</div>
                        <div>角色</div>
                      </div>
                      <div className="text-center">
                        <div className="text-lg font-semibold text-white/70">{stats.prop_count}</div>
                        <div>道具</div>
                      </div>
                      <div className="text-center">
                        <div className="text-lg font-semibold text-white/70">{stats.scene_count}</div>
                        <div>场景</div>
                      </div>
                      <div className="text-center">
                        <div className="text-lg font-semibold text-white/70">{stats.shot_count}</div>
                        <div>分镜</div>
                      </div>
                    </div>
                  )}
                </div>

                {/* 故事概要 */}
                {((synopsis as any).summary || (synopsis as any).synopsis) && (
                  <div className="mb-6">
                    <h3 className="text-xs font-medium text-white/40 uppercase tracking-wider mb-3">
                      故事概要
                    </h3>
                    <p className="text-white/70 text-sm leading-relaxed">
                      {(synopsis as any).summary || (synopsis as any).synopsis}
                    </p>
                  </div>
                )}

                {/* 核心冲突 */}
                {(synopsis as any).core_conflict && (
                  <div className="p-4 bg-gradient-to-r from-amber-500/5 to-orange-500/5 rounded-xl border border-amber-500/10">
                    <h3 className="text-xs font-medium text-amber-400/70 uppercase tracking-wider mb-2">
                      核心冲突
                    </h3>
                    <p className="text-white/60 text-sm leading-relaxed">
                      {(synopsis as any).core_conflict}
                    </p>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* 美术风格部分 */}
          {style && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {/* 左侧：风格信息 */}
              <div className="lg:col-span-2">
                <div className="relative group">
                  <div className="absolute -inset-px rounded-2xl bg-gradient-to-br from-amber-500/20 via-orange-500/10 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-500" />
                  <div className="relative bg-white/[0.02] backdrop-blur-sm border border-white/[0.06] rounded-2xl p-6 hover:border-white/[0.12] transition-all duration-300">
                    {/* 标题和操作按钮 */}
                    <div className="flex items-center justify-between mb-6">
                      <div className="flex items-center gap-3">
                        <div className="p-2 rounded-xl bg-gradient-to-br from-amber-500/10 to-orange-500/10 border border-amber-500/20">
                          <Palette size={16} className="text-amber-400" />
                        </div>
                        <div>
                          <h3 className="text-base font-semibold text-white">
                            {(style as any).matched_style_name || (style as any).base_style || (style as any).art_style || '美术风格'}
                          </h3>
                          <p className="text-xs text-white/40 mt-0.5">基础画风</p>
                        </div>
                      </div>

                      {/* 操作按钮 */}
                      {projectId && !isEditing && (
                        <div className="flex items-center gap-2">
                          <motion.button
                            whileHover={{ scale: 1.05 }}
                            whileTap={{ scale: 0.95 }}
                            onClick={() => setShowTemplates(!showTemplates)}
                            className="p-2 rounded-lg bg-white/[0.03] hover:bg-white/[0.06] text-white/50 hover:text-white/70 transition-all cursor-pointer"
                            title="选择风格模版"
                          >
                            <Layers size={16} />
                          </motion.button>
                          <motion.button
                            whileHover={{ scale: 1.05 }}
                            whileTap={{ scale: 0.95 }}
                            onClick={handleStartEdit}
                            className="p-2 rounded-lg bg-white/[0.03] hover:bg-white/[0.06] text-white/50 hover:text-white/70 transition-all cursor-pointer"
                            title="编辑风格"
                          >
                            <Edit3 size={16} />
                          </motion.button>
                          <motion.button
                            whileHover={{ scale: 1.05 }}
                            whileTap={{ scale: 0.95 }}
                            onClick={loadProjectDetail}
                            className="p-2 rounded-lg bg-white/[0.03] hover:bg-white/[0.06] text-white/50 hover:text-white/70 transition-all cursor-pointer"
                            title="刷新"
                          >
                            <RefreshCw size={16} />
                          </motion.button>
                        </div>
                      )}
                    </div>

                    {/* 风格模版选择器 */}
                    <AnimatePresence>
                      {showTemplates && styleTemplates.length > 0 && (
                        <motion.div
                          initial={{ opacity: 0, height: 0 }}
                          animate={{ opacity: 1, height: 'auto' }}
                          exit={{ opacity: 0, height: 0 }}
                          className="mb-6 overflow-hidden"
                        >
                          <h4 className="text-xs font-medium text-white/40 uppercase tracking-wider mb-3">
                            选择风格模版
                          </h4>
                          <div className="grid grid-cols-3 gap-2">
                            {styleTemplates.map((template) => (
                              <motion.button
                                key={template.id}
                                whileHover={{ scale: 1.02 }}
                                whileTap={{ scale: 0.98 }}
                                onClick={() => handleApplyTemplate(template.id)}
                                className="p-3 rounded-xl bg-white/[0.02] border border-white/[0.06] hover:border-amber-500/30 transition-all text-left cursor-pointer"
                              >
                                <div className="text-sm font-medium text-white/80 truncate">{template.name}</div>
                                <div className="text-xs text-white/40 mt-1 truncate">{template.art_style || template.base_style}</div>
                              </motion.button>
                            ))}
                          </div>
                        </motion.div>
                      )}
                    </AnimatePresence>

                    {/* 编辑模式 */}
                    {isEditing ? (
                      <div className="space-y-4">
                        <div>
                          <label className="text-xs font-medium text-white/40 uppercase tracking-wider mb-2 block">
                            基础风格
                          </label>
                          <input
                            type="text"
                            value={editingStyle.base_style || ''}
                            onChange={(e) => setEditingStyle({ ...editingStyle, base_style: e.target.value })}
                            className="w-full px-4 py-2 bg-white/[0.03] border border-white/[0.08] rounded-lg text-white/80 text-sm focus:outline-none focus:border-amber-500/30"
                            placeholder="如：日式动漫、写实油画..."
                          />
                        </div>
                        <div>
                          <label className="text-xs font-medium text-white/40 uppercase tracking-wider mb-2 block">
                            艺术风格
                          </label>
                          <input
                            type="text"
                            value={editingStyle.art_style || ''}
                            onChange={(e) => setEditingStyle({ ...editingStyle, art_style: e.target.value })}
                            className="w-full px-4 py-2 bg-white/[0.03] border border-white/[0.08] rounded-lg text-white/80 text-sm focus:outline-none focus:border-amber-500/30"
                            placeholder="如：赛博朋克、奇幻写实..."
                          />
                        </div>
                        <div>
                          <label className="text-xs font-medium text-white/40 uppercase tracking-wider mb-2 block">
                            正向提示词
                          </label>
                          <textarea
                            value={editingStyle.style_prompt || ''}
                            onChange={(e) => setEditingStyle({ ...editingStyle, style_prompt: e.target.value })}
                            className="w-full px-4 py-2 bg-white/[0.03] border border-white/[0.08] rounded-lg text-white/80 text-sm focus:outline-none focus:border-amber-500/30 min-h-[80px] resize-none"
                            placeholder="详细的风格描述提示词..."
                          />
                        </div>
                        <div>
                          <label className="text-xs font-medium text-white/40 uppercase tracking-wider mb-2 block">
                            负向提示词
                          </label>
                          <textarea
                            value={editingStyle.negative_prompt || ''}
                            onChange={(e) => setEditingStyle({ ...editingStyle, negative_prompt: e.target.value })}
                            className="w-full px-4 py-2 bg-white/[0.03] border border-white/[0.08] rounded-lg text-white/80 text-sm focus:outline-none focus:border-amber-500/30 min-h-[60px] resize-none"
                            placeholder="需要避免的元素..."
                          />
                        </div>

                        {/* 保存/取消按钮 */}
                        <div className="flex justify-end gap-2 pt-2">
                          <motion.button
                            whileHover={{ scale: 1.02 }}
                            whileTap={{ scale: 0.98 }}
                            onClick={handleCancelEdit}
                            className="px-4 py-2 rounded-lg bg-white/[0.03] hover:bg-white/[0.06] text-white/60 text-sm transition-all cursor-pointer flex items-center gap-2"
                          >
                            <X size={14} />
                            取消
                          </motion.button>
                          <motion.button
                            whileHover={{ scale: 1.02 }}
                            whileTap={{ scale: 0.98 }}
                            onClick={handleSaveStyle}
                            disabled={isSaving}
                            className="px-4 py-2 rounded-lg bg-gradient-to-r from-amber-500 to-orange-500 text-white text-sm font-medium transition-all cursor-pointer flex items-center gap-2 disabled:opacity-50"
                          >
                            {isSaving ? <Loader2 size={14} className="animate-spin" /> : <Check size={14} />}
                            保存
                          </motion.button>
                        </div>
                      </div>
                    ) : (
                      <>
                        {/* 风格关键词 */}
                        {((style as any).style_keywords && (style as any).style_keywords.length > 0) && (
                          <div className="mb-6">
                            <h4 className="text-xs font-medium text-white/40 uppercase tracking-wider mb-3">
                              风格关键词
                            </h4>
                            <div className="flex flex-wrap gap-2">
                              {(style as any).style_keywords.map((kw: string, idx: number) => (
                                <span
                                  key={idx}
                                  className="px-3 py-1.5 rounded-lg text-xs bg-white/[0.03] text-white/60 border border-white/[0.06] hover:border-white/[0.12] transition-colors"
                                >
                                  {kw}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}

                        {/* 风格描述 */}
                        {((style as any).matched_style_description || (style as any).art_style) && (
                          <div className="mb-6">
                            <h4 className="text-xs font-medium text-white/40 uppercase tracking-wider mb-3">
                              风格描述
                            </h4>
                            <p className="text-white/60 text-sm leading-relaxed">
                              {(style as any).matched_style_description || (style as any).art_style}
                            </p>
                          </div>
                        )}

                        {/* 详细提示词 */}
                        {((style as any).detailed_prompt || (style as any).detailed_description || (style as any).style_prompt) && (
                          <div>
                            <h4 className="text-xs font-medium text-white/40 uppercase tracking-wider mb-3">
                              详细提示词
                            </h4>
                            <div className="p-4 bg-black/20 rounded-xl border border-white/[0.04] font-mono text-xs text-white/50 leading-relaxed max-h-40 overflow-y-auto custom-scrollbar">
                              {(style as any).detailed_prompt || (style as any).detailed_description || (style as any).style_prompt}
                            </div>
                          </div>
                        )}

                        {/* 负向提示词 */}
                        {(style as any).negative_prompt && (
                          <div className="mt-4">
                            <h4 className="text-xs font-medium text-white/40 uppercase tracking-wider mb-3">
                              负向提示词
                            </h4>
                            <div className="p-4 bg-red-500/5 rounded-xl border border-red-500/10 font-mono text-xs text-red-300/60 leading-relaxed">
                              {(style as any).negative_prompt}
                            </div>
                          </div>
                        )}
                      </>
                    )}
                  </div>
                </div>
              </div>

              {/* 右侧：参考图 */}
              <div className="lg:col-span-1">
                {((style as any).matched_style_image || (style as any).sample_image) ? (
                  <motion.div
                    initial={{ opacity: 0, scale: 0.95 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ delay: 0.2 }}
                    className="sticky top-8"
                  >
                    <div className="relative group rounded-2xl overflow-hidden">
                      <div className="absolute -inset-px rounded-2xl bg-gradient-to-br from-violet-500/30 to-fuchsia-500/30 opacity-0 group-hover:opacity-100 transition-opacity duration-500" />
                      <div className="relative rounded-2xl overflow-hidden border border-white/[0.08] bg-black/20">
                        <img
                          src={(style as any).matched_style_image || (style as any).sample_image}
                          alt="风格参考"
                          className="w-full h-auto object-cover transition-transform duration-500 group-hover:scale-105"
                        />
                        <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300 flex items-end p-4">
                          <span className="text-white text-sm font-medium">风格参考图</span>
                        </div>
                      </div>
                    </div>

                    {/* 图片说明 */}
                    <p className="text-center text-white/30 text-xs mt-3">
                      点击可放大查看
                    </p>
                  </motion.div>
                ) : (
                  <div className="h-full min-h-[200px] rounded-2xl border border-white/[0.06] bg-white/[0.01] flex items-center justify-center text-white/20 text-sm">
                    暂无参考图
                  </div>
                )}
              </div>
            </div>
          )}

          {/* 加载中的进度指示（当有部分数据时） */}
          {(isLoading || isLoadingDetail) && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="flex items-center gap-3 p-4 bg-violet-500/5 rounded-xl border border-violet-500/20"
            >
              <Loader2 size={16} className="text-violet-400 animate-spin" />
              <span className="text-violet-300 text-sm">正在继续分析...</span>
            </motion.div>
          )}
        </motion.div>
      </div>
    </div>
  );
}

