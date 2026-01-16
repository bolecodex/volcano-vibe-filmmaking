/**
 * useWebCodecs - WebCodecs 硬件加速解码 Hook
 * 
 * 核心功能：
 * 1. 检测 WebCodecs 支持和硬件加速能力
 * 2. 管理 VideoDecoder 生命周期
 * 3. 处理帧解码和渲染
 * 
 * 工作流程：
 * 1. 通过 IPC 获取编码数据块
 * 2. 使用 VideoDecoder 解码
 * 3. 将 VideoFrame 绘制到 Canvas
 */

import { useState, useEffect, useCallback, useRef } from 'react';

// ============================================================================
//                              类型定义
// ============================================================================

interface CodecConfig {
  codec: string;
  codedWidth: number;
  codedHeight: number;
  description?: number[];
}

interface EncodedChunk {
  type: 'key' | 'delta';
  timestamp: number;  // 微秒
  duration: number;   // 微秒
  data: number[];
}

interface WebCodecsState {
  supported: boolean;
  hardwareAcceleration: boolean;
  loading: boolean;
  error: string | null;
  ready: boolean;
}

interface DecoderState {
  configured: boolean;
  decodeQueueSize: number;
  lastDecodedTimestamp: number;
}

// ============================================================================
//                              工具函数
// ============================================================================

const isElectron = (): boolean => {
  return typeof window !== 'undefined' && 'electron' in window;
};

const isWebCodecsSupported = (): boolean => {
  return typeof VideoDecoder !== 'undefined' && 
         typeof VideoFrame !== 'undefined' &&
         typeof EncodedVideoChunk !== 'undefined';
};

// ============================================================================
//                              Hook
// ============================================================================

