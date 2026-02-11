/**
 * 公共道具库/场景库智能体上下文（通用）
 * 
 * 通过 agentType 参数区分道具和场景
 */
import { createContext, useContext, useState, useEffect, useRef, useCallback, ReactNode } from 'react';
import { api } from '@/services/api';

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
}

export interface ToolCallInfo {
  id: string;
  name: string;
  args: Record<string, unknown>;
  status: 'calling' | 'success' | 'error';
  result?: string;
}

interface PublicLibraryAgentContextType {
  sessionId: string | null;
  messages: ChatMessage[];
  isLoading: boolean;
  isCreatingSession: boolean;
  currentResponse: string;
  toolCalls: ToolCallInfo[];
  inputValue: string;
  setInputValue: (value: string) => void;
  initSession: () => void;
  sendMessage: () => void;
  startNewSession: () => void;
  onDataUpdatedCallbacks: Set<() => void>;
  registerDataUpdatedCallback: (callback: () => void) => void;
  unregisterDataUpdatedCallback: (callback: () => void) => void;
}

// 道具
const PropAgentContext = createContext<PublicLibraryAgentContextType | null>(null);
// 场景
const SceneAgentContext = createContext<PublicLibraryAgentContextType | null>(null);

const WELCOME_MAP: Record<string, string> = {
  prop: `你好！我是公共道具库的智能助手。\n\n我可以帮助你创建和管理公共道具，包括：\n- 创建新道具（描述道具特点即可）\n- 查询现有道具\n- 更新道具信息\n\n你可以这样说：\n- "创建一把古风宝剑"\n- "查看当前有哪些道具"\n- "搜索武器类道具"\n\n有什么我可以帮你的吗？`,
  scene: `你好！我是公共场景库的智能助手。\n\n我可以帮助你创建和管理公共场景，包括：\n- 创建新场景（描述场景特点即可）\n- 查询现有场景\n- 更新场景信息\n\n你可以这样说：\n- "创建一个古风山顶场景"\n- "查看当前有哪些场景"\n- "搜索室外场景"\n\n有什么我可以帮你的吗？`,
};

function createAgentProvider(agentType: 'prop' | 'scene') {
  const Context = agentType === 'prop' ? PropAgentContext : SceneAgentContext;

  return function AgentProvider({ children }: { children: ReactNode }) {
    const [sessionId, setSessionId] = useState<string | null>(null);
    const [messages, setMessages] = useState<ChatMessage[]>([]);
    const [inputValue, setInputValue] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const [isCreatingSession, setIsCreatingSession] = useState(false);
    const [currentResponse, setCurrentResponse] = useState('');
    const [toolCalls, setToolCalls] = useState<ToolCallInfo[]>([]);
    const abortControllerRef = useRef<AbortController | null>(null);
    const onDataUpdatedCallbacksRef = useRef<Set<() => void>>(new Set());

    const registerDataUpdatedCallback = useCallback((cb: () => void) => { onDataUpdatedCallbacksRef.current.add(cb); }, []);
    const unregisterDataUpdatedCallback = useCallback((cb: () => void) => { onDataUpdatedCallbacksRef.current.delete(cb); }, []);
    const notifyDataUpdated = useCallback(() => { onDataUpdatedCallbacksRef.current.forEach(cb => setTimeout(cb, 0)); }, []);

    const createSession = useCallback(async () => {
      if (sessionId || isCreatingSession) return;
      setIsCreatingSession(true);
      try {
        const response = await api.createPublicLibraryAgentSession(agentType);
        if (response.success) {
          setSessionId(response.session_id);
          setMessages([{
            id: 'welcome',
            role: 'assistant',
            content: WELCOME_MAP[agentType],
            timestamp: new Date(),
          }]);
        }
      } catch (error) {
        console.error(`创建${agentType}助手会话失败:`, error);
      } finally {
        setIsCreatingSession(false);
      }
    }, [sessionId, isCreatingSession]);

    useEffect(() => {
      return () => { abortControllerRef.current?.abort(); };
    }, []);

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

      abortControllerRef.current = api.streamChatWithPublicLibraryAgent(
        agentType,
        sessionId,
        userMessage.content,
        {
          onText: (content) => setCurrentResponse(prev => prev + content),
          onToolCall: (event) => setToolCalls(prev => [...prev, { id: event.id, name: event.name, args: event.args, status: 'calling' }]),
          onToolResult: (event) => setToolCalls(prev => prev.map(tc => tc.id === event.id || tc.name === event.name ? { ...tc, status: event.success ? 'success' : 'error', result: event.result } : tc)),
          onDone: () => {
            setCurrentResponse(prev => {
              if (prev) {
                setMessages(msgs => [...msgs, { id: `assistant-${Date.now()}`, role: 'assistant', content: prev, timestamp: new Date() }]);
                if (prev.includes('✅') || prev.includes('成功') || prev.includes('已创建')) notifyDataUpdated();
              }
              return '';
            });
            setToolCalls([]);
            setIsLoading(false);
          },
          onError: (error) => {
            setMessages(prev => [...prev, { id: `error-${Date.now()}`, role: 'assistant', content: `发生错误: ${error}`, timestamp: new Date() }]);
            setCurrentResponse('');
            setToolCalls([]);
            setIsLoading(false);
          },
        },
      );
    }, [inputValue, sessionId, isLoading, notifyDataUpdated]);

    const startNewSession = useCallback(async () => {
      abortControllerRef.current?.abort();
      if (!sessionId) return;
      try {
        const response = await api.newPublicLibraryAgentConversation(agentType, sessionId);
        if (response.success && response.session_id) {
          setSessionId(response.session_id);
          setMessages([{ id: 'welcome-new', role: 'assistant', content: `已创建新对话。有什么我可以帮你的吗？`, timestamp: new Date() }]);
          setCurrentResponse('');
        }
      } catch (error) {
        console.error('创建新会话失败:', error);
      }
    }, [sessionId]);

    const value: PublicLibraryAgentContextType = {
      sessionId, messages, isLoading, isCreatingSession, currentResponse, toolCalls,
      inputValue, setInputValue,
      initSession: createSession, sendMessage, startNewSession,
      onDataUpdatedCallbacks: onDataUpdatedCallbacksRef.current,
      registerDataUpdatedCallback, unregisterDataUpdatedCallback,
    };

    return <Context.Provider value={value}>{children}</Context.Provider>;
  };
}

export const PublicPropAgentProvider = createAgentProvider('prop');
export const PublicSceneAgentProvider = createAgentProvider('scene');

export function usePublicPropAgent() {
  const ctx = useContext(PropAgentContext);
  if (!ctx) throw new Error('usePublicPropAgent must be used within PublicPropAgentProvider');
  return ctx;
}

export function usePublicSceneAgent() {
  const ctx = useContext(SceneAgentContext);
  if (!ctx) throw new Error('usePublicSceneAgent must be used within PublicSceneAgentProvider');
  return ctx;
}
