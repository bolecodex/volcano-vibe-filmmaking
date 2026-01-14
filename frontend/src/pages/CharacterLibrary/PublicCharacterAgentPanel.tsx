/**
 * 公共角色库智能体助手面板
 * 
 * 使用 Context 共享会话状态，页面切换时保持会话
 */
import { useEffect, useRef } from 'react';
import { motion } from 'framer-motion';
import {
  Bot,
  Maximize2,
  Minimize2,
  RotateCcw,
  X,
  Loader2,
  ArrowUp,
  Sparkles,
  AlertTriangle,
} from 'lucide-react';
import { usePublicCharacterAgent } from '@/contexts/PublicCharacterAgentContext';

// Markdown 渲染组件
function ChatMarkdownRenderer({ content, isStreaming = false }: { content: string; isStreaming?: boolean }) {
  const renderContent = () => {
    const lines = content.split('\n');
    const elements: JSX.Element[] = [];
    let currentList: string[] = [];
    let listType: 'bullet' | 'number' | null = null;

    const flushList = () => {
      if (currentList.length > 0 && listType) {
        elements.push(
          <div key={`list-${elements.length}`} className="my-2 space-y-1">
            {currentList.map((item, idx) => (
              <div key={idx} className="flex items-start gap-2 text-sm">
                <span className="text-indigo-400/70 flex-shrink-0 w-5 text-right">
                  {listType === 'number' ? `${idx + 1}.` : '•'}
                </span>
                <span className="flex-1 break-all min-w-0">{parseInlineFormatting(item)}</span>
              </div>
            ))}
          </div>
        );
        currentList = [];
        listType = null;
      }
    };

    const parseInlineFormatting = (text: string): (string | JSX.Element)[] => {
      const result: (string | JSX.Element)[] = [];
      let remaining = text;
      let keyIndex = 0;

      while (remaining.length > 0) {
        const boldMatch = remaining.match(/\*\*(.+?)\*\*/);
        if (boldMatch && boldMatch.index !== undefined) {
          if (boldMatch.index > 0) {
            result.push(remaining.slice(0, boldMatch.index));
          }
          result.push(
            <span key={`bold-${keyIndex++}`} className="font-semibold text-white">
              {boldMatch[1]}
            </span>
          );
          remaining = remaining.slice(boldMatch.index + boldMatch[0].length);
        } else {
          result.push(remaining);
          break;
        }
      }

      return result;
    };

    lines.forEach((line, idx) => {
      const trimmedLine = line.trim();

      if (trimmedLine === '') {
        flushList();
        elements.push(<div key={`empty-${idx}`} className="h-2" />);
        return;
      }

      if (trimmedLine.startsWith('### ')) {
        flushList();
        const title = trimmedLine.slice(4);
        elements.push(
          <div key={`h3-${idx}`} className="text-base font-semibold text-white mt-4 mb-2 pb-1 border-b border-white/10">
            {parseInlineFormatting(title)}
          </div>
        );
        return;
      }

      if (trimmedLine.startsWith('#### ')) {
        flushList();
        const title = trimmedLine.slice(5);
        elements.push(
          <div key={`h4-${idx}`} className="text-sm font-medium text-indigo-300 mt-3 mb-1.5">
            {parseInlineFormatting(title)}
          </div>
        );
        return;
      }

      const numberMatch = trimmedLine.match(/^(\d+)\.\s+(.+)$/);
      if (numberMatch) {
        if (listType !== 'number') {
          flushList();
          listType = 'number';
        }
        currentList.push(numberMatch[2]);
        return;
      }

      if (trimmedLine.startsWith('- ') || trimmedLine.startsWith('• ')) {
        if (listType !== 'bullet') {
          flushList();
          listType = 'bullet';
        }
        currentList.push(trimmedLine.slice(2));
        return;
      }

      flushList();
      elements.push(
        <div key={`p-${idx}`} className="text-sm leading-relaxed break-all">
          {parseInlineFormatting(trimmedLine)}
        </div>
      );
    });

    flushList();
    return elements;
  };

  return (
    <div className="chat-markdown space-y-0.5 overflow-hidden">
      {renderContent()}
      {isStreaming && (
        <span className="inline-block w-2 h-4 bg-indigo-400 ml-1 animate-pulse align-middle" />
      )}
    </div>
  );
}

// 组件属性
interface PublicCharacterAgentPanelProps {
  isMaximized: boolean;
  onMaximize: () => void;
  onClose: () => void;
  onDataUpdated: () => void;
}

