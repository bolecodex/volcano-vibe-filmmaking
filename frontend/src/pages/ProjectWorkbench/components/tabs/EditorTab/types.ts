/**
 * 视频剪辑 Tab 类型定义
 */

// ========== 轨道类型 ==========

export type TrackType = 'video' | 'image' | 'subtitle' | 'audio' | 'bgm';

export interface Track {
  id: string;
  type: TrackType;
  name: string;
  locked: boolean;        // 锁定防止编辑
  visible: boolean;       // 显示/隐藏
  solo: boolean;          // 独奏（音频轨道）
  muted: boolean;         // 静音（音频轨道）
  height: number;         // 轨道高度
  clips: Clip[];          // 轨道上的片段
}

// ========== 片段类型 ==========

export type ClipAssetType = 'shot_image' | 'shot_video' | 'audio' | 'subtitle' | 'bgm';

export interface TransitionEffect {
  type: 'none' | 'fade' | 'dissolve' | 'wipe' | 'slide';
  duration: number;       // 毫秒
}

export interface Clip {
  id: string;
  trackId: string;
  assetId: string;        // 关联的资源 ID
  assetType: ClipAssetType;
  startTime: number;      // 在时间轴的起始时间（毫秒）
  duration: number;       // 持续时间（毫秒）
  inPoint: number;        // 素材内部起点
  outPoint: number;       // 素材内部终点
  
  // 来源信息
  shotId?: number;
  sceneId?: number;
  shotNumber?: number;
  sceneName?: string;
  
  // 字幕特有
  text?: string;
  speaker?: string;
  subtitleType?: 'dialogue' | 'narration' | 'inner' | 'off_screen';
  
  // 字幕样式
  subtitleStyle?: SubtitleStyle;
  
  // 视频/图片特有
  speed?: number;
  volume?: number;
  filter?: string;
  opacity?: number;
  
  // 转场效果
  transitionIn?: TransitionEffect;
  transitionOut?: TransitionEffect;
  
  // 资源 URL
  url?: string;
  thumbnailUrl?: string;
}

// ========== 字幕样式 ==========

export interface SubtitleStyle {
  fontFamily: string;
  fontSize: number;
  color: string;
  strokeColor: string;
  strokeWidth: number;
  position: 'top' | 'center' | 'bottom';
  offsetX: number;
  offsetY: number;
  animation: 'none' | 'fadeIn' | 'typewriter' | 'popup';
  animationDuration: number;
}

// ========== 资源类型 ==========

export type AssetCategory = 
  | 'shots'      // 分镜头（包含图片+视频）
  | 'images'     // 独立图片素材
  | 'videos'     // 独立视频素材
  | 'audio'      // 音频/音效
  | 'subtitles'  // 字幕预设
  | 'characters' // 角色资源
  | 'scenes';    // 场景资源

export interface ShotAsset {
  shotId: number;
  sceneId: number;
  sceneName: string;
  shotNumber: number;
  
  // 关联资源
  imageUrl: string | null;
  imagePath: string | null;
  imageStatus: 'none' | 'pending' | 'generating' | 'completed' | 'failed';
  videoUrl: string | null;
  videoPath: string | null;
  videoStatus: 'none' | 'pending' | 'generating' | 'completed' | 'failed';
  
  // 预设时长（秒）
  defaultDuration: number;
  
  // 字幕数据
  dialogues: {
    type: 'narration' | 'dialogue' | 'inner' | 'off_screen';
    speaker: string;
    text: string;
  }[];
  
  // 角色信息
  characters: string[];
  
  // 图片提示词
  imagePrompt?: string;
}

export interface SceneAssetGroup {
  sceneId: number;
  sceneName: string;
  shots: ShotAsset[];
}

// ========== 编辑项目 ==========

export interface EditorProject {
  id: string;
  projectId: string;           // 关联的小说项目 ID
  name: string;
  createdAt: string;
  updatedAt: string;
  
  // 画布设置
  canvas: {
    width: number;             // 1920
    height: number;            // 1080
    frameRate: number;         // 30
    aspectRatio: '16:9' | '9:16' | '1:1';
  };
  
