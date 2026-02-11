/**
 * 公共道具库/场景库智能体助手面板（通用）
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
import type { ChatMessage, ToolCallInfo } from '@/contexts/PublicLibraryAgentContext';

// Markdown 简易渲染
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
                <span className="text-white/40 flex-shrink-0 w-5 text-right">{listType === 'number' ? `${idx + 1}.` : '•'}</span>
                <span className="flex-1 break-all min-w-0">{parseBold(item)}</span>
              </div>
            ))}
          </div>
        );
        currentList = [];
        listType = null;
      }
    };

    const parseBold = (text: string): (string | JSX.Element)[] => {
      const result: (string | JSX.Element)[] = [];
      let remaining = text;
      let ki = 0;
      while (remaining.length > 0) {
        const m = remaining.match(/\*\*(.+?)\*\*/);
        if (m && m.index !== undefined) {
          if (m.index > 0) result.push(remaining.slice(0, m.index));
          result.push(<span key={`b-${ki++}`} className="font-semibold text-white">{m[1]}</span>);
          remaining = remaining.slice(m.index + m[0].length);
        } else { result.push(remaining); break; }
      }
      return result;
    };

    lines.forEach((line, idx) => {
      const t = line.trim();
      if (t === '') { flushList(); elements.push(<div key={`e-${idx}`} className="h-2" />); return; }
      const nm = t.match(/^(\d+)\.\s+(.+)$/);
      if (nm) { if (listType !== 'number') { flushList(); listType = 'number'; } currentList.push(nm[2]); return; }
      if (t.startsWith('- ') || t.startsWith('• ')) { if (listType !== 'bullet') { flushList(); listType = 'bullet'; } currentList.push(t.slice(2)); return; }
      flushList();
      elements.push(<div key={`p-${idx}`} className="text-sm leading-relaxed break-all">{parseBold(t)}</div>);
    });
    flushList();
    return elements;
  };

  return (
    <div className="chat-markdown space-y-0.5 overflow-hidden">
      {renderContent()}
      {isStreaming && <span className="inline-block w-2 h-4 bg-white/40 ml-1 animate-pulse align-middle" />}
    </div>
  );
}

// 配置
interface AgentPanelConfig {
  title: string;
  placeholder: string;
  accentColor: string; // tailwind color prefix like "amber" or "blue"
}

const CONFIG: Record<string, AgentPanelConfig> = {
  prop: { title: '道具创建助手', placeholder: '描述你想创建的道具...', accentColor: 'amber' },
  scene: { title: '场景创建助手', placeholder: '描述你想创建的场景...', accentColor: 'blue' },
};

interface PublicLibraryAgentPanelProps {
  agentType: 'prop' | 'scene';
  isMaximized: boolean;
  onMaximize: () => void;
  onClose: () => void;
  onDataUpdated: () => void;
  // Agent state from context
  sessionId: string | null;
  messages: ChatMessage[];
  isLoading: boolean;
  isCreatingSession: boolean;
  currentResponse: string;
  toolCalls: ToolCallInfo[];
  inputValue: string;
  setInputValue: (v: string) => void;
  initSession: () => void;
  sendMessage: () => void;
  startNewSession: () => void;
  registerDataUpdatedCallback: (cb: () => void) => void;
  unregisterDataUpdatedCallback: (cb: () => void) => void;
}

