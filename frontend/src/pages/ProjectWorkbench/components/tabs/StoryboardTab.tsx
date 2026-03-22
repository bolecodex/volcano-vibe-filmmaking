/**
 * StoryboardTab - 分镜头列表 Tab 组件
 * 
 * 两栏布局：
 * - 中间：图片预览
 * - 右侧：镜头详情
 * - 底部：场景折叠列表（推拉门效果）
 */
import React, { useState, useCallback, useRef, useEffect } from 'react';
import ReactDOM from 'react-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Loader2,
  Film,
  ChevronLeft,
  ChevronRight,
  Image as ImageIcon,
  Check,
  Star,
  Trash2,
  Download,
  RefreshCcw,
  Wand2,
  FolderOpen,
  Play,
  MessageCircle,
  ChevronDown,
  Settings,
  XCircle,
  Video,
  Clock,
  Sparkles,
  Volume2,
  VolumeX,
  Save,
  PlusCircle,
  Plus,
  X,
} from 'lucide-react';
import { api } from '@/services/api';
import { useNotificationContext } from '@/contexts/NotificationContext';
import { SSE_EVENTS, type AssetGeneratedPayload, type AssetFailedPayload } from '@/constants/sseEvents';
import type {
  StoryboardSceneDetail,
  StoryboardShotDetail,
  CharacterWithImages,
  SceneWithImages,
  ShotReferencesData,
} from '@/types/novelAnalyzer';
import BatchGenerateModal, { type BatchGenerateStatus } from '@/components/BatchGenerateModal';
import { ShotImageSelector, type ShotImageItem } from '@/components/ShotImageSelector';
import ConfirmModal from '@/components/ConfirmModal';
import ShotMediaVersionThumbnails, { type MediaVersionItem } from '@/components/ShotMediaVersionThumbnails';

// 模型信息类型（扩展支持动态参数）
interface ModelInfo {
  model_id: string;
  model_name: string;
  provider_id: string;
  provider_name: string;
  media_type?: string;
  quality_tier?: string;
  is_default?: boolean;
  // 模式支持
  supported_modes?: string[];
  supports_modes?: string[]; // 兼容旧字段
  // 时长参数
  supported_durations?: string[];
  default_duration?: string;
  // 分辨率参数
  supported_resolutions?: string[];
  default_resolution?: string;
  // Sora2/Veo 专用参数
  supported_orientations?: string[];
  supported_qualities?: string[];
  default_quality?: string;
  // 比例参数
  supported_aspect_ratios?: string[];
  default_aspect_ratio?: string;
  // 音频支持
  supports_audio?: boolean;
  default_generate_audio?: boolean;
  // 其他参数
  supports_end_frame?: boolean;
  supports_camera_fixed?: boolean;
  supports_seed?: boolean;
  supports_safety_checker?: boolean;
  // 参考图数量（R2V 模式）
  min_reference_images?: number;
  max_reference_images?: number;
  // Seedance 2.0 多模态
  max_ref_images?: number;
  max_ref_videos?: number;
  max_ref_audios?: number;
  supported_features?: string[];
}

// 视频素材类型
interface VideoAsset {
  id: string;
  url: string | null;
  path: string | null;
  status: 'pending' | 'generating' | 'completed' | 'failed';
  created_at?: string;
  duration?: number;
  model_id?: string;
}

import { getImageUrl } from '@/utils/imageUrl';

// 获取可显示的图片 URL（使用统一的 getImageUrl 工具函数）
const getDisplayImageUrl = (imagePath?: string | null, imageUrl?: string | null): string | null => {
  return getImageUrl(imageUrl, imagePath);
};

// 刷新范围类型
type RefreshScope = 'characters' | 'props' | 'scenes' | 'storyboard' | 'all';

interface StoryboardTabProps {
  analysisId: string | null;
  scenes: StoryboardSceneDetail[];
  setScenes: React.Dispatch<React.SetStateAction<StoryboardSceneDetail[]>>;
  characters: CharacterWithImages[];
  projectScenes: SceneWithImages[];
  isLoading: boolean;
  onRefresh: (scope?: RefreshScope) => void;
  onFocusShot?: (shot: { id: number; name: string } | null) => void;  // 聚焦镜头回调
}

