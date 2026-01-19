# Canvas 帧级渲染播放引擎重构方案

## 目录

1. [问题分析](#1-问题分析)
2. [架构设计](#2-架构设计)
3. [重构阶段](#3-重构阶段)
4. [详细改动清单](#4-详细改动清单)
5. [文件变更列表](#5-文件变更列表)
6. [测试计划](#6-测试计划)

---

## 1. 问题分析

### 1.1 当前架构问题

```
┌─────────────────────────────────────────────────────────────┐
│                      当前问题架构                            │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│   PlaybackEngineContext          UnifiedPlayer              │
│   ┌─────────────────┐           ┌─────────────────┐        │
│   │ isPlaying       │◄─────────►│ video.paused   │        │
│   │ currentTimeMs   │◄─────────►│ video.currentTime│       │
│   │ currentClip     │◄─────────►│ activeVideo A/B │        │
│   └─────────────────┘           └─────────────────┘        │
│           │                              │                  │
│           │     状态分裂，互相依赖        │                  │
│           └──────────────────────────────┘                  │
│                                                             │
│   问题：                                                    │
│   1. Context 和 UnifiedPlayer 都想控制播放                  │
│   2. video 元素自主播放，与 React 状态不同步                 │
│   3. 片段切换时多个 useEffect 竞争触发                      │
│   4. A/B 双缓冲切换逻辑复杂，容易卡死                       │
└─────────────────────────────────────────────────────────────┘
```

### 1.2 根本原因

| 问题 | 原因 | 影响 |
|------|------|------|
| 片段切换卡死 | `useEffect` 依赖 `currentTimeMs`，每帧触发 | 频繁重渲染 |
| 播放/暂停不响应 | 状态分散在 Context 和 video 元素 | 状态不同步 |
| React 内部错误 | Provider 频繁重建，依赖数组不稳定 | 组件崩溃 |
| 音频重复 | Context 和 UnifiedPlayer 都播放音频 | 声音叠加 |

---

## 2. 架构设计

### 2.1 新架构概览

```
┌─────────────────────────────────────────────────────────────┐
│                    Canvas 帧级渲染架构                       │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│   ┌─────────────────────────────────────────────────────┐   │
│   │                 MasterClock                          │   │
│   │  • 使用 performance.now() + RAF                     │   │
│   │  • 唯一时间源，驱动所有播放逻辑                       │   │
│   │  • 不依赖 video.currentTime                         │   │
│   └────────────────────────┬────────────────────────────┘   │
│                            │                                 │
│                            ▼ tick(currentTimeMs)             │
│   ┌─────────────────────────────────────────────────────┐   │
│   │                 CanvasPlaybackEngine                 │   │
│   │  • 接收时钟 tick，计算当前应显示的帧                  │   │
│   │  • 管理 VideoDecoderPool（隐藏视频元素）              │   │
│   │  • 管理 AudioManager（Web Audio API）                │   │
│   │  • 渲染帧到 Canvas                                   │   │
│   └────────────────────────┬────────────────────────────┘   │
│                            │                                 │
│            ┌───────────────┼───────────────┐                │
│            ▼               ▼               ▼                │
│   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│   │VideoDecoder │  │ImageLoader  │  │AudioManager │        │
│   │   Pool      │  │   Pool      │  │(Web Audio)  │        │
│   │ (隐藏解码)   │  │ (预加载)    │  │             │        │
│   └──────┬──────┘  └──────┬──────┘  └─────────────┘        │
│          │                │                                  │
│          └────────────────┼────────────────┘                │
│                           ▼                                  │
│   ┌─────────────────────────────────────────────────────┐   │
│   │                  CanvasRenderer                      │   │
│   │  • 接收解码帧或图片                                   │   │
│   │  • drawImage 到 <canvas>                            │   │
│   │  • 处理缩放、letterbox                               │   │
│   └─────────────────────────────────────────────────────┘   │
│                                                             │
│   ┌─────────────────────────────────────────────────────┐   │
│   │              CanvasPlaybackContext                   │   │
│   │  • React 层包装，提供 hooks                          │   │
│   │  • 只读状态，不驱动播放                               │   │
│   │  • 命令式方法：play(), pause(), seek()               │   │
│   └─────────────────────────────────────────────────────┘   │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 核心设计原则

1. **单一时钟源**：`MasterClock` 是唯一时间驱动，不依赖 `video.timeupdate`
2. **视频只用于解码**：`<video>` 元素设置 `display: none`，不直接显示
3. **Canvas 统一渲染**：所有内容（视频帧、图片）绘制到 `<canvas>`
4. **React 只读状态**：Context 只提供状态读取和命令方法，不驱动播放
5. **音频独立管理**：使用 Web Audio API，与视频解码分离

### 2.3 数据流

```
用户操作 (play/pause/seek)
        │
        ▼
┌─────────────────────────┐
│ CanvasPlaybackContext   │ ← React 层
│  (命令方法)              │
└───────────┬─────────────┘
            │
            ▼
┌─────────────────────────┐
│ CanvasPlaybackEngine    │ ← 核心引擎（纯 TypeScript）
│  • 处理命令              │
│  • 更新内部状态          │
│  • 通知状态变化          │
└───────────┬─────────────┘
            │
            ▼
┌─────────────────────────┐
│ MasterClock (RAF)       │ ← 时钟驱动
│  • tick(currentTimeMs)  │
└───────────┬─────────────┘
            │
    ┌───────┴───────┐
    ▼               ▼
┌─────────┐   ┌─────────┐
│ 视频解码 │   │ 音频播放 │
└────┬────┘   └─────────┘
     │
     ▼
┌─────────────────────────┐
│ CanvasRenderer          │
│  • drawImage(frame)     │
└─────────────────────────┘
```

---

## 3. 重构阶段

### Phase 1: 核心引擎重构 [预计改动 5 个文件]

创建新的 Canvas 渲染核心，与现有代码隔离。

| 步骤 | 文件 | 操作 | 说明 |
|------|------|------|------|
| 1.1 | `engine/MasterClock.ts` | **新建** | 高精度时钟，替代现有 ClockSource |
| 1.2 | `engine/VideoDecoderPool.ts` | **新建** | 视频解码池，隐藏视频元素 |
| 1.3 | `engine/ImageLoaderPool.ts` | **新建** | 图片预加载池 |
| 1.4 | `engine/CanvasRenderer.ts` | **新建** | Canvas 渲染器 |
| 1.5 | `engine/CanvasPlaybackEngine.ts` | **新建** | 主引擎，整合以上组件 |

### Phase 2: Context 重写 [预计改动 2 个文件]

用新的 Context 替换现有的 PlaybackEngineContext。

| 步骤 | 文件 | 操作 | 说明 |
|------|------|------|------|
| 2.1 | `context/CanvasPlaybackContext.tsx` | **新建** | 新的 React Context |
| 2.2 | `context/PlaybackEngineContext.tsx` | **废弃/移除** | 逐步移除旧 Context |

### Phase 3: 播放器组件重写 [预计改动 2 个文件]

用 Canvas 播放器替换 UnifiedPlayer。

| 步骤 | 文件 | 操作 | 说明 |
|------|------|------|------|
| 3.1 | `components/CanvasPlayer.tsx` | **新建** | 新的 Canvas 播放器组件 |
| 3.2 | `components/UnifiedPlayer.tsx` | **废弃/移除** | 逐步移除旧播放器 |

### Phase 4: 集成与清理 [预计改动 3 个文件]

更新父组件，移除废弃代码。

| 步骤 | 文件 | 操作 | 说明 |
|------|------|------|------|
| 4.1 | `EditorTabContent.tsx` | **修改** | 使用新的 CanvasPlaybackProvider |
| 4.2 | `components/TimelinePanel.tsx` | **修改** | 适配新的 Context API |
| 4.3 | `engine/index.ts` | **修改** | 更新导出 |

---

## 4. 详细改动清单

### 4.1 Phase 1: 核心引擎重构

#### 4.1.1 新建 `engine/MasterClock.ts`

**职责**：提供稳定的高精度时钟源

```typescript
// 主要接口
interface MasterClockConfig {
  onTick: (currentTimeMs: number, deltaMs: number) => void;
  onBoundaryReached?: () => void;
}

class MasterClock {
  // 状态
  private currentTimeMs: number = 0;
  private isRunning: boolean = false;
  private playbackRate: number = 1.0;
  private minTimeMs: number = 0;
  private maxTimeMs: number = Infinity;
  
  // RAF 控制
  private rafId: number = 0;
  private lastFrameTime: number = 0;
  
  // 方法
  start(): void;
  pause(): void;
  stop(): void;
  seekTo(timeMs: number): void;
  setPlaybackRate(rate: number): void;
  setBounds(minMs: number, maxMs: number): void;
  getCurrentTime(): number;
  
  // 私有
  private tick(now: number): void;
}
```

**与现有 ClockSource 的区别**：
- 移除状态回调（状态由 Engine 统一管理）
- 简化 API，只关注时间驱动
- 添加边界检测和自动暂停

#### 4.1.2 新建 `engine/VideoDecoderPool.ts`

**职责**：管理隐藏的视频元素，提供帧数据

```typescript
interface DecodedFrame {
  timestamp: number;
  imageData: ImageBitmap | HTMLVideoElement;
  clipId: string;
}

interface VideoDecoderPoolConfig {
  maxPoolSize: number;        // 最大视频元素数量
  preloadCount: number;       // 预加载数量
}

class VideoDecoderPool {
  // 视频元素池
  private pool: Map<string, HTMLVideoElement> = new Map();
  private container: HTMLDivElement;  // 隐藏容器
  
  // 方法
  async preloadClip(clip: TimelineClip): Promise<void>;
  async getFrame(clipId: string, timeInClipMs: number): Promise<DecodedFrame | null>;
  seekTo(clipId: string, timeInClipMs: number): void;
  play(clipId: string): void;
  pause(clipId: string): void;
  pauseAll(): void;
  cleanup(): void;
  
  // 私有
  private createVideoElement(): HTMLVideoElement;
  private evictLRU(): void;
}
```

**关键改进**：
- 视频元素放入隐藏 div，不显示
- 提供 `getFrame()` 方法获取当前帧用于 Canvas 绘制
- LRU 缓存策略，控制内存占用

#### 4.1.3 新建 `engine/ImageLoaderPool.ts`

**职责**：预加载图片，提供 ImageBitmap

```typescript
interface LoadedImage {
  clipId: string;
  bitmap: ImageBitmap;
  width: number;
  height: number;
}

class ImageLoaderPool {
  private cache: Map<string, LoadedImage> = new Map();
  private loading: Set<string> = new Set();
  
  async preloadClip(clip: TimelineClip): Promise<void>;
  async getImage(clipId: string): Promise<LoadedImage | null>;
  cleanup(): void;
}
```

#### 4.1.4 新建 `engine/CanvasRenderer.ts`

**职责**：统一渲染到 Canvas

```typescript
interface RenderTarget {
  canvas: HTMLCanvasElement;
  ctx: CanvasRenderingContext2D;
  width: number;
  height: number;
}

interface RenderOptions {
  scaleMode: 'contain' | 'cover' | 'fill';
  backgroundColor: string;
}

class CanvasRenderer {
  private target: RenderTarget | null = null;
  private options: RenderOptions;
  
  setCanvas(canvas: HTMLCanvasElement): void;
  setOptions(options: Partial<RenderOptions>): void;
  
  // 渲染方法
  renderVideoFrame(video: HTMLVideoElement): void;
  renderImage(image: ImageBitmap | HTMLImageElement): void;
  renderLoading(): void;
  renderError(message: string): void;
  clear(): void;
  
  // 私有
  private calculateDrawRect(sourceWidth: number, sourceHeight: number): DOMRect;
}
```

**关键改进**：
- 统一处理视频和图片的渲染
- 内置缩放和 letterbox 逻辑
- 提供加载和错误状态渲染

#### 4.1.5 新建 `engine/CanvasPlaybackEngine.ts`

**职责**：整合所有组件，提供统一播放控制

```typescript
// 状态类型
interface CanvasPlaybackState {
  isPlaying: boolean;
  currentTimeMs: number;
  totalDurationMs: number;
  currentClip: TimelineClip | null;
  currentClipIndex: number;
  volume: number;
  isMuted: boolean;
  playbackRate: number;
  isBuffering: boolean;
  error: string | null;
}

// 事件类型
type StateChangeCallback = (state: CanvasPlaybackState) => void;
type ClipChangeCallback = (prevClip: TimelineClip | null, nextClip: TimelineClip | null) => void;

// 配置
interface CanvasPlaybackEngineConfig {
  canvas: HTMLCanvasElement;
  clips: TimelineClip[];
  preloadCount?: number;
  scaleMode?: 'contain' | 'cover' | 'fill';
}

class CanvasPlaybackEngine {
  // 组件
  private clock: MasterClock;
  private videoPool: VideoDecoderPool;
  private imagePool: ImageLoaderPool;
  private renderer: CanvasRenderer;
  private audioManager: AudioEngine;  // 复用现有
  private timeline: TimelineController;  // 复用现有
  
  // 状态
  private state: CanvasPlaybackState;
  
  // 回调
  private stateCallbacks: Set<StateChangeCallback> = new Set();
  private clipCallbacks: Set<ClipChangeCallback> = new Set();
  
  // 构造
  constructor(config: CanvasPlaybackEngineConfig);
  
  // 公共方法
  play(): void;
  pause(): void;
  stop(): void;
  seek(timeMs: number): void;
  seekToClip(clipId: string): void;
  stepForward(): void;
  stepBackward(): void;
  setVolume(volume: number): void;
  setMuted(muted: boolean): void;
  setPlaybackRate(rate: number): void;
  
  // 数据更新
  updateClips(clips: TimelineClip[]): void;
  
  // 状态获取
  getState(): CanvasPlaybackState;
  
  // 回调注册
  onStateChange(callback: StateChangeCallback): () => void;
  onClipChange(callback: ClipChangeCallback): () => void;
  
  // 生命周期
  destroy(): void;
  
  // 私有方法
  private onClockTick(timeMs: number, deltaMs: number): void;
  private renderCurrentFrame(timeMs: number): void;
  private preloadUpcoming(timeMs: number): void;
  private handleClipTransition(prevClip: TimelineClip | null, nextClip: TimelineClip | null): void;
  private notifyStateChange(): void;
}
```

**关键流程**：

1. **play() 被调用**：
   ```
   1. clock.start()
   2. 当前片段是视频 → videoPool.play(clipId)
   3. audioManager.playAt(currentTimeMs)
   4. 通知状态变化
   ```

2. **clock.onTick(timeMs, deltaMs)**：
   ```
   1. timeline.getClipAtTime(timeMs) → 获取当前片段
   2. 检测片段切换 → handleClipTransition()
   3. renderCurrentFrame(timeMs)
   4. preloadUpcoming(timeMs)
   5. 通知状态变化
   ```

3. **renderCurrentFrame(timeMs)**：
   ```
   if (currentClip.assetType === 'video') {
     const video = videoPool.getVideoElement(clipId);
     renderer.renderVideoFrame(video);
   } else {
     const image = imagePool.getImage(clipId);
     renderer.renderImage(image);
   }
   ```

4. **handleClipTransition(prevClip, nextClip)**：
   ```
   1. 暂停 prevClip 的视频
   2. 如果 nextClip 是视频，seek 到正确位置并播放
   3. 通知 clipCallbacks
   ```

---

### 4.2 Phase 2: Context 重写

#### 4.2.1 新建 `context/CanvasPlaybackContext.tsx`

**职责**：React 层包装，提供 hooks

```typescript
// Context 值类型
interface CanvasPlaybackContextValue {
  // 状态（只读）
  isPlaying: boolean;
  currentTimeMs: number;
  totalDurationMs: number;
  currentClip: TimelineClip | null;
  currentClipIndex: number;
  volume: number;
  isMuted: boolean;
  playbackRate: number;
  isBuffering: boolean;
  error: string | null;
  clips: TimelineClip[];
  
  // 方法（命令式）
  play: () => void;
  pause: () => void;
  stop: () => void;
  togglePlayPause: () => void;
  seek: (timeMs: number) => void;
  seekToClip: (clipId: string) => void;
  stepForward: () => void;
  stepBackward: () => void;
  setVolume: (volume: number) => void;
  setMuted: (muted: boolean) => void;
  toggleMute: () => void;
  setPlaybackRate: (rate: number) => void;
  
  // Canvas ref（供 CanvasPlayer 使用）
  canvasRef: React.RefObject<HTMLCanvasElement>;
}

// Provider Props
interface CanvasPlaybackProviderProps {
  children: React.ReactNode;
  clips: TimelineClip[];
  initialTimeMs?: number;
}

// Provider 组件
function CanvasPlaybackProvider({ children, clips, initialTimeMs }: CanvasPlaybackProviderProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const engineRef = useRef<CanvasPlaybackEngine | null>(null);
  const [state, setState] = useState<CanvasPlaybackState>(initialState);
  
  // 初始化引擎
  useEffect(() => {
    if (!canvasRef.current) return;
    
    engineRef.current = new CanvasPlaybackEngine({
      canvas: canvasRef.current,
      clips,
    });
    
    // 订阅状态变化
    const unsubscribe = engineRef.current.onStateChange((newState) => {
      setState(newState);
    });
    
    return () => {
      unsubscribe();
      engineRef.current?.destroy();
    };
  }, []);  // 只在挂载时初始化
  
  // clips 变化时更新
  useEffect(() => {
    engineRef.current?.updateClips(clips);
  }, [clips]);
  
  // 方法（使用 useCallback 保持稳定引用）
  const play = useCallback(() => engineRef.current?.play(), []);
  const pause = useCallback(() => engineRef.current?.pause(), []);
  // ...其他方法
  
  const value = useMemo(() => ({
    ...state,
    clips,
    play,
    pause,
    // ...
    canvasRef,
  }), [state, clips, play, pause, /* ... */]);
  
  return (
    <CanvasPlaybackContext.Provider value={value}>
      {children}
    </CanvasPlaybackContext.Provider>
  );
}

// Hook
function useCanvasPlayback(): CanvasPlaybackContextValue {
  const context = useContext(CanvasPlaybackContext);
  if (!context) {
    throw new Error('useCanvasPlayback must be used within CanvasPlaybackProvider');
  }
  return context;
}
```

**关键设计**：
- Engine 实例保存在 ref 中，不触发 React 重渲染
- 状态通过回调更新 useState，触发 UI 更新
- 方法使用 useCallback 包装，保持稳定引用
- 依赖数组精确控制，避免不必要的 effect 执行

---

### 4.3 Phase 3: 播放器组件重写

#### 4.3.1 新建 `components/CanvasPlayer.tsx`

**职责**：渲染 Canvas 和播放控制 UI

```typescript
interface CanvasPlayerProps {
  selectedAsset?: SelectedAsset | null;  // 兼容素材预览
}

function CanvasPlayer({ selectedAsset }: CanvasPlayerProps) {
  const {
    isPlaying,
    currentTimeMs,
    totalDurationMs,
    currentClip,
    volume,
    isMuted,
    isBuffering,
    error,
    play,
    pause,
    togglePlayPause,
    stepForward,
    stepBackward,
    toggleMute,
    canvasRef,
  } = useCanvasPlayback();
  
  // 素材预览模式（保持现有逻辑）
  const isAssetMode = !!selectedAsset;
  
  // 素材预览使用单独的 video/img 元素
  const assetVideoRef = useRef<HTMLVideoElement>(null);
  const [assetState, setAssetState] = useState({ ... });
  
  return (
    <div className="flex-1 flex flex-col bg-[#0a0a10] min-h-0">
      {/* 标题栏 */}
      <div className="flex-shrink-0 h-8 flex items-center justify-center ...">
        <span>{isAssetMode ? '素材预览' : '统一播放器'}</span>
      </div>
      
      {/* 预览区域 */}
      <div className="flex-1 flex items-center justify-center p-4 min-h-0 bg-black">
        {isAssetMode ? (
          // 素材预览：使用 video/img 元素
          <AssetPreview asset={selectedAsset} videoRef={assetVideoRef} />
        ) : (
          // 轨道播放：使用 Canvas
          <>
            <canvas
              ref={canvasRef}
              className="max-w-full max-h-full"
              style={{ aspectRatio: '16/9' }}
            />
            {isBuffering && <LoadingOverlay />}
            {error && <ErrorOverlay message={error} />}
          </>
        )}
      </div>
      
      {/* 控制栏 */}
      <PlaybackControls
        isAssetMode={isAssetMode}
        isPlaying={isAssetMode ? assetState.isPlaying : isPlaying}
        currentTimeMs={isAssetMode ? assetState.timeMs : currentTimeMs}
        totalDurationMs={isAssetMode ? assetState.durationMs : totalDurationMs}
        isMuted={isMuted}
        isBuffering={isBuffering}
        onPlayPause={() => { ... }}
        onStepForward={stepForward}
        onStepBackward={stepBackward}
        onToggleMute={toggleMute}
      />
    </div>
  );
}
```

**关键改进**：
- Canvas 作为主要渲染目标
- 素材预览保持独立逻辑
- 控制 UI 抽取为独立组件
- 加载和错误状态统一处理

---

### 4.4 Phase 4: 集成与清理

#### 4.4.1 修改 `EditorTabContent.tsx`

**改动点**：

1. **替换 Provider**：

```typescript
// 旧代码
import { PlaybackEngineProvider, usePlaybackEngineContext } from './context/PlaybackEngineContext';

// 新代码
import { CanvasPlaybackProvider, useCanvasPlayback } from './context/CanvasPlaybackContext';
```

2. **替换 Provider 树**：

```typescript
// 旧代码
<PlaybackEngineProvider clips={engineClips}>
  <VideoPoolProvider>
    <ResourceCacheProvider>
      <EditorTabContentInner {...props} />
    </ResourceCacheProvider>
  </VideoPoolProvider>
</PlaybackEngineProvider>

// 新代码
<CanvasPlaybackProvider clips={engineClips}>
  <EditorTabContentInner {...props} />
</CanvasPlaybackProvider>
```

3. **更新内部组件的 hook 调用**：

```typescript
// 旧代码
const {
  currentTimeMs,
  isPlaying,
  currentClip,
  totalDurationMs,
  seek,
  play,
  pause,
  togglePlayPause,
  setEditorReady,
  setResourceLoadProgress,
} = usePlaybackEngineContext();

// 新代码
const {
  currentTimeMs,
  isPlaying,
  currentClip,
  totalDurationMs,
  seek,
  play,
  pause,
  togglePlayPause,
  isBuffering,  // 新增
} = useCanvasPlayback();
```

4. **移除 VideoPoolContext 相关代码**：

```typescript
// 删除
const { preloadAll: videoPoolPreloadAll, preloadClips } = useVideoPool();

// 删除
const {
  getVideoElement: getCachedVideo,
  getThumbnailUrl: getCachedThumbnail,
  preloadAround: cachePreloadAround,
} = useResourceCache();
```

5. **移除资源预加载 useEffect**（由 Engine 内部处理）：

```typescript
// 删除这些 useEffect
useEffect(() => {
  if (clips.length === 0) return;
  if (clipsLoadedRef.current) return;
  if (isDraftLoading) return;
  // ...
}, [clips, isDraftLoading, cachePreloadAll]);

useEffect(() => {
  if (!currentClip || !isPlaying) return;
  preloadAround(currentClip.id, clips, 2);
}, [currentClip?.id, isPlaying, clips, preloadAround]);
```

6. **替换播放器组件**：

```typescript
// 旧代码
<UnifiedPlayer selectedAsset={selectedAsset} />

// 新代码
<CanvasPlayer selectedAsset={selectedAsset} />
```

#### 4.4.2 修改 `components/TimelinePanel.tsx`

**改动点**：

1. **更新 props 类型**（如有需要）

2. **确保 onSeek 回调兼容**：
   - 检查 `onSeek(timeMicros)` 的调用是否正确
   - 确认时间单位转换

#### 4.4.3 修改 `engine/index.ts`

**改动点**：

```typescript
// 添加新导出
export { MasterClock } from './MasterClock';
export { VideoDecoderPool } from './VideoDecoderPool';
export { ImageLoaderPool } from './ImageLoaderPool';
export { CanvasRenderer } from './CanvasRenderer';
export { CanvasPlaybackEngine, type CanvasPlaybackState } from './CanvasPlaybackEngine';

// 保留复用的导出
export { TimelineController, createTimelineController } from './TimelineController';
export type { TimelineClip, ClipAtTime, ClipBoundaryInfo } from './TimelineController';
export { AudioEngine, createAudioEngine } from './AudioEngine';

// 标记废弃
/** @deprecated 使用 CanvasPlaybackEngine 替代 */
export { PlaybackEngine } from './PlaybackEngine';
/** @deprecated 使用 MasterClock 替代 */
export { ClockSource } from './ClockSource';
```

---

## 5. 文件变更列表

### 5.1 新建文件（7 个）

| 文件路径 | 说明 |
|----------|------|
| `engine/MasterClock.ts` | 高精度时钟源 |
| `engine/VideoDecoderPool.ts` | 视频解码池 |
| `engine/ImageLoaderPool.ts` | 图片加载池 |
| `engine/CanvasRenderer.ts` | Canvas 渲染器 |
| `engine/CanvasPlaybackEngine.ts` | 主播放引擎 |
| `context/CanvasPlaybackContext.tsx` | React Context |
| `components/CanvasPlayer.tsx` | Canvas 播放器组件 |

### 5.2 修改文件（3 个）

| 文件路径 | 改动类型 | 说明 |
|----------|----------|------|
| `EditorTabContent.tsx` | 重构 | 使用新 Provider，移除旧代码 |
| `components/TimelinePanel.tsx` | 微调 | 确保兼容新 API |
| `engine/index.ts` | 更新 | 添加新导出，标记废弃 |

### 5.3 废弃/删除文件（5 个）

| 文件路径 | 状态 | 说明 |
|----------|------|------|
| `context/PlaybackEngineContext.tsx` | 废弃 | 由 CanvasPlaybackContext 替代 |
| `context/VideoPoolContext.tsx` | 废弃 | 功能内置到 Engine |
| `context/ResourceCacheContext.tsx` | 废弃 | 功能内置到 Engine |
| `components/UnifiedPlayer.tsx` | 废弃 | 由 CanvasPlayer 替代 |
| `engine/PlaybackEngine.ts` | 废弃 | 由 CanvasPlaybackEngine 替代 |

> 注意：废弃文件建议保留一段时间用于对照，待新架构稳定后再删除

---

## 6. 测试计划

### 6.1 单元测试

| 测试项 | 预期结果 |
|--------|----------|
| MasterClock.start() | RAF 循环启动，tick 回调被调用 |
| MasterClock.pause() | RAF 停止，时间不再推进 |
| MasterClock.seekTo() | 时间跳转正确，边界检测生效 |
| VideoDecoderPool.preloadClip() | 视频元素创建并加载 |
| VideoDecoderPool.getFrame() | 返回正确的帧数据 |
| CanvasRenderer.renderVideoFrame() | Canvas 正确绘制视频帧 |
| CanvasRenderer.renderImage() | Canvas 正确绘制图片 |

### 6.2 集成测试

| 测试场景 | 操作 | 预期结果 |
|----------|------|----------|
| 播放/暂停 | 点击播放按钮 | 视频开始播放，时间推进 |
| Seek | 点击时间轴 | 跳转到指定时间，画面更新 |
| 片段切换 | 播放到片段边界 | 无缝切换，无卡顿 |
| 图片片段 | 播放图片片段 | 图片显示正确时长 |
| 混合片段 | 视频→图片→视频 | 所有切换正常 |
| 快进/快退 | 调整播放速率 | 速率变化，音画同步 |
| 音量控制 | 调整音量/静音 | 音量变化正确 |

### 6.3 压力测试

| 测试项 | 条件 | 预期结果 |
|--------|------|----------|
| 大量片段 | 100+ 片段 | 流畅播放，无卡顿 |
| 快速 Seek | 频繁点击时间轴 | 无崩溃，响应正常 |
| 长时间播放 | 播放 30+ 分钟 | 内存稳定，无泄漏 |

### 6.4 兼容性测试

| 浏览器 | 版本 | 预期结果 |
|--------|------|----------|
| Chrome | 最新 | 完全支持 |
| Safari | 最新 | 完全支持 |
| Firefox | 最新 | 完全支持 |
| Edge | 最新 | 完全支持 |

---

## 附录 A: 关键代码模板

### A.1 MasterClock tick 循环

```typescript
private tick = (now: number): void => {
  if (!this.isRunning) return;
  
  // 计算时间增量
  const deltaMs = (now - this.lastFrameTime) * this.playbackRate;
  this.lastFrameTime = now;
  
  // 更新时间
  const newTime = this.currentTimeMs + deltaMs;
  
  // 边界检查
  if (newTime >= this.maxTimeMs) {
    this.currentTimeMs = this.maxTimeMs;
    this.pause();
    this.onBoundaryReached?.();
    this.onTick(this.currentTimeMs, deltaMs);
    return;
  }
  
  this.currentTimeMs = Math.max(this.minTimeMs, newTime);
  
  // 通知回调
  this.onTick(this.currentTimeMs, deltaMs);
  
  // 继续下一帧
  this.rafId = requestAnimationFrame(this.tick);
};
```

### A.2 CanvasPlaybackEngine 帧处理

```typescript
private onClockTick(timeMs: number, deltaMs: number): void {
  // 1. 获取当前片段
  const clipInfo = this.timeline.getClipAtTime(timeMs);
  
  if (!clipInfo) {
    this.renderer.clear();
    return;
  }
  
  // 2. 检测片段切换
  if (clipInfo.clip.id !== this.state.currentClip?.id) {
    this.handleClipTransition(this.state.currentClip, clipInfo.clip);
  }
  
  // 3. 更新状态
  this.state.currentTimeMs = timeMs;
  this.state.currentClip = clipInfo.clip;
  this.state.currentClipIndex = clipInfo.clipIndex;
  
  // 4. 渲染当前帧
  this.renderCurrentFrame(clipInfo);
  
  // 5. 预加载
  this.preloadUpcoming(timeMs);
  
  // 6. 通知状态变化
  this.notifyStateChange();
}

private renderCurrentFrame(clipInfo: ClipAtTime): void {
  const { clip, offsetInSource } = clipInfo;
  
  if (clip.assetType === 'video') {
    const video = this.videoPool.getVideoElement(clip.id);
    if (video && video.readyState >= 2) {
      this.renderer.renderVideoFrame(video);
    } else {
      this.renderer.renderLoading();
    }
  } else {
    const image = this.imagePool.getImage(clip.id);
    if (image) {
      this.renderer.renderImage(image.bitmap);
    } else {
      this.renderer.renderLoading();
    }
  }
}
```

### A.3 Canvas 渲染

```typescript
renderVideoFrame(video: HTMLVideoElement): void {
  if (!this.ctx || !this.target) return;
  
  const { x, y, width, height } = this.calculateDrawRect(
    video.videoWidth,
    video.videoHeight
  );
  
  this.ctx.fillStyle = this.options.backgroundColor;
  this.ctx.fillRect(0, 0, this.target.width, this.target.height);
  
  this.ctx.drawImage(video, x, y, width, height);
}

private calculateDrawRect(sourceWidth: number, sourceHeight: number): DOMRect {
  const targetRatio = this.target!.width / this.target!.height;
  const sourceRatio = sourceWidth / sourceHeight;
  
  let drawWidth: number;
  let drawHeight: number;
  
  if (this.options.scaleMode === 'contain') {
    if (sourceRatio > targetRatio) {
      drawWidth = this.target!.width;
      drawHeight = drawWidth / sourceRatio;
    } else {
      drawHeight = this.target!.height;
      drawWidth = drawHeight * sourceRatio;
    }
  } else if (this.options.scaleMode === 'cover') {
    if (sourceRatio > targetRatio) {
      drawHeight = this.target!.height;
      drawWidth = drawHeight * sourceRatio;
    } else {
      drawWidth = this.target!.width;
      drawHeight = drawWidth / sourceRatio;
    }
  } else {
    drawWidth = this.target!.width;
    drawHeight = this.target!.height;
  }
  
  const x = (this.target!.width - drawWidth) / 2;
  const y = (this.target!.height - drawHeight) / 2;
  
  return new DOMRect(x, y, drawWidth, drawHeight);
}
```

---

## 附录 B: 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| Canvas 性能不足 | 帧率低 | 使用 OffscreenCanvas, 降低分辨率 |
| 视频解码延迟 | 切换卡顿 | 预加载更多片段，使用 preload="auto" |
| 内存占用过高 | 崩溃 | 实现 LRU 缓存，限制池大小 |
| 音视频不同步 | 体验差 | 定期同步检查，参考 AudioEngine |
| 跨域问题 | 加载失败 | 确保 CORS 配置正确 |

---

## 附录 C: 时间估算

| 阶段 | 文件数 | 复杂度 |
|------|--------|--------|
| Phase 1: 核心引擎 | 5 | 高 |
| Phase 2: Context | 1 | 中 |
| Phase 3: 播放器 | 1 | 中 |
| Phase 4: 集成 | 3 | 中 |
| 测试与调试 | - | 高 |

---

**文档版本**：1.0  
**创建日期**：2026-01-19  
**作者**：AI Assistant
