/**
 * TTS 会话状态管理 Hook
 */

import { useState, useCallback, useEffect, useRef } from 'react';
import { ttsApi } from '../services/ttsApi';
import type {
  TTSSession,
  DialogueItem,
  VoiceMapping,
  SessionStatus,
  SessionSummary,
} from '../types/tts';

export interface UseTTSSessionResult {
  // 状态
  session: TTSSession | null;
  isLoading: boolean;
  error: string | null;
  
  // 流式分析状态
  streamingContent: string;
  isAnalyzing: boolean;
  
  // 阶段一：对话分析
  analyze: (userInput: string) => Promise<void>;
  cancelAnalyze: () => void;
  refineDialogue: (instruction: string, targetIndices?: number[]) => Promise<void>;
  updateDialogue: (dialogueList: DialogueItem[]) => Promise<void>;
  confirmDialogue: () => Promise<void>;
  
  // 阶段二：音色匹配
  matchVoices: () => Promise<void>;
  rematchVoice: (instruction: string, targetCharacters?: string[]) => Promise<void>;
  changeVoice: (character: string, voiceId: string, voiceName?: string) => Promise<void>;
  confirmVoices: () => Promise<void>;
  
  // 阶段三：批量合成
  synthesize: () => Promise<void>;
  
  // 会话管理
  createSession: (projectId?: number) => Promise<string>;
  loadSession: (sessionId: string) => Promise<void>;
  deleteSession: () => Promise<void>;
  refreshSession: () => Promise<void>;
}

