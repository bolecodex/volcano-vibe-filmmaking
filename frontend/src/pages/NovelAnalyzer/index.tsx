/**
 * 小说分析页面 - 重构版
 * 
 * 特性：
 * - 卡片式布局展示分析结果
 * - 可折叠的区块设计
 * - 简洁的日志输出模式
 */
import React, { useState, useRef, useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '@/services/api';
import type {
    NovelAnalysisResult,
    PhasesState,
    CharacterEntity,
    SceneEntity,
} from '@/types/novelAnalyzer';

// ========== 页面状态类型 ==========
type PageState = 'input' | 'progress' | 'result' | 'error';

// ========== 图标组件 ==========
const ChevronDown: React.FC<{ className?: string }> = ({ className }) => (
    <svg className={className} width="20" height="20" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M5 7.5L10 12.5L15 7.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
);

const PaletteIcon: React.FC<{ className?: string }> = ({ className }) => (
    <svg className={className} width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M12 2C6.48 2 2 6.48 2 12C2 17.52 6.48 22 12 22C12.82 22 13.46 21.35 13.46 20.54C13.46 20.16 13.31 19.81 13.07 19.55C12.83 19.28 12.69 18.94 12.69 18.54C12.69 17.73 13.35 17.08 14.15 17.08H16C19.31 17.08 22 14.39 22 11.08C22 5.89 17.52 2 12 2Z" stroke="currentColor" strokeWidth="1.5" />
        <circle cx="6.5" cy="11.5" r="1.5" fill="currentColor" />
        <circle cx="9.5" cy="7.5" r="1.5" fill="currentColor" />
        <circle cx="14.5" cy="7.5" r="1.5" fill="currentColor" />
        <circle cx="17.5" cy="11.5" r="1.5" fill="currentColor" />
    </svg>
);

const UserIcon: React.FC<{ className?: string }> = ({ className }) => (
    <svg className={className} width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <circle cx="12" cy="8" r="4" stroke="currentColor" strokeWidth="1.5" />
        <path d="M4 20C4 16.6863 7.58172 14 12 14C16.4183 14 20 16.6863 20 20" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
);

const MapIcon: React.FC<{ className?: string }> = ({ className }) => (
    <svg className={className} width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M3 6L9 3L15 6L21 3V18L15 21L9 18L3 21V6Z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
        <path d="M9 3V18M15 6V21" stroke="currentColor" strokeWidth="1.5" />
    </svg>
);

// ========== 可折叠区块组件 ==========
interface CollapsibleSectionProps {
    title: string;
    icon: React.ReactNode;
    defaultOpen?: boolean;
    children: React.ReactNode;
    badge?: string;
}

const CollapsibleSection: React.FC<CollapsibleSectionProps> = ({
    title,
    icon,
    defaultOpen = true,
    children,
    badge,
}) => {
    const [isOpen, setIsOpen] = useState(defaultOpen);

    return (
        <div className="mb-6">
            <button
                onClick={() => setIsOpen(!isOpen)}
                className="w-full flex items-center justify-between py-3 text-left group"
            >
                <div className="flex items-center gap-3">
                    <span className="text-emerald-400">{icon}</span>
                    <span className="text-lg font-semibold text-emerald-400">{title}</span>
                    {badge && (
                        <span className="px-2 py-0.5 text-xs bg-emerald-500/20 text-emerald-400 rounded-full">
                            {badge}
                        </span>
                    )}
                </div>
                <ChevronDown
                    className={`text-white/40 transition-transform duration-200 ${isOpen ? 'rotate-180' : ''}`}
                />
            </button>
            <div className={`overflow-hidden transition-all duration-300 ${isOpen ? 'max-h-[2000px] opacity-100' : 'max-h-0 opacity-0'}`}>
                <div className="pl-8 pt-2">
                    {children}
                </div>
            </div>
        </div>
    );
};

// ========== 可展开详情组件 ==========
interface ExpandableDetailProps {
    title: string;
    icon?: React.ReactNode;
    children: React.ReactNode;
}

const ExpandableDetail: React.FC<ExpandableDetailProps> = ({ title, icon, children }) => {
    const [isOpen, setIsOpen] = useState(false);

    return (
        <div className="border border-white/10 rounded-lg overflow-hidden my-4">
            <button
                onClick={() => setIsOpen(!isOpen)}
                className="w-full flex items-center justify-between px-4 py-3 bg-white/5 hover:bg-white/10 transition-colors"
            >
                <div className="flex items-center gap-2 text-white/70">
                    {icon}
                    <span className="text-sm">{title}</span>
                </div>
                <ChevronDown
                    className={`text-white/40 transition-transform duration-200 ${isOpen ? 'rotate-180' : ''}`}
                />
            </button>
            {isOpen && (
                <div className="px-4 py-3 bg-black/20">
                    {children}
                </div>
            )}
        </div>
    );
};

// ========== 主页面组件 ==========
const NovelAnalyzerPage: React.FC = () => {
    const navigate = useNavigate();
    const [searchParams] = useSearchParams();
    const urlTaskId = searchParams.get('taskId');

    const [pageState, setPageState] = useState<PageState>('input');
    const [taskId, setTaskId] = useState<string>('');
    const [result, setResult] = useState<NovelAnalysisResult | null>(null);
    const [error, setError] = useState<string>('');

    // 如果从URL获取到 taskId，直接进入 progress 状态
    useEffect(() => {
        if (urlTaskId) {
            setTaskId(urlTaskId);
            setPageState('progress');
        }
    }, [urlTaskId]);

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
        <div className="novel-analyzer-page min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950">
            {/* Header */}
            <header className="bg-black/40 backdrop-blur-sm border-b border-white/5">
                <div className="max-w-5xl mx-auto px-6 py-4 flex items-center justify-between">
                    <div className="flex items-center gap-4">
                        <button
                            onClick={() => navigate('/')}
                            className="text-white/50 hover:text-white transition-colors text-sm"
                        >
                            ← 返回首页
                        </button>
                        <h1 className="text-xl font-bold text-white">
                            📚 小说智能分析
                        </h1>
                    </div>
                    {pageState !== 'input' && (
                        <button
                            onClick={handleReset}
                            className="px-4 py-2 bg-white/10 hover:bg-white/20 text-white/80 text-sm rounded-lg transition-all"
                        >
                            重新开始
                        </button>
                    )}
                </div>
            </header>

            {/* Main Content */}
            <main className="max-w-5xl mx-auto px-6 py-8">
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
                <h2 className="text-2xl font-bold text-white mb-2">开始分析您的小说</h2>
                <p className="text-white/50 text-sm">
                    上传或粘贴小说内容，AI 将自动提取美术风格、角色和场景信息
                </p>
            </div>

            <div className="grid lg:grid-cols-3 gap-6">
                {/* 左侧：文件上传区 */}
                <div className="lg:col-span-1">
                    <div
                        className="h-48 border border-dashed border-white/20 rounded-xl bg-white/5 hover:bg-white/10 hover:border-emerald-500/50 transition-all cursor-pointer flex flex-col items-center justify-center"
                        onClick={() => fileInputRef.current?.click()}
                    >
                        <input
                            ref={fileInputRef}
                            type="file"
                            accept=".txt,.md"
                            onChange={handleFileSelect}
                            className="hidden"
                        />
                        <div className="text-4xl mb-3">📄</div>
                        <div className="text-white/80 font-medium text-sm">
                            {fileName || '点击选择文件'}
                        </div>
                        <div className="text-white/40 text-xs mt-1">
                            支持 .txt, .md 格式
                        </div>
                    </div>

                    {/* 选项区 */}
                    <div className="mt-4 p-4 bg-white/5 rounded-xl border border-white/10">
                        <label className="flex items-center gap-3 cursor-pointer">
                            <input
                                type="checkbox"
                                checked={enableStoryboard}
                                onChange={(e) => setEnableStoryboard(e.target.checked)}
                                className="w-4 h-4 rounded bg-white/10 border-white/20 text-emerald-400"
                            />
                            <div>
                                <div className="text-white/80 text-sm">生成分镜脚本</div>
                                <div className="text-white/40 text-xs">根据内容生成详细分镜</div>
                            </div>
                        </label>
                    </div>
                </div>

                {/* 右侧：文本输入区 */}
                <div className="lg:col-span-2">
                    <div className="relative h-64">
                        <textarea
                            value={content}
                            onChange={(e) => setContent(e.target.value)}
                            placeholder="在此粘贴小说内容..."
                            className="w-full h-full p-4 bg-black/30 border border-white/10 rounded-xl text-white/90 placeholder-white/30 resize-none focus:outline-none focus:border-emerald-500/50 transition-all text-sm"
                        />
                        <div className="absolute bottom-3 right-3 flex items-center gap-3">
                            <span className="text-white/40 text-xs">
                                {content.length.toLocaleString()} 字符
                            </span>
                            {content.length > 0 && (
                                <button
                                    onClick={() => setContent('')}
                                    className="text-white/40 hover:text-white text-xs"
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
                    className="px-10 py-3 bg-gradient-to-r from-emerald-500 to-cyan-500 hover:from-emerald-400 hover:to-cyan-400 disabled:from-gray-600 disabled:to-gray-600 disabled:cursor-not-allowed text-white font-medium rounded-lg shadow-lg shadow-emerald-500/25 transition-all"
                >
                    {loading ? '提交中...' : '🚀 开始智能分析'}
                </button>
            </div>
        </div>
    );
};

// ========== 日志条目类型 ==========
interface LogEntry {
    time: string;
    message: string;
    type: 'info' | 'success' | 'error' | 'loading';
}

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
    const [logs, setLogs] = useState<LogEntry[]>([]);
    const logContainerRef = useRef<HTMLDivElement>(null);

    const addLog = (message: string, type: LogEntry['type'] = 'info') => {
        const time = new Date().toLocaleTimeString('zh-CN', { hour12: false });
        setLogs(prev => [...prev, { time, message, type }]);
    };

    useEffect(() => {
        addLog('正在连接分析服务...', 'loading');

        const eventSource = api.subscribeNovelAnalysisProgress(taskId, {
            onProgress: (data) => {
                setProgress(data.progress);
                setCurrentStep(data.current_step);

                // 根据进度步骤添加格式化日志
                const step = data.current_step.toLowerCase();
                if (step.includes('phase1') || step.includes('梗概') || step.includes('风格')) {
                    if (!logs.some(l => l.message.includes('提取风格'))) {
                        addLog('🎨 提取风格中...', 'loading');
                    }
                } else if (step.includes('phase2') || step.includes('实体')) {
                    addLog('👤 提取角色和场景中...', 'loading');
                } else if (step.includes('phase3') || step.includes('聚合')) {
                    addLog('📦 聚合分析结果中...', 'loading');
                } else if (step.includes('phase4') || step.includes('分镜')) {
                    addLog('🎬 生成分镜脚本中...', 'loading');
                }
            },
            onLog: (message, level) => {
                // 过滤和格式化日志
                if (message.includes('风格匹配完成') || message.includes('匹配风格')) {
                    const match = message.match(/匹配风格:\s*(\S+)/);
                    if (match) {
                        addLog(`✅ 匹配风格: ${match[1]}`, 'success');
                    }
                } else if (message.includes('角色数') || message.includes('EntityAgent 完成')) {
                    addLog('✅ 角色和场景提取完成', 'success');
                }
            },
            onComplete: (data) => {
                setProgress(100);
                addLog('✅ 分析完成！', 'success');
                setTimeout(() => onComplete(data), 500);
            },
            onError: (error) => {
                addLog(`❌ 分析失败: ${error}`, 'error');
                onError(error);
            },
        });

        return () => {
            eventSource.close();
        };
    }, [taskId]);

    // 日志自动滚动
    useEffect(() => {
        if (logContainerRef.current) {
            logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
        }
    }, [logs]);

    return (
        <div className="max-w-2xl mx-auto space-y-6">
            {/* 标题 */}
            <div className="text-center">
                <h2 className="text-2xl font-bold text-white mb-2">🔄 分析进行中</h2>
                <p className="text-white/50 text-sm">请稍候，AI 正在分析您的小说内容...</p>
            </div>

            {/* 进度条 */}
            <div className="bg-black/30 rounded-xl p-5 border border-white/10">
                <div className="flex items-center justify-between mb-2">
                    <span className="text-white/70 text-sm">分析进度</span>
                    <span className="text-emerald-400 font-bold">{progress}%</span>
                </div>
                <div className="h-2 bg-white/10 rounded-full overflow-hidden">
                    <div
                        className="h-full bg-gradient-to-r from-emerald-500 to-cyan-500 rounded-full transition-all duration-500 ease-out"
                        style={{ width: `${progress}%` }}
                    />
                </div>
                <div className="mt-2 text-white/50 text-xs truncate">{currentStep}</div>
            </div>

            {/* 日志区域 */}
            <div className="bg-black/30 rounded-xl border border-white/10 overflow-hidden">
                <div className="px-4 py-3 border-b border-white/10 flex items-center gap-2">
                    <span className="text-sm text-white/70">📝 运行日志</span>
                </div>
                <div
                    ref={logContainerRef}
                    className="h-48 overflow-y-auto p-4 font-mono text-xs space-y-1"
                >
                    {logs.map((log, i) => (
                        <div
                            key={i}
                            className={`py-0.5 ${log.type === 'success' ? 'text-emerald-400' :
                                log.type === 'error' ? 'text-red-400' :
                                    log.type === 'loading' ? 'text-white/60' :
                                        'text-white/50'
                                }`}
                        >
                            <span className="text-white/30">[{log.time}]</span> {log.message}
                        </div>
                    ))}
                    {logs.length === 0 && (
                        <div className="text-white/30 text-center py-6">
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
    return (
        <div className="max-w-4xl mx-auto">
            {/* 标题栏 */}
            <div className="flex items-center justify-between mb-8 pb-4 border-b border-white/10">
                <div className="flex items-center gap-3">
                    <span className="text-2xl">📄</span>
                    <div>
                        <h2 className="text-xl font-bold text-white">
                            {result.synopsis?.title || '小说分析结果'}
                        </h2>
                        <p className="text-white/40 text-xs mt-0.5">内容由 AI 生成</p>
                    </div>
                    <span className="px-2 py-1 text-xs bg-emerald-500/20 text-emerald-400 rounded-full ml-2">
                        ✅ 已完成
                    </span>
                </div>
            </div>

            {/* 美术风格区块 */}
            <CollapsibleSection
                title="美术风格"
                icon={<PaletteIcon className="w-5 h-5" />}
                defaultOpen={true}
            >
                <ArtStyleCard artStyle={result.art_style} />
            </CollapsibleSection>

            {/* 角色主体区块 */}
            <CollapsibleSection
                title="角色主体"
                icon={<UserIcon className="w-5 h-5" />}
                badge={`${result.entities?.character_count || 0} 个`}
                defaultOpen={true}
            >
                <div className="space-y-6">
                    {result.entities?.characters?.map((char, i) => (
                        <CharacterCard key={i} character={char} index={i} />
                    ))}
                    {(!result.entities?.characters || result.entities.characters.length === 0) && (
                        <div className="text-white/40 text-sm">暂无角色数据</div>
                    )}
                </div>
            </CollapsibleSection>

            {/* 场景主体区块 */}
            <CollapsibleSection
                title="场景主体"
                icon={<MapIcon className="w-5 h-5" />}
                badge={`${result.entities?.scene_count || 0} 个`}
                defaultOpen={true}
            >
                <div className="space-y-6">
                    {result.entities?.scenes?.map((scene, i) => (
                        <SceneCard key={i} scene={scene} index={i} />
                    ))}
                    {(!result.entities?.scenes || result.entities.scenes.length === 0) && (
                        <div className="text-white/40 text-sm">暂无场景数据</div>
                    )}
                </div>
            </CollapsibleSection>

            {/* 底部工具栏 */}
            <div className="mt-8 pt-6 border-t border-white/10 flex items-center justify-between">
                <div className="flex items-center gap-4 text-sm text-white/40">
                    <span>模型：智能选择</span>
                    <span>画面比例：9:16</span>
                </div>
                <div className="flex gap-3">
                    <button
                        onClick={onReset}
                        className="px-4 py-2 text-white/60 hover:text-white text-sm transition-colors"
                    >
                        重新分析
                    </button>
                    <button className="px-6 py-2 bg-emerald-500 hover:bg-emerald-400 text-white text-sm rounded-lg transition-colors">
                        查看视频
                    </button>
                </div>
            </div>
        </div>
    );
};

// ========== 美术风格卡片 ==========
interface ArtStyleCardProps {
    artStyle?: any;
}

const ArtStyleCard: React.FC<ArtStyleCardProps> = ({ artStyle }) => {
    if (!artStyle) {
        return <div className="text-white/40 text-sm">暂无美术风格数据</div>;
    }

    // 兼容新旧格式
    const styleName = artStyle.matched_style_name || artStyle.base_style || '未知';
    const styleDesc = artStyle.matched_style_description || artStyle.detailed_description || '';
    const confidence = artStyle.match_confidence;

    return (
        <div className="space-y-4">
            {/* 基础风格词 */}
            <div className="flex items-center gap-2">
                <span className="text-white/50 text-sm">基础画风风格词：</span>
                <span className="text-white font-medium">{styleName}</span>
                {confidence && (
                    <span className="px-2 py-0.5 text-xs bg-emerald-500/20 text-emerald-400 rounded-full">
                        置信度 {(confidence * 100).toFixed(0)}%
                    </span>
                )}
            </div>

            {/* 风格描述 */}
            <p className="text-white/70 text-sm leading-relaxed">
                {styleDesc}
            </p>

            {/* 可展开的视觉元素 */}
            {(artStyle.color_scheme || artStyle.match_reason) && (
                <ExpandableDetail
                    title="视觉风格元素"
                    icon={<span className="text-xs">👁</span>}
                >
                    <div className="space-y-3 text-sm">
                        {artStyle.match_reason && (
                            <div>
                                <span className="text-white/50">匹配理由：</span>
                                <p className="text-white/70 mt-1">{artStyle.match_reason}</p>
                            </div>
                        )}
                        {artStyle.color_scheme?.primary_colors && (
                            <div>
                                <span className="text-white/50">主色调：</span>
                                <span className="text-white/70 ml-2">
                                    {artStyle.color_scheme.primary_colors.join('、')}
                                </span>
                            </div>
                        )}
                        {artStyle.mood && (
                            <div>
                                <span className="text-white/50">情绪基调：</span>
                                <span className="text-white/70 ml-2">{artStyle.mood}</span>
                            </div>
                        )}
                    </div>
                </ExpandableDetail>
            )}
        </div>
    );
};

// ========== 角色主体卡片 ==========
interface CharacterCardProps {
    character: CharacterEntity;
    index: number;
}

const CharacterCard: React.FC<CharacterCardProps> = ({ character, index }) => {
    const ctx = character.elementCtx || {};
    const name = ctx.name || `角色 ${index + 1}`;
    const gender = ctx.gender || '';
    const ageGroup = ctx.ageGroup || '';
    const prompt = ctx.prompt || '';

    // 生成简要描述和外观描述
    const briefDesc = prompt.split('。')[0] || '';
    const appearanceDesc = prompt;

    return (
        <div className="space-y-3">
            <h4 className="text-white font-medium">
                角色名称：{name}
                {gender && <span className="text-white/40 text-sm ml-2">({gender})</span>}
            </h4>

            <ul className="space-y-2 text-sm">
                {briefDesc && (
                    <li className="flex">
                        <span className="text-white/50 shrink-0">• 简要描述：</span>
                        <span className="text-white/70 ml-1">{briefDesc}</span>
                    </li>
                )}
                {appearanceDesc && (
                    <li className="flex">
                        <span className="text-white/50 shrink-0">• 外观描述：</span>
                        <span className="text-white/70 ml-1">{appearanceDesc}</span>
                    </li>
                )}
                <li className="flex items-center">
                    <span className="text-white/50 shrink-0">• 推荐音色</span>
                    <span className="ml-2 px-2 py-0.5 text-xs bg-white/10 text-white/50 rounded-full flex items-center gap-1">
                        ⚠ 暂无推荐语音
                    </span>
                </li>
            </ul>
        </div>
    );
};

// ========== 场景主体卡片 ==========
interface SceneCardProps {
    scene: SceneEntity;
    index: number;
}

const SceneCard: React.FC<SceneCardProps> = ({ scene, index }) => {
    const ctx = scene.elementCtx || {};
    const name = ctx.name || `场景 ${index + 1}`;
    const style = ctx.style || '';
    const prompt = ctx.prompt || '';

    return (
        <div className="space-y-3">
            <h4 className="text-white font-medium">
                场景名称：{name}
                {style && <span className="text-white/40 text-sm ml-2">({style})</span>}
            </h4>

            {prompt && (
                <ul className="space-y-2 text-sm">
                    <li className="flex">
                        <span className="text-white/50 shrink-0">• 场景描述：</span>
                        <span className="text-white/70 ml-1">{prompt}</span>
                    </li>
                </ul>
            )}
        </div>
    );
};

// ========== 错误面板 ==========
interface ErrorPanelProps {
    error: string;
    onReset: () => void;
}

const ErrorPanel: React.FC<ErrorPanelProps> = ({ error, onReset }) => (
    <div className="max-w-lg mx-auto text-center py-12">
        <div className="text-5xl mb-4">❌</div>
        <h2 className="text-xl font-bold text-white mb-2">分析失败</h2>
        <p className="text-white/50 text-sm mb-6">{error}</p>
        <button
            onClick={onReset}
            className="px-6 py-2 bg-emerald-500 hover:bg-emerald-400 text-white rounded-lg transition-colors"
        >
            重新开始
        </button>
    </div>
);

export default NovelAnalyzerPage;
