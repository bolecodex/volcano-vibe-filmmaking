/**
 * TTS Agent 主页面 - 语音合成工作台
 * 
 * 三栏式布局：
 * - 左栏：会话列表
 * - 中栏：主内容区（输入/流式日志/结果）
 * - 右栏：Agent 交互面板
 */

import { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ArrowLeft,
  ArrowRight,
  Plus,
  Loader2,
  MessageSquare,
  Mic,
} from 'lucide-react';
import TopBar from '@/components/TopBar';
import StatusBar from '@/components/StatusBar';
import { useTTSSession, useTTSSessionList } from './hooks/useTTSSession';
import { useTTSSSE } from './hooks/useTTSSSE';
import { ttsApi } from './services/ttsApi';
import SessionList from './components/SessionList';
import StageIndicator from './components/StageIndicator';
import InputPanel from './components/Stage1/InputPanel';
import DialogueList from './components/Stage1/DialogueList';
import AgentPanel from './components/Stage1/AgentPanel';
import VoiceMappingList from './components/Stage2/VoiceMappingList';
import VoiceAgentPanel from './components/Stage2/VoiceAgentPanel';
import SynthesisProgress from './components/Stage3/SynthesisProgress';
import ResultPanel from './components/Stage3/ResultPanel';
import type { Stage, StreamingLog, TTSEvent } from './types/tts';

