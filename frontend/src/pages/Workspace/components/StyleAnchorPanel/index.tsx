/**
 * 风格锚点面板组件
 * 显示风格锚点信息、维度详情和编辑功能
 */
import { useState, useMemo, useCallback } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/services/api';
import { 
  X, Palette, Sparkles, Check, AlertTriangle, 
  RefreshCw, Save, Edit3, Trash2, Eye,
  Sun, Droplets, Brush, Layers, Focus,
  Gauge, Type
} from 'lucide-react';
import type { 
  StyleAnchorInfo,
  StyleAnchorDimensionsInfo,
  StyleAnchorDimensionsBatchUpdateRequest,
} from '@/types/styleAnchor';

interface StyleAnchorPanelProps {
  isOpen: boolean;
  onClose: () => void;
  projectPath: string | null;
}

// 维度显示配置
const dimensionConfig: {
  key: keyof StyleAnchorDimensionsInfo;
  label: string;
  icon: React.ReactNode;
  color: 'violet' | 'cyan' | 'amber' | 'green' | 'rose' | 'blue' | 'orange';
  description: string;
}[] = [
  { 
    key: 'main_style', 
    label: '主画风类别', 
    icon: <Palette size={16} />, 
    color: 'violet',
    description: '整体视觉风格倾向，如写实、赛博朋克、水墨等'
  },
  { 
    key: 'art_mother', 
    label: '题材/美术母体', 
    icon: <Layers size={16} />, 
    color: 'cyan',
    description: '灵感来源与参考的艺术风格或作品'
  },
  { 
    key: 'linework', 
    label: '线稿与形体倾向', 
    icon: <Brush size={16} />, 
    color: 'amber',
    description: '线条风格、人物造型特点'
  },
  { 
    key: 'coloring_texture', 
    label: '上色与质感', 
    icon: <Droplets size={16} />, 
    color: 'rose',
    description: '色彩处理方式与材质表现'
  },
  { 
    key: 'lighting', 
    label: '光线基调', 
    icon: <Sun size={16} />, 
    color: 'orange',
    description: '整体光影氛围与明暗倾向'
  },
  { 
    key: 'color_palette', 
    label: '色彩倾向', 
    icon: <Sparkles size={16} />, 
    color: 'green',
    description: '主色调与配色风格'
  },
  { 
    key: 'clarity_detail', 
    label: '清晰度与细节', 
    icon: <Focus size={16} />, 
    color: 'blue',
    description: '画面精细程度与细节表现'
  },
];

const colorClasses = {
  violet: 'text-violet-400 bg-violet-500/10 border-violet-500/20',
  cyan: 'text-cyan-400 bg-cyan-500/10 border-cyan-500/20',
  amber: 'text-amber-400 bg-amber-500/10 border-amber-500/20',
  green: 'text-green-400 bg-green-500/10 border-green-500/20',
  rose: 'text-rose-400 bg-rose-500/10 border-rose-500/20',
  blue: 'text-blue-400 bg-blue-500/10 border-blue-500/20',
  orange: 'text-orange-400 bg-orange-500/10 border-orange-500/20',
};

