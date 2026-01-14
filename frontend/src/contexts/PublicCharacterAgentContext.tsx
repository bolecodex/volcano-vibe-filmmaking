/**
 * 公共角色库智能体上下文
 * 
 * 跨页面共享智能体会话状态，避免页面切换时重新创建会话
 * 支持页面上下文传递，帮助 Agent 理解用户意图
 */
import { createContext, useContext, useState, useEffect, useRef, useCallback, ReactNode } from 'react';
import { api } from '@/services/api';
import type { PageContext as PageContextType } from '@/types/pageContext';

// 聊天消息类型
export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
}

// 工具调用信息类型
export interface ToolCallInfo {
  id: string;
  name: string;
  args: Record<string, unknown>;
  status: 'calling' | 'success' | 'error';
  result?: string;
}

// Context 类型
interface PublicCharacterAgentContextType {
  // 会话状态
  sessionId: string | null;
  messages: ChatMessage[];
  isLoading: boolean;
  isCreatingSession: boolean;
  currentResponse: string;
  toolCalls: ToolCallInfo[];
  
  // 输入状态
  inputValue: string;
  setInputValue: (value: string) => void;
  
  // 页面上下文
  pageContext: PageContextType | null;
  setPageContext: (context: PageContextType | null) => void;
  
  // 操作方法
  initSession: () => void;  // 懒加载初始化会话
  sendMessage: () => void;
  startNewSession: () => void;
  
  // 用于外部触发数据刷新的回调
  onDataUpdatedCallbacks: Set<() => void>;
  registerDataUpdatedCallback: (callback: () => void) => void;
  unregisterDataUpdatedCallback: (callback: () => void) => void;
}

const PublicCharacterAgentContext = createContext<PublicCharacterAgentContextType | null>(null);

