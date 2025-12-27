/**
 * 叙事结构面板
 * 显示叙事分析结果：幕结构、故事线、情节节点、人物弧光等
 */
import { useState, useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/services/api';
import { 
  X, BookOpen, RefreshCw, Search,
  ChevronRight, ChevronDown, 
  Film, Swords, Target, GitBranch, 
  TrendingUp, Clock, Eye
} from 'lucide-react';
import type { 
  NarrativeActInfo, 
  NarrativeStorylineInfo,
  NarrativePlotPointInfo,
  NarrativeCharacterArcInfo,
  NarrativeConflictInfo,
  NarrativeTimelineEventInfo,
} from '@/types/narrative';

interface NarrativePanelProps {
  isOpen: boolean;
  onClose: () => void;
  projectPath: string | null;
}

// 标签页类型
type TabType = 'overview' | 'acts' | 'storylines' | 'plot-points' | 'arcs' | 'conflicts' | 'timeline';

// 幕类型颜色
const actTypeColors: Record<string, { bg: string; text: string; label: string }> = {
  setup: { bg: 'bg-blue-500/20', text: 'text-blue-400', label: '铺垫' },
  confrontation: { bg: 'bg-amber-500/20', text: 'text-amber-400', label: '冲突' },
  resolution: { bg: 'bg-green-500/20', text: 'text-green-400', label: '解决' },
  rising_action: { bg: 'bg-violet-500/20', text: 'text-violet-400', label: '上升' },
  falling_action: { bg: 'bg-rose-500/20', text: 'text-rose-400', label: '下降' },
};

// 弧光类型颜色
const arcTypeColors: Record<string, { bg: string; text: string; label: string }> = {
  positive: { bg: 'bg-green-500/20', text: 'text-green-400', label: '正向成长' },
  negative: { bg: 'bg-red-500/20', text: 'text-red-400', label: '堕落/悲剧' },
  flat: { bg: 'bg-zinc-500/20', text: 'text-zinc-400', label: '扁平弧' },
  transformation: { bg: 'bg-violet-500/20', text: 'text-violet-400', label: '转变' },
  redemption: { bg: 'bg-amber-500/20', text: 'text-amber-400', label: '救赎' },
};

// 情节节点类型颜色
const plotPointTypeColors: Record<string, { bg: string; text: string; label: string }> = {
  inciting_incident: { bg: 'bg-amber-500/20', text: 'text-amber-400', label: '激励事件' },
  first_plot_point: { bg: 'bg-blue-500/20', text: 'text-blue-400', label: '第一情节点' },
  midpoint: { bg: 'bg-violet-500/20', text: 'text-violet-400', label: '中点' },
  second_plot_point: { bg: 'bg-rose-500/20', text: 'text-rose-400', label: '第二情节点' },
  climax: { bg: 'bg-red-500/20', text: 'text-red-400', label: '高潮' },
  resolution: { bg: 'bg-green-500/20', text: 'text-green-400', label: '结局' },
  rising_action: { bg: 'bg-cyan-500/20', text: 'text-cyan-400', label: '上升动作' },
  falling_action: { bg: 'bg-orange-500/20', text: 'text-orange-400', label: '下降动作' },
};

// 冲突类型颜色
const conflictTypeColors: Record<string, { bg: string; text: string; label: string }> = {
  character_vs_character: { bg: 'bg-red-500/20', text: 'text-red-400', label: '人物冲突' },
  character_vs_self: { bg: 'bg-violet-500/20', text: 'text-violet-400', label: '内心冲突' },
  character_vs_society: { bg: 'bg-blue-500/20', text: 'text-blue-400', label: '社会冲突' },
  character_vs_nature: { bg: 'bg-green-500/20', text: 'text-green-400', label: '自然冲突' },
  character_vs_fate: { bg: 'bg-amber-500/20', text: 'text-amber-400', label: '命运冲突' },
  character_vs_technology: { bg: 'bg-cyan-500/20', text: 'text-cyan-400', label: '科技冲突' },
};

export default function NarrativePanel({ isOpen, onClose, projectPath }: NarrativePanelProps) {
  const [activeTab, setActiveTab] = useState<TabType>('overview');
  const [searchTerm, setSearchTerm] = useState('');

  // 获取叙事摘要
  const { data: summaryData, isLoading: summaryLoading, refetch: refetchSummary } = useQuery({
    queryKey: ['narrative-summary', projectPath],
    queryFn: () => api.getNarrativeSummary(),
    enabled: isOpen && !!projectPath,
  });

  // 获取幕结构
  const { data: actsData, isLoading: actsLoading } = useQuery({
    queryKey: ['narrative-acts', projectPath],
    queryFn: () => api.getNarrativeActs(),
    enabled: isOpen && !!projectPath && (activeTab === 'overview' || activeTab === 'acts'),
  });

  // 获取故事线
  const { data: storylinesData, isLoading: storylinesLoading } = useQuery({
    queryKey: ['narrative-storylines', projectPath],
    queryFn: () => api.getNarrativeStorylines(),
    enabled: isOpen && !!projectPath && (activeTab === 'overview' || activeTab === 'storylines'),
  });

  // 获取情节节点
  const { data: plotPointsData, isLoading: plotPointsLoading } = useQuery({
    queryKey: ['narrative-plot-points', projectPath],
    queryFn: () => api.getNarrativePlotPoints(),
    enabled: isOpen && !!projectPath && (activeTab === 'overview' || activeTab === 'plot-points'),
  });

  // 获取人物弧光
  const { data: arcsData, isLoading: arcsLoading } = useQuery({
    queryKey: ['narrative-arcs', projectPath],
    queryFn: () => api.getNarrativeCharacterArcs(),
    enabled: isOpen && !!projectPath && (activeTab === 'overview' || activeTab === 'arcs'),
  });

  // 获取冲突
  const { data: conflictsData, isLoading: conflictsLoading } = useQuery({
    queryKey: ['narrative-conflicts', projectPath],
    queryFn: () => api.getNarrativeConflicts(),
    enabled: isOpen && !!projectPath && (activeTab === 'overview' || activeTab === 'conflicts'),
  });

  // 获取时间线
  const { data: timelineData, isLoading: timelineLoading } = useQuery({
    queryKey: ['narrative-timeline', projectPath],
    queryFn: () => api.getNarrativeTimeline(),
    enabled: isOpen && !!projectPath && (activeTab === 'overview' || activeTab === 'timeline'),
  });

  const summary = summaryData?.summary;
  const isLoading = summaryLoading || actsLoading || storylinesLoading || plotPointsLoading || arcsLoading;

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex">
      {/* 背景遮罩 */}
      <div 
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
        onClick={onClose}
      />
      
      {/* 面板内容 */}
      <div className="relative ml-auto w-full max-w-5xl h-full bg-[#1a1a1d] border-l border-white/[0.08] flex flex-col overflow-hidden animate-slide-in-right">
        {/* 头部 */}
        <div className="h-14 border-b border-white/[0.08] flex items-center justify-between px-6 flex-shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-emerald-500/20 flex items-center justify-center">
              <BookOpen size={16} className="text-emerald-400" />
            </div>
            <div>
              <h2 className="text-sm font-medium text-white">叙事结构</h2>
              <p className="text-[10px] text-zinc-500">
                {summary ? `${summary.acts_count} 幕 · ${summary.plot_points_count} 情节节点 · ${summary.storylines_count} 故事线` : '加载中...'}
              </p>
            </div>
          </div>
          
          <div className="flex items-center gap-2">
            <button
              onClick={() => refetchSummary()}
              className="p-2 text-zinc-500 hover:text-white rounded-lg hover:bg-white/[0.05] transition-colors"
              title="刷新"
            >
              <RefreshCw size={16} />
            </button>
            <button
              onClick={onClose}
              className="p-2 text-zinc-500 hover:text-white rounded-lg hover:bg-white/[0.05] transition-colors"
            >
              <X size={18} />
            </button>
          </div>
        </div>

        {/* 标签导航 */}
        <div className="px-6 py-3 border-b border-white/[0.08] flex gap-1 overflow-x-auto flex-shrink-0">
          <TabButton active={activeTab === 'overview'} onClick={() => setActiveTab('overview')} icon={<Eye size={14} />}>
            总览
          </TabButton>
          <TabButton active={activeTab === 'acts'} onClick={() => setActiveTab('acts')} icon={<Film size={14} />}>
            幕结构
          </TabButton>
          <TabButton active={activeTab === 'storylines'} onClick={() => setActiveTab('storylines')} icon={<GitBranch size={14} />}>
            故事线
          </TabButton>
          <TabButton active={activeTab === 'plot-points'} onClick={() => setActiveTab('plot-points')} icon={<Target size={14} />}>
            情节节点
          </TabButton>
          <TabButton active={activeTab === 'arcs'} onClick={() => setActiveTab('arcs')} icon={<TrendingUp size={14} />}>
            人物弧光
          </TabButton>
          <TabButton active={activeTab === 'conflicts'} onClick={() => setActiveTab('conflicts')} icon={<Swords size={14} />}>
            冲突
          </TabButton>
          <TabButton active={activeTab === 'timeline'} onClick={() => setActiveTab('timeline')} icon={<Clock size={14} />}>
            时间线
          </TabButton>
        </div>

        {/* 内容区域 */}
        <div className="flex-1 overflow-y-auto custom-scrollbar">
          {isLoading ? (
            <div className="flex items-center justify-center h-40">
              <RefreshCw size={20} className="animate-spin text-emerald-500" />
            </div>
          ) : activeTab === 'overview' ? (
            <OverviewContent 
              summary={summary}
              acts={actsData?.acts || []}
              storylines={storylinesData}
              plotPoints={plotPointsData?.plot_points || []}
              arcs={arcsData?.character_arcs || []}
            />
          ) : activeTab === 'acts' ? (
            <ActsContent acts={actsData?.acts || []} />
          ) : activeTab === 'storylines' ? (
            <StorylinesContent 
              mainStoryline={storylinesData?.main_storyline}
              subStorylines={storylinesData?.sub_storylines || []}
            />
          ) : activeTab === 'plot-points' ? (
            <PlotPointsContent plotPoints={plotPointsData?.plot_points || []} />
          ) : activeTab === 'arcs' ? (
            <ArcsContent arcs={arcsData?.character_arcs || []} />
          ) : activeTab === 'conflicts' ? (
            <ConflictsContent conflicts={conflictsData?.conflicts || []} />
          ) : activeTab === 'timeline' ? (
            <TimelineContent timeline={timelineData?.timeline || []} />
          ) : null}
        </div>
      </div>
    </div>
  );
}

