/**
 * 执行记录详情页面
 * 
 * 支持两种模式：
 * 1. Live Mode: 实时订阅任务进度 (/execution/live?taskId=xxx)
 * 2. View Mode: 查看历史记录 (/execution/:executionId)
 * 
 * 进入详情页时会检查任务状态，如果任务正在运行则自动进入 Live Mode
 */
import React, { useState, useEffect, useCallback, useRef } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { ArrowLeft, Play, Loader2, Clapperboard, MapPin, Clock, Cloud, Camera, MessageSquare, User, Eye, MonitorPlay, Terminal, ChevronDown, ChevronUp, Trash2, List, AlignLeft } from 'lucide-react';
import { api } from '@/services/api';
import type { 
  ExecutionRecordDetail, 
  NovelAnalysisResult 
} from '@/types/novelAnalyzer';

// ========== 流式内容项类型 ==========
interface StreamItem {
  id: string;
  type: 'section-title' | 'text' | 'list-item' | 'image' | 'progress' | 'storyboard-scene' | 'style-overview' | 'entity-grid';
  content: string;
  subContent?: string;
  imageUrl?: string;
  sceneData?: any;
  data?: any;
}

// ========== 日志项类型 ==========
interface LogItem {
  id: string;
  message: string;
  level: string;
  timestamp: Date;
}

// ========== 日志块类型（用于拼接展示）==========
interface LogBlock {
  id: string;
  messages: string[];
  level: string;
  startTime: Date;
  endTime: Date;
}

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

