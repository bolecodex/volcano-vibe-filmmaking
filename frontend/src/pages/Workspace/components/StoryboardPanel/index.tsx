/**
 * 分镜面板组件
 * 显示分镜汇总、集列表、场景列表、帧详情和编辑功能
 */
import { useState, useMemo, useCallback } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/services/api';
import { 
  X, Film, Play, Clock, Camera, 
  ChevronRight, ChevronDown, Eye, Edit3, Trash2, Copy, Split,
  Merge, Plus, Save, RotateCcw, Image, MessageSquare, Users,
  Move, Video, Maximize, Minimize
} from 'lucide-react';
import type { 
  EpisodeInfo, 
  SceneInfo,
  FrameDetailInfo,
  FrameUpdateRequest,
  SHOT_TYPES,
  CAMERA_MOVEMENTS,
  CAMERA_ANGLES,
  FRAME_TYPES,
} from '@/types/storyboard';

interface StoryboardPanelProps {
  isOpen: boolean;
  onClose: () => void;
  projectPath: string | null;
}

// 景别选项
const shotTypeOptions = [
  { value: 'ECU', label: '特写 (ECU)' },
  { value: 'CU', label: '近景 (CU)' },
  { value: 'MCU', label: '中近景 (MCU)' },
  { value: 'MS', label: '中景 (MS)' },
  { value: 'MLS', label: '中远景 (MLS)' },
  { value: 'LS', label: '远景 (LS)' },
  { value: 'ELS', label: '大远景 (ELS)' },
  { value: 'OTS', label: '过肩镜头 (OTS)' },
  { value: 'POV', label: '主观镜头 (POV)' },
  { value: 'INSERT', label: '插入镜头' },
];

// 镜头运动选项
const cameraMovementOptions = [
  { value: '静止', label: '静止' },
  { value: '推', label: '推镜头' },
  { value: '拉', label: '拉镜头' },
  { value: '摇', label: '摇镜头' },
  { value: '移', label: '移动镜头' },
  { value: '跟', label: '跟镜头' },
  { value: '升', label: '升镜头' },
  { value: '降', label: '降镜头' },
  { value: '环绕', label: '环绕镜头' },
  { value: '手持', label: '手持镜头' },
];

// 机位角度选项
const cameraAngleOptions = [
  { value: '平视', label: '平视' },
  { value: '俯视', label: '俯视' },
  { value: '仰视', label: '仰视' },
  { value: '鸟瞰', label: '鸟瞰' },
  { value: '斜角', label: '斜角' },
];

// 帧类型选项
const frameTypeOptions = [
  { value: '对话', label: '对话' },
  { value: '动作', label: '动作' },
  { value: '反应', label: '反应' },
  { value: '场景', label: '场景' },
  { value: '转场', label: '转场' },
  { value: '空镜', label: '空镜' },
];