// Provider 组件
export function PublicCharacterAgentProvider({ children }: { children: ReactNode }) {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isCreatingSession, setIsCreatingSession] = useState(false);
  const [currentResponse, setCurrentResponse] = useState('');
  const [toolCalls, setToolCalls] = useState<ToolCallInfo[]>([]);
  const [pageContext, setPageContext] = useState<PageContextType | null>(null);
  
  const abortControllerRef = useRef<AbortController | null>(null);
  const onDataUpdatedCallbacksRef = useRef<Set<() => void>>(new Set());

  // 注册数据更新回调
  const registerDataUpdatedCallback = useCallback((callback: () => void) => {
    onDataUpdatedCallbacksRef.current.add(callback);
  }, []);

  // 注销数据更新回调
  const unregisterDataUpdatedCallback = useCallback((callback: () => void) => {
    onDataUpdatedCallbacksRef.current.delete(callback);
  }, []);

  // 通知所有注册的回调
  const notifyDataUpdated = useCallback(() => {
    onDataUpdatedCallbacksRef.current.forEach(callback => {
      setTimeout(() => callback(), 0);
    });
  }, []);

  // 创建会话（懒加载 - 只在面板打开时调用）
  const createSession = useCallback(async () => {
    if (sessionId || isCreatingSession) return; // 已有会话或正在创建，不重复创建
    
    setIsCreatingSession(true);
    try {
      const response = await api.createPublicCharacterAgentSession();
      if (response.success) {
        setSessionId(response.session_id);
        setMessages([{
          id: 'welcome',
          role: 'assistant',
          content: `你好！我是公共角色库的智能助手。\n\n我可以帮助你创建和管理公共角色，包括：\n- 创建新角色（描述人物特点即可）\n- 生成角色预览图\n- 查询现有角色\n- 更新角色信息\n\n你可以这样说：\n- "创建一个古风女侠角色"\n- "帮我生成角色预览图"\n- "查看当前有哪些角色"\n\n有什么我可以帮你的吗？`,
          timestamp: new Date(),
        }]);
      }
    } catch (error) {
      console.error('创建会话失败:', error);
    } finally {
      setIsCreatingSession(false);
    }
  }, [sessionId, isCreatingSession]);

  // 清理函数
  useEffect(() => {
    return () => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
    };
  }, []);

  // 发送消息
  const sendMessage = useCallback(async () => {
    if (!inputValue.trim() || !sessionId || isLoading) return;

    const userMessage: ChatMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: inputValue.trim(),
      timestamp: new Date(),
    };

    setMessages(prev => [...prev, userMessage]);
    setInputValue('');
    setIsLoading(true);
    setCurrentResponse('');
    setToolCalls([]);

    // 构建页面上下文（如果有）
    const contextForApi = pageContext ? {
      page: pageContext.page,
      tab: pageContext.tab,
      focus: pageContext.focus ? {
        type: pageContext.focus.type,
        id: pageContext.focus.id,
        name: pageContext.focus.name,
        context: pageContext.focus.context,
      } : undefined,
      selected: pageContext.selected?.map(s => ({
        type: s.type,
        id: s.id,
        name: s.name,
      })),
      state: pageContext.state ? {
        editing: pageContext.state.editing,
        modal: pageContext.state.modal,
      } : undefined,
    } : undefined;

    abortControllerRef.current = api.streamChatWithPublicCharacterAgent(
      sessionId,
      userMessage.content,
      {
        onText: (content) => {
          setCurrentResponse(prev => prev + content);
        },
        onToolCall: (event) => {
          setToolCalls(prev => [...prev, {
            id: event.id,
            name: event.name,
            args: event.args,
            status: 'calling',
          }]);
        },
        onToolResult: (event) => {
          setToolCalls(prev => prev.map(tc => 
            tc.id === event.id || tc.name === event.name
              ? { ...tc, status: event.success ? 'success' : 'error', result: event.result }
              : tc
          ));
        },
        onDone: () => {
          setCurrentResponse(prev => {
            if (prev) {
              const assistantMessage: ChatMessage = {
                id: `assistant-${Date.now()}`,
                role: 'assistant',
                content: prev,
                timestamp: new Date(),
              };
              setMessages(msgs => [...msgs, assistantMessage]);
              
              // 检查是否执行了操作，通知数据更新
              if (prev.includes('✅') || prev.includes('成功') || prev.includes('已创建') || prev.includes('已生成')) {
                notifyDataUpdated();
              }
            }
            return '';
          });
          setToolCalls([]);
          setIsLoading(false);
        },
        onError: (error) => {
          console.error('对话错误:', error);
          setMessages(prev => [...prev, {
            id: `error-${Date.now()}`,
            role: 'assistant',
            content: `发生错误: ${error}`,
            timestamp: new Date(),
          }]);
          setCurrentResponse('');
          setToolCalls([]);
          setIsLoading(false);
        },
      },
      contextForApi  // 传递页面上下文
    );
  }, [inputValue, sessionId, isLoading, notifyDataUpdated, pageContext]);

  // 新建会话
  const startNewSession = useCallback(async () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    
    if (!sessionId) return;
    
    try {
      const response = await api.newPublicCharacterAgentConversation(sessionId);
      
      if (response.success && response.session_id) {
        setSessionId(response.session_id);
        setMessages([]);
        setCurrentResponse('');
        
        setMessages([{
          id: 'welcome-new',
          role: 'assistant',
          content: `已创建新对话。\n\n我是公共角色库的智能助手，有什么我可以帮你的吗？`,
          timestamp: new Date(),
        }]);
      }
    } catch (error) {
      console.error('创建新会话失败:', error);
    }
  }, [sessionId]);

  const value: PublicCharacterAgentContextType = {
    sessionId,
    messages,
    isLoading,
    isCreatingSession,
    currentResponse,
    toolCalls,
    inputValue,
    setInputValue,
    pageContext,
    setPageContext,
    initSession: createSession,
    sendMessage,
    startNewSession,
    onDataUpdatedCallbacks: onDataUpdatedCallbacksRef.current,
    registerDataUpdatedCallback,
    unregisterDataUpdatedCallback,
  };

  return (
    <PublicCharacterAgentContext.Provider value={value}>
      {children}
    </PublicCharacterAgentContext.Provider>
  );
}

// Hook
export function usePublicCharacterAgent() {
  const context = useContext(PublicCharacterAgentContext);
  if (!context) {
    throw new Error('usePublicCharacterAgent must be used within a PublicCharacterAgentProvider');
  }
  return context;
}
