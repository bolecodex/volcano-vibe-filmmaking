/**
 * StyleTab - 美术风格 Tab 组件
 * 
 * 展示故事梗概和美术风格分析结果
 */
import React from 'react';
import { motion } from 'framer-motion';
import {
  Loader2,
  Palette,
  Tag,
  Sparkles,
  BookOpen,
} from 'lucide-react';

// 样式数据类型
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
}

export default function StyleTab({ styleData, isLoading }: StyleTabProps) {
  // 加载中状态
  if (isLoading && !styleData) {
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

  // 空状态
  if (!styleData) {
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
          <p className="text-white/20 text-xs mt-2">请先添加小说内容进行分析</p>
        </motion.div>
      </div>
    );
  }

  const { synopsis, style } = styleData;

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
                        {synopsis.title || '无标题'}
                      </h2>
                    </div>

                    {/* 标签 */}
                    <div className="flex flex-wrap gap-2">
                      {synopsis.genre && (
                        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium bg-gradient-to-r from-cyan-500/10 to-teal-500/10 text-cyan-300 border border-cyan-500/20">
                          <Tag size={10} />
                          {synopsis.genre}
                        </span>
                      )}
                      {style?.mood && (
                        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium bg-gradient-to-r from-purple-500/10 to-pink-500/10 text-purple-300 border border-purple-500/20">
                          <Sparkles size={10} />
                          {style.mood}
                        </span>
                      )}
                      {synopsis.themes?.map((theme, idx) => (
                        <span
                          key={idx}
                          className="px-2.5 py-1 rounded-lg text-xs bg-white/[0.03] text-white/50 border border-white/[0.06]"
                        >
                          {theme}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>

                {/* 故事概要 */}
                {synopsis.summary && (
                  <div className="mb-6">
                    <h3 className="text-xs font-medium text-white/40 uppercase tracking-wider mb-3">
                      故事概要
                    </h3>
                    <p className="text-white/70 text-sm leading-relaxed">
                      {synopsis.summary}
                    </p>
                  </div>
                )}

                {/* 核心冲突 */}
                {synopsis.core_conflict && (
                  <div className="p-4 bg-gradient-to-r from-amber-500/5 to-orange-500/5 rounded-xl border border-amber-500/10">
                    <h3 className="text-xs font-medium text-amber-400/70 uppercase tracking-wider mb-2">
                      核心冲突
                    </h3>
                    <p className="text-white/60 text-sm leading-relaxed">
                      {synopsis.core_conflict}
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
                    {/* 标题 */}
                    <div className="flex items-center gap-3 mb-6">
                      <div className="p-2 rounded-xl bg-gradient-to-br from-amber-500/10 to-orange-500/10 border border-amber-500/20">
                        <Palette size={16} className="text-amber-400" />
                      </div>
                      <div>
                        <h3 className="text-base font-semibold text-white">
                          {style.matched_style_name || style.base_style || '美术风格'}
                        </h3>
                        <p className="text-xs text-white/40 mt-0.5">基础画风</p>
                      </div>
                    </div>

                    {/* 风格关键词 */}
                    {style.style_keywords && style.style_keywords.length > 0 && (
                      <div className="mb-6">
                        <h4 className="text-xs font-medium text-white/40 uppercase tracking-wider mb-3">
                          风格关键词
                        </h4>
                        <div className="flex flex-wrap gap-2">
                          {style.style_keywords.map((kw, idx) => (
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
                    {style.matched_style_description && (
                      <div className="mb-6">
                        <h4 className="text-xs font-medium text-white/40 uppercase tracking-wider mb-3">
                          风格描述
                        </h4>
                        <p className="text-white/60 text-sm leading-relaxed">
                          {style.matched_style_description}
                        </p>
                      </div>
                    )}

                    {/* 详细提示词 */}
                    {(style.detailed_prompt || style.detailed_description) && (
                      <div>
                        <h4 className="text-xs font-medium text-white/40 uppercase tracking-wider mb-3">
                          详细提示词
                        </h4>
                        <div className="p-4 bg-black/20 rounded-xl border border-white/[0.04] font-mono text-xs text-white/50 leading-relaxed max-h-40 overflow-y-auto custom-scrollbar">
                          {style.detailed_prompt || style.detailed_description}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* 右侧：参考图 */}
              <div className="lg:col-span-1">
                {style.matched_style_image ? (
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
                          src={style.matched_style_image}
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
          {isLoading && (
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

