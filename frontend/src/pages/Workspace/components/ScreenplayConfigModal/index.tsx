/**
 * 剧本生成配置弹窗
 * 
 * 在开始剧情改编前让用户配置参数
 */
import { useState } from 'react';
import { 
  X, Play, Settings, Film, Users, Sparkles, 
  Clock, Target, Clapperboard, Info
} from 'lucide-react';
import type { ScreenplayGenerateRequest } from '@/types/screenplay';
import {
  ADAPTATION_STYLE_OPTIONS,
  TONE_OPTIONS,
  PACING_OPTIONS,
  FOCUS_AREA_OPTIONS,
  AGE_RATING_OPTIONS,
  SEASON_STRUCTURE_OPTIONS,
} from '@/types/screenplay';

interface ScreenplayConfigModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: (config: ScreenplayGenerateRequest) => void;
  isLoading?: boolean;
}

export default function ScreenplayConfigModal({
  isOpen,
  onClose,
  onConfirm,
  isLoading = false,
}: ScreenplayConfigModalProps) {
  // 默认配置
  const [config, setConfig] = useState<ScreenplayGenerateRequest>({
    target_episodes: 12,
    episode_duration: 24,
    season_structure: 'single',
    adaptation_style: 'condensed',
    tone: 'faithful_to_source',
    pacing_preference: 'moderate',
    focus_areas: ['plot'],
    de_emphasis_areas: [],
    main_characters: [],
    focus_characters: [],
    reduce_characters: [],
    must_include_scenes: [],
    must_exclude_content: [],
    age_rating: 'teen',
    custom_notes: '',
    parallel_processing: true,
    include_camera_notes: true,
    include_music_notes: true,
    output_format: ['json'],
  });

  // 当前激活的选项卡
  const [activeTab, setActiveTab] = useState<'basic' | 'style' | 'character' | 'advanced'>('basic');

  if (!isOpen) return null;

  const handleSubmit = () => {
    onConfirm(config);
  };

  // 切换多选值
  const toggleArrayValue = <T extends string>(
    key: keyof ScreenplayGenerateRequest,
    value: T
  ) => {
    const currentArray = (config[key] as T[]) || [];
    const newArray = currentArray.includes(value)
      ? currentArray.filter(v => v !== value)
      : [...currentArray, value];
    setConfig(prev => ({ ...prev, [key]: newArray }));
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* 背景遮罩 */}
      <div 
        className="absolute inset-0 bg-black/70 backdrop-blur-sm"
        onClick={onClose}
      />
      
      {/* 弹窗内容 */}
      <div className="relative bg-[#1e1e21] rounded-2xl border border-white/[0.08] shadow-2xl w-full max-w-2xl max-h-[85vh] flex flex-col overflow-hidden">
        {/* 头部 */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-white/[0.08]">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-rose-500 to-orange-500 flex items-center justify-center">
              <Clapperboard size={20} className="text-white" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-white">剧情改编配置</h2>
              <p className="text-xs text-zinc-500">设置改编参数后开始生成剧本</p>
            </div>
          </div>
          <button
            onClick={onClose}
            disabled={isLoading}
            className="p-2 text-zinc-500 hover:text-white rounded-lg hover:bg-white/[0.05] transition-colors disabled:opacity-50"
          >
            <X size={20} />
          </button>
        </div>

        {/* 标签页 */}
        <div className="px-6 py-2 border-b border-white/[0.08] flex gap-1 bg-[#1a1a1d]">
          <TabButton 
            active={activeTab === 'basic'} 
            onClick={() => setActiveTab('basic')}
            icon={<Film size={14} />}
            label="基础设置"
          />
          <TabButton 
            active={activeTab === 'style'} 
            onClick={() => setActiveTab('style')}
            icon={<Sparkles size={14} />}
            label="改编风格"
          />
          <TabButton 
            active={activeTab === 'character'} 
            onClick={() => setActiveTab('character')}
            icon={<Users size={14} />}
            label="角色配置"
          />
          <TabButton 
            active={activeTab === 'advanced'} 
            onClick={() => setActiveTab('advanced')}
            icon={<Settings size={14} />}
            label="高级选项"
          />
        </div>

        {/* 内容区域 */}
        <div className="flex-1 overflow-y-auto p-6">
          {/* 基础设置 */}
          {activeTab === 'basic' && (
            <div className="space-y-6">
              {/* 集数与时长 */}
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs text-zinc-500 mb-2">目标集数</label>
                  <div className="flex items-center gap-2">
                    <input
                      type="number"
                      min={1}
                      max={100}
                      value={config.target_episodes}
                      onChange={e => setConfig(prev => ({ 
                        ...prev, 
                        target_episodes: parseInt(e.target.value) || 12 
                      }))}
                      className="flex-1 px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-lg 
                               text-white text-sm focus:outline-none focus:border-violet-500/50"
                    />
                    <span className="text-xs text-zinc-500">集</span>
                  </div>
                </div>
                <div>
                  <label className="block text-xs text-zinc-500 mb-2">单集时长</label>
                  <div className="flex items-center gap-2">
                    <input
                      type="number"
                      min={1}
                      max={120}
                      value={config.episode_duration}
                      onChange={e => setConfig(prev => ({ 
                        ...prev, 
                        episode_duration: parseInt(e.target.value) || 24 
                      }))}
                      className="flex-1 px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-lg 
                               text-white text-sm focus:outline-none focus:border-violet-500/50"
                    />
                    <span className="text-xs text-zinc-500">分钟</span>
                  </div>
                </div>
              </div>

              {/* 季度结构 */}
              <div>
                <label className="block text-xs text-zinc-500 mb-2">季度结构</label>
                <div className="grid grid-cols-3 gap-2">
                  {SEASON_STRUCTURE_OPTIONS.map(option => (
                    <OptionCard
                      key={option.value}
                      selected={config.season_structure === option.value}
                      onClick={() => setConfig(prev => ({ ...prev, season_structure: option.value }))}
                      label={option.label}
                      description={option.description}
                    />
                  ))}
                </div>
              </div>

              {/* 预估时长提示 */}
              <div className="flex items-center gap-2 px-3 py-2 bg-violet-500/10 border border-violet-500/20 rounded-lg">
                <Clock size={14} className="text-violet-400" />
                <span className="text-xs text-violet-300">
                  预估总时长: {(config.target_episodes || 12) * (config.episode_duration || 24)} 分钟 
                  ({((config.target_episodes || 12) * (config.episode_duration || 24) / 60).toFixed(1)} 小时)
                </span>
              </div>
            </div>
          )}

          {/* 改编风格 */}
          {activeTab === 'style' && (
            <div className="space-y-6">
              {/* 改编风格 */}
              <div>
                <label className="block text-xs text-zinc-500 mb-2">改编风格</label>
                <div className="grid grid-cols-2 gap-2">
                  {ADAPTATION_STYLE_OPTIONS.map(option => (
                    <OptionCard
                      key={option.value}
                      selected={config.adaptation_style === option.value}
                      onClick={() => setConfig(prev => ({ ...prev, adaptation_style: option.value }))}
                      label={option.label}
                      description={option.description}
                    />
                  ))}
                </div>
              </div>

              {/* 基调 */}
              <div>
                <label className="block text-xs text-zinc-500 mb-2">整体基调</label>
                <div className="grid grid-cols-2 gap-2">
                  {TONE_OPTIONS.map(option => (
                    <OptionCard
                      key={option.value}
                      selected={config.tone === option.value}
                      onClick={() => setConfig(prev => ({ ...prev, tone: option.value }))}
                      label={option.label}
                      description={option.description}
                    />
                  ))}
                </div>
              </div>

              {/* 节奏 */}
              <div>
                <label className="block text-xs text-zinc-500 mb-2">节奏偏好</label>
                <div className="grid grid-cols-3 gap-2">
                  {PACING_OPTIONS.map(option => (
                    <OptionCard
                      key={option.value}
                      selected={config.pacing_preference === option.value}
                      onClick={() => setConfig(prev => ({ ...prev, pacing_preference: option.value }))}
                      label={option.label}
                      description={option.description}
                    />
                  ))}
                </div>
              </div>

              {/* 重点强调 */}
              <div>
                <label className="block text-xs text-zinc-500 mb-2">重点强调（可多选）</label>
                <div className="flex flex-wrap gap-2">
                  {FOCUS_AREA_OPTIONS.map(option => (
                    <button
                      key={option.value}
                      onClick={() => toggleArrayValue('focus_areas', option.value)}
                      className={`
                        px-3 py-1.5 rounded-lg text-xs font-medium transition-all
                        ${config.focus_areas?.includes(option.value)
                          ? 'bg-violet-500/20 text-violet-400 border border-violet-500/30'
                          : 'bg-[#2a2a2e] text-zinc-400 border border-white/[0.08] hover:border-white/[0.15]'
                        }
                      `}
                    >
                      {option.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* 角色配置 */}
          {activeTab === 'character' && (
            <div className="space-y-6">
              <div className="flex items-start gap-2 px-3 py-2 bg-blue-500/10 border border-blue-500/20 rounded-lg">
                <Info size={14} className="text-blue-400 mt-0.5 flex-shrink-0" />
                <span className="text-xs text-blue-300">
                  角色配置为可选项，留空将自动根据分析结果进行处理
                </span>
              </div>

              {/* 指定主角 */}
              <div>
                <label className="block text-xs text-zinc-500 mb-2">指定主角（用逗号分隔）</label>
                <input
                  type="text"
                  placeholder="例如: 张三, 李四"
                  value={config.main_characters?.join(', ') || ''}
                  onChange={e => setConfig(prev => ({
                    ...prev,
                    main_characters: e.target.value.split(',').map(s => s.trim()).filter(Boolean)
                  }))}
                  className="w-full px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-lg 
                           text-white text-sm placeholder:text-zinc-600
                           focus:outline-none focus:border-violet-500/50"
                />
              </div>

              {/* 重点刻画 */}
              <div>
                <label className="block text-xs text-zinc-500 mb-2">重点刻画角色（用逗号分隔）</label>
                <input
                  type="text"
                  placeholder="需要增加戏份的角色"
                  value={config.focus_characters?.join(', ') || ''}
                  onChange={e => setConfig(prev => ({
                    ...prev,
                    focus_characters: e.target.value.split(',').map(s => s.trim()).filter(Boolean)
                  }))}
                  className="w-full px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-lg 
                           text-white text-sm placeholder:text-zinc-600
                           focus:outline-none focus:border-violet-500/50"
                />
              </div>

              {/* 减少戏份 */}
              <div>
                <label className="block text-xs text-zinc-500 mb-2">减少戏份角色（用逗号分隔）</label>
                <input
                  type="text"
                  placeholder="需要减少戏份的角色"
                  value={config.reduce_characters?.join(', ') || ''}
                  onChange={e => setConfig(prev => ({
                    ...prev,
                    reduce_characters: e.target.value.split(',').map(s => s.trim()).filter(Boolean)
                  }))}
                  className="w-full px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-lg 
                           text-white text-sm placeholder:text-zinc-600
                           focus:outline-none focus:border-violet-500/50"
                />
              </div>
            </div>
          )}

          {/* 高级选项 */}
          {activeTab === 'advanced' && (
            <div className="space-y-6">
              {/* 年龄分级 */}
              <div>
                <label className="block text-xs text-zinc-500 mb-2">年龄分级</label>
                <div className="grid grid-cols-3 gap-2">
                  {AGE_RATING_OPTIONS.map(option => (
                    <OptionCard
                      key={option.value}
                      selected={config.age_rating === option.value}
                      onClick={() => setConfig(prev => ({ ...prev, age_rating: option.value }))}
                      label={option.label}
                      description={option.description}
                    />
                  ))}
                </div>
              </div>

              {/* 必须保留场景 */}
              <div>
                <label className="block text-xs text-zinc-500 mb-2">必须保留的场景（用逗号分隔关键词）</label>
                <input
                  type="text"
                  placeholder="例如: 决战, 告白, 回忆杀"
                  value={config.must_include_scenes?.join(', ') || ''}
                  onChange={e => setConfig(prev => ({
                    ...prev,
                    must_include_scenes: e.target.value.split(',').map(s => s.trim()).filter(Boolean)
                  }))}
                  className="w-full px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-lg 
                           text-white text-sm placeholder:text-zinc-600
                           focus:outline-none focus:border-violet-500/50"
                />
              </div>

              {/* 必须删除内容 */}
              <div>
                <label className="block text-xs text-zinc-500 mb-2">必须回避的内容（用逗号分隔关键词）</label>
                <input
                  type="text"
                  placeholder="例如: 暴力描写, 敏感话题"
                  value={config.must_exclude_content?.join(', ') || ''}
                  onChange={e => setConfig(prev => ({
                    ...prev,
                    must_exclude_content: e.target.value.split(',').map(s => s.trim()).filter(Boolean)
                  }))}
                  className="w-full px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-lg 
                           text-white text-sm placeholder:text-zinc-600
                           focus:outline-none focus:border-violet-500/50"
                />
              </div>

              {/* 自定义备注 */}
              <div>
                <label className="block text-xs text-zinc-500 mb-2">自定义备注/特殊要求</label>
                <textarea
                  placeholder="其他需要注意的改编要求..."
                  value={config.custom_notes || ''}
                  onChange={e => setConfig(prev => ({ ...prev, custom_notes: e.target.value }))}
                  rows={3}
                  className="w-full px-3 py-2 bg-[#2a2a2e] border border-white/[0.08] rounded-lg 
                           text-white text-sm placeholder:text-zinc-600 resize-none
                           focus:outline-none focus:border-violet-500/50"
                />
              </div>

              {/* 技术选项 */}
              <div className="space-y-3">
                <label className="block text-xs text-zinc-500">技术选项</label>
                <div className="space-y-2">
                  <CheckboxOption
                    checked={config.parallel_processing ?? true}
                    onChange={v => setConfig(prev => ({ ...prev, parallel_processing: v }))}
                    label="并行处理"
                    description="加快生成速度"
                  />
                  <CheckboxOption
                    checked={config.include_camera_notes ?? true}
                    onChange={v => setConfig(prev => ({ ...prev, include_camera_notes: v }))}
                    label="包含镜头建议"
                    description="为场景添加镜头语言提示"
                  />
                  <CheckboxOption
                    checked={config.include_music_notes ?? true}
                    onChange={v => setConfig(prev => ({ ...prev, include_music_notes: v }))}
                    label="包含配乐建议"
                    description="为场景添加配乐风格提示"
                  />
                </div>
              </div>
            </div>
          )}
        </div>

        {/* 底部按钮 */}
        <div className="px-6 py-4 border-t border-white/[0.08] flex items-center justify-between bg-[#1a1a1d]">
          <div className="text-xs text-zinc-500">
            <Target size={12} className="inline mr-1" />
            {config.target_episodes}集 × {config.episode_duration}分钟
          </div>
          <div className="flex items-center gap-3">
            <button
              onClick={onClose}
              disabled={isLoading}
              className="px-4 py-2 text-sm text-zinc-400 hover:text-white transition-colors disabled:opacity-50"
            >
              取消
            </button>
            <button
              onClick={handleSubmit}
              disabled={isLoading}
              className="px-6 py-2 bg-gradient-to-r from-rose-500 to-orange-500 text-white text-sm 
                       font-medium rounded-lg hover:from-rose-600 hover:to-orange-600 
                       transition-all disabled:opacity-50 disabled:cursor-not-allowed
                       flex items-center gap-2 shadow-lg shadow-rose-500/20"
            >
              {isLoading ? (
                <>
                  <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                  启动中...
                </>
              ) : (
                <>
                  <Play size={16} />
                  开始改编
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

// 标签按钮组件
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

// 选项卡片组件
function OptionCard({
  selected,
  onClick,
  label,
  description,
}: {
  selected: boolean;
  onClick: () => void;
  label: string;
  description: string;
}) {
  return (
    <button
      onClick={onClick}
      className={`
        p-3 rounded-lg text-left transition-all border
        ${selected
          ? 'bg-violet-500/15 border-violet-500/30 ring-1 ring-violet-500/20'
          : 'bg-[#2a2a2e] border-white/[0.08] hover:border-white/[0.15]'
        }
      `}
    >
      <div className={`text-sm font-medium ${selected ? 'text-violet-400' : 'text-white'}`}>
        {label}
      </div>
      <div className="text-[10px] text-zinc-500 mt-0.5">{description}</div>
    </button>
  );
}

// 复选框选项组件
function CheckboxOption({
  checked,
  onChange,
  label,
  description,
}: {
  checked: boolean;
  onChange: (value: boolean) => void;
  label: string;
  description: string;
}) {
  return (
    <label className="flex items-start gap-3 cursor-pointer group">
      <input
        type="checkbox"
        checked={checked}
        onChange={e => onChange(e.target.checked)}
        className="mt-0.5 w-4 h-4 rounded border-white/[0.15] bg-[#2a2a2e] 
                   text-violet-500 focus:ring-violet-500/50 focus:ring-offset-0"
      />
      <div>
        <div className="text-sm text-white group-hover:text-violet-300 transition-colors">
          {label}
        </div>
        <div className="text-[10px] text-zinc-500">{description}</div>
      </div>
    </label>
  );
}

