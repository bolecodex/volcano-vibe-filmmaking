/**
 * EditorTab - 视频剪辑 Tab 组件（剪映风格）
 * 
 * 布局：
 * - 左侧：资源库（网格展示素材）
 * - 中间：预览区（支持素材预览/轨道预览切换）
 * - 右侧：草稿参数面板
 * - 底部：时间轴（单轨道）
 */
import React, { useState, useCallback, useEffect, useRef, useMemo } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Settings,
  Loader2,
} from 'lucide-react';
import { api } from '@/services/api';
import type {
  EditorTabProps,
  PlaybackState,
} from './types';

// 子组件
import AssetPanel from './components/AssetPanel';
import PreviewPanel from './components/PreviewPanel';
import TimelinePanel from './components/TimelinePanel';

// ========== 工具函数 ==========

// 格式化时间
export const formatTimecode = (ms: number): string => {
  const totalSeconds = Math.floor(ms / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  const frames = Math.floor((ms % 1000) / (1000 / 30));
  
  return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}:${frames.toString().padStart(2, '0')}`;
};

// 预览模式
type PreviewMode = 'asset' | 'timeline';

// 选中资源类型
interface SelectedAsset {
  id: string;
  type: 'image' | 'video';
  url: string;
  thumbnailUrl?: string;
  duration?: number;
  sceneName?: string;
  shotNumber?: number;
  sceneId?: number;
}

// ========== 主组件 ==========
export default function EditorTab({
  analysisId,
  scenes,
  isLoading,
  onRefresh,
  projectName: propProjectName,
}: EditorTabProps) {
  // ========== 预览状态 ==========
  const [previewMode, setPreviewMode] = useState<PreviewMode>('asset');
  const [selectedAsset, setSelectedAsset] = useState<SelectedAsset | null>(null);
  
  // ========== 项目状态 ==========
  const [projectName, setProjectName] = useState(propProjectName || '未命名草稿');
  
  // 当传入的项目名称变化时同步更新
  useEffect(() => {
    if (propProjectName) {
      setProjectName(propProjectName);
    }
  }, [propProjectName]);
  
  // ========== 播放状态 ==========
  const [playbackState, setPlaybackState] = useState<PlaybackState>({
    isPlaying: false,
    currentTime: 0,
    playbackRate: 1,
    volume: 80,
    isMuted: false,
  });
  
  // ========== 镜头资源数据 ==========
  const [shotAssets, setShotAssets] = useState<Array<{
    asset_id: string;
    shot_id: number;
    scene_id: number;
    shot_number: number;
    asset_type: 'image' | 'video';
    file_url: string | null;
    file_path: string | null;
    thumbnail_url: string | null;
    duration_seconds: number | null;
    is_current: boolean;
    created_at: string | null;
  }>>([]);
  const [isLoadingAssets, setIsLoadingAssets] = useState(false);
  
  // 加载镜头资源
  useEffect(() => {
    if (!analysisId) return;
    
    const loadShotAssets = async () => {
      setIsLoadingAssets(true);
      try {
        const response = await api.getProjectShotAssets(analysisId);
        if (response.success) {
          setShotAssets(response.assets);
        }
      } catch (error) {
        console.error('加载镜头资源失败:', error);
      } finally {
        setIsLoadingAssets(false);
      }
    };
    
    loadShotAssets();
  }, [analysisId]);
  
  // ========== 计算属性 ==========
  
  // 计算总时长（基于 shotAssets）
  const duration = useMemo(() => {
    // 简化计算：每个图片5秒，视频取真实时长或默认5秒
    let totalMs = 0;
    const shotMap = new Map<number, { type: string; duration: number }>();
    
    shotAssets.forEach(asset => {
      if (!asset.is_current) return;
      const existing = shotMap.get(asset.shot_id);
      if (!existing || asset.asset_type === 'video') {
        const dur = asset.asset_type === 'video' && asset.duration_seconds
          ? asset.duration_seconds * 1000
          : 5000;
        shotMap.set(asset.shot_id, { type: asset.asset_type, duration: dur });
      }
    });
    
    shotMap.forEach(({ duration: dur }) => {
      totalMs += dur;
    });
    
    return totalMs || 60000;
  }, [shotAssets]);
  
  // 项目统计（基于 shotAssets）
  const projectStats = useMemo(() => {
    let imageCount = 0;
    let videoCount = 0;
    shotAssets.forEach(asset => {
      if (asset.is_current) {
        if (asset.asset_type === 'image') imageCount++;
        if (asset.asset_type === 'video') videoCount++;
      }
    });
    return { imageCount, videoCount, total: imageCount + videoCount };
  }, [shotAssets]);
  
  // ========== 播放控制 ==========
  
  const playbackTimerRef = useRef<number | null>(null);
  
  const handlePlay = useCallback(() => {
    setPlaybackState(prev => ({ ...prev, isPlaying: true }));
    setPreviewMode('timeline');
  }, []);
  
  const handlePause = useCallback(() => {
    setPlaybackState(prev => ({ ...prev, isPlaying: false }));
  }, []);
  
  const handleSeek = useCallback((time: number) => {
    setPlaybackState(prev => ({
      ...prev,
      currentTime: Math.max(0, Math.min(time, duration)),
    }));
  }, [duration]);
  
  const handleRateChange = useCallback((rate: number) => {
    setPlaybackState(prev => ({ ...prev, playbackRate: rate }));
  }, []);
  
  // 播放循环
  useEffect(() => {
    if (playbackState.isPlaying) {
      const interval = 1000 / 30;
      playbackTimerRef.current = window.setInterval(() => {
        setPlaybackState(prev => {
          const newTime = prev.currentTime + interval * prev.playbackRate;
          if (newTime >= duration) {
            return { ...prev, isPlaying: false, currentTime: 0 };
          }
          return { ...prev, currentTime: newTime };
        });
      }, interval);
    } else {
      if (playbackTimerRef.current) {
        clearInterval(playbackTimerRef.current);
        playbackTimerRef.current = null;
      }
    }
    
    return () => {
      if (playbackTimerRef.current) {
        clearInterval(playbackTimerRef.current);
      }
    };
  }, [playbackState.isPlaying, playbackState.playbackRate, duration]);
  
  // ========== 资源选择 ==========
  
  const handleAssetSelect = useCallback((asset: any) => {
    if (!asset) {
      setSelectedAsset(null);
      return;
    }
    
    setSelectedAsset({
      id: asset.id,
      type: asset.type,
      url: asset.url,
      thumbnailUrl: asset.thumbnailUrl,
      duration: asset.duration,
      sceneName: asset.sceneName,
      shotNumber: asset.shotNumber,
      sceneId: asset.sceneId,
    });
    setPreviewMode('asset');
  }, []);
  
  // ========== 导出 ==========
  
  const handleExport = useCallback(() => {
    console.log('导出视频');
  }, []);
  
  // ========== 加载状态 ==========
  
  if (isLoading) {
    return (
      <div className="h-full flex items-center justify-center bg-[#08080c]">
        <div className="flex flex-col items-center gap-4">
          <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
          <span className="text-white/40 text-sm">加载剪辑数据...</span>
        </div>
      </div>
    );
  }
  
  // ========== 空状态 ==========
  
  if (!analysisId) {
    return (
      <div className="h-full flex items-center justify-center bg-[#08080c]">
        <div className="text-center">
          <Scissors className="w-12 h-12 text-white/20 mx-auto mb-4" />
          <p className="text-white/40 text-sm">请先选择一个项目</p>
        </div>
      </div>
    );
  }
  
  // ========== 主渲染 ==========
  
  return (
    <div className="h-full flex flex-col bg-[#08080c] overflow-hidden">
      {/* 上方区域：资源库 + 预览 + 参数面板 */}
      <div className="flex-1 min-h-0 flex">
        {/* 左侧：资源库面板 */}
        <AssetPanel
          scenes={scenes}
          isCollapsed={false}
          onToggleCollapse={() => {}}
          onAssetDragStart={() => {}}
          onAssetDoubleClick={() => {}}
          onGoToShot={() => {}}
          selectedAsset={selectedAsset}
          onSelectAsset={handleAssetSelect}
          shotAssets={shotAssets}
          isLoadingAssets={isLoadingAssets}
        />
        
        {/* 中间：预览区 */}
        <div className="flex-1 flex flex-col min-w-0 border-x border-white/[0.04]">
          <PreviewPanel
            currentTime={playbackState.currentTime}
            isPlaying={playbackState.isPlaying}
            playbackRate={playbackState.playbackRate}
            duration={duration}
            currentClip={null}
            subtitles={[]}
            aspectRatio="16:9"
            onPlay={handlePlay}
            onPause={handlePause}
            onSeek={handleSeek}
            onRateChange={handleRateChange}
            previewMode={previewMode}
            selectedAsset={selectedAsset}
            onPreviewModeChange={setPreviewMode}
          />
        </div>
        
        {/* 右侧：草稿参数面板（常驻展示） */}
        <div className="w-[240px] flex-shrink-0 border-l border-white/[0.06] bg-[#0d0d14]">
          <div className="h-full flex flex-col">
            {/* 头部 */}
            <div className="flex-shrink-0 h-10 flex items-center justify-between px-3 border-b border-white/[0.06]">
              <div className="flex items-center gap-2">
                <Settings size={14} className="text-cyan-400" />
                <span className="text-xs font-medium text-white/80">草稿参数</span>
              </div>
            </div>
            
            {/* 内容 */}
            <div className="flex-1 overflow-y-auto p-3 space-y-4">
              {/* 草稿名称 */}
              <div className="space-y-1.5">
                <label className="text-[10px] text-white/40 uppercase tracking-wider">草稿名称</label>
                <input
                  type="text"
                  value={projectName}
                  onChange={(e) => setProjectName(e.target.value)}
                  className="w-full px-2.5 py-1.5 bg-white/[0.03] border border-white/[0.08] rounded-lg
                           text-xs text-white/80 focus:outline-none focus:border-cyan-500/50"
                />
              </div>
              
              {/* 比例 */}
              <div className="space-y-1.5">
                <label className="text-[10px] text-white/40 uppercase tracking-wider">比例</label>
                <div className="text-xs text-white/60">适应</div>
              </div>
              
              {/* 分辨率 */}
              <div className="space-y-1.5">
                <label className="text-[10px] text-white/40 uppercase tracking-wider">分辨率</label>
                <div className="text-xs text-white/60">适应</div>
              </div>
              
              {/* 帧率 */}
              <div className="space-y-1.5">
                <label className="text-[10px] text-white/40 uppercase tracking-wider">草稿帧率</label>
                <div className="text-xs text-white/60">30.00帧/秒</div>
              </div>
              
              {/* 统计 */}
              <div className="pt-3 border-t border-white/[0.06] space-y-2">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="text-white/40">图片数量</span>
                  <span className="text-white/60">{projectStats.imageCount}</span>
                </div>
                <div className="flex items-center justify-between text-[11px]">
                  <span className="text-white/40">视频数量</span>
                  <span className="text-white/60">{projectStats.videoCount}</span>
                </div>
                <div className="flex items-center justify-between text-[11px]">
                  <span className="text-white/40">总时长</span>
                  <span className="text-white/60">{formatTimecode(duration)}</span>
                </div>
              </div>
            </div>
            
            {/* 底部按钮 */}
            <div className="flex-shrink-0 p-3 border-t border-white/[0.06]">
              <button
                onClick={handleExport}
                className="w-full py-2 rounded-lg bg-cyan-500/20 text-cyan-400 text-xs font-medium
                         hover:bg-cyan-500/30 transition-colors"
              >
                导出视频
              </button>
            </div>
          </div>
        </div>
      </div>
      
      {/* 底部：时间轴（动态高度：无素材280px，有素材自适应） */}
      <div className={`flex-shrink-0 border-t border-white/[0.06] ${
        shotAssets.length === 0 ? 'h-[280px]' : 'h-[180px]'
      }`}>
        <TimelinePanel
          shotAssets={shotAssets}
          onClipSelect={(clip) => {
            if (clip) {
              setSelectedAsset({
                id: clip.assetId,
                type: clip.assetType,
                url: clip.sourceUrl,
                thumbnailUrl: clip.thumbnailUrl,
                sceneId: clip.sceneId,
                shotNumber: clip.shotNumber,
              });
              setPreviewMode('timeline');
            }
          }}
          onTimeChange={(time) => {
            setPlaybackState(prev => ({ ...prev, currentTime: time / 1000 })); // 微秒转毫秒
          }}
        />
      </div>
    </div>
  );
}
