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
 * - clips 通过 useEditorState hook 管理
 * - 支持素材拖拽、删除、撤回/重做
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

// Hooks 和工具
import { useEditorState, type ImportAssetData } from './hooks/useEditorState';
import { processLocalFiles, type ProcessedFile } from './utils/fileUtils';

// 时间常量
const MICROSECONDS_PER_SECOND = 1_000_000;
const DEFAULT_IMAGE_DURATION_MS = 5000; // 5秒
const DEFAULT_VIDEO_DURATION_MS = 5000; // 5秒（无法获取真实时长时）

// 轨道片段类型（保留用于类型兼容）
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
  // ========== 编辑器状态（核心：clips 管理和历史记录） ==========
  const editorState = useEditorState();
  const {
    clips,
    selectedClipId,
    canUndo,
    canRedo,
    selectClip,
    addClip,
    addLocalFile,
    removeSelectedClip,
    undo,
    redo,
    initializeFromAssets,
  } = editorState;
  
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
  const [preloadProgress, setPreloadProgress] = useState(0);
  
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
    setPreloadProgress(0);
    
    const preloadResources = async () => {
      const updates: { 
        asset_id: string; 
        duration?: number; 
        hasAudio?: boolean;
      }[] = [];
      
      let completed = 0;
      const total = currentAssets.length;
      
      await Promise.all(
        currentAssets.map(asset => 
          new Promise<void>((resolve) => {
            const markComplete = () => {
              completed++;
              setPreloadProgress(Math.round((completed / total) * 100));
              resolve();
            };
            
            if (asset.asset_type === 'video' && asset.file_url) {
              // 预加载视频：使用 canplaythrough 确保足够数据被加载
              const video = document.createElement('video');
              video.preload = 'auto'; // 改为 auto 以加载更多数据
              video.muted = true;
              video.crossOrigin = 'anonymous';
              
              let resolved = false;
              
              const handleReady = () => {
                if (resolved) return;
                resolved = true;
                
                const update: typeof updates[0] = { asset_id: asset.asset_id };
                
                if (video.duration && video.duration > 0 && isFinite(video.duration)) {
                  update.duration = video.duration;
                }
                
                // 检测音频：尝试多种方法
                // 1. 标准 audioTracks API（Safari 支持）
                // 2. mozHasAudio（Firefox）
                // 3. webkitAudioDecodedByteCount（Chrome，需要播放后检测）
                // 由于检测不可靠，对于视频文件默认假设有音频
                const audioTracks = (video as any).audioTracks;
                const mozHasAudio = (video as any).mozHasAudio;
                
                if (audioTracks !== undefined && audioTracks !== null) {
                  // Safari 等支持 audioTracks API
                  update.hasAudio = audioTracks.length > 0;
                } else if (mozHasAudio !== undefined) {
                  // Firefox
                  update.hasAudio = mozHasAudio;
                } else {
                  // 无法检测，默认假设视频有音频
                  update.hasAudio = true;
                }
                
                updates.push(update);
                video.remove();
                markComplete();
              };
              
              // 使用 canplaythrough 确保数据充足
              video.oncanplaythrough = handleReady;
              // 备选：loadeddata 也可以接受
              video.onloadeddata = () => {
                if (!resolved) {
                  handleReady();
                }
              };
              
              video.onerror = () => {
                if (!resolved) {
                  resolved = true;
                  video.remove();
                  markComplete();
                }
              };
              
              // 超时处理
              setTimeout(() => {
                if (!resolved) {
                  resolved = true;
                  // 即使超时也尝试获取时长
                  if (video.duration && video.duration > 0 && isFinite(video.duration)) {
                    updates.push({ 
                      asset_id: asset.asset_id, 
                      duration: video.duration,
                      hasAudio: true 
                    });
                  }
                  video.remove();
                  markComplete();
                }
              }, 10000);
              
              video.src = asset.file_url;
              video.load();
            } else if (asset.asset_type === 'image' && (asset.file_url || asset.thumbnail_url)) {
              // 预加载图片
              const img = new Image();
              let resolved = false;
              
              const handleComplete = () => {
                if (resolved) return;
                resolved = true;
                markComplete();
              };
              
              img.onload = handleComplete;
              img.onerror = handleComplete;
              setTimeout(handleComplete, 5000);
              img.src = asset.file_url || asset.thumbnail_url || '';
            } else {
              markComplete();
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
  
  // ========== 初始化 clips（从 shotAssets 加载初始数据） ==========
  const [hasInitializedClips, setHasInitializedClips] = useState(false);
  
  useEffect(() => {
    if (hasInitializedClips) return;
    if (!resourcesPreloaded) return;
    if (shotAssets.length === 0) return;
    
    // 按镜头分组，选择最佳素材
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
    
    // 每个镜头选择最佳素材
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
    
    // 排序
    selectedAssets.sort((a, b) => {
      if (a.scene_id !== b.scene_id) return a.scene_id - b.scene_id;
      return a.shot_number - b.shot_number;
    });
    
    // 转换为 ImportAssetData 格式
    const importAssets: ImportAssetData[] = selectedAssets.map(asset => ({
      assetId: asset.asset_id,
      assetType: asset.asset_type,
      thumbnailUrl: asset.thumbnail_url || asset.file_url || '',
      sourceUrl: asset.file_url || asset.file_path || '',
      shotId: asset.shot_id,
      sceneId: asset.scene_id,
      shotNumber: asset.shot_number,
      duration: asset.duration_seconds || (asset.asset_type === 'video' ? DEFAULT_VIDEO_DURATION_MS / 1000 : DEFAULT_IMAGE_DURATION_MS / 1000),
      hasAudio: asset.hasAudio,
    }));
    
    initializeFromAssets(importAssets);
    setHasInitializedClips(true);
  }, [shotAssets, resourcesPreloaded, hasInitializedClips, initializeFromAssets]);
  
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
  
  // 视频时间更新回调（视频主导时间）
  const handleVideoTimeUpdate = useCallback((time: number) => {
    // 只在播放时接收视频的时间更新
    if (playbackState.isPlaying) {
      setPlaybackState(prev => {
        // 检查是否超过总时长
        if (time >= duration) {
          return { ...prev, isPlaying: false, currentTime: 0 };
        }
        return { ...prev, currentTime: time };
      });
    }
  }, [playbackState.isPlaying, duration]);
  
  // 播放循环（仅用于图片素材，视频由 timeupdate 驱动）
  useEffect(() => {
    // 判断当前是否在视频片段上
    const isOnVideoClip = currentClip?.assetType === 'video';
    
    if (playbackState.isPlaying && !isOnVideoClip) {
      // 只有在非视频片段时才使用 setInterval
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
  }, [playbackState.isPlaying, playbackState.playbackRate, duration, currentClip?.assetType]);
  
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
  
  // ========== 拖拽处理 ==========
  
  // 处理素材库素材拖入轨道
  const handleDropAsset = useCallback((data: any, insertIndex: number) => {
    if (!data || !data.shot) return;
    
    const shot = data.shot;
    const assetData: ImportAssetData = {
      assetId: `asset-${Date.now()}`,
      assetType: data.type || (shot.videoUrl ? 'video' : 'image'),
      thumbnailUrl: shot.imageUrl || '',
      sourceUrl: data.type === 'video' ? shot.videoUrl : shot.imageUrl,
      shotId: shot.shotId,
      sceneId: shot.sceneId,
      shotNumber: shot.shotNumber,
      duration: shot.defaultDuration || (data.type === 'video' ? 5 : 5),
      hasAudio: data.type === 'video',
    };
    
    addClip(assetData, insertIndex);
  }, [addClip]);
  
  // 处理本地文件拖入轨道
  const handleDropLocalFiles = useCallback(async (files: File[], insertIndex: number) => {
    try {
      const processedFiles = await processLocalFiles(files);
      
      // 按顺序添加文件
      for (let i = 0; i < processedFiles.length; i++) {
        const pf = processedFiles[i];
        addLocalFile({
          file: pf.file,
          type: pf.type,
          objectUrl: pf.objectUrl,
          thumbnailUrl: pf.thumbnailUrl,
          duration: pf.duration,
          hasAudio: pf.hasAudio,
        }, insertIndex + i);
      }
    } catch (error) {
      console.error('处理本地文件失败:', error);
    }
  }, [addLocalFile]);
  
  // ========== 轨道选择处理 ==========
  
  const handleClipSelect = useCallback((clipId: string | null) => {
    selectClip(clipId);
    // 无论是否选中具体素材，点击轨道区域都应该切换回轨道模式
    setSelectedAsset(null);
    setPreviewMode('timeline');
  }, [selectClip]);
  
  // ========== 本地文件导入素材库（添加到轨道末尾） ==========
  
  const handleLocalFilesImport = useCallback(async (files: File[]) => {
    try {
      const processedFiles = await processLocalFiles(files);
      
      for (const pf of processedFiles) {
        addLocalFile({
          file: pf.file,
          type: pf.type,
          objectUrl: pf.objectUrl,
          thumbnailUrl: pf.thumbnailUrl,
          duration: pf.duration,
          hasAudio: pf.hasAudio,
        });
      }
    } catch (error) {
      console.error('导入本地文件失败:', error);
    }
  }, [addLocalFile]);
  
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
          <span className="text-white/40 text-sm">预加载资源中 {preloadProgress}%</span>
          <div className="w-48 h-1.5 bg-white/10 rounded-full overflow-hidden">
            <div 
              className="h-full bg-cyan-400 transition-all duration-300 ease-out" 
              style={{ width: `${preloadProgress}%` }} 
            />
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
          onLocalFilesImport={handleLocalFilesImport}
        />
        
        {/* 中间：预览区 */}
        <div className="flex-1 flex flex-col min-w-0 border-x border-white/[0.04]">
          <PreviewPanel
            currentTime={playbackState.currentTime}
            isPlaying={playbackState.isPlaying}
            playbackRate={playbackState.playbackRate}
            duration={duration}
            currentClip={currentClip}
            clips={clips}
            subtitles={[]}
            aspectRatio="16:9"
            onPlay={handlePlay}
            onPause={handlePause}
            onSeek={handleSeek}
            onTimeUpdate={handleVideoTimeUpdate}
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
          selectedClipId={selectedClipId}
          canUndo={canUndo}
          canRedo={canRedo}
          onClipSelect={handleClipSelect}
          onSeek={(timeMicros) => {
            const timeMs = microsecondsToMilliseconds(timeMicros);
            setPlaybackState(prev => ({ ...prev, currentTime: timeMs }));
          }}
          onPlay={handlePlay}
          onPause={handlePause}
          onDeleteClip={removeSelectedClip}
          onUndo={undo}
          onRedo={redo}
          onDropAsset={handleDropAsset}
          onDropLocalFiles={handleDropLocalFiles}
        />
      </div>
    </div>
  );
}
