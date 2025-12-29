/**
 * 角色视觉管理面板
 * 显示角色图像、编辑提示词、重新生成图像
 */
import { useState, useCallback, useMemo } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/services/api';
import {
  X, Image, Search, User, RefreshCw, Trash2, Edit2, Save, XCircle,
  CheckCircle, AlertCircle, Download, Eye, Sparkles, Palette, Camera,
  ChevronRight, ChevronDown, Loader2, Play, ImagePlus
} from 'lucide-react';
import type {
  CharacterVisualSummaryInfo,
  CharacterVisualInfo,
  CharacterVisualPromptsUpdateRequest,
  ImageType,
} from '@/types/characterVisual';

interface CharacterVisualPanelProps {
  isOpen: boolean;
  onClose: () => void;
  projectPath: string | null;
}

// 状态颜色映射
const statusColors = {
  pending: { bg: 'bg-zinc-500/20', text: 'text-zinc-400', label: '待处理' },
  processing: { bg: 'bg-blue-500/20', text: 'text-blue-400', label: '处理中' },
  completed: { bg: 'bg-emerald-500/20', text: 'text-emerald-400', label: '已完成' },
  failed: { bg: 'bg-red-500/20', text: 'text-red-400', label: '失败' },
};

export default function CharacterVisualPanel({ isOpen, onClose, projectPath }: CharacterVisualPanelProps) {
  const queryClient = useQueryClient();
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedCharacter, setSelectedCharacter] = useState<string | null>(null);
  const [isEditing, setIsEditing] = useState(false);
  const [editPrompts, setEditPrompts] = useState<CharacterVisualPromptsUpdateRequest>({});
  const [regeneratingType, setRegeneratingType] = useState<ImageType | null>(null);
  const [expandedSections, setExpandedSections] = useState<Set<string>>(new Set(['portrait', 'full_body']));

  // 获取视觉状态
  const { data: statusData, refetch: refetchStatus } = useQuery({
    queryKey: ['characterVisualStatus', projectPath],
    queryFn: () => api.getCharacterVisualStatus(),
    enabled: isOpen && !!projectPath,
  });

  // 获取视觉列表
  const { data: listData, isLoading: isListLoading, refetch: refetchList } = useQuery({
    queryKey: ['characterVisualList', projectPath],
    queryFn: () => api.getCharacterVisualList(),
    enabled: isOpen && !!projectPath,
  });

  // 获取角色详情
  const { data: detailData, isLoading: isDetailLoading, refetch: refetchDetail } = useQuery({
    queryKey: ['characterVisualDetail', selectedCharacter],
    queryFn: () => api.getCharacterVisualDetail(selectedCharacter!),
    enabled: isOpen && !!selectedCharacter,
  });

  // 更新提示词
  const updatePromptsMutation = useMutation({
    mutationFn: ({ name, prompts }: { name: string; prompts: CharacterVisualPromptsUpdateRequest }) =>
      api.updateCharacterVisualPrompts(name, prompts),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['characterVisualDetail', selectedCharacter] });
      setIsEditing(false);
      setEditPrompts({});
    },
  });

  // 删除视觉数据
  const deleteMutation = useMutation({
    mutationFn: (name: string) => api.deleteCharacterVisual(name),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['characterVisualList'] });
      queryClient.invalidateQueries({ queryKey: ['characterVisualStatus'] });
      setSelectedCharacter(null);
    },
  });

  // 重新生成图像
  const regenerateMutation = useMutation({
    mutationFn: ({ name, types }: { name: string; types?: ImageType[] }) =>
      api.regenerateCharacterVisual(name, types ? { output_types: types } : undefined),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['characterVisualDetail', selectedCharacter] });
      queryClient.invalidateQueries({ queryKey: ['characterVisualList'] });
      queryClient.invalidateQueries({ queryKey: ['characterVisualStatus'] });
      setRegeneratingType(null);
    },
    onError: () => {
      setRegeneratingType(null);
    },
  });

  // 导出视觉数据
  const exportMutation = useMutation({
    mutationFn: () => api.exportCharacterVisuals(),
  });

  // 运行视觉生成（异步）
  const runGenerationMutation = useMutation({
    mutationFn: (generateImages: boolean) => api.runCharacterVisualGeneration(generateImages),
    onSuccess: () => {
      // 任务已创建，刷新状态
      refetchStatus();
      refetchList();
    },
  });

  // 过滤角色列表
  const filteredVisuals = useMemo(() => {
    if (!listData?.visuals) return [];
    if (!searchTerm) return listData.visuals;
    return listData.visuals.filter(v =>
      v.character_name.toLowerCase().includes(searchTerm.toLowerCase())
    );
  }, [listData?.visuals, searchTerm]);

  // 开始编辑
  const handleStartEdit = useCallback(() => {
    if (detailData?.visual?.prompts) {
      setEditPrompts({
        portrait_cn: detailData.visual.prompts.portrait_cn,
        portrait_en: detailData.visual.prompts.portrait_en,
        full_body_cn: detailData.visual.prompts.full_body_cn,
        full_body_en: detailData.visual.prompts.full_body_en,
      });
      setIsEditing(true);
    }
  }, [detailData]);

  // 保存编辑
  const handleSave = useCallback(() => {
    if (selectedCharacter && editPrompts) {
      updatePromptsMutation.mutate({ name: selectedCharacter, prompts: editPrompts });
    }
  }, [selectedCharacter, editPrompts, updatePromptsMutation]);

  // 取消编辑
  const handleCancelEdit = useCallback(() => {
    setIsEditing(false);
    setEditPrompts({});
  }, []);

  // 删除
  const handleDelete = useCallback(() => {
    if (selectedCharacter && confirm(`确定要删除「${selectedCharacter}」的视觉数据吗？这将同时删除所有已生成的图像。`)) {
      deleteMutation.mutate(selectedCharacter);
    }
  }, [selectedCharacter, deleteMutation]);

  // 重新生成
  const handleRegenerate = useCallback((type?: ImageType) => {
    if (!selectedCharacter) return;
    setRegeneratingType(type || null);
    regenerateMutation.mutate({
      name: selectedCharacter,
      types: type ? [type] : undefined,
    });
  }, [selectedCharacter, regenerateMutation]);

  // 切换展开
  const toggleSection = useCallback((section: string) => {
    setExpandedSections(prev => {
      const next = new Set(prev);
      if (next.has(section)) {
        next.delete(section);
      } else {
        next.add(section);
      }
      return next;
    });
  }, []);

  // 刷新所有数据
  const handleRefresh = useCallback(() => {
    refetchStatus();
    refetchList();
    if (selectedCharacter) {
      refetchDetail();
    }
  }, [refetchStatus, refetchList, refetchDetail, selectedCharacter]);

  if (!isOpen) return null;

  const visual = detailData?.visual;
  const hasData = statusData?.exists && (listData?.total ?? 0) > 0;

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
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-pink-500/20 to-purple-500/20 flex items-center justify-center">
              <Palette size={16} className="text-pink-400" />
            </div>
            <div>
              <h2 className="text-sm font-medium text-white">角色视觉管理</h2>
              <p className="text-[10px] text-zinc-500">
                {hasData ? `共 ${listData?.total || 0} 个角色` : '暂无数据'}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {/* 运行生成按钮 */}
            <button
              onClick={() => runGenerationMutation.mutate(true)}
              disabled={runGenerationMutation.isPending}
              className="px-3 py-1.5 text-xs bg-gradient-to-r from-pink-500/20 to-purple-500/20 
                       text-pink-400 rounded-lg hover:from-pink-500/30 hover:to-purple-500/30 
                       transition-colors flex items-center gap-1.5 border border-pink-500/20
                       disabled:opacity-50"
            >
              {runGenerationMutation.isPending ? (
                <Loader2 size={12} className="animate-spin" />
              ) : (
                <Play size={12} />
              )}
              生成所有角色图像
            </button>

            {/* 导出按钮 */}
            {hasData && (
              <button
                onClick={() => exportMutation.mutate()}
                disabled={exportMutation.isPending}
                className="p-2 text-zinc-500 hover:text-white rounded-lg hover:bg-white/[0.05] transition-colors"
                title="导出视觉数据"
              >
                {exportMutation.isPending ? (
                  <Loader2 size={16} className="animate-spin" />
                ) : (
                  <Download size={16} />
                )}
              </button>
            )}

            <button
              onClick={handleRefresh}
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

        {/* 统计卡片 */}
        {statusData?.exists && (
          <div className="px-6 py-4 border-b border-white/[0.08]">
            <div className="grid grid-cols-5 gap-3">
              <StatCard icon={<User size={14} />} label="总角色" value={statusData.total_characters} />
              <StatCard icon={<CheckCircle size={14} />} label="成功" value={statusData.success_count} color="emerald" />
              <StatCard icon={<AlertCircle size={14} />} label="失败" value={statusData.failed_count} color="red" />
              <StatCard icon={<Camera size={14} />} label="头像" value={statusData.portrait_count} color="pink" />
              <StatCard icon={<Image size={14} />} label="全身照" value={statusData.full_body_count} color="purple" />
            </div>
          </div>
        )}

        {/* 主体内容 */}
        <div className="flex-1 flex overflow-hidden">
          {/* 左侧角色列表 */}
          <div className="w-72 border-r border-white/[0.08] flex flex-col flex-shrink-0">
            {/* 搜索 */}
            <div className="p-4 border-b border-white/[0.08]">
              <div className="relative">
                <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500" />
                <input
                  type="text"
                  placeholder="搜索角色..."
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  className="w-full h-9 pl-9 pr-3 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/50"
                />
              </div>
            </div>

            {/* 列表 */}
            <div className="flex-1 overflow-y-auto custom-scrollbar">
              {isListLoading ? (
                <div className="flex items-center justify-center h-40">
                  <RefreshCw size={20} className="animate-spin text-pink-500" />
                </div>
              ) : filteredVisuals.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-40 text-zinc-500">
                  <Image size={32} className="mb-2 opacity-50" />
                  <p className="text-sm">暂无角色视觉数据</p>
                  <p className="text-[10px] mt-1">点击上方按钮开始生成</p>
                </div>
              ) : (
                <div className="p-2 space-y-1">
                  {filteredVisuals.map((item) => (
                    <CharacterListItem
                      key={item.character_name}
                      item={item}
                      isSelected={selectedCharacter === item.character_name}
                      onClick={() => setSelectedCharacter(item.character_name)}
                    />
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* 右侧详情 */}
          <div className="flex-1 flex flex-col overflow-hidden">
            {selectedCharacter && visual ? (
              isEditing ? (
                <PromptEditView
                  characterName={selectedCharacter}
                  prompts={editPrompts}
                  onChange={setEditPrompts}
                  onSave={handleSave}
                  onCancel={handleCancelEdit}
                  isSaving={updatePromptsMutation.isPending}
                />
              ) : (
                <CharacterDetailView
                  visual={visual}
                  isLoading={isDetailLoading}
                  expandedSections={expandedSections}
                  onToggleSection={toggleSection}
                  onEdit={handleStartEdit}
                  onDelete={handleDelete}
                  onRegenerate={handleRegenerate}
                  isDeleting={deleteMutation.isPending}
                  regeneratingType={regeneratingType}
                  isRegenerating={regenerateMutation.isPending}
                />
              )
            ) : (
              <div className="flex-1 flex items-center justify-center">
                <div className="text-center text-zinc-500">
                  <Palette size={48} className="mx-auto mb-4 opacity-30" />
                  <p className="text-sm">选择一个角色查看视觉数据</p>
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

function StatCard({
  icon,
  label,
  value,
  color = 'zinc',
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
  color?: 'zinc' | 'emerald' | 'red' | 'pink' | 'purple';
}) {
  const colorClasses = {
    zinc: 'text-zinc-400',
    emerald: 'text-emerald-400',
    red: 'text-red-400',
    pink: 'text-pink-400',
    purple: 'text-purple-400',
  };

  return (
    <div className="p-3 bg-[#2a2a2e] rounded-lg border border-white/[0.05]">
      <div className={`flex items-center gap-1.5 ${colorClasses[color]} mb-1`}>
        {icon}
        <span className="text-[10px]">{label}</span>
      </div>
      <div className="text-lg font-semibold text-white">{value}</div>
    </div>
  );
}

function CharacterListItem({
  item,
  isSelected,
  onClick,
}: {
  item: CharacterVisualSummaryInfo;
  isSelected: boolean;
  onClick: () => void;
}) {
  const status = statusColors[item.status] || statusColors.pending;

  return (
    <button
      onClick={onClick}
      className={`
        w-full text-left px-3 py-2.5 rounded-lg transition-all
        ${isSelected
          ? 'bg-pink-500/15 border border-pink-500/30'
          : 'hover:bg-white/[0.03] border border-transparent'
        }
      `}
    >
      <div className="flex items-center gap-2.5">
        <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-pink-500/20 to-purple-500/20 flex items-center justify-center flex-shrink-0">
          <span className="text-xs font-medium text-pink-400">
            {item.character_name.charAt(0)}
          </span>
        </div>

        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-1.5">
            <span className="text-sm font-medium text-white truncate">
              {item.character_name}
            </span>
          </div>

          <div className="flex items-center gap-2 mt-0.5">
            <span className={`px-1.5 py-0.5 text-[9px] rounded ${status.bg} ${status.text}`}>
              {status.label}
            </span>
            {item.has_portrait && (
              <Camera size={10} className="text-pink-400" title="已有头像" />
            )}
            {item.has_full_body && (
              <Image size={10} className="text-purple-400" title="已有全身照" />
            )}
          </div>
        </div>

        <ChevronRight size={14} className={`text-zinc-600 ${isSelected ? 'text-pink-400' : ''}`} />
      </div>
    </button>
  );
}

function CharacterDetailView({
  visual,
  isLoading,
  expandedSections,
  onToggleSection,
  onEdit,
  onDelete,
  onRegenerate,
  isDeleting,
  regeneratingType,
  isRegenerating,
}: {
  visual: CharacterVisualInfo;
  isLoading: boolean;
  expandedSections: Set<string>;
  onToggleSection: (section: string) => void;
  onEdit: () => void;
  onDelete: () => void;
  onRegenerate: (type?: ImageType) => void;
  isDeleting: boolean;
  regeneratingType: ImageType | null;
  isRegenerating: boolean;
}) {
  const status = statusColors[visual.status] || statusColors.pending;

  if (isLoading) {
    return (
      <div className="flex-1 flex items-center justify-center">
        <RefreshCw size={24} className="animate-spin text-pink-500" />
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto custom-scrollbar">
      {/* 头部信息 */}
      <div className="p-6 border-b border-white/[0.08]">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-4">
            <div className="w-16 h-16 rounded-xl bg-gradient-to-br from-pink-500/20 to-purple-500/20 flex items-center justify-center">
              <span className="text-2xl font-bold text-pink-400">
                {visual.character_name.charAt(0)}
              </span>
            </div>

            <div>
              <h3 className="text-xl font-semibold text-white">{visual.character_name}</h3>
              <div className="flex items-center gap-2 mt-1">
                <span className={`px-2 py-0.5 text-[10px] rounded ${status.bg} ${status.text}`}>
                  {status.label}
                </span>
                {visual.completed_at && (
                  <span className="text-[10px] text-zinc-500">
                    生成于 {new Date(visual.completed_at).toLocaleString('zh-CN')}
                  </span>
                )}
              </div>
              {visual.error && (
                <p className="text-xs text-red-400 mt-1">{visual.error}</p>
              )}
            </div>
          </div>

          <div className="flex items-center gap-1">
            <button
              onClick={() => onRegenerate()}
              disabled={isRegenerating}
              className="px-3 py-1.5 text-xs bg-gradient-to-r from-pink-500/20 to-purple-500/20 
                       text-pink-400 rounded-lg hover:from-pink-500/30 hover:to-purple-500/30 
                       transition-colors flex items-center gap-1.5 border border-pink-500/20
                       disabled:opacity-50"
              title="重新生成所有图像"
            >
              {isRegenerating && !regeneratingType ? (
                <Loader2 size={12} className="animate-spin" />
              ) : (
                <RefreshCw size={12} />
              )}
              重新生成
            </button>
            <button
              onClick={onEdit}
              className="p-2 text-zinc-500 hover:text-pink-400 rounded-lg hover:bg-pink-500/10 transition-colors"
              title="编辑提示词"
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
      </div>

      {/* 图像展示 */}
      <div className="p-6 space-y-6">
        {/* 头像 */}
        <ImageSection
          title="角色头像"
          imageType="portrait"
          characterName={visual.character_name}
          imageInfo={visual.images?.portrait}
          promptCn={visual.prompts?.portrait_cn}
          promptEn={visual.prompts?.portrait_en}
          isExpanded={expandedSections.has('portrait')}
          onToggle={() => onToggleSection('portrait')}
          onRegenerate={() => onRegenerate('portrait')}
          isRegenerating={isRegenerating && regeneratingType === 'portrait'}
        />

        {/* 全身照 */}
        <ImageSection
          title="角色全身照"
          imageType="full_body"
          characterName={visual.character_name}
          imageInfo={visual.images?.full_body}
          promptCn={visual.prompts?.full_body_cn}
          promptEn={visual.prompts?.full_body_en}
          isExpanded={expandedSections.has('full_body')}
          onToggle={() => onToggleSection('full_body')}
          onRegenerate={() => onRegenerate('full_body')}
          isRegenerating={isRegenerating && regeneratingType === 'full_body'}
        />
      </div>
    </div>
  );
}

function ImageSection({
  title,
  imageType,
  characterName,
  imageInfo,
  promptCn,
  promptEn,
  isExpanded,
  onToggle,
  onRegenerate,
  isRegenerating,
}: {
  title: string;
  imageType: ImageType;
  characterName: string;
  imageInfo?: { urls: string[]; files: string[]; success: boolean; error?: string };
  promptCn?: string;
  promptEn?: string;
  isExpanded: boolean;
  onToggle: () => void;
  onRegenerate: () => void;
  isRegenerating: boolean;
}) {
  const hasImage = imageInfo?.files && imageInfo.files.length > 0;
  const imageUrl = api.getCharacterVisualImageUrl(characterName, imageType);

  return (
    <div className="bg-[#222225] rounded-xl border border-white/[0.05] overflow-hidden">
      {/* 头部 */}
      <div className="w-full px-4 py-3 flex items-center justify-between hover:bg-white/[0.02] transition-colors">
        <button
          onClick={onToggle}
          className="flex items-center gap-2 flex-1 text-left"
        >
          {imageType === 'portrait' ? (
            <Camera size={16} className="text-pink-400" />
          ) : (
            <Image size={16} className="text-purple-400" />
          )}
          <span className="text-sm font-medium text-white">{title}</span>
          {hasImage ? (
            <CheckCircle size={12} className="text-emerald-400" />
          ) : (
            <span className="text-[10px] px-1.5 py-0.5 bg-zinc-700/50 text-zinc-400 rounded">未生成</span>
          )}
        </button>
        <div className="flex items-center gap-2">
          <button
            onClick={onRegenerate}
            disabled={isRegenerating}
            className="px-2 py-1 text-[10px] text-zinc-400 hover:text-pink-400 rounded hover:bg-pink-500/10 transition-colors flex items-center gap-1 disabled:opacity-50"
          >
            {isRegenerating ? (
              <Loader2 size={10} className="animate-spin" />
            ) : (
              <RefreshCw size={10} />
            )}
            重新生成
          </button>
          <button onClick={onToggle} className="p-1 hover:bg-white/[0.05] rounded transition-colors">
            {isExpanded ? <ChevronDown size={16} className="text-zinc-500" /> : <ChevronRight size={16} className="text-zinc-500" />}
          </button>
        </div>
      </div>

      {/* 展开内容 */}
      {isExpanded && (
        <div className="px-4 pb-4 space-y-4">
          {/* 图像显示 */}
          <div className="flex justify-center">
            {hasImage ? (
              <div className="relative group">
                <img
                  src={imageUrl}
                  alt={`${characterName} ${title}`}
                  className="max-h-80 rounded-lg border border-white/[0.1] object-contain"
                  onError={(e) => {
                    (e.target as HTMLImageElement).src = '';
                    (e.target as HTMLImageElement).classList.add('hidden');
                  }}
                />
                <div className="absolute inset-0 bg-black/50 opacity-0 group-hover:opacity-100 transition-opacity rounded-lg flex items-center justify-center gap-2">
                  <a
                    href={imageUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="p-2 bg-white/10 rounded-lg hover:bg-white/20 transition-colors"
                    title="查看原图"
                  >
                    <Eye size={16} className="text-white" />
                  </a>
                  <a
                    href={imageUrl}
                    download={`${characterName}_${imageType}.png`}
                    className="p-2 bg-white/10 rounded-lg hover:bg-white/20 transition-colors"
                    title="下载图像"
                  >
                    <Download size={16} className="text-white" />
                  </a>
                </div>
              </div>
            ) : (
              <div className="w-64 h-64 bg-[#1a1a1d] rounded-lg border border-dashed border-white/[0.1] flex flex-col items-center justify-center text-zinc-500">
                <ImagePlus size={32} className="mb-2 opacity-50" />
                <p className="text-xs">暂无图像</p>
                <button
                  onClick={onRegenerate}
                  disabled={isRegenerating}
                  className="mt-2 px-3 py-1 text-[10px] bg-pink-500/20 text-pink-400 rounded hover:bg-pink-500/30 transition-colors flex items-center gap-1 disabled:opacity-50"
                >
                  {isRegenerating ? (
                    <Loader2 size={10} className="animate-spin" />
                  ) : (
                    <Play size={10} />
                  )}
                  生成图像
                </button>
              </div>
            )}
          </div>

          {/* 提示词显示 */}
          {(promptCn || promptEn) && (
            <div className="space-y-3">
              {promptCn && (
                <div className="p-3 bg-[#1a1a1d] rounded-lg">
                  <div className="flex items-center gap-1.5 text-zinc-500 mb-1.5">
                    <Sparkles size={10} />
                    <span className="text-[10px] font-medium uppercase">中文提示词</span>
                  </div>
                  <p className="text-xs text-zinc-300 leading-relaxed">{promptCn}</p>
                </div>
              )}
              {promptEn && (
                <div className="p-3 bg-[#1a1a1d] rounded-lg">
                  <div className="flex items-center gap-1.5 text-zinc-500 mb-1.5">
                    <Sparkles size={10} />
                    <span className="text-[10px] font-medium uppercase">English Prompt</span>
                  </div>
                  <p className="text-xs text-zinc-300 leading-relaxed font-mono">{promptEn}</p>
                </div>
              )}
            </div>
          )}

          {/* 错误信息 */}
          {imageInfo?.error && (
            <div className="p-3 bg-red-500/10 border border-red-500/20 rounded-lg">
              <div className="flex items-center gap-1.5 text-red-400 mb-1">
                <AlertCircle size={12} />
                <span className="text-xs font-medium">生成失败</span>
              </div>
              <p className="text-xs text-red-300">{imageInfo.error}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function PromptEditView({
  characterName,
  prompts,
  onChange,
  onSave,
  onCancel,
  isSaving,
}: {
  characterName: string;
  prompts: CharacterVisualPromptsUpdateRequest;
  onChange: (prompts: CharacterVisualPromptsUpdateRequest) => void;
  onSave: () => void;
  onCancel: () => void;
  isSaving: boolean;
}) {
  const updateField = (field: keyof CharacterVisualPromptsUpdateRequest, value: string) => {
    onChange({ ...prompts, [field]: value });
  };

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      {/* 头部 */}
      <div className="p-4 border-b border-white/[0.08] flex items-center justify-between">
        <h3 className="text-sm font-medium text-white">编辑提示词：{characterName}</h3>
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
            className="px-3 py-1.5 text-xs bg-pink-500 text-white rounded-lg hover:bg-pink-600 transition-colors disabled:opacity-50 flex items-center gap-1.5"
          >
            {isSaving ? (
              <>
                <Loader2 size={12} className="animate-spin" />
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
      <div className="flex-1 overflow-y-auto custom-scrollbar p-6 space-y-6">
        {/* 头像提示词 */}
        <div className="space-y-4">
          <h4 className="text-xs font-medium text-zinc-400 uppercase tracking-wider flex items-center gap-2">
            <Camera size={14} className="text-pink-400" />
            头像提示词
          </h4>
          
          <div>
            <label className="block text-[10px] text-zinc-500 mb-1.5">中文提示词</label>
            <textarea
              value={prompts.portrait_cn || ''}
              onChange={(e) => updateField('portrait_cn', e.target.value)}
              rows={4}
              className="w-full px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white resize-none focus:outline-none focus:border-pink-500/50"
              placeholder="输入中文提示词..."
            />
          </div>

          <div>
            <label className="block text-[10px] text-zinc-500 mb-1.5">English Prompt</label>
            <textarea
              value={prompts.portrait_en || ''}
              onChange={(e) => updateField('portrait_en', e.target.value)}
              rows={4}
              className="w-full px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white font-mono resize-none focus:outline-none focus:border-pink-500/50"
              placeholder="Enter English prompt..."
            />
          </div>
        </div>

        {/* 全身照提示词 */}
        <div className="space-y-4">
          <h4 className="text-xs font-medium text-zinc-400 uppercase tracking-wider flex items-center gap-2">
            <Image size={14} className="text-purple-400" />
            全身照提示词
          </h4>
          
          <div>
            <label className="block text-[10px] text-zinc-500 mb-1.5">中文提示词</label>
            <textarea
              value={prompts.full_body_cn || ''}
              onChange={(e) => updateField('full_body_cn', e.target.value)}
              rows={4}
              className="w-full px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white resize-none focus:outline-none focus:border-purple-500/50"
              placeholder="输入中文提示词..."
            />
          </div>

          <div>
            <label className="block text-[10px] text-zinc-500 mb-1.5">English Prompt</label>
            <textarea
              value={prompts.full_body_en || ''}
              onChange={(e) => updateField('full_body_en', e.target.value)}
              rows={4}
              className="w-full px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-lg text-sm text-white font-mono resize-none focus:outline-none focus:border-purple-500/50"
              placeholder="Enter English prompt..."
            />
          </div>
        </div>
      </div>
    </div>
  );
}