export function useTTSSession(initialSessionId?: string): UseTTSSessionResult {
  const [session, setSession] = useState<TTSSession | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  
  // 流式分析状态
  const [streamingContent, setStreamingContent] = useState('');
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const analyzeAbortRef = useRef<(() => void) | null>(null);

  // 加载会话
  const loadSession = useCallback(async (sessionId: string) => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await ttsApi.getSessionFull(sessionId);
      if (data.success) {
        setSession({
          session_id: data.session_id,
          status: data.status,
          project_id: data.project_id,
          user_input: data.user_input,
          input_type: data.input_type,
          dialogue_list: data.dialogue_list || [],
          voice_mapping: data.voice_mapping || [],
          audio_files: data.audio_files || [],
          merged_audio: data.merged_audio,
          output_dir: data.output_dir,
          error: data.error,
          created_at: data.created_at,
          updated_at: data.updated_at,
        });
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  }, []);

  // 初始化加载
  useEffect(() => {
    if (initialSessionId) {
      loadSession(initialSessionId);
    }
  }, [initialSessionId, loadSession]);

  // 刷新会话
  const refreshSession = useCallback(async () => {
    if (session?.session_id) {
      await loadSession(session.session_id);
    }
  }, [session?.session_id, loadSession]);

  // 创建会话
  const createSession = useCallback(async (projectId?: number): Promise<string> => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await ttsApi.createSession({ project_id: projectId });
      const newSession: TTSSession = {
        session_id: response.session_id,
        status: response.status,
        project_id: response.project_id,
        user_input: undefined,
        input_type: undefined,
        dialogue_list: [],
        voice_mapping: [],
        audio_files: [],
        merged_audio: undefined,
        output_dir: undefined,
        error: undefined,
        created_at: response.created_at,
        updated_at: response.updated_at,
      };
      setSession(newSession);
      return response.session_id;
    } catch (err) {
      setError((err as Error).message);
      throw err;
    } finally {
      setIsLoading(false);
    }
  }, []);

  // 删除会话
  const deleteSession = useCallback(async () => {
    if (!session?.session_id) return;
    setIsLoading(true);
    try {
      await ttsApi.deleteSession(session.session_id);
      setSession(null);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  }, [session?.session_id]);

  // 取消分析
  const cancelAnalyze = useCallback(() => {
    if (analyzeAbortRef.current) {
      analyzeAbortRef.current();
      analyzeAbortRef.current = null;
    }
    setIsAnalyzing(false);
    setStreamingContent('');
  }, []);

  // 阶段一：分析输入（流式）
  const analyze = useCallback(async (userInput: string) => {
    if (!session?.session_id) {
      setError('会话未创建');
      return;
    }
    
    // 取消之前的请求
    cancelAnalyze();
    
    setIsLoading(true);
    setIsAnalyzing(true);
    setStreamingContent('');
    setError(null);
    
    try {
      const { abort, promise } = ttsApi.analyzeStream(
        session.session_id,
        { user_input: userInput },
        {
          onStart: () => {
            setStreamingContent('正在分析...\n');
            setSession(prev => prev ? {
              ...prev,
              status: 'analyzing',
              user_input: userInput,
              dialogue_list: [],
            } : null);
          },
          onChunk: (chunk) => {
            setStreamingContent(prev => prev + chunk);
          },
          onDialogue: (dialogue) => {
            setSession(prev => {
              if (!prev) return prev;
              const existing = prev.dialogue_list || [];
              const index = existing.findIndex(item => item.index === dialogue.index);
              let nextList = [...existing];
              if (index >= 0) {
                nextList[index] = { ...nextList[index], ...dialogue };
              } else {
                nextList.push(dialogue);
              }
              nextList = nextList.sort((a, b) => a.index - b.index);
              return {
                ...prev,
                status: 'analyzing',
                user_input: userInput,
                dialogue_list: nextList,
              };
            });
          },
          onComplete: (response) => {
            setSession(prev => prev ? {
              ...prev,
              status: 'dialogue_ready',
              user_input: userInput,
              input_type: response.input_type as any,
              dialogue_list: response.dialogue_list,
            } : null);
          },
          onError: (err) => {
            setError(err);
          },
        }
      );
      
      analyzeAbortRef.current = abort;
      await promise;
    } catch (err) {
      // 错误已在 onError 中处理
      if ((err as Error).name !== 'AbortError') {
        setError((err as Error).message);
      }
    } finally {
      setIsLoading(false);
      setIsAnalyzing(false);
      analyzeAbortRef.current = null;
    }
  }, [session?.session_id, cancelAnalyze]);

  // 阶段一：对话式修改
  const refineDialogue = useCallback(async (instruction: string, targetIndices?: number[]) => {
    if (!session?.session_id) return;
    setIsLoading(true);
    setError(null);
    try {
      const response = await ttsApi.refineDialogue(session.session_id, {
        instruction,
        target_indices: targetIndices,
      });
      if (response.success) {
        setSession(prev => prev ? {
          ...prev,
          dialogue_list: response.dialogue_list,
        } : null);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  }, [session?.session_id]);

  // 阶段一：手动更新对话
  const updateDialogue = useCallback(async (dialogueList: DialogueItem[]) => {
    if (!session?.session_id) return;
    setIsLoading(true);
    setError(null);
    try {
      const response = await ttsApi.updateDialogue(session.session_id, {
        dialogue_list: dialogueList,
      });
      if (response.success) {
        setSession(prev => prev ? {
          ...prev,
          dialogue_list: response.dialogue_list,
        } : null);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  }, [session?.session_id]);

  // 阶段一：确认对话
  const confirmDialogue = useCallback(async () => {
    if (!session?.session_id) return;
    setIsLoading(true);
    setError(null);
    try {
      await ttsApi.confirmDialogue(session.session_id);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  }, [session?.session_id]);

  // 阶段二：匹配音色
  const matchVoices = useCallback(async () => {
    if (!session?.session_id) return;
    setIsLoading(true);
    setError(null);
    try {
      const response = await ttsApi.matchVoices(session.session_id);
      if (response.success) {
        setSession(prev => prev ? {
          ...prev,
          status: 'voice_ready',
          voice_mapping: response.voice_mapping,
        } : null);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  }, [session?.session_id]);

  // 阶段二：对话式重新匹配
  const rematchVoice = useCallback(async (instruction: string, targetCharacters?: string[]) => {
    if (!session?.session_id) return;
    setIsLoading(true);
    setError(null);
    try {
      const response = await ttsApi.rematchVoice(session.session_id, {
        instruction,
        target_characters: targetCharacters,
      });
      if (response.success) {
        setSession(prev => prev ? {
          ...prev,
          voice_mapping: response.voice_mapping,
        } : null);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  }, [session?.session_id]);

  // 阶段二：手动更换音色
  const changeVoice = useCallback(async (
    character: string,
    voiceId: string,
    voiceName?: string
  ) => {
    if (!session?.session_id) return;
    setIsLoading(true);
    setError(null);
    try {
      const response = await ttsApi.changeVoice(session.session_id, character, {
        voice_id: voiceId,
        voice_name: voiceName,
      });
      if (response.success) {
        setSession(prev => prev ? {
          ...prev,
          voice_mapping: response.voice_mapping,
        } : null);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  }, [session?.session_id]);

  // 阶段二：确认音色
  const confirmVoices = useCallback(async () => {
    if (!session?.session_id) return;
    setIsLoading(true);
    setError(null);
    try {
      await ttsApi.confirmVoices(session.session_id);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  }, [session?.session_id]);

  // 阶段三：批量合成
  const synthesize = useCallback(async () => {
    if (!session?.session_id) return;
    setIsLoading(true);
    setError(null);
    try {
      const response = await ttsApi.synthesize(session.session_id);
      if (response.success) {
        setSession(prev => prev ? {
          ...prev,
          status: 'completed',
          audio_files: response.audio_files,
          merged_audio: response.merged_audio,
          output_dir: response.output_dir,
        } : null);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  }, [session?.session_id]);

  return {
    session,
    isLoading,
    error,
    streamingContent,
    isAnalyzing,
    analyze,
    cancelAnalyze,
    refineDialogue,
    updateDialogue,
    confirmDialogue,
    matchVoices,
    rematchVoice,
    changeVoice,
    confirmVoices,
    synthesize,
    createSession,
    loadSession,
    deleteSession,
    refreshSession,
  };
}

// ============================================================================
// 会话列表 Hook
// ============================================================================

export interface UseTTSSessionListResult {
  sessions: SessionSummary[];
  isLoading: boolean;
  error: string | null;
  total: number;
  page: number;
  pageSize: number;
  hasMore: boolean;
  refresh: () => Promise<void>;
  loadMore: () => Promise<void>;
  setSearch: (search: string) => void;
  setStatus: (status: string | undefined) => void;
}

export function useTTSSessionList(): UseTTSSessionListResult {
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize] = useState(20);
  const [hasMore, setHasMore] = useState(false);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState<string | undefined>(undefined);

  const loadSessions = useCallback(async (resetPage = true) => {
    setIsLoading(true);
    setError(null);
    try {
      const currentPage = resetPage ? 1 : page;
      const response = await ttsApi.listSessions({
        search: search || undefined,
        status: status || undefined,
        page: currentPage,
        page_size: pageSize,
      });
      if (response.success) {
        if (resetPage) {
          setSessions(response.sessions);
          setPage(1);
        } else {
          setSessions(prev => [...prev, ...response.sessions]);
        }
        setTotal(response.total);
        setHasMore(response.has_more);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setIsLoading(false);
    }
  }, [search, status, page, pageSize]);

  // 初始化加载
  useEffect(() => {
    loadSessions(true);
  }, [search, status]);

  const refresh = useCallback(async () => {
    await loadSessions(true);
  }, [loadSessions]);

  const loadMore = useCallback(async () => {
    if (hasMore && !isLoading) {
      setPage(prev => prev + 1);
      await loadSessions(false);
    }
  }, [hasMore, isLoading, loadSessions]);

  return {
    sessions,
    isLoading,
    error,
    total,
    page,
    pageSize,
    hasMore,
    refresh,
    loadMore,
    setSearch,
    setStatus,
  };
}

export default useTTSSession;