export default function PublicLibraryAgentPanel({
  agentType,
  isMaximized,
  onMaximize,
  onClose,
  onDataUpdated,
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
}: PublicLibraryAgentPanelProps) {
  const cfg = CONFIG[agentType];
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => { initSession(); }, [initSession]);

  useEffect(() => {
    registerDataUpdatedCallback(onDataUpdated);
    return () => { unregisterDataUpdatedCallback(onDataUpdated); };
  }, [onDataUpdated, registerDataUpdatedCallback, unregisterDataUpdatedCallback]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, currentResponse]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); }
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInputValue(e.target.value);
    e.target.style.height = 'auto';
    const newH = Math.min(Math.max(e.target.scrollHeight, 60), 160);
    e.target.style.height = `${newH}px`;
  };

  const accentBg = agentType === 'prop' ? 'bg-amber-600' : 'bg-blue-600';
  const accentHover = agentType === 'prop' ? 'hover:bg-amber-500' : 'hover:bg-blue-500';
  const accentText = agentType === 'prop' ? 'text-amber-400' : 'text-blue-400';
  const accentBorder = agentType === 'prop' ? 'focus:border-amber-500/50 focus:ring-amber-500/20' : 'focus:border-blue-500/50 focus:ring-blue-500/20';
  const userBubble = agentType === 'prop' ? 'bg-amber-600' : 'bg-blue-600';

  return (
    <motion.div
      initial={{ x: 100, opacity: 0 }}
      animate={{ x: 0, opacity: 1 }}
      exit={{ x: 100, opacity: 0 }}
      transition={{ type: 'spring', stiffness: 300, damping: 30 }}
      className="w-full h-full bg-[#0a0a0c] border-l border-white/[0.04] flex flex-col overflow-hidden"
    >
      {/* 头部 */}
      <div className="flex-shrink-0 flex items-center justify-between px-4 py-3 border-b border-white/[0.04] bg-white/[0.01]">
        <div className="flex items-center gap-2">
          <Bot size={18} className={accentText} />
          <span className="text-sm font-medium text-white/80">{cfg.title}</span>
          {sessionId && <span className="text-[10px] text-white/30 px-1.5 py-0.5 bg-white/5 rounded">会话中</span>}
        </div>
        <div className="flex items-center gap-1">
          <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
            onClick={startNewSession} disabled={isLoading || !sessionId} title="新建会话"
            className="p-1.5 rounded-lg text-white/40 hover:text-white/70 hover:bg-white/[0.06] transition-all disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer">
            <RotateCcw size={16} />
          </motion.button>
          <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
            onClick={onMaximize} title={isMaximized ? '还原' : '最大化'}
            className="p-1.5 rounded-lg text-white/40 hover:text-white/70 hover:bg-white/[0.06] transition-all cursor-pointer">
            {isMaximized ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
          </motion.button>
          <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
            onClick={onClose} title="关闭"
            className="p-1.5 rounded-lg text-white/40 hover:text-red-400 hover:bg-red-500/10 transition-all cursor-pointer">
            <X size={16} />
          </motion.button>
        </div>
      </div>

      {/* 消息区域 */}
      <div className="flex-1 overflow-y-auto overflow-x-hidden p-4 space-y-3 custom-scrollbar">
        {isCreatingSession ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 size={24} className={`animate-spin ${accentText}`} />
          </div>
        ) : (
          <>
            {messages.map((msg) => (
              <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-[85%] rounded-2xl px-4 py-2.5 overflow-hidden ${
                  msg.role === 'user'
                    ? `${userBubble} text-white rounded-br-md`
                    : 'bg-white/[0.04] text-white/80 rounded-bl-md border border-white/[0.06]'
                }`}>
                  {msg.role === 'assistant' ? <ChatMarkdownRenderer content={msg.content} /> : <p className="text-sm whitespace-pre-wrap break-words">{msg.content}</p>}
                </div>
              </div>
            ))}

            {toolCalls.length > 0 && (
              <div className="space-y-2">
                {toolCalls.map((tc) => (
                  <div key={tc.id} className="flex items-center gap-2 px-3 py-2 bg-white/[0.02] rounded-lg border border-white/[0.04]">
                    {tc.status === 'calling' ? <Loader2 size={14} className={`animate-spin ${accentText}`} /> : tc.status === 'success' ? <Sparkles size={14} className="text-emerald-400" /> : <AlertTriangle size={14} className="text-red-400" />}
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
            placeholder={cfg.placeholder}
            disabled={isLoading || !sessionId}
            className={`w-full px-4 py-3 pr-12 bg-white/[0.04] border border-white/[0.06] rounded-xl
                     text-sm text-white/90 placeholder:text-white/30 resize-none
                     focus:outline-none ${accentBorder} focus:ring-1
                     disabled:opacity-50 disabled:cursor-not-allowed custom-scrollbar`}
            style={{ minHeight: '60px', maxHeight: '160px' }}
          />
          <motion.button
            whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
            onClick={sendMessage}
            disabled={!inputValue.trim() || isLoading || !sessionId}
            className={`absolute right-2 bottom-2 p-2 rounded-lg ${accentBg} text-white
                     disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer
                     ${accentHover} transition-colors`}
          >
            {isLoading ? <Loader2 size={16} className="animate-spin" /> : <ArrowUp size={16} />}
          </motion.button>
        </div>
      </div>
    </motion.div>
  );
}