export function useWebCodecs() {
  const [state, setState] = useState<WebCodecsState>({
    supported: false,
    hardwareAcceleration: false,
    loading: true,
    error: null,
    ready: false,
  });
  
  const [decoderState, setDecoderState] = useState<DecoderState>({
    configured: false,
    decodeQueueSize: 0,
    lastDecodedTimestamp: 0,
  });
  
  const decoderRef = useRef<VideoDecoder | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const ctxRef = useRef<CanvasRenderingContext2D | null>(null);
  const pendingFramesRef = useRef<Map<number, VideoFrame>>(new Map());
  const currentConfigRef = useRef<CodecConfig | null>(null);
  const onFrameCallbackRef = useRef<((timestamp: number) => void) | null>(null);
  
  // ========== 初始化检测 ==========
  useEffect(() => {
    const checkSupport = async () => {
      if (!isWebCodecsSupported()) {
        setState(prev => ({
          ...prev,
          supported: false,
          loading: false,
          error: 'WebCodecs API not supported',
        }));
        return;
      }
      
      // 检测硬件加速支持
      let hwAccel = false;
      
      try {
        // 测试 H.264 硬件解码
        const testConfig: VideoDecoderConfig = {
          codec: 'avc1.640028', // H.264 High Profile Level 4.0
          codedWidth: 1920,
          codedHeight: 1080,
          hardwareAcceleration: 'prefer-hardware',
        };
        
        const support = await VideoDecoder.isConfigSupported(testConfig);
        hwAccel = support.supported === true;
        
        console.log('[useWebCodecs] H.264 硬件加速:', hwAccel);
        
        // 如果硬件不支持，检查软件解码
        if (!hwAccel) {
          const softwareConfig = { ...testConfig, hardwareAcceleration: 'prefer-software' as const };
          const softwareSupport = await VideoDecoder.isConfigSupported(softwareConfig);
          console.log('[useWebCodecs] H.264 软件解码:', softwareSupport.supported);
        }
      } catch (error) {
        console.warn('[useWebCodecs] 硬件加速检测失败:', error);
      }
      
      setState(prev => ({
        ...prev,
        supported: true,
        hardwareAcceleration: hwAccel,
        loading: false,
        ready: true,
      }));
    };
    
    checkSupport();
    
    return () => {
      // 清理解码器
      if (decoderRef.current) {
        try {
          decoderRef.current.close();
        } catch {}
        decoderRef.current = null;
      }
      
      // 清理待处理帧
      pendingFramesRef.current.forEach(frame => {
        try {
          frame.close();
        } catch {}
      });
      pendingFramesRef.current.clear();
    };
  }, []);
  
  // ========== 配置解码器 ==========
  const configure = useCallback(async (config: CodecConfig): Promise<boolean> => {
    if (!state.supported) {
      console.warn('[useWebCodecs] WebCodecs not supported');
      return false;
    }
    
    // 如果已配置相同的编解码器，跳过
    if (currentConfigRef.current?.codec === config.codec &&
        currentConfigRef.current?.codedWidth === config.codedWidth &&
        currentConfigRef.current?.codedHeight === config.codedHeight) {
      return true;
    }
    
    // 关闭旧解码器
    if (decoderRef.current) {
      try {
        decoderRef.current.close();
      } catch {}
    }
    
    // 清理待处理帧
    pendingFramesRef.current.forEach(frame => {
      try {
        frame.close();
      } catch {}
    });
    pendingFramesRef.current.clear();
    
    try {
      // 创建新解码器
      decoderRef.current = new VideoDecoder({
        output: (frame) => {
          // 存储帧
          const timestamp = frame.timestamp || 0;
          
          // 限制缓存帧数量
          if (pendingFramesRef.current.size > 10) {
            const oldest = Math.min(...pendingFramesRef.current.keys());
            const oldFrame = pendingFramesRef.current.get(oldest);
            if (oldFrame) {
              try { oldFrame.close(); } catch {}
            }
            pendingFramesRef.current.delete(oldest);
          }
          
          pendingFramesRef.current.set(timestamp, frame);
          
          setDecoderState(prev => ({
            ...prev,
            lastDecodedTimestamp: timestamp,
            decodeQueueSize: pendingFramesRef.current.size,
          }));
          
          // 通知回调
          onFrameCallbackRef.current?.(timestamp);
        },
        error: (error) => {
          console.error('[useWebCodecs] 解码错误:', error);
          setState(prev => ({ ...prev, error: error.message }));
        },
      });
      
      // 配置解码器
      const decoderConfig: VideoDecoderConfig = {
        codec: config.codec,
        codedWidth: config.codedWidth,
        codedHeight: config.codedHeight,
        hardwareAcceleration: state.hardwareAcceleration ? 'prefer-hardware' : 'prefer-software',
      };
      
      // 添加 description（如果有）
      if (config.description && config.description.length > 0) {
        decoderConfig.description = new Uint8Array(config.description);
      }
      
      // 检查支持
      const support = await VideoDecoder.isConfigSupported(decoderConfig);
      if (!support.supported) {
        throw new Error(`Codec not supported: ${config.codec}`);
      }
      
      decoderRef.current.configure(decoderConfig);
      currentConfigRef.current = config;
      
      setDecoderState(prev => ({ ...prev, configured: true }));
      
      console.log('[useWebCodecs] 解码器已配置:', config.codec);
      return true;
    } catch (error) {
      console.error('[useWebCodecs] 配置失败:', error);
      setState(prev => ({ ...prev, error: String(error) }));
      return false;
    }
  }, [state.supported, state.hardwareAcceleration]);
  
  // ========== 解码帧 ==========
  const decode = useCallback(async (chunks: EncodedChunk[]): Promise<void> => {
    if (!decoderRef.current || decoderRef.current.state !== 'configured') {
      console.warn('[useWebCodecs] 解码器未配置');
      return;
    }
    
    for (const chunk of chunks) {
      try {
        const encodedChunk = new EncodedVideoChunk({
          type: chunk.type,
          timestamp: chunk.timestamp,
          duration: chunk.duration,
          data: new Uint8Array(chunk.data),
        });
        
        decoderRef.current.decode(encodedChunk);
      } catch (error) {
        console.error('[useWebCodecs] 解码帧失败:', error);
      }
    }
    
    // 等待解码完成
    await decoderRef.current.flush();
  }, []);
  
  // ========== 渲染帧到 Canvas ==========
  const renderFrame = useCallback((timestamp: number): boolean => {
    const frame = pendingFramesRef.current.get(timestamp);
    if (!frame) {
      // 尝试找最接近的帧
      const timestamps = Array.from(pendingFramesRef.current.keys());
      if (timestamps.length === 0) return false;
      
      const closest = timestamps.reduce((prev, curr) => 
        Math.abs(curr - timestamp) < Math.abs(prev - timestamp) ? curr : prev
      );
      
      if (Math.abs(closest - timestamp) > 100000) { // 100ms 阈值
        return false;
      }
      
      return renderFrame(closest);
    }
    
    const canvas = canvasRef.current;
    const ctx = ctxRef.current;
    
    if (!canvas || !ctx) {
      // 尝试获取上下文
      if (canvas && !ctx) {
        ctxRef.current = canvas.getContext('2d');
      }
      return false;
    }
    
    try {
      // 调整 Canvas 尺寸
      if (canvas.width !== frame.displayWidth || canvas.height !== frame.displayHeight) {
        canvas.width = frame.displayWidth;
        canvas.height = frame.displayHeight;
      }
      
      // 绘制帧
      ctx.drawImage(frame, 0, 0);
      
      // 清理已渲染的帧
      frame.close();
      pendingFramesRef.current.delete(timestamp);
      
      return true;
    } catch (error) {
      console.error('[useWebCodecs] 渲染帧失败:', error);
      return false;
    }
  }, []);
  
  // ========== 设置 Canvas ==========
  const setCanvas = useCallback((canvas: HTMLCanvasElement | null) => {
    canvasRef.current = canvas;
    if (canvas) {
      ctxRef.current = canvas.getContext('2d');
    } else {
      ctxRef.current = null;
    }
  }, []);
  
  // ========== 设置帧回调 ==========
  const setOnFrameCallback = useCallback((callback: ((timestamp: number) => void) | null) => {
    onFrameCallbackRef.current = callback;
  }, []);
  
  // ========== 清理帧缓存 ==========
  const clearFrames = useCallback(() => {
    pendingFramesRef.current.forEach(frame => {
      try { frame.close(); } catch {}
    });
    pendingFramesRef.current.clear();
    
    setDecoderState(prev => ({
      ...prev,
      decodeQueueSize: 0,
    }));
  }, []);
  
  // ========== 获取指定时间的帧 ==========
  const getFrame = useCallback((timestamp: number): VideoFrame | null => {
    return pendingFramesRef.current.get(timestamp) || null;
  }, []);
  
  // ========== 重置解码器 ==========
  const reset = useCallback(() => {
    if (decoderRef.current && decoderRef.current.state === 'configured') {
      try {
        decoderRef.current.reset();
      } catch {}
    }
    
    clearFrames();
    
    setDecoderState(prev => ({
      ...prev,
      configured: false,
      decodeQueueSize: 0,
      lastDecodedTimestamp: 0,
    }));
    
    currentConfigRef.current = null;
  }, [clearFrames]);
  
  return {
    state,
    decoderState,
    configure,
    decode,
    renderFrame,
    setCanvas,
    setOnFrameCallback,
    clearFrames,
    getFrame,
    reset,
  };
}

export type UseWebCodecsReturn = ReturnType<typeof useWebCodecs>;
