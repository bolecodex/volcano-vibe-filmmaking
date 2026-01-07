/**
 * ScreenplayTab - 剧本 Tab 组件
 * 
 * 展示由原文生成的剧本内容
 */
import React, { useState, useEffect, useCallback } from 'react';
import { motion } from 'framer-motion';
import {
  Loader2,
  FileText,
  Copy,
  Check,
  RefreshCw,
} from 'lucide-react';
import { api } from '@/services/api';

interface ScreenplayTabProps {
  projectId?: string | null;
  isLoading: boolean;
}

export default function ScreenplayTab({ projectId, isLoading }: ScreenplayTabProps) {
  const [screenplay, setScreenplay] = useState<string | null>(null);
  const [sourceContent, setSourceContent] = useState<string | null>(null);
  const [isLoadingData, setIsLoadingData] = useState(false);
  const [copied, setCopied] = useState(false);
  const [activeView, setActiveView] = useState<'screenplay' | 'source'>('screenplay');

  // 加载剧本数据
  const loadScreenplayData = useCallback(async () => {
    if (!projectId) return;
    
    setIsLoadingData(true);
    try {
      const response = await api.getProjectDetail(projectId);
      if (response.success && response.data) {
        setScreenplay(response.data.screenplay || null);
        setSourceContent(response.data.source_content || null);
      }
    } catch (err) {
      console.error('加载剧本数据失败:', err);
    } finally {
      setIsLoadingData(false);
    }
  }, [projectId]);

  // 初始加载
  useEffect(() => {
    if (projectId) {
      loadScreenplayData();
    }
  }, [projectId, loadScreenplayData]);

  // 复制到剪贴板
  const handleCopy = async () => {
    const content = activeView === 'screenplay' ? screenplay : sourceContent;
    if (content) {
      try {
        await navigator.clipboard.writeText(content);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      } catch (err) {
        console.error('复制失败:', err);
      }
    }
  };

  // 渲染剧本内容（支持 Markdown 格式）
  const renderContent = (content: string | null) => {
    if (!content) return null;

    // 简单的 Markdown 渲染
    const lines = content.split('\n');
    return lines.map((line, idx) => {
      const trimmed = line.trim();
      
      // 标题
      if (trimmed.startsWith('### ')) {
        return (
          <h3 key={idx} className="text-lg font-semibold text-white/90 mt-6 mb-3 first:mt-0">
            {trimmed.slice(4)}
          </h3>
        );
      }
      if (trimmed.startsWith('## ')) {
        return (
          <h2 key={idx} className="text-xl font-bold text-white mt-8 mb-4 first:mt-0 border-b border-white/10 pb-2">
            {trimmed.slice(3)}
          </h2>
        );
      }
      if (trimmed.startsWith('# ')) {
        return (
          <h1 key={idx} className="text-2xl font-bold text-white mt-8 mb-4 first:mt-0">
            {trimmed.slice(2)}
          </h1>
        );
      }
      
      // 场景标记 (INT./EXT.)
      if (trimmed.startsWith('INT.') || trimmed.startsWith('EXT.') || trimmed.startsWith('内景') || trimmed.startsWith('外景')) {
        return (
          <div key={idx} className="mt-6 mb-3 first:mt-0">
            <span className="inline-block px-3 py-1.5 bg-violet-500/20 text-violet-300 text-sm font-mono rounded-lg border border-violet-500/30">
              {trimmed}
            </span>
          </div>
        );
      }
      
      // 角色名（全大写或带括号的角色指示）
      if (/^[A-Z\u4e00-\u9fa5]{2,}[:：]/.test(trimmed) || /^\[.+\]$/.test(trimmed)) {
        return (
          <div key={idx} className="mt-4 mb-1">
            <span className="text-amber-400/90 font-medium text-sm">
              {trimmed}
            </span>
          </div>
        );
      }
      
      // 括号内的场景指示/动作
      if (trimmed.startsWith('(') && trimmed.endsWith(')')) {
        return (
          <div key={idx} className="text-white/40 italic text-sm my-2 pl-4">
            {trimmed}
          </div>
        );
      }
      
      // 空行
      if (trimmed === '') {
        return <div key={idx} className="h-3" />;
      }
      
      // 普通段落
      return (
        <p key={idx} className="text-white/70 leading-relaxed mb-2 text-sm">
          {line}
        </p>
      );
    });
  };

  // Loading 状态
  if (isLoading || isLoadingData) {
    return (
      <div className="h-full flex items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <Loader2 className="w-8 h-8 text-violet-400 animate-spin" />
          <span className="text-white/40 text-sm">
            {isLoading ? '正在生成剧本...' : '加载中...'}
          </span>
        </div>
      </div>
    );
  }

  // 无数据状态
  if (!screenplay && !sourceContent) {
    return (
      <div className="h-full flex items-center justify-center">
        <div className="text-center">
          <FileText className="w-12 h-12 text-white/20 mx-auto mb-4" />
          <p className="text-white/30 text-sm">暂无剧本数据</p>
          <p className="text-white/20 text-xs mt-2">点击"开始分析"生成剧本</p>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* 工具栏 */}
      <div className="flex-shrink-0 flex items-center justify-between px-6 py-3 border-b border-white/[0.06] bg-black/20">
        <div className="flex items-center gap-2">
          {/* 视图切换 */}
          <div className="flex items-center bg-white/[0.04] rounded-lg p-0.5">
            <button
              onClick={() => setActiveView('screenplay')}
              className={`px-3 py-1.5 text-xs font-medium rounded-md transition-all cursor-pointer ${
                activeView === 'screenplay'
                  ? 'bg-violet-500/20 text-violet-300 border border-violet-500/30'
                  : 'text-white/50 hover:text-white/70'
              }`}
            >
              剧本
            </button>
            <button
              onClick={() => setActiveView('source')}
              className={`px-3 py-1.5 text-xs font-medium rounded-md transition-all cursor-pointer ${
                activeView === 'source'
                  ? 'bg-violet-500/20 text-violet-300 border border-violet-500/30'
                  : 'text-white/50 hover:text-white/70'
              }`}
            >
              原文
            </button>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {/* 刷新按钮 */}
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={loadScreenplayData}
            disabled={isLoadingData}
            className="p-2 rounded-lg text-white/40 hover:text-white/70 hover:bg-white/[0.06]
                     transition-all disabled:opacity-30 cursor-pointer"
            title="刷新"
          >
            <RefreshCw size={16} className={isLoadingData ? 'animate-spin' : ''} />
          </motion.button>

          {/* 复制按钮 */}
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={handleCopy}
            disabled={!(activeView === 'screenplay' ? screenplay : sourceContent)}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-white/60 hover:text-white 
                     bg-white/[0.04] hover:bg-white/[0.08] transition-all cursor-pointer
                     disabled:opacity-30 disabled:cursor-not-allowed"
          >
            {copied ? (
              <>
                <Check size={14} className="text-emerald-400" />
                <span className="text-xs text-emerald-400">已复制</span>
              </>
            ) : (
              <>
                <Copy size={14} />
                <span className="text-xs">复制</span>
              </>
            )}
          </motion.button>
        </div>
      </div>

      {/* 内容区域 */}
      <div className="flex-1 overflow-y-auto p-6 storyboard-scrollbar">
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3 }}
          className="max-w-4xl mx-auto"
        >
          {/* 剧本/原文内容 */}
          <div className="bg-white/[0.02] rounded-2xl border border-white/[0.06] p-6">
            <div className="flex items-center gap-2 mb-4 pb-3 border-b border-white/[0.06]">
              <FileText size={18} className="text-violet-400" />
              <h2 className="text-base font-medium text-white/90">
                {activeView === 'screenplay' ? '剧本内容' : '原文内容'}
              </h2>
              <span className="text-xs text-white/30 ml-auto">
                {(activeView === 'screenplay' ? screenplay : sourceContent)?.length.toLocaleString() || 0} 字
              </span>
            </div>

            <div className="prose prose-invert prose-sm max-w-none">
              {activeView === 'screenplay' ? (
                screenplay ? (
                  renderContent(screenplay)
                ) : (
                  <p className="text-white/30 text-sm italic">暂无剧本内容</p>
                )
              ) : (
                sourceContent ? (
                  <div className="whitespace-pre-wrap text-white/70 text-sm leading-relaxed font-mono">
                    {sourceContent}
                  </div>
                ) : (
                  <p className="text-white/30 text-sm italic">暂无原文内容</p>
                )
              )}
            </div>
          </div>
        </motion.div>
      </div>
    </div>
  );
}

