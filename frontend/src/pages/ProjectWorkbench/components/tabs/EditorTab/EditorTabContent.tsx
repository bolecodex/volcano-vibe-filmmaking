/**
 * EditorTabContent - 编辑器内容组件
 * 
 * 使用 Canvas 播放引擎架构：
 * - CanvasPlaybackContext: 统一播放状态管理（单一真相来源）
 * - JianyingDraftContext: 草稿数据管理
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
import CanvasPlayer from './components/CanvasPlayer';
import TimelinePanel from './components/TimelinePanel';
import ExportToJianyingModal from './components/ExportToJianyingModal';
import ExportVideoModal from './components/ExportVideoModal';

// Context
import { useJianyingDraft, type ImportAssetData, type LocalFileData } from './context/JianyingDraftContext';
import { CanvasPlaybackProvider, useCanvasPlayback } from './context/CanvasPlaybackContext';

// Engine 类型
import type { TimelineClip } from './engine';

// 工具
import { processLocalFiles, type ProcessedFile } from './utils/fileUtils';

// 时间常量
const MICROSECONDS_PER_SECOND = 1_000_000;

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

// ========== 主组件（包装器）==========
/**
 * 延迟挂载 Provider 直到数据稳定
 */
export default function EditorTabContent(props: EditorTabProps) {
  const { clips, isLoading: isDraftLoading } = useJianyingDraft();
  const [hasInitialized, setHasInitialized] = useState(false);
  const initTimerRef = useRef<number | null>(null);
  
  // 等待初始加载完成
  useEffect(() => {
    if (hasInitialized) return;
    
    if (initTimerRef.current) {
      window.clearTimeout(initTimerRef.current);
      initTimerRef.current = null;
    }
    
    if (isDraftLoading) return;
    
    // 延迟 100ms 确认数据稳定
    initTimerRef.current = window.setTimeout(() => {
      console.log('[EditorTab] Provider 初始化完成，clips:', clips.length);
      setHasInitialized(true);
    }, 100);
    
    return () => {
      if (initTimerRef.current) {
        window.clearTimeout(initTimerRef.current);
      }
    };
  }, [clips, isDraftLoading, hasInitialized]);
  
  // 未初始化时显示加载状态
  if (!hasInitialized) {
    return (
      <div className="h-full flex items-center justify-center bg-[#08080c]">
        <div className="text-center">
          <Loader2 size={32} className="text-cyan-500 animate-spin mx-auto mb-4" />
          <p className="text-white/40 text-sm">初始化编辑器...</p>
        </div>
      </div>
    );
  }
  
  // 转换 clips 为 TimelineClip 格式
  const engineClips: TimelineClip[] = clips.map(clip => ({
    id: clip.id,
    assetId: clip.assetId,
    assetType: clip.assetType,
    startTime: clip.startTime,
    duration: clip.duration,
    thumbnailUrl: clip.thumbnailUrl,
    sourceUrl: clip.sourceUrl,
    shotId: clip.shotId,
    sceneId: clip.sceneId,
    shotNumber: clip.shotNumber,
    hasAudio: clip.hasAudio,
    inPoint: clip.inPoint,
    outPoint: clip.outPoint,
    speed: clip.speed,
    volume: clip.volume,
  }));
  
  // 使用新的 CanvasPlaybackProvider
  return (
    <CanvasPlaybackProvider clips={engineClips}>
      <EditorTabContentInner {...props} />
    </CanvasPlaybackProvider>
  );
}

