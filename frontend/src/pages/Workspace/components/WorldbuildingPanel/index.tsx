/**
 * 世界观管理面板
 * 显示世界观设定的各个维度，支持查看和编辑
 */
import { useState, useCallback, useMemo } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/services/api';
import { 
  X, Globe, Search, RefreshCw, Plus,
  ChevronRight, Edit2, Trash2, Save,
  MapPin, Users, Swords, BookOpen, Eye, MessageSquare,
  Clock, Mountain, Building2, Crown, Sparkles, Zap,
  ChevronDown, Palette, Languages
} from 'lucide-react';
import type { 
  WorldbuildingCategory, 
  WorldbuildingData,
  FactionInfo,
  LocationInfo,
  ArtifactInfo,
  CreatureInfo,
  PowerLevel,
  HistoricalEvent,
  FactionCreateRequest,
  FactionUpdateRequest,
} from '@/types/worldbuilding';

interface WorldbuildingPanelProps {
  isOpen: boolean;
  onClose: () => void;
  projectPath: string | null;
}

// 分类配置
const CATEGORIES: { id: WorldbuildingCategory; name: string; icon: React.ReactNode }[] = [
  { id: 'overview', name: '概览', icon: <Globe size={14} /> },
  { id: 'era', name: '时代设定', icon: <Clock size={14} /> },
  { id: 'geography', name: '地理设定', icon: <Mountain size={14} /> },
  { id: 'society', name: '社会体系', icon: <Crown size={14} /> },
  { id: 'power', name: '力量体系', icon: <Zap size={14} /> },
  { id: 'factions', name: '势力组织', icon: <Users size={14} /> },
  { id: 'locations', name: '重要地点', icon: <MapPin size={14} /> },
  { id: 'artifacts', name: '重要物品', icon: <Swords size={14} /> },
  { id: 'creatures', name: '生物种族', icon: <Sparkles size={14} /> },
  { id: 'visual', name: '视觉指南', icon: <Palette size={14} /> },
  { id: 'language', name: '语言术语', icon: <Languages size={14} /> },
];