// ============ 标签按钮组件 ============

function TabButton({ 
  children, 
  active, 
  onClick, 
  icon 
}: { 
  children: React.ReactNode; 
  active: boolean; 
  onClick: () => void;
  icon: React.ReactNode;
}) {
  return (
    <button
      onClick={onClick}
      className={`
        px-3 py-1.5 text-xs font-medium rounded-lg flex items-center gap-1.5 transition-colors whitespace-nowrap
        ${active 
          ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30' 
          : 'text-zinc-500 hover:text-zinc-300 hover:bg-white/[0.05]'
        }
      `}
    >
      {icon}
      {children}
    </button>
  );
}

// ============ 总览内容 ============

function OverviewContent({ 
  summary, 
  acts, 
  storylines, 
  plotPoints, 
  arcs 
}: { 
  summary: any;
  acts: NarrativeActInfo[];
  storylines: any;
  plotPoints: NarrativePlotPointInfo[];
  arcs: NarrativeCharacterArcInfo[];
}) {
  if (!summary) return <EmptyState message="暂无叙事分析数据" />;

  return (
    <div className="p-6 space-y-6">
      {/* 统计卡片 */}
      <div className="grid grid-cols-4 gap-4">
        <StatCard icon={<Film size={16} />} label="幕数" value={summary.acts_count} color="blue" />
        <StatCard icon={<Target size={16} />} label="情节节点" value={summary.plot_points_count} color="amber" />
        <StatCard icon={<GitBranch size={16} />} label="故事线" value={summary.storylines_count} color="violet" />
        <StatCard icon={<TrendingUp size={16} />} label="人物弧光" value={summary.character_arcs_count} color="rose" />
      </div>

      {/* 高潮与结局 */}
      {(summary.climax || summary.resolution) && (
        <div className="grid grid-cols-2 gap-4">
          {summary.climax && (
            <div className="p-4 bg-[#2a2a2e] rounded-xl border border-white/[0.05]">
              <div className="flex items-center gap-2 mb-2">
                <div className="w-6 h-6 rounded bg-red-500/20 flex items-center justify-center">
                  <Target size={12} className="text-red-400" />
                </div>
                <span className="text-xs font-medium text-zinc-400">高潮</span>
              </div>
              <p className="text-sm text-zinc-200 leading-relaxed">{summary.climax}</p>
            </div>
          )}
          {summary.resolution && (
            <div className="p-4 bg-[#2a2a2e] rounded-xl border border-white/[0.05]">
              <div className="flex items-center gap-2 mb-2">
                <div className="w-6 h-6 rounded bg-green-500/20 flex items-center justify-center">
                  <Target size={12} className="text-green-400" />
                </div>
                <span className="text-xs font-medium text-zinc-400">结局</span>
              </div>
              <p className="text-sm text-zinc-200 leading-relaxed">{summary.resolution}</p>
            </div>
          )}
        </div>
      )}

      {/* 视角结构 */}
      {summary.pov_structure && (
        <div className="p-4 bg-[#2a2a2e] rounded-xl border border-white/[0.05]">
          <div className="flex items-center gap-2 mb-2">
            <div className="w-6 h-6 rounded bg-violet-500/20 flex items-center justify-center">
              <Eye size={12} className="text-violet-400" />
            </div>
            <span className="text-xs font-medium text-zinc-400">叙事视角</span>
          </div>
          <span className="px-2 py-1 text-xs bg-violet-500/15 text-violet-300 rounded">
            {summary.pov_structure}
          </span>
        </div>
      )}

      {/* 幕结构预览 */}
      {acts.length > 0 && (
        <div>
          <h3 className="text-xs font-medium text-zinc-500 uppercase tracking-wider mb-3">幕结构</h3>
          <div className="grid grid-cols-3 gap-3">
            {acts.slice(0, 3).map((act) => (
              <ActCard key={act.act_number} act={act} compact />
            ))}
          </div>
        </div>
      )}

      {/* 故事线预览 */}
      {storylines && (storylines.main_storyline || storylines.sub_storylines?.length > 0) && (
        <div>
          <h3 className="text-xs font-medium text-zinc-500 uppercase tracking-wider mb-3">故事线</h3>
          <div className="space-y-2">
            {storylines.main_storyline && (
              <StorylineCard storyline={storylines.main_storyline} isMain compact />
            )}
            {storylines.sub_storylines?.slice(0, 2).map((sl: NarrativeStorylineInfo, i: number) => (
              <StorylineCard key={i} storyline={sl} compact />
            ))}
          </div>
        </div>
      )}

      {/* 分析备注 */}
      {summary.analysis_notes && summary.analysis_notes.length > 0 && (
        <div>
          <h3 className="text-xs font-medium text-zinc-500 uppercase tracking-wider mb-3">分析备注</h3>
          <div className="p-4 bg-[#2a2a2e] rounded-xl border border-white/[0.05] space-y-2">
            {summary.analysis_notes.map((note: string, i: number) => (
              <p key={i} className="text-sm text-zinc-300 leading-relaxed">• {note}</p>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ============ 幕结构内容 ============

function ActsContent({ acts }: { acts: NarrativeActInfo[] }) {
  if (acts.length === 0) return <EmptyState message="暂无幕结构数据" />;

  return (
    <div className="p-6 space-y-4">
      {acts.map((act) => (
        <ActCard key={act.act_number} act={act} />
      ))}
    </div>
  );
}

function ActCard({ act, compact = false }: { act: NarrativeActInfo; compact?: boolean }) {
  const typeConfig = actTypeColors[act.act_type] || actTypeColors.setup;
  const [isExpanded, setIsExpanded] = useState(!compact);

  return (
    <div className={`p-4 bg-[#2a2a2e] rounded-xl border border-white/[0.05] ${compact ? '' : ''}`}>
      <div 
        className="flex items-start justify-between cursor-pointer"
        onClick={() => !compact && setIsExpanded(!isExpanded)}
      >
        <div className="flex items-center gap-3">
          <div className={`w-10 h-10 rounded-lg ${typeConfig.bg} flex items-center justify-center`}>
            <span className={`text-lg font-bold ${typeConfig.text}`}>{act.act_number}</span>
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className={`px-2 py-0.5 text-[10px] rounded ${typeConfig.bg} ${typeConfig.text}`}>
                {typeConfig.label}
              </span>
              <span className="text-[10px] text-zinc-500">
                第 {act.start_chapter + 1} - {act.end_chapter + 1} 章
              </span>
            </div>
            {compact && (
              <p className="text-xs text-zinc-400 mt-1 line-clamp-2">{act.summary}</p>
            )}
          </div>
        </div>
        {!compact && (
          <button className="p-1 text-zinc-500">
            {isExpanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
          </button>
        )}
      </div>

      {!compact && isExpanded && (
        <div className="mt-4 space-y-3">
          <p className="text-sm text-zinc-300 leading-relaxed">{act.summary}</p>
          
          {act.key_events.length > 0 && (
            <div>
              <span className="text-[10px] font-medium text-zinc-500 uppercase tracking-wider">关键事件</span>
              <div className="mt-2 space-y-1.5">
                {act.key_events.map((event, i) => (
                  <div key={i} className="flex items-start gap-2 text-xs text-zinc-400">
                    <span className="text-emerald-500">•</span>
                    <span>{event}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ============ 故事线内容 ============

function StorylinesContent({ 
  mainStoryline, 
  subStorylines 
}: { 
  mainStoryline: NarrativeStorylineInfo | null;
  subStorylines: NarrativeStorylineInfo[];
}) {
  if (!mainStoryline && subStorylines.length === 0) {
    return <EmptyState message="暂无故事线数据" />;
  }

  return (
    <div className="p-6 space-y-4">
      {mainStoryline && <StorylineCard storyline={mainStoryline} isMain />}
      {subStorylines.map((storyline, i) => (
        <StorylineCard key={i} storyline={storyline} />
      ))}
    </div>
  );
}

function StorylineCard({ 
  storyline, 
  isMain = false, 
  compact = false 
}: { 
  storyline: NarrativeStorylineInfo; 
  isMain?: boolean;
  compact?: boolean;
}) {
  const [isExpanded, setIsExpanded] = useState(!compact);

  return (
    <div className={`p-4 bg-[#2a2a2e] rounded-xl border ${isMain ? 'border-amber-500/30' : 'border-white/[0.05]'}`}>
      <div 
        className="flex items-start justify-between cursor-pointer"
        onClick={() => !compact && setIsExpanded(!isExpanded)}
      >
        <div className="flex items-center gap-3">
          <div className={`w-8 h-8 rounded-lg ${isMain ? 'bg-amber-500/20' : 'bg-violet-500/20'} flex items-center justify-center`}>
            <GitBranch size={14} className={isMain ? 'text-amber-400' : 'text-violet-400'} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-sm font-medium text-white">{storyline.name}</span>
              {isMain && (
                <span className="px-1.5 py-0.5 text-[9px] bg-amber-500/20 text-amber-400 rounded">
                  主线
                </span>
              )}
              {storyline.is_resolved && (
                <span className="px-1.5 py-0.5 text-[9px] bg-green-500/20 text-green-400 rounded">
                  已完结
                </span>
              )}
            </div>
            {compact && (
              <p className="text-[11px] text-zinc-500 mt-0.5 line-clamp-1">{storyline.description}</p>
            )}
          </div>
        </div>
        {!compact && (
          <button className="p-1 text-zinc-500">
            {isExpanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
          </button>
        )}
      </div>

      {!compact && isExpanded && (
        <div className="mt-4 space-y-3">
          <p className="text-sm text-zinc-300 leading-relaxed">{storyline.description}</p>
          
          <div className="flex flex-wrap gap-3 text-[10px] text-zinc-500">
            {storyline.start_chapter !== undefined && (
              <span>起始：第 {storyline.start_chapter + 1} 章</span>
            )}
            {storyline.end_chapter !== undefined && (
              <span>结束：第 {storyline.end_chapter + 1} 章</span>
            )}
          </div>
          
          {storyline.main_characters.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {storyline.main_characters.map((char, i) => (
                <span key={i} className="px-2 py-0.5 text-[10px] bg-zinc-700/50 text-zinc-300 rounded">
                  {char}
                </span>
              ))}
            </div>
          )}
          
          {storyline.key_events.length > 0 && (
            <div>
              <span className="text-[10px] font-medium text-zinc-500 uppercase tracking-wider">关键事件</span>
              <div className="mt-2 space-y-1.5">
                {storyline.key_events.map((event, i) => (
                  <div key={i} className="flex items-start gap-2 text-xs text-zinc-400">
                    <span className="text-violet-500">•</span>
                    <span>{event}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ============ 情节节点内容 ============

function PlotPointsContent({ plotPoints }: { plotPoints: NarrativePlotPointInfo[] }) {
  if (plotPoints.length === 0) return <EmptyState message="暂无情节节点数据" />;

  // 按章节排序
  const sortedPoints = [...plotPoints].sort((a, b) => a.chapter - b.chapter);

  return (
    <div className="p-6">
      <div className="relative">
        {/* 时间线 */}
        <div className="absolute left-4 top-0 bottom-0 w-px bg-white/[0.08]" />
        
        <div className="space-y-4">
          {sortedPoints.map((point, i) => {
            const typeConfig = plotPointTypeColors[point.point_type] || plotPointTypeColors.rising_action;
            
            return (
              <div key={i} className="relative pl-10">
                {/* 节点圆点 */}
                <div className={`absolute left-2 top-4 w-4 h-4 rounded-full ${typeConfig.bg} border-2 border-[#1a1a1d]`} />
                
                <div className="p-4 bg-[#2a2a2e] rounded-xl border border-white/[0.05]">
                  <div className="flex items-center gap-2 mb-2">
                    <span className={`px-2 py-0.5 text-[10px] rounded ${typeConfig.bg} ${typeConfig.text}`}>
                      {typeConfig.label}
                    </span>
                    <span className="text-[10px] text-zinc-500">第 {point.chapter + 1} 章</span>
                  </div>
                  
                  <p className="text-sm text-zinc-200 leading-relaxed mb-2">{point.description}</p>
                  
                  {point.impact && (
                    <p className="text-xs text-zinc-400 italic">影响：{point.impact}</p>
                  )}
                  
                  {point.characters_involved.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 mt-2">
                      {point.characters_involved.map((char, j) => (
                        <span key={j} className="px-2 py-0.5 text-[10px] bg-zinc-700/50 text-zinc-300 rounded">
                          {char}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

// ============ 人物弧光内容 ============

function ArcsContent({ arcs }: { arcs: NarrativeCharacterArcInfo[] }) {
  if (arcs.length === 0) return <EmptyState message="暂无人物弧光数据" />;

  return (
    <div className="p-6 space-y-4">
      {arcs.map((arc, i) => {
        const typeConfig = arcTypeColors[arc.arc_type] || arcTypeColors.flat;
        
        return (
          <div key={i} className="p-4 bg-[#2a2a2e] rounded-xl border border-white/[0.05]">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-3">
                <div className={`w-10 h-10 rounded-lg ${typeConfig.bg} flex items-center justify-center`}>
                  <TrendingUp size={16} className={typeConfig.text} />
                </div>
                <div>
                  <span className="text-sm font-medium text-white">{arc.character_name}</span>
                  <div className="flex items-center gap-2 mt-0.5">
                    <span className={`px-2 py-0.5 text-[10px] rounded ${typeConfig.bg} ${typeConfig.text}`}>
                      {typeConfig.label}
                    </span>
                  </div>
                </div>
              </div>
            </div>
            
            {/* 状态变化 */}
            <div className="flex items-center gap-3 mb-3">
              <div className="flex-1 p-2 bg-[#1a1a1d] rounded-lg">
                <span className="text-[9px] text-zinc-500 uppercase">起始状态</span>
                <p className="text-xs text-zinc-300 mt-0.5">{arc.start_state || '—'}</p>
              </div>
              <ChevronRight size={16} className="text-zinc-600 flex-shrink-0" />
              <div className="flex-1 p-2 bg-[#1a1a1d] rounded-lg">
                <span className="text-[9px] text-zinc-500 uppercase">结束状态</span>
                <p className="text-xs text-zinc-300 mt-0.5">{arc.end_state || '—'}</p>
              </div>
            </div>
            
            {arc.growth_description && (
              <p className="text-xs text-zinc-400 mb-3">{arc.growth_description}</p>
            )}
            
            {arc.turning_points.length > 0 && (
              <div>
                <span className="text-[10px] font-medium text-zinc-500 uppercase tracking-wider">转折点</span>
                <div className="mt-2 space-y-1.5">
                  {arc.turning_points.map((point, j) => (
                    <div key={j} className="flex items-start gap-2 text-xs text-zinc-400">
                      <span className="text-rose-500">•</span>
                      <span>{point}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

// ============ 冲突内容 ============

function ConflictsContent({ conflicts }: { conflicts: NarrativeConflictInfo[] }) {
  if (conflicts.length === 0) return <EmptyState message="暂无冲突数据" />;

  return (
    <div className="p-6 space-y-4">
      {conflicts.map((conflict, i) => {
        const typeConfig = conflictTypeColors[conflict.conflict_type] || conflictTypeColors.character_vs_character;
        
        return (
          <div key={i} className="p-4 bg-[#2a2a2e] rounded-xl border border-white/[0.05]">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-3">
                <div className={`w-10 h-10 rounded-lg ${typeConfig.bg} flex items-center justify-center`}>
                  <Swords size={16} className={typeConfig.text} />
                </div>
                <div>
                  <span className={`px-2 py-0.5 text-[10px] rounded ${typeConfig.bg} ${typeConfig.text}`}>
                    {typeConfig.label}
                  </span>
                  {conflict.start_chapter !== undefined && (
                    <span className="text-[10px] text-zinc-500 ml-2">
                      第 {conflict.start_chapter + 1} 章
                      {conflict.end_chapter !== undefined && ` - ${conflict.end_chapter + 1} 章`}
                    </span>
                  )}
                </div>
              </div>
              
              {/* 强度指示器 */}
              <div className="flex items-center gap-1">
                {[1, 2, 3, 4, 5].map((level) => (
                  <div
                    key={level}
                    className={`w-1.5 h-3 rounded-full ${
                      level <= conflict.intensity 
                        ? 'bg-red-500' 
                        : 'bg-zinc-700'
                    }`}
                  />
                ))}
              </div>
            </div>
            
            <p className="text-sm text-zinc-200 leading-relaxed mb-3">{conflict.description}</p>
            
            {conflict.parties.length > 0 && (
              <div className="flex flex-wrap gap-1.5 mb-2">
                {conflict.parties.map((party, j) => (
                  <span key={j} className="px-2 py-0.5 text-[10px] bg-red-500/10 text-red-300 rounded">
                    {party}
                  </span>
                ))}
              </div>
            )}
            
            {conflict.resolution && (
              <div className="mt-3 p-2 bg-green-500/10 rounded-lg">
                <span className="text-[9px] text-green-500 uppercase">解决方式</span>
                <p className="text-xs text-green-300 mt-0.5">{conflict.resolution}</p>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}

// ============ 时间线内容 ============

function TimelineContent({ timeline }: { timeline: NarrativeTimelineEventInfo[] }) {
  if (timeline.length === 0) return <EmptyState message="暂无时间线数据" />;

  // 按章节排序
  const sortedTimeline = [...timeline].sort((a, b) => (a.chapter || 0) - (b.chapter || 0));

  return (
    <div className="p-6">
      <div className="relative">
        {/* 时间线 */}
        <div className="absolute left-4 top-0 bottom-0 w-px bg-white/[0.08]" />
        
        <div className="space-y-4">
          {sortedTimeline.map((event, i) => (
            <div key={i} className="relative pl-10">
              {/* 节点圆点 */}
              <div className={`absolute left-2 top-4 w-4 h-4 rounded-full ${
                event.is_flashback ? 'bg-amber-500/30' : 'bg-cyan-500/30'
              } border-2 border-[#1a1a1d]`} />
              
              <div className="p-4 bg-[#2a2a2e] rounded-xl border border-white/[0.05]">
                <div className="flex items-center gap-2 mb-2">
                  <span className="text-sm font-medium text-white">{event.event_name}</span>
                  {event.is_flashback && (
                    <span className="px-1.5 py-0.5 text-[9px] bg-amber-500/20 text-amber-400 rounded">
                      闪回
                    </span>
                  )}
                </div>
                
                <div className="flex flex-wrap gap-3 text-[10px] text-zinc-500 mb-2">
                  {event.time_description && (
                    <span className="flex items-center gap-1">
                      <Clock size={10} />
                      {event.time_description}
                    </span>
                  )}
                  {event.chapter !== undefined && (
                    <span>第 {event.chapter + 1} 章</span>
                  )}
                  {event.duration && (
                    <span>持续：{event.duration}</span>
                  )}
                </div>
                
                {event.related_events.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {event.related_events.map((related, j) => (
                      <span key={j} className="px-2 py-0.5 text-[10px] bg-zinc-700/50 text-zinc-300 rounded">
                        {related}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

// ============ 辅助组件 ============

function StatCard({ 
  icon, 
  label, 
  value, 
  color 
}: { 
  icon: React.ReactNode; 
  label: string; 
  value: number;
  color: string;
}) {
  const colorClasses: Record<string, string> = {
    blue: 'bg-blue-500/20 text-blue-400',
    amber: 'bg-amber-500/20 text-amber-400',
    violet: 'bg-violet-500/20 text-violet-400',
    rose: 'bg-rose-500/20 text-rose-400',
    emerald: 'bg-emerald-500/20 text-emerald-400',
  };

  return (
    <div className="p-4 bg-[#2a2a2e] rounded-xl border border-white/[0.05]">
      <div className={`w-8 h-8 rounded-lg ${colorClasses[color]} flex items-center justify-center mb-2`}>
        {icon}
      </div>
      <div className="text-2xl font-bold text-white">{value}</div>
      <div className="text-[10px] text-zinc-500">{label}</div>
    </div>
  );
}

function EmptyState({ message }: { message: string }) {
  return (
    <div className="flex flex-col items-center justify-center h-60 text-zinc-500">
      <BookOpen size={32} className="mb-2 opacity-30" />
      <p className="text-sm">{message}</p>
    </div>
  );
}