  // 轨道配置
  tracks: Track[];
  
  // 当前时间
  currentTime: number;
  
  // 总时长（自动计算）
  duration: number;
}

// ========== 编辑操作历史 ==========

export type EditOperationType = 
  | 'add_clip'
  | 'remove_clip'
  | 'move_clip'
  | 'trim_clip'
  | 'split_clip'
  | 'update_clip'
  | 'add_track'
  | 'remove_track'
  | 'update_track';

export interface EditOperation {
  id: string;
  type: EditOperationType;
  timestamp: number;
  data: {
    before: any;
    after: any;
  };
}

// ========== 播放状态 ==========

export interface PlaybackState {
  isPlaying: boolean;
  currentTime: number;        // 毫秒
  playbackRate: number;       // 0.5 - 2.0
  volume: number;             // 0 - 100
  isMuted: boolean;
}

// ========== 选择状态 ==========

export interface SelectionState {
  selectedClipIds: string[];
  selectedTrackId: string | null;
  timeRange: {
    start: number;
    end: number;
  } | null;
}

// ========== 时间轴状态 ==========

export interface TimelineState {
  zoom: number;               // 缩放级别 1-100
  scrollPosition: number;     // 水平滚动位置
  pixelsPerSecond: number;    // 每秒像素数
  snapEnabled: boolean;       // 吸附开关
  showWaveform: boolean;      // 显示波形
}

// ========== 导出配置 ==========

export interface ExportConfig {
  resolution: '720p' | '1080p' | '4K';
  format: 'mp4' | 'mov';
  frameRate: number;
  includeAudio: boolean;
  audioSampleRate: number;
}

// ========== 组件 Props ==========

export interface EditorTabProps {
  analysisId: string | null;
  scenes: SceneAssetGroup[];
  isLoading: boolean;
  onRefresh: () => void;
  projectName?: string;  // 项目名称
}

export interface AssetPanelProps {
  scenes: SceneAssetGroup[];
  isCollapsed: boolean;
  onToggleCollapse: () => void;
  onAssetDragStart: (asset: ShotAsset, type: 'image' | 'video') => void;
  onAssetDoubleClick: (asset: ShotAsset) => void;
  onGoToShot: (shotId: number, sceneId: number) => void;
}

export interface PreviewPanelProps {
  currentTime: number;
  isPlaying: boolean;
  playbackRate: number;
  duration: number;
  currentClip: Clip | null;
  subtitles: Clip[];
  aspectRatio: '16:9' | '9:16' | '1:1';
  onPlay: () => void;
  onPause: () => void;
  onSeek: (time: number) => void;
  onRateChange: (rate: number) => void;
}

export interface PropertyPanelProps {
  selectedClips: Clip[];
  isCollapsed: boolean;
  onToggleCollapse: () => void;
  onClipUpdate: (clipId: string, updates: Partial<Clip>) => void;
  onClipDelete: (clipId: string) => void;
  projectInfo: {
    duration: number;
    resolution: string;
    frameRate: number;
    trackStats: Record<TrackType, number>;
  };
}

export interface TimelinePanelProps {
  tracks: Track[];
  currentTime: number;
  duration: number;
  zoom: number;
  scrollPosition: number;
  selectedClipIds: string[];
  snapEnabled: boolean;
  onTrackAdd: (type: TrackType) => void;
  onTrackUpdate: (trackId: string, updates: Partial<Track>) => void;
  onTrackDelete: (trackId: string) => void;
  onClipSelect: (clipId: string, multi?: boolean) => void;
  onClipMove: (clipId: string, newStartTime: number, newTrackId?: string) => void;
  onClipTrim: (clipId: string, edge: 'start' | 'end', newTime: number) => void;
  onClipSplit: (clipId: string, splitTime: number) => void;
  onClipAdd: (trackId: string, clip: Omit<Clip, 'id'>) => void;
  onTimeChange: (time: number) => void;
  onZoomChange: (zoom: number) => void;
  onScrollChange: (position: number) => void;
  onSnapToggle: () => void;
}
