/**
 * PropertyPanel - 属性面板组件
 * 
 * 功能：
 * - 显示选中片段的属性
 * - 编辑片段属性（速度、音量、字幕样式等）
 * - 无选中时显示项目概览
 */
import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ChevronLeft,
  ChevronRight,
  Settings,
  Film,
  Image as ImageIcon,
  Type,
  Music,
  Volume2,
  Clock,
  Scissors,
  Palette,
  Trash2,
  ExternalLink,
  Video,
} from 'lucide-react';
import type { PropertyPanelProps, Clip, TrackType } from '../types';
import { formatDuration } from '../index';

// 轨道类型图标和颜色
const TRACK_TYPE_INFO: Record<TrackType, { icon: React.ReactNode; color: string; label: string }> = {
  video: { icon: <Video size={14} />, color: 'text-purple-400', label: '视频' },
  image: { icon: <ImageIcon size={14} />, color: 'text-blue-400', label: '图片' },
  subtitle: { icon: <Type size={14} />, color: 'text-green-400', label: '字幕' },
  audio: { icon: <Music size={14} />, color: 'text-amber-400', label: '音效' },
  bgm: { icon: <Music size={14} />, color: 'text-pink-400', label: 'BGM' },
};

// 项目概览组件
const ProjectOverview = ({
  projectInfo,
}: {
  projectInfo: PropertyPanelProps['projectInfo'];
}) => {
  return (
    <div className="p-3 space-y-4">
      <div className="flex items-center gap-2 text-white/80">
        <Settings size={14} className="text-violet-400" />
        <span className="text-xs font-medium">项目概览</span>
      </div>
      
      <div className="space-y-3">
        <div className="flex justify-between text-xs">
          <span className="text-white/40">总时长</span>
          <span className="text-white/70 font-mono">{formatDuration(projectInfo.duration)}</span>
        </div>
        <div className="flex justify-between text-xs">
          <span className="text-white/40">分辨率</span>
          <span className="text-white/70">{projectInfo.resolution}</span>
        </div>
        <div className="flex justify-between text-xs">
          <span className="text-white/40">帧率</span>
          <span className="text-white/70">{projectInfo.frameRate} fps</span>
        </div>
      </div>
      
      <div className="pt-3 border-t border-white/[0.06]">
        <div className="text-xs text-white/40 mb-2">轨道统计</div>
        <div className="space-y-1.5">
          {(Object.keys(projectInfo.trackStats) as TrackType[]).map((type) => {
            const info = TRACK_TYPE_INFO[type];
            const count = projectInfo.trackStats[type];
            return (
              <div key={type} className="flex items-center justify-between text-xs">
                <div className="flex items-center gap-2">
                  <span className={info.color}>{info.icon}</span>
                  <span className="text-white/50">{info.label}</span>
                </div>
                <span className="text-white/70">{count} 个</span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};

// 视频/图片属性编辑器
const MediaPropertyEditor = ({
  clip,
  onUpdate,
  onDelete,
}: {
  clip: Clip;
  onUpdate: (updates: Partial<Clip>) => void;
  onDelete: () => void;
}) => {
  const isVideo = clip.assetType === 'shot_video';
  
  return (
    <div className="p-3 space-y-4">
      {/* 标题 */}
      <div className="flex items-center gap-2">
        {isVideo ? (
          <Video size={14} className="text-purple-400" />
        ) : (
          <ImageIcon size={14} className="text-blue-400" />
        )}
        <span className="text-xs font-medium text-white/80">
          {isVideo ? '视频片段' : '图片片段'}
        </span>
      </div>
      
      {/* 来源信息 */}
      <div className="space-y-2 text-xs">
        <div className="flex justify-between">
          <span className="text-white/40">来源</span>
          <span className="text-white/60">{clip.sceneName} - 镜头 {clip.shotNumber}</span>
        </div>
        <div className="flex justify-between">
          <span className="text-white/40">时长</span>
          <span className="text-white/70 font-mono">{formatDuration(clip.duration)}</span>
        </div>
      </div>
      
      {/* 速度调整（仅视频） */}
      {isVideo && (
        <div className="pt-3 border-t border-white/[0.06]">
          <div className="flex items-center gap-2 mb-2">
            <Clock size={12} className="text-white/40" />
            <span className="text-xs text-white/60">速度</span>
          </div>
          <div className="flex gap-1">
            {[0.5, 1, 1.5, 2].map((rate) => (
              <button
                key={rate}
                onClick={() => onUpdate({ speed: rate })}
                className={`flex-1 py-1.5 text-xs rounded transition-colors ${
                  clip.speed === rate
                    ? 'bg-violet-500/20 text-violet-300 border border-violet-500/30'
                    : 'bg-white/[0.03] text-white/50 border border-white/[0.06] hover:bg-white/[0.06]'
                }`}
              >
                {rate}x
              </button>
            ))}
          </div>
        </div>
      )}
      
      {/* 音量调整（仅视频） */}
      {isVideo && (
        <div className="pt-3 border-t border-white/[0.06]">
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-2">
              <Volume2 size={12} className="text-white/40" />
              <span className="text-xs text-white/60">音量</span>
            </div>
            <span className="text-xs text-white/50">{clip.volume ?? 100}%</span>
          </div>
          <input
            type="range"
            min="0"
            max="100"
            value={clip.volume ?? 100}
            onChange={(e) => onUpdate({ volume: parseInt(e.target.value) })}
            className="w-full h-1 bg-white/[0.1] rounded-full appearance-none cursor-pointer
                     [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-3 
                     [&::-webkit-slider-thumb]:h-3 [&::-webkit-slider-thumb]:rounded-full 
                     [&::-webkit-slider-thumb]:bg-white [&::-webkit-slider-thumb]:cursor-pointer"
          />
        </div>
      )}
      
      {/* 不透明度 */}
      <div className="pt-3 border-t border-white/[0.06]">
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center gap-2">
            <Palette size={12} className="text-white/40" />
            <span className="text-xs text-white/60">不透明度</span>
          </div>
          <span className="text-xs text-white/50">{clip.opacity ?? 100}%</span>
        </div>
        <input
          type="range"
          min="0"
          max="100"
          value={clip.opacity ?? 100}
          onChange={(e) => onUpdate({ opacity: parseInt(e.target.value) })}
          className="w-full h-1 bg-white/[0.1] rounded-full appearance-none cursor-pointer
                   [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:w-3 
                   [&::-webkit-slider-thumb]:h-3 [&::-webkit-slider-thumb]:rounded-full 
                   [&::-webkit-slider-thumb]:bg-white [&::-webkit-slider-thumb]:cursor-pointer"
        />
      </div>
      
      {/* 操作按钮 */}
      <div className="pt-3 border-t border-white/[0.06] flex gap-2">
        <button
          onClick={onDelete}
          className="flex-1 flex items-center justify-center gap-1.5 py-2 rounded-lg 
                   bg-red-500/10 text-red-400 hover:bg-red-500/20 transition-colors text-xs"
        >
          <Trash2 size={12} />
          <span>删除</span>
        </button>
      </div>
    </div>
  );
};

// 字幕属性编辑器
const SubtitlePropertyEditor = ({
  clip,
  onUpdate,
  onDelete,
}: {
  clip: Clip;
  onUpdate: (updates: Partial<Clip>) => void;
  onDelete: () => void;
}) => {
  return (
    <div className="p-3 space-y-4">
      {/* 标题 */}
      <div className="flex items-center gap-2">
        <Type size={14} className="text-green-400" />
        <span className="text-xs font-medium text-white/80">字幕</span>
      </div>
      
      {/* 字幕内容 */}
      <div>
        <textarea
          value={clip.text || ''}
          onChange={(e) => onUpdate({ text: e.target.value })}
          className="w-full px-3 py-2 bg-white/[0.03] border border-white/[0.08] rounded-lg 
                   text-sm text-white/80 placeholder:text-white/30 focus:outline-none 
                   focus:border-violet-500/50 resize-none h-20"
          placeholder="输入字幕内容..."
        />
      </div>
      
      {/* 类型和说话人 */}
      <div className="grid grid-cols-2 gap-2">
        <div>
          <label className="block text-xs text-white/40 mb-1">类型</label>
          <select
            value={clip.subtitleType || 'dialogue'}
            onChange={(e) => onUpdate({ subtitleType: e.target.value as any })}
            className="w-full px-2 py-1.5 bg-white/[0.03] border border-white/[0.08] rounded-lg 
                     text-xs text-white/70 focus:outline-none focus:border-violet-500/50"
          >
            <option value="dialogue">对话</option>
            <option value="narration">旁白</option>
            <option value="inner">内心</option>
            <option value="off_screen">画外</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-white/40 mb-1">说话人</label>
          <input
            type="text"
            value={clip.speaker || ''}
            onChange={(e) => onUpdate({ speaker: e.target.value })}
            className="w-full px-2 py-1.5 bg-white/[0.03] border border-white/[0.08] rounded-lg 
                     text-xs text-white/70 placeholder:text-white/30 focus:outline-none 
                     focus:border-violet-500/50"
            placeholder="角色名"
          />
        </div>
      </div>
      
      {/* 样式设置 */}
      <div className="pt-3 border-t border-white/[0.06]">
        <div className="text-xs text-white/40 mb-2">样式</div>
        <div className="space-y-2">
          {/* 字体大小 */}
          <div className="flex items-center justify-between">
            <span className="text-xs text-white/50">字号</span>
            <div className="flex items-center gap-1">
              {[24, 32, 40, 48].map((size) => (
                <button
                  key={size}
                  onClick={() => onUpdate({ 
                    subtitleStyle: { 
                      ...clip.subtitleStyle, 
                      fontSize: size 
                    } as any 
                  })}
                  className={`px-2 py-1 text-xs rounded transition-colors ${
                    (clip.subtitleStyle?.fontSize || 32) === size
                      ? 'bg-violet-500/20 text-violet-300'
                      : 'bg-white/[0.03] text-white/50 hover:bg-white/[0.06]'
                  }`}
                >
                  {size}
                </button>
              ))}
            </div>
          </div>
          
          {/* 位置 */}
          <div className="flex items-center justify-between">
            <span className="text-xs text-white/50">位置</span>
            <div className="flex items-center gap-1">
              {(['top', 'center', 'bottom'] as const).map((pos) => (
                <button
                  key={pos}
                  onClick={() => onUpdate({ 
                    subtitleStyle: { 
                      ...clip.subtitleStyle, 
                      position: pos 
                    } as any 
                  })}
                  className={`px-2 py-1 text-xs rounded transition-colors ${
                    (clip.subtitleStyle?.position || 'bottom') === pos
                      ? 'bg-violet-500/20 text-violet-300'
                      : 'bg-white/[0.03] text-white/50 hover:bg-white/[0.06]'
                  }`}
                >
                  {pos === 'top' ? '上' : pos === 'center' ? '中' : '下'}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
      
      {/* 操作按钮 */}
      <div className="pt-3 border-t border-white/[0.06] flex gap-2">
        <button
          onClick={onDelete}
          className="flex-1 flex items-center justify-center gap-1.5 py-2 rounded-lg 
                   bg-red-500/10 text-red-400 hover:bg-red-500/20 transition-colors text-xs"
        >
          <Trash2 size={12} />
          <span>删除</span>
        </button>
      </div>
    </div>
  );
};

// 主组件
export default function PropertyPanel({
  selectedClips,
  isCollapsed,
  onToggleCollapse,
  onClipUpdate,
  onClipDelete,
  projectInfo,
}: PropertyPanelProps) {
  const selectedClip = selectedClips[0]; // 暂时只支持单选编辑
  
  // 折叠态
  if (isCollapsed) {
    return (
      <div className="w-10 flex-shrink-0 border-l border-white/[0.06] bg-[#0d0d14] flex flex-col items-center py-2">
        <button
          onClick={onToggleCollapse}
          className="p-2 rounded-lg text-white/40 hover:text-white hover:bg-white/[0.06] transition-colors"
          title="展开属性面板"
        >
          <Settings size={18} />
        </button>
        <ChevronLeft size={14} className="text-white/20 mt-1" />
      </div>
    );
  }
  
  return (
    <div className="w-[280px] flex-shrink-0 border-l border-white/[0.06] bg-[#0d0d14] flex flex-col">
      {/* 头部 */}
      <div className="flex-shrink-0 flex items-center justify-between px-3 py-2 border-b border-white/[0.06]">
        <div className="flex items-center gap-2">
          <Settings size={14} className="text-violet-400" />
          <span className="text-xs font-medium text-white/80">属性</span>
        </div>
        <button
          onClick={onToggleCollapse}
          className="p-1 rounded hover:bg-white/[0.06] text-white/40 hover:text-white/70 transition-colors"
        >
          <ChevronRight size={14} />
        </button>
      </div>
      
      {/* 内容 */}
      <div className="flex-1 overflow-y-auto storyboard-scrollbar">
        <AnimatePresence mode="wait">
          {selectedClip ? (
            <motion.div
              key={selectedClip.id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              transition={{ duration: 0.15 }}
            >
              {selectedClip.assetType === 'subtitle' ? (
                <SubtitlePropertyEditor
                  clip={selectedClip}
                  onUpdate={(updates) => onClipUpdate(selectedClip.id, updates)}
                  onDelete={() => onClipDelete(selectedClip.id)}
                />
              ) : (
                <MediaPropertyEditor
                  clip={selectedClip}
                  onUpdate={(updates) => onClipUpdate(selectedClip.id, updates)}
                  onDelete={() => onClipDelete(selectedClip.id)}
                />
              )}
            </motion.div>
          ) : (
            <motion.div
              key="overview"
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              transition={{ duration: 0.15 }}
            >
              <ProjectOverview projectInfo={projectInfo} />
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}
