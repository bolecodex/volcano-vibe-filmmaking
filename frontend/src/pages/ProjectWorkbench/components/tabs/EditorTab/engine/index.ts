/**
 * Canvas 播放引擎模块导出 (v2)
 * 
 * 专业级架构组件：
 * - AssetManager: 三层资源管理（缩略图/代理/原始）
 * - PreloadScheduler: 智能预加载调度器
 * - FrameCache: 帧级缓存
 * - MasterClock: 高精度时钟源
 * - CanvasRenderer: Canvas 渲染器
 * - CanvasPlaybackEngine: 主播放引擎
 * 
 * 保留复用：
 * - TimelineController: 时间轴控制器
 * - AudioEngine: 音频引擎
 */

// ========== 新架构核心 (v2) ==========

export { AssetManager, createAssetManager } from './AssetManager';
export type { 
  AssetManagerConfig, 
  AssetInfo, 
  AssetLevel, 
  BestResource,
  AssetReadyCallback,
  AssetErrorCallback,
} from './AssetManager';

export { PreloadScheduler, createPreloadScheduler, PRIORITY } from './PreloadScheduler';

export { FrameCache, createFrameCache } from './FrameCache';

export { MasterClock, createMasterClock } from './MasterClock';
export type { MasterClockConfig, MasterClockState, TickCallback, BoundaryCallback } from './MasterClock';

export { CanvasRenderer, createCanvasRenderer } from './CanvasRenderer';
export type { CanvasRendererConfig, ScaleMode, RenderRect } from './CanvasRenderer';

export { CanvasPlaybackEngine, createCanvasPlaybackEngine } from './CanvasPlaybackEngine';
export type { 
  CanvasPlaybackEngineConfig, 
  CanvasPlaybackState,
  StateChangeCallback,
  ClipChangeCallback,
} from './CanvasPlaybackEngine';

// ========== 保留复用 ==========

export { TimelineController, createTimelineController } from './TimelineController';
export type { 
  TimelineClip, 
  ClipAtTime, 
  ClipBoundaryInfo, 
  ClipChangeCallback as TimelineClipChangeCallback,
} from './TimelineController';

export { AudioEngine, createAudioEngine } from './AudioEngine';
export type { 
  AudioSource, 
  AudioEngineState,
} from './AudioEngine';

// ========== 已废弃（保留兼容但不推荐使用）==========
// VideoDecoderPool 和 ImageLoaderPool 已被 AssetManager 替代
