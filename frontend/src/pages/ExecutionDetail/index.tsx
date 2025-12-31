/**
 * 执行记录详情页面
 * 
 * 极简风格的流式输出展示
 */
import React, { useState, useEffect, useCallback, useRef } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { ArrowLeft, Play, Loader2 } from 'lucide-react';
import { api } from '@/services/api';
import type { 
  ExecutionRecordDetail, 
  CharacterEntity, 
  SceneEntity, 
  ArtStyleResult,
  NovelAnalysisResult 
} from '@/types/novelAnalyzer';

// ========== 流式内容项类型 ==========
interface StreamItem {
  id: string;
  type: 'section-title' | 'text' | 'list-item' | 'image';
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
  const [isLiveMode, setIsLiveMode] = useState(!!taskIdFromUrl);
  const [streamItems, setStreamItems] = useState<StreamItem[]>([]);
  const [currentStep, setCurrentStep] = useState('');
  const [progress, setProgress] = useState(0);
  const [isCompleted, setIsCompleted] = useState(false);
  
  const scrollRef = useRef<HTMLDivElement>(null);
  const hasAddedStyleTitle = useRef(false);
  const hasAddedEntityTitle = useRef(false);
  const addedCharacters = useRef<Set<string>>(new Set());
  const addedScenes = useRef<Set<string>>(new Set());

  // 添加流式内容项
  const addStreamItem = useCallback((item: StreamItem) => {
    setStreamItems(prev => {
      // 避免重复添加
      if (prev.find(p => p.id === item.id)) return prev;
      return [...prev, item];
    });
    // 自动滚动
    setTimeout(() => {
      scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' });
    }, 50);
  }, []);

  // 从结果构建流式内容（用于查看模式或完成后）
  const buildStreamItemsFromResult = useCallback((result: NovelAnalysisResult | null, detailData: ExecutionRecordDetail | null) => {
    const items: StreamItem[] = [];
    
    // 获取风格数据
    const artStyle = result?.art_style || detailData?.phase_results?.phase1_style as ArtStyleResult;
    if (artStyle) {
      items.push({ id: 'style-title', type: 'section-title', content: '美术风格' });
      items.push({ id: 'style-base', type: 'list-item', content: `基础画风风格词：${artStyle.base_style || '未识别'}` });
      if (artStyle.detailed_prompt) {
        items.push({ id: 'style-desc', type: 'text', content: artStyle.detailed_prompt });
      }
    }
    
    // 获取实体数据
    const entities = result?.entities || detailData?.phase_results?.phase2_entities;
    if (entities) {
      const characters: CharacterEntity[] = entities.characters || [];
      const scenes: SceneEntity[] = entities.scenes || [];
      
      if (characters.length > 0 || scenes.length > 0) {
        items.push({ id: 'entity-title', type: 'section-title', content: '主体列表' });
        
        characters.forEach((char, i) => {
          const name = char.elementCtx?.name || '未知角色';
          const desc = char.elementCtx?.prompt || '';
          items.push({ 
            id: `char-${i}`, 
            type: 'list-item', 
            content: `${name}：${desc}` 
          });
        });
        
        scenes.forEach((scene, i) => {
          const name = scene.elementCtx?.name || '未知场景';
          const desc = scene.elementCtx?.prompt || '';
          items.push({ 
            id: `scene-${i}`, 
            type: 'list-item', 
            content: `${name}：${desc}` 
          });
        });
      }
    }
    
    return items;
  }, []);

  // 加载详情（查看模式）
  const loadDetail = useCallback(async () => {
    if (!executionId || isLiveMode) return;

    setIsLoading(true);
    setError('');
    try {
      const response = await api.getCheckpointDetail(executionId);
      if (response.success && response.data) {
        setDetail(response.data);
        setIsCompleted(response.data.is_completed);
        // 构建流式内容
        const items = buildStreamItemsFromResult(null, response.data);
        setStreamItems(items);
      } else {
        setError(response.message || '加载失败');
      }
    } catch (err) {
      setError((err as Error).message || '加载失败');
    } finally {
      setIsLoading(false);
    }
  }, [executionId, isLiveMode, buildStreamItemsFromResult]);

