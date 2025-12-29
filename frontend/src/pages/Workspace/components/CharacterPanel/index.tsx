/**
 * 角色管理面板
 * 显示角色列表、详情和编辑功能
 */
import { useState, useCallback, useMemo } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/services/api';
import {
  X, Users, User, Search, Filter, Plus,
  ChevronRight, Edit2, Trash2, RefreshCw,
  MessageSquare, BookOpen, Sparkles, UserCheck,
  ChevronDown, ChevronUp, Save, XCircle, Palette, Eye, Shirt, Smile
} from 'lucide-react';
import type { CharacterInfo, CharacterType, CharacterUpdateRequest, VisualProfile } from '@/types/character';

interface CharacterPanelProps {
  isOpen: boolean;
  onClose: () => void;
  projectPath: string | null;
  onOpenVisualPanel?: () => void;
}

// 检查值是否有效（过滤 null、undefined 和字符串 "null"）
const isValidValue = (value: string | null | undefined): value is string => {
  return value !== null && value !== undefined && value !== 'null' && value.trim() !== '';
};

// 角色类型标签颜色
const typeColors: Record<CharacterType, { bg: string; text: string; label: string }> = {
  protagonist: { bg: 'bg-amber-500/20', text: 'text-amber-400', label: '主角' },
  main: { bg: 'bg-violet-500/20', text: 'text-violet-400', label: '主要' },
  supporting: { bg: 'bg-blue-500/20', text: 'text-blue-400', label: '配角' },
  minor: { bg: 'bg-zinc-500/20', text: 'text-zinc-400', label: '次要' },
};

