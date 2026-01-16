/**
 * EditorTabContent - 编辑器内容组件
 * 
 * 使用 JianyingDraftContext 管理状态，与后端同步。
 */
import React, { useState, useCallback, useEffect, useRef, useMemo } from 'react';
import {
  RotateCcw,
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
import ProPlayer from './components/ProPlayer';
import EnginePlayer from './components/EnginePlayer';
import TimelinePanel from './components/TimelinePanel';
import ExportToJianyingModal from './components/ExportToJianyingModal';

// Context
import { useJianyingDraft, type ImportAssetData, type LocalFileData } from './context/JianyingDraftContext';

// 工具
import { processLocalFiles, type ProcessedFile } from './utils/fileUtils';

// 时间常量
const MICROSECONDS_PER_SECOND = 1_000_000;
const DEFAULT_IMAGE_DURATION_MS = 5000;
const DEFAULT_VIDEO_DURATION_MS = 5000;

// 微秒转毫秒
function microsecondsToMilliseconds(microseconds: number): number {
  return microseconds / 1000;
}

// 毫秒转微秒
function millisecondsToMicroseconds(milliseconds: number): number {
  return milliseconds * 1000;
}

// 格式化时间
export const formatTimecode = (ms: number): string => {
  const totalSeconds = Math.floor(ms / 1000);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  const frames = Math.floor((ms % 1000) / (1000 / 30));
  
  return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}:${frames.toString().padStart(2, '0')}`;
};

// 格式化时长（微秒转可读字符串）
export const formatDuration = (microseconds: number): string => {
  const seconds = microseconds / MICROSECONDS_PER_SECOND;
  if (seconds < 60) {
    return `${seconds.toFixed(1)}s`;
  }
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = seconds % 60;
  return `${minutes}m ${remainingSeconds.toFixed(0)}s`;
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
export default function EditorTabContent({
  analysisId,
  scenes,
  isLoading,
  onRefresh,
  projectName: propProjectName,
}: EditorTabProps) {
  // ========== 使用 JianyingDraftContext ==========
  const {
    clips,
    selectedClipId,
    canUndo,
    canRedo,
    isLoading: isDraftLoading,
    error: draftError,
    totalDuration,
    loadDraft,
    resetDraft,
    selectClip,
    addClip,
    addLocalFile,
    removeSelectedClip,
    splitClip,
    undo,
    redo,
    initializeFromAssets,
    clearError,
  } = useJianyingDraft();
  
  // ========== 预览状态 ==========
  const [previewMode, setPreviewMode] = useState<PreviewMode>('asset');
  const [selectedAsset, setSelectedAsset] = useState<SelectedAsset | null>(null);
  
  // ========== 播放器引擎选择 ==========
  // 设置为 true 使用新的 PlaybackEngine 驱动的播放器
  const [useEnginePlayer, setUseEnginePlayer] = useState(true);
  
  // ========== 项目状态 ==========
  const [projectName, setProjectName] = useState(propProjectName || '未命名草稿');
  const [showExportModal, setShowExportModal] = useState(false);
  const [draftInitialized, setDraftInitialized] = useState(false);
  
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
    hasAudio?: boolean;
  }>>([]);
  const [isLoadingAssets, setIsLoadingAssets] = useState(false);
  const [isPreloadingResources, setIsPreloadingResources] = useState(false);
  const [resourcesPreloaded, setResourcesPreloaded] = useState(false);
  const [preloadProgress, setPreloadProgress] = useState(0);
  
  // 加载镜头资源
  const [assetsLoaded, setAssetsLoaded] = useState(false);
  
  useEffect(() => {
    if (!analysisId) return;
    
    const loadShotAssets = async () => {
      setIsLoadingAssets(true);
      setAssetsLoaded(false);
      try {
        const response = await api.getProjectShotAssets(analysisId);
        if (response.success) {
          setShotAssets(response.assets);
        }
      } catch (error) {
        console.error('加载镜头资源失败:', error);
      } finally {
        setIsLoadingAssets(false);
        setAssetsLoaded(true);
      }
    };
    
    loadShotAssets();
  }, [analysisId]);

  // ========== 初始化草稿 ==========
  useEffect(() => {
    if (!analysisId || !projectName || draftInitialized) return;
    // 等待资源加载完成
    if (!assetsLoaded) return;
    
    const initDraft = async () => {
      // 1. 筛选有效素材（全量素材库，包含历史版本）
      const validAssets = shotAssets.filter(
        a => (a.file_url || a.file_path)
      );
      
      // 2. 转换为 API 需要的格式（带 is_current 供后端选择初始轨道）
      const apiAssets = validAssets.map(a => ({
        asset_id: a.asset_id,
        shot_id: a.shot_id,
        scene_id: a.scene_id,
        shot_number: a.shot_number,
        asset_type: a.asset_type,
        file_url: a.file_url,
        file_path: a.file_path,
        thumbnail_url: a.thumbnail_url,
        duration_seconds: a.duration_seconds,
        is_current: a.is_current,
        created_at: a.created_at,
      }));
      
      await loadDraft(analysisId, projectName, apiAssets);
      setDraftInitialized(true);
    };
    
    initDraft();
  }, [analysisId, projectName, shotAssets, assetsLoaded, draftInitialized, loadDraft]);

  // ========== 资源预加载和音频检测 ==========
  // 优化：添加超时机制，避免卡在预加载中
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
    
    const PRELOAD_TIMEOUT = 3000; // 每个资源最多等待 3 秒
    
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
            const url = asset.file_url || asset.file_path || '';
            let resolved = false;
            
            const finish = () => {
              if (resolved) return;
              resolved = true;
              completed++;
              setPreloadProgress(Math.round((completed / total) * 100));
              resolve();
            };
            
            // 超时机制
            const timeout = setTimeout(() => {
              console.log(`[Preload] 超时: ${asset.asset_id}`);
              finish();
            }, PRELOAD_TIMEOUT);
            
            if (asset.asset_type === 'video') {
              // 如果后端已经返回了时长，跳过视频预加载
              if (asset.duration_seconds && asset.duration_seconds > 0) {
                clearTimeout(timeout);
                finish();
                return;
              }
              
              const video = document.createElement('video');
              video.preload = 'metadata';
              
              video.onloadedmetadata = () => {
                clearTimeout(timeout);
                const hasAudio = (video as any).webkitAudioDecodedByteCount > 0 ||
                                 (video as any).mozHasAudio ||
                                 !!(video as any).audioTracks?.length;
                
                updates.push({
                  asset_id: asset.asset_id,
                  duration: video.duration,
                  hasAudio: hasAudio,
                });
                
                // 清理 video 元素
                video.src = '';
                video.load();
                
                finish();
              };
              
              video.onerror = () => {
                clearTimeout(timeout);
                finish();
              };
              
              video.src = url;
            } else {
              const img = new Image();
              img.onload = () => {
                clearTimeout(timeout);
                finish();
              };
              img.onerror = () => {
                clearTimeout(timeout);
                finish();
              };
              img.src = url;
            }
          })
        )
      );
      
      if (updates.length > 0) {
        setShotAssets(prev => prev.map(asset => {
          const update = updates.find(u => u.asset_id === asset.asset_id);
          if (update) {
            return {
              ...asset,
              duration_seconds: update.duration ?? asset.duration_seconds,
              hasAudio: update.hasAudio ?? asset.hasAudio,
            };
          }
          return asset;
        }));
      }
      
      setIsPreloadingResources(false);
      setResourcesPreloaded(true);
    };
    
    preloadResources();
  }, [shotAssets, resourcesPreloaded]);
  
  // ========== 计算属性 ==========
  
  // 时间轴总时长（微秒）
  const duration = totalDuration;
  
  // 获取当前帧对应的素材（用于预览）
  const currentClip = useMemo(() => {
    const timeMicros = millisecondsToMicroseconds(playbackState.currentTime);
    return clips.find(clip => 
      timeMicros >= clip.startTime && 
      timeMicros < clip.startTime + clip.duration
    );
  }, [clips, playbackState.currentTime]);
  
  // 项目统计
  const projectStats = useMemo(() => {
    const imageCount = clips.filter(c => c.assetType === 'image').length;
    const videoCount = clips.filter(c => c.assetType === 'video').length;
    return { imageCount, videoCount };
  }, [clips]);
  
  // ========== 拖拽处理 ==========
  
  // 处理资源拖拽到时间轴
  const handleDropAsset = useCallback((data: any, insertIndex?: number) => {
    // 兼容两种数据格式：
    // 1. AssetPanel 拖拽格式: { shot: {...}, type: 'image'|'video' }
    // 2. 直接素材格式: { assetId, assetType, ... }
    
    let assetData: ImportAssetData;
    
    if (data.shot) {
      // AssetPanel 拖拽格式
      const { shot, type } = data;
      assetData = {
        assetId: `${shot.shotId}-${type}`,
        assetType: type,
        thumbnailUrl: shot.imageUrl || '',
        sourceUrl: type === 'video' ? (shot.videoUrl || '') : (shot.imageUrl || ''),
        filePath: shot.filePath,  // 本地文件路径（用于导出到剪映）
        shotId: shot.shotId,
        sceneId: shot.sceneId,
        shotNumber: shot.shotNumber,
        duration: shot.defaultDuration,
      };
    } else {
      // 直接素材格式
      assetData = {
        assetId: data.assetId,
        assetType: data.assetType,
        thumbnailUrl: data.thumbnailUrl || '',
        sourceUrl: data.sourceUrl || '',
        filePath: data.filePath,  // 本地文件路径
        shotId: data.shotId,
        sceneId: data.sceneId,
        shotNumber: data.shotNumber,
        duration: data.duration,
        hasAudio: data.hasAudio,
      };
    }

    addClip(assetData, insertIndex);

    // 切换到时间轴预览
    setPreviewMode('timeline');
  }, [addClip]);
  
  // 处理本地文件拖放
  const handleDropLocalFiles = useCallback(async (files: FileList, insertIndex?: number) => {
    const processedFiles = await processLocalFiles(files);
    
    processedFiles.forEach((file, idx) => {
      const fileData: LocalFileData = {
        file: file.file,
        type: file.type,
        objectUrl: file.objectUrl,
        thumbnailUrl: file.thumbnailUrl,
        duration: file.duration,
        hasAudio: file.hasAudio,
      };
      
      addLocalFile(fileData, insertIndex !== undefined ? insertIndex + idx : undefined);
    });
    
    if (processedFiles.length > 0) {
      setPreviewMode('timeline');
    }
  }, [addLocalFile]);
  
  // ========== 资源选择处理 ==========
  
  const handleAssetSelect = useCallback((asset: {
    id: string;
    type: 'image' | 'video';
    url: string;
    thumbnailUrl?: string;
    duration?: number;
    sceneName?: string;
    shotNumber?: number;
    sceneId?: number;
  }) => {
    setSelectedAsset(asset);
    selectClip(null);  // 清除轨道片段选择
    setPreviewMode('asset');
  }, [selectClip]);
  
  // ========== 片段选择处理 ==========
  
  const handleClipSelect = useCallback((clipId: string | null) => {
    selectClip(clipId);
    
    if (clipId) {
      setSelectedAsset(null);  // 清除素材选择，切换到轨道预览
      setPreviewMode('timeline');
      // 参考剪映：单击选中片段时保持指针位置不变，不自动跳转
      // 双击跳转逻辑已在 TimelinePanel 的 onDoubleClick 中实现
    }
  }, [selectClip]);
  
  // ========== 轨道区域点击处理 ==========
  
  const handleTrackAreaClick = useCallback(() => {
    // 点击轨道区域时切换到轨道播放模式
    setSelectedAsset(null);
    setPreviewMode('timeline');
  }, []);
  
  // ========== 播放控制 ==========
  
  const handlePlay = useCallback(() => {
    setPlaybackState(prev => ({ ...prev, isPlaying: true }));
    // 不强制切换模式，保持当前预览模式（素材预览或轨道预览）
    // EnginePlayer 会根据 isAssetMode 决定播放素材还是轨道
  }, []);
  
  const handlePause = useCallback(() => {
    setPlaybackState(prev => ({ ...prev, isPlaying: false }));
  }, []);
  
  // 播放时间更新
  useEffect(() => {
    if (!playbackState.isPlaying) return;
    
    const interval = setInterval(() => {
      setPlaybackState(prev => {
        const maxTimeMs = microsecondsToMilliseconds(duration);
        let newTime = prev.currentTime + (33 * prev.playbackRate);
        
        if (newTime >= maxTimeMs) {
          return { ...prev, currentTime: 0, isPlaying: false };
        }
        
        return { ...prev, currentTime: newTime };
      });
    }, 33);
    
    return () => clearInterval(interval);
  }, [playbackState.isPlaying, playbackState.playbackRate, duration]);
  
  // 处理导出
  const handleExport = useCallback(() => {
    console.log('导出视频', { clips, duration });
    alert('导出功能开发中...');
  }, [clips, duration]);
  
  // ========== 键盘快捷键 ==========
  
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) {
        return;
      }
      
      if ((e.metaKey || e.ctrlKey) && e.key === 'z') {
        e.preventDefault();
        if (e.shiftKey) {
          redo();
        } else {
          undo();
        }
      }
      
      if (e.key === 'Delete' || e.key === 'Backspace') {
        e.preventDefault();
        removeSelectedClip();
      }
      
      if (e.key === ' ') {
        e.preventDefault();
        if (playbackState.isPlaying) {
          handlePause();
        } else {
          handlePlay();
        }
      }
    };
    
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [undo, redo, removeSelectedClip, playbackState.isPlaying, handlePlay, handlePause]);
  
  // ========== 渲染 ==========
  
  // 空状态
  if (!analysisId) {
    return (
      <div className="h-full flex items-center justify-center bg-[#08080c]">
        <div className="text-center">
          <Scissors size={48} className="text-white/20 mx-auto mb-4" />
          <p className="text-white/40 text-sm">请先选择一个项目</p>
        </div>
      </div>
    );
  }
  
  // 加载中
  if (isLoading || isLoadingAssets || isDraftLoading) {
    return (
      <div className="h-full flex items-center justify-center bg-[#08080c]">
        <div className="text-center">
          <Loader2 size={32} className="text-cyan-500 animate-spin mx-auto mb-4" />
          <p className="text-white/40 text-sm">
            {isDraftLoading ? '加载草稿中...' : '加载素材中...'}
          </p>
        </div>
      </div>
    );
  }
  
  // 预加载中
  if (isPreloadingResources && shotAssets.length > 0) {
    return (
      <div className="h-full flex items-center justify-center bg-[#08080c]">
        <div className="text-center">
          <Loader2 size={32} className="text-cyan-500 animate-spin mx-auto mb-4" />
          <p className="text-white/40 text-sm mb-2">预加载资源中...</p>
          <div className="w-48 h-1 bg-white/10 rounded-full overflow-hidden">
            <div 
              className="h-full bg-cyan-500 transition-all duration-300"
              style={{ width: `${preloadProgress}%` }}
            />
          </div>
          <p className="text-white/30 text-xs mt-2">{preloadProgress}%</p>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col bg-[#08080c] overflow-hidden">
      {/* 顶部：三栏布局 */}
      <div className="flex-1 flex overflow-hidden min-h-0">
        {/* 左侧：资源库 */}
        <div className="w-[340px] flex-shrink-0 border-r border-white/[0.06] overflow-hidden z-10">
          <AssetPanel
            shotAssets={shotAssets}
            scenes={scenes}
            isCollapsed={false}
            onToggleCollapse={() => {}}
            onAssetDragStart={(asset, type) => {
              // 拖拽开始时只记录，不添加片段
              // 实际添加片段的逻辑在 TimelinePanel 的 onDropAsset 中处理
              console.log('[EditorTab] 开始拖拽素材:', asset.asset_id, type);
            }}
            onAssetDoubleClick={() => {}}
            onGoToShot={() => {}}
            selectedAsset={selectedAsset ? { id: selectedAsset.id, type: selectedAsset.type, url: selectedAsset.url, thumbnailUrl: selectedAsset.thumbnailUrl } : null}
            onSelectAsset={(item) => {
              if (item) {
                handleAssetSelect({
                  id: item.id,
                  type: item.type,
                  url: item.url,
                  thumbnailUrl: item.thumbnailUrl,
                  duration: item.duration,
                });
              }
            }}
          />
        </div>
        
        {/* 中间：预览区 - 使用专业级播放器 */}
        <div className="flex-1 min-w-0 min-h-[300px] overflow-hidden flex flex-col">
          {useEnginePlayer ? (
            <EnginePlayer
              selectedAsset={selectedAsset}
              currentClip={currentClip || null}
              clips={clips}
              currentTime={playbackState.currentTime}
              duration={microsecondsToMilliseconds(duration)}
              isPlaying={playbackState.isPlaying}
              onPlay={handlePlay}
              onPause={handlePause}
              onSeek={(ms) => setPlaybackState(prev => ({ ...prev, currentTime: ms }))}
              onTimeUpdate={(ms) => setPlaybackState(prev => ({ ...prev, currentTime: ms }))}
            />
          ) : (
            <ProPlayer
              selectedAsset={selectedAsset}
              currentClip={currentClip || null}
              clips={clips}
              subtitles={[]}
              currentTime={playbackState.currentTime}
              duration={microsecondsToMilliseconds(duration)}
              isPlaying={playbackState.isPlaying}
              onPlay={handlePlay}
              onPause={handlePause}
              onSeek={(ms) => setPlaybackState(prev => ({ ...prev, currentTime: ms }))}
              onTimeUpdate={(ms) => setPlaybackState(prev => ({ ...prev, currentTime: ms }))}
            />
          )}
        </div>
        
        {/* 右侧：草稿参数面板 */}
        <div className="w-[220px] flex-shrink-0 border-l border-white/[0.06] flex flex-col">
          {/* 草稿信息 */}
          <div className="flex-1 p-3 space-y-3 overflow-y-auto">
            {/* 标题 */}
            <div className="flex items-center justify-between">
              <span className="text-white/80 text-xs font-medium">草稿信息</span>
              <button 
                onClick={async () => {
                  if (!confirm('确定要重置草稿吗？这将删除当前草稿并重新初始化。')) {
                    return;
                  }
                  // 构建 API 格式的素材列表
                  const apiAssets = shotAssets
                    .filter(a => a.file_url || a.file_path)
                    .map(a => ({
                      asset_id: a.asset_id,
                      shot_id: a.shot_id,
                      scene_id: a.scene_id,
                      shot_number: a.shot_number,
                      asset_type: a.asset_type,
                      file_url: a.file_url,
                      file_path: a.file_path,
                      thumbnail_url: a.thumbnail_url,
                      duration_seconds: a.duration_seconds,
                      is_current: a.is_current,
                      created_at: a.created_at,
                    }));
                  await resetDraft(analysisId, projectName, apiAssets);
                }}
                disabled={isDraftLoading}
                className="px-2 py-1 rounded text-[10px] bg-white/[0.04] hover:bg-white/[0.08] text-white/50 hover:text-white/70 transition-colors disabled:opacity-50 flex items-center gap-1"
                title="重置草稿"
              >
                <RotateCcw size={12} />
                <span>重置</span>
              </button>
            </div>
            
            {/* 草稿名称 */}
            <div className="space-y-1">
              <label className="text-white/40 text-[10px]">草稿名称</label>
              <input
                type="text"
                value={projectName}
                onChange={(e) => setProjectName(e.target.value)}
                className="w-full px-2 py-1.5 bg-white/[0.04] border border-white/[0.06] rounded text-white/80 text-xs
                         focus:outline-none focus:border-cyan-500/50 transition-colors"
              />
            </div>
            
            {/* 画布设置 */}
            <div className="space-y-1">
              <label className="text-white/40 text-[10px]">画布尺寸</label>
              <div className="px-2 py-1.5 bg-white/[0.04] border border-white/[0.06] rounded">
                <span className="text-white/60 text-xs">1920 × 1080 (16:9)</span>
              </div>
            </div>
            
            {/* 统计信息 */}
            <div className="space-y-1 pt-2 border-t border-white/[0.06]">
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-white/40">片段数量</span>
                <span className="text-white/60">{clips.length}</span>
              </div>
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
                <span className="text-white/60">{formatTimecode(microsecondsToMilliseconds(duration))}</span>
              </div>
            </div>
          </div>
          
          {/* 底部按钮 */}
          <div className="flex-shrink-0 p-3 border-t border-white/[0.06] space-y-2">
            <button
              onClick={() => setShowExportModal(true)}
              disabled={clips.length === 0}
              className="w-full py-2 rounded-lg bg-cyan-500/20 text-cyan-400 text-xs font-medium
                       hover:bg-cyan-500/30 transition-colors
                       disabled:opacity-50 disabled:cursor-not-allowed"
            >
              导出到剪映
            </button>
            <button
              disabled={true}
              title="功能开发中..."
              className="w-full py-2 rounded-lg bg-white/[0.04] text-white/30 text-xs font-medium
                       cursor-not-allowed opacity-50"
            >
              直接导出视频
            </button>
          </div>
        </div>
      </div>
      
      {/* 底部：时间轴 */}
      <div className="flex-shrink-0 border-t border-white/[0.06] h-[280px]">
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
          onTrackAreaClick={handleTrackAreaClick}
          onSplit={(clipId, splitTime) => {
            console.log('[EditorTab] 剪切片段:', clipId, '时间点:', splitTime);
            splitClip(clipId, splitTime);
          }}
        />
      </div>
      
      {/* 导出到剪映弹窗 */}
      <ExportToJianyingModal
        isOpen={showExportModal}
        onClose={() => setShowExportModal(false)}
        projectId={analysisId || ''}
        projectName={projectName}
        shotAssets={shotAssets}
      />
    </div>
  );
}
