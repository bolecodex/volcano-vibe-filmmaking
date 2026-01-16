/**
 * 播放引擎模块导出
 */

export { ClockSource, getClockSource, resetClockSource } from './ClockSource';
export type { ClockSourceState, FrameCallback } from './ClockSource';

export { TimelineController, createTimelineController } from './TimelineController';
export type { 
  TimelineClip, 
  ClipAtTime, 
  ClipBoundaryInfo, 
  ClipChangeCallback 
} from './TimelineController';

export { FrameBuffer, createFrameBuffer } from './FrameBuffer';
export type { 
  BufferedFrame, 
  FrameBufferConfig, 
  FrameBufferStats 
} from './FrameBuffer';

export { AudioEngine, createAudioEngine } from './AudioEngine';
export type { 
  AudioSource, 
  AudioEngineState 
} from './AudioEngine';

export { PlaybackEngine, createPlaybackEngine } from './PlaybackEngine';
export type { 
  PlaybackEngineConfig, 
  PlaybackState,
  TimeUpdateCallback,
  StateChangeCallback,
  FrameRenderCallback,
} from './PlaybackEngine';