export default function CharacterPanel({ isOpen, onClose, projectPath, onOpenVisualPanel }: CharacterPanelProps) {
  const queryClient = useQueryClient();
  const [searchTerm, setSearchTerm] = useState('');
  const [filterType, setFilterType] = useState<CharacterType | 'all'>('all');
  const [selectedCharacter, setSelectedCharacter] = useState<CharacterInfo | null>(null);
  const [isEditing, setIsEditing] = useState(false);
  const [editForm, setEditForm] = useState<CharacterUpdateRequest>({});

  // 获取角色列表
  const { data: charactersData, isLoading, refetch } = useQuery({
    queryKey: ['characters', projectPath],
    queryFn: () => api.getCharactersList(),
    enabled: isOpen && !!projectPath,
  });

  // 更新角色
  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: CharacterUpdateRequest }) =>
      api.updateCharacter(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['characters'] });
      setIsEditing(false);
      setEditForm({});
    },
  });

  // 删除角色
  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.deleteCharacter(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['characters'] });
      setSelectedCharacter(null);
    },
  });

  // 合并所有角色并过滤
  const allCharacters = useMemo(() => {
    if (!charactersData) return [];
    const main = charactersData.main_characters || [];
    const minor = charactersData.minor_characters || [];
    return [...main, ...minor];
  }, [charactersData]);

  const filteredCharacters = useMemo(() => {
    return allCharacters.filter(char => {
      const matchesSearch = searchTerm === '' ||
        char.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
        char.aliases.some(alias => alias.toLowerCase().includes(searchTerm.toLowerCase()));

      const matchesType = filterType === 'all' || char.type === filterType;

      return matchesSearch && matchesType;
    });
  }, [allCharacters, searchTerm, filterType]);

  // 按类型分组
  const groupedCharacters = useMemo(() => {
    const groups: Record<string, CharacterInfo[]> = {
      protagonist: [],
      main: [],
      supporting: [],
      minor: [],
    };

    filteredCharacters.forEach(char => {
      const type = char.type || 'minor';
      if (groups[type]) {
        groups[type].push(char);
      } else {
        groups.minor.push(char);
      }
    });

    return groups;
  }, [filteredCharacters]);

  // 开始编辑
  const handleStartEdit = useCallback(() => {
    if (selectedCharacter) {
      setEditForm({
        name: selectedCharacter.name,
        aliases: selectedCharacter.aliases,
        type: selectedCharacter.type,
        gender: selectedCharacter.gender,
        species: selectedCharacter.species,
        affiliation: selectedCharacter.affiliation,
        title: selectedCharacter.title,
        appearance: selectedCharacter.appearance,
        personality: selectedCharacter.personality,
        abilities: selectedCharacter.abilities,
        background: selectedCharacter.background,
        character_arc: selectedCharacter.character_arc,
      });
      setIsEditing(true);
    }
  }, [selectedCharacter]);

  // 保存编辑
  const handleSave = useCallback(() => {
    if (selectedCharacter && editForm) {
      updateMutation.mutate({ id: selectedCharacter.id, data: editForm });
    }
  }, [selectedCharacter, editForm, updateMutation]);

  // 取消编辑
  const handleCancelEdit = useCallback(() => {
    setIsEditing(false);
    setEditForm({});
  }, []);

  // 删除角色
  const handleDelete = useCallback(() => {
    if (selectedCharacter && confirm(`确定要删除角色「${selectedCharacter.name}」吗？`)) {
      deleteMutation.mutate(selectedCharacter.id);
    }
  }, [selectedCharacter, deleteMutation]);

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
            <div className="w-8 h-8 rounded-lg bg-violet-500/20 flex items-center justify-center">
              <Users size={16} className="text-violet-400" />
            </div>
            <div>
              <h2 className="text-sm font-medium text-white">角色管理</h2>
              <p className="text-[10px] text-zinc-500">
                共 {allCharacters.length} 个角色
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {onOpenVisualPanel && (
              <button
                onClick={() => {
                  onClose();
                  onOpenVisualPanel();
                }}
                className="px-4 py-2 text-sm font-medium bg-gradient-to-r from-pink-500/20 to-purple-500/20 
                         text-pink-400 rounded-lg hover:from-pink-500/30 hover:to-purple-500/30 
                         transition-all flex items-center gap-2 border border-pink-500/30
                         hover:border-pink-500/50 hover:shadow-lg hover:shadow-pink-500/10
                         active:scale-[0.98] cursor-pointer select-none min-w-[140px] justify-center"
                title="角色视觉生成"
              >
                <Palette size={14} />
                生成角色图像
              </button>
            )}
            <button
              onClick={() => refetch()}
              className="p-2.5 text-zinc-500 hover:text-white rounded-lg hover:bg-white/[0.08] transition-colors"
              title="刷新"
            >
              <RefreshCw size={16} />
            </button>
            <button
              onClick={onClose}
              className="p-2.5 text-zinc-500 hover:text-white rounded-lg hover:bg-white/[0.08] transition-colors"
            >
              <X size={18} />
            </button>
          </div>
        </div>

        {/* 主体内容 */}
        <div className="flex-1 flex overflow-hidden">
          {/* 左侧角色列表 */}
          <div className="w-80 border-r border-white/[0.08] flex flex-col flex-shrink-0">
            {/* 搜索和过滤 */}
            <div className="p-4 border-b border-white/[0.08] space-y-3">
              <div className="relative">
                <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500" />
                <input
                  type="text"
                  placeholder="搜索角色名称或别名..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  className="w-full h-9 pl-9 pr-3 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white placeholder:text-zinc-600 focus:outline-none focus:border-violet-500/50"
                />
              </div>

              <div className="flex gap-1.5 flex-wrap">
                <FilterButton
                  active={filterType === 'all'}
                  onClick={() => setFilterType('all')}
                >
                  全部
                </FilterButton>
                <FilterButton
                  active={filterType === 'protagonist'}
                  onClick={() => setFilterType('protagonist')}
                  color="amber"
                >
                  主角
                </FilterButton>
                <FilterButton
                  active={filterType === 'main'}
                  onClick={() => setFilterType('main')}
                  color="violet"
                >
                  主要
                </FilterButton>
                <FilterButton
                  active={filterType === 'supporting'}
                  onClick={() => setFilterType('supporting')}
                  color="blue"
                >
                  配角
                </FilterButton>
                <FilterButton
                  active={filterType === 'minor'}
                  onClick={() => setFilterType('minor')}
                  color="zinc"
                >
                  次要
                </FilterButton>
              </div>
            </div>

            {/* 角色列表 */}
            <div className="flex-1 overflow-y-auto custom-scrollbar">
              {isLoading ? (
                <div className="flex items-center justify-center h-40">
                  <RefreshCw size={20} className="animate-spin text-violet-500" />
                </div>
              ) : filteredCharacters.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-40 text-zinc-500">
                  <User size={32} className="mb-2 opacity-50" />
                  <p className="text-sm">暂无角色</p>
                </div>
              ) : (
                <div className="p-2">
                  {Object.entries(groupedCharacters).map(([type, chars]) => {
                    if (chars.length === 0) return null;
                    const typeConfig = typeColors[type as CharacterType] || typeColors.minor;

                    return (
                      <CharacterGroup
                        key={type}
                        title={typeConfig.label}
                        characters={chars}
                        selectedId={selectedCharacter?.id}
                        onSelect={setSelectedCharacter}
                        typeConfig={typeConfig}
                      />
                    );
                  })}
                </div>
              )}
            </div>
          </div>

          {/* 右侧角色详情 */}
          <div className="flex-1 flex flex-col overflow-hidden">
            {selectedCharacter ? (
              isEditing ? (
                <CharacterEditView
                  character={selectedCharacter}
                  form={editForm}
                  onChange={setEditForm}
                  onSave={handleSave}
                  onCancel={handleCancelEdit}
                  isSaving={updateMutation.isPending}
                />
              ) : (
                <CharacterDetailView
                  character={selectedCharacter}
                  onEdit={handleStartEdit}
                  onDelete={handleDelete}
                  isDeleting={deleteMutation.isPending}
                />
              )
            ) : (
              <div className="flex-1 flex items-center justify-center">
                <div className="text-center text-zinc-500">
                  <User size={48} className="mx-auto mb-4 opacity-30" />
                  <p className="text-sm">选择一个角色查看详情</p>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

// ============ 子组件 ============

// 过滤按钮
function FilterButton({
  children,
  active,
  onClick,
  color = 'violet'
}: {
  children: React.ReactNode;
  active: boolean;
  onClick: () => void;
  color?: string;
}) {
  const colorClasses = {
    violet: active ? 'bg-violet-500/20 text-violet-400 border-violet-500/30' : '',
    amber: active ? 'bg-amber-500/20 text-amber-400 border-amber-500/30' : '',
    blue: active ? 'bg-blue-500/20 text-blue-400 border-blue-500/30' : '',
    zinc: active ? 'bg-zinc-500/20 text-zinc-400 border-zinc-500/30' : '',
  };

  return (
    <button
      onClick={onClick}
      className={`
        px-2.5 py-1 text-[10px] font-medium rounded-md border transition-colors
        ${active
          ? colorClasses[color as keyof typeof colorClasses]
          : 'border-white/[0.08] text-zinc-500 hover:text-zinc-300 hover:border-white/[0.15]'
        }
      `}
    >
      {children}
    </button>
  );
}

// 角色分组
function CharacterGroup({
  title,
  characters,
  selectedId,
  onSelect,
  typeConfig,
}: {
  title: string;
  characters: CharacterInfo[];
  selectedId?: string;
  onSelect: (char: CharacterInfo) => void;
  typeConfig: { bg: string; text: string };
}) {
  const [isExpanded, setIsExpanded] = useState(true);

  return (
    <div className="mb-3">
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-center gap-2 px-2 py-1.5 text-[10px] font-medium text-zinc-500 hover:text-zinc-300 transition-colors"
      >
        {isExpanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
        <span className={`${typeConfig.text}`}>{title}</span>
        <span className="text-zinc-600">({characters.length})</span>
      </button>

      {isExpanded && (
        <div className="space-y-1">
          {characters.map(char => (
            <CharacterListItem
              key={char.id}
              character={char}
              isSelected={selectedId === char.id}
              onClick={() => onSelect(char)}
              typeConfig={typeConfig}
            />
          ))}
        </div>
      )}
    </div>
  );
}

// 角色列表项
function CharacterListItem({
  character,
  isSelected,
  onClick,
  typeConfig,
}: {
  character: CharacterInfo;
  isSelected: boolean;
  onClick: () => void;
  typeConfig: { bg: string; text: string };
}) {
  return (
    <button
      onClick={onClick}
      className={`
        w-full text-left px-3 py-2.5 rounded-lg transition-all
        ${isSelected
          ? 'bg-violet-500/15 border border-violet-500/30'
          : 'hover:bg-white/[0.03] border border-transparent'
        }
      `}
    >
      <div className="flex items-center gap-2.5">
        <div className={`w-8 h-8 rounded-lg ${typeConfig.bg} flex items-center justify-center flex-shrink-0`}>
          <span className={`text-xs font-medium ${typeConfig.text}`}>
            {character.name.charAt(0)}
          </span>
        </div>

        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-1.5">
            <span className="text-sm font-medium text-white truncate">
              {character.name}
            </span>
            {character.is_refined && (
              <Sparkles size={10} className="text-amber-400 flex-shrink-0" />
            )}
          </div>

          <div className="flex items-center gap-2 mt-0.5">
            <span className="text-[10px] text-zinc-500 flex items-center gap-0.5">
              <BookOpen size={9} />
              {character.appearance_count}章
            </span>
            <span className="text-[10px] text-zinc-500 flex items-center gap-0.5">
              <MessageSquare size={9} />
              {character.dialogue_count}
            </span>
          </div>
        </div>

        <ChevronRight size={14} className={`text-zinc-600 ${isSelected ? 'text-violet-400' : ''}`} />
      </div>
    </button>
  );
}

// 角色详情视图
function CharacterDetailView({
  character,
  onEdit,
  onDelete,
  isDeleting,
}: {
  character: CharacterInfo;
  onEdit: () => void;
  onDelete: () => void;
  isDeleting: boolean;
}) {
  const typeConfig = typeColors[character.type] || typeColors.minor;

  return (
    <div className="flex-1 overflow-y-auto custom-scrollbar">
      {/* 头部信息 */}
      <div className="p-6 border-b border-white/[0.08]">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-4">
            <div className={`w-16 h-16 rounded-xl ${typeConfig.bg} flex items-center justify-center`}>
              <span className={`text-2xl font-bold ${typeConfig.text}`}>
                {character.name.charAt(0)}
              </span>
            </div>

            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-xl font-semibold text-white">{character.name}</h3>
                {character.is_refined && (
                  <span className="px-1.5 py-0.5 text-[9px] bg-amber-500/20 text-amber-400 rounded flex items-center gap-0.5">
                    <Sparkles size={9} />
                    已精炼
                  </span>
                )}
              </div>

              {character.aliases.length > 0 && (
                <p className="text-sm text-zinc-500 mt-0.5">
                  又名：{character.aliases.join('、')}
                </p>
              )}

              <div className="flex items-center gap-2 mt-2">
                <span className={`px-2 py-0.5 text-[10px] rounded ${typeConfig.bg} ${typeConfig.text}`}>
                  {typeConfig.label}
                </span>
                {character.gender && (
                  <span className="px-2 py-0.5 text-[10px] rounded bg-zinc-700/50 text-zinc-400">
                    {character.gender}
                  </span>
                )}
                {character.species && (
                  <span className="px-2 py-0.5 text-[10px] rounded bg-zinc-700/50 text-zinc-400">
                    {character.species}
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1">
            <button
              onClick={onEdit}
              className="p-2 text-zinc-500 hover:text-violet-400 rounded-lg hover:bg-violet-500/10 transition-colors"
              title="编辑"
            >
              <Edit2 size={16} />
            </button>
            <button
              onClick={onDelete}
              disabled={isDeleting}
              className="p-2 text-zinc-500 hover:text-red-400 rounded-lg hover:bg-red-500/10 transition-colors disabled:opacity-50"
              title="删除"
            >
              <Trash2 size={16} />
            </button>
          </div>
        </div>

        {/* 统计数据 */}
        <div className="grid grid-cols-4 gap-3 mt-4">
          <StatCard
            icon={<BookOpen size={14} />}
            label="出场章节"
            value={character.appearance_count}
          />
          <StatCard
            icon={<MessageSquare size={14} />}
            label="对白数量"
            value={character.dialogue_count}
          />
          <StatCard
            icon={<UserCheck size={14} />}
            label="首次出场"
            value={character.first_appearance !== undefined ? `第${character.first_appearance + 1}章` : '-'}
          />
          <StatCard
            icon={<UserCheck size={14} />}
            label="最后出场"
            value={character.last_appearance !== undefined ? `第${character.last_appearance + 1}章` : '-'}
          />
        </div>
      </div>

      {/* 详细信息 */}
      <div className="p-6 space-y-6">
        {/* 基本信息 */}
        {(character.title || character.affiliation) && (
          <InfoSection title="身份">
            <div className="grid grid-cols-2 gap-4">
              {character.title && (
                <InfoField label="头衔/职位" value={character.title} />
              )}
              {character.affiliation && (
                <InfoField label="所属势力" value={character.affiliation} />
              )}
            </div>
          </InfoSection>
        )}

        {/* 外貌 */}
        {character.appearance && (
          <InfoSection title="外貌特征">
            <p className="text-sm text-zinc-300 leading-relaxed">{character.appearance}</p>
          </InfoSection>
        )}

        {/* 性格 */}
        {character.personality.length > 0 && (
          <InfoSection title="性格特点">
            <div className="flex flex-wrap gap-2">
              {character.personality.map((trait, i) => (
                <span key={i} className="px-2.5 py-1 text-xs bg-violet-500/10 text-violet-300 rounded-lg">
                  {trait}
                </span>
              ))}
            </div>
          </InfoSection>
        )}

        {/* 能力 */}
        {character.abilities.length > 0 && (
          <InfoSection title="能力/技能">
            <div className="flex flex-wrap gap-2">
              {character.abilities.map((ability, i) => (
                <span key={i} className="px-2.5 py-1 text-xs bg-blue-500/10 text-blue-300 rounded-lg">
                  {ability}
                </span>
              ))}
            </div>
          </InfoSection>
        )}

        {/* 背景 */}
        {character.background && (
          <InfoSection title="背景故事">
            <p className="text-sm text-zinc-300 leading-relaxed">{character.background}</p>
          </InfoSection>
        )}

        {/* 角色弧线 */}
        {character.character_arc && (
          <InfoSection title="角色发展">
            <p className="text-sm text-zinc-300 leading-relaxed">{character.character_arc}</p>
          </InfoSection>
        )}

        {/* 视觉档案 */}
        {character.visual_profile && (
          <InfoSection title="视觉档案">
            <div className="space-y-4">
              {/* 基础外貌 */}
              {(isValidValue(character.visual_profile.age_range) || isValidValue(character.visual_profile.build) ||
                isValidValue(character.visual_profile.skin_tone) || isValidValue(character.visual_profile.height)) && (
                  <div className="p-3 bg-[#2a2a2e] rounded-lg border border-white/[0.05]">
                    <div className="flex items-center gap-1.5 text-zinc-400 mb-2">
                      <Eye size={12} />
                      <span className="text-[10px] font-medium uppercase">基础外貌</span>
                    </div>
                    <div className="grid grid-cols-2 gap-2">
                      {isValidValue(character.visual_profile.age_range) && (
                        <VisualField label="年龄段" value={character.visual_profile.age_range} />
                      )}
                      {isValidValue(character.visual_profile.build) && (
                        <VisualField label="体型" value={character.visual_profile.build} />
                      )}
                      {isValidValue(character.visual_profile.skin_tone) && (
                        <VisualField label="肤色" value={character.visual_profile.skin_tone} />
                      )}
                      {isValidValue(character.visual_profile.height) && (
                        <VisualField label="身高" value={character.visual_profile.height} />
                      )}
                    </div>
                  </div>
                )}

              {/* 面部特征 */}
              {(isValidValue(character.visual_profile.eyes) || isValidValue(character.visual_profile.eye_color) ||
                isValidValue(character.visual_profile.face_shape) || (character.visual_profile.distinguishing_marks?.length ?? 0) > 0) && (
                  <div className="p-3 bg-[#2a2a2e] rounded-lg border border-white/[0.05]">
                    <div className="flex items-center gap-1.5 text-zinc-400 mb-2">
                      <Smile size={12} />
                      <span className="text-[10px] font-medium uppercase">面部特征</span>
                    </div>
                    <div className="space-y-2">
                      {isValidValue(character.visual_profile.eyes) && (
                        <VisualField label="眼神" value={character.visual_profile.eyes} />
                      )}
                      {isValidValue(character.visual_profile.eye_color) && (
                        <VisualField label="眼睛颜色" value={character.visual_profile.eye_color} />
                      )}
                      {isValidValue(character.visual_profile.face_shape) && (
                        <VisualField label="脸型" value={character.visual_profile.face_shape} />
                      )}
                      {(character.visual_profile.distinguishing_marks?.length ?? 0) > 0 && (
                        <div>
                          <span className="text-[10px] text-zinc-500">特殊标记</span>
                          <div className="flex flex-wrap gap-1.5 mt-1">
                            {character.visual_profile.distinguishing_marks?.map((mark, i) => (
                              <span key={i} className="px-2 py-0.5 text-[10px] bg-amber-500/10 text-amber-300 rounded">
                                {mark}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                )}

              {/* 发型 */}
              {(isValidValue(character.visual_profile.hair_color) || isValidValue(character.visual_profile.hair_length) ||
                isValidValue(character.visual_profile.hair_style)) && (
                  <div className="p-3 bg-[#2a2a2e] rounded-lg border border-white/[0.05]">
                    <div className="flex items-center gap-1.5 text-zinc-400 mb-2">
                      <span className="text-[10px] font-medium uppercase">💇 发型</span>
                    </div>
                    <div className="grid grid-cols-3 gap-2">
                      {isValidValue(character.visual_profile.hair_color) && (
                        <VisualField label="发色" value={character.visual_profile.hair_color} />
                      )}
                      {isValidValue(character.visual_profile.hair_length) && (
                        <VisualField label="发长" value={character.visual_profile.hair_length} />
                      )}
                      {isValidValue(character.visual_profile.hair_style) && (
                        <VisualField label="发型" value={character.visual_profile.hair_style} />
                      )}
                    </div>
                  </div>
                )}

              {/* 服装 */}
              {(isValidValue(character.visual_profile.default_outfit) || isValidValue(character.visual_profile.outfit_style) ||
                (character.visual_profile.accessories?.length ?? 0) > 0) && (
                  <div className="p-3 bg-[#2a2a2e] rounded-lg border border-white/[0.05]">
                    <div className="flex items-center gap-1.5 text-zinc-400 mb-2">
                      <Shirt size={12} />
                      <span className="text-[10px] font-medium uppercase">服装</span>
                    </div>
                    <div className="space-y-2">
                      {isValidValue(character.visual_profile.default_outfit) && (
                        <VisualField label="默认服装" value={character.visual_profile.default_outfit} />
                      )}
                      {isValidValue(character.visual_profile.outfit_style) && (
                        <VisualField label="穿衣风格" value={character.visual_profile.outfit_style} />
                      )}
                      {(character.visual_profile.accessories?.length ?? 0) > 0 && (
                        <div>
                          <span className="text-[10px] text-zinc-500">配饰</span>
                          <div className="flex flex-wrap gap-1.5 mt-1">
                            {character.visual_profile.accessories?.map((acc, i) => (
                              <span key={i} className="px-2 py-0.5 text-[10px] bg-cyan-500/10 text-cyan-300 rounded">
                                {acc}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                )}

              {/* 气质神态 */}
              {(isValidValue(character.visual_profile.aura) || isValidValue(character.visual_profile.typical_expression) ||
                isValidValue(character.visual_profile.posture)) && (
                  <div className="p-3 bg-[#2a2a2e] rounded-lg border border-white/[0.05]">
                    <div className="flex items-center gap-1.5 text-zinc-400 mb-2">
                      <Palette size={12} />
                      <span className="text-[10px] font-medium uppercase">气质神态</span>
                    </div>
                    <div className="space-y-2">
                      {isValidValue(character.visual_profile.aura) && (
                        <VisualField label="气质" value={character.visual_profile.aura} />
                      )}
                      {isValidValue(character.visual_profile.typical_expression) && (
                        <VisualField label="典型表情" value={character.visual_profile.typical_expression} />
                      )}
                      {isValidValue(character.visual_profile.posture) && (
                        <VisualField label="体态" value={character.visual_profile.posture} />
                      )}
                    </div>
                  </div>
                )}

              {/* AI绘画提示词 - 不显示包含 null 的提示词 */}
              {(isValidValue(character.visual_profile.portrait_prompt_cn) &&
                !character.visual_profile.portrait_prompt_cn.includes('null')) && (
                  <div className="p-3 bg-gradient-to-r from-violet-500/10 to-purple-500/10 rounded-lg border border-violet-500/20">
                    <div className="flex items-center gap-1.5 text-violet-400 mb-2">
                      <Sparkles size={12} />
                      <span className="text-[10px] font-medium uppercase">AI绘画提示词</span>
                    </div>
                    <div className="space-y-2">
                      <div>
                        <span className="text-[10px] text-zinc-500">中文提示词</span>
                        <p className="text-xs text-zinc-300 mt-1 leading-relaxed bg-black/20 p-2 rounded">
                          {character.visual_profile.portrait_prompt_cn}
                        </p>
                      </div>
                      {isValidValue(character.visual_profile.portrait_prompt_en) &&
                        !character.visual_profile.portrait_prompt_en.includes('null') && (
                          <div>
                            <span className="text-[10px] text-zinc-500">英文提示词</span>
                            <p className="text-xs text-zinc-300 mt-1 leading-relaxed bg-black/20 p-2 rounded font-mono">
                              {character.visual_profile.portrait_prompt_en}
                            </p>
                          </div>
                        )}
                    </div>
                  </div>
                )}
            </div>
          </InfoSection>
        )}

        {/* 关键对白 */}
        {character.key_dialogues.length > 0 && (
          <InfoSection title="关键对白">
            <div className="space-y-3">
              {character.key_dialogues.slice(0, 5).map((dialogue, i) => (
                <div key={i} className="p-3 bg-[#2a2a2e] rounded-lg border border-white/[0.05]">
                  <p className="text-sm text-zinc-200 italic">"{dialogue.text}"</p>
                  <div className="flex items-center gap-2 mt-2 text-[10px] text-zinc-500">
                    <span>第 {dialogue.chapter + 1} 章</span>
                    {dialogue.context && (
                      <>
                        <span>·</span>
                        <span>{dialogue.context}</span>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </InfoSection>
        )}

        {/* 出场章节 */}
        {character.appearance_chapters.length > 0 && (
          <InfoSection title="出场章节">
            <div className="flex flex-wrap gap-1.5">
              {character.appearance_chapters.map((ch, i) => (
                <span key={i} className="px-2 py-0.5 text-[10px] bg-zinc-700/50 text-zinc-400 rounded">
                  第{ch + 1}章
                </span>
              ))}
            </div>
          </InfoSection>
        )}
      </div>
    </div>
  );
}

// 角色编辑视图
function CharacterEditView({
  character,
  form,
  onChange,
  onSave,
  onCancel,
  isSaving,
}: {
  character: CharacterInfo;
  form: CharacterUpdateRequest;
  onChange: (form: CharacterUpdateRequest) => void;
  onSave: () => void;
  onCancel: () => void;
  isSaving: boolean;
}) {
  const updateField = (field: keyof CharacterUpdateRequest, value: any) => {
    onChange({ ...form, [field]: value });
  };

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      {/* 编辑头部 */}
      <div className="p-4 border-b border-white/[0.08] flex items-center justify-between">
        <h3 className="text-sm font-medium text-white">编辑角色：{character.name}</h3>
        <div className="flex items-center gap-2">
          <button
            onClick={onCancel}
            disabled={isSaving}
            className="px-3 py-1.5 text-xs text-zinc-400 hover:text-white rounded-lg hover:bg-white/[0.05] transition-colors disabled:opacity-50"
          >
            取消
          </button>
          <button
            onClick={onSave}
            disabled={isSaving}
            className="px-3 py-1.5 text-xs bg-violet-500 text-white rounded-lg hover:bg-violet-600 transition-colors disabled:opacity-50 flex items-center gap-1.5"
          >
            {isSaving ? (
              <>
                <RefreshCw size={12} className="animate-spin" />
                保存中...
              </>
            ) : (
              <>
                <Save size={12} />
                保存
              </>
            )}
          </button>
        </div>
      </div>

      {/* 编辑表单 */}
      <div className="flex-1 overflow-y-auto custom-scrollbar p-6 space-y-5">
        {/* 基本信息 */}
        <FormSection title="基本信息">
          <div className="grid grid-cols-2 gap-4">
            <FormField label="名称">
              <input
                type="text"
                value={form.name || ''}
                onChange={(e) => updateField('name', e.target.value)}
                className="w-full h-9 px-3 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white focus:outline-none focus:border-violet-500/50"
              />
            </FormField>

            <FormField label="角色类型">
              <select
                value={form.type || 'minor'}
                onChange={(e) => updateField('type', e.target.value as CharacterType)}
                className="w-full h-9 px-3 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white focus:outline-none focus:border-violet-500/50"
              >
                <option value="protagonist">主角</option>
                <option value="main">主要角色</option>
                <option value="supporting">配角</option>
                <option value="minor">次要角色</option>
              </select>
            </FormField>

            <FormField label="性别">
              <input
                type="text"
                value={form.gender || ''}
                onChange={(e) => updateField('gender', e.target.value)}
                className="w-full h-9 px-3 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white focus:outline-none focus:border-violet-500/50"
              />
            </FormField>

            <FormField label="种族">
              <input
                type="text"
                value={form.species || ''}
                onChange={(e) => updateField('species', e.target.value)}
                className="w-full h-9 px-3 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white focus:outline-none focus:border-violet-500/50"
              />
            </FormField>

            <FormField label="头衔/职位">
              <input
                type="text"
                value={form.title || ''}
                onChange={(e) => updateField('title', e.target.value)}
                className="w-full h-9 px-3 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white focus:outline-none focus:border-violet-500/50"
              />
            </FormField>

            <FormField label="所属势力">
              <input
                type="text"
                value={form.affiliation || ''}
                onChange={(e) => updateField('affiliation', e.target.value)}
                className="w-full h-9 px-3 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white focus:outline-none focus:border-violet-500/50"
              />
            </FormField>
          </div>

          <FormField label="别名（用逗号分隔）" className="mt-4">
            <input
              type="text"
              value={(form.aliases || []).join(', ')}
              onChange={(e) => updateField('aliases', e.target.value.split(',').map(s => s.trim()).filter(Boolean))}
              placeholder="别名1, 别名2, ..."
              className="w-full h-9 px-3 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white placeholder:text-zinc-600 focus:outline-none focus:border-violet-500/50"
            />
          </FormField>
        </FormSection>

        {/* 外貌特征 */}
        <FormSection title="外貌特征">
          <textarea
            value={form.appearance || ''}
            onChange={(e) => updateField('appearance', e.target.value)}
            rows={3}
            className="w-full px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white resize-none focus:outline-none focus:border-violet-500/50"
          />
        </FormSection>

        {/* 性格特点 */}
        <FormSection title="性格特点（用逗号分隔）">
          <input
            type="text"
            value={(form.personality || []).join(', ')}
            onChange={(e) => updateField('personality', e.target.value.split(',').map(s => s.trim()).filter(Boolean))}
            placeholder="性格1, 性格2, ..."
            className="w-full h-9 px-3 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white placeholder:text-zinc-600 focus:outline-none focus:border-violet-500/50"
          />
        </FormSection>

        {/* 能力/技能 */}
        <FormSection title="能力/技能（用逗号分隔）">
          <input
            type="text"
            value={(form.abilities || []).join(', ')}
            onChange={(e) => updateField('abilities', e.target.value.split(',').map(s => s.trim()).filter(Boolean))}
            placeholder="能力1, 能力2, ..."
            className="w-full h-9 px-3 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white placeholder:text-zinc-600 focus:outline-none focus:border-violet-500/50"
          />
        </FormSection>

        {/* 背景故事 */}
        <FormSection title="背景故事">
          <textarea
            value={form.background || ''}
            onChange={(e) => updateField('background', e.target.value)}
            rows={4}
            className="w-full px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white resize-none focus:outline-none focus:border-violet-500/50"
          />
        </FormSection>

        {/* 角色发展 */}
        <FormSection title="角色发展弧线">
          <textarea
            value={form.character_arc || ''}
            onChange={(e) => updateField('character_arc', e.target.value)}
            rows={3}
            className="w-full px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white resize-none focus:outline-none focus:border-violet-500/50"
          />
        </FormSection>
      </div>
    </div>
  );
}

// ============ 辅助组件 ============

function StatCard({ icon, label, value }: { icon: React.ReactNode; label: string; value: string | number }) {
  return (
    <div className="p-3 bg-[#2a2a2e] rounded-lg border border-white/[0.05]">
      <div className="flex items-center gap-1.5 text-zinc-500 mb-1">
        {icon}
        <span className="text-[10px]">{label}</span>
      </div>
      <div className="text-sm font-medium text-white">{value}</div>
    </div>
  );
}

function InfoSection({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h4 className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider mb-3">{title}</h4>
      {children}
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

function VisualField({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <span className="text-[10px] text-zinc-500">{label}</span>
      <p className="text-xs text-zinc-300 mt-0.5">{value}</p>
    </div>
  );
}

function FormSection({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h4 className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider mb-3">{title}</h4>
      {children}
    </div>
  );
}

function FormField({ label, children, className = '' }: { label: string; children: React.ReactNode; className?: string }) {
  return (
    <div className={className}>
      <label className="block text-[10px] text-zinc-500 mb-1.5">{label}</label>
      {children}
    </div>
  );
}

