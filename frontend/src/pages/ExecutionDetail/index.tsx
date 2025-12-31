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
import { ArrowLeft, Play, Loader2 } from 'lucide-react';
import { api } from '@/services/api';
import type { 
  ExecutionRecordDetail, 
  NovelAnalysisResult 
} from '@/types/novelAnalyzer';

// ========== 流式内容项类型 ==========
interface StreamItem {
  id: string;
  type: 'section-title' | 'text' | 'list-item' | 'image' | 'progress';
  content: string;
  subContent?: string;
  imageUrl?: string;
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
  
  // 流式输出状态
  const [isLiveMode, setIsLiveMode] = useState(false);
  const [activeTaskId, setActiveTaskId] = useState<string | null>(taskIdFromUrl);
  const [streamItems, setStreamItems] = useState<StreamItem[]>([]);
  const [currentStep, setCurrentStep] = useState('');
  const [progress, setProgress] = useState(0);
  const [isCompleted, setIsCompleted] = useState(false);
  const [storyTitle, setStoryTitle] = useState<string>('');
  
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

  // 从检查点构建流式内容
  const buildStreamItemsFromCheckpoint = useCallback((checkpointData: ExecutionRecordDetail) => {
    const items: StreamItem[] = [];
    const phaseResults = checkpointData.phase_results as Record<string, any> || {};
    
    console.log('[DEBUG] Building from checkpoint:', phaseResults);
    
    // Phase 1: 风格和梗概
    const phase1 = phaseResults.phase1 || {};
    const highlightData = phase1.phase1_highlight || {};
    const styleData = phase1.phase1_style || {};
    
    // 梗概数据
    const synopsis = highlightData.analysis?.synopsis || highlightData.synopsis;
    if (synopsis) {
      items.push({ id: 'style-title', type: 'section-title', content: '美术风格' });
      
      if (synopsis.title) {
        items.push({ id: 'synopsis-title', type: 'list-item', content: `故事标题：${synopsis.title}` });
      }
      if (synopsis.genre) {
        items.push({ id: 'synopsis-genre', type: 'list-item', content: `类型：${synopsis.genre}` });
      }
      if (synopsis.summary) {
        items.push({ id: 'synopsis-summary', type: 'text', content: synopsis.summary });
      }
    }
    
    // 风格数据 - 从 result 或 style_prompt 获取
    const styleResult = styleData.result || styleData.style_prompt || {};
    if (styleResult.base_style || styleResult.matched_style_name) {
      if (!synopsis) {
        items.push({ id: 'style-title', type: 'section-title', content: '美术风格' });
      }
      
      const baseStyle = styleResult.base_style || styleResult.matched_style_name;
      items.push({ id: 'style-base', type: 'list-item', content: `基础画风：${baseStyle}` });
      
      const description = styleResult.detailed_description || styleResult.matched_style_description;
      if (description) {
        items.push({ id: 'style-desc', type: 'text', content: description });
      }
      
      // 风格图片
      if (styleResult.matched_style_image) {
        items.push({ id: 'style-image', type: 'image', content: '风格参考图', imageUrl: styleResult.matched_style_image });
      }
      
      const analysis = styleData.analysis || styleResult.analysis_data || {};
      if (analysis.mood && analysis.mood !== '未知') {
        items.push({ id: 'style-mood', type: 'list-item', content: `氛围：${analysis.mood}` });
      }
    }
    
    // Phase 2: 实体
    const phase2 = phaseResults.phase2 || {};
    const entityData = phase2.phase2_entity || {};
    
    // 直接从 phase2_entity 获取 characters 和 scenes
    const characters = entityData.characters || entityData.characters_json?.data || [];
    const scenes = entityData.scenes || entityData.scenes_json?.data || [];
    
    if (characters.length > 0 || scenes.length > 0) {
      items.push({ id: 'entity-title', type: 'section-title', content: '主体列表' });
      
      characters.forEach((char: any, i: number) => {
        const name = char.elementCtx?.name || char.name || '未知角色';
        const desc = char.elementCtx?.prompt || char.description || char.elementCtx?.tone || '';
        items.push({ 
          id: `char-${i}`, 
          type: 'list-item', 
          content: `角色 · ${name}${desc ? `：${desc.slice(0, 100)}${desc.length > 100 ? '...' : ''}` : ''}` 
        });
      });
      
      scenes.forEach((scene: any, i: number) => {
        const name = scene.elementCtx?.name || scene.name || '未知场景';
        const desc = scene.elementCtx?.prompt || scene.description || '';
        items.push({ 
          id: `scene-${i}`, 
          type: 'list-item', 
          content: `场景 · ${name}${desc ? `：${desc.slice(0, 100)}${desc.length > 100 ? '...' : ''}` : ''}` 
        });
      });
    }
    
    // Phase 4: 分镜
    const phase4 = phaseResults.phase4 || {};
    const storyboardData = phase4.phase4_storyboard || {};
    if (storyboardData.success && storyboardData.storyboard) {
      items.push({ id: 'storyboard-title', type: 'section-title', content: '分镜剧本' });
      const sceneCount = storyboardData.storyboard.storyboard?.scenes?.length || 0;
      items.push({ id: 'storyboard-info', type: 'list-item', content: `已生成 ${sceneCount} 个场景的分镜` });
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
          removeProgressItem('style-progress');
          
          if (result.title) {
            setStoryTitle(result.title);
            addStreamItem({ id: 'synopsis-title', type: 'list-item', content: `故事标题：${result.title}` });
          }
          if (result.genre) {
            addStreamItem({ id: 'synopsis-genre', type: 'list-item', content: `类型：${result.genre}` });
          }
          if (result.summary) {
            addStreamItem({ id: 'synopsis-summary', type: 'text', content: result.summary });
          }
        }
        
        // 处理风格结果
        if (phase === 'style') {
          removeProgressItem('style-progress');
          
          if (result.base_style) {
            addStreamItem({ id: 'style-base', type: 'list-item', content: `基础画风：${result.base_style}` });
          }
          if (result.style_keywords && Array.isArray(result.style_keywords) && result.style_keywords.length > 0) {
            addStreamItem({ id: 'style-keywords', type: 'list-item', content: `风格关键词：${result.style_keywords.join('、')}` });
          }
          if (result.detailed_prompt) {
            addStreamItem({ id: 'style-prompt', type: 'text', content: result.detailed_prompt });
          }
          if (result.mood) {
            addStreamItem({ id: 'style-mood', type: 'list-item', content: `氛围：${result.mood}` });
          }
        }
        
        // 处理实体结果
        if (phase === 'entities') {
          removeProgressItem('entity-progress');
          
          if (result.characters && Array.isArray(result.characters)) {
            result.characters.forEach((char: any, i: number) => {
              const charId = `char-${i}`;
              const name = char.elementCtx?.name || char.name || '未知角色';
              const desc = char.elementCtx?.prompt || char.description || char.elementCtx?.tone || '';
              addStreamItem({ 
                id: charId, 
                type: 'list-item', 
                content: `角色 · ${name}${desc ? `：${desc.slice(0, 100)}` : ''}` 
              });
            });
          }
          
          if (result.scenes && Array.isArray(result.scenes)) {
            result.scenes.forEach((scene: any, i: number) => {
              const sceneId = `scene-${i}`;
              const name = scene.elementCtx?.name || scene.name || '未知场景';
              const desc = scene.elementCtx?.prompt || scene.description || '';
              addStreamItem({ 
                id: sceneId, 
                type: 'list-item', 
                content: `场景 · ${name}${desc ? `：${desc.slice(0, 100)}` : ''}` 
              });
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
  }, [addStreamItem, removeProgressItem]);

  // 初始化：检查任务状态并决定模式
  useEffect(() => {
    const initialize = async () => {
      setIsLoading(true);
      setError('');
      addedItems.current.clear();
      setStreamItems([]);
      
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
      {/* 顶部导航 */}
      <header className="flex-shrink-0 border-b border-white/[0.04]">
        <div className="max-w-4xl mx-auto px-8 py-5">
          <div className="flex items-center gap-4">
            <button
              onClick={() => navigate('/')}
              className="p-1.5 -ml-1.5 text-white/30 hover:text-white/60 transition-colors"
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
            <button
              disabled={!isCompleted || isLiveMode}
              className="px-5 py-2 bg-white text-black text-sm font-medium rounded-lg transition-all 
                       disabled:bg-white/10 disabled:text-white/30 disabled:cursor-not-allowed
                       hover:bg-white/90 flex items-center gap-2"
            >
              <Play size={14} className={isCompleted ? 'fill-current' : ''} />
              查看视频
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