export default function StoryboardPanel({ isOpen, onClose, projectPath }: StoryboardPanelProps) {
  const queryClient = useQueryClient();
  const [selectedEpisode, setSelectedEpisode] = useState<number | null>(null);
  const [selectedScene, setSelectedScene] = useState<number | null>(null);
  const [selectedFrame, setSelectedFrame] = useState<number | null>(null);
  const [expandedScenes, setExpandedScenes] = useState<Set<number>>(new Set());
  const [isEditMode, setIsEditMode] = useState(false);
  const [editingFrame, setEditingFrame] = useState<FrameDetailInfo | null>(null);
  const [activeTab, setActiveTab] = useState<'overview' | 'episodes'>('episodes');

  // 获取分镜汇总
  const { data: summaryData, isLoading: summaryLoading } = useQuery({
    queryKey: ['storyboardSummary', projectPath],
    queryFn: () => api.getStoryboardSummary(),
    enabled: isOpen && !!projectPath,
  });

  // 获取集数列表
  const { data: episodesData, isLoading: episodesLoading } = useQuery({
    queryKey: ['storyboardEpisodes', projectPath],
    queryFn: () => api.getStoryboardEpisodes(),
    enabled: isOpen && !!projectPath && summaryData?.success,
  });

  // 获取选中集的详情
  const { data: episodeDetailData, isLoading: episodeDetailLoading } = useQuery({
    queryKey: ['storyboardEpisodeDetail', projectPath, selectedEpisode],
    queryFn: () => api.getStoryboardEpisode(selectedEpisode!),
    enabled: isOpen && !!projectPath && selectedEpisode !== null,
  });

  // 获取选中场景的详情
  const { data: sceneDetailData, isLoading: sceneDetailLoading } = useQuery({
    queryKey: ['storyboardSceneDetail', projectPath, selectedEpisode, selectedScene],
    queryFn: () => api.getStoryboardScene(selectedEpisode!, selectedScene!),
    enabled: isOpen && !!projectPath && selectedEpisode !== null && selectedScene !== null,
  });

  // 更新帧 mutation
  const updateFrameMutation = useMutation({
    mutationFn: async ({ frameNumber, updates }: { frameNumber: number; updates: FrameUpdateRequest }) => {
      return api.updateStoryboardFrame(selectedEpisode!, selectedScene!, frameNumber, updates);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ 
        queryKey: ['storyboardSceneDetail', projectPath, selectedEpisode, selectedScene] 
      });
      setIsEditMode(false);
      setEditingFrame(null);
    },
  });

  // 删除帧 mutation
  const deleteFrameMutation = useMutation({
    mutationFn: async (frameNumber: number) => {
      return api.deleteStoryboardFrame(selectedEpisode!, selectedScene!, frameNumber);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ 
        queryKey: ['storyboardSceneDetail', projectPath, selectedEpisode, selectedScene] 
      });
      setSelectedFrame(null);
    },
  });

  // 复制帧 mutation
  const copyFrameMutation = useMutation({
    mutationFn: async (frameNumber: number) => {
      return api.copyStoryboardFrame(selectedEpisode!, selectedScene!, frameNumber);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ 
        queryKey: ['storyboardSceneDetail', projectPath, selectedEpisode, selectedScene] 
      });
    },
  });

  // 拆分帧 mutation
  const splitFrameMutation = useMutation({
    mutationFn: async (frameNumber: number) => {
      return api.splitStoryboardFrame(selectedEpisode!, selectedScene!, frameNumber);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ 
        queryKey: ['storyboardSceneDetail', projectPath, selectedEpisode, selectedScene] 
      });
    },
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
  const formatDuration = (seconds: number) => {
    if (seconds < 60) return `${seconds.toFixed(1)}秒`;
    const minutes = Math.floor(seconds / 60);
    const secs = Math.round(seconds % 60);
    return `${minutes}分${secs > 0 ? `${secs}秒` : ''}`;
  };

  // 进入编辑模式
  const handleEdit = (frame: FrameDetailInfo) => {
    setEditingFrame({ ...frame });
    setIsEditMode(true);
  };

  // 保存编辑
  const handleSaveEdit = () => {
    if (!editingFrame) return;
    updateFrameMutation.mutate({
      frameNumber: editingFrame.frame_number,
      updates: {
        shot_type: editingFrame.shot_type,
        camera_movement: editingFrame.camera_movement,
        camera_angle: editingFrame.camera_angle,
        visual_description: editingFrame.visual_description,
        action_description: editingFrame.action_description,
        dialogue: editingFrame.dialogue,
        dialogue_character: editingFrame.dialogue_character,
        duration: editingFrame.duration,
        lighting: editingFrame.lighting,
        mood: editingFrame.mood,
        frame_type: editingFrame.frame_type,
        notes: editingFrame.notes,
      },
    });
  };

  // 取消编辑
  const handleCancelEdit = () => {
    setIsEditMode(false);
    setEditingFrame(null);
  };

  // 删除帧
  const handleDelete = (frameNumber: number) => {
    if (confirm('确定要删除这一帧吗？')) {
      deleteFrameMutation.mutate(frameNumber);
    }
  };

  // 复制帧
  const handleCopy = (frameNumber: number) => {
    copyFrameMutation.mutate(frameNumber);
  };

  // 拆分帧
  const handleSplit = (frameNumber: number) => {
    splitFrameMutation.mutate(frameNumber);
  };

  if (!isOpen) return null;

  const hasData = summaryData?.success && summaryData.data;

  return (
    <div className="fixed inset-0 z-50 flex">
      {/* 背景遮罩 */}
      <div 
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
        onClick={onClose}
      />
      
      {/* 面板内容 */}
      <div className="relative ml-auto w-full max-w-5xl bg-[#1a1a1d] border-l border-white/[0.08] flex flex-col h-full shadow-2xl">
        {/* 头部 */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-white/[0.08]">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-cyan-500 to-blue-500 flex items-center justify-center">
              <Video size={20} className="text-white" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-white">分镜脚本</h2>
              {hasData && (
                <p className="text-xs text-zinc-500">
                  {summaryData.data!.total_episodes}集 · {summaryData.data!.total_scenes}场 · {summaryData.data!.total_frames}帧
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
                <Video size={32} className="text-zinc-600" />
              </div>
              <p className="text-zinc-500 mb-2">暂无分镜数据</p>
              <p className="text-xs text-zinc-600">请先运行分镜生成</p>
            </div>
          </div>
        )}

        {/* 有数据时显示 */}
        {hasData && (
          <>
            {/* 分镜概览 */}
            <div className="px-6 py-4 border-b border-white/[0.08] bg-[#222225]/50">
              <div className="grid grid-cols-5 gap-4">
                <StatCard 
                  icon={<Film size={16} />}
                  label="总集数"
                  value={`${summaryData.data!.total_episodes}集`}
                  color="cyan"
                />
                <StatCard 
                  icon={<Camera size={16} />}
                  label="总场景"
                  value={`${summaryData.data!.total_scenes}场`}
                  color="violet"
                />
                <StatCard 
                  icon={<Image size={16} />}
                  label="总帧数"
                  value={`${summaryData.data!.total_frames}帧`}
                  color="blue"
                />
                <StatCard 
                  icon={<Clock size={16} />}
                  label="总时长"
                  value={formatDuration(summaryData.data!.total_duration)}
                  color="amber"
                />
                <StatCard 
                  icon={<Play size={16} />}
                  label="预估时长"
                  value={`${summaryData.data!.total_duration_minutes.toFixed(1)}分钟`}
                  color="green"
                />
              </div>
            </div>

            {/* 内容区域 */}
            <div className="flex-1 overflow-hidden flex">
              {/* 集数列表 */}
              <div className="w-56 border-r border-white/[0.08] overflow-y-auto flex-shrink-0">
                <div className="p-3 border-b border-white/[0.08]">
                  <h3 className="text-[10px] text-zinc-500 uppercase tracking-wider">集数列表</h3>
                </div>
                {episodesLoading ? (
                  <div className="p-4 text-center text-zinc-500 text-sm">加载中...</div>
                ) : (
                  <div className="p-2">
                    {episodesData?.episodes.map((episode) => (
                      <EpisodeItem
                        key={episode.episode_number}
                        episode={episode}
                        isSelected={selectedEpisode === episode.episode_number}
                        onClick={() => {
                          setSelectedEpisode(episode.episode_number);
                          setSelectedScene(null);
                          setSelectedFrame(null);
                        }}
                        formatDuration={formatDuration}
                      />
                    ))}
                  </div>
                )}
              </div>

              {/* 场景列表 */}
              <div className="w-64 border-r border-white/[0.08] overflow-y-auto flex-shrink-0">
                <div className="p-3 border-b border-white/[0.08]">
                  <h3 className="text-[10px] text-zinc-500 uppercase tracking-wider">
                    {selectedEpisode !== null ? `第${selectedEpisode}集 · 场景` : '场景列表'}
                  </h3>
                </div>
                {selectedEpisode === null ? (
                  <div className="p-4 text-center text-zinc-500 text-sm">选择一集查看场景</div>
                ) : episodeDetailLoading ? (
                  <div className="p-4 text-center text-zinc-500 text-sm">加载中...</div>
                ) : (
                  <div className="p-2">
                    {episodeDetailData?.episode?.scenes.map((scene) => (
                      <SceneItem
                        key={scene.scene_number}
                        scene={scene}
                        isSelected={selectedScene === scene.scene_number}
                        onClick={() => {
                          setSelectedScene(scene.scene_number);
                          setSelectedFrame(null);
                        }}
                        formatDuration={formatDuration}
                      />
                    ))}
                  </div>
                )}
              </div>

              {/* 帧详情区域 */}
              <div className="flex-1 overflow-y-auto">
                {selectedScene === null ? (
                  <div className="h-full flex items-center justify-center">
                    <p className="text-zinc-500 text-sm">选择一个场景查看帧</p>
                  </div>
                ) : sceneDetailLoading ? (
                  <div className="p-4 text-center text-zinc-500 text-sm">加载中...</div>
                ) : sceneDetailData?.scene ? (
                  <FramesList
                    scene={sceneDetailData.scene}
                    selectedFrame={selectedFrame}
                    onSelectFrame={setSelectedFrame}
                    onEdit={handleEdit}
                    onDelete={handleDelete}
                    onCopy={handleCopy}
                    onSplit={handleSplit}
                    formatDuration={formatDuration}
                    isEditMode={isEditMode}
                    editingFrame={editingFrame}
                    setEditingFrame={setEditingFrame}
                    onSaveEdit={handleSaveEdit}
                    onCancelEdit={handleCancelEdit}
                    isSaving={updateFrameMutation.isPending}
                  />
                ) : null}
              </div>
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
  color: 'cyan' | 'violet' | 'blue' | 'amber' | 'green';
}) {
  const colorClasses = {
    cyan: 'text-cyan-400 bg-cyan-500/10',
    violet: 'text-violet-400 bg-violet-500/10',
    blue: 'text-blue-400 bg-blue-500/10',
    amber: 'text-amber-400 bg-amber-500/10',
    green: 'text-green-400 bg-green-500/10',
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

// 集数项
function EpisodeItem({ 
  episode, 
  isSelected, 
  onClick,
  formatDuration,
}: { 
  episode: EpisodeInfo; 
  isSelected: boolean;
  onClick: () => void;
  formatDuration: (seconds: number) => string;
}) {
  return (
    <button
      onClick={onClick}
      className={`
        w-full text-left p-3 rounded-lg transition-all mb-1
        ${isSelected 
          ? 'bg-cyan-500/20 border border-cyan-500/30' 
          : 'hover:bg-white/[0.05] border border-transparent'
        }
      `}
    >
      <div className="flex items-center justify-between">
        <span className={`text-xs font-mono ${isSelected ? 'text-cyan-400' : 'text-zinc-500'}`}>
          第{episode.episode_number}集
        </span>
        <ChevronRight size={14} className={isSelected ? 'text-cyan-400' : 'text-zinc-600'} />
      </div>
      <div className="text-sm text-white mt-1 line-clamp-1">{episode.title}</div>
      <div className="flex items-center gap-2 mt-2 text-[10px] text-zinc-500">
        <span>{episode.scene_count}场</span>
        <span>·</span>
        <span>{episode.total_frames}帧</span>
        <span>·</span>
        <span>{formatDuration(episode.total_duration)}</span>
      </div>
    </button>
  );
}

// 场景项
function SceneItem({ 
  scene, 
  isSelected, 
  onClick,
  formatDuration,
}: { 
  scene: SceneInfo; 
  isSelected: boolean;
  onClick: () => void;
  formatDuration: (seconds: number) => string;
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
          场景 {scene.scene_number}
        </span>
        <ChevronRight size={14} className={isSelected ? 'text-violet-400' : 'text-zinc-600'} />
      </div>
      <div className="text-sm text-white mt-1 line-clamp-2">{scene.scene_heading}</div>
      <div className="flex items-center gap-2 mt-2 text-[10px] text-zinc-500">
        <span>{scene.total_frames}帧</span>
        <span>·</span>
        <span>{formatDuration(scene.total_duration)}</span>
      </div>
      {scene.characters.length > 0 && (
        <div className="flex flex-wrap gap-1 mt-2">
          {scene.characters.slice(0, 3).map((char) => (
            <span 
              key={char}
              className="text-[9px] px-1.5 py-0.5 bg-blue-500/10 text-blue-400 rounded"
            >
              {char}
            </span>
          ))}
          {scene.characters.length > 3 && (
            <span className="text-[9px] px-1.5 py-0.5 bg-zinc-500/10 text-zinc-400 rounded">
              +{scene.characters.length - 3}
            </span>
          )}
        </div>
      )}
    </button>
  );
}

// 帧列表
function FramesList({
  scene,
  selectedFrame,
  onSelectFrame,
  onEdit,
  onDelete,
  onCopy,
  onSplit,
  formatDuration,
  isEditMode,
  editingFrame,
  setEditingFrame,
  onSaveEdit,
  onCancelEdit,
  isSaving,
}: {
  scene: {
    scene_id: string;
    scene_heading: string;
    scene_description: string;
    frames: FrameDetailInfo[];
    total_frames: number;
    total_duration: number;
    characters: string[];
    key_emotions: string[];
    transition_in: string;
    transition_out: string;
  };
  selectedFrame: number | null;
  onSelectFrame: (frameNumber: number | null) => void;
  onEdit: (frame: FrameDetailInfo) => void;
  onDelete: (frameNumber: number) => void;
  onCopy: (frameNumber: number) => void;
  onSplit: (frameNumber: number) => void;
  formatDuration: (seconds: number) => string;
  isEditMode: boolean;
  editingFrame: FrameDetailInfo | null;
  setEditingFrame: (frame: FrameDetailInfo | null) => void;
  onSaveEdit: () => void;
  onCancelEdit: () => void;
  isSaving: boolean;
}) {
  return (
    <div className="p-4">
      {/* 场景头部 */}
      <div className="mb-4 pb-4 border-b border-white/[0.08]">
        <h3 className="text-lg font-semibold text-white">{scene.scene_heading}</h3>
        {scene.scene_description && (
          <p className="text-sm text-zinc-400 mt-2">{scene.scene_description}</p>
        )}
        <div className="flex items-center gap-4 mt-3 text-xs text-zinc-500">
          <span className="flex items-center gap-1">
            <Image size={12} />
            {scene.total_frames}帧
          </span>
          <span className="flex items-center gap-1">
            <Clock size={12} />
            {formatDuration(scene.total_duration)}
          </span>
          <span className="flex items-center gap-1">
            <Users size={12} />
            {scene.characters.length}角色
          </span>
        </div>
        {scene.key_emotions.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-3">
            {scene.key_emotions.map((emotion) => (
              <span 
                key={emotion}
                className="text-[10px] px-2 py-0.5 bg-amber-500/10 text-amber-400 rounded-full"
              >
                {emotion}
              </span>
            ))}
          </div>
        )}
        <div className="flex items-center gap-4 mt-2 text-[10px] text-zinc-600">
          <span>入: {scene.transition_in}</span>
          <span>出: {scene.transition_out}</span>
        </div>
      </div>

      {/* 帧列表 */}
      <div className="space-y-3">
        {scene.frames.map((frame) => (
          <FrameCard
            key={frame.frame_id}
            frame={frame}
            isSelected={selectedFrame === frame.frame_number}
            onClick={() => onSelectFrame(frame.frame_number)}
            onEdit={() => onEdit(frame)}
            onDelete={() => onDelete(frame.frame_number)}
            onCopy={() => onCopy(frame.frame_number)}
            onSplit={() => onSplit(frame.frame_number)}
            formatDuration={formatDuration}
            isEditMode={isEditMode && editingFrame?.frame_number === frame.frame_number}
            editingFrame={editingFrame?.frame_number === frame.frame_number ? editingFrame : null}
            setEditingFrame={setEditingFrame}
            onSaveEdit={onSaveEdit}
            onCancelEdit={onCancelEdit}
            isSaving={isSaving}
          />
        ))}
      </div>
    </div>
  );
}

// 帧卡片
function FrameCard({
  frame,
  isSelected,
  onClick,
  onEdit,
  onDelete,
  onCopy,
  onSplit,
  formatDuration,
  isEditMode,
  editingFrame,
  setEditingFrame,
  onSaveEdit,
  onCancelEdit,
  isSaving,
}: {
  frame: FrameDetailInfo;
  isSelected: boolean;
  onClick: () => void;
  onEdit: () => void;
  onDelete: () => void;
  onCopy: () => void;
  onSplit: () => void;
  formatDuration: (seconds: number) => string;
  isEditMode: boolean;
  editingFrame: FrameDetailInfo | null;
  setEditingFrame: (frame: FrameDetailInfo | null) => void;
  onSaveEdit: () => void;
  onCancelEdit: () => void;
  isSaving: boolean;
}) {
  const shotTypeLabel = shotTypeOptions.find(s => s.value === frame.shot_type)?.label || frame.shot_type;
  const frameTypeLabel = frameTypeOptions.find(f => f.value === frame.frame_type)?.label || frame.frame_type;

  // 编辑模式
  if (isEditMode && editingFrame) {
    return (
      <div className="bg-[#222225] rounded-xl border-2 border-cyan-500/50 p-4">
        <div className="flex items-center justify-between mb-4">
          <span className="text-sm font-mono text-cyan-400">编辑帧 #{frame.frame_number}</span>
          <div className="flex items-center gap-2">
            <button
              onClick={onCancelEdit}
              className="px-3 py-1.5 text-xs text-zinc-400 hover:text-white rounded-lg hover:bg-white/[0.05]"
              disabled={isSaving}
            >
              取消
            </button>
            <button
              onClick={onSaveEdit}
              disabled={isSaving}
              className="px-3 py-1.5 text-xs bg-cyan-500 text-white rounded-lg hover:bg-cyan-600 disabled:opacity-50 flex items-center gap-1"
            >
              {isSaving ? (
                <>
                  <RotateCcw size={12} className="animate-spin" />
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

        <div className="grid grid-cols-3 gap-4 mb-4">
          <div>
            <label className="block text-[10px] text-zinc-500 mb-1">景别</label>
            <select
              value={editingFrame.shot_type}
              onChange={(e) => setEditingFrame({ ...editingFrame, shot_type: e.target.value })}
              className="w-full px-2 py-1.5 bg-[#1a1a1d] border border-white/[0.1] rounded text-xs text-white"
            >
              {shotTypeOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>{opt.label}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[10px] text-zinc-500 mb-1">镜头运动</label>
            <select
              value={editingFrame.camera_movement}
              onChange={(e) => setEditingFrame({ ...editingFrame, camera_movement: e.target.value })}
              className="w-full px-2 py-1.5 bg-[#1a1a1d] border border-white/[0.1] rounded text-xs text-white"
            >
              {cameraMovementOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>{opt.label}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[10px] text-zinc-500 mb-1">机位角度</label>
            <select
              value={editingFrame.camera_angle}
              onChange={(e) => setEditingFrame({ ...editingFrame, camera_angle: e.target.value })}
              className="w-full px-2 py-1.5 bg-[#1a1a1d] border border-white/[0.1] rounded text-xs text-white"
            >
              {cameraAngleOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>{opt.label}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-4 mb-4">
          <div>
            <label className="block text-[10px] text-zinc-500 mb-1">帧类型</label>
            <select
              value={editingFrame.frame_type}
              onChange={(e) => setEditingFrame({ ...editingFrame, frame_type: e.target.value })}
              className="w-full px-2 py-1.5 bg-[#1a1a1d] border border-white/[0.1] rounded text-xs text-white"
            >
              {frameTypeOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>{opt.label}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[10px] text-zinc-500 mb-1">时长 (秒)</label>
            <input
              type="number"
              step="0.1"
              min="0.1"
              value={editingFrame.duration}
              onChange={(e) => setEditingFrame({ ...editingFrame, duration: parseFloat(e.target.value) || 2 })}
              className="w-full px-2 py-1.5 bg-[#1a1a1d] border border-white/[0.1] rounded text-xs text-white"
            />
          </div>
        </div>

        <div className="mb-4">
          <label className="block text-[10px] text-zinc-500 mb-1">画面描述</label>
          <textarea
            value={editingFrame.visual_description}
            onChange={(e) => setEditingFrame({ ...editingFrame, visual_description: e.target.value })}
            rows={3}
            className="w-full px-2 py-1.5 bg-[#1a1a1d] border border-white/[0.1] rounded text-xs text-white resize-none"
          />
        </div>

        <div className="mb-4">
          <label className="block text-[10px] text-zinc-500 mb-1">动作描述</label>
          <textarea
            value={editingFrame.action_description}
            onChange={(e) => setEditingFrame({ ...editingFrame, action_description: e.target.value })}
            rows={2}
            className="w-full px-2 py-1.5 bg-[#1a1a1d] border border-white/[0.1] rounded text-xs text-white resize-none"
          />
        </div>

        <div className="grid grid-cols-2 gap-4 mb-4">
          <div>
            <label className="block text-[10px] text-zinc-500 mb-1">说话角色</label>
            <input
              type="text"
              value={editingFrame.dialogue_character || ''}
              onChange={(e) => setEditingFrame({ ...editingFrame, dialogue_character: e.target.value || undefined })}
              className="w-full px-2 py-1.5 bg-[#1a1a1d] border border-white/[0.1] rounded text-xs text-white"
              placeholder="角色名"
            />
          </div>
          <div>
            <label className="block text-[10px] text-zinc-500 mb-1">对白</label>
            <input
              type="text"
              value={editingFrame.dialogue || ''}
              onChange={(e) => setEditingFrame({ ...editingFrame, dialogue: e.target.value || undefined })}
              className="w-full px-2 py-1.5 bg-[#1a1a1d] border border-white/[0.1] rounded text-xs text-white"
              placeholder="对白内容"
            />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-[10px] text-zinc-500 mb-1">光影</label>
            <input
              type="text"
              value={editingFrame.lighting}
              onChange={(e) => setEditingFrame({ ...editingFrame, lighting: e.target.value })}
              className="w-full px-2 py-1.5 bg-[#1a1a1d] border border-white/[0.1] rounded text-xs text-white"
            />
          </div>
          <div>
            <label className="block text-[10px] text-zinc-500 mb-1">情绪</label>
            <input
              type="text"
              value={editingFrame.mood}
              onChange={(e) => setEditingFrame({ ...editingFrame, mood: e.target.value })}
              className="w-full px-2 py-1.5 bg-[#1a1a1d] border border-white/[0.1] rounded text-xs text-white"
            />
          </div>
        </div>
      </div>
    );
  }

  // 普通模式
  return (
    <div
      className={`
        bg-[#222225] rounded-xl border overflow-hidden transition-all cursor-pointer
        ${isSelected 
          ? 'border-cyan-500/50 bg-cyan-500/5' 
          : 'border-white/[0.05] hover:border-white/[0.1]'
        }
      `}
      onClick={onClick}
    >
      {/* 帧头部 */}
      <div className="px-4 py-3 border-b border-white/[0.05] flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="text-xs font-mono text-cyan-400 bg-cyan-500/10 px-2 py-0.5 rounded">
            #{frame.frame_number}
          </span>
          <span className="text-[10px] text-zinc-500">{frame.frame_id}</span>
          <span className={`text-[10px] px-1.5 py-0.5 rounded ${
            frame.frame_type === '对话' ? 'bg-violet-500/20 text-violet-400' :
            frame.frame_type === '动作' ? 'bg-orange-500/20 text-orange-400' :
            frame.frame_type === '场景' ? 'bg-green-500/20 text-green-400' :
            'bg-zinc-500/20 text-zinc-400'
          }`}>
            {frameTypeLabel}
          </span>
        </div>
        <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
          <button
            onClick={onEdit}
            className="p-1.5 text-zinc-500 hover:text-cyan-400 rounded hover:bg-cyan-500/10 transition-colors"
            title="编辑"
          >
            <Edit3 size={14} />
          </button>
          <button
            onClick={onCopy}
            className="p-1.5 text-zinc-500 hover:text-blue-400 rounded hover:bg-blue-500/10 transition-colors"
            title="复制"
          >
            <Copy size={14} />
          </button>
          <button
            onClick={onSplit}
            className="p-1.5 text-zinc-500 hover:text-amber-400 rounded hover:bg-amber-500/10 transition-colors"
            title="拆分"
          >
            <Split size={14} />
          </button>
          <button
            onClick={onDelete}
            className="p-1.5 text-zinc-500 hover:text-red-400 rounded hover:bg-red-500/10 transition-colors"
            title="删除"
          >
            <Trash2 size={14} />
          </button>
        </div>
      </div>

      {/* 帧内容 */}
      <div className="p-4">
        {/* 镜头信息 */}
        <div className="flex items-center gap-3 mb-3">
          <div className="flex items-center gap-1.5 text-xs text-zinc-400">
            <Maximize size={12} />
            <span>{shotTypeLabel}</span>
          </div>
          <div className="flex items-center gap-1.5 text-xs text-zinc-400">
            <Move size={12} />
            <span>{frame.camera_movement}</span>
          </div>
          <div className="flex items-center gap-1.5 text-xs text-zinc-400">
            <Eye size={12} />
            <span>{frame.camera_angle}</span>
          </div>
          <div className="flex items-center gap-1.5 text-xs text-amber-400">
            <Clock size={12} />
            <span>{formatDuration(frame.duration)}</span>
          </div>
        </div>

        {/* 画面描述 */}
        <p className="text-sm text-white mb-3">{frame.visual_description}</p>

        {/* 动作描述 */}
        {frame.action_description && (
          <p className="text-xs text-zinc-400 mb-3 italic">动作: {frame.action_description}</p>
        )}

        {/* 对白 */}
        {frame.dialogue && (
          <div className="bg-[#1a1a1d] rounded-lg p-3 mb-3">
            <div className="flex items-center gap-2 mb-1">
              <MessageSquare size={12} className="text-violet-400" />
              <span className="text-xs font-medium text-violet-400">{frame.dialogue_character}</span>
            </div>
            <p className="text-sm text-zinc-300">"{frame.dialogue}"</p>
          </div>
        )}

        {/* 出镜角色 */}
        {frame.characters_in_frame.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mb-3">
            {frame.characters_in_frame.map((char) => (
              <span 
                key={char}
                className="text-[10px] px-2 py-0.5 bg-blue-500/10 text-blue-400 rounded"
              >
                {char}
              </span>
            ))}
          </div>
        )}

        {/* 音效和配乐 */}
        {(frame.sound_effects.length > 0 || frame.music_note) && (
          <div className="flex items-center gap-3 text-[10px] text-zinc-500">
            {frame.sound_effects.length > 0 && (
              <span>🔊 {frame.sound_effects.join(', ')}</span>
            )}
            {frame.music_note && (
              <span>🎵 {frame.music_note}</span>
            )}
          </div>
        )}

        {/* 光影和情绪 */}
        {(frame.lighting || frame.mood) && (
          <div className="flex items-center gap-3 mt-2 text-[10px] text-zinc-500">
            {frame.lighting && <span>💡 {frame.lighting}</span>}
            {frame.mood && <span>🎭 {frame.mood}</span>}
          </div>
        )}

        {/* 备注 */}
        {frame.notes && (
          <div className="mt-2 text-[10px] text-zinc-600 italic">
            📝 {frame.notes}
          </div>
        )}
      </div>
    </div>
  );
}