export default function StyleAnchorPanel({ isOpen, onClose, projectPath }: StyleAnchorPanelProps) {
  const queryClient = useQueryClient();
  const [isEditMode, setIsEditMode] = useState(false);
  const [editingAnchorLine, setEditingAnchorLine] = useState('');
  const [editingDimensions, setEditingDimensions] = useState<StyleAnchorDimensionsBatchUpdateRequest>({});

  // 获取风格锚点状态
  const { data: statusData, isLoading: statusLoading } = useQuery({
    queryKey: ['styleAnchorStatus', projectPath],
    queryFn: () => api.getStyleAnchorStatus(),
    enabled: isOpen && !!projectPath,
  });

  // 获取风格锚点详情
  const { data: anchorData, isLoading: anchorLoading } = useQuery({
    queryKey: ['styleAnchor', projectPath],
    queryFn: () => api.getStyleAnchor(),
    enabled: isOpen && !!projectPath && statusData?.exists,
  });

  // 验证风格锚点
  const { data: validationData, refetch: refetchValidation } = useQuery({
    queryKey: ['styleAnchorValidation', projectPath],
    queryFn: () => api.validateStyleAnchor(),
    enabled: isOpen && !!projectPath && statusData?.exists,
  });

  // 更新锚点句 mutation
  const updateAnchorLineMutation = useMutation({
    mutationFn: async (anchorLine: string) => {
      return api.updateStyleAnchorLine(anchorLine);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['styleAnchor', projectPath] });
      queryClient.invalidateQueries({ queryKey: ['styleAnchorValidation', projectPath] });
    },
  });

  // 批量更新维度 mutation
  const updateDimensionsMutation = useMutation({
    mutationFn: async (dimensions: StyleAnchorDimensionsBatchUpdateRequest) => {
      return api.updateStyleAnchorDimensions(dimensions);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['styleAnchor', projectPath] });
      queryClient.invalidateQueries({ queryKey: ['styleAnchorValidation', projectPath] });
    },
  });

  // 重新生成锚点句 mutation
  const regenerateMutation = useMutation({
    mutationFn: async () => {
      return api.regenerateStyleAnchorLine();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['styleAnchor', projectPath] });
      queryClient.invalidateQueries({ queryKey: ['styleAnchorValidation', projectPath] });
    },
  });

  // 修正风格锚点 mutation
  const fixMutation = useMutation({
    mutationFn: async () => {
      return api.fixStyleAnchor();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['styleAnchor', projectPath] });
      queryClient.invalidateQueries({ queryKey: ['styleAnchorValidation', projectPath] });
    },
  });

  // 删除风格锚点 mutation
  const deleteMutation = useMutation({
    mutationFn: async () => {
      return api.deleteStyleAnchor();
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['styleAnchor', projectPath] });
      queryClient.invalidateQueries({ queryKey: ['styleAnchorStatus', projectPath] });
    },
  });

  // 进入编辑模式
  const handleEnterEditMode = useCallback(() => {
    if (anchorData?.style_anchor) {
      setEditingAnchorLine(anchorData.style_anchor.anchor_line || '');
      setEditingDimensions({
        main_style: anchorData.style_anchor.dimensions?.main_style,
        art_mother: anchorData.style_anchor.dimensions?.art_mother,
        linework: anchorData.style_anchor.dimensions?.linework,
        coloring_texture: anchorData.style_anchor.dimensions?.coloring_texture,
        lighting: anchorData.style_anchor.dimensions?.lighting,
        color_palette: anchorData.style_anchor.dimensions?.color_palette,
        clarity_detail: anchorData.style_anchor.dimensions?.clarity_detail,
      });
      setIsEditMode(true);
    }
  }, [anchorData]);

  // 保存编辑
  const handleSaveEdit = useCallback(async () => {
    try {
      // 更新锚点句
      if (editingAnchorLine !== anchorData?.style_anchor?.anchor_line) {
        await updateAnchorLineMutation.mutateAsync(editingAnchorLine);
      }
      // 更新维度
      const changedDimensions: StyleAnchorDimensionsBatchUpdateRequest = {};
      const dims = anchorData?.style_anchor?.dimensions;
      if (editingDimensions.main_style !== dims?.main_style) changedDimensions.main_style = editingDimensions.main_style;
      if (editingDimensions.art_mother !== dims?.art_mother) changedDimensions.art_mother = editingDimensions.art_mother;
      if (editingDimensions.linework !== dims?.linework) changedDimensions.linework = editingDimensions.linework;
      if (editingDimensions.coloring_texture !== dims?.coloring_texture) changedDimensions.coloring_texture = editingDimensions.coloring_texture;
      if (editingDimensions.lighting !== dims?.lighting) changedDimensions.lighting = editingDimensions.lighting;
      if (editingDimensions.color_palette !== dims?.color_palette) changedDimensions.color_palette = editingDimensions.color_palette;
      if (editingDimensions.clarity_detail !== dims?.clarity_detail) changedDimensions.clarity_detail = editingDimensions.clarity_detail;
      
      if (Object.keys(changedDimensions).length > 0) {
        await updateDimensionsMutation.mutateAsync(changedDimensions);
      }
      setIsEditMode(false);
    } catch (error) {
      console.error('保存失败:', error);
    }
  }, [editingAnchorLine, editingDimensions, anchorData, updateAnchorLineMutation, updateDimensionsMutation]);

  // 取消编辑
  const handleCancelEdit = useCallback(() => {
    setIsEditMode(false);
    setEditingAnchorLine('');
    setEditingDimensions({});
  }, []);

  // 删除风格锚点
  const handleDelete = useCallback(async () => {
    if (confirm('确定要删除风格锚点吗？这将删除所有风格数据。')) {
      await deleteMutation.mutateAsync();
    }
  }, [deleteMutation]);

  if (!isOpen) return null;

  const hasData = statusData?.exists && anchorData?.success && anchorData?.style_anchor;
  const styleAnchor = anchorData?.style_anchor;
  const isLoading = statusLoading || anchorLoading;
  const isSaving = updateAnchorLineMutation.isPending || updateDimensionsMutation.isPending;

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
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-fuchsia-500 flex items-center justify-center">
              <Palette size={20} className="text-white" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-white">风格锚点</h2>
              {hasData && (
                <p className="text-xs text-zinc-500">
                  视觉风格定义 · {styleAnchor?.confidence ? `${(styleAnchor.confidence * 100).toFixed(0)}% 置信度` : ''}
                </p>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2">
            {hasData && !isEditMode && (
              <>
                <button
                  onClick={handleEnterEditMode}
                  className="px-3 py-1.5 text-xs text-violet-400 hover:bg-violet-500/10 rounded-lg transition-colors flex items-center gap-1.5"
                >
                  <Edit3 size={14} />
                  编辑
                </button>
                <button
                  onClick={() => regenerateMutation.mutate()}
                  disabled={regenerateMutation.isPending}
                  className="px-3 py-1.5 text-xs text-cyan-400 hover:bg-cyan-500/10 rounded-lg transition-colors flex items-center gap-1.5 disabled:opacity-50"
                >
                  <RefreshCw size={14} className={regenerateMutation.isPending ? 'animate-spin' : ''} />
                  重新生成
                </button>
                <button
                  onClick={handleDelete}
                  disabled={deleteMutation.isPending}
                  className="px-3 py-1.5 text-xs text-red-400 hover:bg-red-500/10 rounded-lg transition-colors flex items-center gap-1.5 disabled:opacity-50"
                >
                  <Trash2 size={14} />
                  删除
                </button>
              </>
            )}
            <button
              onClick={onClose}
              className="p-2 text-zinc-500 hover:text-white rounded-lg hover:bg-white/[0.05] transition-colors"
            >
              <X size={20} />
            </button>
          </div>
        </div>

        {/* 加载状态 */}
        {isLoading && (
          <div className="flex-1 flex items-center justify-center">
            <div className="text-center">
              <RefreshCw size={32} className="animate-spin text-violet-500 mx-auto mb-4" />
              <p className="text-zinc-500">加载中...</p>
            </div>
          </div>
        )}

        {/* 无数据状态 */}
        {!isLoading && !hasData && (
          <div className="flex-1 flex items-center justify-center">
            <div className="text-center">
              <div className="w-20 h-20 rounded-2xl bg-[#222225] flex items-center justify-center mx-auto mb-4">
                <Palette size={32} className="text-zinc-600" />
              </div>
              <p className="text-zinc-500 mb-2">暂无风格锚点数据</p>
              <p className="text-xs text-zinc-600">请先运行风格提取</p>
            </div>
          </div>
        )}

        {/* 有数据时显示 */}
        {!isLoading && hasData && styleAnchor && (
          <div className="flex-1 overflow-y-auto">
            {/* 验证状态 */}
            {validationData && (
              <div className={`mx-6 mt-4 p-3 rounded-lg border ${
                validationData.passed 
                  ? 'bg-green-500/5 border-green-500/20' 
                  : 'bg-amber-500/5 border-amber-500/20'
              }`}>
                <div className="flex items-center gap-2">
                  {validationData.passed ? (
                    <>
                      <Check size={16} className="text-green-400" />
                      <span className="text-sm text-green-400">风格锚点验证通过</span>
                    </>
                  ) : (
                    <>
                      <AlertTriangle size={16} className="text-amber-400" />
                      <span className="text-sm text-amber-400">
                        存在 {validationData.violations?.length || 0} 个问题
                      </span>
                      {!isEditMode && (
                        <button
                          onClick={() => fixMutation.mutate()}
                          disabled={fixMutation.isPending}
                          className="ml-auto px-2 py-1 text-xs text-amber-400 hover:bg-amber-500/10 rounded transition-colors"
                        >
                          {fixMutation.isPending ? '修正中...' : '自动修正'}
                        </button>
                      )}
                    </>
                  )}
                </div>
                {!validationData.passed && validationData.violations && validationData.violations.length > 0 && (
                  <div className="mt-2 text-xs text-amber-400/80">
                    {validationData.violations.map((v, i) => (
                      <div key={i} className="mt-1">• {v}</div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* 锚点句 */}
            <div className="px-6 py-5 border-b border-white/[0.08]">
              <div className="flex items-center gap-2 mb-3">
                <Type size={16} className="text-violet-400" />
                <h3 className="text-sm font-medium text-white">锚点句</h3>
                <span className="text-[10px] text-zinc-500">（25-60字）</span>
              </div>
              {isEditMode ? (
                <textarea
                  value={editingAnchorLine}
                  onChange={(e) => setEditingAnchorLine(e.target.value)}
                  className="w-full px-4 py-3 bg-[#222225] border border-white/[0.1] rounded-xl text-white resize-none focus:outline-none focus:border-violet-500/50"
                  rows={3}
                  placeholder="描述整体视觉风格的锚点句..."
                />
              ) : (
                <div className="bg-gradient-to-br from-violet-500/10 to-fuchsia-500/10 border border-violet-500/20 rounded-xl p-4">
                  <p className="text-white leading-relaxed">
                    {styleAnchor.anchor_line || '暂无锚点句'}
                  </p>
                </div>
              )}
              {!isEditMode && styleAnchor.anchor_line && (
                <div className="flex items-center gap-3 mt-2 text-[10px] text-zinc-500">
                  <span>{styleAnchor.anchor_line.length} 字</span>
                  {styleAnchor.source_scope && (
                    <span>来源: {styleAnchor.source_scope}</span>
                  )}
                </div>
              )}
            </div>

            {/* 风格维度 */}
            <div className="px-6 py-5">
              <div className="flex items-center gap-2 mb-4">
                <Gauge size={16} className="text-cyan-400" />
                <h3 className="text-sm font-medium text-white">风格维度</h3>
              </div>
              <div className="grid grid-cols-1 gap-3">
                {dimensionConfig.map((dim) => {
                  const value = isEditMode 
                    ? editingDimensions[dim.key] 
                    : styleAnchor.dimensions?.[dim.key];
                  
                  return (
                    <div 
                      key={dim.key}
                      className={`p-4 rounded-xl border ${colorClasses[dim.color]} bg-opacity-50`}
                    >
                      <div className="flex items-start gap-3">
                        <div className={`w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 ${colorClasses[dim.color]}`}>
                          {dim.icon}
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 mb-1">
                            <span className="text-sm font-medium text-white">{dim.label}</span>
                          </div>
                          {isEditMode ? (
                            <input
                              type="text"
                              value={value || ''}
                              onChange={(e) => setEditingDimensions(prev => ({
                                ...prev,
                                [dim.key]: e.target.value,
                              }))}
                              className="w-full px-3 py-2 bg-[#1a1a1d] border border-white/[0.1] rounded-lg text-sm text-white focus:outline-none focus:border-violet-500/50"
                              placeholder={dim.description}
                            />
                          ) : (
                            <p className="text-sm text-zinc-300">
                              {value || <span className="text-zinc-500 italic">未定义</span>}
                            </p>
                          )}
                          {!isEditMode && (
                            <p className="text-[10px] text-zinc-500 mt-1">{dim.description}</p>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* 编辑模式按钮 */}
            {isEditMode && (
              <div className="sticky bottom-0 px-6 py-4 bg-[#1a1a1d] border-t border-white/[0.08] flex items-center justify-end gap-3">
                <button
                  onClick={handleCancelEdit}
                  disabled={isSaving}
                  className="px-4 py-2 text-sm text-zinc-400 hover:text-white transition-colors"
                >
                  取消
                </button>
                <button
                  onClick={handleSaveEdit}
                  disabled={isSaving}
                  className="px-4 py-2 text-sm bg-violet-500 text-white rounded-lg hover:bg-violet-600 transition-colors flex items-center gap-2 disabled:opacity-50"
                >
                  {isSaving ? (
                    <>
                      <RefreshCw size={14} className="animate-spin" />
                      保存中...
                    </>
                  ) : (
                    <>
                      <Save size={14} />
                      保存更改
                    </>
                  )}
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

