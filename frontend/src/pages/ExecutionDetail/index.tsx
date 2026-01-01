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
import { ArrowLeft, Play, Loader2, Clapperboard, MapPin, Clock, Cloud, Camera, MessageSquare, User, Eye, MonitorPlay, Terminal, ChevronDown, ChevronUp, Trash2, List, AlignLeft, Sparkles, Palette, Users, Film, Tag } from 'lucide-react';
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
    // 获取 analysis_id：优先使用 liveResult.task_id（UUID 格式），然后是 executionId
    // 注意：liveResult.task_id 是 NovelAnalyzerOrchestrator 生成的 UUID，而不是任务管理器的 task_id
    const analysisId = liveResult?.task_id || executionId;
    
    if (!analysisId) {
      setImportError('无法获取分析ID，请等待分析完成后重试');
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
      
      // 检查是否是 409 冲突（已导入）
      if (err.response?.status === 409) {
        // 已经导入过，直接跳转到下一页
        console.log('Analysis already imported, navigating to entities page...');
        navigate(`/entities?id=${analysisId}`);
        return;
      }
      
      // 获取错误信息（后端返回的是 detail 字段）
      const errorMsg = err.response?.data?.detail || err.response?.data?.message || err.message || '导入失败';
      
      // 检查是否是"已导入"的错误（备用检查）
      if (errorMsg.includes('已存在') || errorMsg.includes('已导入') || errorMsg.includes('already imported') || errorMsg.includes('duplicate')) {
        // 已经导入过，直接跳转
        navigate(`/entities?id=${analysisId}`);
      } else {
        setImportError(errorMsg);
      }
    } finally {
      setIsImporting(false);
    }
  }, [liveResult?.task_id, executionId, navigate]);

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
            // 获取场景列表
            const storyboardScenes = result.storyboard.storyboard?.scenes || result.storyboard.scenes || [];
            const sceneCount = storyboardScenes.length;
            
            // 添加场景数量信息
            if (!addedItems.current.has('storyboard-info')) {
              addStreamItem({ id: 'storyboard-info', type: 'list-item', content: `已生成 ${sceneCount} 个场景的分镜` });
            }
            
            // 添加每个场景卡片
            storyboardScenes.forEach((scene: any, sceneIdx: number) => {
              const cardId = `storyboard-scene-card-${sceneIdx}`;
              if (!addedItems.current.has(cardId)) {
                const sceneName = scene.sceneName || scene.name || `场景${scene.sceneId || sceneIdx + 1}`;
                addStreamItem({
                  id: cardId,
                  type: 'storyboard-scene',
                  content: sceneName,
                  sceneData: { ...scene, index: sceneIdx + 1 }
                });
              }
            });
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

  // 获取 section 图标
  const getSectionIcon = (content: string) => {
    switch (content) {
      case '美术风格':
        return <Palette size={16} />;
      case '主体列表':
        return <Users size={16} />;
      case '分镜剧本':
        return <Film size={16} />;
      default:
        return <Tag size={16} />;
    }
  };

  // Loading 状态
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
          <span className="text-white/40 text-sm font-medium tracking-wide">正在加载分析结果...</span>
        </div>
      </div>
    );
  }

  // Error 状态
  if (error && !isLiveMode && streamItems.length === 0) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-[#0a0a0f] via-[#0d0d14] to-[#0a0a0f] flex items-center justify-center">
        <div className="text-center max-w-md px-6">
          <div className="w-16 h-16 mx-auto mb-6 rounded-2xl bg-gradient-to-br from-red-500/10 to-orange-500/10 flex items-center justify-center border border-red-500/20">
            <span className="text-2xl">!</span>
          </div>
          <h2 className="text-xl font-semibold text-white mb-3">加载失败</h2>
          <p className="text-white/50 text-sm mb-8 leading-relaxed">{error}</p>
          <button
            onClick={() => navigate('/')}
            className="px-6 py-2.5 bg-white/5 hover:bg-white/10 text-white/80 text-sm font-medium rounded-xl transition-all duration-200 border border-white/10 hover:border-white/20"
          >
            返回首页
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col bg-gradient-to-br from-[#0a0a0f] via-[#0d0d14] to-[#0a0a0f] overflow-hidden">
      {/* 背景装饰 */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden">
        <div className="absolute top-0 left-1/4 w-96 h-96 bg-violet-500/[0.03] rounded-full blur-3xl" />
        <div className="absolute bottom-0 right-1/4 w-96 h-96 bg-fuchsia-500/[0.03] rounded-full blur-3xl" />
      </div>

      {/* 顶部导航 - 毛玻璃效果 */}
      <header className="flex-shrink-0 relative z-10 window-drag-region">
        <div className="absolute inset-0 bg-gradient-to-b from-black/40 to-transparent backdrop-blur-xl" />
        <div className="relative border-b border-white/[0.06]">
          <div className="max-w-5xl mx-auto px-8 py-5">
            <div className="flex items-center gap-5">
              <motion.button
                onClick={() => navigate('/')}
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                className="p-2.5 -ml-2.5 rounded-xl bg-white/[0.03] hover:bg-white/[0.08] text-white/40 hover:text-white/80 transition-all duration-200 window-no-drag border border-transparent hover:border-white/10"
              >
                <ArrowLeft size={18} />
              </motion.button>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-3">
                  <h1 className="text-lg font-semibold text-white truncate">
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
                  {isLiveMode 
                    ? (
                      <>
                        <Sparkles size={12} className="text-violet-400" />
                        <span>{currentStep || '初始化中...'}</span>
                      </>
                    )
                    : `内容由 AI 生成 · ${formatTime(detail?.updated_at || new Date().toISOString())}`
                  }
                </p>
              </div>
            </div>
          </div>
        </div>
      </header>

      {/* 主内容区 - 流式输出 */}
      <main ref={scrollRef} className="flex-1 overflow-y-auto relative z-0">
        <div className="max-w-5xl mx-auto px-8 py-10 pb-36">
          <AnimatePresence mode="popLayout">
            {streamItems.map((item, index) => (
              <motion.div
                key={item.id}
                initial={{ opacity: 0, y: 16 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -16 }}
                transition={{ duration: 0.4, delay: Math.min(index * 0.03, 0.3), ease: [0.25, 0.1, 0.25, 1] }}
              >
                {/* Section 标题 */}
                {item.type === 'section-title' && (
                  <div className="flex items-center gap-3 mt-12 mb-6 first:mt-0">
                    <div className="p-2 rounded-xl bg-gradient-to-br from-violet-500/10 to-fuchsia-500/10 border border-violet-500/20 text-violet-400">
                      {getSectionIcon(item.content)}
                    </div>
                    <h2 className="text-lg font-semibold bg-gradient-to-r from-violet-300 to-fuchsia-300 bg-clip-text text-transparent">
                      {item.content}
                    </h2>
                    <div className="flex-1 h-px bg-gradient-to-r from-violet-500/20 via-fuchsia-500/10 to-transparent" />
                  </div>
                )}
                
                {item.type === 'list-item' && (
                  <div className="flex items-start gap-3 mb-4 text-white/70 text-[15px] leading-relaxed pl-4">
                    <span className="w-1.5 h-1.5 rounded-full bg-violet-400/60 mt-2 flex-shrink-0" />
                    <span>{item.content}</span>
                  </div>
                )}
                
                {item.type === 'text' && (
                  <p className="text-white/60 text-[15px] leading-[1.85] mb-5 pl-6">
                    {item.content}
                  </p>
                )}
                
                {item.type === 'image' && item.imageUrl && (
                  <div className="mb-5 pl-6">
                    <p className="text-white/40 text-sm mb-3">{item.content}</p>
                    <img 
                      src={item.imageUrl} 
                      alt={item.content}
                      className="w-32 h-32 object-cover rounded-xl border border-white/10"
                    />
                  </div>
                )}
                
                {item.type === 'progress' && (
                  <div className="flex items-center gap-3 mb-4 pl-6">
                    <motion.div
                      animate={{ rotate: 360 }}
                      transition={{ duration: 2, repeat: Infinity, ease: "linear" }}
                      className="w-4 h-4 rounded-full border-2 border-violet-400/30 border-t-violet-400"
                    />
                    <span className="text-white/50 text-sm">{item.content}</span>
                  </div>
                )}

                {/* 美术风格概览卡片 */}
                {item.type === 'style-overview' && item.data && (
                  <div className="mt-4 mb-10">
                    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                      {/* 左侧：文字信息 */}
                      <div className="lg:col-span-2 space-y-5">
                        {/* 故事梗概部分 */}
                        {item.data.synopsis && (
                          <motion.div 
                            initial={{ opacity: 0, y: 10 }}
                            animate={{ opacity: 1, y: 0 }}
                            className="relative group"
                          >
                            <div className="absolute -inset-px rounded-2xl bg-gradient-to-br from-violet-500/20 via-fuchsia-500/10 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-500" />
                            <div className="relative bg-white/[0.02] backdrop-blur-sm border border-white/[0.06] rounded-2xl p-6 hover:border-white/[0.12] transition-all duration-300">
                              <div className="flex items-start justify-between mb-4">
                                <div className="flex-1">
                                  <h3 className="text-xl font-bold text-white mb-2">
                                    {item.data.synopsis.title || '无标题'}
                                  </h3>
                                  <div className="flex flex-wrap gap-2">
                                    {item.data.synopsis.genre && (
                                      <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium bg-gradient-to-r from-cyan-500/10 to-teal-500/10 text-cyan-300 border border-cyan-500/20">
                                        <Tag size={10} />
                                        {item.data.synopsis.genre}
                                      </span>
                                    )}
                                    {item.data.style?.mood && (
                                      <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium bg-gradient-to-r from-purple-500/10 to-pink-500/10 text-purple-300 border border-purple-500/20">
                                        <Sparkles size={10} />
                                        {item.data.style.mood}
                                      </span>
                                    )}
                                  </div>
                                </div>
                              </div>
                              
                              {item.data.synopsis.summary && (
                                <p className="text-white/60 text-sm leading-relaxed">
                                  {item.data.synopsis.summary}
                                </p>
                              )}
                            </div>
                          </motion.div>
                        )}

                        {/* 风格描述部分 */}
                        {item.data.style && (
                          <motion.div 
                            initial={{ opacity: 0, y: 10 }}
                            animate={{ opacity: 1, y: 0 }}
                            transition={{ delay: 0.1 }}
                            className="relative group"
                          >
                            <div className="absolute -inset-px rounded-2xl bg-gradient-to-br from-amber-500/20 via-orange-500/10 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-500" />
                            <div className="relative bg-white/[0.02] backdrop-blur-sm border border-white/[0.06] rounded-2xl p-6 hover:border-white/[0.12] transition-all duration-300">
                              <div className="flex items-center gap-3 mb-4">
                                <div className="p-1.5 rounded-lg bg-amber-500/10 border border-amber-500/20">
                                  <Palette size={14} className="text-amber-400" />
                                </div>
                                <div>
                                  <div className="text-xs text-white/40 mb-0.5">基础画风</div>
                                  <div className="text-base font-semibold text-white">
                                    {item.data.style.base_style || item.data.style.matched_style_name || '未指定'}
                                  </div>
                                </div>
                              </div>
                              
                              {item.data.style.style_keywords && item.data.style.style_keywords.length > 0 && (
                                <div className="flex flex-wrap gap-2 mb-4">
                                  {item.data.style.style_keywords.map((kw: string, idx: number) => (
                                    <span key={idx} className="px-2.5 py-1 rounded-lg text-xs bg-white/[0.03] text-white/60 border border-white/[0.06] hover:border-white/[0.12] transition-colors cursor-default">
                                      {kw}
                                    </span>
                                  ))}
                                </div>
                              )}
                              
                              {(item.data.style.detailed_prompt || item.data.style.detailed_description || item.data.style.matched_style_description) && (
                                <div className="text-white/50 text-xs leading-relaxed p-4 bg-black/20 rounded-xl border border-white/[0.04] font-mono">
                                  {item.data.style.detailed_prompt || item.data.style.detailed_description || item.data.style.matched_style_description}
                                </div>
                              )}
                            </div>
                          </motion.div>
                        )}
                      </div>

                      {/* 右侧：参考图 */}
                      <div className="lg:col-span-1">
                        {item.data.style?.matched_style_image ? (
                          <motion.div 
                            initial={{ opacity: 0, scale: 0.95 }}
                            animate={{ opacity: 1, scale: 1 }}
                            transition={{ delay: 0.2 }}
                            className="sticky top-8"
                          >
                            <div className="relative group rounded-2xl overflow-hidden">
                              <div className="absolute -inset-px rounded-2xl bg-gradient-to-br from-violet-500/30 to-fuchsia-500/30 opacity-0 group-hover:opacity-100 transition-opacity duration-500" />
                              <div className="relative rounded-2xl overflow-hidden border border-white/[0.08] bg-black/20">
                                <img 
                                  src={item.data.style.matched_style_image} 
                                  alt="风格参考"
                                  className="w-full h-auto object-cover transition-transform duration-500 group-hover:scale-105"
                                />
                                <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300 flex items-end p-4">
                                  <span className="text-white text-sm font-medium">风格参考图</span>
                                </div>
                              </div>
                            </div>
                          </motion.div>
                        ) : (
                          <div className="h-full min-h-[200px] rounded-2xl border border-white/[0.06] bg-white/[0.01] flex items-center justify-center text-white/20 text-sm">
                            暂无参考图
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                )}

                {/* 实体列表网格 */}
                {item.type === 'entity-grid' && item.data && (
                  <div className="space-y-10 mt-4 mb-10">
                    {/* 角色列表 */}
                    {item.data.characters && item.data.characters.length > 0 && (
                      <div>
                        <div className="flex items-center gap-2 mb-5">
                          <div className="p-1.5 rounded-lg bg-cyan-500/10 border border-cyan-500/20">
                            <User size={12} className="text-cyan-400" />
                          </div>
                          <h3 className="text-sm font-medium text-white/60">角色列表</h3>
                          <span className="text-xs text-white/30 px-2 py-0.5 rounded-md bg-white/[0.03]">
                            {item.data.characters.length}
                          </span>
                        </div>
                        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                          {item.data.characters.map((char: any, idx: number) => {
                            const name = char.elementCtx?.name || char.name || '未知角色';
                            const desc = char.elementCtx?.prompt || char.prompt || char.description || char.elementCtx?.tone || char.tone || '';
                            const gender = char.elementCtx?.gender || char.gender;
                            const age = char.elementCtx?.ageGroup || char.age_group;
                            
                            return (
                              <motion.div 
                                key={idx}
                                initial={{ opacity: 0, y: 10 }}
                                animate={{ opacity: 1, y: 0 }}
                                transition={{ delay: idx * 0.05 }}
                                className="group relative cursor-pointer"
                              >
                                <div className="absolute -inset-px rounded-xl bg-gradient-to-br from-cyan-500/20 to-teal-500/20 opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
                                <div className="relative bg-white/[0.02] border border-white/[0.06] group-hover:border-transparent rounded-xl p-4 transition-all duration-300 h-full flex flex-col">
                                  <div className="flex items-start justify-between mb-2.5">
                                    <h4 className="text-base font-medium text-white group-hover:text-cyan-300 transition-colors">
                                      {name}
                                    </h4>
                                    <div className="flex gap-1.5 flex-shrink-0">
                                      {gender && (
                                        <span className="text-[10px] px-1.5 py-0.5 bg-white/[0.04] rounded text-white/50 border border-white/[0.06]">
                                          {gender}
                                        </span>
                                      )}
                                      {age && (
                                        <span className="text-[10px] px-1.5 py-0.5 bg-white/[0.04] rounded text-white/50 border border-white/[0.06]">
                                          {age}
                                        </span>
                                      )}
                                    </div>
                                  </div>
                                  <p className="text-white/50 text-xs leading-relaxed line-clamp-3 flex-grow">
                                    {desc}
                                  </p>
                                </div>
                              </motion.div>
                            );
                          })}
                        </div>
                      </div>
                    )}

                    {/* 场景列表 */}
                    {item.data.scenes && item.data.scenes.length > 0 && (
                      <div>
                        <div className="flex items-center gap-2 mb-5">
                          <div className="p-1.5 rounded-lg bg-purple-500/10 border border-purple-500/20">
                            <MapPin size={12} className="text-purple-400" />
                          </div>
                          <h3 className="text-sm font-medium text-white/60">场景列表</h3>
                          <span className="text-xs text-white/30 px-2 py-0.5 rounded-md bg-white/[0.03]">
                            {item.data.scenes.length}
                          </span>
                        </div>
                        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                          {item.data.scenes.map((scene: any, idx: number) => {
                            const name = scene.elementCtx?.name || scene.name || '未知场景';
                            const desc = scene.elementCtx?.prompt || scene.prompt || scene.description || '';
                            const style = scene.elementCtx?.style || scene.style;
                            
                            return (
                              <motion.div 
                                key={idx}
                                initial={{ opacity: 0, y: 10 }}
                                animate={{ opacity: 1, y: 0 }}
                                transition={{ delay: idx * 0.05 }}
                                className="group relative cursor-pointer"
                              >
                                <div className="absolute -inset-px rounded-xl bg-gradient-to-br from-purple-500/20 to-pink-500/20 opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
                                <div className="relative bg-white/[0.02] border border-white/[0.06] group-hover:border-transparent rounded-xl p-4 transition-all duration-300 h-full flex flex-col">
                                  <h4 className="text-base font-medium text-white group-hover:text-purple-300 transition-colors mb-2.5">
                                    {name}
                                  </h4>
                                  <p className="text-white/50 text-xs leading-relaxed line-clamp-3 flex-grow mb-2">
                                    {desc}
                                  </p>
                                  {style && (
                                    <div className="mt-auto pt-2.5 border-t border-white/[0.04]">
                                      <span className="text-[10px] text-white/30">风格：{style}</span>
                                    </div>
                                  )}
                                </div>
                              </motion.div>
                            );
                          })}
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {/* 分镜场景卡片 */}
                {item.type === 'storyboard-scene' && item.sceneData && (
                  <motion.div 
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="mt-6 mb-8 group relative"
                  >
                    <div className="absolute -inset-px rounded-2xl bg-gradient-to-br from-violet-500/10 via-fuchsia-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-500" />
                    <div className="relative rounded-2xl bg-white/[0.02] border border-white/[0.06] group-hover:border-white/[0.1] overflow-hidden transition-all duration-300">
                      {/* 场景头部 */}
                      <div className="p-5 border-b border-white/[0.04] bg-gradient-to-r from-white/[0.02] to-transparent">
                        <div className="flex items-start justify-between gap-4">
                          <div>
                            <div className="flex items-center gap-3 mb-2">
                              <span className="px-2.5 py-1 rounded-lg text-[11px] font-bold tracking-wider bg-gradient-to-r from-violet-500/20 to-fuchsia-500/20 text-violet-300 border border-violet-500/30">
                                SCENE {item.sceneData.sceneId || item.sceneData.index}
                              </span>
                              <h3 className="text-base font-semibold text-white">
                                {item.content}
                              </h3>
                            </div>
                            
                            <div className="flex flex-wrap items-center gap-3 text-xs text-white/50 mt-3">
                              {item.sceneData.timeOfDay && (
                                <div className="flex items-center gap-1.5 px-2 py-1 rounded-md bg-white/[0.03] border border-white/[0.04]">
                                  <Clock size={11} className="text-amber-400/70" />
                                  <span>{item.sceneData.timeOfDay}</span>
                                </div>
                              )}
                              {item.sceneData.location && (
                                <div className="flex items-center gap-1.5 px-2 py-1 rounded-md bg-white/[0.03] border border-white/[0.04]">
                                  <MapPin size={11} className="text-emerald-400/70" />
                                  <span>{item.sceneData.location}</span>
                                </div>
                              )}
                              {item.sceneData.atmosphere && (
                                <div className="flex items-center gap-1.5 px-2 py-1 rounded-md bg-white/[0.03] border border-white/[0.04]">
                                  <Cloud size={11} className="text-sky-400/70" />
                                  <span>{item.sceneData.atmosphere}</span>
                                </div>
                              )}
                            </div>
                          </div>
                        </div>
                        
                        {item.sceneData.description && (
                          <p className="mt-4 text-sm text-white/60 leading-relaxed">
                            {item.sceneData.description}
                          </p>
                        )}
                      </div>

                      {/* 镜头列表 */}
                      <div className="p-5 space-y-5 bg-black/20">
                        {item.sceneData.shots?.map((shot: any, shotIdx: number) => (
                          <motion.div 
                            key={shotIdx}
                            initial={{ opacity: 0, x: -10 }}
                            animate={{ opacity: 1, x: 0 }}
                            transition={{ delay: shotIdx * 0.05 }}
                            className="relative pl-5 border-l-2 border-white/[0.06] hover:border-violet-500/30 transition-colors"
                          >
                            {/* 镜头标题行 */}
                            <div className="flex items-center gap-3 mb-2.5">
                              <span className="text-xs font-bold text-white/30 font-mono tracking-wider">
                                SHOT {shot.shotNumber || shotIdx + 1}
                              </span>
                              <div className="flex items-center gap-2 flex-wrap">
                                {shot.shotType && (
                                  <span className="text-[11px] font-medium text-violet-300 bg-violet-500/10 px-2 py-0.5 rounded-md border border-violet-500/20">
                                    {shot.shotType}
                                  </span>
                                )}
                                {shot.camera?.movement && shot.camera.movement !== '静止' && (
                                  <span className="flex items-center gap-1 text-[10px] text-white/50 bg-white/[0.03] border border-white/[0.06] px-2 py-0.5 rounded-md">
                                    <MonitorPlay size={10} />
                                    {shot.camera.movement}
                                  </span>
                                )}
                                {shot.camera?.angle && (
                                  <span className="flex items-center gap-1 text-[10px] text-white/50 bg-white/[0.03] border border-white/[0.06] px-2 py-0.5 rounded-md">
                                    <Eye size={10} />
                                    {shot.camera.angle}
                                  </span>
                                )}
                              </div>
                            </div>

                            {/* 画面描述 */}
                            <div className="flex gap-3 mb-3">
                              <div className="flex-shrink-0 mt-0.5 text-white/20">
                                <Camera size={14} />
                              </div>
                              <p className="text-sm text-white/70 leading-relaxed">
                                {shot.composition}
                              </p>
                            </div>

                            {/* 对白/旁白 */}
                            {shot.dialogues?.map((dialogue: any, dIdx: number) => (
                              <div key={dIdx} className="flex gap-3 mt-2.5 pl-0.5">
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
                                  <span className="text-violet-400/80 mr-2 text-xs font-medium uppercase tracking-wider">
                                    {dialogue.speaker || (dialogue.type === 'narration' ? '旁白' : '未知')}
                                  </span>
                                  <span className="text-white/70 italic leading-relaxed">"{dialogue.text}"</span>
                                </div>
                              </div>
                            ))}
                          </motion.div>
                        ))}
                      </div>
                    </div>
                  </motion.div>
                )}
              </motion.div>
            ))}
          </AnimatePresence>

          {/* 实时模式下的全局加载指示器 */}
          {isLiveMode && streamItems.length === 0 && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="flex items-center gap-3 mt-8"
            >
              <motion.div
                animate={{ rotate: 360 }}
                transition={{ duration: 2, repeat: Infinity, ease: "linear" }}
                className="w-5 h-5 rounded-full border-2 border-violet-400/30 border-t-violet-400"
              />
              <span className="text-white/40 text-sm">{currentStep || '正在初始化分析...'}</span>
            </motion.div>
          )}

          {/* 空状态 */}
          {!isLiveMode && streamItems.length === 0 && (
            <div className="text-center py-24">
              <div className="w-16 h-16 mx-auto mb-6 rounded-2xl bg-white/[0.02] border border-white/[0.06] flex items-center justify-center">
                <Film size={24} className="text-white/20" />
              </div>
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
            animate={{ height: isLogPanelExpanded ? 'auto' : 48, opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.25, ease: [0.25, 0.1, 0.25, 1] }}
            className="flex-shrink-0 border-t border-white/[0.06] bg-black/40 backdrop-blur-xl overflow-hidden relative z-10"
          >
            {/* 日志面板头部 */}
            <div 
              className="flex items-center justify-between px-5 py-3 cursor-pointer hover:bg-white/[0.02] transition-colors"
              onClick={() => setIsLogPanelExpanded(!isLogPanelExpanded)}
            >
              <div className="flex items-center gap-3">
                <div className="p-1.5 rounded-lg bg-emerald-500/10 border border-emerald-500/20">
                  <Terminal size={12} className="text-emerald-400" />
                </div>
                <span className="text-xs font-medium text-white/70">实时日志</span>
                <span className="text-[10px] text-white/30 px-2 py-0.5 bg-white/[0.03] rounded-md border border-white/[0.04]">
                  {logs.length} 条
                </span>
                {!isLogPanelExpanded && logs.length > 0 && (
                  <span className="text-[11px] text-white/30 ml-2 truncate max-w-[400px] font-mono">
                    {concatenatedLogText.slice(-80)}...
                  </span>
                )}
              </div>
              <div className="flex items-center gap-2">
                {isLogPanelExpanded && (
                  <>
                    {/* 显示模式切换 */}
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setLogDisplayMode(logDisplayMode === 'concat' ? 'list' : 'concat');
                      }}
                      className={`p-1.5 rounded-md transition-colors ${logDisplayMode === 'concat' ? 'text-emerald-400 bg-emerald-500/10' : 'text-white/30 hover:text-white/60 hover:bg-white/[0.03]'}`}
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
                        className="p-1.5 rounded-md text-white/30 hover:text-white/60 hover:bg-white/[0.03] transition-colors"
                        title="清空日志"
                      >
                        <Trash2 size={12} />
                      </button>
                    )}
                  </>
                )}
                <div className="p-1 text-white/30">
                  {isLogPanelExpanded ? (
                    <ChevronDown size={14} />
                  ) : (
                    <ChevronUp size={14} />
                  )}
                </div>
              </div>
            </div>

            {/* 日志内容区 */}
            {isLogPanelExpanded && (
              <div 
                ref={logScrollRef}
                className="h-36 overflow-y-auto px-5 pb-4 font-mono text-xs custom-scrollbar"
              >
                {logs.length === 0 ? (
                  <div className="flex items-center justify-center h-full text-white/20">
                    <span>等待日志输出...</span>
                  </div>
                ) : logDisplayMode === 'concat' ? (
                  /* 拼接模式 - 所有日志合并展示 */
                  <div className="text-white/60 leading-relaxed whitespace-pre-wrap break-all">
                    {concatenatedLogText}
                    <motion.span 
                      animate={{ opacity: [1, 0] }}
                      transition={{ duration: 0.8, repeat: Infinity }}
                      className="inline-block w-2 h-4 bg-emerald-400/80 ml-0.5 align-middle rounded-sm" 
                    />
                  </div>
                ) : (
                  /* 列表模式 - 每条日志单独展示 */
                  <div className="space-y-1">
                    {logs.map((log) => (
                      <div 
                        key={log.id} 
                        className="flex items-start gap-3 py-1 hover:bg-white/[0.02] px-2 -mx-2 rounded-md transition-colors"
                      >
                        <span className="text-white/20 flex-shrink-0 w-14 text-right">
                          {log.timestamp.toLocaleTimeString('zh-CN', { 
                            hour: '2-digit', 
                            minute: '2-digit', 
                            second: '2-digit' 
                          })}
                        </span>
                        <span className={`flex-shrink-0 w-10 font-medium ${
                          log.level === 'error' ? 'text-red-400' :
                          log.level === 'warning' || log.level === 'warn' ? 'text-amber-400' :
                          log.level === 'success' ? 'text-emerald-400' :
                          'text-violet-400/70'
                        }`}>
                          [{log.level.toUpperCase().slice(0, 4)}]
                        </span>
                        <span className="text-white/60 break-all leading-relaxed">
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

      {/* 底部操作栏 - 毛玻璃效果 */}
      <div className="flex-shrink-0 relative z-10">
        <div className="absolute inset-0 bg-gradient-to-t from-black/60 to-transparent backdrop-blur-xl" />
        <div className="relative border-t border-white/[0.06]">
          <div className="max-w-5xl mx-auto px-8 py-4">
            <div className="flex items-center justify-between">
              {/* 左侧配置 */}
              <div className="flex items-center gap-8 text-xs">
                <div className="flex items-center gap-2.5">
                  <span className="text-white/30 font-medium">模型</span>
                  <select 
                    disabled={isLiveMode}
                    className="bg-white/[0.03] text-white/70 outline-none cursor-pointer disabled:opacity-40 px-3 py-1.5 rounded-lg border border-white/[0.06] hover:border-white/[0.12] transition-colors appearance-none pr-8"
                    style={{ backgroundImage: "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 24 24' stroke='%23ffffff40'%3E%3Cpath stroke-linecap='round' stroke-linejoin='round' stroke-width='2' d='M19 9l-7 7-7-7'%3E%3C/path%3E%3C/svg%3E\")", backgroundRepeat: "no-repeat", backgroundPosition: "right 0.5rem center", backgroundSize: "1rem" }}
                  >
                    <option>智能选择</option>
                  </select>
                </div>
                <div className="flex items-center gap-2.5">
                  <span className="text-white/30 font-medium">画面比例</span>
                  <select 
                    disabled={isLiveMode}
                    className="bg-white/[0.03] text-white/70 outline-none cursor-pointer disabled:opacity-40 px-3 py-1.5 rounded-lg border border-white/[0.06] hover:border-white/[0.12] transition-colors appearance-none pr-8"
                    style={{ backgroundImage: "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 24 24' stroke='%23ffffff40'%3E%3Cpath stroke-linecap='round' stroke-linejoin='round' stroke-width='2' d='M19 9l-7 7-7-7'%3E%3C/path%3E%3C/svg%3E\")", backgroundRepeat: "no-repeat", backgroundPosition: "right 0.5rem center", backgroundSize: "1rem" }}
                  >
                    <option>9:16</option>
                  </select>
                </div>
              </div>

              {/* 右侧按钮 */}
              <div className="flex items-center gap-4">
                {importError && (
                  <span className="text-xs text-red-400 bg-red-500/10 px-3 py-1.5 rounded-lg border border-red-500/20">
                    {importError}
                  </span>
                )}
                <motion.button
                  onClick={handleImportAndNavigate}
                  disabled={!isCompleted || isLiveMode || isImporting}
                  whileHover={{ scale: isCompleted && !isLiveMode ? 1.02 : 1 }}
                  whileTap={{ scale: isCompleted && !isLiveMode ? 0.98 : 1 }}
                  className={`
                    relative px-6 py-2.5 rounded-xl text-sm font-semibold transition-all duration-300 flex items-center gap-2.5 overflow-hidden
                    ${isCompleted && !isLiveMode && !isImporting
                      ? 'bg-gradient-to-r from-violet-500 to-fuchsia-500 text-white shadow-lg shadow-violet-500/25 hover:shadow-violet-500/40 cursor-pointer'
                      : 'bg-white/[0.04] text-white/30 cursor-not-allowed border border-white/[0.06]'
                    }
                  `}
                >
                  {isCompleted && !isLiveMode && !isImporting && (
                    <div className="absolute inset-0 bg-gradient-to-r from-violet-400/0 via-white/20 to-violet-400/0 translate-x-[-100%] group-hover:translate-x-[100%] transition-transform duration-700" />
                  )}
                  {isImporting ? (
                    <>
                      <Loader2 size={15} className="animate-spin" />
                      <span>导入中...</span>
                    </>
                  ) : (
                    <>
                      <Play size={15} className={isCompleted && !isLiveMode ? 'fill-current' : ''} />
                      <span>查看视频</span>
                    </>
                  )}
                </motion.button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