  // 订阅实时任务进度
  useEffect(() => {
    if (!taskIdFromUrl || !isLiveMode) return;

    setIsLoading(false);
    hasAddedStyleTitle.current = false;
    hasAddedEntityTitle.current = false;
    addedCharacters.current.clear();
    addedScenes.current.clear();
    
    const eventSource = api.subscribeNovelAnalysisProgress(taskIdFromUrl, {
      onProgress: (data) => {
        setProgress(data.progress);
        setCurrentStep(data.current_step);
        
        const step = data.current_step.toLowerCase();
        
        // 根据进度动态添加内容
        if ((step.includes('phase1') || step.includes('风格') || step.includes('梗概')) && !hasAddedStyleTitle.current) {
          hasAddedStyleTitle.current = true;
          addStreamItem({ id: 'style-title', type: 'section-title', content: '美术风格' });
        }
        
        if ((step.includes('phase2') || step.includes('实体') || step.includes('角色')) && !hasAddedEntityTitle.current) {
          hasAddedEntityTitle.current = true;
          addStreamItem({ id: 'entity-title', type: 'section-title', content: '主体列表' });
        }
      },
      onLog: (message) => {
        // 解析日志中的有用信息并流式输出
        if (message.includes('风格:') || message.includes('base_style')) {
          const match = message.match(/[：:]\s*(.+)/);
          if (match) {
            addStreamItem({ id: `style-info-${Date.now()}`, type: 'list-item', content: `基础画风风格词：${match[1]}` });
          }
        }
      },
      onComplete: (result) => {
        console.log('Analysis Complete:', result);
        setLiveResult(result);
        setIsLiveMode(false);
        setIsCompleted(true);
        
        // 用完整结果替换流式内容
        const items = buildStreamItemsFromResult(result, null);
        setStreamItems(items);
        
        eventSource.close();
      },
      onError: (err) => {
        console.error('Analysis Error:', err);
        setError(err);
        setIsLiveMode(false);
        eventSource.close();
      }
    });
    
    return () => {
      eventSource.close();
    };
  }, [taskIdFromUrl, isLiveMode, addStreamItem, buildStreamItemsFromResult]);

  // 加载详情
  useEffect(() => {
    if (!isLiveMode) {
      loadDetail();
    }
  }, [loadDetail, isLiveMode]);

  // 获取故事标题
  const getStoryTitle = () => {
    if (liveResult?.synopsis?.title) return liveResult.synopsis.title;
    const highlight = detail?.phase_results?.phase1_highlight;
    if (highlight?.synopsis?.title) return highlight.synopsis.title;
    return getFileName(detail?.source_file);
  };

  // Loading 状态
  if (isLoading && !isLiveMode) {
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
  if (error && !isLiveMode && !detail && !liveResult) {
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
                {isLiveMode ? '正在分析...' : getStoryTitle()}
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
                transition={{ duration: 0.3, delay: index * 0.02 }}
              >
                {item.type === 'section-title' && (
                  <h2 className="flex items-center gap-2 text-cyan-400 text-base font-medium mt-10 mb-5 first:mt-0">
                    <span className="w-5 h-5 rounded flex items-center justify-center text-cyan-400/60">
                      {item.content === '美术风格' ? '✎' : '◉'}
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
              </motion.div>
            ))}
          </AnimatePresence>

          {/* 实时模式下的加载指示器 */}
          {isLiveMode && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="flex items-center gap-2 mt-6 text-white/30 text-sm"
            >
              <div className="w-1.5 h-1.5 rounded-full bg-cyan-400/60 animate-pulse" />
              <span>{currentStep || '正在分析...'}</span>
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