// ========== 内部组件 ==========
function EditorTabContentInner({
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
    selectedClipIds,
    canUndo,
    canRedo,
    isLoading: isDraftLoading,
    error: draftError,
    totalDuration,
    loadDraft,
    resetDraft,
    selectClip,
    toggleClipSelection,
    selectClipRange,
    selectAllClips,
    addClip,
    addLocalFile,
    removeSelectedClips,
    splitClip,
    undo,
    redo,
    initializeFromAssets,
    clearError,
  } = useJianyingDraft();
  
  // ========== 使用 Canvas 播放引擎 ==========
  const {
    currentTimeMs,
    isPlaying,
    currentClip,
    totalDurationMs,
    seek,
    play,
    pause,
    togglePlayPause,
  } = useCanvasPlayback();
  
  // ========== 预览状态 ==========
  const [previewMode, setPreviewMode] = useState<PreviewMode>('asset');
  const [selectedAsset, setSelectedAsset] = useState<SelectedAsset | null>(null);
  
  // ========== 项目状态 ==========
  const [projectName, setProjectName] = useState(propProjectName || '未命名草稿');
  const [showExportModal, setShowExportModal] = useState(false);
  const [showExportVideoModal, setShowExportVideoModal] = useState(false);
  const [draftInitialized, setDraftInitialized] = useState(false);
  
  // 当传入的项目名称变化时同步更新
  useEffect(() => {
    if (propProjectName) {
      setProjectName(propProjectName);
    }
  }, [propProjectName]);
  
  // ========== 兼容旧的 playbackState（逐步移除）==========
  const playbackState = useMemo(() => ({
    isPlaying,
    currentTime: currentTimeMs,
    playbackRate: 1,
    volume: 80,
    isMuted: false,
  }), [isPlaying, currentTimeMs]);
  
  const setPlaybackState = useCallback((updater: (prev: PlaybackState) => PlaybackState) => {
    const newState = updater(playbackState);
    if (newState.currentTime !== playbackState.currentTime) {
      seek(newState.currentTime);
    }
  }, [playbackState, seek]);
  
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
    if (!assetsLoaded) return;
    
    const initDraft = async () => {
      const validAssets = shotAssets.filter(
        a => (a.file_url || a.file_path)
      );
      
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

  // ========== 计算属性 ==========
  
  const duration = totalDuration;
  
  const projectStats = useMemo(() => {
    const imageCount = clips.filter(c => c.assetType === 'image').length;
    const videoCount = clips.filter(c => c.assetType === 'video').length;
    return { imageCount, videoCount };
  }, [clips]);
  
  // 导出视频的片段数据
  const exportClipsData = useMemo(() => {
    return clips.map(clip => ({
      sourceUrl: clip.sourceUrl,
      assetType: clip.assetType as 'image' | 'video',
      durationSeconds: clip.duration / MICROSECONDS_PER_SECOND,
    }));
  }, [clips]);
  
  // ========== 拖拽处理 ==========
  
  // 通过 Video 元素探测视频真实时长
  const probeVideoDuration = useCallback((url: string): Promise<number | null> => {
    return new Promise((resolve) => {
      const video = document.createElement('video');
      video.preload = 'metadata';
      const timeout = setTimeout(() => {
        video.remove();
        resolve(null);
      }, 5000);
      video.onloadedmetadata = () => {
        clearTimeout(timeout);
        const dur = video.duration;
        video.remove();
        resolve(dur && isFinite(dur) ? dur : null);
      };
      video.onerror = () => {
        clearTimeout(timeout);
        video.remove();
        resolve(null);
      };
      video.src = url;
    });
  }, []);

  const handleDropAsset = useCallback(async (data: any, insertIndex?: number) => {
    let assetData: ImportAssetData;
    
    if (data.shot) {
      const { shot, type } = data;
      let duration = shot.defaultDuration;
      
      // 视频素材：如果没有真实时长或使用了默认值，尝试探测
      if (type === 'video' && shot.videoUrl) {
        const probedDuration = await probeVideoDuration(shot.videoUrl);
        if (probedDuration) {
          duration = probedDuration;
        }
      }
      
      assetData = {
        assetId: `${shot.shotId}-${type}`,
        assetType: type,
        thumbnailUrl: shot.imageUrl || '',
        sourceUrl: type === 'video' ? (shot.videoUrl || '') : (shot.imageUrl || ''),
        filePath: shot.filePath,
        shotId: shot.shotId,
        sceneId: shot.sceneId,
        shotNumber: shot.shotNumber,
        duration,
      };
    } else {
      let duration = data.duration;
      
      // 视频素材：如果没有真实时长，尝试探测
      if (data.assetType === 'video' && data.sourceUrl && !duration) {
        const probedDuration = await probeVideoDuration(data.sourceUrl);
        if (probedDuration) {
          duration = probedDuration;
        }
      }
      
      assetData = {
        assetId: data.assetId,
        assetType: data.assetType,
        thumbnailUrl: data.thumbnailUrl || '',
        sourceUrl: data.sourceUrl || '',
        filePath: data.filePath,
        shotId: data.shotId,
        sceneId: data.sceneId,
        shotNumber: data.shotNumber,
        duration,
        hasAudio: data.hasAudio,
      };
    }

    addClip(assetData, insertIndex);
    setPreviewMode('timeline');
  }, [addClip, probeVideoDuration]);
  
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
    selectClip(null);
    setPreviewMode('asset');
  }, [selectClip]);
  
  // ========== 片段选择处理 ==========
  
  const handleClipSelect = useCallback((clipId: string | null) => {
    selectClip(clipId);
    
    if (clipId) {
      setSelectedAsset(null);
      setPreviewMode('timeline');
    }
  }, [selectClip]);
  
  // ========== 轨道区域点击处理 ==========
  
  const handleTrackAreaClick = useCallback(() => {
    setSelectedAsset(null);
    setPreviewMode('timeline');
  }, []);
  
  // ========== 播放控制 ==========
  
  const handlePlay = useCallback(() => {
    play();
  }, [play]);
  
  const handlePause = useCallback(() => {
    pause();
  }, [pause]);
  
  const handleExport = useCallback(() => {
    setShowExportVideoModal(true);
  }, []);
  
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
      
      // Ctrl/Cmd+A：全选
      if ((e.metaKey || e.ctrlKey) && e.key === 'a') {
        e.preventDefault();
        selectAllClips();
        return;
      }
      
      // Delete/Backspace：删除所有选中片段
      if (e.key === 'Delete' || e.key === 'Backspace') {
        e.preventDefault();
        removeSelectedClips();
      }
      
      if (e.key === ' ') {
        e.preventDefault();
        if (isPlaying) {
          handlePause();
        } else {
          handlePlay();
        }
      }
    };
    
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [undo, redo, removeSelectedClips, selectAllClips, isPlaying, handlePlay, handlePause]);
  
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
        
        {/* 中间：预览区 - 使用 Canvas 播放器 */}
        <div className="flex-1 min-w-0 min-h-[300px] overflow-hidden flex flex-col">
          <CanvasPlayer selectedAsset={selectedAsset} />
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
              onClick={handleExport}
              disabled={clips.length === 0}
              className="w-full py-2 rounded-lg bg-violet-500/20 text-violet-400 text-xs font-medium
                       hover:bg-violet-500/30 transition-colors
                       disabled:opacity-50 disabled:cursor-not-allowed"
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
          currentTime={millisecondsToMicroseconds(currentTimeMs)}
          isPlaying={isPlaying}
          selectedClipId={selectedClipId}
          selectedClipIds={selectedClipIds}
          canUndo={canUndo}
          canRedo={canRedo}
          onClipSelect={handleClipSelect}
          onToggleClipSelection={toggleClipSelection}
          onRangeSelectClip={selectClipRange}
          onSelectAllClips={selectAllClips}
          onSeek={(timeMicros) => {
            const timeMs = microsecondsToMilliseconds(timeMicros);
            seek(timeMs);
          }}
          onPlay={handlePlay}
          onPause={handlePause}
          onDeleteClip={removeSelectedClips}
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
      
      {/* 直接导出视频弹窗 */}
      <ExportVideoModal
        isOpen={showExportVideoModal}
        onClose={() => setShowExportVideoModal(false)}
        projectId={analysisId || ''}
        clips={exportClipsData}
        totalDurationMs={microsecondsToMilliseconds(duration)}
      />
    </div>
  );
}