// ========== 主页面组件 ==========
export default function ExecutionDetailPage() {
  const navigate = useNavigate();
  const { executionId } = useParams<{ executionId: string }>();
  const [searchParams] = useSearchParams();
  const taskIdFromUrl = searchParams.get('taskId');
  
  // 状态
  const [detail, setDetail] = useState<ExecutionRecordDetail | null>(null);
  const [liveResult, setLiveResult] = useState<NovelAnalysisResult | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string>('');
  
  // 导入状态
  const [isImporting, setIsImporting] = useState(false);
  const [importError, setImportError] = useState<string>('');
  
  // 流式输出状态
  const [isLiveMode, setIsLiveMode] = useState(false);
  const [activeTaskId, setActiveTaskId] = useState<string | null>(taskIdFromUrl);
  const [streamItems, setStreamItems] = useState<StreamItem[]>([]);
  const [currentStep, setCurrentStep] = useState('');
  const [progress, setProgress] = useState(0);
  const [isCompleted, setIsCompleted] = useState(false);
  const [storyTitle, setStoryTitle] = useState<string>('');
  
  // 日志面板状态
  const [logs, setLogs] = useState<LogItem[]>([]);
  const [isLogPanelExpanded, setIsLogPanelExpanded] = useState(true);
  const [logDisplayMode, setLogDisplayMode] = useState<'concat' | 'list'>('concat');
  const logIdCounter = useRef(0);
  const logScrollRef = useRef<HTMLDivElement>(null);
  
  // 拼接后的日志文本
  const concatenatedLogText = logs.map(log => log.message).join('');
  
  const scrollRef = useRef<HTMLDivElement>(null);
  const eventSourceRef = useRef<EventSource | null>(null);
  
  // 已添加的内容追踪
  const addedItems = useRef<Set<string>>(new Set());

  // 添加流式内容项
  const addStreamItem = useCallback((item: StreamItem) => {
    if (addedItems.current.has(item.id)) return;
    addedItems.current.add(item.id);
    
    setStreamItems(prev => [...prev, item]);
    
    // 自动滚动
    setTimeout(() => {
      scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' });
    }, 50);
  }, []);

  // 更新进度指示器
  const updateProgressItem = useCallback((id: string, content: string) => {
    setStreamItems(prev => {
      const existingIndex = prev.findIndex(p => p.id === id);
      if (existingIndex >= 0) {
        const updated = [...prev];
        updated[existingIndex] = { ...updated[existingIndex], content };
        return updated;
      }
      return prev;
    });
  }, []);

  // 移除进度指示器
  const removeProgressItem = useCallback((id: string) => {
    setStreamItems(prev => prev.filter(p => p.id !== id));
    addedItems.current.delete(id);
  }, []);

  // 添加日志
  const addLog = useCallback((message: string, level: string = 'info') => {
    const newLog: LogItem = {
      id: `log-${logIdCounter.current++}`,
      message,
      level,
      timestamp: new Date()
    };
    setLogs(prev => [...prev, newLog]);
    
    // 自动滚动到底部
    setTimeout(() => {
      logScrollRef.current?.scrollTo({ top: logScrollRef.current.scrollHeight, behavior: 'smooth' });
    }, 50);
  }, []);

  // 清空日志
  const clearLogs = useCallback(() => {
    setLogs([]);
    logIdCounter.current = 0;
  }, []);

  // 导入分析结果并跳转到主体列表页面
  const handleImportAndNavigate = useCallback(async () => {
    // 获取 analysis_id：优先使用 taskIdFromUrl，其次使用 activeTaskId，最后使用 executionId
    const analysisId = taskIdFromUrl || activeTaskId || executionId;
    
    if (!analysisId) {
      setImportError('无法获取分析ID');
      return;
    }
    
    setIsImporting(true);
    setImportError('');
    
    try {
      const response = await api.importAnalysisResult({ analysis_id: analysisId });
      
      if (response.success) {
        // 导入成功，跳转到主体列表页面
        navigate(`/entities?id=${analysisId}`);
      } else {
        // 检查是否是"已导入"的错误
        const errorMsg = response.message || response.error || '';
        if (errorMsg.includes('已导入') || errorMsg.includes('already imported') || errorMsg.includes('duplicate')) {
          // 已经导入过，直接跳转
          navigate(`/entities?id=${analysisId}`);
        } else {
          setImportError(errorMsg || '导入失败');
        }
      }
    } catch (err: any) {
      console.error('Import failed:', err);
      const errorMsg = err.response?.data?.message || err.message || '导入失败';
      
      // 检查是否是"已导入"的错误
      if (errorMsg.includes('已导入') || errorMsg.includes('already imported') || errorMsg.includes('duplicate')) {
        // 已经导入过，直接跳转
        navigate(`/entities?id=${analysisId}`);
      } else {
        setImportError(errorMsg);
      }
    } finally {
      setIsImporting(false);
    }
  }, [taskIdFromUrl, activeTaskId, executionId, navigate]);

  // 更新流式内容项数据
  const updateStreamItem = useCallback((id: string, updates: Partial<StreamItem>) => {
    setStreamItems(prev => {
      const existingIndex = prev.findIndex(p => p.id === id);
      if (existingIndex >= 0) {
        const updated = [...prev];
        updated[existingIndex] = { ...updated[existingIndex], ...updates };
        
        // Deep merge data if both exist
        if (prev[existingIndex].data && updates.data) {
           updated[existingIndex].data = { ...prev[existingIndex].data, ...updates.data };
        }
        
        return updated;
      }
      return prev;
    });
  }, []);

  // 从检查点构建流式内容
  const buildStreamItemsFromCheckpoint = useCallback((checkpointData: ExecutionRecordDetail) => {
    const items: StreamItem[] = [];
    const phaseResults = checkpointData.phase_results as Record<string, any> || {};
    
    console.log('[DEBUG] Building from checkpoint:', phaseResults);
    
    // Phase 1: 风格和梗概 (Merged into style-overview)
    const phase1 = phaseResults.phase1 || {};
    const highlightData = phase1.phase1_highlight || {};
    const styleData = phase1.phase1_style || {};
    
    // 梗概数据
    const synopsis = highlightData.analysis?.synopsis || highlightData.synopsis;
    // 风格数据
    const styleResult = styleData.result || styleData.style_prompt || {};
    
    if (synopsis || styleResult.base_style) {
       items.push({ id: 'style-title', type: 'section-title', content: '美术风格' });
       
       items.push({
         id: 'style-overview-card',
         type: 'style-overview',
         content: '风格概览',
         data: {
           synopsis: synopsis,
           style: styleResult,
           analysis: styleData.analysis || styleResult.analysis_data || {}
         }
       });
    }
    
    // Phase 2: 实体 (Merged into entity-grid)
    const phase2 = phaseResults.phase2 || {};
    const entityData = phase2.phase2_entity || {};
    
    const characters = entityData.characters || entityData.characters_json?.data || [];
    const scenes = entityData.scenes || entityData.scenes_json?.data || [];
    
    if (characters.length > 0 || scenes.length > 0) {
      items.push({ id: 'entity-title', type: 'section-title', content: '主体列表' });
      
      items.push({
        id: 'entity-grid-card',
        type: 'entity-grid',
        content: '主体列表',
        data: {
          characters,
          scenes
        }
      });
    }
    
    // Phase 4: 分镜
    const phase4 = phaseResults.phase4 || {};
    const storyboardData = phase4.phase4_storyboard || {};
    if (storyboardData.success && storyboardData.storyboard) {
      items.push({ id: 'storyboard-title', type: 'section-title', content: '分镜剧本' });
      
      // 获取场景列表
      const storyboardScenes = storyboardData.storyboard.storyboard?.scenes || storyboardData.storyboard.scenes || [];
      const sceneCount = storyboardScenes.length;
      items.push({ id: 'storyboard-info', type: 'list-item', content: `已生成 ${sceneCount} 个场景的分镜` });
      
      // 使用新的场景卡片类型
      storyboardScenes.forEach((scene: any, sceneIdx: number) => {
        const sceneName = scene.sceneName || scene.name || `场景${scene.sceneId || sceneIdx + 1}`;
        items.push({
          id: `storyboard-scene-card-${sceneIdx}`,
          type: 'storyboard-scene',
          content: sceneName,
          sceneData: { ...scene, index: sceneIdx + 1 }
        });
      });
    }
    
    return items;
  }, []);

  // 订阅任务进度
  const subscribeToTask = useCallback((taskId: string) => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
    }
    
    console.log('[SSE] Subscribing to task:', taskId);
    setIsLiveMode(true);
    setActiveTaskId(taskId);
    
    const eventSource = api.subscribeNovelAnalysisProgress(taskId, {
      onProgress: (data) => {
        setProgress(data.progress);
        setCurrentStep(data.current_step);
        
        const step = data.current_step.toLowerCase();
        
        // Phase 1 开始
        if ((step.includes('phase1') || step.includes('风格') || step.includes('梗概')) && !addedItems.current.has('style-title')) {
          addStreamItem({ id: 'style-title', type: 'section-title', content: '美术风格' });
          addStreamItem({ id: 'style-progress', type: 'progress', content: '正在分析风格和梗概...' });
        }
        
        // Phase 2 开始
        if ((step.includes('phase2') || step.includes('实体') || step.includes('角色')) && !addedItems.current.has('entity-title')) {
          removeProgressItem('style-progress');
          addStreamItem({ id: 'entity-title', type: 'section-title', content: '主体列表' });
          addStreamItem({ id: 'entity-progress', type: 'progress', content: '正在提取角色和场景...' });
        }
        
        // Phase 4 开始
        if (step.includes('phase4') || step.includes('分镜')) {
          removeProgressItem('entity-progress');
          if (!addedItems.current.has('storyboard-title')) {
            addStreamItem({ id: 'storyboard-title', type: 'section-title', content: '分镜剧本' });
            addStreamItem({ id: 'storyboard-progress', type: 'progress', content: '正在生成分镜...' });
          }
        }
      },
      
      onLog: (message, level) => {
        console.log(`[LOG:${level}]`, message);
        
        // 添加到日志列表
        addLog(message, level || 'info');
        
        // 解析日志中的有用信息
        if (message.includes('📤 推送 synopsis:')) {
          const match = message.match(/推送 synopsis: (.+)/);
          if (match) {
            setStoryTitle(match[1]);
          }
        }
      },
      
      onPhaseStart: (phase, message) => {
        console.log('[PHASE_START]', phase, message);
        
        if (phase === 'phase1' && !addedItems.current.has('style-title')) {
          addStreamItem({ id: 'style-title', type: 'section-title', content: '美术风格' });
          addStreamItem({ id: 'style-progress', type: 'progress', content: message || '正在分析风格和梗概...' });
        }
        
        if (phase === 'phase2' && !addedItems.current.has('entity-title')) {
          removeProgressItem('style-progress');
          addStreamItem({ id: 'entity-title', type: 'section-title', content: '主体列表' });
          addStreamItem({ id: 'entity-progress', type: 'progress', content: message || '正在提取角色和场景...' });
        }
        
        if (phase === 'phase4' && !addedItems.current.has('storyboard-title')) {
          removeProgressItem('entity-progress');
          addStreamItem({ id: 'storyboard-title', type: 'section-title', content: '分镜剧本' });
          addStreamItem({ id: 'storyboard-progress', type: 'progress', content: message || '正在生成分镜...' });
        }
      },
      
      onPhaseResult: (phase, result) => {
        console.log('[PHASE_RESULT]', phase, result);
        
        // 处理梗概结果
        if (phase === 'synopsis') {
          // 确保标题存在
          if (!addedItems.current.has('style-title')) {
             addStreamItem({ id: 'style-title', type: 'section-title', content: '美术风格' });
          }

          removeProgressItem('style-progress');
          
          if (result.title) {
            setStoryTitle(result.title);
          }
          
          // 更新或创建风格概览卡片
          const cardId = 'style-overview-card';
          if (!addedItems.current.has(cardId)) {
             addStreamItem({ 
                id: cardId, 
                type: 'style-overview', 
                content: '风格概览',
                data: { synopsis: result }
             });
          } else {
             updateStreamItem(cardId, { 
                data: { synopsis: result } 
             });
          }
        }
        
        // 处理风格结果
        if (phase === 'style') {
          removeProgressItem('style-progress');
          
          // 更新或创建风格概览卡片
          const cardId = 'style-overview-card';
          if (!addedItems.current.has(cardId)) {
             // 如果没有梗概，先创建标题
             if (!addedItems.current.has('style-title')) {
                 addStreamItem({ id: 'style-title', type: 'section-title', content: '美术风格' });
             }
             addStreamItem({ 
                id: cardId, 
                type: 'style-overview', 
                content: '风格概览',
                data: { style: result }
             });
          } else {
             updateStreamItem(cardId, { 
                data: { style: result } 
             });
          }
        }
        
        // 处理实体结果
        if (phase === 'entities') {
          removeProgressItem('entity-progress');
          
          // 确保标题存在
          if (!addedItems.current.has('entity-title')) {
              addStreamItem({ id: 'entity-title', type: 'section-title', content: '主体列表' });
          }

          const cardId = 'entity-grid-card';
          if (!addedItems.current.has(cardId)) {
            addStreamItem({
              id: cardId,
              type: 'entity-grid',
              content: '主体列表',
              data: {
                characters: result.characters || [],
                scenes: result.scenes || []
              }
            });
          } else {
             updateStreamItem(cardId, {
               data: {
                 characters: result.characters || [],
                 scenes: result.scenes || []
               }
             });
          }
        }
        
        // 处理分镜结果
        if (phase === 'storyboard') {
          removeProgressItem('storyboard-progress');
          if (result.storyboard) {
            addStreamItem({ id: 'storyboard-info', type: 'list-item', content: '分镜生成完成' });
          }
        }
      },
      
      onComplete: (result) => {
        console.log('[COMPLETE]', result);
        removeProgressItem('style-progress');
        removeProgressItem('entity-progress');
        removeProgressItem('storyboard-progress');
        
        setLiveResult(result);
        setIsLiveMode(false);
        setIsCompleted(true);
        
        if (result.synopsis?.title) {
          setStoryTitle(result.synopsis.title);
        }
      },
      
      onError: (err) => {
        console.error('[ERROR]', err);
        setError(err);
        setIsLiveMode(false);
      }
    });
    
    eventSourceRef.current = eventSource;
  }, [addStreamItem, removeProgressItem, addLog]);

  // 初始化：检查任务状态并决定模式
  useEffect(() => {
    const initialize = async () => {
      setIsLoading(true);
      setError('');
      addedItems.current.clear();
      setStreamItems([]);
      setLogs([]);
      logIdCounter.current = 0;
      
      try {
        // 如果有 taskId 参数，直接进入 live mode
        if (taskIdFromUrl) {
          console.log('[INIT] Live mode with taskId:', taskIdFromUrl);
          setIsLoading(false);
          subscribeToTask(taskIdFromUrl);
          return;
        }
        
        // 如果有 executionId，先加载检查点详情
        if (executionId) {
          console.log('[INIT] Loading checkpoint:', executionId);
          const response = await api.getCheckpointDetail(executionId);
          
          if (response.success && response.data) {
            const checkpointData = response.data;
            setDetail(checkpointData);
            
            // 设置故事标题
            const synopsis = (checkpointData.phase_results as any)?.phase1?.phase1_highlight?.analysis?.synopsis;
            if (synopsis?.title) {
              setStoryTitle(synopsis.title);
            } else if (checkpointData.story_title) {
              setStoryTitle(checkpointData.story_title);
            }
            
            // 检查任务是否仍在运行（通过 current_phase 判断）
            const isRunning = checkpointData.current_phase && 
                             checkpointData.current_phase !== 'completed' && 
                             checkpointData.current_phase !== 'failed';
            
            if (isRunning) {
              console.log('[INIT] Task still running, checking for active task...');
              // 尝试获取运行中的任务
              try {
                const runningTask = await api.getRunningTask('novel_analysis');
                if (runningTask.success && runningTask.task_id) {
                  console.log('[INIT] Found running task:', runningTask.task_id);
                  // 先加载已有数据
                  const items = buildStreamItemsFromCheckpoint(checkpointData);
                  items.forEach(item => {
                    addedItems.current.add(item.id);
                  });
                  setStreamItems(items);
                  // 然后订阅实时更新
                  setIsLoading(false);
                  subscribeToTask(runningTask.task_id);
                  return;
                }
              } catch (e) {
                console.log('[INIT] No running task found');
              }
            }
            
            // 任务已完成，直接显示结果
            setIsCompleted(checkpointData.is_completed);
            const items = buildStreamItemsFromCheckpoint(checkpointData);
            setStreamItems(items);
            items.forEach(item => {
              addedItems.current.add(item.id);
            });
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
  }, [executionId, taskIdFromUrl, buildStreamItemsFromCheckpoint, subscribeToTask]);

  // 获取显示标题
  const getDisplayTitle = () => {
    if (storyTitle) return storyTitle;
    if (liveResult?.synopsis?.title) return liveResult.synopsis.title;
    if (detail?.story_title) return detail.story_title;
    return getFileName(detail?.source_file);
  };

  // Loading 状态
  if (isLoading) {
    return (
      <div className="min-h-screen bg-[#0a0a0b] flex items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <Loader2 className="w-6 h-6 text-white/20 animate-spin" />
          <span className="text-white/30 text-sm">加载中...</span>
        </div>
      </div>
    );
  }

  // Error 状态
  if (error && !isLiveMode && streamItems.length === 0) {
    return (
      <div className="min-h-screen bg-[#0a0a0b] flex items-center justify-center">
        <div className="text-center max-w-md px-6">
          <h2 className="text-lg font-medium text-white mb-2">加载失败</h2>
          <p className="text-white/40 text-sm mb-6">{error}</p>
          <button
            onClick={() => navigate('/')}
            className="px-5 py-2 bg-white/10 hover:bg-white/15 text-white text-sm rounded-lg transition-colors"
          >
            返回首页
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col bg-[#0a0a0b] overflow-hidden">
      {/* 顶部导航 - 可拖动区域 */}
      <header className="flex-shrink-0 border-b border-white/[0.04] window-drag-region">
        <div className="max-w-4xl mx-auto px-8 py-5">
          <div className="flex items-center gap-4">
            <button
              onClick={() => navigate('/')}
              className="p-1.5 -ml-1.5 text-white/30 hover:text-white/60 transition-colors window-no-drag"
            >
              <ArrowLeft size={18} />
            </button>
            <div>
              <h1 className="text-[15px] font-medium text-white">
                {isLiveMode ? '正在分析...' : getDisplayTitle()}
              </h1>
              <p className="text-white/30 text-xs mt-0.5">
                {isLiveMode 
                  ? `${currentStep || '初始化'} · ${progress}%`
                  : `内容由 AI 生成 · ${formatTime(detail?.updated_at || new Date().toISOString())}`
                }
              </p>
            </div>
          </div>
        </div>
      </header>

      {/* 主内容区 - 流式输出 */}
      <main ref={scrollRef} className="flex-1 overflow-y-auto">
        <div className="max-w-4xl mx-auto px-8 py-10 pb-32">
          <AnimatePresence mode="popLayout">
            {streamItems.map((item, index) => (
              <motion.div
                key={item.id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.3, delay: Math.min(index * 0.02, 0.3) }}
              >
                {item.type === 'section-title' && (
                  <h2 className="flex items-center gap-2 text-cyan-400 text-base font-medium mt-10 mb-5 first:mt-0">
                    <span className="w-5 h-5 rounded flex items-center justify-center text-cyan-400/60">
                      {item.content === '美术风格' ? '✎' : item.content === '主体列表' ? '◉' : '▣'}
                    </span>
                    {item.content}
                  </h2>
                )}
                
                {item.type === 'list-item' && (
                  <div className="flex items-start gap-2 mb-3 text-white/80 text-[15px] leading-relaxed">
                    <span className="text-white/30 mt-1.5">•</span>
                    <span>{item.content}</span>
                  </div>
                )}
                
                {item.type === 'text' && (
                  <p className="text-white/60 text-[15px] leading-[1.8] mb-4 pl-4">
                    {item.content}
                  </p>
                )}
                
                {item.type === 'image' && item.imageUrl && (
                  <div className="mb-4 pl-4">
                    <p className="text-white/40 text-sm mb-2">{item.content}</p>
                    <img 
                      src={item.imageUrl} 
                      alt={item.content}
                      className="w-32 h-32 object-cover rounded-lg border border-white/10"
                    />
                  </div>
                )}
                
                {item.type === 'progress' && (
                  <div className="flex items-center gap-2 mb-3 text-white/40 text-sm pl-4">
                    <div className="w-1.5 h-1.5 rounded-full bg-cyan-400/60 animate-pulse" />
                    <span>{item.content}</span>
                  </div>
                )}

                {/* 美术风格概览卡片 */}
                {item.type === 'style-overview' && item.data && (
                  <div className="mt-2 mb-8 grid grid-cols-1 lg:grid-cols-3 gap-6">
                    {/* 左侧：文字信息 */}
                    <div className="lg:col-span-2 space-y-6">
                       {/* 故事梗概部分 */}
                       {item.data.synopsis && (
                         <div className="bg-white/[0.03] border border-white/[0.08] rounded-xl p-5">
                           <div className="flex items-start justify-between mb-3">
                             <div>
                               <h3 className="text-xl font-bold text-white mb-1">
                                 {item.data.synopsis.title || '无标题'}
                               </h3>
                               <div className="flex flex-wrap gap-2 mt-2">
                                 {item.data.synopsis.genre && (
                                   <span className="px-2 py-0.5 rounded text-xs font-medium bg-cyan-500/10 text-cyan-300 border border-cyan-500/20">
                                     {item.data.synopsis.genre}
                                   </span>
                                 )}
                                 {item.data.style?.mood && (
                                   <span className="px-2 py-0.5 rounded text-xs font-medium bg-purple-500/10 text-purple-300 border border-purple-500/20">
                                     氛围：{item.data.style.mood}
                                   </span>
                                 )}
                               </div>
                             </div>
                           </div>
                           
                           {item.data.synopsis.summary && (
                             <p className="text-white/60 text-sm leading-relaxed mb-4">
                               {item.data.synopsis.summary}
                             </p>
                           )}
                         </div>
                       )}

                       {/* 风格描述部分 */}
                       {item.data.style && (
                         <div className="bg-white/[0.03] border border-white/[0.08] rounded-xl p-5">
                           <div className="mb-3">
                             <div className="text-sm text-white/40 mb-1">基础画风</div>
                             <div className="text-lg font-medium text-white">
                               {item.data.style.base_style || item.data.style.matched_style_name || '未指定'}
                             </div>
                           </div>
                           
                           {item.data.style.style_keywords && item.data.style.style_keywords.length > 0 && (
                             <div className="flex flex-wrap gap-2 mb-4">
                               {item.data.style.style_keywords.map((kw: string, idx: number) => (
                                 <span key={idx} className="px-2 py-1 rounded text-xs bg-white/5 text-white/60 border border-white/10">
                                   {kw}
                                 </span>
                               ))}
                             </div>
                           )}
                           
                           {(item.data.style.detailed_prompt || item.data.style.detailed_description || item.data.style.matched_style_description) && (
                             <div className="text-white/50 text-xs leading-relaxed p-3 bg-black/20 rounded-lg border border-white/5 font-mono">
                               {item.data.style.detailed_prompt || item.data.style.detailed_description || item.data.style.matched_style_description}
                             </div>
                           )}
                         </div>
                       )}
                    </div>

                    {/* 右侧：参考图 */}
                    <div className="lg:col-span-1">
                      {item.data.style?.matched_style_image ? (
                        <div className="sticky top-24">
                          <div className="rounded-xl overflow-hidden border border-white/10 bg-black/20 relative group">
                            <img 
                              src={item.data.style.matched_style_image} 
                              alt="风格参考"
                              className="w-full h-auto object-cover"
                            />
                            <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity flex items-end p-4">
                              <span className="text-white/90 text-sm font-medium">风格参考图</span>
                            </div>
                          </div>
                        </div>
                      ) : (
                        <div className="h-full min-h-[200px] rounded-xl border border-white/10 bg-white/[0.02] flex items-center justify-center text-white/20 text-sm">
                          暂无参考图
                        </div>
                      )}
                    </div>
                  </div>
                )}

                {/* 实体列表网格 */}
                {item.type === 'entity-grid' && item.data && (
                  <div className="space-y-8 mt-2 mb-8">
                    {/* 角色列表 */}
                    {item.data.characters && item.data.characters.length > 0 && (
                      <div>
                        <h3 className="text-sm font-medium text-white/40 mb-4 flex items-center gap-2">
                          <User size={14} />
                          角色列表 ({item.data.characters.length})
                        </h3>
                        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                          {item.data.characters.map((char: any, idx: number) => {
                            const name = char.elementCtx?.name || char.name || '未知角色';
                            const desc = char.elementCtx?.prompt || char.description || char.elementCtx?.tone || '';
                            const gender = char.elementCtx?.gender;
                            const age = char.elementCtx?.ageGroup;
                            
                            return (
                              <div key={idx} className="bg-white/[0.03] border border-white/[0.08] hover:border-white/20 transition-colors rounded-lg p-4 flex flex-col h-full group">
                                <div className="flex items-start justify-between mb-2">
                                  <h4 className="text-base font-medium text-white group-hover:text-cyan-300 transition-colors">
                                    {name}
                                  </h4>
                                  <div className="flex gap-1">
                                    {gender && <span className="text-[10px] px-1.5 py-0.5 bg-white/5 rounded text-white/40">{gender}</span>}
                                    {age && <span className="text-[10px] px-1.5 py-0.5 bg-white/5 rounded text-white/40">{age}</span>}
                                  </div>
                                </div>
                                <p className="text-white/50 text-xs leading-relaxed line-clamp-4 mb-2 flex-grow">
                                  {desc}
                                </p>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}

                    {/* 场景列表 */}
                    {item.data.scenes && item.data.scenes.length > 0 && (
                      <div>
                         <h3 className="text-sm font-medium text-white/40 mb-4 flex items-center gap-2">
                          <MapPin size={14} />
                          场景列表 ({item.data.scenes.length})
                        </h3>
                        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                          {item.data.scenes.map((scene: any, idx: number) => {
                            const name = scene.elementCtx?.name || scene.name || '未知场景';
                            const desc = scene.elementCtx?.prompt || scene.description || '';
                            const style = scene.elementCtx?.style;
                            
                            return (
                              <div key={idx} className="bg-white/[0.03] border border-white/[0.08] hover:border-white/20 transition-colors rounded-lg p-4 flex flex-col h-full group">
                                <div className="flex items-start justify-between mb-2">
                                  <h4 className="text-base font-medium text-white group-hover:text-purple-300 transition-colors">
                                    {name}
                                  </h4>
                                </div>
                                <p className="text-white/50 text-xs leading-relaxed line-clamp-4 mb-2 flex-grow">
                                  {desc}
                                </p>
                                {style && (
                                  <div className="mt-2 pt-2 border-t border-white/5">
                                    <span className="text-[10px] text-white/30">风格：{style}</span>
                                  </div>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {item.type === 'storyboard-scene' && item.sceneData && (
                  <div className="mt-6 mb-8 rounded-xl bg-white/[0.03] border border-white/[0.08] overflow-hidden">
                    {/* 场景头部 */}
                    <div className="p-4 border-b border-white/[0.06] bg-white/[0.02]">
                      <div className="flex items-start justify-between gap-4">
                        <div>
                          <div className="flex items-center gap-3 mb-1.5">
                            <span className="px-2 py-0.5 rounded text-[11px] font-medium bg-cyan-500/20 text-cyan-300 border border-cyan-500/30">
                              SCENE {item.sceneData.sceneId || item.sceneData.index}
                            </span>
                            <h3 className="text-base font-medium text-white/90">
                              {item.content}
                            </h3>
                          </div>
                          
                          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-white/50 mt-2">
                            {item.sceneData.timeOfDay && (
                              <div className="flex items-center gap-1.5">
                                <Clock size={12} />
                                <span>{item.sceneData.timeOfDay}</span>
                              </div>
                            )}
                            {item.sceneData.location && (
                              <div className="flex items-center gap-1.5">
                                <MapPin size={12} />
                                <span>{item.sceneData.location}</span>
                              </div>
                            )}
                            {item.sceneData.atmosphere && (
                              <div className="flex items-center gap-1.5">
                                <Cloud size={12} />
                                <span>{item.sceneData.atmosphere}</span>
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                      
                      {item.sceneData.description && (
                        <p className="mt-3 text-sm text-white/60 leading-relaxed">
                          {item.sceneData.description}
                        </p>
                      )}
                    </div>

                    {/* 镜头列表 */}
                    <div className="p-4 space-y-4 bg-[#0a0a0b]/30">
                      {item.sceneData.shots?.map((shot: any, shotIdx: number) => (
                        <div key={shotIdx} className="relative pl-4 border-l border-white/[0.1]">
                          <div className="absolute left-0 top-0 -translate-x-[1px] w-[3px] h-4 bg-white/20 rounded-r-full" />
                          
                          {/* 镜头标题行 */}
                          <div className="flex items-center gap-3 mb-2">
                            <span className="text-xs font-medium text-white/40 font-mono">
                              SHOT {shot.shotNumber || shotIdx + 1}
                            </span>
                            <div className="flex items-center gap-2">
                              {shot.shotType && (
                                <span className="text-xs text-cyan-400/80 bg-cyan-500/10 px-1.5 py-0.5 rounded">
                                  {shot.shotType}
                                </span>
                              )}
                              {shot.camera?.movement && shot.camera.movement !== '静止' && (
                                <span className="flex items-center gap-1 text-[10px] text-white/40 border border-white/10 px-1.5 py-0.5 rounded">
                                  <MonitorPlay size={10} />
                                  {shot.camera.movement}
                                </span>
                              )}
                              {shot.camera?.angle && (
                                <span className="flex items-center gap-1 text-[10px] text-white/40 border border-white/10 px-1.5 py-0.5 rounded">
                                  <Eye size={10} />
                                  {shot.camera.angle}
                                </span>
                              )}
                            </div>
                          </div>

                          {/* 画面描述 */}
                          <div className="flex gap-3 mb-2">
                            <div className="flex-shrink-0 mt-0.5 text-white/20">
                              <Camera size={14} />
                            </div>
                            <p className="text-sm text-white/70 leading-relaxed">
                              {shot.composition}
                            </p>
                          </div>

                          {/* 对白/旁白 */}
                          {shot.dialogues?.map((dialogue: any, dIdx: number) => (
                            <div key={dIdx} className="flex gap-3 mt-2 pl-0.5">
                              <div className="flex-shrink-0 mt-0.5 text-white/20">
                                {dialogue.type === 'narration' ? (
                                  <Clapperboard size={14} />
                                ) : dialogue.type === 'inner' ? (
                                  <User size={14} />
                                ) : (
                                  <MessageSquare size={14} />
                                )}
                              </div>
                              <div className="text-sm">
                                <span className="text-white/40 mr-2 text-xs uppercase tracking-wider">
                                  {dialogue.speaker || (dialogue.type === 'narration' ? '旁白' : '未知')}
                                </span>
                                <span className="text-white/80 italic">"{dialogue.text}"</span>
                              </div>
                            </div>
                          ))}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </motion.div>
            ))}
          </AnimatePresence>

          {/* 实时模式下的全局加载指示器 */}
          {isLiveMode && streamItems.length === 0 && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="flex items-center gap-2 mt-6 text-white/30 text-sm"
            >
              <div className="w-1.5 h-1.5 rounded-full bg-cyan-400/60 animate-pulse" />
              <span>{currentStep || '正在初始化分析...'}</span>
            </motion.div>
          )}

          {/* 空状态 */}
          {!isLiveMode && streamItems.length === 0 && (
            <div className="text-center py-20">
              <p className="text-white/30 text-sm">暂无分析数据</p>
            </div>
          )}
        </div>
      </main>

      {/* 日志面板 */}
      <AnimatePresence>
        {isLiveMode && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: isLogPanelExpanded ? 'auto' : 44, opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="flex-shrink-0 border-t border-white/[0.08] bg-[#0d0d0e] overflow-hidden"
          >
            {/* 日志面板头部 */}
            <div 
              className="flex items-center justify-between px-4 py-2.5 cursor-pointer hover:bg-white/[0.02] transition-colors"
              onClick={() => setIsLogPanelExpanded(!isLogPanelExpanded)}
            >
              <div className="flex items-center gap-2">
                <Terminal size={14} className="text-emerald-400" />
                <span className="text-xs font-medium text-white/70">实时日志</span>
                <span className="text-[10px] text-white/30 px-1.5 py-0.5 bg-white/5 rounded">
                  {logs.length} 条
                </span>
                {!isLogPanelExpanded && logs.length > 0 && (
                  <span className="text-[11px] text-white/40 ml-2 truncate max-w-[400px]">
                    {concatenatedLogText.slice(-100)}
                  </span>
                )}
              </div>
              <div className="flex items-center gap-1">
                {isLogPanelExpanded && (
                  <>
                    {/* 显示模式切换 */}
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setLogDisplayMode(logDisplayMode === 'concat' ? 'list' : 'concat');
                      }}
                      className={`p-1 transition-colors ${logDisplayMode === 'concat' ? 'text-emerald-400' : 'text-white/30 hover:text-white/60'}`}
                      title={logDisplayMode === 'concat' ? '切换到列表模式' : '切换到拼接模式'}
                    >
                      {logDisplayMode === 'concat' ? <AlignLeft size={12} /> : <List size={12} />}
                    </button>
                    {/* 清空按钮 */}
                    {logs.length > 0 && (
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          clearLogs();
                        }}
                        className="p-1 text-white/30 hover:text-white/60 transition-colors"
                        title="清空日志"
                      >
                        <Trash2 size={12} />
                      </button>
                    )}
                  </>
                )}
                {isLogPanelExpanded ? (
                  <ChevronDown size={14} className="text-white/40" />
                ) : (
                  <ChevronUp size={14} className="text-white/40" />
                )}
              </div>
            </div>

            {/* 日志内容区 */}
            {isLogPanelExpanded && (
              <div 
                ref={logScrollRef}
                className="h-40 overflow-y-auto px-4 pb-3 font-mono text-xs custom-scrollbar"
              >
                {logs.length === 0 ? (
                  <div className="flex items-center justify-center h-full text-white/20">
                    <span>等待日志...</span>
                  </div>
                ) : logDisplayMode === 'concat' ? (
                  /* 拼接模式 - 所有日志合并展示 */
                  <div className="text-white/70 leading-relaxed whitespace-pre-wrap break-all">
                    {concatenatedLogText}
                    <span className="inline-block w-1.5 h-4 bg-emerald-400/60 ml-0.5 animate-pulse align-middle" />
                  </div>
                ) : (
                  /* 列表模式 - 每条日志单独展示 */
                  <div className="space-y-0.5">
                    {logs.map((log) => (
                      <div 
                        key={log.id} 
                        className="flex items-start gap-2 py-0.5 hover:bg-white/[0.02] px-1 -mx-1 rounded"
                      >
                        <span className="text-white/20 flex-shrink-0 w-16">
                          {log.timestamp.toLocaleTimeString('zh-CN', { 
                            hour: '2-digit', 
                            minute: '2-digit', 
                            second: '2-digit' 
                          })}
                        </span>
                        <span className={`flex-shrink-0 w-10 ${
                          log.level === 'error' ? 'text-red-400' :
                          log.level === 'warning' || log.level === 'warn' ? 'text-amber-400' :
                          log.level === 'success' ? 'text-emerald-400' :
                          'text-cyan-400/60'
                        }`}>
                          [{log.level.toUpperCase().slice(0, 4)}]
                        </span>
                        <span className="text-white/70 break-all">
                          {log.message}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>

      {/* 底部操作栏 */}
      <div className="flex-shrink-0 border-t border-white/[0.04] bg-[#0a0a0b]">
        <div className="max-w-4xl mx-auto px-8 py-4">
          <div className="flex items-center justify-between">
            {/* 左侧配置 */}
            <div className="flex items-center gap-6 text-xs">
              <div className="flex items-center gap-2">
                <span className="text-white/30">模型</span>
                <select 
                  disabled={isLiveMode}
                  className="bg-transparent text-white/60 outline-none cursor-pointer disabled:opacity-40"
                >
                  <option>智能选择</option>
                </select>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-white/30">画面比例</span>
                <select 
                  disabled={isLiveMode}
                  className="bg-transparent text-white/60 outline-none cursor-pointer disabled:opacity-40"
                >
                  <option>9:16</option>
                </select>
              </div>
            </div>

            {/* 右侧按钮 */}
            <div className="flex items-center gap-3">
              {importError && (
                <span className="text-xs text-red-400">{importError}</span>
              )}
              <button
                onClick={handleImportAndNavigate}
                disabled={!isCompleted || isLiveMode || isImporting}
                className="px-5 py-2 bg-white text-black text-sm font-medium rounded-lg transition-all 
                         disabled:bg-white/10 disabled:text-white/30 disabled:cursor-not-allowed
                         hover:bg-white/90 flex items-center gap-2"
              >
                {isImporting ? (
                  <>
                    <Loader2 size={14} className="animate-spin" />
                    导入中...
                  </>
                ) : (
                  <>
                    <Play size={14} className={isCompleted ? 'fill-current' : ''} />
                    查看视频
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
