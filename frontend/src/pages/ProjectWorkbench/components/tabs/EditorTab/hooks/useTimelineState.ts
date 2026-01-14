/**
 * 轨道状态管理 Hook
 * 
 * 负责：
 * - 轨道初始化（根据分镜头素材）
 * - 片段管理（添加/删除/移动）
 * - 播放头控制
 * - 缩放与滚动
 */
import { useState, useCallback, useMemo, useEffect, useRef } from 'react';
import {
  MICROSECONDS_PER_SECOND,
  DEFAULT_IMAGE_DURATION,
  DEFAULT_VIDEO_DURATION,
  BUFFER_DURATION,
  MIN_TIMELINE_DURATION,
  secondsToMicroseconds,
  findSnapPoint,
  calculateSnapThreshold,
} from '../utils/timeUtils';

// ========== 类型定义 ==========

export interface TimelineClip {
  id: string;
  assetId: string;
  assetType: 'image' | 'video';
  startTime: number;      // 微秒
  duration: number;       // 微秒
  thumbnailUrl: string;
  sourceUrl: string;
  // 元数据
  shotId: number;
  sceneId: number;
  shotNumber: number;
}

export interface TimelineState {
  clips: TimelineClip[];
  currentTime: number;           // 微秒
  totalDuration: number;         // 微秒
  zoom: number;                  // 0.25 ~ 4
  scrollX: number;               // 像素
  selectedClipId: string | null;
  isPlaying: boolean;
}

// 资源数据类型（从后端接口返回）
export interface ShotAssetData {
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
}

// ========== 常量 ==========

const BASE_PIXELS_PER_SECOND = 100; // 基础每秒像素数
const MIN_ZOOM = 0.25;
const MAX_ZOOM = 4;
const ZOOM_STEP = 0.25;

// ========== 工具函数 ==========

