/**
 * 小说分析页面
 * 
 * 完整的小说分析流程：
 * - 输入小说内容（文件选择/文本粘贴）
 * - 实时进度展示
 * - 分析结果查看
 */
import React, { useState, useRef, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '@/services/api';
import type { 
  NovelAnalysisResult, 
  PhasesState,
  HighlightItem,
  CharacterEntity,
  SceneEntity,
  ShotItem,
} from '@/types/novelAnalyzer';

// ========== 页面状态类型 ==========
type PageState = 'input' | 'progress' | 'result' | 'error';

// ========== 主页面组件 ==========
const NovelAnalyzerPage: React.FC = () => {
  const navigate = useNavigate();
  const [pageState, setPageState] = useState<PageState>('input');
  const [taskId, setTaskId] = useState<string>('');
  const [result, setResult] = useState<NovelAnalysisResult | null>(null);
  const [error, setError] = useState<string>('');

  const handleAnalysisStart = (id: string) => {
    setTaskId(id);
    setPageState('progress');
  };

  const handleComplete = (analysisResult: NovelAnalysisResult) => {
    setResult(analysisResult);
    setPageState('result');
  };

  const handleError = (err: string) => {
    setError(err);
    setPageState('error');
  };

  const handleReset = () => {
    setTaskId('');
    setResult(null);
    setError('');
    setPageState('input');
  };

  return (
    <div className="novel-analyzer-page min-h-screen bg-gradient-to-br from-slate-900 via-purple-900 to-slate-900">
      {/* Header */}
      <header className="bg-black/30 backdrop-blur-sm border-b border-white/10">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <button
              onClick={() => navigate('/')}
              className="text-white/60 hover:text-white transition-colors"
            >
              ← 返回首页
            </button>
            <h1 className="text-2xl font-bold bg-gradient-to-r from-cyan-400 to-purple-400 bg-clip-text text-transparent">
              📚 小说智能分析
            </h1>
          </div>
          {pageState !== 'input' && (
            <button
              onClick={handleReset}
              className="px-4 py-2 bg-white/10 hover:bg-white/20 text-white rounded-lg transition-all"
            >
              重新开始
            </button>
          )}
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        {pageState === 'input' && (
          <NovelInputPanel onAnalysisStart={handleAnalysisStart} />
        )}
        
        {pageState === 'progress' && (
          <AnalysisProgressPanel
            taskId={taskId}
            onComplete={handleComplete}
            onError={handleError}
          />
        )}
        
        {pageState === 'result' && result && (
          <ResultViewerPanel result={result} onReset={handleReset} />
        )}
        
        {pageState === 'error' && (
          <ErrorPanel error={error} onReset={handleReset} />
        )}
      </main>
    </div>
  );
};

// ========== 小说输入面板 ==========
interface NovelInputPanelProps {
  onAnalysisStart: (taskId: string) => void;
}

const NovelInputPanel: React.FC<NovelInputPanelProps> = ({ onAnalysisStart }) => {
  const [content, setContent] = useState('');
  const [fileName, setFileName] = useState('');
  const [loading, setLoading] = useState(false);
  const [enableStoryboard, setEnableStoryboard] = useState(true);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    
    setFileName(file.name);
    const text = await file.text();
    setContent(text);
  };

  const handleSubmit = async () => {
    if (!content.trim()) {
      alert('请输入或选择小说内容');
      return;
    }
    
    setLoading(true);
    try {
      const response = await api.runNovelAnalysis({
        content,
        enable_storyboard: enableStoryboard,
      });
      
      if (response.success && response.task_id) {
        onAnalysisStart(response.task_id);
      } else {
        alert(response.message || '提交失败');
      }
    } catch (error) {
      alert('提交失败: ' + (error as Error).message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* 标题区域 */}
      <div className="text-center mb-8">
        <h2 className="text-3xl font-bold text-white mb-3">开始分析您的小说</h2>
        <p className="text-white/60 max-w-2xl mx-auto">
          上传或粘贴小说内容，AI 将自动提取故事梗概、美术风格、角色场景，并生成分镜脚本
        </p>
      </div>

      <div className="grid lg:grid-cols-3 gap-6">
        {/* 左侧：文件上传区 */}
        <div className="lg:col-span-1">
          <div 
            className="h-64 border-2 border-dashed border-white/20 rounded-2xl bg-white/5 hover:bg-white/10 hover:border-cyan-400/50 transition-all cursor-pointer flex flex-col items-center justify-center"
            onClick={() => fileInputRef.current?.click()}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".txt,.md"
              onChange={handleFileSelect}
              className="hidden"
            />
            <div className="text-5xl mb-4">📄</div>
            <div className="text-white font-medium mb-2">
              {fileName || '点击选择文件'}
            </div>
            <div className="text-white/40 text-sm">
              支持 .txt, .md 格式
            </div>
          </div>

          {/* 选项区 */}
          <div className="mt-6 p-4 bg-white/5 rounded-xl border border-white/10">
            <label className="flex items-center gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={enableStoryboard}
                onChange={(e) => setEnableStoryboard(e.target.checked)}
                className="w-5 h-5 rounded bg-white/10 border-white/20 text-cyan-400 focus:ring-cyan-400/50"
              />
              <div>
                <div className="text-white font-medium">生成分镜脚本</div>
                <div className="text-white/40 text-sm">Phase 4: 根据内容生成详细分镜</div>
              </div>
            </label>
          </div>
        </div>

        {/* 右侧：文本输入区 */}
        <div className="lg:col-span-2">
          <div className="relative h-96">
            <textarea
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="在此粘贴小说内容..."
              className="w-full h-full p-6 bg-black/30 border border-white/10 rounded-2xl text-white placeholder-white/30 resize-none focus:outline-none focus:border-cyan-400/50 focus:ring-2 focus:ring-cyan-400/20 transition-all font-mono text-sm"
            />
            <div className="absolute bottom-4 right-4 flex items-center gap-4">
              <span className="text-white/40 text-sm">
                {content.length.toLocaleString()} 字符
              </span>
              {content.length > 0 && (
                <button
                  onClick={() => setContent('')}
                  className="text-white/40 hover:text-white text-sm"
                >
                  清空
                </button>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* 提交按钮 */}
      <div className="flex justify-center pt-4">
        <button
          onClick={handleSubmit}
          disabled={loading || !content.trim()}
          className="px-12 py-4 bg-gradient-to-r from-cyan-500 to-purple-500 hover:from-cyan-400 hover:to-purple-400 disabled:from-gray-600 disabled:to-gray-600 disabled:cursor-not-allowed text-white font-bold text-lg rounded-xl shadow-lg shadow-purple-500/25 transition-all transform hover:scale-105 disabled:scale-100"
        >
          {loading ? (
            <span className="flex items-center gap-2">
              <span className="animate-spin">⏳</span> 提交中...
            </span>
          ) : (
            <span>🚀 开始智能分析</span>
          )}
        </button>
      </div>

      {/* 分析流程说明 */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mt-8">
        {[
          { phase: 'Phase 1', title: '梗概 + 风格', desc: '并行分析故事和画风', icon: '🌟' },
          { phase: 'Phase 2', title: '实体提取', desc: '识别角色与场景', icon: '👥' },
          { phase: 'Phase 3', title: '结果聚合', desc: '整合分析数据', icon: '📦' },
          { phase: 'Phase 4', title: '分镜生成', desc: '生成镜头脚本', icon: '🎬' },
        ].map((item, i) => (
          <div key={i} className="p-4 bg-white/5 rounded-xl border border-white/10 text-center">
            <div className="text-3xl mb-2">{item.icon}</div>
            <div className="text-cyan-400 text-xs font-medium mb-1">{item.phase}</div>
            <div className="text-white font-medium mb-1">{item.title}</div>
            <div className="text-white/40 text-xs">{item.desc}</div>
          </div>
        ))}
      </div>
    </div>
  );
};

// ========== 分析进度面板 ==========
interface AnalysisProgressPanelProps {
  taskId: string;
  onComplete: (result: NovelAnalysisResult) => void;
  onError: (error: string) => void;
}

const AnalysisProgressPanel: React.FC<AnalysisProgressPanelProps> = ({ 
  taskId, 
  onComplete, 
  onError 
}) => {
  const [progress, setProgress] = useState(0);
  const [currentStep, setCurrentStep] = useState('准备中...');
  const [logs, setLogs] = useState<string[]>([]);
  const [phases, setPhases] = useState<PhasesState>({
    phase1: 'pending',
    phase2: 'pending',
    phase3: 'pending',
    phase4: 'pending',
  });
  const logContainerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const eventSource = api.subscribeNovelAnalysisProgress(taskId, {
      onProgress: (data) => {
        setProgress(data.progress);
        setCurrentStep(data.current_step);
        
        // 更新阶段状态
        const step = data.current_step.toLowerCase();
        if (step.includes('phase1') || step.includes('phase 1') || step.includes('梗概') || step.includes('风格')) {
          setPhases(p => ({ ...p, phase1: 'running' }));
        } else if (step.includes('phase2') || step.includes('phase 2') || step.includes('实体')) {
          setPhases(p => ({ ...p, phase1: 'completed', phase2: 'running' }));
        } else if (step.includes('phase3') || step.includes('phase 3') || step.includes('聚合')) {
          setPhases(p => ({ ...p, phase2: 'completed', phase3: 'running' }));
        } else if (step.includes('phase4') || step.includes('phase 4') || step.includes('分镜')) {
          setPhases(p => ({ ...p, phase3: 'completed', phase4: 'running' }));
        }
        
        // 添加日志
        const time = new Date().toLocaleTimeString();
        setLogs(prev => [...prev, `[${time}] ${data.current_step}`]);
      },
      onLog: (message, level) => {
        const time = new Date().toLocaleTimeString();
        const prefix = level === 'stream' ? '' : `[${time}] `;
        setLogs(prev => {
          // 流式输出合并到最后一行
          if (level === 'stream' && prev.length > 0) {
            const newLogs = [...prev];
            newLogs[newLogs.length - 1] += message;
            return newLogs;
          }
          return [...prev, `${prefix}${message}`];
        });
      },
      onComplete: (data) => {
        setProgress(100);
        setPhases({
          phase1: 'completed',
          phase2: 'completed',
          phase3: 'completed',
          phase4: 'completed',
        });
        onComplete(data);
      },
      onError: (error) => {
        onError(error);
      },
    });

    return () => {
      eventSource.close();
    };
  }, [taskId, onComplete, onError]);

  // 日志自动滚动
  useEffect(() => {
    if (logContainerRef.current) {
      logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
    }
  }, [logs]);

  const phaseLabels = [
    { key: 'phase1', label: '梗概 + 风格分析', icon: '🌟' },
    { key: 'phase2', label: '实体提取', icon: '👥' },
    { key: 'phase3', label: '结果聚合', icon: '📦' },
    { key: 'phase4', label: '分镜生成', icon: '🎬' },
  ];

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      {/* 标题 */}
      <div className="text-center">
        <h2 className="text-3xl font-bold text-white mb-3">🔄 分析进行中</h2>
        <p className="text-white/60">请稍候，AI 正在分析您的小说内容...</p>
      </div>

      {/* 总进度条 */}
      <div className="bg-black/30 rounded-2xl p-6 border border-white/10">
        <div className="flex items-center justify-between mb-3">
          <span className="text-white font-medium">总体进度</span>
          <span className="text-cyan-400 font-bold text-xl">{progress}%</span>
        </div>
        <div className="h-4 bg-white/10 rounded-full overflow-hidden">
          <div 
            className="h-full bg-gradient-to-r from-cyan-500 to-purple-500 rounded-full transition-all duration-500 ease-out"
            style={{ width: `${progress}%` }}
          />
        </div>
        <div className="mt-3 text-white/60 text-sm truncate">{currentStep}</div>
      </div>

      {/* 阶段指示器 */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {phaseLabels.map(({ key, label, icon }) => {
          const status = phases[key as keyof PhasesState];
          return (
            <div 
              key={key}
              className={`p-4 rounded-xl border transition-all ${
                status === 'completed' 
                  ? 'bg-green-500/20 border-green-500/50' 
                  : status === 'running'
                  ? 'bg-cyan-500/20 border-cyan-500/50 animate-pulse'
                  : 'bg-white/5 border-white/10'
              }`}
            >
              <div className="flex items-center gap-3">
                <div className="text-2xl">
                  {status === 'completed' ? '✅' : status === 'running' ? '🔄' : '⏳'}
                </div>
                <div>
                  <div className="text-white font-medium text-sm">{icon} {label}</div>
                  <div className={`text-xs ${
                    status === 'completed' ? 'text-green-400' : 
                    status === 'running' ? 'text-cyan-400' : 'text-white/40'
                  }`}>
                    {status === 'completed' ? '已完成' : status === 'running' ? '进行中...' : '等待中'}
                  </div>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* 日志区域 */}
      <div className="bg-black/30 rounded-2xl border border-white/10 overflow-hidden">
        <div className="px-6 py-4 border-b border-white/10 flex items-center gap-2">
          <span className="text-lg">📝</span>
          <span className="text-white font-medium">运行日志</span>
        </div>
        <div 
          ref={logContainerRef}
          className="h-64 overflow-y-auto p-4 font-mono text-sm"
        >
          {logs.map((log, i) => (
            <div key={i} className="text-white/70 py-0.5 break-all">
              {log}
            </div>
          ))}
          {logs.length === 0 && (
            <div className="text-white/40 text-center py-8">
              等待日志输出...
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

// ========== 结果展示面板 ==========
interface ResultViewerPanelProps {
  result: NovelAnalysisResult;
  onReset: () => void;
}

const ResultViewerPanel: React.FC<ResultViewerPanelProps> = ({ result, onReset }) => {
  const [activeTab, setActiveTab] = useState<string>('overview');

  const tabs = [
    { key: 'overview', label: '概览', icon: '📊' },
    { key: 'synopsis', label: '梗概', icon: '📋' },
    { key: 'style', label: '美术风格', icon: '🎨' },
    { key: 'entities', label: '角色场景', icon: '👥' },
    { key: 'storyboard', label: '分镜', icon: '🎬' },
    { key: 'raw', label: '原始JSON', icon: '📄' },
  ];

  return (
    <div className="space-y-6">
      {/* 标题区域 */}
      <div className="text-center">
        <h2 className="text-3xl font-bold text-white mb-3">✅ 分析完成</h2>
        <p className="text-white/60">
          {result.synopsis?.title || '小说分析结果'}
        </p>
      </div>

      {/* Tab 导航 */}
      <div className="flex flex-wrap justify-center gap-2">
        {tabs.map(tab => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            className={`px-4 py-2 rounded-lg font-medium transition-all ${
              activeTab === tab.key
                ? 'bg-gradient-to-r from-cyan-500 to-purple-500 text-white'
                : 'bg-white/5 text-white/60 hover:bg-white/10 hover:text-white'
            }`}
          >
            {tab.icon} {tab.label}
          </button>
        ))}
      </div>

      {/* Tab 内容 */}
      <div className="bg-black/30 rounded-2xl border border-white/10 p-6 min-h-[400px]">
        {activeTab === 'overview' && <OverviewTab result={result} />}
        {activeTab === 'synopsis' && <SynopsisTab synopsis={result.synopsis} highlights={result.highlights} />}
        {activeTab === 'style' && <StyleTab artStyle={result.art_style} />}
        {activeTab === 'entities' && <EntitiesTab entities={result.entities} />}
        {activeTab === 'storyboard' && <StoryboardTab storyboard={result.storyboard} />}
        {activeTab === 'raw' && <RawJsonTab data={result} />}
      </div>
    </div>
  );
};

// ========== 子组件：概览 ==========
const OverviewTab: React.FC<{ result: NovelAnalysisResult }> = ({ result }) => {
  // 计算分镜数量（兼容新旧格式和嵌套格式）
  const getStoryboardCount = () => {
    if (!result.storyboard) return 0;
    // 处理可能的嵌套结构 storyboard.storyboard
    const actualStoryboard = result.storyboard.storyboard || result.storyboard;
    // 新格式：scenes[].shots[]
    if (actualStoryboard.scenes?.length) {
      return actualStoryboard.scenes.reduce((acc: number, scene: any) => 
        acc + (scene.shots?.length || 0), 0
      );
    }
    // 旧格式：shots[]
    return actualStoryboard.shots?.length || 0;
  };

  return (
  <div className="space-y-6">
    {/* 统计卡片 */}
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
      <StatCard 
        label="作品标题" 
        value={result.synopsis?.title || '未知'} 
        icon="📚"
      />
      <StatCard 
        label="角色数量" 
        value={result.entities?.character_count || 0} 
        icon="👤"
      />
      <StatCard 
        label="场景数量" 
        value={result.entities?.scene_count || 0} 
        icon="🏠"
      />
      <StatCard 
        label="分镜数量" 
        value={getStoryboardCount()} 
        icon="🎬"
      />
    </div>

    {/* 格式化报告预览 */}
    {result.formatted_output && (
      <div>
        <h3 className="text-white font-bold text-lg mb-4">📝 分析报告</h3>
        <div className="bg-white/5 rounded-xl p-4 max-h-[400px] overflow-y-auto">
          <pre className="text-white/80 text-sm whitespace-pre-wrap font-mono">
            {result.formatted_output}
          </pre>
        </div>
      </div>
    )}

    {/* 保存的文件 */}
    {result.saved_files && Object.keys(result.saved_files).length > 0 && (
      <div>
        <h3 className="text-white font-bold text-lg mb-4">💾 已保存文件</h3>
        <div className="space-y-2">
          {Object.entries(result.saved_files).map(([key, path]) => (
            <div key={key} className="flex items-center gap-3 p-3 bg-white/5 rounded-lg">
              <span className="text-cyan-400">📄</span>
              <span className="text-white/60 text-sm">{key}:</span>
              <span className="text-white text-sm truncate">{path}</span>
            </div>
          ))}
        </div>
      </div>
    )}
  </div>
  );
};

const StatCard: React.FC<{ label: string; value: string | number; icon: string }> = ({ label, value, icon }) => (
  <div className="bg-gradient-to-br from-white/10 to-white/5 rounded-xl p-4 border border-white/10">
    <div className="text-3xl mb-2">{icon}</div>
    <div className="text-2xl font-bold text-white mb-1">{value}</div>
    <div className="text-white/50 text-sm">{label}</div>
  </div>
);

// ========== 子组件：梗概 ==========
const SynopsisTab: React.FC<{ synopsis?: any; highlights?: HighlightItem[] }> = ({ synopsis, highlights }) => (
  <div className="space-y-8">
    {synopsis && (
      <div>
        <h3 className="text-white font-bold text-xl mb-4">📖 故事梗概</h3>
        <div className="space-y-4 bg-white/5 rounded-xl p-6">
          <div>
            <span className="text-white/50">标题：</span>
            <span className="text-white font-medium ml-2">{synopsis.title}</span>
          </div>
          <div>
            <span className="text-white/50">类型：</span>
            <span className="text-cyan-400 ml-2">{synopsis.genre}</span>
          </div>
          <div>
            <span className="text-white/50">简介：</span>
            <p className="text-white/80 mt-2">{synopsis.summary}</p>
          </div>
          <div>
            <span className="text-white/50">核心冲突：</span>
            <p className="text-white/80 mt-2">{synopsis.core_conflict}</p>
          </div>
          {synopsis.themes?.length > 0 && (
            <div>
              <span className="text-white/50">主题：</span>
              <div className="flex flex-wrap gap-2 mt-2">
                {synopsis.themes.map((theme: string, i: number) => (
                  <span key={i} className="px-3 py-1 bg-purple-500/20 text-purple-300 rounded-full text-sm">
                    {theme}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    )}

    {highlights && highlights.length > 0 && (
      <div>
        <h3 className="text-white font-bold text-xl mb-4">✨ 故事亮点</h3>
        <div className="space-y-4">
          {highlights.map((h, i) => (
            <div key={i} className="bg-white/5 rounded-xl p-4 border-l-4 border-cyan-500">
              <h4 className="text-white font-medium mb-2">
                {h.index}. {h.title}
                {h.highlight_type && (
                  <span className="ml-2 text-xs px-2 py-0.5 bg-cyan-500/20 text-cyan-300 rounded">
                    {h.highlight_type}
                  </span>
                )}
              </h4>
              <p className="text-white/70 text-sm">{h.description}</p>
            </div>
          ))}
        </div>
      </div>
    )}
  </div>
);

// ========== 子组件：美术风格 ==========
const StyleTab: React.FC<{ artStyle?: any }> = ({ artStyle }) => {
  if (!artStyle) {
    return <div className="text-white/50 text-center py-8">暂无美术风格数据</div>;
  }

  return (
    <div className="space-y-6">
      <h3 className="text-white font-bold text-xl">🎨 美术风格</h3>
      
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="bg-white/5 rounded-xl p-6 space-y-4">
          <div>
            <span className="text-white/50">基础风格：</span>
            <p className="text-white font-medium mt-1">{artStyle.base_style}</p>
          </div>
          <div>
            <span className="text-white/50">情绪基调：</span>
            <p className="text-white/80 mt-1">{artStyle.mood}</p>
          </div>
          <div>
            <span className="text-white/50">类型：</span>
            <p className="text-white/80 mt-1">{artStyle.genre}</p>
          </div>
        </div>

        <div className="bg-white/5 rounded-xl p-6">
          <span className="text-white/50">风格关键词：</span>
          <div className="flex flex-wrap gap-2 mt-3">
            {artStyle.style_keywords?.map((kw: string, i: number) => (
              <span 
                key={i} 
                className="px-3 py-1 bg-gradient-to-r from-cyan-500/20 to-purple-500/20 text-white border border-white/20 rounded-full text-sm"
              >
                {kw}
              </span>
            ))}
          </div>
        </div>
      </div>

      {artStyle.detailed_prompt && (
        <div className="bg-white/5 rounded-xl p-6">
          <span className="text-white/50">详细描述：</span>
          <p className="text-white/80 mt-2 leading-relaxed">{artStyle.detailed_prompt}</p>
        </div>
      )}
    </div>
  );
};

// ========== 子组件：实体 ==========
const EntitiesTab: React.FC<{ entities?: any }> = ({ entities }) => {
  if (!entities) {
    return <div className="text-white/50 text-center py-8">暂无实体数据</div>;
  }

  return (
    <div className="space-y-8">
      {/* 角色列表 */}
      <div>
        <h3 className="text-white font-bold text-xl mb-4">
          👤 角色列表 ({entities.character_count || 0})
        </h3>
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
          {entities.characters?.map((char: CharacterEntity, i: number) => (
            <div key={i} className="bg-white/5 rounded-xl p-4 border border-white/10 hover:border-cyan-500/50 transition-all">
              <h4 className="text-white font-medium mb-2">{char.elementCtx?.name}</h4>
              <div className="space-y-1 text-sm">
                <p className="text-white/60">
                  性别: <span className="text-white/80">{char.elementCtx?.gender || '-'}</span>
                </p>
                <p className="text-white/60">
                  年龄段: <span className="text-white/80">{char.elementCtx?.ageGroup || '-'}</span>
                </p>
                {char.elementCtx?.prompt && (
                  <p className="text-white/50 text-xs mt-2 line-clamp-3">
                    {char.elementCtx.prompt}
                  </p>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* 场景列表 */}
      <div>
        <h3 className="text-white font-bold text-xl mb-4">
          🏠 场景列表 ({entities.scene_count || 0})
        </h3>
        <div className="grid md:grid-cols-2 gap-4">
          {entities.scenes?.map((scene: SceneEntity, i: number) => (
            <div key={i} className="bg-white/5 rounded-xl p-4 border border-white/10 hover:border-purple-500/50 transition-all">
              <h4 className="text-white font-medium mb-2">{scene.elementCtx?.name}</h4>
              <div className="space-y-1 text-sm">
                <p className="text-white/60">
                  风格: <span className="text-white/80">{scene.elementCtx?.style || '-'}</span>
                </p>
                {scene.elementCtx?.prompt && (
                  <p className="text-white/50 text-xs mt-2 line-clamp-3">
                    {scene.elementCtx.prompt}
                  </p>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

// ========== 子组件：分镜 ==========
const StoryboardTab: React.FC<{ storyboard?: any }> = ({ storyboard }) => {
  // 处理多种数据格式：
  // 1. 嵌套格式：storyboard.storyboard.scenes[] (后端返回的格式)
  // 2. 新格式：storyboard.scenes[].shots[]
  // 3. 旧格式：storyboard.shots[]
  
  // 解包可能的嵌套结构
  const actualStoryboard = storyboard?.storyboard || storyboard;
  
  const scenes = actualStoryboard?.scenes || [];
  const flatShots = actualStoryboard?.shots || [];
  
  // 计算总镜头数
  const totalShots = scenes.length > 0 
    ? scenes.reduce((acc: number, scene: any) => acc + (scene.shots?.length || 0), 0)
    : flatShots.length;
  
  if (!actualStoryboard || (scenes.length === 0 && flatShots.length === 0)) {
    return <div className="text-white/50 text-center py-8">暂无分镜数据</div>;
  }

  // 如果是新格式（scenes），展示场景和镜头的层级结构
  if (scenes.length > 0) {
    return (
      <div className="space-y-6">
        <h3 className="text-white font-bold text-xl">
          🎬 分镜列表 ({scenes.length} 个场景，{totalShots} 个镜头)
        </h3>
        
        <div className="space-y-6 max-h-[600px] overflow-y-auto pr-2">
          {scenes.map((scene: any, sceneIdx: number) => (
            <div key={sceneIdx} className="bg-white/5 rounded-xl border border-white/10 overflow-hidden">
              {/* 场景标题 */}
              <div className="px-4 py-3 bg-gradient-to-r from-purple-500/20 to-cyan-500/20 border-b border-white/10">
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 bg-purple-500/30 rounded-lg flex items-center justify-center text-white font-bold text-sm">
                    {scene.sceneId || sceneIdx + 1}
                  </div>
                  <div className="flex-1">
                    <h4 className="text-white font-medium">
                      {scene.sceneName || `场景 ${sceneIdx + 1}`}
                    </h4>
                    <div className="flex items-center gap-4 text-xs text-white/50 mt-1">
                      {scene.location && <span>📍 {scene.location}</span>}
                      {scene.timeOfDay && <span>🕐 {scene.timeOfDay}</span>}
                      {scene.atmosphere && <span>✨ {scene.atmosphere}</span>}
                    </div>
                  </div>
                  <div className="text-white/40 text-sm">
                    {scene.shots?.length || 0} 镜头
                  </div>
                </div>
                {scene.description && (
                  <p className="text-white/60 text-sm mt-2">{scene.description}</p>
                )}
              </div>
              
              {/* 场景内的镜头列表 */}
              <div className="p-4 space-y-3">
                {scene.shots?.map((shot: any, shotIdx: number) => (
                  <div 
                    key={shotIdx} 
                    className="bg-black/20 rounded-lg p-3 border border-white/5 hover:border-cyan-500/30 transition-all"
                  >
                    <div className="flex items-start gap-3">
                      <div className="w-8 h-8 bg-gradient-to-br from-cyan-500 to-purple-500 rounded flex items-center justify-center text-white font-bold text-xs flex-shrink-0">
                        {shot.shotNumber || shotIdx + 1}
                      </div>
                      <div className="flex-1 space-y-1.5">
                        {/* 镜头类型和景别 */}
                        <div className="flex items-center gap-2 flex-wrap">
                          {shot.shotType && (
                            <span className="px-2 py-0.5 bg-cyan-500/20 text-cyan-300 rounded text-xs">
                              {shot.shotType}
                            </span>
                          )}
                          {shot.camera?.angle && (
                            <span className="px-2 py-0.5 bg-purple-500/20 text-purple-300 rounded text-xs">
                              {shot.camera.angle}
                            </span>
                          )}
                          {shot.camera?.movement && shot.camera.movement !== '静止镜头' && (
                            <span className="px-2 py-0.5 bg-orange-500/20 text-orange-300 rounded text-xs">
                              {shot.camera.movement}
                            </span>
                          )}
                        </div>
                        
                        {/* 构图描述 */}
                        {shot.composition && (
                          <p className="text-white/80 text-sm">{shot.composition}</p>
                        )}
                        
                        {/* 角色 */}
                        {shot.characters && shot.characters.length > 0 && (
                          <p className="text-white/60 text-sm">
                            👥 {Array.isArray(shot.characters) ? shot.characters.join(', ') : shot.characters}
                          </p>
                        )}
                        
                        {/* 对白 */}
                        {shot.dialogues && shot.dialogues.length > 0 && (
                          <div className="space-y-1">
                            {shot.dialogues.map((dialogue: any, dIdx: number) => (
                              <p key={dIdx} className="text-yellow-400/80 text-sm italic">
                                💬 {dialogue.speaker && `${dialogue.speaker}: `}"{dialogue.text}"
                                {dialogue.type === 'narration' && <span className="text-white/40 ml-2">(旁白)</span>}
                                {dialogue.type === 'inner' && <span className="text-white/40 ml-2">(内心)</span>}
                              </p>
                            ))}
                          </div>
                        )}
                        
                        {/* AI 提示词 */}
                        {shot.prompts?.image && (
                          <details className="mt-2">
                            <summary className="text-green-400/70 text-xs cursor-pointer hover:text-green-400">
                              🖼️ 图像提示词
                            </summary>
                            <p className="text-white/50 text-xs mt-1 pl-2 border-l border-white/10">
                              {shot.prompts.image}
                            </p>
                          </details>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  // 旧格式：扁平的 shots 数组
  return (
    <div className="space-y-6">
      <h3 className="text-white font-bold text-xl">
        🎬 分镜列表 ({flatShots.length} 个镜头)
      </h3>
      
      <div className="space-y-4 max-h-[600px] overflow-y-auto pr-2">
        {flatShots.slice(0, 30).map((shot: ShotItem, i: number) => (
          <div key={i} className="bg-white/5 rounded-xl p-4 border border-white/10 hover:border-cyan-500/30 transition-all">
            <div className="flex items-start gap-4">
              <div className="w-12 h-12 bg-gradient-to-br from-cyan-500 to-purple-500 rounded-lg flex items-center justify-center text-white font-bold flex-shrink-0">
                {shot.shot_id || i + 1}
              </div>
              <div className="flex-1 space-y-2">
                {shot.scene && (
                  <p className="text-cyan-400 text-sm">📍 {shot.scene}</p>
                )}
                {shot.description && (
                  <p className="text-white/80 text-sm">{shot.description}</p>
                )}
                {shot.characters && shot.characters.length > 0 && (
                  <p className="text-white/60 text-sm">
                    👥 {Array.isArray(shot.characters) ? shot.characters.join(', ') : shot.characters}
                  </p>
                )}
                {shot.camera && (
                  <p className="text-purple-400 text-sm">🎥 {shot.camera}</p>
                )}
                {shot.action && (
                  <p className="text-white/60 text-sm">⚡ {shot.action}</p>
                )}
                {shot.dialogue && (
                  <p className="text-yellow-400/80 text-sm italic">💬 "{shot.dialogue}"</p>
                )}
              </div>
            </div>
          </div>
        ))}
        
        {flatShots.length > 30 && (
          <div className="text-center text-white/40 py-4">
            ... 还有 {flatShots.length - 30} 个镜头未显示 ...
          </div>
        )}
      </div>
    </div>
  );
};

// ========== 子组件：原始 JSON ==========
const RawJsonTab: React.FC<{ data: any }> = ({ data }) => (
  <div className="space-y-4">
    <h3 className="text-white font-bold text-xl">📄 原始 JSON 数据</h3>
    <div className="bg-black/50 rounded-xl p-4 max-h-[500px] overflow-auto">
      <pre className="text-green-400 text-xs font-mono">
        {JSON.stringify(data, null, 2)}
      </pre>
    </div>
  </div>
);

// ========== 错误面板 ==========
const ErrorPanel: React.FC<{ error: string; onReset: () => void }> = ({ error, onReset }) => (
  <div className="max-w-xl mx-auto text-center py-12">
    <div className="text-6xl mb-6">❌</div>
    <h2 className="text-2xl font-bold text-white mb-4">分析失败</h2>
    <p className="text-white/60 mb-8">{error}</p>
    <button
      onClick={onReset}
      className="px-8 py-3 bg-gradient-to-r from-cyan-500 to-purple-500 text-white font-medium rounded-xl hover:opacity-90 transition-all"
    >
      重新开始
    </button>
  </div>
);

export default NovelAnalyzerPage;

