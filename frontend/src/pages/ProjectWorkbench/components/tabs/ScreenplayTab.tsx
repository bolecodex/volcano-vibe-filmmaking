/**
 * ScreenplayTab - 剧本 Tab 组件
 * 
 * 展示由原文生成的剧本内容（仅剧本，原文在浮动面板中查看）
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
  refreshTrigger?: number;  // 外部触发刷新的计数器
}

export default function ScreenplayTab({ projectId, isLoading, refreshTrigger = 0 }: ScreenplayTabProps) {
  const [screenplay, setScreenplay] = useState<string | null>(null);
  const [isLoadingData, setIsLoadingData] = useState(false);
  const [copied, setCopied] = useState(false);

  // 加载剧本数据
  const loadScreenplayData = useCallback(async () => {
    if (!projectId) return;
    
    setIsLoadingData(true);
    try {
      const response = await api.getProjectDetail(projectId);
      if (response.success && response.data) {
        setScreenplay(response.data.screenplay || null);
      }
    } catch (err) {
      console.error('加载剧本数据失败:', err);
    } finally {
      setIsLoadingData(false);
    }
  }, [projectId]);

  // 初始加载 & 外部触发刷新
  useEffect(() => {
    if (projectId) {
      loadScreenplayData();
    }
  }, [projectId, loadScreenplayData, refreshTrigger]);

  // 复制到剪贴板
  const handleCopy = async () => {
    if (screenplay) {
      try {
        await navigator.clipboard.writeText(screenplay);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      } catch (err) {
        console.error('复制失败:', err);
      }
    }
  };

  // 解析并渲染行内格式（加粗、VO/OS标记等）
  const renderInlineFormat = (text: string, key: string) => {
    // 处理加粗 **text**
    const parts = text.split(/(\*\*[^*]+\*\*)/g);
    return parts.map((part, i) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        const inner = part.slice(2, -2);
        // 检查是否是角色名+VO/OS
        if (/VO[：:]/.test(inner) || /OS[：:]/.test(inner)) {
          return (
            <span key={`${key}-${i}`} className="text-cyan-400 font-medium">
              {inner}
            </span>
          );
        }
        // 检查是否是系统
        if (inner === '系统' || inner === '旁白') {
          return (
            <span key={`${key}-${i}`} className="text-emerald-400 font-medium">
              {inner}
            </span>
          );
        }
        // 普通加粗（通常是角色名）
        return (
          <span key={`${key}-${i}`} className="text-amber-400 font-medium">
            {inner}
          </span>
        );
      }
      return <span key={`${key}-${i}`}>{part}</span>;
    });
  };

  // 渲染剧本内容（支持漫剧剧本格式 v1.1）
  const renderContent = (content: string) => {
    const lines = content.split('\n');
    return lines.map((line, idx) => {
      const trimmed = line.trim();
      const key = `line-${idx}`;
      
      // === 标题层级 ===
      
      // H1: # 作品名
      if (trimmed.startsWith('# ') && !trimmed.startsWith('## ')) {
        return (
          <h1 key={key} className="text-2xl font-bold text-white mt-6 mb-4 first:mt-0">
            {trimmed.slice(2)}
          </h1>
        );
      }
      
      // H2: ## 场景/概要/人物等
      if (trimmed.startsWith('## ')) {
        const content = trimmed.slice(3);
        // 场景标题特殊样式
        if (/^场景\s*[\d-]+/.test(content) || /^[\d]+-[\d]+/.test(content)) {
          return (
            <h2 key={key} className="text-xl font-bold text-violet-400 mt-10 mb-4 first:mt-0 
                                     border-l-4 border-violet-500 pl-4 py-2 bg-violet-500/10 rounded-r-lg">
              {content}
            </h2>
          );
        }
        return (
          <h2 key={key} className="text-lg font-bold text-white/90 mt-8 mb-3 first:mt-0 
                                   border-b border-white/10 pb-2">
            {content}
          </h2>
        );
      }
      
      // H3: ### 小标题
      if (trimmed.startsWith('### ')) {
        return (
          <h3 key={key} className="text-base font-semibold text-white/80 mt-6 mb-2">
            {trimmed.slice(4)}
          </h3>
        );
      }
      
      // === 引用块（场景信息/音效/BGM） ===
      if (trimmed.startsWith('> ')) {
        const quoteContent = trimmed.slice(2);
        // BGM/音效/环境音
        if (/\*\*(BGM|音效|环境音)\*\*/.test(quoteContent)) {
          return (
            <div key={key} className="pl-4 py-1 border-l-2 border-emerald-500/50 text-emerald-400/80 text-sm italic">
              {renderInlineFormat(quoteContent, key)}
            </div>
          );
        }
        // 场景信息块
        return (
          <div key={key} className="pl-4 py-1 border-l-2 border-white/20 text-white/60 text-sm">
            {renderInlineFormat(quoteContent, key)}
          </div>
        );
      }
      
      // === 分隔线 ===
      if (trimmed === '---') {
        return <hr key={key} className="my-6 border-white/10" />;
      }
      
      // === 表格 ===
      if (trimmed.startsWith('|') && trimmed.endsWith('|')) {
        // 表格分隔行
        if (/^\|[-:|\s]+\|$/.test(trimmed)) {
          return null; // 跳过分隔行，在表格头处理
        }
        // 表格行
        const cells = trimmed.split('|').filter(c => c.trim() !== '');
        const isHeader = idx > 0 && lines[idx + 1]?.trim().match(/^\|[-:|\s]+\|$/);
        return (
          <div key={key} className={`flex text-sm ${isHeader ? 'font-medium text-white/80 border-b border-white/20' : 'text-white/60'}`}>
            {cells.map((cell, ci) => (
              <div key={ci} className="flex-1 px-3 py-2">
                {renderInlineFormat(cell.trim(), `${key}-${ci}`)}
              </div>
            ))}
          </div>
        );
      }
      
      // === 镜头动作（▲ 标记） ===
      if (/^(\*\*)?[\d]+[，,].*▲/.test(trimmed) || trimmed.startsWith('▲')) {
        return (
          <div key={key} className="mt-4 mb-2 pl-4 py-2 bg-white/[0.03] rounded-lg border-l-2 border-violet-500/50">
            <span className="text-white/70 text-sm font-mono">
              {renderInlineFormat(trimmed, key)}
            </span>
          </div>
        );
      }
      
      // === 特殊标记（【闪回】【切镜】等） ===
      if (/^【[^】]+】$/.test(trimmed)) {
        return (
          <div key={key} className="my-4 text-center">
            <span className="inline-block px-4 py-1.5 bg-amber-500/20 text-amber-400 text-sm 
                           rounded-full border border-amber-500/30">
              {trimmed}
            </span>
          </div>
        );
      }
      
      // === 角色台词（**角色名**：台词 或 角色名VO/OS：台词） ===
      if (/^\*\*[^*]+\*\*[（(][^)）]*[)）]?[：:]/.test(trimmed) || 
          /^\*\*[^*]+\*\*[：:]/.test(trimmed) ||
          /^[^\s]+(?:VO|OS)[（(][^)）]*[)）]?[：:]/.test(trimmed) ||
          /^[^\s]+(?:VO|OS)[：:]/.test(trimmed)) {
        return (
          <div key={key} className="mt-3 mb-1 text-sm">
            {renderInlineFormat(trimmed, key)}
          </div>
        );
      }
      
      // === 系统/旁白 ===
      if (/^(系统|旁白)[：:]/.test(trimmed)) {
        return (
          <div key={key} className="mt-3 mb-1 text-sm">
            <span className="text-emerald-400 font-medium">
              {trimmed.split(/[：:]/)[0]}：
            </span>
            <span className="text-white/70">
              {trimmed.split(/[：:]/)[1]}
            </span>
          </div>
        );
      }
      
      // === 屏幕信息（字幕/提示/光幕等） ===
      if (/^(字幕|提示|光幕|公告|评论区|面板|奖励|进度|倒计时|交易内容|聊天大厅|排行榜)[：:]/.test(trimmed)) {
        return (
          <div key={key} className="my-2 pl-4 py-2 bg-cyan-500/10 rounded border-l-2 border-cyan-500/50 text-sm">
            <span className="text-cyan-400 font-medium">
              {trimmed.split(/[：:]/)[0]}：
            </span>
            <span className="text-white/70">
              {trimmed.split(/[：:]/)[1]}
            </span>
          </div>
        );
      }
      
      // === 场景标记（兼容旧格式 INT./EXT.） ===
      if (trimmed.startsWith('INT.') || trimmed.startsWith('EXT.') || 
          trimmed.startsWith('内景') || trimmed.startsWith('外景')) {
        return (
          <div key={key} className="mt-6 mb-3">
            <span className="inline-block px-3 py-1.5 bg-violet-500/20 text-violet-300 text-sm 
                           font-mono rounded-lg border border-violet-500/30">
              {trimmed}
            </span>
          </div>
        );
      }
      
      // === 空行 ===
      if (trimmed === '') {
        return <div key={key} className="h-2" />;
      }
      
      // === 普通段落/台词内容 ===
      return (
        <p key={key} className="text-white/70 leading-relaxed mb-1 text-sm">
          {renderInlineFormat(line, key)}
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
  if (!screenplay) {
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
          <FileText size={16} className="text-violet-400" />
          <span className="text-sm font-medium text-white/70">剧本内容</span>
          <span className="text-xs text-white/30 ml-2">
            {screenplay.length.toLocaleString()} 字
          </span>
        </div>

        <div className="flex items-center gap-1">
          {/* 刷新按钮 */}
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={loadScreenplayData}
            disabled={isLoadingData}
            className="p-2 rounded-lg text-white/40 hover:text-white/70 hover:bg-white/[0.06]
                     transition-colors duration-200 disabled:opacity-30 cursor-pointer"
            title="刷新"
          >
            <RefreshCw size={15} className={isLoadingData ? 'animate-spin' : ''} />
          </motion.button>

          {/* 复制按钮 */}
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={handleCopy}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-white/60 hover:text-white 
                     bg-white/[0.04] hover:bg-white/[0.08] transition-colors duration-200 cursor-pointer"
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
          <div className="bg-white/[0.02] rounded-2xl border border-white/[0.06] p-6">
            <div className="prose prose-invert prose-sm max-w-none">
              {renderContent(screenplay)}
            </div>
          </div>
        </motion.div>
      </div>
    </div>
  );
}
