/**
 * ProjectWorkbench - 统一工作台页面
 * 
 * 将 ExecutionDetail（agent流式输出）与 EntityManager（主体管理）融合
 * 
 * 功能：
 * - 4个Tab统一管理：美术风格、角色列表、场景列表、分镜头列表
 * - Agent运行时自动切换到对应Tab
 * - 底部始终保留可折叠的日志面板
 */
import React, { useState, useEffect, useCallback, useRef } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ArrowLeft,
  Loader2,
  RefreshCw,
  Palette,
  Users,
  MapPin,
  Film,
  Check,
  AlertCircle,
  Sparkles,
  Settings2,
  Bot,
  Send,
  X,
  Minimize2,
  Maximize2,
} from 'lucide-react';
import { api } from '@/services/api';
import type {
  ExecutionRecordDetail,
  NovelAnalysisResult,
  CharacterWithImages,
  SceneWithImages,
  StoryboardSceneDetail,
} from '@/types/novelAnalyzer';

// 子组件
import LogPanel from './components/LogPanel';
import StyleTab from './components/tabs/StyleTab';
import CharactersTab from './components/tabs/CharactersTab';
import ScenesTab from './components/tabs/ScenesTab';
import StoryboardTab from './components/tabs/StoryboardTab';

// ========== 类型定义 ==========

// Tab 类型
type TabType = 'style' | 'characters' | 'scenes' | 'storyboard';

// Tab 状态
type TabStatus = 'pending' | 'running' | 'completed' | 'error';

// Tab 配置
interface TabConfig {
  id: TabType;
  label: string;
  icon: React.ReactNode;
  phase: string; // 对应的 agent phase
}

// 日志项
interface LogItem {
  id: string;
  message: string;
  level: string;
  timestamp: Date;
}

// 样式数据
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

// ========== Tab 配置 ==========
const TAB_CONFIG: TabConfig[] = [
  { id: 'style', label: '美术风格', icon: <Palette size={16} />, phase: 'phase1' },
  { id: 'characters', label: '角色列表', icon: <Users size={16} />, phase: 'phase2' },
  { id: 'scenes', label: '场景列表', icon: <MapPin size={16} />, phase: 'phase2' },
  { id: 'storyboard', label: '分镜头列表', icon: <Film size={16} />, phase: 'phase4' },
];

