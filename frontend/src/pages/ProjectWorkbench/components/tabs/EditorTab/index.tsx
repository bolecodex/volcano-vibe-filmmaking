/**
 * EditorTab - 视频剪辑 Tab 组件（剪映风格）
 * 
 * 布局：
 * - 左侧：资源库（网格展示素材）
 * - 中间：预览区（轨道与预览完全同步）
 * - 右侧：草稿参数面板
 * - 底部：时间轴（单轨道）
 * 
 * 核心：
 * - currentTime 统一在此管理（毫秒）
 * - clips 在此计算并传递给子组件
 * - currentClip 根据 currentTime 实时计算
 */
import React, { useState, useCallback, useEffect, useRef, useMemo } from 'react';
import {
  Settings,
  Loader2,
  Scissors,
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

// 时间常量
const MICROSECONDS_PER_SECOND = 1_000_000;
const DEFAULT_IMAGE_DURATION_MS = 5000; // 5秒
const DEFAULT_VIDEO_DURATION_MS = 5000; // 5秒（无法获取真实时长时）

// 轨道片段类型
interface TimelineClip {
  id: string;
  assetId: string;
  assetType: 'image' | 'video';
  startTime: number;        // 微秒
  duration: number;         // 微秒
  thumbnailUrl: string;
  sourceUrl: string;
  shotId: number;
  sceneId: number;
  shotNumber: number;
  hasAudio?: boolean;       // 视频是否有音频轨道
}

// 生成唯一 ID
function generateClipId(): string {
  return `clip-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}

// 秒转微秒
function secondsToMicroseconds(seconds: number): number {
  return Math.round(seconds * MICROSECONDS_PER_SECOND);
}

// 微秒转毫秒
function microsecondsToMilliseconds(microseconds: number): number {
  return microseconds / 1000;
}

// 毫秒转微秒
function millisecondsToMicroseconds(milliseconds: number): number {
  return milliseconds * 1000;
}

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
    hasAudio?: boolean;        // 视频是否有音频
  }>>([]);
  const [isLoadingAssets, setIsLoadingAssets] = useState(false);
  const [isPreloadingResources, setIsPreloadingResources] = useState(false);
  const [resourcesPreloaded, setResourcesPreloaded] = useState(false);
  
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
  
  // ========== 资源预加载和音频检测 ==========
  // 预加载所有资源，获取视频时长和音频信息
  useEffect(() => {
    if (shotAssets.length === 0) return;
    if (resourcesPreloaded) return;
    
    const currentAssets = shotAssets.filter(
      asset => asset.is_current && (asset.file_url || asset.file_path)
    );
    
    if (currentAssets.length === 0) {
      setResourcesPreloaded(true);
      return;
    }
    
    setIsPreloadingResources(true);
    
    const preloadResources = async () => {
      const updates: { 
        asset_id: string; 
        duration?: number; 
        hasAudio?: boolean;
      }[] = [];
      
      await Promise.all(
        currentAssets.map(asset => 
          new Promise<void>((resolve) => {
            if (asset.asset_type === 'video' && asset.file_url) {
              // 预加载视频并检测时长和音频
              const video = document.createElement('video');
              video.preload = 'metadata';
              video.muted = true;
              video.crossOrigin = 'anonymous';
              
              video.onloadedmetadata = () => {
                const update: typeof updates[0] = { asset_id: asset.asset_id };
                
                // 获取时长
                if (video.duration && video.duration > 0 && isFinite(video.duration)) {
                  update.duration = video.duration;
                }
                
                // 检测音频轨道（通过 webkitAudioDecodedByteCount 或 audioTracks）
                // 注意：audioTracks API 并非所有浏览器都支持，这里用简化方法
                // 默认假设视频有音频，后续可以通过其他方式精确检测
                const hasAudioTracks = (video as any).audioTracks?.length > 0;
                update.hasAudio = hasAudioTracks !== undefined ? hasAudioTracks : true;
                
                updates.push(update);
                video.remove();
                resolve();
              };
              
              video.onerror = () => {
                video.remove();
                resolve();
              };
              
              setTimeout(() => {
                video.remove();
                resolve();
              }, 8000);
              
              video.src = asset.file_url;
            } else if (asset.asset_type === 'image' && (asset.file_url || asset.thumbnail_url)) {
              // 预加载图片
              const img = new Image();
              img.onload = () => resolve();
              img.onerror = () => resolve();
              setTimeout(() => resolve(), 5000);
              img.src = asset.file_url || asset.thumbnail_url || '';
            } else {
              resolve();
            }
          })
        )
      );
      
      // 更新状态
      if (updates.length > 0) {
        setShotAssets(prev => prev.map(asset => {
          const update = updates.find(u => u.asset_id === asset.asset_id);
          if (update) {
            return { 
              ...asset, 
              duration_seconds: update.duration ?? asset.duration_seconds,
              hasAudio: update.hasAudio
            };
          }
          return asset;
        }));
      }
      
      setIsPreloadingResources(false);
      setResourcesPreloaded(true);
    };
    
    preloadResources();
  }, [shotAssets.length, resourcesPreloaded]);
  
  // ========== 计算 clips（核心：在此统一管理） ==========
  
  const clips = useMemo<TimelineClip[]>(() => {
    if (shotAssets.length === 0) return [];
    
    // 按镜头分组，收集每个镜头的所有 is_current 素材
    const shotAssetsMap = new Map<number, { 
      videos: typeof shotAssets; 
      images: typeof shotAssets; 
      meta: { scene_id: number; shot_number: number } 
    }>();
    
    shotAssets.forEach(asset => {
      if (!asset.is_current) return;
      if (!asset.file_url && !asset.file_path) return;
      
      let group = shotAssetsMap.get(asset.shot_id);
      if (!group) {
        group = {
          videos: [],
          images: [],
          meta: { scene_id: asset.scene_id, shot_number: asset.shot_number }
        };
        shotAssetsMap.set(asset.shot_id, group);
      }
      
      if (asset.asset_type === 'video') {
        group.videos.push(asset);
      } else {
        group.images.push(asset);
      }
    });
    
    // 每个镜头选择最佳素材：优先视频，其次图片
    const selectedAssets: typeof shotAssets = [];
    
    shotAssetsMap.forEach((group) => {
      let selected: typeof shotAssets[0] | null = null;
      
      if (group.videos.length > 0) {
        const videoWithDuration = group.videos.find(v => v.duration_seconds && v.duration_seconds > 0);
        selected = videoWithDuration || group.videos[0];
      } else if (group.images.length > 0) {
        selected = group.images[0];
      }
      
      if (selected) {
        selectedAssets.push(selected);
      }
    });
    
    // 排序：按场景ID和镜头号
    selectedAssets.sort((a, b) => {
      if (a.scene_id !== b.scene_id) return a.scene_id - b.scene_id;
      return a.shot_number - b.shot_number;
    });
    
    // 生成片段
    let currentStartTime = 0;
    const newClips: TimelineClip[] = [];
    
    selectedAssets.forEach(asset => {
      let durationMicros: number;
      
      if (asset.asset_type === 'video') {
        if (asset.duration_seconds && asset.duration_seconds > 0) {
          durationMicros = secondsToMicroseconds(asset.duration_seconds);
        } else {
          durationMicros = secondsToMicroseconds(DEFAULT_VIDEO_DURATION_MS / 1000);
        }
      } else {
        durationMicros = secondsToMicroseconds(DEFAULT_IMAGE_DURATION_MS / 1000);
      }
      
      newClips.push({
        id: generateClipId(),
        assetId: asset.asset_id,
        assetType: asset.asset_type,
        startTime: currentStartTime,
        duration: durationMicros,
        thumbnailUrl: asset.thumbnail_url || asset.file_url || '',
        sourceUrl: asset.file_url || asset.file_path || '',
        shotId: asset.shot_id,
        sceneId: asset.scene_id,
        shotNumber: asset.shot_number,
        hasAudio: asset.hasAudio,
      });
      
      currentStartTime += durationMicros;
    });
    
    return newClips;
  }, [shotAssets]);
  
  // 计算总时长（毫秒）
  const duration = useMemo(() => {
    if (clips.length === 0) return 60000;
    const totalMicros = clips.reduce((sum, clip) => sum + clip.duration, 0);
    return microsecondsToMilliseconds(totalMicros);
  }, [clips]);
  
  // 根据 currentTime 计算当前 clip（核心同步逻辑）
  const currentClip = useMemo(() => {
    const timeInMicros = millisecondsToMicroseconds(playbackState.currentTime);
    
    return clips.find(clip => 
      timeInMicros >= clip.startTime && 
      timeInMicros < clip.startTime + clip.duration
    ) || (clips.length > 0 ? clips[0] : null);
  }, [playbackState.currentTime, clips]);
  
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
  
  if (isLoading || isLoadingAssets) {
    return (
      <div className="h-full flex items-center justify-center bg-[#08080c]">
        <div className="flex flex-col items-center gap-4">
          <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
          <span className="text-white/40 text-sm">加载剪辑数据...</span>
        </div>
      </div>
    );
  }
  
  // 资源预加载中
  if (isPreloadingResources && !resourcesPreloaded) {
    return (
      <div className="h-full flex items-center justify-center bg-[#08080c]">
        <div className="flex flex-col items-center gap-4">
          <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
          <span className="text-white/40 text-sm">预加载资源中...</span>
          <div className="w-48 h-1 bg-white/10 rounded-full overflow-hidden">
            <div className="h-full bg-cyan-400/60 animate-pulse" style={{ width: '60%' }} />
          </div>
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
            currentClip={currentClip}
            subtitles={[]}
            aspectRatio="16:9"
            onPlay={handlePlay}
            onPause={handlePause}
            onSeek={handleSeek}
            onRateChange={handleRateChange}
            selectedAsset={selectedAsset}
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
      
      {/* 底部：时间轴（动态高度：无素材280px，有素材180px） */}
      <div className={`flex-shrink-0 border-t border-white/[0.06] ${
        clips.length === 0 ? 'h-[280px]' : 'h-[180px]'
      }`}>
        <TimelinePanel
          clips={clips}
          currentTime={millisecondsToMicroseconds(playbackState.currentTime)}
          isPlaying={playbackState.isPlaying}
          onClipSelect={(clip) => {
            if (clip) {
              // 选中轨道上的 clip 时，清除素材选择，进入轨道模式
              setSelectedAsset(null);
              setPreviewMode('timeline');
            }
          }}
          onSeek={(timeMicros) => {
            // 微秒转毫秒
            const timeMs = microsecondsToMilliseconds(timeMicros);
            setPlaybackState(prev => ({ ...prev, currentTime: timeMs }));
          }}
          onPlay={handlePlay}
          onPause={handlePause}
        />
      </div>
    </div>
  );
}
