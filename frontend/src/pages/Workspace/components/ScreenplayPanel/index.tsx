/**
 * 剧情改编面板
 * 显示剧本摘要、集数列表、场景详情
 */
import { useState, useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/services/api';
import { 
  X, Film, Play, Clock, MapPin, Users, 
  ChevronRight, ChevronDown, MessageSquare,
  Clapperboard, Theater, Sparkles
} from 'lucide-react';
import type { 
  ScreenplayEpisodeInfo, 
  ScreenplaySceneInfo,
  ScreenplayCharacterStatsInfo,
  ScreenplayMetaInfo 
} from '@/types/screenplay';

interface ScreenplayPanelProps {
  isOpen: boolean;
  onClose: () => void;
  projectPath: string | null;
}

// 改编风格标签
const adaptationStyleLabels: Record<string, { label: string; color: string }> = {
  faithful: { label: '忠实原著', color: 'text-blue-400 bg-blue-500/20' },
  condensed: { label: '精简改编', color: 'text-violet-400 bg-violet-500/20' },
  expanded: { label: '扩展改编', color: 'text-amber-400 bg-amber-500/20' },
  reimagined: { label: '重新构想', color: 'text-rose-400 bg-rose-500/20' },
};

// 重要性标签
const importanceLabels: Record<string, { label: string; color: string }> = {
  key: { label: '关键', color: 'text-amber-400 bg-amber-500/20' },
  supporting: { label: '重要', color: 'text-blue-400 bg-blue-500/20' },
  minor: { label: '次要', color: 'text-zinc-400 bg-zinc-500/20' },
};

export default function ScreenplayPanel({ isOpen, onClose, projectPath }: ScreenplayPanelProps) {
  const [selectedEpisode, setSelectedEpisode] = useState<number | null>(null);
  const [expandedScenes, setExpandedScenes] = useState<Set<number>>(new Set());
  const [activeTab, setActiveTab] = useState<'episodes' | 'characters' | 'locations'>('episodes');

  // 获取剧本摘要
  const { data: summaryData, isLoading: summaryLoading } = useQuery({
    queryKey: ['screenplaySummary', projectPath],
    queryFn: () => api.getScreenplaySummary(),
    enabled: isOpen && !!projectPath,
  });

  // 获取集数列表
  const { data: episodesData, isLoading: episodesLoading } = useQuery({
    queryKey: ['screenplayEpisodes', projectPath],
    queryFn: () => api.getScreenplayEpisodes(),
    enabled: isOpen && !!projectPath && summaryData?.has_data,
  });

  // 获取选中集的详情
  const { data: episodeDetailData, isLoading: detailLoading } = useQuery({
    queryKey: ['screenplayEpisodeDetail', projectPath, selectedEpisode],
    queryFn: () => api.getScreenplayEpisodeDetail(selectedEpisode!),
    enabled: isOpen && !!projectPath && selectedEpisode !== null,
  });

  // 获取角色统计
  const { data: charactersData } = useQuery({
    queryKey: ['screenplayCharacters', projectPath],
    queryFn: () => api.getScreenplayCharacters(),
    enabled: isOpen && !!projectPath && summaryData?.has_data && activeTab === 'characters',
  });

  // 获取地点统计
  const { data: locationsData } = useQuery({
    queryKey: ['screenplayLocations', projectPath],
    queryFn: () => api.getScreenplayLocations(),
    enabled: isOpen && !!projectPath && summaryData?.has_data && activeTab === 'locations',
  });

  const toggleScene = (sceneNumber: number) => {
    setExpandedScenes(prev => {
      const next = new Set(prev);
      if (next.has(sceneNumber)) {
        next.delete(sceneNumber);
      } else {
        next.add(sceneNumber);
      }
      return next;
    });
  };

  // 格式化时长
  const formatDuration = (minutes: number) => {
    if (minutes < 60) return `${Math.round(minutes)}分钟`;
    const hours = Math.floor(minutes / 60);
    const mins = Math.round(minutes % 60);
    return `${hours}小时${mins > 0 ? `${mins}分钟` : ''}`;
  };

  if (!isOpen) return null;

  const meta = summaryData?.meta;
  const hasData = summaryData?.has_data;

  return (
    <div className="fixed inset-0 z-50 flex">
      {/* 背景遮罩 */}
      <div 
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
        onClick={onClose}
      />
      
      {/* 面板内容 */}
      <div className="relative ml-auto w-full max-w-4xl bg-[#1a1a1d] border-l border-white/[0.08] flex flex-col h-full shadow-2xl">
        {/* 头部 */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-white/[0.08]">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-rose-500 to-orange-500 flex items-center justify-center">
              <Clapperboard size={20} className="text-white" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-white">剧情改编</h2>
              {meta && (
                <p className="text-xs text-zinc-500">
                  {meta.title || '未命名剧本'} · {summaryData?.episodes_count || 0}集
                </p>
              )}
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-zinc-500 hover:text-white rounded-lg hover:bg-white/[0.05] transition-colors"
          >
            <X size={20} />
          </button>
        </div>

        {/* 无数据状态 */}
        {!hasData && !summaryLoading && (
          <div className="flex-1 flex items-center justify-center">
            <div className="text-center">
              <div className="w-20 h-20 rounded-2xl bg-[#222225] flex items-center justify-center mx-auto mb-4">
                <Film size={32} className="text-zinc-600" />
              </div>
              <p className="text-zinc-500 mb-2">暂无剧本数据</p>
              <p className="text-xs text-zinc-600">请先运行剧情改编生成剧本</p>
            </div>
          </div>
        )}

        {/* 有数据时显示 */}
        {hasData && (
          <>
            {/* 剧本概览 */}
            {meta && (
              <div className="px-6 py-4 border-b border-white/[0.08] bg-[#222225]/50">
                <div className="grid grid-cols-4 gap-4">
                  <StatCard 
                    icon={<Film size={16} />}
                    label="总集数"
                    value={`${summaryData?.episodes_count || 0}集`}
                    color="rose"
                  />
                  <StatCard 
                    icon={<Theater size={16} />}
                    label="总场景"
                    value={`${summaryData?.total_scenes || 0}场`}
                    color="violet"
                  />
                  <StatCard 
                    icon={<MessageSquare size={16} />}
                    label="总对话"
                    value={`${summaryData?.total_dialogues || 0}条`}
                    color="blue"
                  />
                  <StatCard 
                    icon={<Clock size={16} />}
                    label="预估时长"
                    value={formatDuration(meta.total_estimated_duration)}
                    color="amber"
                  />
                </div>
                {meta.adaptation_style && (
                  <div className="mt-3 flex items-center gap-2">
                    <span className="text-xs text-zinc-500">改编风格:</span>
                    <span className={`text-xs px-2 py-0.5 rounded ${adaptationStyleLabels[meta.adaptation_style]?.color || 'text-zinc-400 bg-zinc-500/20'}`}>
                      {adaptationStyleLabels[meta.adaptation_style]?.label || meta.adaptation_style}
                    </span>
                  </div>
                )}
              </div>
            )}

            {/* 标签页 */}
            <div className="px-6 py-2 border-b border-white/[0.08] flex gap-1">
              <TabButton 
                active={activeTab === 'episodes'} 
                onClick={() => setActiveTab('episodes')}
                icon={<Play size={14} />}
                label="集数列表"
              />
              <TabButton 
                active={activeTab === 'characters'} 
                onClick={() => setActiveTab('characters')}
                icon={<Users size={14} />}
                label="角色统计"
              />
              <TabButton 
                active={activeTab === 'locations'} 
                onClick={() => setActiveTab('locations')}
                icon={<MapPin size={14} />}
                label="地点统计"
              />
            </div>

            {/* 内容区域 */}
            <div className="flex-1 overflow-hidden flex">
              {activeTab === 'episodes' && (
                <>
                  {/* 集数列表 */}
                  <div className="w-64 border-r border-white/[0.08] overflow-y-auto">
                    {episodesLoading ? (
                      <div className="p-4 text-center text-zinc-500 text-sm">加载中...</div>
                    ) : (
                      <div className="p-2">
                        {episodesData?.episodes.map((episode) => (
                          <EpisodeItem
                            key={episode.episode_number}
                            episode={episode}
                            isSelected={selectedEpisode === episode.episode_number}
                            onClick={() => setSelectedEpisode(episode.episode_number)}
                          />
                        ))}
                      </div>
                    )}
                  </div>

                  {/* 集详情 */}
                  <div className="flex-1 overflow-y-auto">
                    {selectedEpisode === null ? (
                      <div className="h-full flex items-center justify-center">
                        <p className="text-zinc-500 text-sm">选择一集查看详情</p>
                      </div>
                    ) : detailLoading ? (
                      <div className="p-4 text-center text-zinc-500 text-sm">加载中...</div>
                    ) : episodeDetailData?.episode ? (
                      <EpisodeDetail
                        episode={episodeDetailData.episode}
                        expandedScenes={expandedScenes}
                        onToggleScene={toggleScene}
                      />
                    ) : null}
                  </div>
                </>
              )}

              {activeTab === 'characters' && (
                <div className="flex-1 overflow-y-auto p-4">
                  <CharactersStats characters={charactersData?.characters || []} />
                </div>
              )}

              {activeTab === 'locations' && (
                <div className="flex-1 overflow-y-auto p-4">
                  <LocationsStats locations={locationsData?.locations || []} />
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}

// 统计卡片
function StatCard({ 
  icon, 
  label, 
  value, 
  color 
}: { 
  icon: React.ReactNode; 
  label: string; 
  value: string;
  color: 'rose' | 'violet' | 'blue' | 'amber';
}) {
  const colorClasses = {
    rose: 'text-rose-400 bg-rose-500/10',
    violet: 'text-violet-400 bg-violet-500/10',
    blue: 'text-blue-400 bg-blue-500/10',
    amber: 'text-amber-400 bg-amber-500/10',
  };

  return (
    <div className="bg-[#1a1a1d] rounded-lg p-3 border border-white/[0.05]">
      <div className={`w-8 h-8 rounded-lg ${colorClasses[color]} flex items-center justify-center mb-2`}>
        {icon}
      </div>
      <div className="text-[10px] text-zinc-500 uppercase tracking-wider">{label}</div>
      <div className="text-sm font-medium text-white mt-0.5">{value}</div>
    </div>
  );
}

// 标签按钮
function TabButton({ 
  active, 
  onClick, 
  icon, 
  label 
}: { 
  active: boolean; 
  onClick: () => void; 
  icon: React.ReactNode;
  label: string;
}) {
  return (
    <button
      onClick={onClick}
      className={`
        flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium transition-colors
        ${active 
          ? 'bg-violet-500/20 text-violet-400' 
          : 'text-zinc-500 hover:text-zinc-300 hover:bg-white/[0.05]'
        }
      `}
    >
      {icon}
      {label}
    </button>
  );
}

// 集数项
function EpisodeItem({ 
  episode, 
  isSelected, 
  onClick 
}: { 
  episode: ScreenplayEpisodeInfo; 
  isSelected: boolean;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      className={`
        w-full text-left p-3 rounded-lg transition-all mb-1
        ${isSelected 
          ? 'bg-violet-500/20 border border-violet-500/30' 
          : 'hover:bg-white/[0.05] border border-transparent'
        }
      `}
    >
      <div className="flex items-center justify-between">
        <span className={`text-xs font-mono ${isSelected ? 'text-violet-400' : 'text-zinc-500'}`}>
          第{episode.episode_number}集
        </span>
        <ChevronRight size={14} className={isSelected ? 'text-violet-400' : 'text-zinc-600'} />
      </div>
      <div className="text-sm text-white mt-1 line-clamp-1">{episode.title}</div>
      <div className="flex items-center gap-2 mt-2 text-[10px] text-zinc-500">
        <span>{episode.scene_count}场</span>
        <span>·</span>
        <span>{episode.dialogue_count}对话</span>
      </div>
    </button>
  );
}

// 集详情
function EpisodeDetail({ 
  episode, 
  expandedScenes,
  onToggleScene 
}: { 
  episode: ScreenplayEpisodeInfo & { scenes?: ScreenplaySceneInfo[] };
  expandedScenes: Set<number>;
  onToggleScene: (sceneNumber: number) => void;
}) {
  return (
    <div className="p-4">
      {/* 集头部 */}
      <div className="mb-4">
        <h3 className="text-lg font-semibold text-white">
          第{episode.episode_number}集: {episode.title}
        </h3>
        <p className="text-sm text-zinc-400 mt-2">{episode.summary}</p>
        <div className="flex flex-wrap gap-2 mt-3">
          {episode.characters.slice(0, 8).map((char) => (
            <span 
              key={char}
              className="text-[10px] px-2 py-1 bg-violet-500/10 text-violet-400 rounded"
            >
              {char}
            </span>
          ))}
          {episode.characters.length > 8 && (
            <span className="text-[10px] px-2 py-1 bg-zinc-500/10 text-zinc-400 rounded">
              +{episode.characters.length - 8}
            </span>
          )}
        </div>
      </div>

      {/* 场景列表 */}
      <div className="space-y-2">
        <h4 className="text-xs text-zinc-500 uppercase tracking-wider mb-3">场景列表</h4>
        {episode.scenes?.map((scene) => (
          <SceneItem
            key={scene.global_scene_number}
            scene={scene}
            isExpanded={expandedScenes.has(scene.global_scene_number)}
            onToggle={() => onToggleScene(scene.global_scene_number)}
          />
        ))}
      </div>
    </div>
  );
}

// 场景项
function SceneItem({ 
  scene, 
  isExpanded, 
  onToggle 
}: { 
  scene: ScreenplaySceneInfo; 
  isExpanded: boolean;
  onToggle: () => void;
}) {
  const importanceStyle = importanceLabels[scene.importance] || importanceLabels.minor;

  return (
    <div className="bg-[#222225] rounded-lg border border-white/[0.05] overflow-hidden">
      <button
        onClick={onToggle}
        className="w-full text-left p-3 hover:bg-white/[0.03] transition-colors"
      >
        <div className="flex items-start justify-between">
          <div className="flex-1">
            <div className="flex items-center gap-2">
              <span className="text-xs font-mono text-zinc-500">#{scene.scene_number}</span>
              <span className={`text-[10px] px-1.5 py-0.5 rounded ${importanceStyle.color}`}>
                {importanceStyle.label}
              </span>
              <span className="text-[10px] text-zinc-600">
                {scene.int_ext === 'INT' ? '室内' : '室外'}
              </span>
            </div>
            <div className="text-sm text-white mt-1 flex items-center gap-2">
              <MapPin size={12} className="text-zinc-500" />
              {scene.location}
              {scene.time && <span className="text-zinc-500">· {scene.time}</span>}
            </div>
          </div>
          {isExpanded ? (
            <ChevronDown size={16} className="text-zinc-500" />
          ) : (
            <ChevronRight size={16} className="text-zinc-500" />
          )}
        </div>
      </button>

      {isExpanded && (
        <div className="px-3 pb-3 border-t border-white/[0.05]">
          {/* 场景描述 */}
          {scene.description && (
            <p className="text-xs text-zinc-400 mt-3 italic">{scene.description}</p>
          )}

          {/* 出场角色 */}
          {scene.characters_present.length > 0 && (
            <div className="mt-3">
              <div className="text-[10px] text-zinc-500 mb-1">出场角色</div>
              <div className="flex flex-wrap gap-1">
                {scene.characters_present.map((char) => (
                  <span 
                    key={char}
                    className="text-[10px] px-1.5 py-0.5 bg-blue-500/10 text-blue-400 rounded"
                  >
                    {char}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* 动作描写 */}
          {scene.action_lines.length > 0 && (
            <div className="mt-3">
              <div className="text-[10px] text-zinc-500 mb-1">动作描写</div>
              <div className="space-y-1">
                {scene.action_lines.map((action, i) => (
                  <p key={i} className="text-xs text-zinc-400">{action}</p>
                ))}
              </div>
            </div>
          )}

          {/* 对话 */}
          {scene.dialogues.length > 0 && (
            <div className="mt-3">
              <div className="text-[10px] text-zinc-500 mb-1">对话 ({scene.dialogues.length})</div>
              <div className="space-y-2 max-h-48 overflow-y-auto">
                {scene.dialogues.map((dlg, i) => (
                  <div key={i} className="bg-[#1a1a1d] rounded p-2">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-medium text-violet-400">{dlg.character}</span>
                      {dlg.emotion_tag && (
                        <span className="text-[10px] text-amber-400">({dlg.emotion_tag})</span>
                      )}
                    </div>
                    {dlg.parenthetical && (
                      <p className="text-[10px] text-zinc-500 italic mt-0.5">{dlg.parenthetical}</p>
                    )}
                    <p className="text-xs text-zinc-300 mt-1">"{dlg.line}"</p>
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

// 角色统计
function CharactersStats({ characters }: { characters: ScreenplayCharacterStatsInfo[] }) {
  if (characters.length === 0) {
    return <div className="text-center text-zinc-500 text-sm">暂无角色数据</div>;
  }

  return (
    <div className="space-y-2">
      {characters.map((char) => (
        <div 
          key={char.name}
          className="bg-[#222225] rounded-lg p-3 border border-white/[0.05]"
        >
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-white">{char.name}</span>
            <span className="text-xs text-zinc-500">首次出现: 第{char.first_appearance}集</span>
          </div>
          <div className="flex items-center gap-4 mt-2 text-xs text-zinc-400">
            <span className="flex items-center gap-1">
              <Theater size={12} />
              {char.total_scenes}场
            </span>
            <span className="flex items-center gap-1">
              <MessageSquare size={12} />
              {char.total_dialogues}对话
            </span>
            <span className="flex items-center gap-1">
              <Film size={12} />
              出现{char.episodes_appeared.length}集
            </span>
          </div>
        </div>
      ))}
    </div>
  );
}

// 地点统计
function LocationsStats({ locations }: { locations: { name: string; scene_count: number; episodes_used: number[] }[] }) {
  if (locations.length === 0) {
    return <div className="text-center text-zinc-500 text-sm">暂无地点数据</div>;
  }

  return (
    <div className="space-y-2">
      {locations.map((loc) => (
        <div 
          key={loc.name}
          className="bg-[#222225] rounded-lg p-3 border border-white/[0.05]"
        >
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-white flex items-center gap-2">
              <MapPin size={14} className="text-zinc-500" />
              {loc.name}
            </span>
          </div>
          <div className="flex items-center gap-4 mt-2 text-xs text-zinc-400">
            <span className="flex items-center gap-1">
              <Theater size={12} />
              {loc.scene_count}场
            </span>
            <span className="flex items-center gap-1">
              <Film size={12} />
              出现{loc.episodes_used.length}集
            </span>
          </div>
        </div>
      ))}
    </div>
  );
}