// ========== 工具函数 ==========
const formatTime = (timeStr: string) => {
  try {
    const date = new Date(timeStr);
    return date.toLocaleString('zh-CN', {
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return timeStr;
  }
};

const getFileName = (path?: string) => {
  if (!path) return '未知来源';
  const parts = path.split(/[/\\]/);
  return parts[parts.length - 1] || path;
};

// ========== 主组件 ==========
export default function ProjectWorkbenchPage() {
  const navigate = useNavigate();
  const { projectId } = useParams<{ projectId: string }>();
  const [searchParams] = useSearchParams();
  const taskIdFromUrl = searchParams.get('taskId');

  // ========== 基础状态 ==========
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string>('');
  const [storyTitle, setStoryTitle] = useState<string>('');

  // ========== Agent 执行状态 ==========
  const [isLiveMode, setIsLiveMode] = useState(false);
  const [activeTaskId, setActiveTaskId] = useState<string | null>(taskIdFromUrl);
  const [currentPhase, setCurrentPhase] = useState<string>('');
  const [progress, setProgress] = useState(0);
  const [isCompleted, setIsCompleted] = useState(false);

  // ========== Tab 状态 ==========
  const [activeTab, setActiveTab] = useState<TabType>('style');
  const [tabStatus, setTabStatus] = useState<Record<TabType, TabStatus>>({
    style: 'pending',
    characters: 'pending',
    scenes: 'pending',
    storyboard: 'pending',
  });

  // ========== 数据状态 ==========
  const [styleData, setStyleData] = useState<StyleData | null>(null);
  const [characters, setCharacters] = useState<CharacterWithImages[]>([]);
  const [scenes, setScenes] = useState<SceneWithImages[]>([]);
  const [storyboardScenes, setStoryboardScenes] = useState<StoryboardSceneDetail[]>([]);
  const [analysisId, setAnalysisId] = useState<string | null>(projectId || null);

  // ========== 日志状态 ==========
  const [logs, setLogs] = useState<LogItem[]>([]);
  const [isLogPanelExpanded, setIsLogPanelExpanded] = useState(true);
  const logIdCounter = useRef(0);

  // ========== 项目助手状态 ==========
  // 助手面板始终显示，只记录折叠状态
  const [isChatCollapsed, setIsChatCollapsed] = useState(false);
  const [isChatMaximized, setIsChatMaximized] = useState(false);

  // ========== Refs ==========
  const eventSourceRef = useRef<EventSource | null>(null);
  const lastLoadedIdRef = useRef<string | null>(null);

  // ========== 添加日志 ==========
  const addLog = useCallback((message: string, level: string = 'info') => {
    const newLog: LogItem = {
      id: `log-${logIdCounter.current++}`,
      message,
      level,
      timestamp: new Date(),
    };
    setLogs((prev) => [...prev, newLog]);
  }, []);

  // ========== 清空日志 ==========
  const clearLogs = useCallback(() => {
    setLogs([]);
    logIdCounter.current = 0;
  }, []);

  // ========== 更新 Tab 状态 ==========
  const updateTabStatus = useCallback((tab: TabType, status: TabStatus) => {
    setTabStatus((prev) => ({ ...prev, [tab]: status }));
  }, []);

  // ========== 加载实体数据 ==========
  const loadEntities = useCallback(async (id: string) => {
    try {
      const [entitiesResponse, storyboardResponse] = await Promise.all([
        api.getEntitiesList(id),
        api.getStoryboardList(id).catch(() => ({ success: false, data: { scenes: [] } })),
      ]);

      if (entitiesResponse.success && entitiesResponse.data) {
        setCharacters(entitiesResponse.data.characters || []);
        setScenes(entitiesResponse.data.scenes || []);
        
        // 更新 Tab 状态
        if (entitiesResponse.data.characters?.length > 0) {
          updateTabStatus('characters', 'completed');
        }
        if (entitiesResponse.data.scenes?.length > 0) {
          updateTabStatus('scenes', 'completed');
        }
      }

      if (storyboardResponse.success && storyboardResponse.data) {
        setStoryboardScenes(storyboardResponse.data.scenes || []);
        if (storyboardResponse.data.scenes?.length > 0) {
          updateTabStatus('storyboard', 'completed');
        }
      }
    } catch (err) {
      console.error('加载数据失败:', err);
    }
  }, [updateTabStatus]);

  // ========== 从检查点构建数据 ==========
  const buildDataFromCheckpoint = useCallback((checkpointData: ExecutionRecordDetail) => {
    const phaseResults = checkpointData.phase_results as Record<string, any> || {};

    // Phase 1: 风格和梗概
    const phase1 = phaseResults.phase1 || {};
    const highlightData = phase1.phase1_highlight || {};
    const styleDataFromCheckpoint = phase1.phase1_style || {};

    const synopsis = highlightData.analysis?.synopsis || highlightData.synopsis;
    const styleResult = styleDataFromCheckpoint.result || styleDataFromCheckpoint.style_prompt || {};

    if (synopsis || styleResult.base_style) {
      setStyleData({
        synopsis,
        style: styleResult,
      });
      updateTabStatus('style', 'completed');
      
      if (synopsis?.title) {
        setStoryTitle(synopsis.title);
      }
    }

    // Phase 2: 实体
    const phase2 = phaseResults.phase2 || {};
    const entityData = phase2.phase2_entity || {};
    const chars = entityData.characters || entityData.characters_json?.data || [];
    const scns = entityData.scenes || entityData.scenes_json?.data || [];

    if (chars.length > 0) {
      updateTabStatus('characters', 'completed');
    }
    if (scns.length > 0) {
      updateTabStatus('scenes', 'completed');
    }

    // Phase 4: 分镜
    const phase4 = phaseResults.phase4 || {};
    const storyboardData = phase4.phase4_storyboard || {};
    if (storyboardData.success && storyboardData.storyboard) {
      updateTabStatus('storyboard', 'completed');
    }
  }, [updateTabStatus]);

  // ========== 订阅任务进度 ==========
  const subscribeToTask = useCallback((taskId: string) => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
    }

    console.log('[SSE] Subscribing to task:', taskId);
    setIsLiveMode(true);
    setActiveTaskId(taskId);
    updateTabStatus('style', 'running');

    const eventSource = api.subscribeNovelAnalysisProgress(taskId, {
      onProgress: (data) => {
        setProgress(data.progress);
        setCurrentPhase(data.current_step);

        const step = data.current_step.toLowerCase();

        // Phase 1 开始
        if (step.includes('phase1') || step.includes('风格') || step.includes('梗概')) {
          setActiveTab('style');
          updateTabStatus('style', 'running');
        }

        // Phase 2 开始
        if (step.includes('phase2') || step.includes('实体') || step.includes('角色')) {
          updateTabStatus('style', 'completed');
          setActiveTab('characters');
          updateTabStatus('characters', 'running');
        }

        // 场景提取
        if (step.includes('场景')) {
          updateTabStatus('characters', 'completed');
          setActiveTab('scenes');
          updateTabStatus('scenes', 'running');
        }

        // Phase 4 开始
        if (step.includes('phase4') || step.includes('分镜')) {
          updateTabStatus('scenes', 'completed');
          setActiveTab('storyboard');
          updateTabStatus('storyboard', 'running');
        }
      },

      onLog: (message, level) => {
        addLog(message, level || 'info');

        // 解析日志中的标题
        if (message.includes('📤 推送 synopsis:')) {
          const match = message.match(/推送 synopsis: (.+)/);
          if (match) {
            setStoryTitle(match[1]);
          }
        }
      },

      onPhaseStart: (phase, message) => {
        console.log('[PHASE_START]', phase, message);
        addLog(`开始阶段: ${phase} - ${message}`, 'info');

        if (phase === 'phase1') {
          setActiveTab('style');
          updateTabStatus('style', 'running');
        }

        if (phase === 'phase2') {
          updateTabStatus('style', 'completed');
          setActiveTab('characters');
          updateTabStatus('characters', 'running');
        }

        if (phase === 'phase4') {
          updateTabStatus('scenes', 'completed');
          setActiveTab('storyboard');
          updateTabStatus('storyboard', 'running');
        }
      },

      onPhaseResult: (phase, result) => {
        console.log('[PHASE_RESULT]', phase, result);

        // 处理梗概结果
        if (phase === 'synopsis') {
          if (result.title) {
            setStoryTitle(result.title);
          }
          setStyleData((prev) => ({
            ...prev,
            synopsis: result,
          }));
        }

        // 处理风格结果
        if (phase === 'style') {
          setStyleData((prev) => ({
            ...prev,
            style: result,
          }));
          updateTabStatus('style', 'completed');
        }

        // 处理实体结果
        if (phase === 'entities') {
          // 数据将通过 loadEntities 加载
          updateTabStatus('characters', 'completed');
          updateTabStatus('scenes', 'completed');
          setActiveTab('scenes');
        }

        // 处理分镜结果
        if (phase === 'storyboard') {
          updateTabStatus('storyboard', 'completed');
        }
      },

      onComplete: (result: NovelAnalysisResult) => {
        console.log('[COMPLETE]', result);

        setIsLiveMode(false);
        setIsCompleted(true);

        // 更新所有 Tab 状态
        updateTabStatus('style', 'completed');
        updateTabStatus('characters', 'completed');
        updateTabStatus('scenes', 'completed');
        updateTabStatus('storyboard', 'completed');

        if (result.synopsis?.title) {
          setStoryTitle(result.synopsis.title);
        }

        // 设置 analysisId 并加载数据
        const id = result.task_id || projectId;
        if (id) {
          setAnalysisId(id);
          loadEntities(id);
          // 更新 URL
          navigate(`/project/${id}`, { replace: true });
          lastLoadedIdRef.current = id;
        }

        addLog('✅ 分析完成', 'success');
      },

      onError: (err) => {
        console.error('[ERROR]', err);
        setError(err);
        setIsLiveMode(false);
        addLog(`❌ 错误: ${err}`, 'error');
      },
    });

    eventSourceRef.current = eventSource;
  }, [addLog, loadEntities, navigate, projectId, updateTabStatus]);

  // ========== 初始化 ==========
  useEffect(() => {
    const initialize = async () => {
      // 避免重复加载
      if (projectId && lastLoadedIdRef.current === projectId) {
        return;
      }

      setIsLoading(true);
      setError('');

      try {
        // 如果有 taskId 参数，直接进入 live mode
        if (taskIdFromUrl) {
          console.log('[INIT] Live mode with taskId:', taskIdFromUrl);
          setIsLoading(false);
          subscribeToTask(taskIdFromUrl);
          return;
        }

        // 如果有 projectId，加载检查点详情
        if (projectId) {
          console.log('[INIT] Loading checkpoint:', projectId);
          const response = await api.getCheckpointDetail(projectId);

          if (response.success && response.data) {
            const checkpointData = response.data;
            setAnalysisId(projectId);

            // 构建数据
            buildDataFromCheckpoint(checkpointData);

            // 检查是否正在运行
            const isRunning =
              checkpointData.current_phase &&
              checkpointData.current_phase !== 'completed' &&
              checkpointData.current_phase !== 'failed';

            if (isRunning) {
              // 尝试获取运行中的任务
              try {
                const runningTask = await api.getRunningTask('novel_analysis');
                if (runningTask.success && runningTask.task_id) {
                  setIsLoading(false);
                  subscribeToTask(runningTask.task_id);
                  return;
                }
              } catch (e) {
                console.log('[INIT] No running task found');
              }
            }

            // 任务已完成，加载实体数据
            setIsCompleted(checkpointData.is_completed);
            await loadEntities(projectId);
            lastLoadedIdRef.current = projectId;
          } else {
            setError(response.message || '加载失败');
          }
        }
      } catch (err) {
        console.error('[INIT] Error:', err);
        setError((err as Error).message || '加载失败');
      } finally {
        setIsLoading(false);
      }
    };

    initialize();

    return () => {
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
      }
    };
  }, [projectId, taskIdFromUrl, buildDataFromCheckpoint, subscribeToTask, loadEntities]);

  // ========== 刷新数据 ==========
  const handleRefresh = useCallback(async () => {
    if (analysisId) {
      await loadEntities(analysisId);
    }
  }, [analysisId, loadEntities]);

  // ========== 获取显示标题 ==========
  const getDisplayTitle = () => {
    if (storyTitle) return storyTitle;
    return '新项目';
  };

  // ========== 获取 Tab 状态样式 ==========
  const getTabStatusStyle = (status: TabStatus) => {
    switch (status) {
      case 'running':
        return 'text-amber-400 bg-amber-500/10 border-amber-500/30';
      case 'completed':
        return 'text-emerald-400';
      case 'error':
        return 'text-red-400';
      default:
        return 'text-gray-500';
    }
  };

  // ========== 渲染 Tab 状态图标 ==========
  const renderTabStatusIcon = (status: TabStatus) => {
    switch (status) {
      case 'running':
        return <Loader2 size={12} className="animate-spin" />;
      case 'completed':
        return <Check size={12} />;
      case 'error':
        return <AlertCircle size={12} />;
      default:
        return null;
    }
  };

  // ========== Loading 状态 ==========
  if (isLoading) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-[#0a0a0f] via-[#0d0d14] to-[#0a0a0f] flex items-center justify-center">
        <div className="flex flex-col items-center gap-6">
          <div className="relative">
            <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-violet-500/20 to-fuchsia-500/20 flex items-center justify-center">
              <Loader2 className="w-6 h-6 text-violet-400 animate-spin" />
            </div>
            <div className="absolute -inset-2 rounded-3xl bg-gradient-to-r from-violet-500/10 to-fuchsia-500/10 blur-xl animate-pulse" />
          </div>
          <span className="text-white/40 text-sm font-medium tracking-wide">正在加载...</span>
        </div>
      </div>
    );
  }

  // ========== Error 状态 ==========
  if (error && !isLiveMode) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-[#0a0a0f] via-[#0d0d14] to-[#0a0a0f] flex items-center justify-center">
        <div className="text-center max-w-md px-6">
          <div className="w-16 h-16 mx-auto mb-6 rounded-2xl bg-gradient-to-br from-red-500/10 to-orange-500/10 flex items-center justify-center border border-red-500/20">
            <AlertCircle size={24} className="text-red-400" />
          </div>
          <h2 className="text-xl font-semibold text-white mb-3">加载失败</h2>
          <p className="text-white/50 text-sm mb-8 leading-relaxed">{error}</p>
          <button
            onClick={() => navigate('/')}
            className="px-6 py-2.5 bg-white/5 hover:bg-white/10 text-white/80 text-sm font-medium rounded-xl transition-all duration-200 border border-white/10 hover:border-white/20 cursor-pointer"
          >
            返回首页
          </button>
        </div>
      </div>
    );
  }

  // ========== 主渲染 ==========
  return (
    <div className="h-screen flex bg-gradient-to-br from-[#0a0a0f] via-[#0d0d14] to-[#0a0a0f] overflow-hidden">
      {/* 背景装饰 */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden">
        <div className="absolute top-0 left-1/4 w-96 h-96 bg-violet-500/[0.03] rounded-full blur-3xl" />
        <div className="absolute bottom-0 right-1/4 w-96 h-96 bg-fuchsia-500/[0.03] rounded-full blur-3xl" />
      </div>

      {/* 左侧主内容区 */}
      <div className={`flex-1 flex flex-col min-w-0 transition-all duration-300 ${
        isChatCollapsed ? 'mr-0' : 'mr-[420px]'
      }`}>
      {/* 顶部导航栏 */}
      <header className="flex-shrink-0 relative z-10 window-drag-region">
        <div className="absolute inset-0 bg-gradient-to-b from-black/40 to-transparent backdrop-blur-xl" />
        <div className="relative border-b border-white/[0.06]">
          <div className="px-6 py-4">
            <div className="flex items-center gap-4">
              {/* 返回按钮 */}
              <motion.button
                onClick={() => navigate('/')}
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                className="p-2 rounded-xl bg-white/[0.03] hover:bg-white/[0.08] text-white/40 hover:text-white/80 transition-all duration-200 window-no-drag border border-transparent hover:border-white/10 cursor-pointer"
              >
                <ArrowLeft size={18} />
              </motion.button>

              {/* 标题区域 */}
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-3">
                  <h1 className="text-lg font-semibold text-white">
                    {isLiveMode ? '正在分析...' : getDisplayTitle()}
                  </h1>
                  {isLiveMode && (
                    <motion.div
                      initial={{ opacity: 0, scale: 0.8 }}
                      animate={{ opacity: 1, scale: 1 }}
                      className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-gradient-to-r from-violet-500/20 to-fuchsia-500/20 border border-violet-500/30"
                    >
                      <div className="w-1.5 h-1.5 rounded-full bg-violet-400 animate-pulse" />
                      <span className="text-[11px] font-medium text-violet-300">{progress}%</span>
                    </motion.div>
                  )}
                </div>
                <p className="text-white/40 text-xs mt-1 flex items-center gap-2">
                  {isLiveMode ? (
                    <>
                      <Sparkles size={12} className="text-violet-400" />
                      <span>{currentPhase || '初始化中...'}</span>
                    </>
                  ) : (
                    '点击Tab查看详情'
                  )}
                </p>
              </div>

              {/* 右侧操作 */}
              <div className="flex items-center gap-2 window-no-drag flex-shrink-0">
                <motion.button
                  whileHover={{ scale: 1.05, rotate: 180 }}
                  whileTap={{ scale: 0.95 }}
                  transition={{ rotate: { duration: 0.3 } }}
                  onClick={handleRefresh}
                  disabled={isLiveMode}
                  className="p-2 rounded-xl bg-white/[0.03] hover:bg-white/[0.08] text-white/40 hover:text-white/80 transition-all border border-white/[0.06] disabled:opacity-40 cursor-pointer"
                  title="刷新数据"
                >
                  <RefreshCw size={16} />
                </motion.button>
                <motion.button
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  className="p-2 rounded-xl bg-white/[0.03] hover:bg-white/[0.08] text-white/40 hover:text-white/80 transition-all border border-white/[0.06] cursor-pointer"
                  title="设置"
                >
                  <Settings2 size={16} />
                </motion.button>
              </div>
            </div>
          </div>
        </div>
      </header>

      {/* Tab 栏 */}
      <div className="flex-shrink-0 relative z-10 border-b border-white/[0.06] bg-black/20 backdrop-blur-sm">
        <div className="px-6">
          <div className="flex gap-1">
            {TAB_CONFIG.map((tab) => {
              const status = tabStatus[tab.id];
              const isActive = activeTab === tab.id;

              return (
                <motion.button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  whileHover={{ y: -1 }}
                  whileTap={{ y: 0 }}
                  className={`
                    relative flex items-center gap-2 px-4 py-3 text-sm font-medium transition-all cursor-pointer
                    ${isActive ? 'text-white' : 'text-white/50 hover:text-white/70'}
                    ${status === 'running' ? 'bg-amber-500/5' : ''}
                  `}
                >
                  {/* Tab 图标 */}
                  <span className={getTabStatusStyle(status)}>{tab.icon}</span>

                  {/* Tab 标签 */}
                  <span>{tab.label}</span>

                  {/* 状态图标 */}
                  <span className={`ml-1 ${getTabStatusStyle(status)}`}>
                    {renderTabStatusIcon(status)}
                  </span>

                  {/* 激活指示器 */}
                  {isActive && (
                    <motion.div
                      layoutId="activeTab"
                      className="absolute bottom-0 left-0 right-0 h-0.5 bg-gradient-to-r from-violet-500 to-fuchsia-500"
                      transition={{ type: 'spring', stiffness: 500, damping: 30 }}
                    />
                  )}

                  {/* 运行中动画指示器 */}
                  {status === 'running' && (
                    <motion.div
                      className="absolute bottom-0 left-0 right-0 h-0.5 bg-gradient-to-r from-amber-400 to-orange-400"
                      animate={{ opacity: [0.5, 1, 0.5] }}
                      transition={{ duration: 1.5, repeat: Infinity }}
                    />
                  )}
                </motion.button>
              );
            })}
          </div>
        </div>
      </div>

      {/* 主内容区 */}
      <main className="flex-1 overflow-hidden relative z-0">
        <AnimatePresence mode="wait">
          {activeTab === 'style' && (
            <motion.div
              key="style"
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              transition={{ duration: 0.2 }}
              className="h-full"
            >
              <StyleTab
                styleData={styleData}
                isLoading={tabStatus.style === 'running'}
              />
            </motion.div>
          )}

          {activeTab === 'characters' && (
            <motion.div
              key="characters"
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              transition={{ duration: 0.2 }}
              className="h-full"
            >
              <CharactersTab
                analysisId={analysisId}
                characters={characters}
                setCharacters={setCharacters}
                isLoading={tabStatus.characters === 'running'}
                onRefresh={handleRefresh}
              />
            </motion.div>
          )}

          {activeTab === 'scenes' && (
            <motion.div
              key="scenes"
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              transition={{ duration: 0.2 }}
              className="h-full"
            >
              <ScenesTab
                analysisId={analysisId}
                scenes={scenes}
                setScenes={setScenes}
                isLoading={tabStatus.scenes === 'running'}
                onRefresh={handleRefresh}
              />
            </motion.div>
          )}

          {activeTab === 'storyboard' && (
            <motion.div
              key="storyboard"
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              transition={{ duration: 0.2 }}
              className="h-full"
            >
              <StoryboardTab
                analysisId={analysisId}
                scenes={storyboardScenes}
                setScenes={setStoryboardScenes}
                isLoading={tabStatus.storyboard === 'running'}
                onRefresh={handleRefresh}
              />
            </motion.div>
          )}
        </AnimatePresence>
      </main>

      {/* 底部日志面板 - 只在 Agent 运行时显示 */}
      <AnimatePresence>
        {isLiveMode && (
          <LogPanel
            logs={logs}
            isExpanded={isLogPanelExpanded}
            setIsExpanded={setIsLogPanelExpanded}
            onClear={clearLogs}
            isLiveMode={isLiveMode}
          />
        )}
      </AnimatePresence>
      </div>

      {/* 右侧项目助手面板 - 固定常驻 */}
      <AnimatePresence>
        {!isChatCollapsed && analysisId && (
          <NovelProjectChatPanel
            analysisId={analysisId}
            projectTitle={storyTitle}
            isMaximized={isChatMaximized}
            onMaximize={() => setIsChatMaximized(!isChatMaximized)}
            onClose={() => setIsChatCollapsed(true)}
            onDataUpdated={handleRefresh}
          />
        )}
      </AnimatePresence>

      {/* 折叠时的迷你助手入口 */}
      <AnimatePresence>
        {isChatCollapsed && analysisId && (
          <motion.div
            initial={{ x: 100, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            exit={{ x: 100, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="fixed right-0 top-1/2 -translate-y-1/2 z-50"
          >
            <motion.button
              whileHover={{ x: -4 }}
              onClick={() => setIsChatCollapsed(false)}
              className="flex items-center gap-2 px-3 py-4 bg-gradient-to-l from-violet-600 to-violet-700 
                       text-white rounded-l-xl shadow-lg cursor-pointer border-l border-t border-b border-violet-500/30"
            >
              <Bot size={20} />
              <div className="flex flex-col items-start">
                <span className="text-xs font-medium">项目助手</span>
                <span className="text-[10px] text-violet-200/70">点击展开</span>
              </div>
            </motion.button>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// ========== 聊天消息类型 ==========
interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
}

// ========== Markdown 渲染组件 ==========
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
                <span className="text-violet-400/70 flex-shrink-0 w-5 text-right">
                  {listType === 'number' ? `${idx + 1}.` : '•'}
                </span>
                <span className="flex-1">{parseInlineFormatting(item)}</span>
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
          <div key={`h4-${idx}`} className="text-sm font-medium text-violet-300 mt-3 mb-1.5">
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
        <div key={`p-${idx}`} className="text-sm leading-relaxed">
          {parseInlineFormatting(trimmedLine)}
        </div>
      );
    });
    
    flushList();
    
    return elements;
  };
  
  return (
    <div className="chat-markdown space-y-0.5">
      {renderContent()}
      {isStreaming && (
        <span className="inline-block w-2 h-4 bg-violet-400 ml-1 animate-pulse align-middle" />
      )}
    </div>
  );
}

// ========== 项目助手聊天面板组件 ==========
function NovelProjectChatPanel({
  analysisId,
  projectTitle,
  isMaximized,
  onMaximize,
  onClose,
  onDataUpdated,
}: {
  analysisId: string;
  projectTitle?: string;
  isMaximized: boolean;
  onMaximize: () => void;
  onClose: () => void;
  onDataUpdated: () => void;
}) {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isCreatingSession, setIsCreatingSession] = useState(false);
  const [currentResponse, setCurrentResponse] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  // 滚动到底部
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, currentResponse]);

  // 创建会话
  const createSession = async () => {
    setIsCreatingSession(true);
    try {
      const response = await api.createNovelProjectSession(analysisId);
      if (response.success) {
        setSessionId(response.session_id);
        // 添加欢迎消息
        const title = response.project_title || projectTitle || '当前项目';
        setMessages([{
          id: 'welcome',
          role: 'assistant',
          content: `👋 你好！我是「${title}」的项目助手。\n\n我可以帮助你管理这个项目的所有数据，包括：\n- 🎨 风格管理（查询、创建、修改风格）\n- 🎭 角色管理（查看、创建、更新角色）\n- 🎬 场景管理（查看、创建场景）\n- 🎞️ 分镜管理（查看、创建、重排分镜）\n\n你可以问我：\n- "这个项目有多少角色？"\n- "列出所有场景"\n- "创建一个新角色"\n- "查看项目统计"\n\n有什么我可以帮你的吗？`,
          timestamp: new Date(),
        }]);
      }
    } catch (error) {
      console.error('创建会话失败:', error);
    } finally {
      setIsCreatingSession(false);
    }
  };

  // 初始化时创建会话
  useEffect(() => {
    createSession();
    
    // 清理函数
    return () => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
      }
      if (sessionId) {
        api.deleteNovelProjectSession(sessionId).catch(() => {});
      }
    };
  }, [analysisId]);

  // 发送消息
  const sendMessage = async () => {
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

    // 使用流式响应
    abortControllerRef.current = api.streamChatWithNovelProject(
      sessionId,
      userMessage.content,
      {
        onChunk: (content) => {
          setCurrentResponse(prev => prev + content);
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
              
              // 检查是否执行了操作，刷新数据
              if (prev.includes('✅') || prev.includes('成功')) {
                onDataUpdated();
              }
            }
            return '';
          });
          setIsLoading(false);
        },
        onError: (error) => {
          console.error('对话错误:', error);
          setMessages(prev => [...prev, {
            id: `error-${Date.now()}`,
            role: 'assistant',
            content: `❌ 发生错误: ${error}`,
            timestamp: new Date(),
          }]);
          setCurrentResponse('');
          setIsLoading(false);
        },
      }
    );
  };

  // 新会话
  const startNewSession = async () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    if (sessionId) {
      await api.newNovelProjectConversation(sessionId).catch(() => {});
    }
    setMessages([]);
    setCurrentResponse('');
    // 添加新欢迎消息
    const title = projectTitle || '当前项目';
    setMessages([{
      id: 'welcome-new',
      role: 'assistant',
      content: `🔄 已开启新对话！\n\n我是「${title}」的项目助手，有什么我可以帮你的吗？`,
      timestamp: new Date(),
    }]);
  };

  // 处理按键
  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  // 面板样式 - 固定右侧或全屏
  const panelStyle = isMaximized 
    ? 'fixed inset-4 z-50 rounded-2xl' 
    : 'fixed right-0 top-0 bottom-0 w-[420px] z-40';

  return (
    <motion.div
      initial={{ x: 100, opacity: 0 }}
      animate={{ x: 0, opacity: 1 }}
      exit={{ x: 100, opacity: 0 }}
      transition={{ type: 'spring', stiffness: 300, damping: 30 }}
      className={`${panelStyle} bg-[#12121a] border-l border-white/[0.08] 
                 shadow-2xl flex flex-col overflow-hidden`}
    >
      {/* 头部 */}
      <div className="h-16 flex items-center justify-between px-4 border-b border-white/[0.06] flex-shrink-0 bg-gradient-to-b from-white/[0.02] to-transparent">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-fuchsia-600 
                        flex items-center justify-center shadow-lg shadow-violet-500/20">
            <Bot size={20} className="text-white" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-white">项目助手</h3>
            <p className="text-xs text-gray-500 truncate max-w-[200px]">
              {projectTitle || '斗破苍穹：陨落的天才'}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-1">
          <motion.button
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
            onClick={startNewSession}
            className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors cursor-pointer"
            title="新会话"
          >
            <RefreshCw size={16} />
          </motion.button>
          <motion.button
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
            onClick={onMaximize}
            className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors cursor-pointer"
            title={isMaximized ? '缩小' : '放大'}
          >
            {isMaximized ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
          </motion.button>
          <motion.button
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
            onClick={onClose}
            className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-colors cursor-pointer"
            title="折叠"
          >
            <X size={16} />
          </motion.button>
        </div>
      </div>

      {/* 消息区域 */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4 custom-scrollbar bg-gradient-to-b from-transparent to-black/20">
        {isCreatingSession ? (
          <div className="flex items-center justify-center h-full">
            <div className="flex flex-col items-center gap-3">
              <Loader2 className="w-8 h-8 text-violet-400 animate-spin" />
              <span className="text-sm text-gray-400">初始化会话中...</span>
            </div>
          </div>
        ) : (
          <>
            {messages.map((msg) => (
              <motion.div
                key={msg.id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div className={`max-w-[85%] rounded-2xl px-4 py-3 ${
                  msg.role === 'user'
                    ? 'bg-violet-500 text-white'
                    : 'bg-white/5 text-gray-200 border border-white/5'
                }`}>
                  {msg.role === 'user' ? (
                    <div className="text-sm whitespace-pre-wrap break-words leading-relaxed">
                      {msg.content}
                    </div>
                  ) : (
                    <ChatMarkdownRenderer content={msg.content} />
                  )}
                </div>
              </motion.div>
            ))}
            
            {/* 流式响应显示 */}
            {currentResponse && (
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className="flex justify-start"
              >
                <div className="max-w-[85%] rounded-2xl px-4 py-3 bg-white/5 text-gray-200 border border-white/5">
                  <ChatMarkdownRenderer content={currentResponse} isStreaming={true} />
                </div>
              </motion.div>
            )}
            
            {/* 加载指示器 */}
            {isLoading && !currentResponse && (
              <div className="flex justify-start">
                <div className="bg-white/5 rounded-2xl px-4 py-3 border border-white/5">
                  <div className="flex items-center gap-2">
                    <Loader2 className="w-4 h-4 text-violet-400 animate-spin" />
                    <span className="text-sm text-gray-400">思考中...</span>
                  </div>
                </div>
              </div>
            )}
            
            <div ref={messagesEndRef} />
          </>
        )}
      </div>

      {/* 输入区域 */}
      <div className="p-4 border-t border-white/[0.06] flex-shrink-0 bg-gradient-to-t from-white/[0.02] to-transparent">
        <div className="flex items-end gap-2">
          <div className="flex-1 relative">
            <textarea
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="输入消息，按 Enter 发送..."
              rows={1}
              disabled={isLoading || !sessionId}
              className="w-full px-4 py-3 bg-white/[0.04] rounded-xl text-sm text-gray-200 
                       placeholder:text-gray-500 border border-white/[0.06] 
                       focus:border-violet-500/40 focus:outline-none focus:ring-2 focus:ring-violet-500/20
                       resize-none transition-all disabled:opacity-50"
              style={{ minHeight: '44px', maxHeight: '120px' }}
            />
          </div>
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={sendMessage}
            disabled={!inputValue.trim() || isLoading || !sessionId}
            className="p-3 bg-gradient-to-r from-violet-500 to-violet-600 hover:from-violet-600 hover:to-violet-700 
                     text-white rounded-xl shadow-lg shadow-violet-500/20
                     transition-all disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
          >
            <Send size={18} />
          </motion.button>
        </div>
        <p className="text-xs text-gray-600 mt-2 text-center">
          试试说 "查看项目统计" 或 "列出所有角色"
        </p>
      </div>
    </motion.div>
  );
}