export default function PublicCharacterAgentPanel({
  isMaximized,
  onMaximize,
  onClose,
  onDataUpdated,
}: PublicCharacterAgentPanelProps) {
  const {
    sessionId,
    messages,
    isLoading,
    isCreatingSession,
    currentResponse,
    toolCalls,
    inputValue,
    setInputValue,
    initSession,
    sendMessage,
    startNewSession,
    registerDataUpdatedCallback,
    unregisterDataUpdatedCallback,
  } = usePublicCharacterAgent();

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // 初始化会话（懒加载 - 面板挂载时调用）
  useEffect(() => {
    initSession();
  }, [initSession]);

  // 注册数据更新回调
  useEffect(() => {
    registerDataUpdatedCallback(onDataUpdated);
    return () => {
      unregisterDataUpdatedCallback(onDataUpdated);
    };
  }, [onDataUpdated, registerDataUpdatedCallback, unregisterDataUpdatedCallback]);

  // 滚动到底部
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, currentResponse]);

  // 处理按键
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  // 自动调整输入框高度
  const handleInputChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInputValue(e.target.value);
    e.target.style.height = 'auto';
    const lineHeight = 20;
    const minHeight = lineHeight * 3;
    const maxHeight = lineHeight * 8;
    const newHeight = Math.min(Math.max(e.target.scrollHeight, minHeight), maxHeight);
    e.target.style.height = `${newHeight}px`;
  };

  return (
    <motion.div
      initial={{ x: 100, opacity: 0 }}
      animate={{ x: 0, opacity: 1 }}
      exit={{ x: 100, opacity: 0 }}
      transition={{ type: 'spring', stiffness: 300, damping: 30 }}
      className="w-full h-full bg-[#0a0a0c] border-l border-white/[0.04] flex flex-col overflow-hidden"
    >
      {/* 头部工具栏 */}
      <div className="flex-shrink-0 flex items-center justify-between px-4 py-3 border-b border-white/[0.04] bg-white/[0.01]">
        <div className="flex items-center gap-2">
          <Bot size={18} className="text-indigo-400" />
          <span className="text-sm font-medium text-white/80">角色创建助手</span>
          {sessionId && (
            <span className="text-[10px] text-white/30 px-1.5 py-0.5 bg-white/5 rounded">
              会话中
            </span>
          )}
        </div>
        <div className="flex items-center gap-1">
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={startNewSession}
            disabled={isLoading || !sessionId}
            title="新建会话"
            className="p-1.5 rounded-lg text-white/40 hover:text-white/70 hover:bg-white/[0.06]
                     transition-all disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer"
          >
            <RotateCcw size={16} />
          </motion.button>
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={onMaximize}
            title={isMaximized ? '还原' : '最大化'}
            className="p-1.5 rounded-lg text-white/40 hover:text-white/70 hover:bg-white/[0.06]
                     transition-all cursor-pointer"
          >
            {isMaximized ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
          </motion.button>
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={onClose}
            title="关闭"
            className="p-1.5 rounded-lg text-white/40 hover:text-red-400 hover:bg-red-500/10
                     transition-all cursor-pointer"
          >
            <X size={16} />
          </motion.button>
        </div>
      </div>

      {/* 消息区域 */}
      <div className="flex-1 overflow-y-auto overflow-x-hidden p-4 space-y-3 custom-scrollbar">
        {isCreatingSession ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 size={24} className="animate-spin text-indigo-400" />
          </div>
        ) : (
          <>
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-2.5 overflow-hidden ${
                    msg.role === 'user'
                      ? 'bg-indigo-600 text-white rounded-br-md'
                      : 'bg-white/[0.04] text-white/80 rounded-bl-md border border-white/[0.06]'
                  }`}
                >
                  {msg.role === 'assistant' ? (
                    <ChatMarkdownRenderer content={msg.content} />
                  ) : (
                    <p className="text-sm whitespace-pre-wrap break-words">{msg.content}</p>
                  )}
                </div>
              </div>
            ))}

            {toolCalls.length > 0 && (
              <div className="space-y-2">
                {toolCalls.map((tc) => (
                  <div
                    key={tc.id}
                    className="flex items-center gap-2 px-3 py-2 bg-white/[0.02] rounded-lg border border-white/[0.04]"
                  >
                    {tc.status === 'calling' ? (
                      <Loader2 size={14} className="animate-spin text-indigo-400" />
                    ) : tc.status === 'success' ? (
                      <Sparkles size={14} className="text-emerald-400" />
                    ) : (
                      <AlertTriangle size={14} className="text-red-400" />
                    )}
                    <span className="text-xs text-white/50">
                      {tc.status === 'calling' ? '正在执行' : tc.status === 'success' ? '已完成' : '执行失败'}：
                      <span className="text-white/70 font-medium ml-1">{tc.name}</span>
                    </span>
                  </div>
                ))}
              </div>
            )}

            {currentResponse && (
              <div className="flex justify-start">
                <div className="max-w-[85%] rounded-2xl rounded-bl-md px-4 py-2.5 bg-white/[0.04] border border-white/[0.06] overflow-hidden">
                  <ChatMarkdownRenderer content={currentResponse} isStreaming />
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </>
        )}
      </div>

      {/* 输入区域 */}
      <div className="flex-shrink-0 p-3 border-t border-white/[0.04] bg-white/[0.01]">
        <div className="relative">
          <textarea
            ref={textareaRef}
            value={inputValue}
            onChange={handleInputChange}
            onKeyDown={handleKeyDown}
            placeholder="描述你想创建的角色..."
            disabled={isLoading || !sessionId}
            className="w-full px-4 py-3 pr-12 bg-white/[0.04] border border-white/[0.06] rounded-xl
                     text-sm text-white/90 placeholder:text-white/30 resize-none
                     focus:outline-none focus:border-indigo-500/50 focus:ring-1 focus:ring-indigo-500/20
                     disabled:opacity-50 disabled:cursor-not-allowed custom-scrollbar"
            style={{ minHeight: '60px', maxHeight: '160px' }}
          />
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={sendMessage}
            disabled={!inputValue.trim() || isLoading || !sessionId}
            className="absolute right-2 bottom-2 p-2 rounded-lg bg-indigo-600 text-white
                     disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer
                     hover:bg-indigo-500 transition-colors"
          >
            {isLoading ? (
              <Loader2 size={16} className="animate-spin" />
            ) : (
              <ArrowUp size={16} />
            )}
          </motion.button>
        </div>
      </div>
    </motion.div>
  );
}