function generateClipId(): string {
  return `clip-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}

// ========== Hook ==========

export function useTimelineState(shotAssets: ShotAssetData[] = []) {
  // 状态
  const [clips, setClips] = useState<TimelineClip[]>([]);
  const [currentTime, setCurrentTime] = useState(0);
  const [zoom, setZoom] = useState(1);
  const [scrollX, setScrollX] = useState(0);
  const [selectedClipId, setSelectedClipId] = useState<string | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  
  // 容器引用（用于计算视口宽度）
  const containerRef = useRef<HTMLDivElement>(null);
  const [containerWidth, setContainerWidth] = useState(800);
  
  // 计算每秒像素数
  const pixelsPerSecond = useMemo(() => {
    return BASE_PIXELS_PER_SECOND * zoom;
  }, [zoom]);
  
  // 计算总时长
  const totalDuration = useMemo(() => {
    if (clips.length === 0) {
      return MIN_TIMELINE_DURATION;
    }
    
    // 找到最后一个片段的结束时间
    const maxEndTime = clips.reduce((max, clip) => {
      const endTime = clip.startTime + clip.duration;
      return Math.max(max, endTime);
    }, 0);
    
    // 添加缓冲区，确保不小于最小时长
    return Math.max(maxEndTime + BUFFER_DURATION, MIN_TIMELINE_DURATION);
  }, [clips]);
  
  // 计算内容总宽度（像素）
  const contentWidth = useMemo(() => {
    const seconds = totalDuration / MICROSECONDS_PER_SECOND;
    return seconds * pixelsPerSecond;
  }, [totalDuration, pixelsPerSecond]);
  
  // 计算最大滚动位置
  const maxScrollX = useMemo(() => {
    return Math.max(0, contentWidth - containerWidth);
  }, [contentWidth, containerWidth]);
  
  // 获取所有磁吸点
  const snapPoints = useMemo(() => {
    const points: number[] = [0]; // 始终包含 0
    
    clips.forEach(clip => {
      points.push(clip.startTime);
      points.push(clip.startTime + clip.duration);
    });
    
    // 添加整秒点
    for (let t = 0; t <= totalDuration; t += MICROSECONDS_PER_SECOND) {
      if (!points.includes(t)) {
        points.push(t);
      }
    }
    
    return points.sort((a, b) => a - b);
  }, [clips, totalDuration]);
  
  // ========== 初始化轨道 ==========
  
  const initializeTimeline = useCallback(() => {
    if (shotAssets.length === 0) {
      setClips([]);
      return;
    }
    
    // 按镜头分组，收集每个镜头的所有 is_current 素材
    const shotAssetsMap = new Map<number, { videos: ShotAssetData[]; images: ShotAssetData[]; meta: { scene_id: number; shot_number: number } }>();
    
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
    
    // 每个镜头选择最佳素材：优先视频（且优先有真实时长的），其次图片
    const selectedAssets: ShotAssetData[] = [];
    
    shotAssetsMap.forEach((group, shotId) => {
      let selected: ShotAssetData | null = null;
      
      if (group.videos.length > 0) {
        // 优先选择有真实时长的视频
        const videoWithDuration = group.videos.find(v => v.duration_seconds && v.duration_seconds > 0);
        selected = videoWithDuration || group.videos[0];
      } else if (group.images.length > 0) {
        // 没有视频则选择图片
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
    
    // 生成片段，磁吸拼接
    let currentStartTime = 0;
    const newClips: TimelineClip[] = [];
    
    selectedAssets.forEach(asset => {
      // 计算时长：视频使用真实时长，图片固定5秒
      let duration: number;
      
      if (asset.asset_type === 'video') {
        if (asset.duration_seconds && asset.duration_seconds > 0) {
          duration = secondsToMicroseconds(asset.duration_seconds);
        } else {
          duration = DEFAULT_VIDEO_DURATION;
        }
      } else {
        duration = DEFAULT_IMAGE_DURATION;
      }
      
      const clip: TimelineClip = {
        id: generateClipId(),
        assetId: asset.asset_id,
        assetType: asset.asset_type,
        startTime: currentStartTime,
        duration,
        thumbnailUrl: asset.thumbnail_url || asset.file_url || '',
        sourceUrl: asset.file_url || asset.file_path || '',
        shotId: asset.shot_id,
        sceneId: asset.scene_id,
        shotNumber: asset.shot_number,
      };
      
      newClips.push(clip);
      currentStartTime += duration; // 磁吸拼接
    });
    
    setClips(newClips);
    setCurrentTime(0);
    setScrollX(0);
    setSelectedClipId(null);
  }, [shotAssets]);
  
  // 首次加载或素材变化时初始化
  useEffect(() => {
    initializeTimeline();
  }, [initializeTimeline]);
  
  // 监听容器尺寸变化
  useEffect(() => {
    if (!containerRef.current) return;
    
    const observer = new ResizeObserver(entries => {
      for (const entry of entries) {
        setContainerWidth(entry.contentRect.width);
      }
    });
    
    observer.observe(containerRef.current);
    return () => observer.disconnect();
  }, []);
  
  // ========== 播放头控制 ==========
  
  const seekTo = useCallback((time: number, enableSnap = false) => {
    let targetTime = Math.max(0, Math.min(time, totalDuration));
    
    if (enableSnap) {
      const threshold = calculateSnapThreshold(pixelsPerSecond);
      const snapPoint = findSnapPoint(targetTime, snapPoints, threshold);
      if (snapPoint !== null) {
        targetTime = snapPoint;
      }
    }
    
    setCurrentTime(targetTime);
  }, [totalDuration, pixelsPerSecond, snapPoints]);
  
  const play = useCallback(() => setIsPlaying(true), []);
  const pause = useCallback(() => setIsPlaying(false), []);
  const togglePlay = useCallback(() => setIsPlaying(prev => !prev), []);
  
  // ========== 缩放控制 ==========
  
  const zoomIn = useCallback(() => {
    setZoom(prev => Math.min(prev + ZOOM_STEP, MAX_ZOOM));
  }, []);
  
  const zoomOut = useCallback(() => {
    setZoom(prev => Math.max(prev - ZOOM_STEP, MIN_ZOOM));
  }, []);
  
  const setZoomLevel = useCallback((level: number) => {
    setZoom(Math.max(MIN_ZOOM, Math.min(level, MAX_ZOOM)));
  }, []);
  
  // ========== 滚动控制 ==========
  
  const scrollTo = useCallback((x: number) => {
    setScrollX(Math.max(0, Math.min(x, maxScrollX)));
  }, [maxScrollX]);
  
  const scrollToTime = useCallback((time: number) => {
    const x = (time / MICROSECONDS_PER_SECOND) * pixelsPerSecond - containerWidth / 2;
    scrollTo(x);
  }, [pixelsPerSecond, containerWidth, scrollTo]);
  
  // ========== 片段操作 ==========
  
  const selectClip = useCallback((clipId: string | null) => {
    setSelectedClipId(clipId);
  }, []);
  
  const deleteClip = useCallback((clipId: string) => {
    setClips(prev => prev.filter(c => c.id !== clipId));
    if (selectedClipId === clipId) {
      setSelectedClipId(null);
    }
  }, [selectedClipId]);
  
  const deleteSelectedClip = useCallback(() => {
    if (selectedClipId) {
      deleteClip(selectedClipId);
    }
  }, [selectedClipId, deleteClip]);
  
  const moveClip = useCallback((clipId: string, newStartTime: number, enableSnap = true) => {
    let targetTime = Math.max(0, newStartTime);
    
    if (enableSnap) {
      const threshold = calculateSnapThreshold(pixelsPerSecond);
      // 排除自己的边界点
      const otherSnapPoints = snapPoints.filter(p => {
        const clip = clips.find(c => c.id === clipId);
        if (!clip) return true;
        return p !== clip.startTime && p !== clip.startTime + clip.duration;
      });
      const snapPoint = findSnapPoint(targetTime, otherSnapPoints, threshold);
      if (snapPoint !== null) {
        targetTime = snapPoint;
      }
    }
    
    setClips(prev => prev.map(clip => 
      clip.id === clipId ? { ...clip, startTime: targetTime } : clip
    ));
  }, [pixelsPerSecond, snapPoints, clips]);
  
  const addClip = useCallback((asset: ShotAssetData) => {
    if (!asset.file_url && !asset.file_path) return;
    
    // 找到最后一个片段的结束位置
    const lastEndTime = clips.reduce((max, clip) => {
      return Math.max(max, clip.startTime + clip.duration);
    }, 0);
    
    // 计算时长
    let duration: number;
    if (asset.asset_type === 'video' && asset.duration_seconds) {
      duration = secondsToMicroseconds(asset.duration_seconds);
    } else if (asset.asset_type === 'video') {
      duration = DEFAULT_VIDEO_DURATION;
    } else {
      duration = DEFAULT_IMAGE_DURATION;
    }
    
    const newClip: TimelineClip = {
      id: generateClipId(),
      assetId: asset.asset_id,
      assetType: asset.asset_type,
      startTime: lastEndTime,
      duration,
      thumbnailUrl: asset.thumbnail_url || asset.file_url || '',
      sourceUrl: asset.file_url || asset.file_path || '',
      shotId: asset.shot_id,
      sceneId: asset.scene_id,
      shotNumber: asset.shot_number,
    };
    
    setClips(prev => [...prev, newClip]);
  }, [clips]);
  
  // 分割片段（在当前时间点）
  const splitClipAtCurrentTime = useCallback(() => {
    // 找到当前时间点所在的片段
    const clipToSplit = clips.find(clip => 
      currentTime > clip.startTime && currentTime < clip.startTime + clip.duration
    );
    
    if (!clipToSplit) return;
    
    const splitPoint = currentTime - clipToSplit.startTime;
    
    // 创建两个新片段
    const firstHalf: TimelineClip = {
      ...clipToSplit,
      id: generateClipId(),
      duration: splitPoint,
    };
    
    const secondHalf: TimelineClip = {
      ...clipToSplit,
      id: generateClipId(),
      startTime: currentTime,
      duration: clipToSplit.duration - splitPoint,
    };
    
    setClips(prev => {
      const newClips = prev.filter(c => c.id !== clipToSplit.id);
      newClips.push(firstHalf, secondHalf);
      return newClips.sort((a, b) => a.startTime - b.startTime);
    });
  }, [clips, currentTime]);
  
  // ========== 返回 ==========
  
  return {
    // 状态
    clips,
    currentTime,
    totalDuration,
    zoom,
    scrollX,
    selectedClipId,
    isPlaying,
    containerRef,
    containerWidth,
    pixelsPerSecond,
    contentWidth,
    maxScrollX,
    snapPoints,
    
    // 初始化
    initializeTimeline,
    
    // 播放控制
    seekTo,
    play,
    pause,
    togglePlay,
    
    // 缩放
    zoomIn,
    zoomOut,
    setZoomLevel,
    
    // 滚动
    scrollTo,
    scrollToTime,
    
    // 片段操作
    selectClip,
    deleteClip,
    deleteSelectedClip,
    moveClip,
    addClip,
    splitClipAtCurrentTime,
    
    // 设置器
    setClips,
    setCurrentTime,
  };
}

export type UseTimelineStateReturn = ReturnType<typeof useTimelineState>;