export default function WorldbuildingPanel({ isOpen, onClose, projectPath }: WorldbuildingPanelProps) {
  const queryClient = useQueryClient();
  const [activeCategory, setActiveCategory] = useState<WorldbuildingCategory>('overview');
  const [searchTerm, setSearchTerm] = useState('');

  // 获取完整世界观数据
  const { data: worldbuildingData, isLoading, refetch } = useQuery({
    queryKey: ['worldbuilding', projectPath],
    queryFn: () => api.getWorldbuilding(),
    enabled: isOpen && !!projectPath,
  });

  if (!isOpen) return null;

  // API返回的data包含chapter_count, chapter_clues, group_data, worldbuilding_data等
  // 实际的世界观数据在worldbuilding_data字段中
  const rawData = worldbuildingData?.data;
  const data = rawData?.worldbuilding_data;

  return (
    <div className="fixed inset-0 z-50 flex">
      {/* 背景遮罩 */}
      <div 
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
        onClick={onClose}
      />
      
      {/* 面板内容 */}
      <div className="relative ml-auto w-full max-w-6xl h-full bg-[#1a1a1d] border-l border-white/[0.08] flex flex-col overflow-hidden animate-slide-in-right">
        {/* 头部 */}
        <div className="h-14 border-b border-white/[0.08] flex items-center justify-between px-6 flex-shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-emerald-500/20 flex items-center justify-center">
              <Globe size={16} className="text-emerald-400" />
            </div>
            <div>
              <h2 className="text-sm font-medium text-white">世界观设定</h2>
              <p className="text-[10px] text-zinc-500">
                {data?.meta?.novel_type || '小说'} · {data?.meta?.world_type || '未知'}
              </p>
            </div>
          </div>
          
          <div className="flex items-center gap-2">
            <button
              onClick={() => refetch()}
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

        {/* 主体内容 */}
        <div className="flex-1 flex overflow-hidden">
          {/* 左侧分类导航 */}
          <div className="w-48 border-r border-white/[0.08] flex flex-col flex-shrink-0">
            <nav className="flex-1 p-3 overflow-y-auto">
              <div className="space-y-1">
                {CATEGORIES.map((cat) => (
                  <button
                    key={cat.id}
                    onClick={() => setActiveCategory(cat.id)}
                    className={`
                      w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-left transition-all
                      ${activeCategory === cat.id 
                        ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30' 
                        : 'text-zinc-400 hover:text-white hover:bg-white/[0.03] border border-transparent'
                      }
                    `}
                  >
                    {cat.icon}
                    <span className="text-xs font-medium">{cat.name}</span>
                    {activeCategory === cat.id && (
                      <ChevronRight size={12} className="ml-auto" />
                    )}
                  </button>
                ))}
              </div>
            </nav>
          </div>

          {/* 右侧内容区 */}
          <div className="flex-1 flex flex-col overflow-hidden">
            {isLoading ? (
              <div className="flex-1 flex items-center justify-center">
                <RefreshCw size={24} className="animate-spin text-emerald-500" />
              </div>
            ) : !data ? (
              <div className="flex-1 flex items-center justify-center">
                <div className="text-center text-zinc-500">
                  <Globe size={48} className="mx-auto mb-4 opacity-30" />
                  <p className="text-sm">暂无世界观数据</p>
                  <p className="text-xs mt-1">请先运行世界观分析</p>
                </div>
              </div>
            ) : (
              <CategoryContent 
                category={activeCategory} 
                data={data}
                searchTerm={searchTerm}
                onSearchChange={setSearchTerm}
                onRefresh={refetch}
              />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

// ============ 分类内容组件 ============

interface CategoryContentProps {
  category: WorldbuildingCategory;
  data: WorldbuildingData;
  searchTerm: string;
  onSearchChange: (term: string) => void;
  onRefresh: () => void;
}

function CategoryContent({ category, data, searchTerm, onSearchChange, onRefresh }: CategoryContentProps) {
  switch (category) {
    case 'overview':
      return <OverviewView data={data} />;
    case 'era':
      return <EraView data={data} onRefresh={onRefresh} />;
    case 'geography':
      return <GeographyView data={data} />;
    case 'society':
      return <SocietyView data={data} onRefresh={onRefresh} />;
    case 'power':
      return <PowerSystemView data={data} onRefresh={onRefresh} />;
    case 'factions':
      return <FactionsView data={data} searchTerm={searchTerm} onSearchChange={onSearchChange} onRefresh={onRefresh} />;
    case 'locations':
      return <LocationsView data={data} searchTerm={searchTerm} onSearchChange={onSearchChange} onRefresh={onRefresh} />;
    case 'artifacts':
      return <ArtifactsView data={data} searchTerm={searchTerm} onSearchChange={onSearchChange} onRefresh={onRefresh} />;
    case 'creatures':
      return <CreaturesView data={data} searchTerm={searchTerm} onSearchChange={onSearchChange} onRefresh={onRefresh} />;
    case 'visual':
      return <VisualGuidelinesView data={data} onRefresh={onRefresh} />;
    case 'language':
      return <LanguageTermsView data={data} onRefresh={onRefresh} />;
    default:
      return null;
  }
}

// ============ 概览视图 ============

function OverviewView({ data }: { data: WorldbuildingData }) {
  const stats = [
    { label: '小说类型', value: data?.meta?.novel_type || '未知', icon: <BookOpen size={14} /> },
    { label: '世界类型', value: data?.meta?.world_type || '未知', icon: <Globe size={14} /> },
    { label: '分析置信度', value: `${data?.meta?.analysis_confidence || 0}%`, icon: <Eye size={14} /> },
    { label: '势力组织', value: data?.factions?.length || 0, icon: <Users size={14} /> },
    { label: '重要地点', value: data?.locations?.length || 0, icon: <MapPin size={14} /> },
    { label: '重要物品', value: data?.artifacts?.length || 0, icon: <Swords size={14} /> },
    { label: '生物种族', value: data?.creatures?.length || 0, icon: <Sparkles size={14} /> },
    { label: '力量等级', value: data?.power_system?.levels?.length || 0, icon: <Zap size={14} /> },
  ];

  return (
    <div className="flex-1 overflow-y-auto custom-scrollbar p-6">
      <h3 className="text-lg font-semibold text-white mb-6">世界观概览</h3>
      
      {/* 统计卡片 */}
      <div className="grid grid-cols-4 gap-4 mb-8">
        {stats.map((stat, i) => (
          <div key={i} className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
            <div className="flex items-center gap-2 text-zinc-500 mb-2">
              {stat.icon}
              <span className="text-[10px] uppercase tracking-wider">{stat.label}</span>
            </div>
            <div className="text-xl font-semibold text-white">{stat.value}</div>
          </div>
        ))}
      </div>

      {/* 时代背景简述 */}
      {data.era && (
        <div className="mb-6">
          <h4 className="text-sm font-medium text-zinc-400 mb-3">时代背景</h4>
          <div className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
            <div className="flex items-center gap-2 mb-2">
              <span className="px-2 py-0.5 text-[10px] bg-amber-500/20 text-amber-400 rounded">
                {data.era.period_type || '未知时代'}
              </span>
              <span className="text-sm font-medium text-white">{data.era.period_name}</span>
            </div>
            <p className="text-sm text-zinc-400 leading-relaxed">{data.era.time_description}</p>
          </div>
        </div>
      )}

      {/* 力量体系简述 */}
      {data.power_system && data.power_system.system_name && (
        <div className="mb-6">
          <h4 className="text-sm font-medium text-zinc-400 mb-3">力量体系</h4>
          <div className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
            <div className="flex items-center gap-2 mb-2">
              <span className="px-2 py-0.5 text-[10px] bg-violet-500/20 text-violet-400 rounded">
                {data.power_system.system_type || '未知类型'}
              </span>
              <span className="text-sm font-medium text-white">{data.power_system.system_name}</span>
            </div>
            <p className="text-sm text-zinc-400">{data.power_system.power_source}</p>
          </div>
        </div>
      )}

      {/* 视觉美学 */}
      {data.visual_guidelines && (
        <div>
          <h4 className="text-sm font-medium text-zinc-400 mb-3">视觉风格</h4>
          <div className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
            <p className="text-sm text-zinc-300 mb-3">{data.visual_guidelines.overall_aesthetic}</p>
            {data.visual_guidelines.aesthetic_keywords?.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {data.visual_guidelines.aesthetic_keywords.map((keyword, i) => (
                  <span key={i} className="px-2 py-1 text-[10px] bg-emerald-500/10 text-emerald-400 rounded-lg">
                    {keyword}
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* 分析备注 */}
      {data?.meta?.extraction_notes?.length > 0 && (
        <div className="mt-6 p-4 bg-zinc-800/50 rounded-xl border border-white/[0.05]">
          <h4 className="text-[10px] uppercase tracking-wider text-zinc-500 mb-2">分析备注</h4>
          <ul className="space-y-1">
            {data.meta.extraction_notes.map((note, i) => (
              <li key={i} className="text-xs text-zinc-400">• {note}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

// ============ 时代设定视图 ============

function EraView({ data, onRefresh }: { data: WorldbuildingData; onRefresh: () => void }) {
  const era = data.era;
  
  return (
    <div className="flex-1 overflow-y-auto custom-scrollbar p-6">
      <div className="flex items-center justify-between mb-6">
        <h3 className="text-lg font-semibold text-white">时代设定</h3>
      </div>

      {/* 基本信息 */}
      <div className="grid grid-cols-3 gap-4 mb-6">
        <InfoCard label="时代类型" value={era?.period_type || '未知'} />
        <InfoCard label="时代名称" value={era?.period_name || '未知'} />
        <InfoCard label="时间描述" value={era?.time_description || '无'} />
      </div>

      {/* 历史事件 */}
      <div>
        <div className="flex items-center justify-between mb-4">
          <h4 className="text-sm font-medium text-zinc-400">历史事件 ({era?.historical_events?.length || 0})</h4>
        </div>
        
        {era?.historical_events?.length > 0 ? (
          <div className="space-y-3">
            {era.historical_events.map((event, i) => (
              <div key={i} className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
                <div className="flex items-center gap-2 mb-2">
                  <Clock size={14} className="text-amber-400" />
                  <span className="text-sm font-medium text-white">{event.name}</span>
                  {event.time && (
                    <span className="text-[10px] text-zinc-500">({event.time})</span>
                  )}
                </div>
                <p className="text-sm text-zinc-400 mb-2">{event.description}</p>
                {event.impact && (
                  <p className="text-xs text-zinc-500">影响：{event.impact}</p>
                )}
              </div>
            ))}
          </div>
        ) : (
          <EmptyState message="暂无历史事件" />
        )}
      </div>
    </div>
  );
}

// ============ 地理设定视图 ============

function GeographyView({ data }: { data: WorldbuildingData }) {
  const geography = data.geography;
  
  return (
    <div className="flex-1 overflow-y-auto custom-scrollbar p-6">
      <h3 className="text-lg font-semibold text-white mb-6">地理设定</h3>

      {/* 世界范围 */}
      <div className="mb-6">
        <h4 className="text-sm font-medium text-zinc-400 mb-3">世界范围</h4>
        <div className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
          <p className="text-sm text-zinc-300">{geography?.world_scope || '未知'}</p>
        </div>
      </div>

      {/* 主要区域 */}
      {geography?.main_regions?.length > 0 && (
        <div className="mb-6">
          <h4 className="text-sm font-medium text-zinc-400 mb-3">主要区域 ({geography.main_regions.length})</h4>
          <div className="grid grid-cols-2 gap-3">
            {geography.main_regions.map((region, i) => (
              <div key={i} className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
                <div className="flex items-center gap-2 mb-2">
                  <Mountain size={14} className="text-emerald-400" />
                  <span className="text-sm font-medium text-white">
                    {typeof region === 'string' ? region : region.name}
                  </span>
                </div>
                {typeof region !== 'string' && region.description && (
                  <p className="text-xs text-zinc-400">{region.description}</p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 特殊地点 */}
      {geography?.special_locations?.length > 0 && (
        <div>
          <h4 className="text-sm font-medium text-zinc-400 mb-3">特殊地点</h4>
          <div className="flex flex-wrap gap-2">
            {geography.special_locations.map((loc, i) => (
              <span key={i} className="px-3 py-1.5 text-xs bg-[#222225] text-zinc-300 rounded-lg border border-white/[0.05]">
                {typeof loc === 'string' ? loc : loc.name}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ============ 社会体系视图 ============

function SocietyView({ data, onRefresh }: { data: WorldbuildingData; onRefresh: () => void }) {
  const society = data.society;
  
  return (
    <div className="flex-1 overflow-y-auto custom-scrollbar p-6">
      <h3 className="text-lg font-semibold text-white mb-6">社会体系</h3>

      {/* 政治结构 */}
      <div className="mb-6">
        <h4 className="text-sm font-medium text-zinc-400 mb-3">政治结构</h4>
        <div className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
          <p className="text-sm text-zinc-300">{society?.political_structure || '未知'}</p>
        </div>
      </div>

      {/* 社会阶层 */}
      {society?.social_classes?.length > 0 && (
        <div className="mb-6">
          <h4 className="text-sm font-medium text-zinc-400 mb-3">社会阶层 ({society.social_classes.length})</h4>
          <div className="space-y-2">
            {society.social_classes.map((cls, i) => (
              <div key={i} className="p-3 bg-[#222225] rounded-lg border border-white/[0.05] flex items-center justify-between">
                <div>
                  <span className="text-sm font-medium text-white">{cls.name}</span>
                  {cls.characteristics && (
                    <p className="text-xs text-zinc-500 mt-0.5">{cls.characteristics}</p>
                  )}
                </div>
                {cls.population_ratio && (
                  <span className="text-[10px] text-zinc-500">{cls.population_ratio}</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 文化习俗 */}
      {society?.cultural_practices?.length > 0 && (
        <div>
          <h4 className="text-sm font-medium text-zinc-400 mb-3">文化习俗 ({society.cultural_practices.length})</h4>
          <div className="space-y-2">
            {society.cultural_practices.map((practice, i) => (
              <div key={i} className="p-3 bg-[#222225] rounded-lg border border-white/[0.05]">
                <div className="flex items-center gap-2 mb-1">
                  <span className="text-sm font-medium text-white">{practice.name}</span>
                  <span className="px-1.5 py-0.5 text-[9px] bg-blue-500/20 text-blue-400 rounded">
                    {practice.practice_type}
                  </span>
                </div>
                <p className="text-xs text-zinc-400">{practice.description}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ============ 力量体系视图 ============

function PowerSystemView({ data, onRefresh }: { data: WorldbuildingData; onRefresh: () => void }) {
  const powerSystem = data.power_system;
  
  return (
    <div className="flex-1 overflow-y-auto custom-scrollbar p-6">
      <h3 className="text-lg font-semibold text-white mb-6">力量体系</h3>

      {/* 基本信息 */}
      <div className="grid grid-cols-3 gap-4 mb-6">
        <InfoCard label="体系类型" value={powerSystem?.system_type || '未知'} />
        <InfoCard label="体系名称" value={powerSystem?.system_name || '未知'} />
        <InfoCard label="力量来源" value={powerSystem?.power_source || '未知'} />
      </div>

      {/* 境界等级 */}
      {powerSystem?.levels?.length > 0 && (
        <div className="mb-6">
          <h4 className="text-sm font-medium text-zinc-400 mb-3">境界等级 ({powerSystem.levels.length})</h4>
          <div className="space-y-2">
            {powerSystem.levels.map((level, i) => (
              <div key={i} className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
                <div className="flex items-center gap-2 mb-2">
                  <span className="w-6 h-6 rounded-full bg-violet-500/20 text-violet-400 text-xs font-bold flex items-center justify-center">
                    {level.level_number || i + 1}
                  </span>
                  <span className="text-sm font-medium text-white">{level.name}</span>
                </div>
                {level.description && (
                  <p className="text-xs text-zinc-400 mb-2">{level.description}</p>
                )}
                {level.abilities?.length > 0 && (
                  <div className="flex flex-wrap gap-1">
                    {level.abilities.map((ability, j) => (
                      <span key={j} className="px-2 py-0.5 text-[9px] bg-violet-500/10 text-violet-300 rounded">
                        {ability}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 规则与限制 */}
      {powerSystem?.rules_and_limits?.length > 0 && (
        <div>
          <h4 className="text-sm font-medium text-zinc-400 mb-3">规则与限制</h4>
          <div className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
            <ul className="space-y-2">
              {powerSystem.rules_and_limits.map((rule, i) => (
                <li key={i} className="text-sm text-zinc-300 flex items-start gap-2">
                  <span className="text-amber-400 mt-0.5">•</span>
                  {rule}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}

// ============ 势力组织视图 ============

function FactionsView({ data, searchTerm, onSearchChange, onRefresh }: { 
  data: WorldbuildingData; 
  searchTerm: string;
  onSearchChange: (term: string) => void;
  onRefresh: () => void;
}) {
  const [selectedFaction, setSelectedFaction] = useState<FactionInfo | null>(null);
  const queryClient = useQueryClient();

  const filteredFactions = useMemo(() => {
    if (!searchTerm) return data.factions || [];
    return (data.factions || []).filter(f => 
      f.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      f.description?.toLowerCase().includes(searchTerm.toLowerCase())
    );
  }, [data.factions, searchTerm]);

  // 删除势力
  const deleteMutation = useMutation({
    mutationFn: (name: string) => api.deleteFaction(name),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['worldbuilding'] });
      setSelectedFaction(null);
      onRefresh();
    },
  });

  const handleDelete = useCallback(() => {
    if (selectedFaction && confirm(`确定要删除势力「${selectedFaction.name}」吗？`)) {
      deleteMutation.mutate(selectedFaction.name);
    }
  }, [selectedFaction, deleteMutation]);

  return (
    <div className="flex-1 flex overflow-hidden">
      {/* 左侧列表 */}
      <div className="w-72 border-r border-white/[0.08] flex flex-col">
        {/* 搜索 */}
        <div className="p-4 border-b border-white/[0.08]">
          <div className="relative">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500" />
            <input
              type="text"
              placeholder="搜索势力..."
              value={searchTerm}
              onChange={(e) => onSearchChange(e.target.value)}
              className="w-full h-9 pl-9 pr-3 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white placeholder:text-zinc-600 focus:outline-none focus:border-emerald-500/50"
            />
          </div>
          <div className="text-[10px] text-zinc-500 mt-2">
            共 {filteredFactions.length} 个势力
          </div>
        </div>

        {/* 列表 */}
        <div className="flex-1 overflow-y-auto custom-scrollbar p-2">
          {filteredFactions.length === 0 ? (
            <EmptyState message="暂无势力数据" />
          ) : (
            <div className="space-y-1">
              {filteredFactions.map((faction) => (
                <button
                  key={faction.name}
                  onClick={() => setSelectedFaction(faction)}
                  className={`
                    w-full text-left p-3 rounded-lg transition-all
                    ${selectedFaction?.name === faction.name
                      ? 'bg-emerald-500/15 border border-emerald-500/30'
                      : 'hover:bg-white/[0.03] border border-transparent'
                    }
                  `}
                >
                  <div className="flex items-center gap-2">
                    <div className="w-8 h-8 rounded-lg bg-blue-500/20 flex items-center justify-center">
                      <Users size={14} className="text-blue-400" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="text-sm font-medium text-white truncate">{faction.name}</div>
                      <div className="text-[10px] text-zinc-500 truncate">
                        {faction.faction_type || '组织'}
                        {faction.leader && ` · ${faction.leader}`}
                      </div>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* 右侧详情 */}
      <div className="flex-1 overflow-y-auto custom-scrollbar">
        {selectedFaction ? (
          <FactionDetail 
            faction={selectedFaction} 
            onDelete={handleDelete}
            isDeleting={deleteMutation.isPending}
          />
        ) : (
          <div className="flex-1 h-full flex items-center justify-center">
            <div className="text-center text-zinc-500">
              <Users size={48} className="mx-auto mb-4 opacity-30" />
              <p className="text-sm">选择一个势力查看详情</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function FactionDetail({ faction, onDelete, isDeleting }: { 
  faction: FactionInfo; 
  onDelete: () => void;
  isDeleting: boolean;
}) {
  return (
    <div className="p-6">
      {/* 头部 */}
      <div className="flex items-start justify-between mb-6">
        <div className="flex items-center gap-4">
          <div className="w-14 h-14 rounded-xl bg-blue-500/20 flex items-center justify-center">
            <Users size={24} className="text-blue-400" />
          </div>
          <div>
            <h3 className="text-xl font-semibold text-white">{faction.name}</h3>
            <div className="flex items-center gap-2 mt-1">
              <span className="px-2 py-0.5 text-[10px] bg-blue-500/20 text-blue-400 rounded">
                {faction.faction_type || '组织'}
              </span>
              {faction.power_level && (
                <span className="px-2 py-0.5 text-[10px] bg-amber-500/20 text-amber-400 rounded">
                  {faction.power_level}
                </span>
              )}
            </div>
          </div>
        </div>
        <button
          onClick={onDelete}
          disabled={isDeleting}
          className="p-2 text-zinc-500 hover:text-red-400 rounded-lg hover:bg-red-500/10 transition-colors disabled:opacity-50"
          title="删除"
        >
          <Trash2 size={16} />
        </button>
      </div>

      {/* 描述 */}
      {faction.description && (
        <div className="mb-6">
          <h4 className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider mb-2">描述</h4>
          <p className="text-sm text-zinc-300 leading-relaxed">{faction.description}</p>
        </div>
      )}

      {/* 详细信息 */}
      <div className="grid grid-cols-2 gap-4 mb-6">
        {faction.leader && (
          <InfoField label="领导者" value={faction.leader} />
        )}
        {faction.headquarters && (
          <InfoField label="总部" value={faction.headquarters} />
        )}
        {faction.territory && (
          <InfoField label="领地" value={faction.territory} />
        )}
        {faction.ideology && (
          <InfoField label="理念" value={faction.ideology} />
        )}
      </div>

      {/* 成员 */}
      {faction.notable_members?.length > 0 && (
        <div className="mb-6">
          <h4 className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider mb-2">核心成员</h4>
          <div className="flex flex-wrap gap-2">
            {faction.notable_members.map((member, i) => (
              <span key={i} className="px-2.5 py-1 text-xs bg-[#2a2a2e] text-zinc-300 rounded-lg">
                {member}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* 关系 */}
      <div className="grid grid-cols-2 gap-4">
        {faction.allies?.length > 0 && (
          <div>
            <h4 className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider mb-2">盟友</h4>
            <div className="flex flex-wrap gap-1.5">
              {faction.allies.map((ally, i) => (
                <span key={i} className="px-2 py-0.5 text-[10px] bg-green-500/10 text-green-400 rounded">
                  {ally}
                </span>
              ))}
            </div>
          </div>
        )}
        {faction.enemies?.length > 0 && (
          <div>
            <h4 className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider mb-2">敌对</h4>
            <div className="flex flex-wrap gap-1.5">
              {faction.enemies.map((enemy, i) => (
                <span key={i} className="px-2 py-0.5 text-[10px] bg-red-500/10 text-red-400 rounded">
                  {enemy}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// ============ 重要地点视图 ============

function LocationsView({ data, searchTerm, onSearchChange, onRefresh }: { 
  data: WorldbuildingData; 
  searchTerm: string;
  onSearchChange: (term: string) => void;
  onRefresh: () => void;
}) {
  const [selectedLocation, setSelectedLocation] = useState<LocationInfo | null>(null);
  const queryClient = useQueryClient();

  const filteredLocations = useMemo(() => {
    if (!searchTerm) return data.locations || [];
    return (data.locations || []).filter(l => 
      l.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      l.description?.toLowerCase().includes(searchTerm.toLowerCase())
    );
  }, [data.locations, searchTerm]);

  const deleteMutation = useMutation({
    mutationFn: (name: string) => api.deleteLocation(name),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['worldbuilding'] });
      setSelectedLocation(null);
      onRefresh();
    },
  });

  return (
    <div className="flex-1 flex overflow-hidden">
      {/* 左侧列表 */}
      <div className="w-72 border-r border-white/[0.08] flex flex-col">
        <div className="p-4 border-b border-white/[0.08]">
          <div className="relative">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500" />
            <input
              type="text"
              placeholder="搜索地点..."
              value={searchTerm}
              onChange={(e) => onSearchChange(e.target.value)}
              className="w-full h-9 pl-9 pr-3 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white placeholder:text-zinc-600 focus:outline-none focus:border-emerald-500/50"
            />
          </div>
          <div className="text-[10px] text-zinc-500 mt-2">
            共 {filteredLocations.length} 个地点
          </div>
        </div>

        <div className="flex-1 overflow-y-auto custom-scrollbar p-2">
          {filteredLocations.length === 0 ? (
            <EmptyState message="暂无地点数据" />
          ) : (
            <div className="space-y-1">
              {filteredLocations.map((location) => (
                <button
                  key={location.name}
                  onClick={() => setSelectedLocation(location)}
                  className={`
                    w-full text-left p-3 rounded-lg transition-all
                    ${selectedLocation?.name === location.name
                      ? 'bg-emerald-500/15 border border-emerald-500/30'
                      : 'hover:bg-white/[0.03] border border-transparent'
                    }
                  `}
                >
                  <div className="flex items-center gap-2">
                    <div className="w-8 h-8 rounded-lg bg-emerald-500/20 flex items-center justify-center">
                      <MapPin size={14} className="text-emerald-400" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="text-sm font-medium text-white truncate">{location.name}</div>
                      <div className="text-[10px] text-zinc-500 truncate">
                        {location.location_type || '地点'}
                        {location.region && ` · ${location.region}`}
                      </div>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* 右侧详情 */}
      <div className="flex-1 overflow-y-auto custom-scrollbar">
        {selectedLocation ? (
          <LocationDetail 
            location={selectedLocation} 
            onDelete={() => {
              if (confirm(`确定要删除地点「${selectedLocation.name}」吗？`)) {
                deleteMutation.mutate(selectedLocation.name);
              }
            }}
            isDeleting={deleteMutation.isPending}
          />
        ) : (
          <div className="flex-1 h-full flex items-center justify-center">
            <div className="text-center text-zinc-500">
              <MapPin size={48} className="mx-auto mb-4 opacity-30" />
              <p className="text-sm">选择一个地点查看详情</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function LocationDetail({ location, onDelete, isDeleting }: { 
  location: LocationInfo; 
  onDelete: () => void;
  isDeleting: boolean;
}) {
  return (
    <div className="p-6">
      <div className="flex items-start justify-between mb-6">
        <div className="flex items-center gap-4">
          <div className="w-14 h-14 rounded-xl bg-emerald-500/20 flex items-center justify-center">
            <MapPin size={24} className="text-emerald-400" />
          </div>
          <div>
            <h3 className="text-xl font-semibold text-white">{location.name}</h3>
            <div className="flex items-center gap-2 mt-1">
              <span className="px-2 py-0.5 text-[10px] bg-emerald-500/20 text-emerald-400 rounded">
                {location.location_type || '地点'}
              </span>
              {location.region && (
                <span className="text-[10px] text-zinc-500">{location.region}</span>
              )}
            </div>
          </div>
        </div>
        <button
          onClick={onDelete}
          disabled={isDeleting}
          className="p-2 text-zinc-500 hover:text-red-400 rounded-lg hover:bg-red-500/10 transition-colors disabled:opacity-50"
        >
          <Trash2 size={16} />
        </button>
      </div>

      {location.description && (
        <div className="mb-6">
          <h4 className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider mb-2">描述</h4>
          <p className="text-sm text-zinc-300 leading-relaxed">{location.description}</p>
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 mb-6">
        {location.importance && <InfoField label="重要性" value={location.importance} />}
        {location.atmosphere && <InfoField label="氛围" value={location.atmosphere} />}
      </div>

      {location.features?.length > 0 && (
        <div className="mb-6">
          <h4 className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider mb-2">特征</h4>
          <div className="flex flex-wrap gap-2">
            {location.features.map((f, i) => (
              <span key={i} className="px-2.5 py-1 text-xs bg-[#2a2a2e] text-zinc-300 rounded-lg">{f}</span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ============ 重要物品视图 ============

function ArtifactsView({ data, searchTerm, onSearchChange, onRefresh }: { 
  data: WorldbuildingData; 
  searchTerm: string;
  onSearchChange: (term: string) => void;
  onRefresh: () => void;
}) {
  const [selectedArtifact, setSelectedArtifact] = useState<ArtifactInfo | null>(null);
  const queryClient = useQueryClient();

  const filteredArtifacts = useMemo(() => {
    if (!searchTerm) return data.artifacts || [];
    return (data.artifacts || []).filter(a => 
      a.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      a.description?.toLowerCase().includes(searchTerm.toLowerCase())
    );
  }, [data.artifacts, searchTerm]);

  const deleteMutation = useMutation({
    mutationFn: (name: string) => api.deleteArtifact(name),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['worldbuilding'] });
      setSelectedArtifact(null);
      onRefresh();
    },
  });

  return (
    <div className="flex-1 flex overflow-hidden">
      <div className="w-72 border-r border-white/[0.08] flex flex-col">
        <div className="p-4 border-b border-white/[0.08]">
          <div className="relative">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500" />
            <input
              type="text"
              placeholder="搜索物品..."
              value={searchTerm}
              onChange={(e) => onSearchChange(e.target.value)}
              className="w-full h-9 pl-9 pr-3 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white placeholder:text-zinc-600 focus:outline-none focus:border-emerald-500/50"
            />
          </div>
          <div className="text-[10px] text-zinc-500 mt-2">
            共 {filteredArtifacts.length} 个物品
          </div>
        </div>

        <div className="flex-1 overflow-y-auto custom-scrollbar p-2">
          {filteredArtifacts.length === 0 ? (
            <EmptyState message="暂无物品数据" />
          ) : (
            <div className="space-y-1">
              {filteredArtifacts.map((artifact) => (
                <button
                  key={artifact.name}
                  onClick={() => setSelectedArtifact(artifact)}
                  className={`
                    w-full text-left p-3 rounded-lg transition-all
                    ${selectedArtifact?.name === artifact.name
                      ? 'bg-emerald-500/15 border border-emerald-500/30'
                      : 'hover:bg-white/[0.03] border border-transparent'
                    }
                  `}
                >
                  <div className="flex items-center gap-2">
                    <div className="w-8 h-8 rounded-lg bg-amber-500/20 flex items-center justify-center">
                      <Swords size={14} className="text-amber-400" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="text-sm font-medium text-white truncate">{artifact.name}</div>
                      <div className="text-[10px] text-zinc-500 truncate">
                        {artifact.artifact_type || '物品'}
                        {artifact.rarity && ` · ${artifact.rarity}`}
                      </div>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto custom-scrollbar">
        {selectedArtifact ? (
          <ArtifactDetail 
            artifact={selectedArtifact} 
            onDelete={() => {
              if (confirm(`确定要删除物品「${selectedArtifact.name}」吗？`)) {
                deleteMutation.mutate(selectedArtifact.name);
              }
            }}
            isDeleting={deleteMutation.isPending}
          />
        ) : (
          <div className="flex-1 h-full flex items-center justify-center">
            <div className="text-center text-zinc-500">
              <Swords size={48} className="mx-auto mb-4 opacity-30" />
              <p className="text-sm">选择一个物品查看详情</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function ArtifactDetail({ artifact, onDelete, isDeleting }: { 
  artifact: ArtifactInfo; 
  onDelete: () => void;
  isDeleting: boolean;
}) {
  return (
    <div className="p-6">
      <div className="flex items-start justify-between mb-6">
        <div className="flex items-center gap-4">
          <div className="w-14 h-14 rounded-xl bg-amber-500/20 flex items-center justify-center">
            <Swords size={24} className="text-amber-400" />
          </div>
          <div>
            <h3 className="text-xl font-semibold text-white">{artifact.name}</h3>
            <div className="flex items-center gap-2 mt-1">
              <span className="px-2 py-0.5 text-[10px] bg-amber-500/20 text-amber-400 rounded">
                {artifact.artifact_type || '物品'}
              </span>
              {artifact.rarity && (
                <span className="px-2 py-0.5 text-[10px] bg-violet-500/20 text-violet-400 rounded">
                  {artifact.rarity}
                </span>
              )}
            </div>
          </div>
        </div>
        <button
          onClick={onDelete}
          disabled={isDeleting}
          className="p-2 text-zinc-500 hover:text-red-400 rounded-lg hover:bg-red-500/10 transition-colors disabled:opacity-50"
        >
          <Trash2 size={16} />
        </button>
      </div>

      {artifact.description && (
        <div className="mb-6">
          <h4 className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider mb-2">描述</h4>
          <p className="text-sm text-zinc-300 leading-relaxed">{artifact.description}</p>
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 mb-6">
        {artifact.current_owner && <InfoField label="当前拥有者" value={artifact.current_owner} />}
        {artifact.origin && <InfoField label="来源" value={artifact.origin} />}
      </div>

      {artifact.abilities?.length > 0 && (
        <div>
          <h4 className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider mb-2">能力</h4>
          <div className="flex flex-wrap gap-2">
            {artifact.abilities.map((ability, i) => (
              <span key={i} className="px-2.5 py-1 text-xs bg-violet-500/10 text-violet-300 rounded-lg">
                {ability}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ============ 生物种族视图 ============

function CreaturesView({ data, searchTerm, onSearchChange, onRefresh }: { 
  data: WorldbuildingData; 
  searchTerm: string;
  onSearchChange: (term: string) => void;
  onRefresh: () => void;
}) {
  const [selectedCreature, setSelectedCreature] = useState<CreatureInfo | null>(null);
  const queryClient = useQueryClient();

  const filteredCreatures = useMemo(() => {
    if (!searchTerm) return data.creatures || [];
    return (data.creatures || []).filter(c => 
      c.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      c.description?.toLowerCase().includes(searchTerm.toLowerCase())
    );
  }, [data.creatures, searchTerm]);

  const deleteMutation = useMutation({
    mutationFn: (name: string) => api.deleteCreature(name),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['worldbuilding'] });
      setSelectedCreature(null);
      onRefresh();
    },
  });

  return (
    <div className="flex-1 flex overflow-hidden">
      <div className="w-72 border-r border-white/[0.08] flex flex-col">
        <div className="p-4 border-b border-white/[0.08]">
          <div className="relative">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500" />
            <input
              type="text"
              placeholder="搜索生物..."
              value={searchTerm}
              onChange={(e) => onSearchChange(e.target.value)}
              className="w-full h-9 pl-9 pr-3 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white placeholder:text-zinc-600 focus:outline-none focus:border-emerald-500/50"
            />
          </div>
          <div className="text-[10px] text-zinc-500 mt-2">
            共 {filteredCreatures.length} 种生物
          </div>
        </div>

        <div className="flex-1 overflow-y-auto custom-scrollbar p-2">
          {filteredCreatures.length === 0 ? (
            <EmptyState message="暂无生物数据" />
          ) : (
            <div className="space-y-1">
              {filteredCreatures.map((creature) => (
                <button
                  key={creature.name}
                  onClick={() => setSelectedCreature(creature)}
                  className={`
                    w-full text-left p-3 rounded-lg transition-all
                    ${selectedCreature?.name === creature.name
                      ? 'bg-emerald-500/15 border border-emerald-500/30'
                      : 'hover:bg-white/[0.03] border border-transparent'
                    }
                  `}
                >
                  <div className="flex items-center gap-2">
                    <div className="w-8 h-8 rounded-lg bg-rose-500/20 flex items-center justify-center">
                      <Sparkles size={14} className="text-rose-400" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="text-sm font-medium text-white truncate">{creature.name}</div>
                      <div className="text-[10px] text-zinc-500 truncate">
                        {creature.creature_type || '生物'}
                        {creature.threat_level && ` · ${creature.threat_level}`}
                      </div>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto custom-scrollbar">
        {selectedCreature ? (
          <CreatureDetail 
            creature={selectedCreature} 
            onDelete={() => {
              if (confirm(`确定要删除生物「${selectedCreature.name}」吗？`)) {
                deleteMutation.mutate(selectedCreature.name);
              }
            }}
            isDeleting={deleteMutation.isPending}
          />
        ) : (
          <div className="flex-1 h-full flex items-center justify-center">
            <div className="text-center text-zinc-500">
              <Sparkles size={48} className="mx-auto mb-4 opacity-30" />
              <p className="text-sm">选择一个生物查看详情</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function CreatureDetail({ creature, onDelete, isDeleting }: { 
  creature: CreatureInfo; 
  onDelete: () => void;
  isDeleting: boolean;
}) {
  return (
    <div className="p-6">
      <div className="flex items-start justify-between mb-6">
        <div className="flex items-center gap-4">
          <div className="w-14 h-14 rounded-xl bg-rose-500/20 flex items-center justify-center">
            <Sparkles size={24} className="text-rose-400" />
          </div>
          <div>
            <h3 className="text-xl font-semibold text-white">{creature.name}</h3>
            <div className="flex items-center gap-2 mt-1">
              <span className="px-2 py-0.5 text-[10px] bg-rose-500/20 text-rose-400 rounded">
                {creature.creature_type || '生物'}
              </span>
              {creature.threat_level && (
                <span className="px-2 py-0.5 text-[10px] bg-red-500/20 text-red-400 rounded">
                  {creature.threat_level}
                </span>
              )}
            </div>
          </div>
        </div>
        <button
          onClick={onDelete}
          disabled={isDeleting}
          className="p-2 text-zinc-500 hover:text-red-400 rounded-lg hover:bg-red-500/10 transition-colors disabled:opacity-50"
        >
          <Trash2 size={16} />
        </button>
      </div>

      {creature.description && (
        <div className="mb-6">
          <h4 className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider mb-2">描述</h4>
          <p className="text-sm text-zinc-300 leading-relaxed">{creature.description}</p>
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 mb-6">
        {creature.habitat && <InfoField label="栖息地" value={creature.habitat} />}
        {creature.relation_to_humans && <InfoField label="与人类关系" value={creature.relation_to_humans} />}
      </div>

      {creature.abilities?.length > 0 && (
        <div className="mb-6">
          <h4 className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider mb-2">能力</h4>
          <div className="flex flex-wrap gap-2">
            {creature.abilities.map((ability, i) => (
              <span key={i} className="px-2.5 py-1 text-xs bg-rose-500/10 text-rose-300 rounded-lg">
                {ability}
              </span>
            ))}
          </div>
        </div>
      )}

      {creature.notable_individuals?.length > 0 && (
        <div>
          <h4 className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider mb-2">知名个体</h4>
          <div className="flex flex-wrap gap-2">
            {creature.notable_individuals.map((ind, i) => (
              <span key={i} className="px-2.5 py-1 text-xs bg-[#2a2a2e] text-zinc-300 rounded-lg">
                {ind}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ============ 视觉指南视图 ============

function VisualGuidelinesView({ data, onRefresh }: { data: WorldbuildingData; onRefresh: () => void }) {
  const visual = data.visual_guidelines;
  
  return (
    <div className="flex-1 overflow-y-auto custom-scrollbar p-6">
      <h3 className="text-lg font-semibold text-white mb-6">视觉指南</h3>

      {/* 整体美学 */}
      {visual?.overall_aesthetic && (
        <div className="mb-6">
          <h4 className="text-sm font-medium text-zinc-400 mb-3">整体美学风格</h4>
          <div className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
            <p className="text-sm text-zinc-300 leading-relaxed">{visual.overall_aesthetic}</p>
          </div>
        </div>
      )}

      {/* 风格详情 */}
      <div className="grid grid-cols-2 gap-4 mb-6">
        {visual?.architecture_style && (
          <div className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
            <h5 className="text-[10px] uppercase tracking-wider text-zinc-500 mb-2">建筑风格</h5>
            <p className="text-sm text-zinc-300">{visual.architecture_style}</p>
          </div>
        )}
        {visual?.clothing_style && (
          <div className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
            <h5 className="text-[10px] uppercase tracking-wider text-zinc-500 mb-2">服饰风格</h5>
            <p className="text-sm text-zinc-300">{visual.clothing_style}</p>
          </div>
        )}
        {visual?.weapon_style && (
          <div className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
            <h5 className="text-[10px] uppercase tracking-wider text-zinc-500 mb-2">武器风格</h5>
            <p className="text-sm text-zinc-300">{visual.weapon_style}</p>
          </div>
        )}
        {visual?.lighting_atmosphere && (
          <div className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
            <h5 className="text-[10px] uppercase tracking-wider text-zinc-500 mb-2">光影氛围</h5>
            <p className="text-sm text-zinc-300">{visual.lighting_atmosphere}</p>
          </div>
        )}
      </div>

      {/* 主色调 */}
      {visual?.color_palette?.length > 0 && (
        <div className="mb-6">
          <h4 className="text-sm font-medium text-zinc-400 mb-3">主色调</h4>
          <div className="flex flex-wrap gap-2">
            {visual.color_palette.map((color, i) => (
              <span key={i} className="px-3 py-1.5 text-xs bg-[#222225] text-zinc-300 rounded-lg border border-white/[0.05]">
                {color}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* 美学关键词 */}
      {visual?.aesthetic_keywords?.length > 0 && (
        <div className="mb-6">
          <h4 className="text-sm font-medium text-zinc-400 mb-3">美学关键词</h4>
          <div className="flex flex-wrap gap-2">
            {visual.aesthetic_keywords.map((keyword, i) => (
              <span key={i} className="px-3 py-1.5 text-xs bg-emerald-500/10 text-emerald-400 rounded-lg">
                {keyword}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* 参考灵感 */}
      {visual?.reference_inspirations?.length > 0 && (
        <div>
          <h4 className="text-sm font-medium text-zinc-400 mb-3">参考灵感</h4>
          <div className="flex flex-wrap gap-2">
            {visual.reference_inspirations.map((ref, i) => (
              <span key={i} className="px-3 py-1.5 text-xs bg-[#222225] text-zinc-300 rounded-lg border border-white/[0.05]">
                {ref}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ============ 语言术语视图 ============

function LanguageTermsView({ data, onRefresh }: { data: WorldbuildingData; onRefresh: () => void }) {
  const langTerms = data.language_and_terms;
  
  return (
    <div className="flex-1 overflow-y-auto custom-scrollbar p-6">
      <h3 className="text-lg font-semibold text-white mb-6">语言术语</h3>

      {/* 语言风格 */}
      {langTerms?.speech_style && (
        <div className="mb-6">
          <h4 className="text-sm font-medium text-zinc-400 mb-3">语言风格</h4>
          <div className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
            <p className="text-sm text-zinc-300 leading-relaxed">{langTerms.speech_style}</p>
          </div>
        </div>
      )}

      {/* 称谓体系 */}
      {langTerms?.honorifics?.length > 0 && (
        <div className="mb-6">
          <h4 className="text-sm font-medium text-zinc-400 mb-3">称谓体系 ({langTerms.honorifics.length})</h4>
          <div className="space-y-2">
            {langTerms.honorifics.map((h, i) => (
              <div key={i} className="p-3 bg-[#222225] rounded-lg border border-white/[0.05] flex items-center justify-between">
                <div>
                  <span className="text-sm font-medium text-white">{h.term}</span>
                  {h.usage && (
                    <p className="text-xs text-zinc-500 mt-0.5">{h.usage}</p>
                  )}
                </div>
                {h.social_level && (
                  <span className="text-[10px] text-zinc-500">{h.social_level}</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 专有名词 */}
      {langTerms?.special_terms?.length > 0 && (
        <div>
          <h4 className="text-sm font-medium text-zinc-400 mb-3">专有名词 ({langTerms.special_terms.length})</h4>
          <div className="space-y-2">
            {langTerms.special_terms.map((t, i) => (
              <div key={i} className="p-3 bg-[#222225] rounded-lg border border-white/[0.05]">
                <span className="text-sm font-medium text-white">{t.term}</span>
                {t.meaning && (
                  <p className="text-xs text-zinc-400 mt-1">{t.meaning}</p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ============ 辅助组件 ============

function InfoCard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="p-4 bg-[#222225] rounded-xl border border-white/[0.05]">
      <div className="text-[10px] uppercase tracking-wider text-zinc-500 mb-1">{label}</div>
      <div className="text-sm font-medium text-white">{value}</div>
    </div>
  );
}

function InfoField({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <span className="text-[10px] text-zinc-500">{label}</span>
      <p className="text-sm text-zinc-200 mt-0.5">{value}</p>
    </div>
  );
}

function EmptyState({ message }: { message: string }) {
  return (
    <div className="flex items-center justify-center h-32 text-zinc-500">
      <p className="text-sm">{message}</p>
    </div>
  );
}

