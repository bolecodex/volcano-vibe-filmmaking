/**
 * 阶段一：Agent 交互面板
 */

import { useState, useRef, useEffect } from 'react';
import { motion } from 'framer-motion';
import {
  MessageSquare,
  Send,
  Loader2,
  Lightbulb,
} from 'lucide-react';

interface AgentPanelProps {
  onRefine: (instruction: string, targetIndices?: number[]) => Promise<void>;
  onNextStage?: () => Promise<void>;  // 改为可选，因为按钮已移走
  isLoading: boolean;
  canProceed?: boolean;
}

// 示例指令
const exampleInstructions = [
  '第二句加点结巴',
  '让面试官语气更严厉',
  '删除第3句',
  '在第2句后加一句旁白',
  '所有对话都加上语气词',
];

interface Message {
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
}

export default function AgentPanel({
  onRefine,
  isLoading,
}: AgentPanelProps) {
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState<Message[]>([
    {
      role: 'assistant',
      content: '你好！我可以帮你修改对话内容。告诉我你想怎么调整，比如"第二句加点结巴"或"面试官语气更严厉"。',
      timestamp: new Date(),
    },
  ]);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // 自动滚动到底部
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // 发送消息
  const handleSend = async () => {
    if (!input.trim() || isLoading) return;

    const userMessage: Message = {
      role: 'user',
      content: input.trim(),
      timestamp: new Date(),
    };
    setMessages((prev) => [...prev, userMessage]);
    setInput('');

    try {
      await onRefine(input.trim());
      
      const assistantMessage: Message = {
        role: 'assistant',
        content: '已根据你的要求修改了对话。还需要其他调整吗？',
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, assistantMessage]);
    } catch (err) {
      const errorMessage: Message = {
        role: 'assistant',
        content: `修改失败：${(err as Error).message}`,
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, errorMessage]);
    }
  };

  // 使用示例指令
  const handleExample = (example: string) => {
    setInput(example);
  };

  // 按回车发送
  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* 标题 */}
      <div className="flex-shrink-0 p-4 border-b border-white/5">
        <div className="flex items-center gap-2">
          <MessageSquare size={18} className="text-pink-400" />
          <h3 className="text-sm font-medium text-gray-300">对话分析 Agent</h3>
        </div>
      </div>

      {/* 消息列表 */}
      <div className="flex-1 overflow-auto p-4 space-y-4">
        {messages.map((message, index) => (
          <motion.div
            key={index}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
          >
            <div
              className={`max-w-[85%] px-4 py-3 rounded-2xl text-sm ${
                message.role === 'user'
                  ? 'bg-pink-500/20 text-gray-200'
                  : 'bg-white/5 text-gray-300'
              }`}
            >
              {message.content}
            </div>
          </motion.div>
        ))}
        <div ref={messagesEndRef} />
      </div>

      {/* 示例指令 */}
      <div className="flex-shrink-0 px-4 py-2 border-t border-white/5">
        <div className="flex items-center gap-1.5 mb-2">
          <Lightbulb size={12} className="text-yellow-400" />
          <span className="text-xs text-gray-600">示例指令</span>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {exampleInstructions.slice(0, 3).map((example) => (
            <button
              key={example}
              onClick={() => handleExample(example)}
              className="px-2 py-1 text-xs text-gray-500 bg-white/5 
                       hover:bg-white/10 hover:text-gray-300 rounded-lg transition-colors"
            >
              {example}
            </button>
          ))}
        </div>
      </div>

      {/* 输入框 */}
      <div className="flex-shrink-0 p-4 border-t border-white/5">
        <div className="flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="输入修改指令..."
            disabled={isLoading}
            className="flex-1 px-4 py-2.5 bg-white/5 border border-white/10 rounded-xl
                     text-sm text-gray-200 placeholder:text-gray-600
                     focus:outline-none focus:border-pink-500/30 focus:ring-1 focus:ring-pink-500/10
                     disabled:opacity-50 transition-all"
          />
          <button
            onClick={handleSend}
            disabled={!input.trim() || isLoading}
            className="flex-shrink-0 p-2.5 bg-pink-500 hover:bg-pink-400 
                     text-white rounded-xl transition-colors
                     disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
          >
            {isLoading ? (
              <Loader2 size={18} className="animate-spin" />
            ) : (
              <Send size={18} />
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