export default function TTSAgentPage() {
  const { sessionId: urlSessionId } = useParams<{ sessionId?: string }>();
  const navigate = useNavigate();
  
  // 会话管理
  const {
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
  } = useTTSSession(urlSessionId);

  // 会话列表
  const sessionList = useTTSSessionList();

  // 流式日志
  const [streamingLogs, setStreamingLogs] = useState<StreamingLog[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);

  // SSE 事件处理
  const handleSSEEvent = useCallback((event: TTSEvent) => {
    const log: StreamingLog = {
      id: `${Date.now()}-${Math.random()}`,
      type: 'info',
      message: '',
      timestamp: new Date(),
    };

    switch (event.type) {
      case 'tts:analyze:start':
        log.message = '正在分析对话结构...';
        setIsStreaming(true);
        break;
      case 'tts:analyze:chunk':
        log.message = event.data.chunk || event.data.message || '';
        break;
      case 'tts:analyze:complete':
        log.type = 'success';
        log.message = `分析完成，识别到 ${event.data.dialogue_count || 0} 条对话`;
        setIsStreaming(false);
        refreshSession();
        break;
      case 'tts:match:start':
        log.message = '正在匹配音色...';
        setIsStreaming(true);
        break;
      case 'tts:match:character':
        log.message = `匹配角色: ${event.data.character} → ${event.data.voice_name}`;
        break;
      case 'tts:preview:ready':
        log.message = `试听音频就绪: ${event.data.character}`;
        break;
      case 'tts:match:complete':
        log.type = 'success';
        log.message = `音色匹配完成，共 ${event.data.count || 0} 个角色`;
        setIsStreaming(false);
        refreshSession();
        break;
      case 'tts:synth:start':
        log.message = '开始批量合成...';
        setIsStreaming(true);
        break;
      case 'tts:synth:item':
        log.type = 'progress';
        log.message = `合成进度: ${event.data.current}/${event.data.total}`;
        break;
      case 'tts:synth:merge':
        log.message = '正在合并音频...';
        break;
      case 'tts:synth:complete':
        log.type = 'success';
        log.message = '合成完成！';
        setIsStreaming(false);
        refreshSession();
        break;
      case 'tts:error':
        log.type = 'error';
        log.message = event.data.error || '发生错误';
        setIsStreaming(false);
        break;
      default:
        return;
    }

    if (log.message) {
      setStreamingLogs(prev => [...prev, log]);
    }
  }, [refreshSession]);

  // SSE 连接
  const { isConnected } = useTTSSSE(
    session?.session_id || null,
    handleSSEEvent,
    !!session?.session_id
  );

  // 计算当前阶段
  const getCurrentStage = (): Stage => {
    if (!session) return 1;
    switch (session.status) {
      case 'created':
      case 'analyzing':
      case 'dialogue_ready':
        return 1;
      case 'matching':
      case 'voice_ready':
        return 2;
      case 'synthesizing':
      case 'completed':
        return 3;
      default:
        return 1;
    }
  };

  const currentStage = getCurrentStage();

  // 创建新会话
  const handleCreateSession = async () => {
    try {
      const newSessionId = await createSession();
      navigate(`/tts-agent/${newSessionId}`);
      sessionList.refresh();
    } catch (err) {
      console.error('创建会话失败:', err);
    }
  };

  // 选择会话
  const handleSelectSession = (sessionId: string) => {
    navigate(`/tts-agent/${sessionId}`);
  };

  // 删除会话
  const handleDeleteSession = async (sessionId: string) => {
    try {
      // 调用 API 删除指定会话
      await ttsApi.deleteSession(sessionId);
      
      // 如果删除的是当前会话，清空状态并导航到空页面
      if (session?.session_id === sessionId) {
        navigate('/tts-agent');
      }
      
      // 刷新会话列表
      sessionList.refresh();
    } catch (err) {
      console.error('删除会话失败:', err);
    }
  };

  // 开始分析
  const handleAnalyze = async (input: string) => {
    setStreamingLogs([]);
    await analyze(input);
  };

  // 进入下一阶段
  const handleNextStage = async () => {
    if (currentStage === 1) {
      await confirmDialogue();
      await matchVoices();
    } else if (currentStage === 2) {
      await confirmVoices();
      await synthesize();
    }
  };

  // 返回首页
  const handleBack = () => {
    navigate('/');
  };

  return (
    <div className="h-screen flex flex-col bg-[#0a0a0c] overflow-hidden">
      {/* 顶部导航栏 */}
      <div className="flex-shrink-0 h-12 border-b border-white/5 flex items-center px-4 gap-4">
        <button
          onClick={handleBack}
          className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors"
        >
          <ArrowLeft size={18} />
        </button>
        <div className="flex items-center gap-2">
          <Mic size={20} className="text-pink-400" />
          <h1 className="text-lg font-semibold text-white">TTS Agent - 语音合成工作台</h1>
        </div>
        {isConnected && (
          <div className="ml-auto flex items-center gap-2 text-xs text-emerald-400">
            <div className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            已连接
          </div>
        )}
      </div>

      {/* 主内容区 - 三栏布局 */}
      <div className="flex-1 flex overflow-hidden">
        {/* 左栏：会话列表 */}
        <div className="w-64 border-r border-white/5 flex flex-col">
          <div className="p-4 border-b border-white/5">
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={handleCreateSession}
              className="w-full flex items-center justify-center gap-2 px-4 py-3 
                       bg-gradient-to-r from-pink-500 to-rose-500 
                       text-white text-sm font-medium rounded-xl
                       hover:from-pink-400 hover:to-rose-400 transition-all
                       shadow-lg shadow-pink-500/20"
            >
              <Plus size={18} />
              新建会话
            </motion.button>
          </div>
          <SessionList
            sessions={sessionList.sessions}
            currentSessionId={session?.session_id}
            isLoading={sessionList.isLoading}
            onSelect={handleSelectSession}
            onDelete={handleDeleteSession}
            onRefresh={sessionList.refresh}
          />
        </div>

        {/* 中栏：主内容区 */}
        <div className="flex-1 flex flex-col overflow-hidden">
          {session ? (
            <>
              {/* 阶段进度指示器 */}
              <div className="flex-shrink-0 p-4 border-b border-white/5">
                <StageIndicator currentStage={currentStage} status={session.status} />
              </div>

              {/* 内容区域 */}
              <div className="flex-1 overflow-hidden flex flex-col p-4">
                <AnimatePresence mode="wait">
                  {/* 阶段一：对话分析 */}
                  {currentStage === 1 && (
                    <motion.div
                      key="stage1"
                      initial={{ opacity: 0, y: 20 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -20 }}
                      className="flex flex-col flex-1 min-h-0"
                    >
                      {/* 主内容 */}
                      <div className="flex-1 overflow-auto min-h-0">
                        {isAnalyzing && session.dialogue_list.length > 0 ? (
                          <DialogueList
                            dialogues={session.dialogue_list}
                            onUpdate={updateDialogue}
                            readonly
                            isStreaming
                          />
                        ) : !session.dialogue_list.length || isAnalyzing ? (
                          <InputPanel
                            onSubmit={handleAnalyze}
                            onCancel={cancelAnalyze}
                            isLoading={isLoading}
                            isAnalyzing={isAnalyzing}
                            streamingContent={streamingContent}
                          />
                        ) : isStreaming ? (
                          <StreamingLogPanel logs={streamingLogs} />
                        ) : (
                          <DialogueList
                            dialogues={session.dialogue_list}
                            onUpdate={updateDialogue}
                          />
                        )}
                      </div>
                      
                      {/* 底部操作栏 - 阶段一进入音色匹配 */}
                      {session.dialogue_list.length > 0 && !isAnalyzing && !isStreaming && (
                        <div className="flex-shrink-0 py-6 border-t border-white/5 mt-6">
                          <div className="flex justify-center">
                            <motion.button
                              whileHover={{ scale: 1.02 }}
                              whileTap={{ scale: 0.98 }}
                              onClick={handleNextStage}
                              disabled={isLoading}
                              className="px-12 py-4 bg-gradient-to-r from-pink-500 to-rose-500 
                                       text-white font-medium text-base rounded-xl
                                       hover:from-pink-400 hover:to-rose-400 transition-all
                                       shadow-lg shadow-pink-500/25
                                       disabled:opacity-50 disabled:cursor-not-allowed
                                       flex items-center justify-center gap-3"
                            >
                              {isLoading ? (
                                <>
                                  <Loader2 size={20} className="animate-spin" />
                                  处理中...
                                </>
                              ) : (
                                <>
                                  确认进入音色匹配
                                  <ArrowRight size={20} />
                                </>
                              )}
                            </motion.button>
                          </div>
                        </div>
                      )}
                    </motion.div>
                  )}

                  {/* 阶段二：音色匹配 */}
                  {currentStage === 2 && (
                    <motion.div
                      key="stage2"
                      initial={{ opacity: 0, y: 20 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -20 }}
                      className="flex flex-col h-full"
                    >
                      {/* 主内容区域 */}
                      <div className="flex-1 overflow-auto">
                        <VoiceMappingList
                          mappings={session.voice_mapping}
                          onChangeVoice={changeVoice}
                          isStreaming={isStreaming}
                          streamingLogs={streamingLogs}
                        />
                      </div>
                      
                      {/* 底部操作栏 - 居中放置 */}
                      {session.voice_mapping.length > 0 && !isStreaming && (
                        <div className="flex-shrink-0 py-6 border-t border-white/5 mt-6">
                          <div className="flex justify-center">
                            <motion.button
                              whileHover={{ scale: 1.02 }}
                              whileTap={{ scale: 0.98 }}
                              onClick={handleNextStage}
                              disabled={isLoading}
                              className="px-12 py-4 bg-gradient-to-r from-emerald-500 to-teal-500 
                                       text-white font-medium text-base rounded-xl
                                       hover:from-emerald-400 hover:to-teal-400 transition-all
                                       shadow-lg shadow-emerald-500/25
                                       disabled:opacity-50 disabled:cursor-not-allowed
                                       flex items-center justify-center gap-3"
                            >
                              {isLoading ? (
                                <>
                                  <Loader2 size={20} className="animate-spin" />
                                  处理中...
                                </>
                              ) : (
                                <>
                                  确认进入合成阶段
                                  <ArrowRight size={20} />
                                </>
                              )}
                            </motion.button>
                          </div>
                        </div>
                      )}
                    </motion.div>
                  )}

                  {/* 阶段三：合成 */}
                  {currentStage === 3 && (
                    <motion.div
                      key="stage3"
                      initial={{ opacity: 0, y: 20 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -20 }}
                      className="flex flex-col flex-1 min-h-0 overflow-auto"
                    >
                      {session.status === 'synthesizing' || isStreaming ? (
                        <SynthesisProgress
                          logs={streamingLogs}
                          total={session.dialogue_list.length}
                        />
                      ) : (
                        <ResultPanel
                          audioFiles={session.audio_files}
                          mergedAudio={session.merged_audio}
                          dialogues={session.dialogue_list}
                        />
                      )}
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
            </>
          ) : (
            <div className="flex-1 flex items-center justify-center p-4">
              <div className="text-center max-w-sm">
                <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-pink-500/10 to-rose-500/10 
                              flex items-center justify-center mx-auto mb-4 border border-white/5">
                  <Mic size={28} className="text-pink-400/50" />
                </div>
                <h3 className="text-base font-medium text-gray-300 mb-1.5">开始语音合成</h3>
                <p className="text-sm text-gray-500 mb-5">
                  选择一个会话或创建新会话开始语音合成
                </p>
                <motion.button
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  onClick={handleCreateSession}
                  className="px-5 py-2.5 bg-gradient-to-r from-pink-500 to-rose-500 
                           text-white text-sm font-medium rounded-xl
                           shadow-lg shadow-pink-500/20"
                >
                  创建新会话
                </motion.button>
              </div>
            </div>
          )}
        </div>

        {/* 右栏：Agent 交互面板 - 仅在有实际内容时显示 */}
        {session && currentStage === 1 && session.dialogue_list.length > 0 && (
          <div className="w-80 border-l border-white/5 flex flex-col flex-shrink-0">
            <AgentPanel
              onRefine={refineDialogue}
              isLoading={isLoading}
            />
          </div>
        )}
        {session && currentStage === 2 && session.voice_mapping.length > 0 && (
          <div className="w-80 border-l border-white/5 flex flex-col flex-shrink-0">
            <VoiceAgentPanel
              onRematch={rematchVoice}
              isLoading={isLoading}
            />
          </div>
        )}
      </div>

      {/* 底部状态栏 */}
      <StatusBar />

      {/* 错误提示 */}
      <AnimatePresence>
        {error && (
          <motion.div
            initial={{ opacity: 0, y: 50 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 50 }}
            className="fixed bottom-20 left-1/2 -translate-x-1/2 px-6 py-3 
                     bg-red-500/90 backdrop-blur-sm text-white text-sm rounded-xl
                     shadow-lg"
          >
            {error}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// 流式日志面板
function StreamingLogPanel({ logs }: { logs: StreamingLog[] }) {
  return (
    <div className="bg-white/[0.02] rounded-xl border border-white/5 p-6">
      <div className="flex items-center gap-3 mb-4">
        <Loader2 size={18} className="text-pink-400 animate-spin" />
        <h3 className="text-sm font-medium text-gray-300">处理中...</h3>
      </div>
      <div className="space-y-2 max-h-80 overflow-auto">
        {logs.map((log) => (
          <div
            key={log.id}
            className={`text-sm flex items-start gap-2 ${
              log.type === 'success'
                ? 'text-emerald-400'
                : log.type === 'error'
                ? 'text-red-400'
                : log.type === 'progress'
                ? 'text-blue-400'
                : 'text-gray-400'
            }`}
          >
            <span className="flex-shrink-0">
              {log.type === 'success' ? '✓' : log.type === 'error' ? '✗' : log.type === 'progress' ? '●' : '→'}
            </span>
            <span>{log.message}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export type { Stage, StreamingLog };