export default function StoryboardTab({
  analysisId,
  scenes,
  setScenes,
  characters,
  projectScenes,
  isLoading,
  onRefresh,
  onFocusShot,
}: StoryboardTabProps) {
  // 当前选中的镜头
  const [selectedShot, setSelectedShot] = useState<{
    scene: StoryboardSceneDetail;
    shot: StoryboardShotDetail;
  } | null>(null);
  
  // 当前聚焦的镜头 ID（用于高亮显示）
  const [focusedShotId, setFocusedShotId] = useState<number | null>(null);

  // 右侧面板 Tab
  const [rightPanelTab, setRightPanelTab] = useState<'detail' | 'history'>('detail');

  // 批量生成状态
  const [isBatchGenerating, setIsBatchGenerating] = useState(false);

  // 正在生成的镜头 ID 集合
  const [generatingShotIds, setGeneratingShotIds] = useState<Set<number>>(new Set());

  // 弹窗状态
  const [showModal, setShowModal] = useState(false);
  const [modalStatus, setModalStatus] = useState<BatchGenerateStatus>('submitting');
  const [modalMessage, setModalMessage] = useState('');

  // ========== 图片/视频版本列表状态 ==========
  // 图片版本列表
  const [imageVersions, setImageVersions] = useState<MediaVersionItem[]>([]);
  // 视频版本列表
  const [videoVersions, setVideoVersions] = useState<MediaVersionItem[]>([]);
  // 当前选中查看的图片版本 asset_id（null = 当前版本）
  const [selectedImageAssetId, setSelectedImageAssetId] = useState<string | null>(null);
  // 当前选中查看的视频版本 asset_id
  const [selectedVideoAssetId, setSelectedVideoAssetId] = useState<string | null>(null);
  // 版本列表加载状态
  const [isLoadingVersions, setIsLoadingVersions] = useState(false);
  // 文件上传状态
  const [isUploading, setIsUploading] = useState(false);

  // 版本缩略图滚动容器 refs
  const imageVersionsScrollRef = useRef<HTMLDivElement>(null);
  const videoVersionsScrollRef = useRef<HTMLDivElement>(null);

  // 底部镜头列表滚动容器引用
  const shotsScrollContainerRef = useRef<HTMLDivElement>(null);
  const [shotsScrollState, setShotsScrollState] = useState({ scrollLeft: 0, scrollWidth: 0, clientWidth: 0 });
  const [isShotsScrollbarDragging, setIsShotsScrollbarDragging] = useState(false);
  const shotsScrollbarDragRef = useRef<{ startX: number; startScrollLeft: number } | null>(null);

  // 记录上一次的 shot id，用于判断是否需要重新加载数据
  const prevShotIdRef = useRef<number | null>(null);

  // 简单图片放大弹窗状态
  const [zoomImageUrl, setZoomImageUrl] = useState<string | null>(null);

  // SSE 通知订阅
  const { subscribe } = useNotificationContext();

  // ========== localStorage 持久化 key ==========
  const STORAGE_KEYS = {
    IMAGE_MODEL: 'storyboard_global_image_model',
    VIDEO_MODEL: 'storyboard_global_video_model',
    VIDEO_DURATION: 'storyboard_global_video_duration',
    VIDEO_RESOLUTION: 'storyboard_global_video_resolution',
    VIDEO_QUALITY: 'storyboard_global_video_quality',
    VIDEO_ORIENTATION: 'storyboard_global_video_orientation',
    GENERATE_AUDIO: 'storyboard_global_generate_audio',
    IMAGE_ASPECT_RATIO: 'storyboard_global_image_aspect_ratio',
    IMAGE_SIZE: 'storyboard_global_image_size',
    WEB_SEARCH: 'storyboard_global_web_search',
  };

  // 图片模型列表和选择状态（从 localStorage 读取，默认 seedream-5.0）
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [selectedModel, setSelectedModel] = useState<string>(() => {
    return localStorage.getItem(STORAGE_KEYS.IMAGE_MODEL) || 'seedream-5.0';
  });
  const [isLoadingModels, setIsLoadingModels] = useState(false);
  const [showModelDropdown, setShowModelDropdown] = useState(false);
  const modelDropdownRef = useRef<HTMLDivElement>(null);

  // 视频模型列表和选择状态（从 localStorage 读取，默认 seedance-2.0）
  const [videoModels, setVideoModels] = useState<ModelInfo[]>([]);
  const [selectedVideoModel, setSelectedVideoModel] = useState<string>(() => {
    return localStorage.getItem(STORAGE_KEYS.VIDEO_MODEL) || 'seedance-2.0';
  });
  const [isLoadingVideoModels, setIsLoadingVideoModels] = useState(false);
  const [showVideoModelDropdown, setShowVideoModelDropdown] = useState(false);
  const videoModelDropdownRef = useRef<HTMLDivElement>(null);

  // 视频生成参数（从 localStorage 读取）
  const [videoDuration, setVideoDuration] = useState<string>(() => {
    return localStorage.getItem(STORAGE_KEYS.VIDEO_DURATION) || '10';
  });
  const [videoResolution, setVideoResolution] = useState<string>(() => {
    return localStorage.getItem(STORAGE_KEYS.VIDEO_RESOLUTION) || '720p';
  });
  const [generateAudio, setGenerateAudio] = useState<boolean>(() => {
    const saved = localStorage.getItem(STORAGE_KEYS.GENERATE_AUDIO);
    return saved !== null ? saved === 'true' : true;
  });

  // Sora2/Veo 专用参数（从 localStorage 读取）
  const [videoOrientation, setVideoOrientation] = useState<'portrait' | 'landscape'>(() => {
    const saved = localStorage.getItem(STORAGE_KEYS.VIDEO_ORIENTATION);
    return (saved === 'landscape' || saved === 'portrait') ? saved : 'portrait';
  });
  const [videoQuality, setVideoQuality] = useState<string>(() => {
    return localStorage.getItem(STORAGE_KEYS.VIDEO_QUALITY) || 'sd';
  });

  // Seedance 2.0 专用参数
  const [webSearch, setWebSearch] = useState<boolean>(() => {
    const saved = localStorage.getItem(STORAGE_KEYS.WEB_SEARCH);
    return saved === 'true';
  });

  // 视频生成状态
  const [isUpdating, setIsUpdating] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [isCreating, setIsCreating] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [generatingVideoShotIds, setGeneratingVideoShotIds] = useState<Set<number>>(new Set());

  // 媒体类型切换（图片/视频）
  const [mediaTypeTab, setMediaTypeTab] = useState<'image' | 'video'>('image');

  // 可编辑提示词状态
  const [editedImagePrompt, setEditedImagePrompt] = useState<string>('');
  const [editedVideoPrompt, setEditedVideoPrompt] = useState<string>('');

  // 单个分镜的本地模型设置（不影响全局设置，切换分镜时重置）
  const [shotLocalModel, setShotLocalModel] = useState<string | null>(null);
  const [shotLocalVideoModel, setShotLocalVideoModel] = useState<string | null>(null);

  // 单个分镜的本地参数设置（不影响全局设置，切换分镜时重置为 null）
  const [shotLocalDuration, setShotLocalDuration] = useState<string | null>(null);
  const [shotLocalResolution, setShotLocalResolution] = useState<string | null>(null);
  const [shotLocalQuality, setShotLocalQuality] = useState<string | null>(null);
  const [shotLocalOrientation, setShotLocalOrientation] = useState<'portrait' | 'landscape' | null>(null);
  const [shotLocalAspectRatio, setShotLocalAspectRatio] = useState<string | null>(null);
  const [shotLocalSize, setShotLocalSize] = useState<string | null>(null);
  
  // 视频生成：是否使用参考图（用户可选择不使用，切换为纯文生视频模式）
  const [useVideoReferenceImage, setUseVideoReferenceImage] = useState<boolean>(true);
  // 视频生成：是否使用首帧（用户可选择删除）
  const [useVideoStartFrame, setUseVideoStartFrame] = useState<boolean>(true);
  // 视频生成：是否使用尾帧
  const [useVideoEndFrame, setUseVideoEndFrame] = useState<boolean>(false);
  
  // ⭐ 参考图片通用数据结构
  interface RefImageData {
    path: string | null;
    url: string | null;
    shotId?: number;      // 来源分镜 ID
    assetId?: string;     // 来源版本 ID
    label?: string;       // 来源标签（如 "S1-镜头2"）
  }
  
  // ⭐ 首帧图片状态（用户删除默认图片后选择的自定义图片）
  const [startFrameImage, setStartFrameImage] = useState<RefImageData | null>(null);
  
  // ⭐ 尾帧图片状态
  const [endFrameImage, setEndFrameImage] = useState<RefImageData | null>(null);
  
  // ⭐ 单图参考图片状态（用于 i2v 模式，用户删除默认图片后选择的自定义图片）
  const [singleRefImage, setSingleRefImage] = useState<RefImageData | null>(null);
  
  // ⭐ 图片选择悬浮窗状态
  type ImageSelectorType = 'startFrame' | 'endFrame' | 'singleRef' | 'r2v' | null;
  const [showImageSelector, setShowImageSelector] = useState<ImageSelectorType>(null);
  
  // R2V 多图参考状态（简化版：直接存储图片引用）
  interface R2VReference {
    id: string;
    shotId?: number;
    assetId?: string;
    label: string;        // 显示标签
    path: string | null;
    url: string | null;
    isCurrentFrame?: boolean;  // 是否为当前帧
  }
  const [r2vReferences, setR2vReferences] = useState<R2VReference[]>([]);
  // R2V 模式：是否使用当前帧作为参考（默认 true，用户删除后变为 false）
  const [r2vUseCurrentFrame, setR2vUseCurrentFrame] = useState<boolean>(true);

  // 批量生成下拉菜单状态
  const [showBatchMenu, setShowBatchMenu] = useState(false);
  const batchMenuRef = useRef<HTMLDivElement>(null);
  
  // ⭐ 首帧/尾帧/单图参考按钮引用（用于定位悬浮窗）
  const startFrameButtonRef = useRef<HTMLDivElement>(null);
  const endFrameButtonRef = useRef<HTMLDivElement>(null);
  const singleRefButtonRef = useRef<HTMLDivElement>(null);
  const r2vAddButtonRef = useRef<HTMLDivElement>(null);

  // 尺寸设置
  const [selectedSize, setSelectedSize] = useState<'2K' | '4K'>('2K');
  const [selectedAspectRatio, setSelectedAspectRatio] = useState<'16:9' | '9:16' | '1:1' | '4:3' | '3:4'>('16:9');
  const [showSizeDropdown, setShowSizeDropdown] = useState(false);

  // 生成倍数选择器状态（单个生成和批量生成分开控制）
  const [singleMultiplier, setSingleMultiplier] = useState<number>(1);  // 单个分镜的倍数
  const [batchMultiplier, setBatchMultiplier] = useState<number>(1);    // 批量生成的倍数
  const [showSingleMultiplierDropdown, setShowSingleMultiplierDropdown] = useState(false);
  const [showBatchMultiplierDropdown, setShowBatchMultiplierDropdown] = useState(false);
  const singleMultiplierDropdownRef = useRef<HTMLDivElement>(null);
  const batchMultiplierDropdownRef = useRef<HTMLDivElement>(null);
  
  // 批量生成确认弹窗
  const [showBatchConfirm, setShowBatchConfirm] = useState(false);
  const [pendingBatchType, setPendingBatchType] = useState<'image_pending' | 'image_all' | 'video_pending' | 'video_all' | null>(null);

  // 分镜卡片删除确认状态
  const [confirmDeleteShotId, setConfirmDeleteShotId] = useState<number | null>(null);
  const [deletingShotId, setDeletingShotId] = useState<number | null>(null);
  const sizeDropdownRef = useRef<HTMLDivElement>(null);

  // 上方工具栏专用设置下拉状态
  const [showTopImageSettings, setShowTopImageSettings] = useState(false);
  const [showTopVideoSettings, setShowTopVideoSettings] = useState(false);
  const topImageSettingsRef = useRef<HTMLDivElement>(null);
  const topVideoSettingsRef = useRef<HTMLDivElement>(null);

  // ========== 批量设置临时状态（保存前的草稿）==========
  const [tempImageSettings, setTempImageSettings] = useState<{
    model: string;
    aspectRatio: string;
    size: string;
  } | null>(null);
  
  const [tempVideoSettings, setTempVideoSettings] = useState<{
    model: string;
    duration: string;
    resolution: string;
    orientation: 'portrait' | 'landscape';
    quality: string;
    generateAudio: boolean;
  } | null>(null);

  // ========== 分镜关联元素参考图状态 ==========
  const [shotReferences, setShotReferences] = useState<ShotReferencesData | null>(null);
  const [isLoadingReferences, setIsLoadingReferences] = useState(false);
  
  // 用户可勾选启用/禁用某个参考图
  const [enabledReferenceIds, setEnabledReferenceIds] = useState<{
    characters: Set<number>;
    scenes: Set<number>;
    props: Set<number>;
  }>({ characters: new Set(), scenes: new Set(), props: new Set() });

  // 用户删除的参考图 ID（本次会话，切换分镜时重置）
  const [removedReferenceIds, setRemovedReferenceIds] = useState<{
    characters: Set<number>;
    scenes: Set<number>;
    props: Set<number>;
  }>({ characters: new Set(), scenes: new Set(), props: new Set() });

  // 添加关联元素的下拉菜单状态
  const [showAddReferenceDropdown, setShowAddReferenceDropdown] = useState<'characters' | 'props' | null>(null);
  const [isAddingReference, setIsAddingReference] = useState(false);
  const addReferenceDropdownRef = useRef<HTMLDivElement>(null);
  
  // 道具列表（用于添加关联）
  const [projectProps, setProjectProps] = useState<Array<{ id: number; name: string; image_path?: string; image_url?: string }>>([]);

  // 尺寸选项配置
  const sizeOptions: Array<{ value: '2K' | '4K'; label: string; description: string }> = [
    { value: '2K', label: '2K', description: '标准画质 (推荐)' },
    { value: '4K', label: '4K', description: '超高清画质' },
  ];

  const aspectRatioOptions: Array<{ value: '16:9' | '9:16' | '1:1' | '4:3' | '3:4'; label: string; icon: string }> = [
    { value: '16:9', label: '16:9', icon: '▬' },
    { value: '9:16', label: '9:16', icon: '▮' },
    { value: '1:1', label: '1:1', icon: '■' },
    { value: '4:3', label: '4:3', icon: '▭' },
    { value: '3:4', label: '3:4', icon: '▯' },
  ];

  // 视频分辨率标签转换（将尺寸转换为用户友好标签）
  const getResolutionLabel = (resolution: string): string => {
    // 解析尺寸格式，判断横屏/竖屏
    const match = resolution.match(/^(\d+)x(\d+)$/);
    if (match) {
      const width = parseInt(match[1]);
      const height = parseInt(match[2]);
      if (width > height) {
        return `横屏 ${resolution}`;
      } else if (height > width) {
        return `竖屏 ${resolution}`;
      } else {
        return `正方形 ${resolution}`;
      }
    }
    // 保持原有的 480p/720p/1080p 等格式
    return resolution;
  };

  // ========== 全局设置变更时保存到 localStorage ==========
  useEffect(() => {
    localStorage.setItem(STORAGE_KEYS.IMAGE_MODEL, selectedModel);
  }, [selectedModel]);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEYS.VIDEO_MODEL, selectedVideoModel);
  }, [selectedVideoModel]);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEYS.VIDEO_DURATION, videoDuration);
  }, [videoDuration]);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEYS.VIDEO_RESOLUTION, videoResolution);
  }, [videoResolution]);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEYS.VIDEO_QUALITY, videoQuality);
  }, [videoQuality]);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEYS.VIDEO_ORIENTATION, videoOrientation);
  }, [videoOrientation]);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEYS.GENERATE_AUDIO, String(generateAudio));
  }, [generateAudio]);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEYS.WEB_SEARCH, String(webSearch));
  }, [webSearch]);

  // ========== 加载图片模型列表 ==========
  useEffect(() => {
    const loadModels = async () => {
      setIsLoadingModels(true);
      try {
        const response = await api.getMediaModels('image');
        if (response.success && response.models) {
          setModels(response.models);
          // 如果有模型且当前选中的不在列表中，选中第一个
          if (response.models.length > 0) {
            const modelIds = response.models.map(m => m.model_id);
            if (!modelIds.includes(selectedModel)) {
              setSelectedModel(response.models[0].model_id);
            }
          }
        }
      } catch (err) {
        console.error('加载图片模型列表失败:', err);
      } finally {
        setIsLoadingModels(false);
      }
    };
    loadModels();
  }, []);

  // ========== 加载视频模型列表 ==========
  useEffect(() => {
    const loadVideoModels = async () => {
      setIsLoadingVideoModels(true);
      try {
        const response = await api.getMediaModels('video');
        if (response.success && response.models) {
          setVideoModels(response.models);
          // 如果有模型且当前选中的不在列表中，选中第一个
          if (response.models.length > 0) {
            const modelIds = response.models.map(m => m.model_id);
            if (!modelIds.includes(selectedVideoModel)) {
              setSelectedVideoModel(response.models[0].model_id);
            }
          }
        }
      } catch (err) {
        console.error('加载视频模型列表失败:', err);
      } finally {
        setIsLoadingVideoModels(false);
      }
    };
    loadVideoModels();
  }, []);

  // 点击外部关闭下拉菜单
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (modelDropdownRef.current && !modelDropdownRef.current.contains(event.target as Node)) {
        setShowModelDropdown(false);
      }
      if (sizeDropdownRef.current && !sizeDropdownRef.current.contains(event.target as Node)) {
        setShowSizeDropdown(false);
      }
      if (videoModelDropdownRef.current && !videoModelDropdownRef.current.contains(event.target as Node)) {
        setShowVideoModelDropdown(false);
      }
      if (batchMenuRef.current && !batchMenuRef.current.contains(event.target as Node)) {
        setShowBatchMenu(false);
      }
      if (singleMultiplierDropdownRef.current && !singleMultiplierDropdownRef.current.contains(event.target as Node)) {
        setShowSingleMultiplierDropdown(false);
      }
      if (batchMultiplierDropdownRef.current && !batchMultiplierDropdownRef.current.contains(event.target as Node)) {
        setShowBatchMultiplierDropdown(false);
      }
      // 上方工具栏设置下拉
      if (topImageSettingsRef.current && !topImageSettingsRef.current.contains(event.target as Node)) {
        setShowTopImageSettings(false);
      }
      if (topVideoSettingsRef.current && !topVideoSettingsRef.current.contains(event.target as Node)) {
        setShowTopVideoSettings(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // ========== SSE 订阅：监听素材生成完成事件 ==========
  useEffect(() => {
    // 订阅素材生成完成事件
    const unsubGenerated = subscribe(SSE_EVENTS.ASSET.GENERATED, (payload) => {
      const data = payload as AssetGeneratedPayload & {
        video_url?: string;
        video_path?: string;
        asset_type?: string;
      };
      const { entity_type, entity_id, asset_id, view_type, image_url, image_path, video_url, video_path, asset_type } = data;

      // 只处理分镜类型的事件
      if (entity_type === 'shot') {
        // 判断是视频还是图片
        const isVideo = asset_type === 'video' || view_type === 'video' || video_url || video_path;

        if (isVideo) {

          // 从视频生成中集合移除
          setGeneratingVideoShotIds((prev) => {
            const next = new Set(prev);
            next.delete(entity_id);
            return next;
          });

          // ⭐ 更新视频版本状态：优先按 asset_id 匹配，否则按最早创建的 generating 版本匹配
          setVideoVersions((prev) => {
            // 从 SSE data 中获取缩略图 URL
            const thumbnailUrl = (data as any).thumbnail_url || (data as any).thumbnail_small || null;
            
            // 先尝试按 asset_id 精确匹配
            if (asset_id && prev.some(v => v.asset_id === asset_id)) {
              return prev.map(v =>
                v.asset_id === asset_id
                  ? {
                      ...v,
                      status: 'completed' as const,
                      file_url: video_url || image_url || null,
                      file_path: video_path || image_path || null,
                      thumbnail_url: thumbnailUrl || v.thumbnail_url,
                      is_current: true,
                    }
                  : { ...v, is_current: false }
              );
            }
            
            // 如果没匹配到，查找最早创建的 generating 版本（按创建时间排序，避免多任务冲突）
            const generatingVersions = prev
              .filter(v => v.asset_id.startsWith('temp-') && (v.status === 'generating' || v.status === 'pending'))
              .sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime());
            
            if (generatingVersions.length > 0) {
              const targetVersion = generatingVersions[0]; // 更新最早创建的那个
              return prev.map(v =>
                v.asset_id === targetVersion.asset_id
                  ? {
                      ...v,
                      asset_id: asset_id || v.asset_id, // 更新为真实 asset_id
                      status: 'completed' as const,
                      file_url: video_url || image_url || null,
                      file_path: video_path || image_path || null,
                      thumbnail_url: thumbnailUrl,
                      is_current: true,
                    }
                  : { ...v, is_current: false }
              );
            }
            
            return prev;
          });

          // ⭐ 同步 is_current 到后端，确保刷新后仍然选中最新版本
          if (asset_id && analysisId) {
            api.setEntityAssetCurrent(analysisId, 'shot', entity_id, asset_id, 'video')
              .catch(err => console.warn('设置视频当前版本失败:', err));
          }

          // 更新本地状态
          setScenes((prev) => prev.map(scene => ({
            ...scene,
            shots: scene.shots.map(shot =>
              shot.id === entity_id
                ? {
                  ...shot,
                  video_path: video_path || shot.video_path,
                  video_url: video_url || shot.video_url,
                  video_status: 'completed' as const,
                }
                : shot
            ),
          })));

          // 同步更新 selectedShot（如果是当前选中的分镜）
          setSelectedShot((prev) => {
            if (prev && prev.shot.id === entity_id) {
              return {
                ...prev,
                shot: {
                  ...prev.shot,
                  video_path: video_path || prev.shot.video_path,
                  video_url: video_url || prev.shot.video_url,
                  video_status: 'completed' as const,
                },
              };
            }
            return prev;
          });
        } else {

          // 从生成中集合移除
          setGeneratingShotIds((prev) => {
            const next = new Set(prev);
            next.delete(entity_id);
            return next;
          });

          // ⭐ 更新图片版本状态：优先按 asset_id 匹配，否则按最早创建的 generating 版本匹配
          setImageVersions((prev) => {
            // 从 SSE data 中获取缩略图 URL
            const thumbnailUrl = (data as any).thumbnail_url || (data as any).thumbnail_small || null;
            
            // 先尝试按 asset_id 精确匹配
            if (asset_id && prev.some(v => v.asset_id === asset_id)) {
              return prev.map(v =>
                v.asset_id === asset_id
                  ? {
                      ...v,
                      status: 'completed' as const,
                      file_url: image_url || null,
                      file_path: image_path || null,
                      thumbnail_url: thumbnailUrl || v.thumbnail_url,
                      is_current: true,
                    }
                  : { ...v, is_current: false }
              );
            }
            
            // 如果没匹配到，查找最早创建的 generating 版本（按创建时间排序，避免多任务冲突）
            const generatingVersions = prev
              .filter(v => v.asset_id.startsWith('temp-') && (v.status === 'generating' || v.status === 'pending'))
              .sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime());
            
            if (generatingVersions.length > 0) {
              const targetVersion = generatingVersions[0]; // 更新最早创建的那个
              return prev.map(v =>
                v.asset_id === targetVersion.asset_id
                  ? {
                      ...v,
                      asset_id: asset_id || v.asset_id, // 更新为真实 asset_id
                      status: 'completed' as const,
                      file_url: image_url || null,
                      file_path: image_path || null,
                      thumbnail_url: thumbnailUrl,
                      is_current: true,
                    }
                  : { ...v, is_current: false }
              );
            }
            
            return prev;
          });

          // ⭐ 同步 is_current 到后端，确保刷新后仍然选中最新版本
          if (asset_id && analysisId) {
            api.setEntityAssetCurrent(analysisId, 'shot', entity_id, asset_id, 'image')
              .catch(err => console.warn('设置图片当前版本失败:', err));
          }

          // 直接更新本地状态，不调用 onRefresh 避免刷新其他 Tab 数据
          setScenes((prev) => prev.map(scene => ({
            ...scene,
            shots: scene.shots.map(shot =>
              shot.id === entity_id
                ? {
                  ...shot,
                  image_path: image_path || shot.image_path,
                  image_url: image_url || shot.image_url,
                  image_status: 'completed' as const,
                }
                : shot
            ),
          })));

          // 同步更新 selectedShot（如果是当前选中的分镜）
          setSelectedShot((prev) => {
            if (prev && prev.shot.id === entity_id) {
              return {
                ...prev,
                shot: {
                  ...prev.shot,
                  image_path: image_path || prev.shot.image_path,
                  image_url: image_url || prev.shot.image_url,
                  image_status: 'completed' as const,
                },
              };
            }
            return prev;
          });
        }
      }
    });

    // 订阅素材生成失败事件
    const unsubFailed = subscribe(SSE_EVENTS.ASSET.FAILED, (payload) => {
      const data = payload as AssetFailedPayload;
      const { entity_type, entity_id, asset_id, asset_type, error } = data;

      if (entity_type === 'shot') {
        const isVideo = asset_type === 'video';

        if (isVideo) {
          console.warn('❌ StoryboardTab: 分镜视频生成失败', entity_id, 'asset_id:', asset_id, error);

          // 从视频生成中集合移除
          setGeneratingVideoShotIds((prev) => {
            const next = new Set(prev);
            next.delete(entity_id);
            return next;
          });

          // ⭐ 更新视频版本状态为失败：优先按 asset_id 匹配，否则按最新 generating 版本匹配
          setVideoVersions((prev) => {
            // 先尝试按 asset_id 匹配
            let matchedById = asset_id && prev.some(v => v.asset_id === asset_id);
            // 如果没匹配到，查找最新的 generating 版本（临时 ID 情况）
            if (!matchedById) {
              const generatingVersion = prev.find(v => 
                v.asset_id.startsWith('temp-') && (v.status === 'generating' || v.status === 'pending')
              );
              if (generatingVersion) {
                return prev.map(v =>
                  v.asset_id === generatingVersion.asset_id
                    ? { ...v, status: 'failed' as const }
                    : v
                );
              }
            }
            // 按 asset_id 精确匹配更新
            if (asset_id) {
              return prev.map(v =>
                v.asset_id === asset_id
                  ? { ...v, status: 'failed' as const }
                  : v
              );
            }
            return prev;
          });

          // 更新视频状态为失败
          setScenes((prev) => prev.map(scene => ({
            ...scene,
            shots: scene.shots.map(shot =>
              shot.id === entity_id
                ? { ...shot, video_status: 'failed' as const }
                : shot
            ),
          })));

          // 同步更新 selectedShot
          setSelectedShot((prev) => {
            if (prev && prev.shot.id === entity_id) {
              return {
                ...prev,
                shot: { ...prev.shot, video_status: 'failed' as const },
              };
            }
            return prev;
          });
        } else {
          console.warn('❌ StoryboardTab: 分镜图片生成失败', entity_id, 'asset_id:', asset_id, error);

          // 从状态集合中移除
          setGeneratingShotIds((prev) => {
            const next = new Set(prev);
            next.delete(entity_id);
            return next;
          });

          // ⭐ 更新图片版本状态为失败：优先按 asset_id 匹配，否则按最新 generating 版本匹配
          setImageVersions((prev) => {
            // 先尝试按 asset_id 匹配
            let matchedById = asset_id && prev.some(v => v.asset_id === asset_id);
            // 如果没匹配到，查找最新的 generating 版本（临时 ID 情况）
            if (!matchedById) {
              const generatingVersion = prev.find(v => 
                v.asset_id.startsWith('temp-') && (v.status === 'generating' || v.status === 'pending')
              );
              if (generatingVersion) {
                return prev.map(v =>
                  v.asset_id === generatingVersion.asset_id
                    ? { ...v, status: 'failed' as const }
                    : v
                );
              }
            }
            // 按 asset_id 精确匹配更新
            if (asset_id) {
              return prev.map(v =>
                v.asset_id === asset_id
                  ? { ...v, status: 'failed' as const }
                  : v
              );
            }
            return prev;
          });

          // 更新状态为失败
          setScenes((prev) => prev.map(scene => ({
            ...scene,
            shots: scene.shots.map(shot =>
              shot.id === entity_id
                ? { ...shot, image_status: 'failed' as const }
                : shot
            ),
          })));

          // 同步更新 selectedShot
          setSelectedShot((prev) => {
            if (prev && prev.shot.id === entity_id) {
              return {
                ...prev,
                shot: { ...prev.shot, image_status: 'failed' as const },
              };
            }
            return prev;
          });
        }
      }
    });

    return () => {
      unsubGenerated();
      unsubFailed();
    };
  }, [subscribe, setScenes]);

  // 获取所有镜头扁平列表
  const allShots = scenes.flatMap((scene) =>
    scene.shots.map((shot) => ({ scene, shot }))
  );

  // 当前镜头索引
  const currentIndex = selectedShot
    ? allShots.findIndex(
      (item) =>
        item.scene.id === selectedShot.scene.id && item.shot.id === selectedShot.shot.id
    )
    : -1;

  // 待生成镜头数量（只计算从未生成过的，不包括正在等待/生成中的）
  const pendingShotsCount = scenes.reduce(
    (acc, scene) =>
      acc +
      scene.shots.filter(
        (s) => s.image_status === 'none' || !s.image_status
      ).length,
    0
  );

  // 批量统计数据
  const batchStats = {
    // 图片
    pendingImageCount: scenes.reduce((acc, scene) =>
      acc + scene.shots.filter(s => !s.image_path && !s.image_url).length, 0),
    totalShotCount: allShots.length,
    // 视频（需要先有图片才能生成视频）
    pendingVideoCount: scenes.reduce((acc, scene) =>
      acc + scene.shots.filter(s =>
        (s.image_path || s.image_url) && !s.video_path && !s.video_url
      ).length, 0),
    totalVideoCount: scenes.reduce((acc, scene) =>
      acc + scene.shots.filter(s => s.image_path || s.image_url).length, 0),
  };

  // 自动选择第一个镜头
  useEffect(() => {
    if (!selectedShot && scenes.length > 0 && scenes[0].shots.length > 0) {
      setSelectedShot({
        scene: scenes[0],
        shot: scenes[0].shots[0],
      });
    }
  }, [scenes, selectedShot]);

  // ========== 键盘导航：左右键切换镜头 ==========
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // 忽略输入框中的按键（避免干扰文本编辑）
      const target = e.target as HTMLElement;
      if (
        target.tagName === 'INPUT' ||
        target.tagName === 'TEXTAREA' ||
        target.isContentEditable
      ) {
        return;
      }

      // 计算当前镜头索引
      const index = selectedShot
        ? allShots.findIndex(
            (item) =>
              item.scene.id === selectedShot.scene.id && item.shot.id === selectedShot.shot.id
          )
        : -1;

      if (e.key === 'ArrowLeft') {
        // 切换到上一个镜头
        if (index > 0) {
          const prevItem = allShots[index - 1];
          setSelectedShot({ scene: prevItem.scene, shot: prevItem.shot });
        }
      } else if (e.key === 'ArrowRight') {
        // 切换到下一个镜头
        if (index < allShots.length - 1) {
          const nextItem = allShots[index + 1];
          setSelectedShot({ scene: nextItem.scene, shot: nextItem.shot });
        }
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [selectedShot, allShots]);

  // 当选中镜头变化时，加载版本列表并自动滚动，同步提示词到可编辑状态
  // 注意：只在 shot id 真正变化时才重新加载数据，避免仅更新 image_path/image_url 时触发刷新
  useEffect(() => {
    const currentShotId = selectedShot?.shot.id ?? null;
    const prevShotId = prevShotIdRef.current;
    
    // 判断是否切换了不同的镜头
    const isShotChanged = currentShotId !== prevShotId;
    
    if (selectedShot && analysisId) {
      // 只在切换镜头时才重新加载数据
      if (isShotChanged) {
        prevShotIdRef.current = currentShotId;
        loadShotVersions(mediaTypeTab);
        loadShotReferences();  // 加载关联元素参考图
        scrollToSelectedShot();
        // 同步提示词到可编辑状态
        setEditedImagePrompt(selectedShot.shot.image_prompt || '');
        setEditedVideoPrompt(selectedShot.shot.video_prompt || selectedShot.shot.image_prompt || '');
        // 重置版本选中状态
        setSelectedImageAssetId(null);
        setSelectedVideoAssetId(null);
        // ✅ 从 extra_data 读取分镜的模型配置（如果有的话）
        const extraData = selectedShot.shot.extra_data;
        setShotLocalModel(extraData?.image_model || null);
        setShotLocalVideoModel(extraData?.video_model || null);
        // 重置本地参数设置（切换分镜时恢复使用全局设置）
        setShotLocalDuration(null);
        setShotLocalResolution(null);
        setShotLocalQuality(null);
        setShotLocalOrientation(null);
        setShotLocalAspectRatio(null);
        setShotLocalSize(null);
        // 重置视频参考图设置
        setUseVideoReferenceImage(true);
        setUseVideoStartFrame(true);
        setStartFrameImage(null);  // ⭐ 重置首帧自定义图片
        setSingleRefImage(null);   // ⭐ 重置单图参考自定义图片
        
        // ⭐ 计算尾帧默认值：下一个分镜的当前选中图片
        const currentIndex = allShots.findIndex(
          item => item.scene.id === selectedShot.scene.id && item.shot.id === selectedShot.shot.id
        );
        if (currentIndex >= 0 && currentIndex < allShots.length - 1) {
          // 不是最后一个分镜，获取下一个分镜的图片
          const nextShotItem = allShots[currentIndex + 1];
          const nextShot = nextShotItem.shot;
          if (nextShot.image_path || nextShot.image_url) {
            setEndFrameImage({
              path: nextShot.image_path || null,
              url: nextShot.image_url || null,
              shotId: nextShot.id,
              label: `S${nextShotItem.scene.scene_id}-镜头${nextShot.shot_number}`,
            });
            setUseVideoEndFrame(true);
          } else {
            setEndFrameImage(null);
            setUseVideoEndFrame(false);
          }
        } else {
          // 最后一个分镜，不默认选中尾帧
          setEndFrameImage(null);
          setUseVideoEndFrame(false);
        }
        
        // 重置图片选择悬浮窗
        setShowImageSelector(null);
        // 重置 R2V 多图参考
        setR2vReferences([]);
        setR2vUseCurrentFrame(true);
      }
    } else {
      prevShotIdRef.current = null;
      // 清空关联元素数据和版本列表
      setShotReferences(null);
      setEnabledReferenceIds({ characters: new Set(), scenes: new Set(), props: new Set() });
      setImageVersions([]);
      setVideoVersions([]);
      setEndFrameImage(null);
      setShowImageSelector(null);
    }
  }, [selectedShot, analysisId, allShots]);

  // 切换 Tab 时加载对应的版本列表
  useEffect(() => {
    if (selectedShot && analysisId) {
      // 如果当前类型的版本列表为空，则加载
      if (mediaTypeTab === 'image' && imageVersions.length === 0) {
        loadShotVersions('image');
      } else if (mediaTypeTab === 'video' && videoVersions.length === 0) {
        loadShotVersions('video');
      }
    }
  }, [mediaTypeTab, selectedShot, analysisId]);

  // 加载分镜关联元素参考图
  const loadShotReferences = async () => {
    if (!selectedShot) {
      setShotReferences(null);
      return;
    }
    
    setIsLoadingReferences(true);
    try {
      const response = await api.getShotReferences(selectedShot.shot.id);
      if (response.success && response.references) {
        setShotReferences(response.references);
        // 默认启用所有有图片的参考元素
        setEnabledReferenceIds({
          characters: new Set(
            response.references.characters
              .filter(c => c.has_image)
              .map(c => c.id)
          ),
          scenes: new Set(
            response.references.scenes
              .filter(s => s.has_image)
              .map(s => s.id)
          ),
          props: new Set(
            response.references.props
              .filter(p => p.has_image)
              .map(p => p.id)
          ),
        });
        // 重置删除状态
        setRemovedReferenceIds({ characters: new Set(), scenes: new Set(), props: new Set() });
      } else {
        setShotReferences(null);
        setEnabledReferenceIds({ characters: new Set(), scenes: new Set(), props: new Set() });
      }
    } catch (err) {
      console.error('加载关联元素参考图失败:', err);
      setShotReferences(null);
    } finally {
      setIsLoadingReferences(false);
    }
  };

  // 切换参考图启用状态
  const toggleReferenceEnabled = (type: 'characters' | 'scenes' | 'props', id: number) => {
    setEnabledReferenceIds(prev => {
      const newSet = new Set(prev[type]);
      if (newSet.has(id)) {
        newSet.delete(id);
      } else {
        newSet.add(id);
      }
      return { ...prev, [type]: newSet };
    });
  };

  // 删除参考图（从显示列表中移除，本次会话生效）
  const removeReference = (type: 'characters' | 'scenes' | 'props', id: number) => {
    // 添加到已删除集合
    setRemovedReferenceIds(prev => {
      const newSet = new Set(prev[type]);
      newSet.add(id);
      return { ...prev, [type]: newSet };
    });
    // 同时从启用集合中移除
    setEnabledReferenceIds(prev => {
      const newSet = new Set(prev[type]);
      newSet.delete(id);
      return { ...prev, [type]: newSet };
    });
  };

  // 恢复参考图
  const restoreReference = (type: 'characters' | 'scenes' | 'props', id: number) => {
    // 从已删除集合中移除
    setRemovedReferenceIds(prev => {
      const newSet = new Set(prev[type]);
      newSet.delete(id);
      return { ...prev, [type]: newSet };
    });
    // 默认启用恢复的参考图
    setEnabledReferenceIds(prev => {
      const newSet = new Set(prev[type]);
      newSet.add(id);
      return { ...prev, [type]: newSet };
    });
  };

  // 添加角色关联
  const handleAddCharacterReference = async (characterId: number) => {
    if (!selectedShot || isAddingReference) return;
    
    setIsAddingReference(true);
    setShowAddReferenceDropdown(null);
    
    try {
      const response = await api.addShotCharacter(selectedShot.shot.id, characterId);
      if (response.success) {
        // 重新加载关联数据
        loadShotReferences();
      } else {
        console.error('❌ 添加角色关联失败:', response.message);
      }
    } catch (err) {
      console.error('添加角色关联失败:', err);
    } finally {
      setIsAddingReference(false);
    }
  };

  // 移除角色关联
  const handleRemoveCharacterReference = async (characterId: number) => {
    if (!selectedShot || isAddingReference) return;
    
    setIsAddingReference(true);
    
    try {
      const response = await api.removeShotCharacter(selectedShot.shot.id, characterId);
      if (response.success) {
        // 重新加载关联数据
        loadShotReferences();
      } else {
        console.error('❌ 移除角色关联失败:', response.message);
      }
    } catch (err) {
      console.error('移除角色关联失败:', err);
    } finally {
      setIsAddingReference(false);
    }
  };

  // 添加道具关联
  const handleAddPropReference = async (propId: number) => {
    if (!selectedShot || isAddingReference) return;
    
    setIsAddingReference(true);
    setShowAddReferenceDropdown(null);
    
    try {
      const response = await api.addShotProp(selectedShot.shot.id, propId);
      if (response.success) {
        loadShotReferences();
      } else {
        console.error('❌ 添加道具关联失败:', response.message);
      }
    } catch (err) {
      console.error('添加道具关联失败:', err);
    } finally {
      setIsAddingReference(false);
    }
  };

  // 移除道具关联
  const handleRemovePropReference = async (propId: number) => {
    if (!selectedShot || isAddingReference) return;
    
    setIsAddingReference(true);
    
    try {
      const response = await api.removeShotProp(selectedShot.shot.id, propId);
      if (response.success) {
        loadShotReferences();
      } else {
        console.error('❌ 移除道具关联失败:', response.message);
      }
    } catch (err) {
      console.error('移除道具关联失败:', err);
    } finally {
      setIsAddingReference(false);
    }
  };

  // 获取可添加的角色列表（排除已关联的）
  const getAvailableCharacters = () => {
    if (!shotReferences) return characters;
    const linkedIds = new Set(shotReferences.characters.map(c => c.id));
    return characters.filter(c => !linkedIds.has(c.id));
  };

  // 获取可添加的道具列表（排除已关联的）
  const getAvailableProps = () => {
    if (!shotReferences) return projectProps;
    const linkedIds = new Set(shotReferences.props.map(p => p.id));
    return projectProps.filter(p => !linkedIds.has(p.id));
  };

  // ========== 保存分镜模型配置到后端 ==========
  const saveShotModelConfig = useCallback(async (shotId: number, config: { image_model?: string; video_model?: string }) => {
    if (!analysisId) return;
    
    try {
      await api.updateShot(analysisId, shotId, config);
    } catch (err) {
      console.error('保存分镜模型配置失败:', err);
    }
  }, [analysisId]);

  // 设置单个分镜的图片模型（同时保存到后端）
  const handleSetShotImageModel = useCallback((modelId: string) => {
    setShotLocalModel(modelId);
    if (selectedShot) {
      saveShotModelConfig(selectedShot.shot.id, { image_model: modelId });
    }
  }, [selectedShot, saveShotModelConfig]);

  // 设置单个分镜的视频模型（同时保存到后端）
  const handleSetShotVideoModel = useCallback((modelId: string) => {
    setShotLocalVideoModel(modelId);
    if (selectedShot) {
      saveShotModelConfig(selectedShot.shot.id, { video_model: modelId });
    }
  }, [selectedShot, saveShotModelConfig]);

  // 加载项目道具列表
  useEffect(() => {
    if (analysisId) {
      api.getProjectProps(analysisId).then(response => {
        if (response.success && response.data) {
          setProjectProps(response.data.map((p: any) => ({
            id: p.id,
            name: p.name,
            image_path: p.image_path,
            image_url: p.image_url,
          })));
        }
      }).catch(err => {
        console.error('加载道具列表失败:', err);
      });
    }
  }, [analysisId]);

  // 点击外部关闭下拉菜单
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (addReferenceDropdownRef.current && !addReferenceDropdownRef.current.contains(event.target as Node)) {
        setShowAddReferenceDropdown(null);
      }
    };
    
    if (showAddReferenceDropdown) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [showAddReferenceDropdown]);

  // 获取启用的参考图路径列表（优先使用 image_path）
  const getEnabledReferenceImagePaths = (): string[] => {
    if (!shotReferences) return [];

    const paths: string[] = [];

    // 收集启用的角色参考图（排除已删除的）
    shotReferences.characters
      .filter(c => enabledReferenceIds.characters.has(c.id) && !removedReferenceIds.characters.has(c.id) && (c.image_path || c.image_url))
      .forEach(c => {
        // 优先使用本地路径
        paths.push(c.image_path || c.image_url!);
      });

    // 收集启用的场景参考图（排除已删除的）
    shotReferences.scenes
      .filter(s => enabledReferenceIds.scenes.has(s.id) && !removedReferenceIds.scenes.has(s.id) && (s.image_path || s.image_url))
      .forEach(s => {
        paths.push(s.image_path || s.image_url!);
      });

    // 收集启用的道具参考图（排除已删除的）
    shotReferences.props
      .filter(p => enabledReferenceIds.props.has(p.id) && !removedReferenceIds.props.has(p.id) && (p.image_path || p.image_url))
      .forEach(p => {
        paths.push(p.image_path || p.image_url!);
      });
    
    return paths;
  };

  // 加载分镜的图片/视频版本列表
  const loadShotVersions = async (mediaType: 'image' | 'video') => {
    if (!selectedShot || !analysisId) {
      return;
    }

    setIsLoadingVersions(true);

    try {
      // 注意：后端 view_type 参数是视角类型（如 main/front/side），不是资源类型
      // 对于图片版本，不传 view_type，让后端返回所有 asset_type='image' 的记录
      // 对于视频版本，使用 view_type='video' 作为约定（后端需按 asset_type 过滤）
      const response = await api.getEntityImageHistory(
        analysisId,
        'shot',
        selectedShot.shot.id,
        mediaType === 'video' ? { view_type: 'video' } : {}  // 图片不传 view_type
      );


      if (response.success && response.images) {
        const versions: MediaVersionItem[] = response.images.map((item, index) => ({
          asset_id: item.asset_id,
          version: response.images.length - index,  // 倒序编号，最新的版本号最大
          status: item.status,
          is_current: item.is_current,
          file_url: item.file_url,
          file_path: item.file_path,
          // 优先使用缩略图，对于视频尤其重要（减少页面负载）
          thumbnail_url: (item as any).thumbnail_url || (item as any).thumbnail_small || null,
          model_id: item.model_id,
          prompt_used: item.prompt_used,
          created_at: item.created_at,
        }));


        if (mediaType === 'image') {
          setImageVersions(versions);
        } else {
          setVideoVersions(versions);
        }
      } else {
        // 清空对应列表
        if (mediaType === 'image') {
          setImageVersions([]);
        } else {
          setVideoVersions([]);
        }
      }
    } catch (err) {
      console.error(`加载${mediaType === 'image' ? '图片' : '视频'}版本列表失败:`, err);
      // 出错时也清空列表
      if (mediaType === 'image') {
        setImageVersions([]);
      } else {
        setVideoVersions([]);
      }
    } finally {
      setIsLoadingVersions(false);
    }
  };

  // 设置版本为当前版本
  const handleSetCurrentVersion = async (assetId: string, version: MediaVersionItem) => {
    if (!selectedShot || !analysisId) return;
    
    const mediaType = mediaTypeTab;
    
    try {
      // 调用 API 设置当前版本（使用通用接口，支持图片和视频）
      const response = await api.setEntityAssetCurrent(
        analysisId,
        'shot',
        selectedShot.shot.id,
        assetId,
        mediaType  // 'image' 或 'video'
      );

      if (response.success) {
        
        // 更新本地版本列表：更新 is_current 标记
        if (mediaType === 'image') {
          setImageVersions((prev) =>
            prev.map((v) => ({
              ...v,
              is_current: v.asset_id === assetId,
            }))
          );
          
          // 更新 scenes 中对应分镜的 image_path 和 image_url
          const newImagePath = version.file_path;
          const newImageUrl = version.file_url;
          
          setScenes((prevScenes) =>
            prevScenes.map((scene) => ({
              ...scene,
              shots: scene.shots.map((shot) =>
                shot.id === selectedShot.shot.id
                  ? { ...shot, image_path: newImagePath || shot.image_path, image_url: newImageUrl || shot.image_url }
                  : shot
              ),
            }))
          );
          
          // 更新 selectedShot
          setSelectedShot((prev) => {
            if (!prev || prev.shot.id !== selectedShot.shot.id) return prev;
            return {
              ...prev,
              shot: {
                ...prev.shot,
                image_path: newImagePath || prev.shot.image_path,
                image_url: newImageUrl || prev.shot.image_url,
              },
            };
          });
        } else {
          setVideoVersions((prev) =>
            prev.map((v) => ({
              ...v,
              is_current: v.asset_id === assetId,
            }))
          );
          
          // 更新 scenes 中对应分镜的 video_path 和 video_url
          const newVideoPath = version.file_path;
          const newVideoUrl = version.file_url;
          
          setScenes((prevScenes) =>
            prevScenes.map((scene) => ({
              ...scene,
              shots: scene.shots.map((shot) =>
                shot.id === selectedShot.shot.id
                  ? { ...shot, video_path: newVideoPath || shot.video_path, video_url: newVideoUrl || shot.video_url }
                  : shot
              ),
            }))
          );
          
          // 更新 selectedShot
          setSelectedShot((prev) => {
            if (!prev || prev.shot.id !== selectedShot.shot.id) return prev;
            return {
              ...prev,
              shot: {
                ...prev.shot,
                video_path: newVideoPath || prev.shot.video_path,
                video_url: newVideoUrl || prev.shot.video_url,
              },
            };
          });
        }
      } else {
        console.error('❌ handleSetCurrentVersion: 设置失败', response.message);
      }
    } catch (err) {
      console.error('❌ handleSetCurrentVersion: 调用 API 失败', err);
    }
  };

  // ⭐ 处理首帧图片选择
  const handleSelectStartFrameImage = useCallback((image: ShotImageItem) => {
    setStartFrameImage({
      path: image.path,
      url: image.url,
      shotId: image.shotId,
      assetId: image.assetId,
      label: image.label,
    });
    setUseVideoStartFrame(true);
    setShowImageSelector(null);
  }, []);

  // ⭐ 处理尾帧图片选择
  const handleSelectEndFrameImage = useCallback((image: ShotImageItem) => {
    setEndFrameImage({
      path: image.path,
      url: image.url,
      shotId: image.shotId,
      assetId: image.assetId,
      label: image.label,
    });
    setUseVideoEndFrame(true);
    setShowImageSelector(null);
  }, []);

  // ⭐ 处理单图参考选择
  const handleSelectSingleRefImage = useCallback((image: ShotImageItem) => {
    setSingleRefImage({
      path: image.path,
      url: image.url,
      shotId: image.shotId,
      assetId: image.assetId,
      label: image.label,
    });
    setUseVideoReferenceImage(true);
    setShowImageSelector(null);
  }, []);

  // ⭐ 处理多图参考选择（R2V）
  const handleSelectR2VImage = useCallback((image: ShotImageItem) => {
    setR2vReferences(prev => {
      // 检查是否已存在
      if (prev.some(r => r.id === image.id)) return prev;
      return [...prev, {
        id: image.id,
        shotId: image.shotId,
        assetId: image.assetId,
        label: image.label,
        path: image.path,
        url: image.url,
      }];
    });
    setShowImageSelector(null);
  }, []);

  // ⭐ 加载指定分镜的图片历史版本（用于图片选择器）
  const loadShotImageVersionsForSelector = useCallback(async (shotId: number) => {
    if (!analysisId) return [];
    
    try {
      const response = await api.getEntityImageHistory(
        analysisId,
        'shot',
        shotId,
        {}  // 不传 view_type，返回所有图片
      );
      
      // 注意：API 返回的是 response.images，不是 response.data
      if (response.success && response.images) {
        return response.images
          .filter((item: any) => item.status === 'completed' || !item.status)  // 只返回成功的图片
          .map((item: any) => ({
            asset_id: item.asset_id || item.id,
            file_path: item.file_path,
            file_url: item.file_url,
            thumbnail_url: item.thumbnail_url || item.thumbnail_small,
            status: item.status,
            is_current: item.is_current,
          }));
      }
    } catch (err) {
      console.warn('加载分镜图片版本失败:', err);
    }
    
    return [];
  }, [analysisId]);

  // 处理添加本地文件（桌面应用专用）
  const handleAddLocalFile = async (filePath: string) => {
    if (!selectedShot || !analysisId) return;

    const assetType = mediaTypeTab;

    setIsUploading(true);

    try {
      const response = await api.addLocalAsset(
        analysisId,
        'shot',
        selectedShot.shot.id,
        filePath,
        assetType,
        true // 设为当前版本
      );

      if (response.success && response.asset_id) {

        if (assetType === 'image') {
          // 使用函数式更新来正确计算版本号
          setImageVersions((prev) => {
            const maxVersion = prev.length > 0 ? Math.max(...prev.map(v => v.version)) : 0;
            const newVersion: MediaVersionItem = {
              asset_id: response.asset_id!,
              version: maxVersion + 1,
              status: 'completed',
              is_current: true,
              file_url: response.file_url || null,
              file_path: response.file_path || null,
              thumbnail_url: null,
              model_id: 'local',
              prompt_used: null,
              created_at: new Date().toISOString(),
            };
            return [newVersion, ...prev.map((v) => ({ ...v, is_current: false }))];
          });
          // 选中新版本
          setSelectedImageAssetId(response.asset_id);

          // 更新 scenes 中对应分镜的图片路径
          setScenes((prevScenes) =>
            prevScenes.map((scene) => ({
              ...scene,
              shots: scene.shots.map((shot) =>
                shot.id === selectedShot.shot.id
                  ? {
                      ...shot,
                      image_path: response.file_path || shot.image_path,
                      image_url: response.file_url || shot.image_url,
                    }
                  : shot
              ),
            }))
          );

          // 更新 selectedShot
          setSelectedShot((prev) => {
            if (!prev || prev.shot.id !== selectedShot.shot.id) return prev;
            return {
              ...prev,
              shot: {
                ...prev.shot,
                image_path: response.file_path || prev.shot.image_path,
                image_url: response.file_url || prev.shot.image_url,
              },
            };
          });
        } else {
          // 视频版本 - 使用函数式更新来正确计算版本号
          setVideoVersions((prev) => {
            const maxVersion = prev.length > 0 ? Math.max(...prev.map(v => v.version)) : 0;
            const newVersion: MediaVersionItem = {
              asset_id: response.asset_id!,
              version: maxVersion + 1,
              status: 'completed',
              is_current: true,
              file_url: response.file_url || null,
              file_path: response.file_path || null,
              thumbnail_url: null,
              model_id: 'local',
              prompt_used: null,
              created_at: new Date().toISOString(),
            };
            return [newVersion, ...prev.map((v) => ({ ...v, is_current: false }))];
          });
          setSelectedVideoAssetId(response.asset_id);

          // 更新 scenes 中对应分镜的视频路径
          setScenes((prevScenes) =>
            prevScenes.map((scene) => ({
              ...scene,
              shots: scene.shots.map((shot) =>
                shot.id === selectedShot.shot.id
                  ? {
                      ...shot,
                      video_path: response.file_path || shot.video_path,
                      video_url: response.file_url || shot.video_url,
                    }
                  : shot
              ),
            }))
          );

          // 更新 selectedShot
          setSelectedShot((prev) => {
            if (!prev || prev.shot.id !== selectedShot.shot.id) return prev;
            return {
              ...prev,
              shot: {
                ...prev.shot,
                video_path: response.file_path || prev.shot.video_path,
                video_url: response.file_url || prev.shot.video_url,
              },
            };
          });
        }
      } else {
        console.error('❌ handleAddLocalFile: 添加失败', response.message);
      }
    } catch (err) {
      console.error('❌ handleAddLocalFile: 调用 API 失败', err);
    } finally {
      setIsUploading(false);
    }
  };

  // 滚动到选中的镜头，使其保持在中间位置
  const scrollToSelectedShot = useCallback(() => {
    if (!shotsScrollContainerRef.current || !selectedShot) return;

    const container = shotsScrollContainerRef.current;
    const selectedElement = container.querySelector(
      `[data-shot-id="${selectedShot.shot.id}"]`
    ) as HTMLElement;

    if (selectedElement) {
      const containerWidth = container.offsetWidth;
      const elementLeft = selectedElement.offsetLeft;
      const elementWidth = selectedElement.offsetWidth;

      // 计算让元素居中所需的滚动位置
      const scrollPosition = elementLeft - containerWidth / 2 + elementWidth / 2;

      container.scrollTo({
        left: Math.max(0, scrollPosition),
        behavior: 'smooth',
      });
    }
  }, [selectedShot]);

  // 初始化分镜头滚动条状态 & 监听容器尺寸变化
  useEffect(() => {
    const el = shotsScrollContainerRef.current;
    if (!el) return;
    
    const updateScrollState = () => {
      setShotsScrollState({
        scrollLeft: el.scrollLeft,
        scrollWidth: el.scrollWidth,
        clientWidth: el.clientWidth,
      });
    };
    
    updateScrollState();
    
    const resizeObserver = new ResizeObserver(updateScrollState);
    resizeObserver.observe(el);
    
    // 内容变化时也更新（MutationObserver 监听子节点变化）
    const mutationObserver = new MutationObserver(updateScrollState);
    mutationObserver.observe(el, { childList: true, subtree: true });
    
    return () => {
      resizeObserver.disconnect();
      mutationObserver.disconnect();
    };
  }, [scenes]);

  // 分镜头滚动条拖拽处理
  useEffect(() => {
    if (!isShotsScrollbarDragging) return;
    
    const handleMouseMove = (e: MouseEvent) => {
      if (!shotsScrollbarDragRef.current || !shotsScrollContainerRef.current) return;
      
      const el = shotsScrollContainerRef.current;
      const maxScroll = el.scrollWidth - el.clientWidth;
      if (maxScroll <= 0) return;
      
      const trackWidth = el.clientWidth - 16; // padding
      const thumbWidth = Math.max(40, (el.clientWidth / el.scrollWidth) * trackWidth);
      const availableTrack = trackWidth - thumbWidth;
      
      const deltaX = e.clientX - shotsScrollbarDragRef.current.startX;
      const scrollDelta = (deltaX / availableTrack) * maxScroll;
      const newScrollLeft = Math.max(0, Math.min(shotsScrollbarDragRef.current.startScrollLeft + scrollDelta, maxScroll));
      
      el.scrollLeft = newScrollLeft;
      setShotsScrollState({
        scrollLeft: newScrollLeft,
        scrollWidth: el.scrollWidth,
        clientWidth: el.clientWidth,
      });
    };
    
    const handleMouseUp = () => {
      setIsShotsScrollbarDragging(false);
      shotsScrollbarDragRef.current = null;
    };
    
    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', handleMouseUp);
    
    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
    };
  }, [isShotsScrollbarDragging]);

  // 导航镜头
  const navigateShot = (direction: 'prev' | 'next') => {
    if (currentIndex === -1) return;
    const newIndex = direction === 'prev' ? currentIndex - 1 : currentIndex + 1;
    if (newIndex >= 0 && newIndex < allShots.length) {
      setSelectedShot(allShots[newIndex]);
    }
  };

  // 批量生成类型
  type BatchType = 'image_pending' | 'image_all' | 'video_pending' | 'video_all';

  // 批量生成（使用统一媒体生成接口，逐个串行提交）
  const handleBatchGenerate = useCallback(async (batchType: BatchType = 'image_pending') => {
    if (!analysisId || isBatchGenerating) return;

    setShowBatchMenu(false);

    const isVideo = batchType.startsWith('video');
    const isPendingOnly = batchType.endsWith('pending');

    setIsBatchGenerating(true);

    // 获取目标镜头
    let targetShots: typeof allShots;
    if (isVideo) {
      // 视频生成需要先有图片
      if (isPendingOnly) {
        targetShots = allShots.filter(({ shot }) => {
          const hasImage = shot.image_path || shot.image_url;
          const hasVideo = shot.video_path || shot.video_url;
          return hasImage && !hasVideo;
        });
      } else {
        // 重绘所有有图片的镜头
        targetShots = allShots.filter(({ shot }) => shot.image_path || shot.image_url);
      }
    } else {
      // 图片生成
      if (isPendingOnly) {
        targetShots = allShots.filter(({ shot }) => {
          const hasImage = shot.image_path || shot.image_url;
          return !hasImage && shot.image_status !== 'completed';
        });
      } else {
        // 重绘所有镜头
        targetShots = [...allShots];
      }
    }

    const targetIds = targetShots.map(({ shot }) => shot.id);

    // 标记所有待生成的镜头为生成中
    if (isVideo) {
      setGeneratingVideoShotIds(new Set(targetIds));
    } else {
      setGeneratingShotIds(new Set(targetIds));
    }

    try {
      // 逐个串行提交生成任务
      let successCount = 0;
      let failCount = 0;

      for (let i = 0; i < targetShots.length; i++) {
        const { scene, shot } = targetShots[i];


        try {
          if (isVideo) {
            // 视频生成
            const videoPrompt = shot.video_prompt || shot.image_prompt || shot.composition || '';
            const inputImage = shot.image_path || shot.image_url || null;

            const isBatchSeedance2 = selectedVideoModel === 'seedance-2.0';

            const response = await api.generateMedia({
              prompt: videoPrompt || 'Cinematic video, smooth camera movement, high quality',
              model: selectedVideoModel,
              mode: inputImage ? 'i2v' : 't2v',
              aspect_ratio: selectedAspectRatio,
              duration: videoDuration,
              resolution: videoResolution,
              input_image: inputImage || undefined,
              generate_audio: generateAudio,
              web_search: isBatchSeedance2 ? webSearch : undefined,
              project_id: analysisId,
              entity_type: 'shot',
              entity_id: shot.id,
              sync: false,
              priority: 5,
              extra_params: { generate_audio: generateAudio },
            });

            if (response.success && response.task_id) {
              successCount++;
            } else {
              failCount++;
              console.error(`❌ 分镜 S${scene.scene_id}-${shot.shot_number} 视频提交失败:`, response.error_message);
            }
          } else {
            // 图片生成
            const shotPrompt = shot.image_prompt || shot.composition || '';

            // 获取当前镜头的关联元素参考图（与单个生成保持一致）
            let referenceImagePaths: string[] = [];
            try {
              const refsResponse = await api.getShotReferences(shot.id);
              if (refsResponse.success && refsResponse.references) {
                const refs = refsResponse.references;
                // 收集所有有图片的关联元素（默认启用所有）
                refs.characters
                  .filter(c => c.has_image && (c.image_path || c.image_url))
                  .forEach(c => referenceImagePaths.push(c.image_path || c.image_url!));
                refs.scenes
                  .filter(s => s.has_image && (s.image_path || s.image_url))
                  .forEach(s => referenceImagePaths.push(s.image_path || s.image_url!));
                refs.props
                  .filter(p => p.has_image && (p.image_path || p.image_url))
                  .forEach(p => referenceImagePaths.push(p.image_path || p.image_url!));
              }
            } catch (refErr) {
              console.warn(`⚠️ 获取分镜 S${scene.scene_id}-${shot.shot_number} 参考图失败:`, refErr);
            }

            const hasReferenceImages = referenceImagePaths.length > 0;

            const response = await api.generateMedia({
              prompt: shotPrompt || 'Cinematic shot, high quality, detailed composition',
              model: selectedModel,
              mode: hasReferenceImages ? 'i2i' : 't2i',  // 有参考图时使用图生图模式
              aspect_ratio: selectedAspectRatio,
              size: selectedSize,
              project_id: analysisId,
              entity_type: 'shot',
              entity_id: shot.id,
              sync: false,
              priority: 5,
              // 传递参考图（与单个生成保持一致）
              input_images: hasReferenceImages ? referenceImagePaths : undefined,
            });

            if (response.success && response.task_id) {
              successCount++;
            } else {
              failCount++;
              console.error(`❌ 分镜 S${scene.scene_id}-${shot.shot_number} 图片提交失败:`, response.error_message);
            }
          }
        } catch (err) {
          failCount++;
          console.error(`❌ 分镜 S${scene.scene_id}-${shot.shot_number} 提交失败:`, err);
        }
      }

      if (successCount > 0) {
        onRefresh('storyboard');
      } else {
        // 只有全部失败时才显示错误弹窗
        setShowModal(true);
        setModalStatus('error');
        setModalMessage(targetShots.length === 0 ? '没有可生成的镜头' : '所有任务提交失败，请重试');
        if (isVideo) {
          setGeneratingVideoShotIds(new Set());
        } else {
          setGeneratingShotIds(new Set());
        }
      }
    } catch (err) {
      console.error('批量生成失败:', err);
      setShowModal(true);
      setModalStatus('error');
      setModalMessage('提交失败，请重试');
      if (isVideo) {
        setGeneratingVideoShotIds(new Set());
      } else {
        setGeneratingShotIds(new Set());
      }
    } finally {
      setIsBatchGenerating(false);
    }
  }, [analysisId, isBatchGenerating, allShots, onRefresh, selectedModel, selectedSize, selectedAspectRatio, selectedVideoModel, videoDuration, videoResolution, generateAudio]);

  // 删除版本
  // 注意：后端暂未实现此接口，功能暂时禁用
  const handleDeleteVersion = async (version: number) => {
    if (!analysisId || !selectedShot) return;

    // TODO: 后端实现后启用
    // try {
    //   const response = await api.deleteShotVersion(analysisId, selectedShot.shot.id, version);
    //   if (response.success) {
    //     loadShotHistory();
    //     onRefresh();
    //   }
    // } catch (err) {
    //   console.error('Failed to delete version:', err);
    // }
  };

  // 更新分镜信息
  const handleUpdateShot = async () => {
    if (!selectedShot || !analysisId || isUpdating) return;

    setIsUpdating(true);
    try {
      const response = await api.updateShot(analysisId, selectedShot.shot.id, {
        image_prompt: editedImagePrompt,
        video_prompt: editedVideoPrompt,
      });

      if (response.success) {
        
        // 更新本地 scenes 状态
        setScenes((prev) => prev.map((scene) => {
          if (scene.id === selectedShot.scene.id) {
            return {
              ...scene,
              shots: scene.shots.map((shot) => {
                if (shot.id === selectedShot.shot.id) {
                  return {
                    ...shot,
                    image_prompt: editedImagePrompt,
                    video_prompt: editedVideoPrompt,
                  };
                }
                return shot;
              }),
            };
          }
          return scene;
        }));
        
        // 更新 selectedShot 引用
        setSelectedShot(prev => prev ? {
          ...prev,
          shot: {
            ...prev.shot,
            image_prompt: editedImagePrompt,
            video_prompt: editedVideoPrompt,
          }
        } : null);
      } else {
        console.error('❌ 更新失败:', response.message);
      }
    } catch (err) {
      console.error('Failed to update shot:', err);
      console.error('❌ 更新请求失败');
    } finally {
      setIsUpdating(false);
    }
  };

  // 删除分镜 - 显示确认弹窗
  const handleDeleteShot = async () => {
    if (!selectedShot || !analysisId || isDeleting) return;
    setShowDeleteConfirm(true);
  };

  // 确认删除分镜逻辑
  const handleConfirmDelete = async () => {
    if (!selectedShot || !analysisId) return;
    
    setIsDeleting(true);
    setShowDeleteConfirm(false);

    try {
      const response = await api.deleteShot(analysisId, selectedShot.shot.id);

      if (response.success) {
        
        // 计算下一个选中的分镜
        let nextShot: { scene: StoryboardSceneDetail; shot: StoryboardShotDetail } | null = null;
        
        // 基于当前 scenes 状态计算所有分镜列表
        const flatShots = scenes.flatMap(s => s.shots.map(shot => ({ scene: s, shot })));
        const currentIndex = flatShots.findIndex(item => item.shot.id === selectedShot.shot.id);
        
        if (currentIndex !== -1) {
          // 优先选下一个
          if (currentIndex < flatShots.length - 1) {
            nextShot = flatShots[currentIndex + 1];
          } 
          // 否则选上一个
          else if (currentIndex > 0) {
            nextShot = flatShots[currentIndex - 1];
          }
        }

        // 更新本地状态移除分镜
        setScenes((prev) => prev.map((scene) => {
          if (scene.id === selectedShot.scene.id) {
            return {
              ...scene,
              shots: scene.shots.filter((shot) => shot.id !== selectedShot.shot.id),
            };
          }
          return scene;
        }));
        
        // 设置新的选中项
        if (nextShot) {
          // 为了确保引用正确，我们尝试在更新后的 scenes 里找对应的对象
          // 但由于 setScenes 是异步的，我们暂时使用 nextShot 的引用
          // 这通常足以触发正确的 UI 渲染
          setSelectedShot(nextShot);
        } else {
          setSelectedShot(null);
        }
        
        // 强制刷新列表以确保数据一致性
        onRefresh('storyboard');
      } else {
        console.error('❌ 删除失败:', response.message);
      }
    } catch (err) {
      console.error('Failed to delete shot:', err);
      console.error('❌ 删除请求失败');
    } finally {
      setIsDeleting(false);
    }
  };

  // 确认删除分镜卡片（从卡片右上角删除按钮触发）
  const handleConfirmDeleteShotCard = async () => {
    if (!confirmDeleteShotId || !analysisId) return;
    
    setDeletingShotId(confirmDeleteShotId);
    setConfirmDeleteShotId(null);

    try {
      const response = await api.deleteShot(analysisId, confirmDeleteShotId);

      if (response.success) {
        
        // 如果删除的是当前选中的分镜，清除选中状态
        if (selectedShot?.shot.id === confirmDeleteShotId) {
          // 计算下一个选中的分镜
          const flatShots = scenes.flatMap(s => s.shots.map(shot => ({ scene: s, shot })));
          const currentIndex = flatShots.findIndex(item => item.shot.id === confirmDeleteShotId);
          
          let nextShot: { scene: StoryboardSceneDetail; shot: StoryboardShotDetail } | null = null;
          if (currentIndex !== -1) {
            if (currentIndex < flatShots.length - 1) {
              nextShot = flatShots[currentIndex + 1];
            } else if (currentIndex > 0) {
              nextShot = flatShots[currentIndex - 1];
            }
          }
          setSelectedShot(nextShot);
        }

        // 更新本地状态移除分镜
        setScenes((prev) => prev.map((scene) => ({
          ...scene,
          shots: scene.shots.filter((shot) => shot.id !== confirmDeleteShotId),
        })));
        
        // 强制刷新列表以确保数据一致性
        onRefresh('storyboard');
      } else {
        console.error('❌ 删除失败:', response.message);
      }
    } catch (err) {
      console.error('Failed to delete shot:', err);
    } finally {
      setDeletingShotId(null);
    }
  };

  // 插入分镜头（在指定位置后插入）
  const handleInsertShotAt = async (sceneId: number, afterShotNumber: number) => {
    if (!analysisId || isCreating) return;

    setIsCreating(true);
    try {
      const response = await api.insertShot(analysisId, sceneId, afterShotNumber, {
        shot_type: 'medium',
        action_description: '新分镜',
      });

      if (response.success && response.shot_id) {
        
        // 由于插入分镜会导致后续分镜号变化，最好刷新整个分镜列表
        onRefresh('storyboard');
      } else {
        console.error('❌ 插入失败:', response.message);
      }
    } catch (err) {
      console.error('Failed to insert shot:', err);
      console.error('❌ 插入请求失败');
    } finally {
      setIsCreating(false);
    }
  };

  // 插入分镜头（基于当前选中的镜头）
  const handleInsertShot = async () => {
    if (!selectedShot) return;
    await handleInsertShotAt(selectedShot.scene.id, selectedShot.shot.shot_number);
  };

  // 添加分镜头 (在场景末尾)
  const handleAddShot = async (sceneId: number) => {
    if (!analysisId || isCreating) return;

    setIsCreating(true);
    try {
      const response = await api.createShot(analysisId, sceneId, {
        shot_type: 'medium',
        camera_angle: 'eye_level',
        camera_movement: 'static',
        composition: '',
        action_description: '新分镜',
        dialogue: '',
        dialogue_speaker: '',
        dialogue_type: 'dialogue',
        image_prompt: '',
        video_prompt: '',
        duration_seconds: 3.0,
      });

      if (response.success && (response.shot_id || response.shot)) {
        
        // 手动更新 state 以立即显示
        if (response.shot) {
          const newShot = {
            ...response.shot,
            // 补充 StoryboardShotDetail 需要但 createResponse 可能缺失的字段
            image_url: null,
            image_path: null,
            video_url: null,
            video_path: null,
            image_status: (response.shot.image_status as any) || 'none',
            video_status: (response.shot.video_status as any) || 'none',
            dialogues: response.shot.dialogues || []
          };

          setScenes((prev) => prev.map((scene) => {
            if (scene.id === sceneId) {
              return {
                ...scene,
                shots: [...scene.shots, newShot as any],
              };
            }
            return scene;
          }));
        }

        // 添加到末尾不需要重排，可以手动更新 state 优化体验，但为了保险起见还是刷新
        onRefresh('storyboard');
      } else {
        console.error('❌ 添加失败:', response.message);
      }
    } catch (err) {
      console.error('Failed to add shot:', err);
      console.error('❌ 添加请求失败');
    } finally {
      setIsCreating(false);
    }
  };

  // 生成单个镜头图片（使用统一媒体生成接口）
  const handleGenerateSingle = async () => {
    if (!analysisId || !selectedShot) return;
    
    const shotId = selectedShot.shot.id;
    const callId = Date.now() + Math.random(); // 用于区分多次调用
    
    
    // 注意：移除了 generatingShotIds.has(shotId) 检查，允许同一镜头同时生成多个版本（支持 x2/x3 倍数生成）

    // 使用编辑后的提示词（优先）或原始提示词
    const shotPrompt = editedImagePrompt || selectedShot.shot.image_prompt || selectedShot.shot.composition || '';

    // 获取启用的参考图路径（优先使用 image_path 本地路径）
    const referenceImagePaths = getEnabledReferenceImagePaths();
    const hasReferenceImages = referenceImagePaths.length > 0;

    // 添加到生成中集合
    setGeneratingShotIds((prev) => new Set(prev).add(shotId));

    try {
      // 如果图片提示词被修改了，先更新分镜头信息
      const promptChanged = editedImagePrompt && editedImagePrompt !== selectedShot.shot.image_prompt;
      if (promptChanged) {
        const updateResponse = await api.updateShot(analysisId, selectedShot.shot.id, {
          image_prompt: editedImagePrompt,
        });
        
        if (updateResponse.success) {
          // 更新本地 scenes 状态
          setScenes((prev) => prev.map((scene) => {
            if (scene.id === selectedShot.scene.id) {
              return {
                ...scene,
                shots: scene.shots.map((shot) => {
                  if (shot.id === selectedShot.shot.id) {
                    return {
                      ...shot,
                      image_prompt: editedImagePrompt,
                    };
                  }
                  return shot;
                }),
              };
            }
            return scene;
          }));
          
          // 更新 selectedShot 引用
          setSelectedShot(prev => prev ? {
            ...prev,
            shot: {
              ...prev.shot,
              image_prompt: editedImagePrompt,
            }
          } : null);
        } else {
          console.warn('⚠️ 更新提示词失败，继续生成图片:', updateResponse.message);
        }
      }

      // 使用统一媒体生成接口（异步模式）
      // 如果有参考图，传递 input_images 参数
      // 优先使用本地分镜设置，否则使用全局设置
      const effectiveModel = shotLocalModel || selectedModel;
      const effectiveAspectRatio = shotLocalAspectRatio || selectedAspectRatio;
      const effectiveSize = shotLocalSize || selectedSize;
      const response = await api.generateMedia({
        prompt: shotPrompt || 'Cinematic shot, high quality, detailed composition',
        model: effectiveModel,
        mode: hasReferenceImages ? 'i2i' : 't2i',  // 有参考图时使用图生图模式
        aspect_ratio: effectiveAspectRatio,
        size: effectiveSize,
        project_id: analysisId,
        entity_type: 'shot',
        entity_id: shotId,
        sync: false,  // 异步模式
        priority: 5,
        // 传递参考图（优先使用本地路径 image_path）
        input_images: hasReferenceImages ? referenceImagePaths : undefined,
      });

      if (response.success && response.task_id) {
        
        // ⭐ 创建占位版本：优先使用 API 返回的 asset_id，否则使用 task_id 作为临时 ID
        const assetId = response.asset_id || `temp-${response.task_id}`;
        
        // 使用函数式更新来正确计算版本号（避免连续提交时版本号重复）
        setImageVersions(prev => {
          // 计算新版本号：当前最大版本号 + 1
          const maxVersion = prev.length > 0 ? Math.max(...prev.map(v => v.version)) : 0;
          const newVersion: MediaVersionItem = {
            asset_id: assetId,
            version: maxVersion + 1,
            status: 'generating',
            is_current: false,
            file_url: null,
            file_path: null,
            thumbnail_url: null,
            model_id: effectiveModel,
            prompt_used: shotPrompt,
            created_at: new Date().toISOString(),
          };
          return [newVersion, ...prev];
        });
        
        // 自动选中新版本，用户可以看到生成进度
        setSelectedImageAssetId(assetId);
        
      } else {
        console.error('生成任务提交失败:', response.error_message);
        // 任务提交失败，从生成中集合移除
        setGeneratingShotIds((prev) => {
          const next = new Set(prev);
          next.delete(shotId);
          return next;
        });
      }
    } catch (err) {
      console.error('生成失败:', err);
      // 请求失败，从生成中集合移除
      setGeneratingShotIds((prev) => {
        const next = new Set(prev);
        next.delete(shotId);
        return next;
      });
    }
    // 注意：成功时不在这里清除状态，而是在 SSE 事件回调中处理完成/失败状态
  };

  // 生成单个镜头视频（使用统一媒体生成接口）
  const handleGenerateVideo = async () => {
    if (!analysisId || !selectedShot) return;

    const shotId = selectedShot.shot.id;
    const callId = Date.now() + Math.random(); // 用于区分多次调用
    
    
    // 注意：移除了 generatingVideoShotIds.has(shotId) 检查，允许同一镜头同时生成多个版本（支持 x2/x3 倍数生成）

    // 使用编辑后的提示词（优先）或原始提示词
    const videoPrompt = editedVideoPrompt || selectedShot.shot.video_prompt || selectedShot.shot.image_prompt || selectedShot.shot.composition || '';

    // 获取当前镜头的图片路径作为 i2v 的输入
    // 优先使用绝对路径 (image_path)，后端可直接读取文件
    // 如果没有本地路径，则使用远程 URL (image_url)
    const imagePath = getCurrentImagePath();
    // 获取对应的 image_url 作为备选（处理历史版本的情况）
    let imageUrl: string | null = null;
    if (selectedImageAssetId && imageVersions.length > 0) {
      const version = imageVersions.find((v) => v.asset_id === selectedImageAssetId);
      imageUrl = version?.file_url || null;
    } else {
      imageUrl = selectedShot.shot.image_url || null;
    }
    const inputImage = imagePath || imageUrl || null;
    // 判断是否使用图生视频模式：需要有图片且用户没有主动禁用参考图
    const useI2V = inputImage != null && useVideoReferenceImage && useVideoStartFrame;

    // 添加到视频生成中集合
    setGeneratingVideoShotIds((prev) => new Set(prev).add(shotId));

    try {
      // 如果视频提示词被修改了，先更新分镜头信息
      const promptChanged = editedVideoPrompt && editedVideoPrompt !== selectedShot.shot.video_prompt;
      if (promptChanged) {
        const updateResponse = await api.updateShot(analysisId, selectedShot.shot.id, {
          video_prompt: editedVideoPrompt,
        });
        
        if (updateResponse.success) {
          // 更新本地 scenes 状态
          setScenes((prev) => prev.map((scene) => {
            if (scene.id === selectedShot.scene.id) {
              return {
                ...scene,
                shots: scene.shots.map((shot) => {
                  if (shot.id === selectedShot.shot.id) {
                    return {
                      ...shot,
                      video_prompt: editedVideoPrompt,
                    };
                  }
                  return shot;
                }),
              };
            }
            return scene;
          }));
          
          // 更新 selectedShot 引用
          setSelectedShot(prev => prev ? {
            ...prev,
            shot: {
              ...prev.shot,
              video_prompt: editedVideoPrompt,
            }
          } : null);
        } else {
          console.warn('⚠️ 更新视频提示词失败，继续生成视频:', updateResponse.message);
        }
      }

      // 使用统一媒体生成接口（异步模式）
      // 优先使用本地分镜设置，否则使用全局设置
      const effectiveVideoModel = shotLocalVideoModel || selectedVideoModel;
      const effectiveAspectRatio = shotLocalAspectRatio || selectedAspectRatio;
      const effectiveDuration = shotLocalDuration || videoDuration;
      const effectiveResolution = shotLocalResolution || videoResolution;
      const effectiveQuality = shotLocalQuality || videoQuality;
      const effectiveOrientation = shotLocalOrientation || videoOrientation;
      // 检测是否是 Sora2 模型，传递专用参数
      const isSora2 = effectiveVideoModel.startsWith('sora2');
      
      // ⭐ 获取尾帧图片路径（支持首尾帧模式的模型）
      const currentVideoModelInfo = videoModels.find(m => m.model_id === effectiveVideoModel);
      const supportsEndFrame = currentVideoModelInfo?.supports_end_frame ?? false;
      // 确保 null 转为 undefined，避免后端收到 null 而不处理
      const endFrameInputImage = (supportsEndFrame && useVideoEndFrame && endFrameImage) 
        ? (endFrameImage.path || endFrameImage.url || undefined) 
        : undefined;
      
      // 调试日志：检查尾帧参数
      console.log('🎬 尾帧参数检查:', {
        supportsEndFrame,
        useVideoEndFrame,
        endFrameImage,
        endFrameInputImage,
      });
      
      const isSeedance2 = effectiveVideoModel === 'seedance-2.0';

      const response = await api.generateMedia({
        prompt: videoPrompt || 'Cinematic video, smooth camera movement, high quality',
        model: effectiveVideoModel,
        mode: useI2V ? 'i2v' : 't2v',
        aspect_ratio: effectiveAspectRatio,
        duration: effectiveDuration,
        resolution: effectiveResolution,
        input_image: useI2V ? inputImage : undefined,
        end_frame: endFrameInputImage,
        generate_audio: generateAudio,
        web_search: isSeedance2 ? webSearch : undefined,
        project_id: analysisId,
        entity_type: 'shot',
        entity_id: shotId,
        sync: false,
        priority: 5,
        extra_params: {
          generate_audio: generateAudio,
          ...(isSora2 && {
            orientation: effectiveOrientation,
            duration: effectiveDuration,
            quality: effectiveQuality,
          }),
        },
      });

      if (response.success && response.task_id) {
        
        // ⭐ 创建占位版本：优先使用 API 返回的 asset_id，否则使用 task_id 作为临时 ID
        const assetId = response.asset_id || `temp-${response.task_id}`;
        
        // 使用函数式更新来正确计算版本号（避免连续提交时版本号重复）
        setVideoVersions(prev => {
          // 计算新版本号：当前最大版本号 + 1
          const maxVersion = prev.length > 0 ? Math.max(...prev.map(v => v.version)) : 0;
          const newVersion: MediaVersionItem = {
            asset_id: assetId,
            version: maxVersion + 1,
            status: 'generating',
            is_current: false,
            file_url: null,
            file_path: null,
            thumbnail_url: null,
            model_id: effectiveVideoModel,
            prompt_used: videoPrompt,
            created_at: new Date().toISOString(),
          };
          return [newVersion, ...prev];
        });
        
        // 自动选中新版本，用户可以看到生成进度
        setSelectedVideoAssetId(assetId);
        
      } else {
        console.error('视频生成任务提交失败:', response.error_message);
        // 任务提交失败，从生成中集合移除
        setGeneratingVideoShotIds((prev) => {
          const next = new Set(prev);
          next.delete(shotId);
          return next;
        });
      }
    } catch (err) {
      console.error('视频生成失败:', err);
      // 请求失败，从生成中集合移除
      setGeneratingVideoShotIds((prev) => {
        const next = new Set(prev);
        next.delete(shotId);
        return next;
      });
    }
    // 注意：成功时不在这里清除状态，而是在 SSE 事件回调中处理完成/失败状态
  };

  // 获取当前视频的显示 URL
  const getCurrentVideo = () => {
    if (!selectedShot) return null;

    // 如果选中了特定版本，显示该版本的视频
    if (selectedVideoAssetId && videoVersions.length > 0) {
      const version = videoVersions.find((v) => v.asset_id === selectedVideoAssetId);
      if (version) {
        // 生成中或待处理的版本返回 null，触发加载状态显示
        if (version.status === 'generating' || version.status === 'pending') {
          return null;
        }
        return getDisplayImageUrl(version.file_path, version.file_url);
      }
    }

    return getDisplayImageUrl(selectedShot.shot.video_path, selectedShot.shot.video_url);
  };

  // 获取当前图片的原始路径（用于判断是否为本地文件）
  const getCurrentImagePath = (): string | null => {
    if (!selectedShot) return null;

    // 如果选中了特定版本，返回该版本的路径
    if (selectedImageAssetId && imageVersions.length > 0) {
      const version = imageVersions.find((v) => v.asset_id === selectedImageAssetId);
      if (version?.file_path) return version.file_path;
    }

    return selectedShot.shot.image_path || null;
  };

  // 判断当前图片是否为本地文件
  const isLocalImage = (): boolean => {
    const imagePath = getCurrentImagePath();
    if (!imagePath) return false;
    // 如果不是 http 开头，就是本地路径
    return !imagePath.startsWith('http://') && !imagePath.startsWith('https://');
  };

  // 打开图片所在文件夹（仅本地图片）
  const handleOpenFolder = async () => {
    const imagePath = getCurrentImagePath();
    if (!imagePath) return;

    try {
      // 调用 Electron API 打开文件所在文件夹
      await window.electron?.shell?.showItemInFolder?.(imagePath);
    } catch (error) {
      console.error('打开文件夹失败:', error);
    }
  };

  // 下载远程图片到本地
  const handleDownloadImage = async () => {
    const imageUrl = getCurrentImage();
    if (!imageUrl || !selectedShot) return;

    try {
      // 使用 fetch 获取图片 blob
      const response = await fetch(imageUrl);
      const blob = await response.blob();
      const blobUrl = URL.createObjectURL(blob);

      const link = document.createElement('a');
      link.href = blobUrl;
      link.download = `shot_${selectedShot.scene.scene_id}_${selectedShot.shot.shot_number}.png`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);

      // 释放 blob URL
      URL.revokeObjectURL(blobUrl);
    } catch (error) {
      console.error('下载图片失败:', error);
    }
  };

  // 获取当前显示的图片
  const getCurrentImage = () => {
    if (!selectedShot) return null;

    // 如果选中了特定版本，显示该版本的图片
    if (selectedImageAssetId && imageVersions.length > 0) {
      const version = imageVersions.find((v) => v.asset_id === selectedImageAssetId);
      if (version) {
        // 生成中或待处理的版本返回 null，触发加载状态显示
        if (version.status === 'generating' || version.status === 'pending') {
          return null;
        }
        return getDisplayImageUrl(version.file_path, version.file_url);
      }
    }

    return getDisplayImageUrl(selectedShot.shot.image_path, selectedShot.shot.image_url);
  };

  // 获取当前视频版本的缩略图（用于视频 poster，保持正确的宽高比）
  const getCurrentVideoThumbnail = (): string | null => {
    if (!selectedShot) return null;

    // 如果选中了特定视频版本，优先使用该版本的缩略图
    if (selectedVideoAssetId && videoVersions.length > 0) {
      const version = videoVersions.find((v) => v.asset_id === selectedVideoAssetId);
      if (version && version.status === 'completed') {
        // 优先使用视频的缩略图（与视频宽高比一致）
        if (version.thumbnail_url) {
          return getDisplayImageUrl(null, version.thumbnail_url);
        }
      }
    }

    // 如果没有选中特定版本，尝试从当前版本获取缩略图
    const currentVersion = videoVersions.find((v) => v.is_current && v.status === 'completed');
    if (currentVersion?.thumbnail_url) {
      return getDisplayImageUrl(null, currentVersion.thumbnail_url);
    }

    // 最后回退到镜头的图片（可能宽高比不匹配，但总比没有好）
    return getCurrentImage();
  };

  // 判断当前选中的版本是否正在生成
  const isSelectedVersionGenerating = (): boolean => {
    if (!selectedShot) return false;
    
    if (mediaTypeTab === 'image') {
      // 如果选中了特定版本，只检查该版本的状态
      if (selectedImageAssetId && imageVersions.length > 0) {
        const version = imageVersions.find((v) => v.asset_id === selectedImageAssetId);
        if (version) {
          // 如果选中的版本已完成，即使有其他版本在生成，也不显示加载状态
          return version.status === 'generating' || version.status === 'pending';
        }
        // 如果找不到该版本（可能已被删除），返回 false
        return false;
      }
      // 没有选中特定版本时，检查是否有正在生成的版本
      const hasGeneratingVersion = imageVersions.some(v => v.status === 'generating' || v.status === 'pending');
      if (hasGeneratingVersion) {
        return true;
      }
      // 检查全局生成状态（用于没有 asset_id 的情况）
      return generatingShotIds.has(selectedShot.shot.id);
    } else {
      // 视频版本：相同逻辑
      if (selectedVideoAssetId && videoVersions.length > 0) {
        const version = videoVersions.find((v) => v.asset_id === selectedVideoAssetId);
        if (version) {
          return version.status === 'generating' || version.status === 'pending';
        }
        return false;
      }
      const hasGeneratingVersion = videoVersions.some(v => v.status === 'generating' || v.status === 'pending');
      if (hasGeneratingVersion) {
        return true;
      }
      return generatingVideoShotIds.has(selectedShot.shot.id);
    }
  };

  // 加载中状态
  if (isLoading && scenes.length === 0) {
    return (
      <div className="h-full flex items-center justify-center">
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex flex-col items-center gap-4"
        >
          <div className="relative">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-violet-500/20 to-fuchsia-500/20 flex items-center justify-center border border-violet-500/20">
              <Loader2 className="w-7 h-7 text-violet-400 animate-spin" />
            </div>
          </div>
          <span className="text-white/40 text-sm">正在生成分镜头...</span>
        </motion.div>
      </div>
    );
  }

  // 空状态 - 提供手动添加入口
  if (scenes.length === 0) {
    return (
      <div className="h-full flex flex-col">
        {/* 空状态主体 */}
        <div className="flex-1 flex items-center justify-center">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="text-center"
          >
            <div className="w-20 h-20 rounded-3xl bg-gradient-to-br from-fuchsia-500/10 to-rose-500/10 border border-white/[0.06] flex items-center justify-center mx-auto mb-6">
              <Film size={32} className="text-fuchsia-400/40" />
            </div>
            <p className="text-white/40 text-sm mb-4">暂无分镜头数据</p>
            <p className="text-white/30 text-xs max-w-[280px] leading-relaxed mb-6">
              分镜头需要先有场景数据才能创建。请先在「场景列表」中添加场景，或点击"开始分析"自动生成。
            </p>
            
            {/* 提示信息 */}
            <div className="flex items-center justify-center gap-2 text-white/20 text-xs">
              <Film size={14} />
              <span>分镜头将基于场景自动关联</span>
            </div>
          </motion.div>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* 精简工具栏 */}
      <div className="flex-shrink-0 px-4 py-2.5 border-b border-white/[0.04] flex items-center justify-between">
        {selectedShot ? (
          <div className="flex items-center gap-2">
            <span className="text-white/80 text-sm font-medium">
              S{selectedShot.scene.scene_id}
            </span>
            <span className="text-white/20">›</span>
            <span className="text-fuchsia-400/90 text-sm">
              镜头 {selectedShot.shot.shot_number}
            </span>
          </div>
        ) : (
          <span className="text-white/40 text-sm">选择镜头</span>
        )}

        <div className="flex items-center gap-3">
          {/* 图片设置下拉按钮 */}
          <div className="relative" ref={topImageSettingsRef}>
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => {
                if (!showTopImageSettings) {
                  // 打开时初始化临时状态
                  setTempImageSettings({
                    model: selectedModel,
                    aspectRatio: selectedAspectRatio,
                    size: selectedSize,
                  });
                }
                setShowTopImageSettings(!showTopImageSettings);
                setShowTopVideoSettings(false);
              }}
              className={`flex items-center gap-2 px-3 py-1.5 border rounded-lg text-xs cursor-pointer transition-all ${showTopImageSettings
                ? 'bg-violet-500/10 border-violet-500/30 text-violet-300'
                : 'bg-white/[0.05] hover:bg-white/[0.08] border-white/[0.08] text-white/70'
                }`}
            >
              <ImageIcon size={12} className="text-violet-400" />
              <span className="text-white/40">|</span>
              <span className="max-w-[80px] truncate">
                {isLoadingModels ? '...' : (
                  models.find(m => m.model_id === selectedModel)?.model_name || '即梦 4.5'
                )}
              </span>
              <span className="text-white/20">|</span>
              <span className="text-violet-400/80 font-mono text-[10px]">{selectedAspectRatio}</span>
              <span className="text-white/20">|</span>
              <span className="text-emerald-400/80 font-mono text-[10px]">{selectedSize}</span>
              <ChevronDown size={12} className={`ml-1 transition-transform ${showTopImageSettings ? 'rotate-180' : ''}`} />
            </motion.button>

            {/* 图片设置悬浮窗 */}
            <AnimatePresence>
              {showTopImageSettings && (
                <motion.div
                  initial={{ opacity: 0, y: -10, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -10, scale: 0.95 }}
                  transition={{ duration: 0.15 }}
                  className="absolute right-0 top-full mt-2 w-72 bg-[#1a1a1f]/95 backdrop-blur-md border border-white/[0.1] rounded-xl shadow-2xl shadow-black/50 z-50 overflow-hidden"
                >
                  {/* 标题 */}
                  <div className="px-4 py-2.5 border-b border-white/[0.06] bg-gradient-to-r from-violet-500/10 to-transparent">
                    <div className="flex items-center gap-2">
                      <ImageIcon size={14} className="text-violet-400" />
                      <span className="text-xs font-medium text-white/80">图片生成设置</span>
                    </div>
                  </div>

                  {/* 模型选择 */}
                  <div className="p-3 border-b border-white/[0.06]">
                    <p className="text-[10px] text-white/40 uppercase tracking-wider mb-2 px-1">选择模型</p>
                    <div className="max-h-36 overflow-y-auto storyboard-scrollbar">
                      {models.map((model) => (
                        <motion.button
                          key={model.model_id}
                          whileHover={{ backgroundColor: 'rgba(255,255,255,0.03)' }}
                          onClick={() => setTempImageSettings(prev => prev ? { ...prev, model: model.model_id } : null)}
                          className={`w-full flex items-center gap-3 px-3 py-2 cursor-pointer transition-colors border-b ${tempImageSettings?.model === model.model_id
                            ? 'border-b-violet-400'
                            : 'border-b-transparent hover:border-b-white/10'
                            }`}
                        >
                          <div className="flex-1 text-left">
                            <div className="flex items-center gap-2">
                              <span className={`text-xs font-medium ${tempImageSettings?.model === model.model_id ? 'text-violet-300' : 'text-white/70'
                                }`}>
                                {model.model_name}
                              </span>
                              {model.quality_tier === 'premium' && (
                                <span className="px-1.5 py-0.5 bg-amber-500/20 text-amber-300 text-[8px] rounded font-medium">
                                  PRO
                                </span>
                              )}
                            </div>
                            <p className="text-[10px] text-white/30">{model.provider_name}</p>
                          </div>
                          {tempImageSettings?.model === model.model_id && (
                            <Check size={14} className="text-violet-400" />
                          )}
                        </motion.button>
                      ))}
                    </div>
                  </div>

                  {/* 宽高比 */}
                  <div className="px-3 py-2.5 border-b border-white/[0.06] flex items-center justify-between">
                    <span className="text-[10px] text-white/40">宽高比</span>
                    <div className="flex gap-1">
                      {aspectRatioOptions.map((option) => (
                        <button
                          key={option.value}
                          onClick={() => setTempImageSettings(prev => prev ? { ...prev, aspectRatio: option.value } : null)}
                          className={`px-2 py-1 text-[10px] font-mono rounded cursor-pointer transition-all ${tempImageSettings?.aspectRatio === option.value
                            ? 'text-violet-300 bg-violet-500/15'
                            : 'text-white/50 hover:text-white/70'
                            }`}
                        >
                          {option.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* 分辨率 */}
                  <div className="px-3 py-2.5 border-b border-white/[0.06] flex items-center justify-between">
                    <span className="text-[10px] text-white/40">分辨率</span>
                    <div className="flex gap-1">
                      {sizeOptions.map((option) => (
                        <button
                          key={option.value}
                          onClick={() => setTempImageSettings(prev => prev ? { ...prev, size: option.value } : null)}
                          className={`px-3 py-1 text-xs font-mono rounded cursor-pointer transition-all ${tempImageSettings?.size === option.value
                            ? 'text-emerald-300 bg-emerald-500/15'
                            : 'text-white/50 hover:text-white/70'
                            }`}
                        >
                          {option.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* 保存/取消按钮 */}
                  <div className="px-3 py-2.5 flex items-center justify-end gap-2 bg-white/[0.02]">
                    <button
                      onClick={() => {
                        setTempImageSettings(null);
                        setShowTopImageSettings(false);
                      }}
                      className="px-3 py-1.5 text-[11px] text-white/50 hover:text-white/70 transition-colors cursor-pointer"
                    >
                      取消
                    </button>
                    <button
                      onClick={() => {
                        if (tempImageSettings) {
                          setSelectedModel(tempImageSettings.model);
                          setSelectedAspectRatio(tempImageSettings.aspectRatio as '16:9' | '9:16' | '1:1' | '4:3' | '3:4');
                          setSelectedSize(tempImageSettings.size as '2K' | '4K');
                        }
                        setTempImageSettings(null);
                        setShowTopImageSettings(false);
                      }}
                      className="px-4 py-1.5 text-[11px] bg-violet-500/20 text-violet-300 rounded-md hover:bg-violet-500/30 transition-colors cursor-pointer border border-violet-500/30"
                    >
                      保存设置
                    </button>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* 视频设置下拉按钮 */}
          <div className="relative" ref={topVideoSettingsRef}>
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => {
                if (!showTopVideoSettings) {
                  // 打开时初始化临时状态
                  setTempVideoSettings({
                    model: selectedVideoModel,
                    duration: videoDuration,
                    resolution: videoResolution,
                    orientation: videoOrientation,
                    quality: videoQuality,
                    generateAudio: generateAudio,
                    webSearch: webSearch,
                    aspectRatio: undefined,
                  } as any);
                }
                setShowTopVideoSettings(!showTopVideoSettings);
                setShowTopImageSettings(false);
              }}
              className={`flex items-center gap-2 px-3 py-1.5 border rounded-lg text-xs cursor-pointer transition-all ${showTopVideoSettings
                ? 'bg-fuchsia-500/10 border-fuchsia-500/30 text-fuchsia-300'
                : 'bg-white/[0.05] hover:bg-white/[0.08] border-white/[0.08] text-white/70'
                }`}
            >
              <Video size={12} className="text-fuchsia-400" />
              <span className="text-white/40">|</span>
              <span className="max-w-[80px] truncate">
                {isLoadingVideoModels ? '...' : (
                  videoModels.find(m => m.model_id === selectedVideoModel)?.model_name || 'Seedance'
                )}
              </span>
              {/* 根据模型类型显示不同的参数 */}
              {(() => {
                const isSora2 = selectedVideoModel.startsWith('sora2');
                const isVeo = selectedVideoModel.startsWith('veo');
                
                if (isSora2) {
                  // Sora2: 显示方向、时长和清晰度
                  return (
                    <>
                      <span className="text-white/20">|</span>
                      <span className="text-fuchsia-400/80 font-mono text-[10px]">
                        {videoOrientation === 'portrait' ? '竖屏' : '横屏'}
                      </span>
                      <span className="text-white/20">|</span>
                      <span className="text-amber-400/80 font-mono text-[10px]">{videoDuration}s</span>
                      <span className="text-white/20">|</span>
                      <span className="text-emerald-400/80 font-mono text-[10px]">
                        {videoQuality === 'sd' ? '标清' : '高清'}
                      </span>
                    </>
                  );
                } else if (isVeo) {
                  // Veo: 显示质量和分辨率
                  return (
                    <>
                      <span className="text-white/20">|</span>
                      <span className="text-fuchsia-400/80 font-mono text-[10px]">
                        {videoQuality === 'standard' ? '标准' : 'Pro'}
                      </span>
                      <span className="text-white/20">|</span>
                      <span className="text-emerald-400/80 font-mono text-[10px]">{videoResolution}</span>
                    </>
                  );
                } else {
                  const isSeedance2 = selectedVideoModel === 'seedance-2.0';
                  return (
                    <>
                      <span className="text-white/20">|</span>
                      <span className="text-fuchsia-400/80 font-mono text-[10px]">
                        {videoDuration === '-1' ? '智能' : `${videoDuration}s`}
                      </span>
                      <span className="text-white/20">|</span>
                      <span className="text-emerald-400/80 font-mono text-[10px]">{videoResolution}</span>
                      {isSeedance2 && generateAudio && (
                        <>
                          <span className="text-white/20">|</span>
                          <span className="text-amber-400/80 text-[9px]">有声</span>
                        </>
                      )}
                      {isSeedance2 && webSearch && (
                        <>
                          <span className="text-white/20">|</span>
                          <span className="text-cyan-400/80 text-[9px]">搜索</span>
                        </>
                      )}
                    </>
                  );
                }
              })()}
              <ChevronDown size={12} className={`ml-1 transition-transform ${showTopVideoSettings ? 'rotate-180' : ''}`} />
            </motion.button>

            {/* 视频设置悬浮窗 */}
            <AnimatePresence>
              {showTopVideoSettings && (
                <motion.div
                  initial={{ opacity: 0, y: -10, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -10, scale: 0.95 }}
                  transition={{ duration: 0.15 }}
                  className="absolute right-0 top-full mt-2 w-72 bg-[#1a1a1f]/95 backdrop-blur-md border border-white/[0.1] rounded-xl shadow-2xl shadow-black/50 z-50 overflow-hidden"
                >
                  {/* 标题 */}
                  <div className="px-4 py-2.5 border-b border-white/[0.06] bg-gradient-to-r from-fuchsia-500/10 to-transparent">
                    <div className="flex items-center gap-2">
                      <Video size={14} className="text-fuchsia-400" />
                      <span className="text-xs font-medium text-white/80">视频生成设置</span>
                    </div>
                  </div>

                  {/* 模型选择 */}
                  <div className="p-3 border-b border-white/[0.06]">
                    <p className="text-[10px] text-white/40 uppercase tracking-wider mb-2 px-1">选择模型</p>
                    <div className="max-h-36 overflow-y-auto storyboard-scrollbar">
                      {videoModels.map((model) => (
                        <motion.button
                          key={model.model_id}
                          whileHover={{ backgroundColor: 'rgba(255,255,255,0.03)' }}
                          onClick={() => {
                            setTempVideoSettings(prev => prev ? {
                              ...prev,
                              model: model.model_id,
                              duration: model.default_duration || prev.duration,
                              resolution: model.default_resolution || prev.resolution,
                              quality: model.default_quality || prev.quality,
                              generateAudio: model.default_generate_audio ?? prev.generateAudio,
                            } : null);
                          }}
                          className={`w-full flex items-center gap-3 px-3 py-2 cursor-pointer transition-colors border-b ${tempVideoSettings?.model === model.model_id
                            ? 'border-b-fuchsia-400'
                            : 'border-b-transparent hover:border-b-white/10'
                            }`}
                        >
                          <div className="flex-1 text-left">
                            <div className="flex items-center gap-2">
                              <span className={`text-xs font-medium ${tempVideoSettings?.model === model.model_id ? 'text-fuchsia-300' : 'text-white/70'
                                }`}>
                                {model.model_name}
                              </span>
                              {model.quality_tier === 'high' && (
                                <span className="px-1.5 py-0.5 bg-fuchsia-500/20 text-fuchsia-300 text-[8px] rounded font-medium">
                                  PRO
                                </span>
                              )}
                              {model.supports_audio && (
                                <span className="px-1.5 py-0.5 bg-emerald-500/20 text-emerald-300 text-[8px] rounded font-medium">
                                  音频
                                </span>
                              )}
                            </div>
                            <p className="text-[10px] text-white/30">{model.provider_name}</p>
                          </div>
                          {tempVideoSettings?.model === model.model_id && (
                            <Check size={14} className="text-fuchsia-400" />
                          )}
                        </motion.button>
                      ))}
                    </div>
                  </div>

                  {/* 视频参数 - 根据模型动态显示 */}
                  {(() => {
                    const currentTempModel = tempVideoSettings?.model || selectedVideoModel;
                    const currentVideoModel = videoModels.find(m => m.model_id === currentTempModel);
                    const isSora2 = currentTempModel.startsWith('sora2');
                    const isVeo = currentTempModel.startsWith('veo');
                    const durations = currentVideoModel?.supported_durations;
                    const resolutions = currentVideoModel?.supported_resolutions || ['480p', '720p', '1080p'];
                    const supportsAudio = currentVideoModel?.supports_audio ?? false;
                    const qualities = currentVideoModel?.supported_qualities;

                    if (isSora2) {
                      const orientations = currentVideoModel?.supported_orientations || ['portrait', 'landscape'];
                      const sora2Durations = currentVideoModel?.supported_durations || ['10', '15', '25'];
                      const sora2Qualities = qualities || ['sd', 'hd'];
                      return (
                        <div className="p-3 space-y-3 border-b border-white/[0.06]">
                          {/* 方向 */}
                          <div className="flex items-center justify-between">
                            <span className="text-[10px] text-white/40">方向</span>
                            <div className="flex gap-1">
                              {orientations.map((o: string) => (
                                <button
                                  key={o}
                                  onClick={() => setTempVideoSettings(prev => prev ? { ...prev, orientation: o as 'portrait' | 'landscape' } : null)}
                                  className={`px-2 py-1 text-[10px] rounded transition-all cursor-pointer ${tempVideoSettings?.orientation === o
                                    ? 'bg-fuchsia-500/30 text-fuchsia-300 border border-fuchsia-500/40'
                                    : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08]'
                                    }`}
                                >
                                  {o === 'portrait' ? '竖屏' : '横屏'}
                                </button>
                              ))}
                            </div>
                          </div>
                          {/* 时长 */}
                          <div className="flex items-center justify-between">
                            <span className="text-[10px] text-white/40">时长</span>
                            <div className="flex gap-1">
                              {sora2Durations.map((d: string) => {
                                // 25s 只支持 hd，但 hd 暂不可用，所以 25s 也禁用
                                const is25sDisabled = d === '25';
                                const isDisabled = is25sDisabled || (d === '10' && tempVideoSettings?.quality === 'hd');
                                return (
                                  <button
                                    key={d}
                                    onClick={() => {
                                      if (isDisabled) return;
                                      setTempVideoSettings(prev => prev ? { 
                                        ...prev, 
                                        duration: d,
                                        quality: d === '10' ? 'sd' : prev.quality
                                      } : null);
                                    }}
                                    disabled={isDisabled}
                                    title={is25sDisabled ? '暂不可用（需要高清模式）' : undefined}
                                    className={`px-2 py-1 text-[10px] rounded transition-all ${
                                      isDisabled
                                        ? 'bg-white/[0.02] text-white/30 cursor-not-allowed'
                                        : tempVideoSettings?.duration === d
                                          ? 'bg-amber-500/30 text-amber-300 border border-amber-500/40 cursor-pointer'
                                          : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08] cursor-pointer'
                                    }`}
                                  >
                                    {d}s
                                  </button>
                                );
                              })}
                            </div>
                          </div>
                          {/* 清晰度 */}
                          <div className="flex items-center justify-between">
                            <span className="text-[10px] text-white/40">清晰度</span>
                            <div className="flex gap-1">
                              {sora2Qualities.map((q: string) => {
                                const isHd = q === 'hd';
                                const isDisabled = isHd; // Sora2 暂不支持高清
                                return (
                                  <button
                                    key={q}
                                    onClick={() => !isDisabled && setTempVideoSettings(prev => prev ? { ...prev, quality: q } : null)}
                                    disabled={isDisabled}
                                    title={isDisabled ? '暂不可用' : undefined}
                                    className={`px-2 py-1 text-[10px] rounded transition-all ${
                                      isDisabled
                                        ? 'bg-white/[0.02] text-white/30 cursor-not-allowed'
                                        : tempVideoSettings?.quality === q
                                          ? 'bg-fuchsia-500/30 text-fuchsia-300 border border-fuchsia-500/40 cursor-pointer'
                                          : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08] cursor-pointer'
                                    }`}
                                  >
                                    {q === 'sd' ? '标清' : '高清'}
                                  </button>
                                );
                              })}
                            </div>
                          </div>
                        </div>
                      );
                    }

                    // Veo 模型：只显示质量和分辨率，不显示时长
                    if (isVeo) {
                      const veoQualities = qualities || ['standard', 'pro'];
                      return (
                        <div className="p-3 space-y-3 border-b border-white/[0.06]">
                          {/* 质量 */}
                          <div className="flex items-center justify-between">
                            <span className="text-[10px] text-white/40">质量</span>
                            <div className="flex gap-1">
                              {veoQualities.map((q: string) => (
                                <button
                                  key={q}
                                  onClick={() => setTempVideoSettings(prev => prev ? { ...prev, quality: q } : null)}
                                  className={`px-2 py-1 text-[10px] rounded transition-all cursor-pointer ${tempVideoSettings?.quality === q
                                    ? 'bg-fuchsia-500/30 text-fuchsia-300 border border-fuchsia-500/40'
                                    : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08]'
                                    }`}
                                >
                                  {q === 'standard' ? '标准' : 'Pro'}
                                </button>
                              ))}
                            </div>
                          </div>
                          {/* 分辨率 */}
                          <div className="flex items-center justify-between">
                            <span className="text-[10px] text-white/40">分辨率</span>
                            <div className="flex gap-1">
                              {resolutions.map((r) => (
                                <button
                                  key={r}
                                  onClick={() => setTempVideoSettings(prev => prev ? { ...prev, resolution: r } : null)}
                                  className={`px-2 py-1 text-[10px] rounded transition-all cursor-pointer ${tempVideoSettings?.resolution === r
                                    ? 'bg-fuchsia-500/30 text-fuchsia-300 border border-fuchsia-500/40'
                                    : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08]'
                                    }`}
                                >
                                  {getResolutionLabel(r)}
                                </button>
                              ))}
                            </div>
                          </div>
                        </div>
                      );
                    }

                    const isSeedance2 = currentTempModel === 'seedance-2.0';
                    const seedanceFeatures = currentVideoModel?.supported_features || [];
                    const aspectRatios = currentVideoModel?.supported_aspect_ratios || ['16:9', '9:16', '1:1'];

                    return (
                      <div className="p-3 space-y-3 border-b border-white/[0.06]">
                        {/* 时长 - 只有配置了 supported_durations 才显示 */}
                        {durations && durations.length > 0 && (
                          <div className="flex items-center justify-between">
                            <span className="text-[10px] text-white/40">时长</span>
                            <div className="flex gap-1 flex-wrap justify-end">
                              {(durations.length > 6
                                ? durations.filter((d: string) => ['-1', '4', '5', '8', '10', '12', '15'].includes(d))
                                : durations
                              ).map((d: string) => (
                                <button
                                  key={d}
                                  onClick={() => setTempVideoSettings(prev => prev ? { ...prev, duration: d } : null)}
                                  className={`px-2 py-1 text-[10px] rounded transition-all cursor-pointer ${tempVideoSettings?.duration === d
                                    ? 'bg-fuchsia-500/30 text-fuchsia-300 border border-fuchsia-500/40'
                                    : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08]'
                                    }`}
                                >
                                  {d === '-1' ? '智能' : `${d}s`}
                                </button>
                              ))}
                            </div>
                          </div>
                        )}
                        {/* 宽高比 - Seedance 2.0 支持更多比例 */}
                        {isSeedance2 && aspectRatios.length > 0 && (
                          <div className="flex items-center justify-between">
                            <span className="text-[10px] text-white/40">比例</span>
                            <div className="flex gap-1 flex-wrap justify-end">
                              {aspectRatios.filter((r: string) => r !== 'adaptive').map((r: string) => (
                                <button
                                  key={r}
                                  onClick={() => setTempVideoSettings(prev => prev ? { ...prev, aspectRatio: r } : null)}
                                  className={`px-2 py-1 text-[10px] rounded transition-all cursor-pointer ${
                                    (tempVideoSettings as any)?.aspectRatio === r
                                      ? 'bg-fuchsia-500/30 text-fuchsia-300 border border-fuchsia-500/40'
                                      : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08]'
                                  }`}
                                >
                                  {r}
                                </button>
                              ))}
                            </div>
                          </div>
                        )}
                        {/* 分辨率 */}
                        <div className="flex items-center justify-between">
                          <span className="text-[10px] text-white/40">分辨率</span>
                          <div className="flex gap-1">
                            {resolutions.map((r) => (
                              <button
                                key={r}
                                onClick={() => setTempVideoSettings(prev => prev ? { ...prev, resolution: r } : null)}
                                className={`px-2 py-1 text-[10px] rounded transition-all cursor-pointer ${tempVideoSettings?.resolution === r
                                  ? 'bg-fuchsia-500/30 text-fuchsia-300 border border-fuchsia-500/40'
                                  : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08]'
                                  }`}
                              >
                                {getResolutionLabel(r)}
                              </button>
                            ))}
                          </div>
                        </div>
                        {/* 有声视频开关 - Seedance 2.0 默认支持 */}
                        {(supportsAudio || isSeedance2) && (
                          <div className="flex items-center justify-between">
                            <span className="text-[10px] text-white/40">有声视频</span>
                            <button
                              onClick={() => setTempVideoSettings(prev => prev ? { ...prev, generateAudio: !prev.generateAudio } : null)}
                              className={`relative w-9 h-5 rounded-full transition-all cursor-pointer ${tempVideoSettings?.generateAudio ? 'bg-fuchsia-500/50' : 'bg-white/10'
                                }`}
                            >
                              <motion.div
                                animate={{ x: tempVideoSettings?.generateAudio ? 18 : 2 }}
                                className="absolute top-0.5 w-4 h-4 rounded-full bg-white shadow-sm"
                              />
                            </button>
                          </div>
                        )}
                        {/* 联网搜索 - Seedance 2.0 独有 */}
                        {isSeedance2 && seedanceFeatures.includes('web_search') && (
                          <div className="flex items-center justify-between">
                            <span className="text-[10px] text-white/40">联网搜索</span>
                            <button
                              onClick={() => setTempVideoSettings(prev => prev ? { ...prev, webSearch: !(prev as any).webSearch } : null)}
                              className={`relative w-9 h-5 rounded-full transition-all cursor-pointer ${(tempVideoSettings as any)?.webSearch ? 'bg-cyan-500/50' : 'bg-white/10'
                                }`}
                            >
                              <motion.div
                                animate={{ x: (tempVideoSettings as any)?.webSearch ? 18 : 2 }}
                                className="absolute top-0.5 w-4 h-4 rounded-full bg-white shadow-sm"
                              />
                            </button>
                          </div>
                        )}
                        {/* Seedance 2.0 功能标签 */}
                        {isSeedance2 && (
                          <div className="flex flex-wrap gap-1 pt-1">
                            {seedanceFeatures.includes('multi_ref') && (
                              <span className="px-1.5 py-0.5 text-[9px] bg-purple-500/15 text-purple-300 rounded border border-purple-500/20">多模态参考</span>
                            )}
                            {seedanceFeatures.includes('video_edit') && (
                              <span className="px-1.5 py-0.5 text-[9px] bg-blue-500/15 text-blue-300 rounded border border-blue-500/20">视频编辑</span>
                            )}
                            {seedanceFeatures.includes('video_extend') && (
                              <span className="px-1.5 py-0.5 text-[9px] bg-green-500/15 text-green-300 rounded border border-green-500/20">视频延长</span>
                            )}
                            {seedanceFeatures.includes('audio_gen') && (
                              <span className="px-1.5 py-0.5 text-[9px] bg-amber-500/15 text-amber-300 rounded border border-amber-500/20">有声视频</span>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })()}

                  {/* 保存/取消按钮 */}
                  <div className="px-3 py-2.5 flex items-center justify-end gap-2 bg-white/[0.02]">
                    <button
                      onClick={() => {
                        setTempVideoSettings(null);
                        setShowTopVideoSettings(false);
                      }}
                      className="px-3 py-1.5 text-[11px] text-white/50 hover:text-white/70 transition-colors cursor-pointer"
                    >
                      取消
                    </button>
                    <button
                      onClick={() => {
                        if (tempVideoSettings) {
                          setSelectedVideoModel(tempVideoSettings.model);
                          setVideoDuration(tempVideoSettings.duration);
                          setVideoResolution(tempVideoSettings.resolution);
                          setVideoOrientation(tempVideoSettings.orientation);
                          setVideoQuality(tempVideoSettings.quality);
                          setGenerateAudio(tempVideoSettings.generateAudio);
                          if ((tempVideoSettings as any).webSearch !== undefined) {
                            setWebSearch((tempVideoSettings as any).webSearch);
                          }
                        }
                        setTempVideoSettings(null);
                        setShowTopVideoSettings(false);
                      }}
                      className="px-4 py-1.5 text-[11px] bg-fuchsia-500/20 text-fuchsia-300 rounded-md hover:bg-fuchsia-500/30 transition-colors cursor-pointer border border-fuchsia-500/30"
                    >
                      保存设置
                    </button>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* 批量生成区域：倍数选择 + 下拉菜单 */}
          <div className="flex items-center gap-1.5">
            {/* 批量倍数选择器 */}
            <div className="relative" ref={batchMultiplierDropdownRef}>
              <button
                onClick={() => setShowBatchMultiplierDropdown(!showBatchMultiplierDropdown)}
                disabled={isBatchGenerating}
                className="flex items-center gap-1 px-2.5 py-1.5 bg-white/[0.06] hover:bg-white/[0.1] border border-white/[0.08] rounded-full text-white/60 text-xs font-medium transition-colors cursor-pointer disabled:opacity-50"
              >
                <span>x{batchMultiplier}</span>
                <ChevronDown size={10} className={`transition-transform ${showBatchMultiplierDropdown ? 'rotate-180' : ''}`} />
              </button>
              <AnimatePresence>
                {showBatchMultiplierDropdown && (
                  <motion.div
                    initial={{ opacity: 0, y: -4, scale: 0.95 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: -4, scale: 0.95 }}
                    transition={{ duration: 0.12 }}
                    className="absolute top-full left-0 mt-1 bg-[#1a1a1f]/95 backdrop-blur-md border border-white/[0.1] rounded-lg shadow-xl overflow-hidden z-50"
                  >
                    {[1, 2, 3, 4, 5].map((num) => (
                      <button
                        key={num}
                        onClick={() => {
                          setBatchMultiplier(num);
                          setShowBatchMultiplierDropdown(false);
                        }}
                        className={`w-full px-4 py-1.5 text-xs text-left transition-colors cursor-pointer
                          ${batchMultiplier === num ? 'bg-violet-500/20 text-violet-400' : 'text-white/70 hover:bg-white/[0.06]'}`}
                      >
                        x{num}
                      </button>
                    ))}
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* 批量生成按钮 */}
            <div className="relative" ref={batchMenuRef}>
              <motion.button
                whileHover={{ scale: 1.02, y: -1 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => setShowBatchMenu(!showBatchMenu)}
                disabled={isBatchGenerating}
                className="flex items-center gap-1.5 px-4 py-1.5 bg-gradient-to-r from-violet-600 to-fuchsia-600 hover:from-violet-500 hover:to-fuchsia-500 text-white text-xs font-medium rounded-full disabled:opacity-50 disabled:cursor-not-allowed transition-all cursor-pointer shadow-lg shadow-violet-500/20"
              >
                {isBatchGenerating ? (
                  <>
                    <Loader2 size={12} className="animate-spin" />
                    <span>正在生成...</span>
                  </>
                ) : (
                  <>
                    <span>批量生成 ({allShots.length * batchMultiplier})</span>
                    <ChevronDown size={12} className={`transition-transform ${showBatchMenu ? 'rotate-180' : ''}`} />
                  </>
                )}
              </motion.button>

              {/* 下拉菜单 */}
              <AnimatePresence>
                {showBatchMenu && !isBatchGenerating && (
                  <motion.div
                    initial={{ opacity: 0, y: -10, scale: 0.95 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: -10, scale: 0.95 }}
                    transition={{ duration: 0.15 }}
                    className="absolute right-0 mt-2 w-56 bg-[#1a1a1f]/95 backdrop-blur-md border border-white/[0.1] rounded-xl shadow-2xl shadow-black/50 overflow-hidden z-50"
                  >
                    {/* 图片部分 */}
                    <div className="px-3 py-1.5 text-[10px] text-white/40 uppercase tracking-wider">图片</div>
                    <button
                      onClick={() => {
                        setPendingBatchType('image_pending');
                        setShowBatchConfirm(true);
                        setShowBatchMenu(false);
                      }}
                      disabled={batchStats.pendingImageCount === 0}
                      className="w-full px-4 py-2 text-left text-sm text-white/90 hover:bg-white/10 disabled:opacity-40 disabled:cursor-not-allowed transition-colors flex items-center justify-between cursor-pointer"
                    >
                      <span>批量图片生成</span>
                      <span className={`text-xs px-2 py-0.5 rounded-full ${batchStats.pendingImageCount > 0 ? 'text-violet-400 bg-violet-500/20' : 'text-white/30 bg-white/5'}`}>
                        {batchStats.pendingImageCount * batchMultiplier}
                      </span>
                    </button>
                    <button
                      onClick={() => {
                        setPendingBatchType('image_all');
                        setShowBatchConfirm(true);
                        setShowBatchMenu(false);
                      }}
                      className="w-full px-4 py-2 text-left text-sm text-white/90 hover:bg-white/10 transition-colors flex items-center justify-between cursor-pointer"
                    >
                      <span>批量图片重绘</span>
                      <span className="text-xs text-fuchsia-400 bg-fuchsia-500/20 px-2 py-0.5 rounded-full">
                        {batchStats.totalShotCount * batchMultiplier}
                      </span>
                    </button>

                    {/* 分隔线 + 视频部分 */}
                    <div className="border-t border-white/10 my-1" />
                    <div className="px-3 py-1.5 text-[10px] text-white/40 uppercase tracking-wider">视频</div>
                    <button
                      onClick={() => {
                        setPendingBatchType('video_pending');
                        setShowBatchConfirm(true);
                        setShowBatchMenu(false);
                      }}
                      disabled={batchStats.pendingVideoCount === 0}
                      className="w-full px-4 py-2 text-left text-sm text-white/90 hover:bg-white/10 disabled:opacity-40 disabled:cursor-not-allowed transition-colors flex items-center justify-between cursor-pointer"
                    >
                      <span>批量视频生成</span>
                      <span className={`text-xs px-2 py-0.5 rounded-full ${batchStats.pendingVideoCount > 0 ? 'text-emerald-400 bg-emerald-500/20' : 'text-white/30 bg-white/5'}`}>
                        {batchStats.pendingVideoCount * batchMultiplier}
                      </span>
                    </button>
                    <button
                      onClick={() => {
                        setPendingBatchType('video_all');
                        setShowBatchConfirm(true);
                        setShowBatchMenu(false);
                      }}
                      disabled={batchStats.totalVideoCount === 0}
                      className="w-full px-4 py-2 text-left text-sm text-white/90 hover:bg-white/10 disabled:opacity-40 disabled:cursor-not-allowed transition-colors flex items-center justify-between cursor-pointer"
                    >
                      <span>批量视频重绘</span>
                      <span className={`text-xs px-2 py-0.5 rounded-full ${batchStats.totalVideoCount > 0 ? 'text-amber-400 bg-amber-500/20' : 'text-white/30 bg-white/5'}`}>
                        {batchStats.totalVideoCount * batchMultiplier}
                      </span>
                    </button>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>
        </div>
      </div>

      {/* 主内容区 - 新布局：左侧媒体面板 + 中间预览区 */}
      <div className="flex-1 flex overflow-hidden">
        {/* 左侧：媒体控制面板 */}
        <div className="w-[340px] flex-shrink-0 border-r border-white/[0.06] bg-[#0c0c0e] flex flex-col">
          {/* 顶部：主 Tab 切换 */}
          <div className="flex-shrink-0 border-b border-white/[0.06]">
            {/* 主功能 Tab 切换 */}
            <div className="flex">
              <button
                onClick={() => setMediaTypeTab('image')}
                className={`flex-1 flex items-center justify-center gap-2 px-4 py-2.5 text-xs font-medium transition-all cursor-pointer border-b-2 ${mediaTypeTab === 'image'
                  ? 'text-violet-400 bg-violet-500/5 border-violet-500'
                  : 'text-white/40 hover:text-white/60 border-transparent hover:bg-white/[0.02]'
                  }`}
              >
                <ImageIcon size={14} />
                <span>图片生成</span>
              </button>
              <button
                onClick={() => setMediaTypeTab('video')}
                className={`flex-1 flex items-center justify-center gap-2 px-4 py-2.5 text-xs font-medium transition-all cursor-pointer border-b-2 ${mediaTypeTab === 'video'
                  ? 'text-fuchsia-400 bg-fuchsia-500/5 border-fuchsia-500'
                  : 'text-white/40 hover:text-white/60 border-transparent hover:bg-white/[0.02]'
                  }`}
              >
                <Video size={14} />
                <span>视频生成</span>
              </button>
            </div>
          </div>

          {/* 镜头标题栏 */}
          {selectedShot && (
            <div className="flex-shrink-0 px-4 py-3 border-b border-white/[0.06] bg-[#0c0c0e]">
              <span className="text-sm font-medium text-white">
                S{selectedShot.scene.scene_id} 镜头{selectedShot.shot.shot_number}
              </span>
            </div>
          )}

          {/* 滚动内容区 */}
          <div className="flex-1 overflow-y-auto storyboard-scrollbar relative">
            {selectedShot ? (
              <>
                <div className="p-4 pb-20 space-y-4">
                  {/* ========== 图片生成模式 ========== */}
                  {mediaTypeTab === 'image' && (
                    <>
                      {/* 图片模型选择器 - 放在最上面 */}
                      <div className="space-y-2 pb-2 border-b border-white/[0.04]">
                        <div className="text-[10px] text-white/40 uppercase tracking-wider">图片模型</div>
                        <div className="relative" ref={modelDropdownRef}>
                          <motion.button
                            whileHover={{ scale: 1.01 }}
                            whileTap={{ scale: 0.99 }}
                            onClick={() => setShowModelDropdown(!showModelDropdown)}
                            className="w-full flex items-center justify-between gap-2 px-3 py-2.5 bg-white/[0.04] hover:bg-white/[0.06] border border-white/[0.08] rounded-lg text-xs text-white/70 cursor-pointer transition-colors"
                          >
                            <div className="flex items-center gap-2">
                              <Settings size={12} className="text-violet-400" />
                              <span className="truncate">
                                {isLoadingModels ? '加载中...' : (
                                  models.find(m => m.model_id === (shotLocalModel || selectedModel))?.model_name || (shotLocalModel || selectedModel)
                                )}
                              </span>
                            </div>
                            <ChevronDown size={12} className={`transition-transform ${showModelDropdown ? 'rotate-180' : ''}`} />
                          </motion.button>

                          {/* 图片模型下拉菜单 */}
                          <AnimatePresence>
                            {showModelDropdown && (
                              <motion.div
                                initial={{ opacity: 0, y: -10, scale: 0.95 }}
                                animate={{ opacity: 1, y: 0, scale: 1 }}
                                exit={{ opacity: 0, y: -10, scale: 0.95 }}
                                transition={{ duration: 0.15 }}
                                className="absolute left-0 right-0 top-full mt-1 bg-[#1a1a1f] border border-white/[0.1] rounded-xl shadow-2xl shadow-black/50 z-50 overflow-hidden"
                              >
                                <div className="p-2 border-b border-white/[0.06]">
                                  <p className="text-[10px] text-white/40 uppercase tracking-wider px-2">选择图片模型</p>
                                </div>
                                <div className="max-h-48 overflow-y-auto storyboard-scrollbar p-1">
                                  {models.map((model) => (
                                    <motion.button
                                      key={model.model_id}
                                      whileHover={{ backgroundColor: 'rgba(255,255,255,0.05)' }}
                                      onClick={() => {
                                        handleSetShotImageModel(model.model_id);
                                        setShowModelDropdown(false);
                                      }}
                                      className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg cursor-pointer transition-colors ${(shotLocalModel || selectedModel) === model.model_id
                                        ? 'bg-violet-500/20 border border-violet-500/30'
                                        : 'hover:bg-white/[0.03]'
                                        }`}
                                    >
                                      <div className="flex-1 text-left">
                                        <div className="flex items-center gap-2">
                                          <span className={`text-xs font-medium ${(shotLocalModel || selectedModel) === model.model_id ? 'text-violet-300' : 'text-white/80'
                                            }`}>
                                            {model.model_name}
                                          </span>
                                          {model.quality_tier === 'premium' && (
                                            <span className="px-1.5 py-0.5 bg-amber-500/20 text-amber-300 text-[8px] rounded font-medium">
                                              PRO
                                            </span>
                                          )}
                                        </div>
                                        <p className="text-[10px] text-white/40 mt-0.5">{model.provider_name}</p>
                                      </div>
                                      {(shotLocalModel || selectedModel) === model.model_id && (
                                        <Check size={14} className="text-violet-400" />
                                      )}
                                    </motion.button>
                                  ))}
                                </div>
                              </motion.div>
                            )}
                          </AnimatePresence>
                        </div>
                      </div>

                      {/* 关联元素参考图 */}
                      <div className="pb-2 border-b border-white/[0.04]" ref={addReferenceDropdownRef}>
                        <div className="flex items-center justify-between mb-2">
                          <div className="text-[10px] text-white/40 uppercase tracking-wider">关联元素参考图</div>
                          <div className="flex items-center gap-2">
                            {shotReferences && (
                              <span className="text-[9px] text-white/30">
                                {enabledReferenceIds.characters.size + enabledReferenceIds.scenes.size + enabledReferenceIds.props.size}/
                                {shotReferences.characters.filter(c => c.has_image).length + 
                                 shotReferences.scenes.filter(s => s.has_image).length + 
                                 shotReferences.props.filter(p => p.has_image).length} 启用
                              </span>
                            )}
                            {/* 添加角色按钮 */}
                            <div className="relative">
                              <motion.button
                                whileHover={{ scale: 1.05 }}
                                whileTap={{ scale: 0.95 }}
                                onClick={() => setShowAddReferenceDropdown(showAddReferenceDropdown === 'characters' ? null : 'characters')}
                                disabled={isAddingReference}
                                className="flex items-center gap-1 px-1.5 py-0.5 rounded text-[9px] bg-violet-500/10 hover:bg-violet-500/20 text-violet-400 border border-violet-500/20 cursor-pointer disabled:opacity-50"
                                title="添加角色"
                              >
                                <Plus size={10} />
                                <span>角色</span>
                              </motion.button>
                              {/* 角色下拉菜单 */}
                              <AnimatePresence>
                                {showAddReferenceDropdown === 'characters' && (
                                  <motion.div
                                    initial={{ opacity: 0, y: -8 }}
                                    animate={{ opacity: 1, y: 0 }}
                                    exit={{ opacity: 0, y: -8 }}
                                    className="absolute right-0 top-full mt-1 w-48 max-h-48 overflow-y-auto bg-[#1a1a1f] border border-white/10 rounded-lg shadow-xl z-50 storyboard-scrollbar"
                                  >
                                    {getAvailableCharacters().length > 0 ? (
                                      getAvailableCharacters().map(char => (
                                        <button
                                          key={char.id}
                                          onClick={() => handleAddCharacterReference(char.id)}
                                          className="w-full flex items-center gap-2 px-3 py-2 text-left hover:bg-white/5 transition-colors cursor-pointer"
                                        >
                                          {char.front_image_url || char.front_image_path ? (
                                            <img src={getDisplayImageUrl(char.front_image_path, char.front_image_url) || ''} alt={char.name} className="w-6 h-6 rounded object-cover" />
                                          ) : (
                                            <div className="w-6 h-6 rounded bg-white/10 flex items-center justify-center text-[10px]">👤</div>
                                          )}
                                          <span className="text-xs text-white/70 truncate">{char.name}</span>
                                        </button>
                                      ))
                                    ) : (
                                      <div className="px-3 py-2 text-[10px] text-white/40">所有角色已关联</div>
                                    )}
                                  </motion.div>
                                )}
                              </AnimatePresence>
                            </div>
                            {/* 添加道具按钮 */}
                            <div className="relative">
                              <motion.button
                                whileHover={{ scale: 1.05 }}
                                whileTap={{ scale: 0.95 }}
                                onClick={() => setShowAddReferenceDropdown(showAddReferenceDropdown === 'props' ? null : 'props')}
                                disabled={isAddingReference}
                                className="flex items-center gap-1 px-1.5 py-0.5 rounded text-[9px] bg-amber-500/10 hover:bg-amber-500/20 text-amber-400 border border-amber-500/20 cursor-pointer disabled:opacity-50"
                                title="添加道具"
                              >
                                <Plus size={10} />
                                <span>道具</span>
                              </motion.button>
                              {/* 道具下拉菜单 */}
                              <AnimatePresence>
                                {showAddReferenceDropdown === 'props' && (
                                  <motion.div
                                    initial={{ opacity: 0, y: -8 }}
                                    animate={{ opacity: 1, y: 0 }}
                                    exit={{ opacity: 0, y: -8 }}
                                    className="absolute right-0 top-full mt-1 w-48 max-h-48 overflow-y-auto bg-[#1a1a1f] border border-white/10 rounded-lg shadow-xl z-50 storyboard-scrollbar"
                                  >
                                    {getAvailableProps().length > 0 ? (
                                      getAvailableProps().map(prop => (
                                        <button
                                          key={prop.id}
                                          onClick={() => handleAddPropReference(prop.id)}
                                          className="w-full flex items-center gap-2 px-3 py-2 text-left hover:bg-white/5 transition-colors cursor-pointer"
                                        >
                                          {prop.image_url || prop.image_path ? (
                                            <img src={getDisplayImageUrl(prop.image_path, prop.image_url) || ''} alt={prop.name} className="w-6 h-6 rounded object-cover" />
                                          ) : (
                                            <div className="w-6 h-6 rounded bg-white/10 flex items-center justify-center text-[10px]">📦</div>
                                          )}
                                          <span className="text-xs text-white/70 truncate">{prop.name}</span>
                                        </button>
                                      ))
                                    ) : (
                                      <div className="px-3 py-2 text-[10px] text-white/40">所有道具已关联</div>
                                    )}
                                  </motion.div>
                                )}
                              </AnimatePresence>
                            </div>
                          </div>
                        </div>
                        
                        {isLoadingReferences ? (
                          <div className="flex items-center gap-2 text-white/30 text-xs py-2">
                            <Loader2 size={12} className="animate-spin" />
                            <span>加载中...</span>
                          </div>
                        ) : shotReferences && (shotReferences.characters.length > 0 || shotReferences.scenes.length > 0 || shotReferences.props.length > 0) ? (
                          <div className="space-y-1.5 max-h-36 overflow-y-auto storyboard-scrollbar">
                            {/* 角色参考图 - 过滤掉已删除的 */}
                            {shotReferences.characters
                              .filter((char) => !removedReferenceIds.characters.has(char.id))
                              .map((char) => {
                              const isEnabled = enabledReferenceIds.characters.has(char.id);
                              const displayUrl = char.image_url || (char.image_path ? getDisplayImageUrl(null, char.image_path) : null);
                              
                              return (
                                <div
                                  key={`ref-char-${char.id}`}
                                  className={`flex items-center gap-2 px-2 py-1.5 rounded-lg transition-colors group
                                    ${isEnabled ? 'bg-violet-500/10 border border-violet-500/20' : 'bg-white/[0.02] border border-white/[0.04]'}
                                    ${char.has_image ? 'cursor-pointer hover:bg-violet-500/15' : ''}`}
                                  onClick={() => char.has_image && toggleReferenceEnabled('characters', char.id)}
                                >
                                  {/* 启用复选框 */}
                                  <button
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      if (char.has_image) toggleReferenceEnabled('characters', char.id);
                                    }}
                                    disabled={!char.has_image}
                                    className={`w-4 h-4 rounded flex items-center justify-center flex-shrink-0
                                      ${isEnabled ? 'bg-violet-500' : 'bg-white/10'}
                                      ${!char.has_image ? 'opacity-30 cursor-not-allowed' : 'cursor-pointer'}`}
                                  >
                                    {isEnabled && <Check size={10} className="text-white" />}
                                  </button>
                                  
                                  {/* 名称 */}
                                  <span className="text-[10px] text-white/70 flex-1 truncate">{char.name}</span>
                                  
                                  {/* 图片预览 */}
                                  {char.has_image && displayUrl ? (
                                    <img 
                                      src={displayUrl} 
                                      alt={char.name}
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        setZoomImageUrl(displayUrl);
                                      }}
                                      onError={(e) => {
                                        // 图片加载失败时隐藏
                                        (e.target as HTMLImageElement).style.display = 'none';
                                      }}
                                      className="w-6 h-6 rounded object-cover flex-shrink-0 cursor-zoom-in hover:ring-1 hover:ring-violet-400/50"
                                    />
                                  ) : null}
                                  
                                  {/* 删除按钮 */}
                                  <button
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      removeReference('characters', char.id);
                                    }}
                                    className="w-4 h-4 rounded flex items-center justify-center flex-shrink-0 opacity-0 group-hover:opacity-100 bg-white/10 hover:bg-red-500/30 text-white/40 hover:text-red-400 transition-all cursor-pointer"
                                    title="移除参考图"
                                  >
                                    <X size={8} />
                                  </button>
                                </div>
                              );
                            })}
                            
                            {/* 场景参考图 - 过滤掉已删除的 */}
                            {shotReferences.scenes
                              .filter((scene) => !removedReferenceIds.scenes.has(scene.id))
                              .map((scene) => {
                              const isEnabled = enabledReferenceIds.scenes.has(scene.id);
                              const displayUrl = scene.image_url || (scene.image_path ? getDisplayImageUrl(null, scene.image_path) : null);
                              
                              return (
                                <div
                                  key={`ref-scene-${scene.id}`}
                                  className={`flex items-center gap-2 px-2 py-1.5 rounded-lg transition-colors group
                                    ${isEnabled ? 'bg-emerald-500/10 border border-emerald-500/20' : 'bg-white/[0.02] border border-white/[0.04]'}
                                    ${scene.has_image ? 'cursor-pointer hover:bg-emerald-500/15' : ''}`}
                                  onClick={() => scene.has_image && toggleReferenceEnabled('scenes', scene.id)}
                                >
                                  {/* 启用复选框 */}
                                  <button
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      if (scene.has_image) toggleReferenceEnabled('scenes', scene.id);
                                    }}
                                    disabled={!scene.has_image}
                                    className={`w-4 h-4 rounded flex items-center justify-center flex-shrink-0
                                      ${isEnabled ? 'bg-emerald-500' : 'bg-white/10'}
                                      ${!scene.has_image ? 'opacity-30 cursor-not-allowed' : 'cursor-pointer'}`}
                                  >
                                    {isEnabled && <Check size={10} className="text-white" />}
                                  </button>
                                  
                                  {/* 名称 */}
                                  <span className="text-[10px] text-white/70 flex-1 truncate">
                                    {scene.scene_name}
                                    {scene.matched_angle_name && (
                                      <span className="text-white/40 ml-1">({scene.matched_angle_name})</span>
                                    )}
                                  </span>
                                  
                                  {/* 图片预览 */}
                                  {scene.has_image && displayUrl ? (
                                    <img 
                                      src={displayUrl} 
                                      alt={scene.scene_name}
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        setZoomImageUrl(displayUrl);
                                      }}
                                      onError={(e) => {
                                        // 图片加载失败时隐藏
                                        (e.target as HTMLImageElement).style.display = 'none';
                                      }}
                                      className="w-6 h-6 rounded object-cover flex-shrink-0 cursor-zoom-in hover:ring-1 hover:ring-emerald-400/50"
                                    />
                                  ) : null}
                                  
                                  {/* 删除按钮 */}
                                  <button
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      removeReference('scenes', scene.id);
                                    }}
                                    className="w-4 h-4 rounded flex items-center justify-center flex-shrink-0 opacity-0 group-hover:opacity-100 bg-white/10 hover:bg-red-500/30 text-white/40 hover:text-red-400 transition-all cursor-pointer"
                                    title="移除参考图"
                                  >
                                    <X size={8} />
                                  </button>
                                </div>
                              );
                            })}
                            
                            {/* 道具参考图 - 过滤掉已删除的 */}
                            {shotReferences.props
                              .filter((prop) => !removedReferenceIds.props.has(prop.id))
                              .map((prop) => {
                              const isEnabled = enabledReferenceIds.props.has(prop.id);
                              const displayUrl = prop.image_url || (prop.image_path ? getDisplayImageUrl(null, prop.image_path) : null);
                              
                              return (
                                <div
                                  key={`ref-prop-${prop.id}`}
                                  className={`flex items-center gap-2 px-2 py-1.5 rounded-lg transition-colors group
                                    ${isEnabled ? 'bg-amber-500/10 border border-amber-500/20' : 'bg-white/[0.02] border border-white/[0.04]'}
                                    ${prop.has_image ? 'cursor-pointer hover:bg-amber-500/15' : ''}`}
                                  onClick={() => prop.has_image && toggleReferenceEnabled('props', prop.id)}
                                >
                                  {/* 启用复选框 */}
                                  <button
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      if (prop.has_image) toggleReferenceEnabled('props', prop.id);
                                    }}
                                    disabled={!prop.has_image}
                                    className={`w-4 h-4 rounded flex items-center justify-center flex-shrink-0
                                      ${isEnabled ? 'bg-amber-500' : 'bg-white/10'}
                                      ${!prop.has_image ? 'opacity-30 cursor-not-allowed' : 'cursor-pointer'}`}
                                  >
                                    {isEnabled && <Check size={10} className="text-white" />}
                                  </button>
                                  
                                  {/* 名称 */}
                                  <span className="text-[10px] text-white/70 flex-1 truncate">{prop.name}</span>
                                  
                                  {/* 主焦点标记 */}
                                  {prop.is_main_focus && (
                                    <span className="text-[8px] text-amber-400 flex-shrink-0" title="主焦点">📍</span>
                                  )}
                                  
                                  {/* 图片预览 */}
                                  {prop.has_image && displayUrl ? (
                                    <img 
                                      src={displayUrl} 
                                      alt={prop.name}
                                      onClick={(e) => {
                                        e.stopPropagation();
                                        setZoomImageUrl(displayUrl);
                                      }}
                                      onError={(e) => {
                                        // 图片加载失败时隐藏
                                        (e.target as HTMLImageElement).style.display = 'none';
                                      }}
                                      className="w-6 h-6 rounded object-cover flex-shrink-0 cursor-zoom-in hover:ring-1 hover:ring-amber-400/50"
                                    />
                                  ) : null}
                                  
                                  {/* 删除按钮 */}
                                  <button
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      removeReference('props', prop.id);
                                    }}
                                    className="w-4 h-4 rounded flex items-center justify-center flex-shrink-0 opacity-0 group-hover:opacity-100 bg-white/10 hover:bg-red-500/30 text-white/40 hover:text-red-400 transition-all cursor-pointer"
                                    title="移除参考图"
                                  >
                                    <X size={8} />
                                  </button>
                                </div>
                              );
                            })}
                          </div>
                        ) : (
                          <span className="text-[10px] text-white/30">暂无关联元素</span>
                        )}
                      </div>

                      {/* 图片提示词卡片 - 可编辑 */}
                      <div className="bg-white/[0.03] rounded-xl border border-white/[0.06] p-2 space-y-1.5">
                        <div className="flex items-center gap-1.5 text-[10px] text-white/50">
                          <ImageIcon size={10} className="text-violet-400" />
                          <span>图片提示词</span>
                        </div>
                        <textarea
                          value={editedImagePrompt}
                          onChange={(e) => setEditedImagePrompt(e.target.value)}
                          placeholder="输入图片提示词..."
                          className="w-full text-[11px] text-white/70 leading-[1.6] bg-transparent border-none outline-none resize-none min-h-[100px] max-h-[200px] storyboard-scrollbar placeholder:text-white/30 p-0"
                        />
                      </div>

                      {/* 图片参数设置 */}
                      {(() => {
                        // 本地参数：优先使用单个分镜设置，否则使用全局设置
                        const effectiveAspectRatio = shotLocalAspectRatio || selectedAspectRatio;
                        const effectiveSize = shotLocalSize || selectedSize;
                        
                        return (
                          <div className="space-y-3">
                            <div className="text-[10px] text-white/40 uppercase tracking-wider">生成参数</div>

                            {/* 宽高比 */}
                            <div className="flex items-center justify-between">
                              <span className="text-xs text-white/50">宽高比</span>
                              <div className="flex gap-1">
                                {aspectRatioOptions.map((option) => (
                                  <button
                                    key={option.value}
                                    onClick={() => setShotLocalAspectRatio(option.value)}
                                    className={`px-2 py-1 text-[10px] rounded transition-all cursor-pointer ${effectiveAspectRatio === option.value
                                      ? 'bg-violet-500/30 text-violet-300 border border-violet-500/40'
                                      : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08]'
                                      }`}
                                  >
                                    {option.label}
                                  </button>
                                ))}
                              </div>
                            </div>

                            {/* 分辨率 */}
                            <div className="flex items-center justify-between">
                              <span className="text-xs text-white/50">分辨率</span>
                              <div className="flex gap-1">
                                {sizeOptions.map((option) => (
                                  <button
                                    key={option.value}
                                    onClick={() => setShotLocalSize(option.value as '2K' | '4K')}
                                    className={`px-3 py-1 text-[10px] rounded transition-all cursor-pointer ${effectiveSize === option.value
                                      ? 'bg-violet-500/30 text-violet-300 border border-violet-500/40'
                                      : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08]'
                                      }`}
                                  >
                                    {option.label}
                                  </button>
                                ))}
                              </div>
                            </div>
                          </div>
                        );
                      })()}

                    </>
                  )}

                  {/* ========== 视频生成模式 ========== */}
                  {mediaTypeTab === 'video' && (
                    <>
                      {/* 视频模型选择器 - 放在最上面 */}
                      <div className="space-y-2">
                        <div className="text-[10px] text-white/40 uppercase tracking-wider">视频模型</div>
                        <div className="relative" ref={videoModelDropdownRef}>
                          <motion.button
                            whileHover={{ scale: 1.01 }}
                            whileTap={{ scale: 0.99 }}
                            onClick={() => setShowVideoModelDropdown(!showVideoModelDropdown)}
                            className="w-full flex items-center justify-between gap-2 px-3 py-2.5 bg-white/[0.04] hover:bg-white/[0.06] border border-white/[0.08] rounded-lg text-xs text-white/70 cursor-pointer transition-colors"
                          >
                            <div className="flex items-center gap-2">
                              <Sparkles size={12} className="text-fuchsia-400" />
                              <span className="truncate">
                                {isLoadingVideoModels ? '加载中...' : (
                                  videoModels.find(m => m.model_id === (shotLocalVideoModel || selectedVideoModel))?.model_name || (shotLocalVideoModel || selectedVideoModel)
                                )}
                              </span>
                            </div>
                            <ChevronDown size={12} className={`transition-transform ${showVideoModelDropdown ? 'rotate-180' : ''}`} />
                          </motion.button>

                          {/* 视频模型下拉菜单 */}
                          <AnimatePresence>
                            {showVideoModelDropdown && (
                              <motion.div
                                initial={{ opacity: 0, y: -10, scale: 0.95 }}
                                animate={{ opacity: 1, y: 0, scale: 1 }}
                                exit={{ opacity: 0, y: -10, scale: 0.95 }}
                                transition={{ duration: 0.15 }}
                                className="absolute left-0 right-0 top-full mt-1 bg-[#1a1a1f] border border-white/[0.1] rounded-xl shadow-2xl shadow-black/50 z-50 overflow-hidden"
                              >
                                <div className="p-2 border-b border-white/[0.06]">
                                  <p className="text-[10px] text-white/40 uppercase tracking-wider px-2">选择视频模型</p>
                                </div>
                                <div className="max-h-56 overflow-y-auto storyboard-scrollbar p-1">
                                  {videoModels.map((model) => {
                                    const effectiveVideoModel = shotLocalVideoModel || selectedVideoModel;
                                    return (
                                    <motion.button
                                      key={model.model_id}
                                      whileHover={{ backgroundColor: 'rgba(255,255,255,0.05)' }}
                                      onClick={() => {
                                        handleSetShotVideoModel(model.model_id);
                                        if (model.default_duration) setVideoDuration(model.default_duration);
                                        if (model.default_resolution) setVideoResolution(model.default_resolution);
                                        if (model.default_quality) setVideoQuality(model.default_quality);
                                        if (model.supports_audio !== undefined) setGenerateAudio(model.default_generate_audio ?? false);
                                        setShowVideoModelDropdown(false);
                                      }}
                                      className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg cursor-pointer transition-colors ${effectiveVideoModel === model.model_id
                                        ? 'bg-fuchsia-500/20 border border-fuchsia-500/30'
                                        : 'hover:bg-white/[0.03]'
                                        }`}
                                    >
                                      <div className="flex-1 text-left">
                                        <div className="flex items-center gap-2">
                                          <span className={`text-xs font-medium ${effectiveVideoModel === model.model_id ? 'text-fuchsia-300' : 'text-white/80'
                                            }`}>
                                            {model.model_name}
                                          </span>
                                          {model.quality_tier === 'high' && (
                                            <span className="px-1.5 py-0.5 bg-fuchsia-500/20 text-fuchsia-300 text-[8px] rounded font-medium">
                                              PRO
                                            </span>
                                          )}
                                          {model.supports_audio && (
                                            <span className="px-1.5 py-0.5 bg-emerald-500/20 text-emerald-300 text-[8px] rounded font-medium">
                                              音频
                                            </span>
                                          )}
                                        </div>
                                        <p className="text-[10px] text-white/40 mt-0.5">{model.provider_name}</p>
                                      </div>
                                      {effectiveVideoModel === model.model_id && (
                                        <Check size={14} className="text-fuchsia-400" />
                                      )}
                                    </motion.button>
                                    );
                                  })}
                                </div>
                              </motion.div>
                            )}
                          </AnimatePresence>
                        </div>
                      </div>

                      {/* 参考图预览区域 - 根据模型属性动态渲染 */}
                      {(() => {
                        const effectiveVideoModel = shotLocalVideoModel || selectedVideoModel;
                        const currentVideoModelInfo = videoModels.find(m => m.model_id === effectiveVideoModel);
                        
                        // 根据模型属性判断参考类型
                        const supportsEndFrame = currentVideoModelInfo?.supports_end_frame ?? false;
                        const maxRefImages = currentVideoModelInfo?.max_reference_images ?? 1;
                        const supportedModes = currentVideoModelInfo?.supported_modes || currentVideoModelInfo?.supports_modes || [];
                        const supportsI2V = supportedModes.includes('i2v');
                        const supportsR2V = supportedModes.includes('r2v');
                        
                        // 判断是否支持首帧+尾帧模式（如 Seedance）
                        if (supportsEndFrame) {
                          // 获取首帧显示的图片（优先自定义选择，其次当前分镜图片）
                          // 优先使用本地路径转换为 http 链接，避免使用远程 URL（会失效）
                          const startFrameDisplayUrl = startFrameImage 
                            ? getImageUrl(startFrameImage.url, startFrameImage.path)
                            : getCurrentImage();
                          const startFrameDisplayLabel = startFrameImage?.label;
                          
                          return (
                            <div className="flex gap-3">
                              {/* 首帧 */}
                              <div className="flex-1 space-y-1.5">
                                <div className="text-[10px] text-white/40">首帧</div>
                                <div 
                                  ref={startFrameButtonRef}
                                  className={`aspect-video rounded-lg overflow-hidden relative group cursor-pointer transition-all ${
                                    useVideoStartFrame && startFrameDisplayUrl
                                      ? 'bg-white/[0.03] border border-white/[0.06]'
                                      : 'bg-white/[0.02] border border-dashed border-white/[0.12] hover:border-fuchsia-500/40 hover:bg-fuchsia-500/5'
                                  }`}
                                  onClick={() => {
                                    if (useVideoStartFrame && startFrameDisplayUrl) {
                                      // 已有首帧，点击预览
                                      setZoomImageUrl(startFrameDisplayUrl);
                                    } else {
                                      // 无首帧，弹出悬浮窗选择当前分镜图片
                                      setShowImageSelector('startFrame');
                                    }
                                  }}
                                >
                                  {useVideoStartFrame && startFrameDisplayUrl ? (
                                    <>
                                      <img
                                        src={startFrameDisplayUrl}
                                        alt="首帧"
                                        className="w-full h-full object-cover"
                                      />
                                      {/* 来源标签（如果是自定义选择的） */}
                                      {startFrameDisplayLabel && (
                                        <div className="absolute bottom-1 left-1 px-1.5 py-0.5 bg-black/60 rounded text-[8px] text-white/70 truncate max-w-[90%]">
                                          {startFrameDisplayLabel}
                                        </div>
                                      )}
                                      {/* 删除按钮 */}
                                      <button
                                        onClick={(e) => {
                                          e.stopPropagation();
                                          setUseVideoStartFrame(false);
                                          setStartFrameImage(null);
                                          setShowImageSelector('startFrame');
                                        }}
                                        className="absolute top-1 right-1 p-1 rounded-full bg-black/60 text-white/70 hover:bg-red-500/80 hover:text-white transition-all opacity-0 group-hover:opacity-100 cursor-pointer"
                                        title="更换首帧"
                                      >
                                        <X size={12} />
                                      </button>
                                    </>
                                  ) : (
                                    <div className="w-full h-full flex flex-col items-center justify-center">
                                      <div className="w-5 h-5 rounded-full bg-white/[0.06] flex items-center justify-center mb-1">
                                        <Plus size={12} className="text-white/40" />
                                      </div>
                                      <span className="text-[9px] text-white/30">选择首帧</span>
                                    </div>
                                  )}
                                </div>
                              </div>
                              {/* 尾帧 */}
                              <div className="flex-1 space-y-1.5">
                                <div className="flex items-center justify-between">
                                  <div className="text-[10px] text-white/40">尾帧 (可选)</div>
                                </div>
                                <div 
                                  ref={endFrameButtonRef}
                                  className={`aspect-video rounded-lg overflow-hidden relative group cursor-pointer transition-all ${
                                    useVideoEndFrame && endFrameImage 
                                      ? 'bg-white/[0.03] border border-white/[0.06]' 
                                      : 'bg-white/[0.02] border border-dashed border-white/[0.12] hover:border-fuchsia-500/40 hover:bg-fuchsia-500/5'
                                  }`}
                                  onClick={() => {
                                    if (useVideoEndFrame && endFrameImage) {
                                      // 已有尾帧，点击预览（优先使用本地路径转 http）
                                      const url = getImageUrl(endFrameImage.url, endFrameImage.path);
                                      if (url) setZoomImageUrl(url);
                                    } else {
                                      // 无尾帧，弹出选择窗口
                                      setShowImageSelector('endFrame');
                                    }
                                  }}
                                >
                                  {useVideoEndFrame && endFrameImage ? (
                                    <>
                                      <img
                                        src={getImageUrl(endFrameImage.url, endFrameImage.path) || ''}
                                        alt="尾帧"
                                        className="w-full h-full object-cover"
                                      />
                                      {/* 来源标签 */}
                                      {endFrameImage.label && (
                                        <div className="absolute bottom-1 left-1 px-1.5 py-0.5 bg-black/60 rounded text-[8px] text-white/70 truncate max-w-[90%]">
                                          {endFrameImage.label}
                                        </div>
                                      )}
                                      {/* 删除按钮 */}
                                      <button
                                        onClick={(e) => {
                                          e.stopPropagation();
                                          setUseVideoEndFrame(false);
                                          setEndFrameImage(null);
                                          setShowImageSelector('endFrame');
                                        }}
                                        className="absolute top-1 right-1 p-1 rounded-full bg-black/60 text-white/70 hover:bg-red-500/80 hover:text-white transition-all opacity-0 group-hover:opacity-100 cursor-pointer"
                                        title="更换尾帧"
                                      >
                                        <X size={12} />
                                      </button>
                                    </>
                                  ) : (
                                    <div className="w-full h-full flex flex-col items-center justify-center">
                                      <div className="w-5 h-5 rounded-full bg-white/[0.06] flex items-center justify-center mb-1">
                                        <span className="text-white/40 text-sm">+</span>
                                      </div>
                                      <span className="text-[9px] text-white/30">添加尾帧</span>
                                    </div>
                                  )}
                                </div>
                              </div>
                            </div>
                          );
                        }
                        
                        // 判断是否支持多图参考模式（R2V）
                        if (supportsR2V && maxRefImages > 1) {
                          // 当前帧参考
                          const currentFrameRef: R2VReference | null = (getCurrentImage() && r2vUseCurrentFrame) ? {
                            id: 'current-frame',
                            label: '当前帧',
                            path: getCurrentImagePath() || null,
                            url: getCurrentImage() || null,
                            isCurrentFrame: true,
                          } : null;

                          // 组合显示的参考图列表：当前帧（如果启用）+ 用户添加的参考图
                          const displayRefs: R2VReference[] = [
                            ...(currentFrameRef ? [currentFrameRef] : []),
                            ...r2vReferences
                          ];
                          
                          // 是否已达到上限
                          const isAtLimit = displayRefs.length >= maxRefImages;

                          return (
                            <div className="space-y-2">
                              {/* 标题和计数 */}
                              <div className="flex items-center justify-between">
                                <div className="text-[10px] text-white/40">
                                  多图参考 (已选 {displayRefs.length}/{maxRefImages})
                                </div>
                              </div>

                              {/* 当前帧切换按钮 */}
                              {getCurrentImage() && (
                                <button
                                  onClick={() => !isAtLimit && setR2vUseCurrentFrame(!r2vUseCurrentFrame)}
                                  disabled={isAtLimit && !r2vUseCurrentFrame}
                                  className={`px-2 py-1 text-[9px] rounded transition-all ${
                                    r2vUseCurrentFrame
                                      ? 'bg-fuchsia-500/30 text-fuchsia-300 border border-fuchsia-500/40 cursor-pointer'
                                      : isAtLimit
                                        ? 'bg-white/[0.02] text-white/20 cursor-not-allowed'
                                        : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08] cursor-pointer'
                                  }`}
                                >
                                  当前帧
                                </button>
                              )}

                              {/* 已选参考图网格 */}
                              <div className="grid grid-cols-4 gap-1.5">
                                {displayRefs.map((ref) => {
                                  // 优先使用本地路径转换为 http 链接，避免使用远程 URL（会失效）
                                  const refDisplayUrl = getImageUrl(ref.url, ref.path);
                                  return (
                                    <div
                                      key={ref.id}
                                      className="aspect-square rounded-lg bg-white/[0.03] border border-white/[0.06] overflow-hidden relative group cursor-pointer"
                                    >
                                      {refDisplayUrl ? (
                                        <img
                                          src={refDisplayUrl}
                                          alt={ref.label}
                                          className="w-full h-full object-cover"
                                          onClick={() => setZoomImageUrl(refDisplayUrl)}
                                        />
                                      ) : (
                                        <div className="w-full h-full flex items-center justify-center">
                                          <ImageIcon size={16} className="text-white/20" />
                                        </div>
                                      )}
                                      {/* 标签 */}
                                      <div className={`absolute bottom-0 left-0 right-0 px-1 py-0.5 text-[7px] truncate ${
                                        ref.isCurrentFrame ? 'bg-fuchsia-500/80 text-white' : 'bg-black/60 text-white/80'
                                      }`}>
                                        {ref.label}
                                      </div>
                                      {/* 删除按钮 */}
                                      <button
                                        onClick={(e) => {
                                          e.stopPropagation();
                                          if (ref.isCurrentFrame) {
                                            setR2vUseCurrentFrame(false);
                                          } else {
                                            setR2vReferences(prev => prev.filter(r => r.id !== ref.id));
                                          }
                                        }}
                                        className="absolute top-0.5 right-0.5 w-4 h-4 rounded-full bg-black/60 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity cursor-pointer hover:bg-red-500/80"
                                      >
                                        <X size={8} className="text-white" />
                                      </button>
                                    </div>
                                  );
                                })}
                                {/* 添加更多占位 - 点击弹出悬浮窗选择所有分镜图片 */}
                                {!isAtLimit && (
                                  <div
                                    ref={r2vAddButtonRef}
                                    className="aspect-square rounded-lg bg-white/[0.02] border border-dashed border-white/[0.12] overflow-hidden flex flex-col items-center justify-center cursor-pointer hover:border-fuchsia-500/40 hover:bg-fuchsia-500/5 transition-all"
                                    onClick={() => setShowImageSelector('r2v')}
                                  >
                                    <Plus size={12} className="text-white/30" />
                                  </div>
                                )}
                              </div>
                            </div>
                          );
                        }
                        
                        // 单图参考模式（Sora2 等）或 I2V 模式
                        if (supportsI2V) {
                          // 获取显示的参考图（优先自定义选择，其次当前分镜图片）
                          // 优先使用本地路径转换为 http 链接，避免使用远程 URL（会失效）
                          const singleRefDisplayUrl = singleRefImage 
                            ? getImageUrl(singleRefImage.url, singleRefImage.path)
                            : getCurrentImage();
                          const singleRefDisplayLabel = singleRefImage?.label;
                          
                          return (
                            <div className="space-y-2">
                              <div className="flex gap-3">
                                {/* 参考图 */}
                                <div className="flex-1 space-y-1.5">
                                  <div className="text-[10px] text-white/40">参考图</div>
                                  <div 
                                    ref={singleRefButtonRef}
                                    className={`aspect-video rounded-lg overflow-hidden relative group cursor-pointer transition-all ${
                                      useVideoReferenceImage && singleRefDisplayUrl
                                        ? 'bg-white/[0.03] border border-white/[0.06]'
                                        : 'bg-white/[0.02] border border-dashed border-white/[0.12] hover:border-fuchsia-500/40 hover:bg-fuchsia-500/5'
                                    }`}
                                    onClick={() => {
                                      if (useVideoReferenceImage && singleRefDisplayUrl) {
                                        // 已有参考图，点击预览
                                        setZoomImageUrl(singleRefDisplayUrl);
                                      } else {
                                        // 无参考图，弹出悬浮窗选择当前分镜图片
                                        setShowImageSelector('singleRef');
                                      }
                                    }}
                                  >
                                    {useVideoReferenceImage && singleRefDisplayUrl ? (
                                      <>
                                        <img
                                          src={singleRefDisplayUrl}
                                          alt="参考图"
                                          className="w-full h-full object-cover"
                                        />
                                        {/* 来源标签（如果是自定义选择的） */}
                                        {singleRefDisplayLabel && (
                                          <div className="absolute bottom-1 left-1 px-1.5 py-0.5 bg-black/60 rounded text-[8px] text-white/70 truncate max-w-[90%]">
                                            {singleRefDisplayLabel}
                                          </div>
                                        )}
                                        {/* 删除按钮 */}
                                        <button
                                          onClick={(e) => {
                                            e.stopPropagation();
                                            setUseVideoReferenceImage(false);
                                            setSingleRefImage(null);
                                            setShowImageSelector('singleRef');
                                          }}
                                          className="absolute top-1 right-1 p-1 rounded-full bg-black/60 text-white/70 hover:bg-red-500/80 hover:text-white transition-all opacity-0 group-hover:opacity-100 cursor-pointer"
                                          title="更换参考图"
                                        >
                                          <X size={12} />
                                        </button>
                                      </>
                                    ) : (
                                      <div className="w-full h-full flex flex-col items-center justify-center">
                                        <div className="w-5 h-5 rounded-full bg-white/[0.06] flex items-center justify-center mb-1">
                                          <Plus size={12} className="text-white/40" />
                                        </div>
                                        <span className="text-[9px] text-white/30">选择参考图</span>
                                      </div>
                                    )}
                                  </div>
                                </div>
                                {/* 模式说明 */}
                                <div className="flex-1 flex items-center">
                                  <div className="text-[9px] text-white/30 leading-relaxed">
                                    {useVideoReferenceImage && singleRefDisplayUrl 
                                      ? '使用选中图片作为参考' 
                                      : '将使用纯文字生成视频'}
                                  </div>
                                </div>
                              </div>
                            </div>
                          );
                        }
                        
                        // 纯文生视频模式（T2V）- 不显示参考图输入
                        return (
                          <div className="text-[10px] text-white/30 text-center py-4 bg-white/[0.02] rounded-lg border border-dashed border-white/[0.08]">
                            此模型仅支持文字生成视频，无需参考图
                          </div>
                        );
                      })()}

                      {/* 视频提示词卡片 - 可编辑 */}
                      <div className="bg-white/[0.03] rounded-xl border border-white/[0.06] p-2 space-y-1.5">
                        <div className="flex items-center gap-1.5 text-[10px] text-white/50">
                          <Video size={10} className="text-fuchsia-400" />
                          <span>视频提示词</span>
                        </div>
                        <textarea
                          value={editedVideoPrompt}
                          onChange={(e) => setEditedVideoPrompt(e.target.value)}
                          placeholder="输入视频提示词..."
                          className="w-full text-[11px] text-white/70 leading-[1.6] bg-transparent border-none outline-none resize-none min-h-[80px] max-h-[160px] storyboard-scrollbar placeholder:text-white/30 p-0"
                        />
                      </div>

                      {/* 视频参数设置 - 根据选中模型动态显示 */}
                      {(() => {
                        const effectiveVideoModel = shotLocalVideoModel || selectedVideoModel;
                        const currentVideoModel = videoModels.find(m => m.model_id === effectiveVideoModel);
                        const isSora2 = effectiveVideoModel.startsWith('sora2');
                        
                        // 本地参数：优先使用单个分镜设置，否则使用全局设置
                        const effectiveDuration = shotLocalDuration || videoDuration;
                        const effectiveQuality = shotLocalQuality || videoQuality;
                        const effectiveOrientation = shotLocalOrientation || videoOrientation;

                        // Sora2 专用参数
                        if (isSora2) {
                          const orientations = currentVideoModel?.supported_orientations || ['portrait', 'landscape'];
                          const durations = currentVideoModel?.supported_durations || ['10', '15', '25'];
                          const qualities = currentVideoModel?.supported_qualities || ['sd', 'hd'];

                          return (
                            <div className="space-y-3">
                              <div className="text-[10px] text-white/40 uppercase tracking-wider">生成参数</div>

                              {/* 横竖屏选择 */}
                              <div className="flex items-center justify-between">
                                <div className="flex items-center gap-1.5 text-xs text-white/50">
                                  <Film size={11} />
                                  <span>方向</span>
                                </div>
                                <div className="flex gap-1">
                                  {orientations.map((o: string) => (
                                    <button
                                      key={o}
                                      onClick={() => setShotLocalOrientation(o as 'portrait' | 'landscape')}
                                      className={`px-2 py-1 text-[10px] rounded transition-all cursor-pointer ${effectiveOrientation === o
                                        ? 'bg-fuchsia-500/30 text-fuchsia-300 border border-fuchsia-500/40'
                                        : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08]'
                                        }`}
                                    >
                                      {o === 'portrait' ? '竖屏' : '横屏'}
                                    </button>
                                  ))}
                                </div>
                              </div>

                              {/* 时长选择 */}
                              <div className="flex items-center justify-between">
                                <div className="flex items-center gap-1.5 text-xs text-white/50">
                                  <Clock size={11} />
                                  <span>时长</span>
                                </div>
                                <div className="flex gap-1 flex-wrap justify-end">
                                  {durations.map((d: string) => {
                                    // 25s 只支持 hd，但 hd 暂不可用，所以 25s 也禁用
                                    const is25sDisabled = d === '25';
                                    // 10s 只支持 sd
                                    const isDisabled = is25sDisabled || (d === '10' && effectiveQuality === 'hd');
                                    return (
                                      <button
                                        key={d}
                                        onClick={() => {
                                          if (isDisabled) return;
                                          setShotLocalDuration(d);
                                          // 自动调整清晰度
                                          if (d === '10') setShotLocalQuality('sd');
                                        }}
                                        disabled={isDisabled}
                                        title={is25sDisabled ? '暂不可用（需要高清模式）' : undefined}
                                        className={`px-2 py-1 text-[10px] rounded transition-all ${
                                          isDisabled
                                            ? 'bg-white/[0.02] text-white/20 border border-transparent cursor-not-allowed'
                                            : effectiveDuration === d
                                              ? 'bg-fuchsia-500/30 text-fuchsia-300 border border-fuchsia-500/40 cursor-pointer'
                                              : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08] cursor-pointer'
                                        }`}
                                      >
                                        {d}s
                                      </button>
                                    );
                                  })}
                                </div>
                              </div>

                              {/* 清晰度选择 */}
                              <div className="flex items-center justify-between">
                                <div className="flex items-center gap-1.5 text-xs text-white/50">
                                  <Sparkles size={11} />
                                  <span>清晰度</span>
                                </div>
                                <div className="flex gap-1">
                                  {qualities.map((q: string) => {
                                    // Sora2 暂不支持高清
                                    const isHdDisabled = q === 'hd';
                                    // 根据当前时长判断清晰度是否可用（sd 不支持 25s）
                                    const isDisabled = isHdDisabled || (q === 'sd' && effectiveDuration === '25');
                                    return (
                                      <button
                                        key={q}
                                        onClick={() => {
                                          if (isDisabled) return;
                                          setShotLocalQuality(q);
                                          // 自动调整时长
                                          if (q === 'hd' && effectiveDuration === '10') setShotLocalDuration('15');
                                          if (q === 'sd' && effectiveDuration === '25') setShotLocalDuration('15');
                                        }}
                                        disabled={isDisabled}
                                        title={isHdDisabled ? '暂不可用' : undefined}
                                        className={`px-2 py-1 text-[10px] rounded transition-all ${
                                          isDisabled
                                            ? 'bg-white/[0.02] text-white/20 border border-transparent cursor-not-allowed'
                                            : videoQuality === q
                                              ? 'bg-fuchsia-500/30 text-fuchsia-300 border border-fuchsia-500/40 cursor-pointer'
                                              : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08] cursor-pointer'
                                        }`}
                                      >
                                        {q === 'sd' ? '标清' : '高清'}
                                      </button>
                                    );
                                  })}
                                </div>
                              </div>
                            </div>
                          );
                        }

                        // 本地参数：优先使用单个分镜设置，否则使用全局设置
                        const effectiveResolution = shotLocalResolution || videoResolution;

                        // Veo 模型专用参数
                        const isVeo = effectiveVideoModel.startsWith('veo');
                        if (isVeo) {
                          const veoQualities = currentVideoModel?.supported_qualities || ['standard', 'pro'];
                          const veoResolutions = currentVideoModel?.supported_resolutions || ['1600x900', '900x1600'];

                          return (
                            <div className="space-y-3">
                              <div className="text-[10px] text-white/40 uppercase tracking-wider">生成参数</div>

                              {/* 质量选择 */}
                              <div className="flex items-center justify-between">
                                <div className="flex items-center gap-1.5 text-xs text-white/50">
                                  <Sparkles size={11} />
                                  <span>质量</span>
                                </div>
                                <div className="flex gap-1">
                                  {veoQualities.map((q: string) => (
                                    <button
                                      key={q}
                                      onClick={() => setShotLocalQuality(q)}
                                      className={`px-2 py-1 text-[10px] rounded transition-all cursor-pointer ${effectiveQuality === q
                                        ? 'bg-fuchsia-500/30 text-fuchsia-300 border border-fuchsia-500/40'
                                        : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08]'
                                        }`}
                                    >
                                      {q === 'standard' ? '标准' : 'Pro'}
                                    </button>
                                  ))}
                                </div>
                              </div>

                              {/* 分辨率选择 */}
                              <div className="flex items-center justify-between">
                                <div className="flex items-center gap-1.5 text-xs text-white/50">
                                  <Film size={11} />
                                  <span>分辨率</span>
                                </div>
                                <div className="flex gap-1">
                                  {veoResolutions.map((r) => (
                                    <button
                                      key={r}
                                      onClick={() => setShotLocalResolution(r)}
                                      className={`px-2 py-1 text-[10px] rounded transition-all cursor-pointer ${effectiveResolution === r
                                        ? 'bg-fuchsia-500/30 text-fuchsia-300 border border-fuchsia-500/40'
                                        : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08]'
                                        }`}
                                    >
                                      {getResolutionLabel(r)}
                                    </button>
                                  ))}
                                </div>
                              </div>
                            </div>
                          );
                        }

                        // 其他模型使用原有参数逻辑
                        const durations = currentVideoModel?.supported_durations;
                        const resolutions = currentVideoModel?.supported_resolutions || ['480p', '720p', '1080p'];
                        const supportsAudio = currentVideoModel?.supports_audio ?? false;

                        return (
                          <div className="space-y-3">
                            <div className="text-[10px] text-white/40 uppercase tracking-wider">生成参数</div>

                            {/* 时长选择 - 只有配置了 supported_durations 才显示 */}
                            {durations && durations.length > 0 && (
                              <div className="flex items-center justify-between">
                                <div className="flex items-center gap-1.5 text-xs text-white/50">
                                  <Clock size={11} />
                                  <span>时长</span>
                                </div>
                                <div className="flex gap-1 flex-wrap justify-end">
                                  {/* 如果时长选项较多，智能筛选显示关键时长 */}
                                  {(durations.length > 5
                                    ? durations.filter((d: string) => ['4', '5', '6', '8', '10', '12'].includes(d))
                                    : durations
                                  ).map((d: string) => (
                                    <button
                                      key={d}
                                      onClick={() => setShotLocalDuration(d)}
                                      className={`px-2 py-1 text-[10px] rounded transition-all cursor-pointer ${effectiveDuration === d
                                        ? 'bg-fuchsia-500/30 text-fuchsia-300 border border-fuchsia-500/40'
                                        : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08]'
                                        }`}
                                    >
                                      {d}s
                                    </button>
                                  ))}
                                </div>
                              </div>
                            )}

                            {/* 分辨率选择 */}
                            <div className="flex items-center justify-between">
                              <div className="flex items-center gap-1.5 text-xs text-white/50">
                                <Film size={11} />
                                <span>分辨率</span>
                              </div>
                              <div className="flex gap-1">
                                {resolutions.map((r) => (
                                  <button
                                    key={r}
                                    onClick={() => setShotLocalResolution(r)}
                                    className={`px-2 py-1 text-[10px] rounded transition-all cursor-pointer ${effectiveResolution === r
                                      ? 'bg-fuchsia-500/30 text-fuchsia-300 border border-fuchsia-500/40'
                                      : 'bg-white/[0.04] text-white/50 border border-transparent hover:bg-white/[0.08]'
                                      }`}
                                  >
                                    {getResolutionLabel(r)}
                                  </button>
                                ))}
                              </div>
                            </div>

                            {/* 音频开关 - 仅支持音频的模型显示 */}
                            {supportsAudio && (
                              <div className="flex items-center justify-between">
                                <div className="flex items-center gap-1.5 text-xs text-white/50">
                                  {generateAudio ? <Volume2 size={11} /> : <VolumeX size={11} />}
                                  <span>生成音效</span>
                                </div>
                                <button
                                  onClick={() => setGenerateAudio(!generateAudio)}
                                  className={`relative w-10 h-5 rounded-full transition-all cursor-pointer ${generateAudio ? 'bg-fuchsia-500/50' : 'bg-white/10'
                                    }`}
                                >
                                  <motion.div
                                    animate={{ x: generateAudio ? 20 : 2 }}
                                    className="absolute top-0.5 w-4 h-4 rounded-full bg-white shadow-sm"
                                  />
                                </button>
                              </div>
                            )}
                          </div>
                        );
                      })()}

                    </>
                  )}
                </div>

                {/* 悬浮生成按钮 */}
                <div className="sticky bottom-0 left-0 right-0 p-3 bg-gradient-to-t from-[#0c0c0e] via-[#0c0c0e]/95 to-transparent">
                  <div className="flex items-center gap-2">
                    {/* 倍数选择器 - 精简设计 */}
                    <div className="relative" ref={singleMultiplierDropdownRef}>
                      <motion.button
                        whileHover={{ scale: 1.02 }}
                        whileTap={{ scale: 0.98 }}
                        onClick={() => setShowSingleMultiplierDropdown(!showSingleMultiplierDropdown)}
                        className={`flex items-center gap-1 px-2.5 py-2.5 rounded-lg text-xs font-medium transition-all cursor-pointer border ${
                          mediaTypeTab === 'image'
                            ? 'bg-violet-500/10 border-violet-500/30 text-violet-400 hover:bg-violet-500/20'
                            : 'bg-fuchsia-500/10 border-fuchsia-500/30 text-fuchsia-400 hover:bg-fuchsia-500/20'
                        }`}
                      >
                        <span>x{singleMultiplier}</span>
                        <ChevronDown size={10} className={`transition-transform ${showSingleMultiplierDropdown ? 'rotate-180' : ''}`} />
                      </motion.button>
                      <AnimatePresence>
                        {showSingleMultiplierDropdown && (
                          <motion.div
                            initial={{ opacity: 0, y: 4, scale: 0.95 }}
                            animate={{ opacity: 1, y: 0, scale: 1 }}
                            exit={{ opacity: 0, y: 4, scale: 0.95 }}
                            transition={{ duration: 0.12 }}
                            className="absolute bottom-full left-0 mb-1.5 bg-[#1a1a1f]/98 backdrop-blur-xl border border-white/[0.1] rounded-lg shadow-2xl overflow-hidden z-50 min-w-[48px]"
                          >
                            {[1, 2, 3, 4, 5].map((num) => (
                              <button
                                key={num}
                                onClick={() => {
                                  setSingleMultiplier(num);
                                  setShowSingleMultiplierDropdown(false);
                                }}
                                className={`w-full px-3 py-1.5 text-xs text-center transition-colors cursor-pointer ${
                                  singleMultiplier === num 
                                    ? mediaTypeTab === 'image'
                                      ? 'bg-violet-500/20 text-violet-400' 
                                      : 'bg-fuchsia-500/20 text-fuchsia-400'
                                    : 'text-white/70 hover:bg-white/[0.06]'
                                }`}
                              >
                                x{num}
                              </button>
                            ))}
                          </motion.div>
                        )}
                      </AnimatePresence>
                    </div>

                    {/* 生成按钮 - 始终可点击（任务可排队） */}
                    {mediaTypeTab === 'image' ? (
                      (() => {
                        return (
                          <motion.button
                            whileHover={{ scale: 1.01 }}
                            whileTap={{ scale: 0.99 }}
                            onClick={() => {
                              // 使用 Promise.all 并行提交多个任务
                              const promises = Array.from({ length: singleMultiplier }, (_, i) => 
                                handleGenerateSingle()
                              );
                              Promise.all(promises).catch(console.error);
                            }}
                            className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-gradient-to-r from-violet-600 to-violet-500 hover:from-violet-500 hover:to-violet-400 text-white text-[13px] font-medium rounded-lg transition-all cursor-pointer shadow-lg shadow-violet-500/25"
                          >
                            {getCurrentImage() ? (
                              <>
                                <RefreshCcw size={14} />
                                <span>重新生成图片</span>
                              </>
                            ) : (
                              <>
                                <Wand2 size={14} />
                                <span>生成图片</span>
                              </>
                            )}
                          </motion.button>
                        );
                      })()
                    ) : (
                      (() => {
                        return (
                          <motion.button
                            whileHover={{ scale: 1.01 }}
                            whileTap={{ scale: 0.99 }}
                            onClick={() => {
                              // 使用 Promise.all 并行提交多个任务
                              const promises = Array.from({ length: singleMultiplier }, (_, i) => 
                                handleGenerateVideo()
                              );
                              Promise.all(promises).catch(console.error);
                            }}
                            className="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 bg-gradient-to-r from-fuchsia-600 to-violet-600 hover:from-fuchsia-500 hover:to-violet-500 text-white text-[13px] font-medium rounded-lg transition-all cursor-pointer shadow-lg shadow-fuchsia-500/25"
                          >
                            {getCurrentVideo() ? (
                              <>
                                <RefreshCcw size={14} />
                                <span>重新生成视频</span>
                              </>
                            ) : (
                              <>
                                <Video size={14} />
                                <span>生成视频</span>
                              </>
                            )}
                          </motion.button>
                        );
                      })()
                    )}
                  </div>
                </div>
              </>
            ) : (
              <div className="flex flex-col items-center justify-center h-full text-center p-4">
                <div className="w-16 h-16 rounded-2xl bg-white/[0.03] border border-white/[0.06] flex items-center justify-center mb-4">
                  <Film size={24} className="text-white/15" />
                </div>
                <p className="text-white/40 text-sm mb-1">请选择镜头</p>
                <p className="text-white/25 text-xs">从底部列表选择一个镜头开始创作</p>
              </div>
            )}
          </div>
        </div>

        {/* 中间：大图/视频预览区 */}
        <div className="flex-1 flex flex-col overflow-hidden bg-[#08080a]">
          <div className="flex-1 relative flex items-center justify-center p-6">
            {/* 背景装饰 */}
            <div className="absolute inset-0 overflow-hidden pointer-events-none">
              <div className="absolute top-1/4 left-1/4 w-[400px] h-[400px] bg-violet-500/[0.02] rounded-full blur-[100px]" />
              <div className="absolute bottom-1/4 right-1/4 w-[300px] h-[300px] bg-fuchsia-500/[0.02] rounded-full blur-[80px]" />
            </div>

            {selectedShot ? (
              <>
                {/* 内容区域 */}
                <div className="relative max-h-full flex flex-col items-center z-10">
                  {/* 视频模式 */}
                  {mediaTypeTab === 'video' ? (
                    getCurrentVideo() ? (
                      <motion.div
                        key={getCurrentVideo()}
                        initial={{ opacity: 0, scale: 0.95 }}
                        animate={{ opacity: 1, scale: 1 }}
                        className="relative group flex items-center justify-center"
                      >
                        <video
                          src={getCurrentVideo()!}
                          controls
                          className="max-h-[calc(100vh-480px)] max-w-full rounded-xl shadow-2xl shadow-black/40"
                          poster={getCurrentVideoThumbnail() || undefined}
                          style={{ objectFit: 'contain' }}
                        />
                        <div className="absolute inset-0 rounded-xl border border-white/10 pointer-events-none" />
                      </motion.div>
                    ) : isSelectedVersionGenerating() ? (
                      <motion.div
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        className="flex flex-col items-center justify-center p-10"
                      >
                        <motion.div
                          animate={{ rotate: 360 }}
                          transition={{ duration: 2, repeat: Infinity, ease: 'linear' }}
                          className="w-16 h-16 rounded-full border-4 border-fuchsia-500/30 border-t-fuchsia-400 mb-5"
                        />
                        <p className="text-white/70 text-sm font-medium mb-1">视频生成中...</p>
                        <p className="text-white/30 text-xs">预计需要 1-2 分钟</p>
                      </motion.div>
                    ) : (
                      <motion.div
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        className="flex flex-col items-center justify-center p-10"
                      >
                        <div className="w-24 h-24 rounded-3xl bg-gradient-to-br from-fuchsia-500/10 to-violet-500/10 border border-fuchsia-500/20 flex items-center justify-center mb-5">
                          <Video size={36} className="text-fuchsia-400/30" />
                        </div>
                        <p className="text-white/50 text-sm mb-1">暂无视频</p>
                        <p className="text-white/25 text-xs mb-5">点击左侧按钮生成视频</p>
                      </motion.div>
                    )
                  ) : getCurrentImage() ? (
                    (() => {
                      const isCurrentShotGenerating = isSelectedVersionGenerating();
                      return (
                        <motion.div
                          key={getCurrentImage()}
                          initial={{ opacity: 0, scale: 0.95 }}
                          animate={{ opacity: 1, scale: 1 }}
                          className="relative group"
                        >
                          <img
                            src={getCurrentImage()!}
                            alt={`镜头 ${selectedShot.shot.shot_number}`}
                            className="max-h-[calc(100vh-380px)] w-auto rounded-xl shadow-2xl shadow-black/40 cursor-pointer"
                            onClick={() => setZoomImageUrl(getCurrentImage())}
                          />
                          <div className="absolute inset-0 rounded-xl border border-white/10 pointer-events-none" />

                          {/* 生成中状态覆盖层 */}
                          {isCurrentShotGenerating && (
                            <motion.div
                              initial={{ opacity: 0 }}
                              animate={{ opacity: 1 }}
                              className="absolute inset-0 bg-black/60 backdrop-blur-sm rounded-xl flex flex-col items-center justify-center"
                            >
                              <Loader2 size={32} className="text-violet-400 animate-spin mb-3" />
                              <span className="text-white/90 text-sm font-medium">正在急速生成...</span>
                            </motion.div>
                          )}

                          {/* 图片操作按钮 - 悬浮显示 */}
                          <div className="absolute bottom-0 left-0 right-0 p-4 bg-gradient-to-t from-black/90 via-black/60 to-transparent rounded-b-xl opacity-0 group-hover:opacity-100 transition-all duration-300">
                            <div className="flex items-center justify-between">
                              <div className="flex items-center gap-1.5 text-xs text-white/60">
                                <span>{selectedShot.shot.shot_type}</span>
                                {selectedImageAssetId && imageVersions.length > 0 && (
                                  (() => {
                                    const version = imageVersions.find(v => v.asset_id === selectedImageAssetId);
                                    return version ? (
                                      <>
                                        <span className="text-white/30">·</span>
                                        <span className="text-violet-300/80">v{version.version}</span>
                                      </>
                                    ) : null;
                                  })()
                                )}
                              </div>
                              <div className="flex items-center gap-2">
                                <motion.button
                                  whileHover={{ scale: 1.1 }}
                                  whileTap={{ scale: 0.95 }}
                                  onClick={handleGenerateSingle}
                                  disabled={isCurrentShotGenerating}
                                  className="flex items-center gap-1.5 px-3 py-1.5 bg-violet-500/90 hover:bg-violet-500 text-white text-xs font-medium rounded-lg cursor-pointer disabled:opacity-50 transition-colors"
                                >
                                  {isCurrentShotGenerating ? (
                                    <Loader2 size={12} className="animate-spin" />
                                  ) : (
                                    <RefreshCcw size={12} />
                                  )}
                                  <span>重新生成</span>
                                </motion.button>
                                <motion.button
                                  whileHover={{ scale: 1.1 }}
                                  whileTap={{ scale: 0.95 }}
                                  onClick={isLocalImage() ? handleOpenFolder : handleDownloadImage}
                                  className="flex items-center gap-1.5 px-3 py-1.5 bg-white/10 hover:bg-white/20 text-white text-xs font-medium rounded-lg cursor-pointer backdrop-blur-sm transition-colors"
                                >
                                  {isLocalImage() ? (
                                    <>
                                      <FolderOpen size={12} />
                                      <span>打开所在位置</span>
                                    </>
                                  ) : (
                                    <>
                                      <Download size={12} />
                                      <span>下载</span>
                                    </>
                                  )}
                                </motion.button>
                              </div>
                            </div>
                          </div>
                        </motion.div>
                      );
                    })()
                  ) : isSelectedVersionGenerating() ? (
                    <motion.div
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      className="flex flex-col items-center justify-center p-10"
                    >
                      <motion.div
                        animate={{ rotate: 360 }}
                        transition={{ duration: 2, repeat: Infinity, ease: 'linear' }}
                        className="w-16 h-16 rounded-full border-4 border-violet-500/30 border-t-violet-400 mb-5"
                      />
                      <p className="text-white/70 text-sm font-medium mb-1">正在急速生成...</p>
                      <p className="text-white/30 text-xs">预计需要 10-30 秒</p>
                    </motion.div>
                  ) : (
                    <motion.div
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      className="flex flex-col items-center justify-center p-10"
                    >
                      <div className="w-24 h-24 rounded-3xl bg-gradient-to-br from-violet-500/10 to-fuchsia-500/10 border border-violet-500/20 flex items-center justify-center mb-5">
                        <ImageIcon size={36} className="text-violet-400/30" />
                      </div>
                      <p className="text-white/50 text-sm mb-1">暂无图片</p>
                      <p className="text-white/25 text-xs mb-5">点击左侧按钮生成分镜图片</p>
                    </motion.div>
                  )}
                </div>

                {/* 导航按钮 - 相对于整个预览区域定位 */}
                <div className="absolute inset-y-0 left-6 right-6 flex items-center justify-between pointer-events-none z-20">
                  <motion.button
                    whileHover={{ scale: 1.1 }}
                    whileTap={{ scale: 0.9 }}
                    onClick={() => navigateShot('prev')}
                    disabled={currentIndex <= 0}
                    className="p-2.5 bg-black/50 backdrop-blur-sm rounded-full text-white/60 hover:text-white disabled:opacity-20 pointer-events-auto cursor-pointer border border-white/10"
                  >
                    <ChevronLeft size={18} />
                  </motion.button>
                  <motion.button
                    whileHover={{ scale: 1.1 }}
                    whileTap={{ scale: 0.9 }}
                    onClick={() => navigateShot('next')}
                    disabled={currentIndex >= allShots.length - 1}
                    className="p-2.5 bg-black/50 backdrop-blur-sm rounded-full text-white/60 hover:text-white disabled:opacity-20 pointer-events-auto cursor-pointer border border-white/10"
                  >
                    <ChevronRight size={18} />
                  </motion.button>
                </div>
              </>
            ) : (
              <div className="text-center">
                <p className="text-white/20 text-sm">请从下方选择一个镜头</p>
              </div>
            )}
          </div>

          {/* 版本缩略图列表区域 */}
          {selectedShot && (
            <div className="px-6 py-3 border-t border-white/[0.04] bg-[#08080a]">
              <div className="flex items-center justify-between mb-2">
                <span className="text-[10px] text-white/40 uppercase tracking-wider">
                  {mediaTypeTab === 'image' ? '图片版本' : '视频版本'}
                </span>
                <span className="text-[9px] text-white/30">
                  {isLoadingVersions ? '加载中...' : (
                    mediaTypeTab === 'image' 
                      ? `${imageVersions.length} 个版本` 
                      : `${videoVersions.length} 个版本`
                  )}
                </span>
              </div>
              
              <ShotMediaVersionThumbnails
                versions={mediaTypeTab === 'image' ? imageVersions : videoVersions}
                selectedAssetId={mediaTypeTab === 'image' ? selectedImageAssetId : selectedVideoAssetId}
                onSelect={mediaTypeTab === 'image' ? setSelectedImageAssetId : setSelectedVideoAssetId}
                onSetCurrent={handleSetCurrentVersion}
                onAddLocal={handleAddLocalFile}
                mediaType={mediaTypeTab}
                isLoading={isLoadingVersions}
                isAdding={isUploading}
                disabled={false}
              />
            </div>
          )}
        </div>
      </div>

      {/* 底部：分镜头列表 */}
      <div className="h-[130px] border-t border-white/[0.06] bg-[#0a0a0c] flex-shrink-0">
        <div className="h-full flex flex-col">
          {/* 标题栏 */}
          <div className="px-4 py-2 flex items-center justify-between border-b border-white/[0.04]">
            <span className="text-xs text-white/50 font-medium">分镜头列表</span>
            {currentIndex >= 0 && (
              <span className="text-[10px] text-white/30">
                {currentIndex + 1} / {allShots.length}
              </span>
            )}
          </div>

          {/* 镜头滚动列表 */}
          <div
            ref={shotsScrollContainerRef}
            className="flex-1 overflow-x-auto hide-scrollbar"
            onScroll={() => {
              // 触发滚动条更新（通过强制 re-render）
              if (shotsScrollContainerRef.current) {
                const el = shotsScrollContainerRef.current;
                setShotsScrollState({
                  scrollLeft: el.scrollLeft,
                  scrollWidth: el.scrollWidth,
                  clientWidth: el.clientWidth,
                });
              }
            }}
          >
            <div className="h-full flex items-center gap-2 px-4 py-2">
              {scenes.map((scene, sceneIdx) => {
                const isCurrentScene = selectedShot?.scene.scene_id === scene.scene_id;

                return (
                  <React.Fragment key={scene.id}>
                    {/* 场景标签 - 紧凑风格 */}
                    <div className={`flex-shrink-0 px-2.5 py-1.5 rounded-lg transition-all ${isCurrentScene
                      ? 'bg-violet-500/20 border border-violet-500/30'
                      : 'bg-white/[0.03] border border-white/[0.06]'
                      }`}>
                      <div className="flex items-center gap-2">
                        <span className={`text-xs font-medium ${isCurrentScene ? 'text-violet-400' : 'text-white/50'
                          }`}>
                          S{scene.scene_id}
                        </span>
                        <span className="text-[9px] text-white/25">·</span>
                        <span className="text-[9px] text-white/30">{scene.shots.length}镜</span>
                      </div>
                    </div>

                    {/* 镜头卡片组 */}
                    {scene.shots.map((shot, shotIdx) => {
                      const isSelected = selectedShot?.scene.id === scene.id && selectedShot?.shot.id === shot.id;
                      const imageUrl = getDisplayImageUrl(shot.image_path, shot.image_url);
                      const hasDialogues = shot.dialogues && shot.dialogues.length > 0;
                      // pending 表示任务在队列等待中，generating 表示正在生成中，都应该显示 loading
                      const isImageGenerating = generatingShotIds.has(shot.id) || shot.image_status === 'generating' || shot.image_status === 'pending';
                      const isVideoGenerating = generatingVideoShotIds.has(shot.id) || shot.video_status === 'generating' || shot.video_status === 'pending';
                      const isGenerating = isImageGenerating || isVideoGenerating;

                      return (
                        <React.Fragment key={shot.id}>
                          {/* 镜头卡片 */}
                          <motion.div
                            data-shot-id={shot.id}
                            whileHover={{ y: -2 }}
                            whileTap={{ scale: 0.98 }}
                            onClick={() => {
                              setSelectedShot({ scene, shot });
                              setFocusedShotId(shot.id);
                              onFocusShot?.({ id: shot.id, name: `S${scene.scene_id} 镜头 ${shot.shot_number}` });
                            }}
                            className={`group relative flex-shrink-0 w-[88px] h-[72px] rounded-lg overflow-hidden cursor-pointer transition-all duration-200 ${isSelected
                              ? 'ring-1 ring-violet-400/50'
                              : focusedShotId === shot.id
                                ? 'ring-2 ring-violet-500/50'
                                : 'ring-1 ring-white/[0.04] hover:ring-white/[0.1]'
                              }`}
                          >
                            {/* 镜头缩略图 */}
                            <div className="absolute inset-0">
                              {imageUrl ? (
                                <img
                                  src={imageUrl}
                                  alt={`${scene.scene_id}-${shot.shot_number}`}
                                  className="w-full h-full object-cover"
                                />
                              ) : (
                                <div className="w-full h-full bg-gradient-to-br from-[#14141a] to-[#0c0c10] flex flex-col items-center justify-center">
                                  <ImageIcon size={14} className="text-white/10 mb-0.5" />
                                  <span className="text-[7px] text-white/20">待生成</span>
                                </div>
                              )}
                            </div>

                            {/* 生成中覆盖层 - 根据图片/视频状态显示 */}
                            <AnimatePresence>
                              {isGenerating && (
                                <motion.div
                                  initial={{ opacity: 0 }}
                                  animate={{ opacity: 1 }}
                                  exit={{ opacity: 0 }}
                                  className="absolute inset-0 bg-black/70 backdrop-blur-sm flex flex-col items-center justify-center"
                                >
                                  {isImageGenerating && isVideoGenerating ? (
                                    // 图片和视频都在生成中 - 并排显示两个指示器
                                    <>
                                      <div className="flex gap-1 mb-0.5">
                                        <motion.div
                                          animate={{ rotate: 360 }}
                                          transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
                                          className="w-4 h-4 rounded-full border-2 border-violet-500/30 border-t-violet-400"
                                        />
                                        <motion.div
                                          animate={{ rotate: 360 }}
                                          transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
                                          className="w-4 h-4 rounded-full border-2 border-fuchsia-500/30 border-t-fuchsia-400"
                                        />
                                      </div>
                                      <span className="text-white/70 text-[6px]">图片+视频生成中</span>
                                    </>
                                  ) : isVideoGenerating ? (
                                    // 仅视频生成中
                                    <>
                                      <motion.div
                                        animate={{ rotate: 360 }}
                                        transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
                                        className="w-6 h-6 rounded-full border-2 border-fuchsia-500/30 border-t-fuchsia-400 mb-1"
                                      />
                                      <span className="text-white/70 text-[7px]">视频生成中</span>
                                    </>
                                  ) : (
                                    // 仅图片生成中
                                    <>
                                      <motion.div
                                        animate={{ rotate: 360 }}
                                        transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
                                        className="w-6 h-6 rounded-full border-2 border-violet-500/30 border-t-violet-400 mb-1"
                                      />
                                      <span className="text-white/70 text-[7px]">图片生成中</span>
                                    </>
                                  )}
                                </motion.div>
                              )}
                            </AnimatePresence>

                            {/* 镜头编号标签 */}
                            <div className={`absolute top-1 left-1 px-1.5 py-0.5 rounded text-[8px] font-medium backdrop-blur-sm ${isSelected
                              ? 'bg-violet-500/80 text-white'
                              : 'bg-black/50 text-white/70'
                              }`}>
                              {shot.shot_number}
                            </div>

                            {/* 删除按钮 - 悬浮显示 */}
                            {deletingShotId !== shot.id && (
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setConfirmDeleteShotId(shot.id);
                                }}
                                className="absolute top-1 right-1 p-0.5 rounded bg-black/60 hover:bg-red-500/80 transition-colors z-10 opacity-0 group-hover:opacity-100"
                              >
                                <Trash2 size={10} className="text-white/70 hover:text-white" />
                              </button>
                            )}
                            {deletingShotId === shot.id && (
                              <div className="absolute top-1 right-1 p-0.5 rounded bg-black/60 z-10">
                                <Loader2 size={10} className="text-white/70 animate-spin" />
                              </div>
                            )}

                          </motion.div>

                          {/* 镜头之间的插入按钮 - 只在非最后一个镜头后显示 */}
                          {shotIdx < scene.shots.length - 1 && (
                            <motion.div
                              whileHover={{ scale: 1.08 }}
                              whileTap={{ scale: 0.92 }}
                              onClick={(e) => {
                                e.stopPropagation();
                                handleInsertShotAt(scene.id, shot.shot_number);
                              }}
                              className="flex-shrink-0 w-3 h-[72px] flex items-center justify-center cursor-pointer group"
                              title={`在镜头 ${shot.shot_number} 后插入`}
                            >
                              <div className="w-3 h-10 rounded bg-white/[0.04] border border-white/10 group-hover:border-violet-400/60 group-hover:bg-violet-500/20 flex items-center justify-center transition-all duration-200">
                                {isCreating ? (
                                  <Loader2 size={10} className="text-violet-400 animate-spin" />
                                ) : (
                                  <Plus size={10} className="text-white/30 group-hover:text-violet-400 transition-colors" />
                                )}
                              </div>
                            </motion.div>
                          )}
                        </React.Fragment>
                      );
                    })}

                    {/* 添加分镜按钮 - 追加到场景末尾 */}
                    <motion.div
                      whileHover={{ scale: 1.02 }}
                      whileTap={{ scale: 0.98 }}
                      onClick={() => handleAddShot(scene.id)}
                      className="relative flex-shrink-0 w-[36px] h-[72px] rounded-md border border-dashed border-white/[0.08] hover:border-white/20 hover:bg-white/[0.03] flex items-center justify-center cursor-pointer transition-all group ml-0.5"
                      title="添加镜头"
                    >
                      {isCreating ? (
                        <Loader2 size={14} className="text-white/30 animate-spin" />
                      ) : (
                        <Plus size={14} className="text-white/25 group-hover:text-white/50 transition-colors" />
                      )}
                    </motion.div>

                    {/* 场景分隔 */}
                    {sceneIdx < scenes.length - 1 && (
                      <div className="flex-shrink-0 w-px h-10 bg-white/[0.04] mx-1" />
                    )}
                  </React.Fragment>
                );
              })}
            </div>
          </div>

          {/* 水平滚动条 */}
          {(() => {
            const { scrollLeft, scrollWidth, clientWidth } = shotsScrollState;
            const maxScroll = scrollWidth - clientWidth;
            if (maxScroll <= 0) return null;
            
            const trackWidth = clientWidth - 16;
            const thumbWidth = Math.max(40, (clientWidth / scrollWidth) * trackWidth);
            const availableTrack = trackWidth - thumbWidth;
            const thumbPosition = maxScroll > 0 ? (scrollLeft / maxScroll) * availableTrack : 0;
            
            return (
              <div
                className="h-2.5 bg-[#08080a] flex-shrink-0 relative cursor-pointer"
                onClick={(e) => {
                  const rect = e.currentTarget.getBoundingClientRect();
                  const clickX = e.clientX - rect.left - 8;
                  const targetCenter = clickX - thumbWidth / 2;
                  const ratio = targetCenter / availableTrack;
                  const newScroll = Math.max(0, Math.min(ratio * maxScroll, maxScroll));
                  if (shotsScrollContainerRef.current) {
                    shotsScrollContainerRef.current.scrollTo({ left: newScroll, behavior: 'smooth' });
                  }
                }}
              >
                <div className="absolute inset-x-2 top-1 h-1 bg-white/[0.04] rounded-full" />
                <div
                  className={`absolute top-1 h-1 rounded-full transition-colors ${
                    isShotsScrollbarDragging ? 'bg-violet-400/80' : 'bg-white/15 hover:bg-white/25'
                  }`}
                  style={{ width: thumbWidth, left: thumbPosition + 8 }}
                  onMouseDown={(e) => {
                    e.stopPropagation();
                    e.preventDefault();
                    setIsShotsScrollbarDragging(true);
                    shotsScrollbarDragRef.current = {
                      startX: e.clientX,
                      startScrollLeft: scrollLeft,
                    };
                  }}
                />
              </div>
            );
          })()}
        </div>
      </div>

      {/* 批量生成弹窗 */}
      <BatchGenerateModal
        isOpen={showModal}
        status={modalStatus}
        title={modalStatus === 'submitting' ? '提交任务' : modalStatus === 'success' ? '提交成功' : '提交失败'}
        message={modalMessage}
        onClose={() => setShowModal(false)}
      />

      {/* 删除确认弹窗 */}
      <ConfirmModal
        isOpen={showDeleteConfirm}
        title="删除分镜"
        message="确定要删除这个分镜吗？此操作不可恢复，相关的图片和视频历史记录也将被删除。"
        confirmText={isDeleting ? '删除中...' : '确认删除'}
        confirmType="danger"
        onConfirm={handleConfirmDelete}
        onCancel={() => setShowDeleteConfirm(false)}
      />

      {/* 分镜卡片删除确认弹窗 */}
      <ConfirmModal
        isOpen={confirmDeleteShotId !== null}
        title="删除分镜"
        message="确定要删除这个分镜吗？此操作不可恢复。"
        confirmText="确认删除"
        confirmType="danger"
        onConfirm={handleConfirmDeleteShotCard}
        onCancel={() => setConfirmDeleteShotId(null)}
      />

      {/* 批量生成确认弹窗 */}
      <ConfirmModal
        isOpen={showBatchConfirm}
        title="确认批量生成"
        message={(() => {
          if (!pendingBatchType) return '';
          const typeNames = {
            image_pending: '图片生成',
            image_all: '图片重绘',
            video_pending: '视频生成',
            video_all: '视频重绘',
          };
          const counts = {
            image_pending: batchStats.pendingImageCount,
            image_all: batchStats.totalShotCount,
            video_pending: batchStats.pendingVideoCount,
            video_all: batchStats.totalVideoCount,
          };
          const totalTasks = counts[pendingBatchType] * batchMultiplier;
          return `确定要提交 ${totalTasks} 个${typeNames[pendingBatchType]}任务吗？\n（${counts[pendingBatchType]} 个镜头 × ${batchMultiplier} 倍）`;
        })()}
        confirmText="确认提交"
        confirmType="primary"
        onConfirm={() => {
          if (pendingBatchType) {
            // 根据倍数多次调用
            for (let i = 0; i < batchMultiplier; i++) {
              handleBatchGenerate(pendingBatchType);
            }
          }
          setShowBatchConfirm(false);
          setPendingBatchType(null);
        }}
        onCancel={() => {
          setShowBatchConfirm(false);
          setPendingBatchType(null);
        }}
      />

      {/* ⭐ 首帧图片选择悬浮窗（当前分镜图片） */}
      <ShotImageSelector
        visible={showImageSelector === 'startFrame'}
        onClose={() => setShowImageSelector(null)}
        onSelect={handleSelectStartFrameImage}
        title="选择首帧"
        scope="currentShot"
        currentShotId={selectedShot?.shot.id}
        allShots={allShots}
        currentShotVersions={imageVersions.filter(v => v.status === 'completed' || !v.status)}
        anchorRef={startFrameButtonRef}
      />

      {/* ⭐ 尾帧图片选择悬浮窗（所有分镜图片） */}
      <ShotImageSelector
        visible={showImageSelector === 'endFrame'}
        onClose={() => setShowImageSelector(null)}
        onSelect={handleSelectEndFrameImage}
        title="选择尾帧"
        scope="allShots"
        currentShotId={selectedShot?.shot.id}
        allShots={allShots}
        loadShotVersions={loadShotImageVersionsForSelector}
        anchorRef={endFrameButtonRef}
      />

      {/* ⭐ 单图参考选择悬浮窗（当前分镜图片） */}
      <ShotImageSelector
        visible={showImageSelector === 'singleRef'}
        onClose={() => setShowImageSelector(null)}
        onSelect={handleSelectSingleRefImage}
        title="选择参考图"
        scope="currentShot"
        currentShotId={selectedShot?.shot.id}
        allShots={allShots}
        currentShotVersions={imageVersions.filter(v => v.status === 'completed' || !v.status)}
        anchorRef={singleRefButtonRef}
      />

      {/* ⭐ 多图参考选择悬浮窗（所有分镜图片） */}
      <ShotImageSelector
        visible={showImageSelector === 'r2v'}
        onClose={() => setShowImageSelector(null)}
        onSelect={handleSelectR2VImage}
        title="添加参考图"
        scope="allShots"
        currentShotId={selectedShot?.shot.id}
        allShots={allShots}
        loadShotVersions={loadShotImageVersionsForSelector}
        anchorRef={r2vAddButtonRef}
      />

      {/* 简单图片放大弹窗 - 使用 Portal 确保不被遮挡 */}
      {typeof document !== 'undefined' && ReactDOM.createPortal(
        <AnimatePresence>
          {zoomImageUrl && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.15 }}
              className="fixed inset-0 z-[999999] flex items-center justify-center bg-black/90 cursor-pointer"
              onClick={() => setZoomImageUrl(null)}
            >
              <motion.img
                initial={{ scale: 0.9, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                exit={{ scale: 0.9, opacity: 0 }}
                transition={{ duration: 0.15 }}
                src={zoomImageUrl}
                alt="放大图片"
                className="max-w-[60vw] max-h-[70vh] object-contain rounded-xl shadow-2xl"
                onClick={(e) => e.stopPropagation()}
              />
            </motion.div>
          )}
        </AnimatePresence>,
        document.body
      )}
    </div>
  );
}
