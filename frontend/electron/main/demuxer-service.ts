/**
 * 解复用器服务
 * 
 * 使用 FFmpeg 提取视频的编码数据块，供 WebCodecs 解码。
 * 
 * 核心功能：
 * 1. 提取视频元数据（编解码器、分辨率、帧率等）
 * 2. 提取指定时间范围的编码数据块
 * 3. 精确 seek 到指定帧
 * 
 * 工作流程：
 * FFmpeg demux → 编码数据块 → IPC → WebCodecs decode → VideoFrame → Canvas
 */

import { spawn, ChildProcess } from 'child_process';
import { join } from 'path';
import { existsSync } from 'fs';
import { app } from 'electron';
import { is } from '@electron-toolkit/utils';

// ============================================================================
//                              类型定义
// ============================================================================

export interface VideoMetadata {
  codec: string;              // e.g., 'h264', 'hevc', 'vp9'
  profile: string;            // e.g., 'High', 'Main'
  level: string;              // e.g., '4.0', '5.1'
  width: number;
  height: number;
  frameRate: number;
  duration: number;           // 秒
  bitrate: number;            // bps
  colorSpace?: string;        // e.g., 'bt709', 'bt2020'
  hasAudio: boolean;
  audioCodec?: string;
  sampleRate?: number;
  channels?: number;
}

export interface EncodedChunk {
  type: 'key' | 'delta';      // 关键帧 or 增量帧
  timestamp: number;          // 微秒
  duration: number;           // 微秒
  data: Uint8Array;           // 编码数据
}

export interface SeekResult {
  keyframeTimestamp: number;  // 最近关键帧的时间戳（微秒）
  chunks: EncodedChunk[];     // 从关键帧到目标位置的所有帧
}

// WebCodecs 编解码器配置
export interface CodecConfig {
  codec: string;              // WebCodecs codec string, e.g., 'avc1.640028'
  codedWidth: number;
  codedHeight: number;
  description?: Uint8Array;   // codec-specific description (extradata)
}

// ============================================================================
//                              工具函数
// ============================================================================

/**
 * 获取 FFmpeg 可执行文件路径
 */
function getFFmpegPath(): string {
  // 开发环境：使用系统 ffmpeg
  if (is.dev) {
    return 'ffmpeg';
  }
  
  // 生产环境：检查打包的 ffmpeg
  const platform = process.platform;
  const arch = process.arch;
  
  const ffmpegDir = join(app.getAppPath(), '..', 'resources', 'ffmpeg');
  
  if (platform === 'darwin') {
    const ffmpegPath = join(ffmpegDir, 'ffmpeg');
    if (existsSync(ffmpegPath)) {
      return ffmpegPath;
    }
  } else if (platform === 'win32') {
    const ffmpegPath = join(ffmpegDir, 'ffmpeg.exe');
    if (existsSync(ffmpegPath)) {
      return ffmpegPath;
    }
  }
  
  // 回退到系统 ffmpeg
  return 'ffmpeg';
}

/**
 * 获取 FFprobe 可执行文件路径
 */
function getFFprobePath(): string {
  if (is.dev) {
    return 'ffprobe';
  }
  
  const platform = process.platform;
  const ffmpegDir = join(app.getAppPath(), '..', 'resources', 'ffmpeg');
  
  if (platform === 'darwin') {
    const ffprobePath = join(ffmpegDir, 'ffprobe');
    if (existsSync(ffprobePath)) {
      return ffprobePath;
    }
  } else if (platform === 'win32') {
    const ffprobePath = join(ffmpegDir, 'ffprobe.exe');
    if (existsSync(ffprobePath)) {
      return ffprobePath;
    }
  }
  
  return 'ffprobe';
}

/**
 * H.264 Profile IDC 映射到 WebCodecs codec string
 */
function h264ProfileToCodec(profile: string, level: string, sps?: Uint8Array): string {
  // 默认 High Profile Level 4.0
  let profileIdc = 0x64; // High
  let constraintSet = 0x00;
  let levelIdc = 0x28; // Level 4.0
  
  // 解析 profile
  const profileLower = profile.toLowerCase();
  if (profileLower.includes('baseline')) {
    profileIdc = 0x42;
    constraintSet = 0x40;
  } else if (profileLower.includes('main')) {
    profileIdc = 0x4d;
    constraintSet = 0x40;
  } else if (profileLower.includes('high')) {
    profileIdc = 0x64;
  }
  
  // 解析 level
  const levelNum = parseFloat(level) || 4.0;
  levelIdc = Math.round(levelNum * 10);
  
  return `avc1.${profileIdc.toString(16).padStart(2, '0')}${constraintSet.toString(16).padStart(2, '0')}${levelIdc.toString(16).padStart(2, '0')}`;
}

/**
 * HEVC Profile 映射到 WebCodecs codec string
 */
function hevcProfileToCodec(profile: string, level: string): string {
  // 默认 Main Profile Level 4.0
  let profileSpace = 0;
  let profileIdc = 1; // Main
  let tierFlag = 0;
  let levelIdc = 120; // Level 4.0
  
  const profileLower = profile.toLowerCase();
  if (profileLower.includes('main 10')) {
    profileIdc = 2;
  } else if (profileLower.includes('main')) {
    profileIdc = 1;
  }
  
  const levelNum = parseFloat(level) || 4.0;
  levelIdc = Math.round(levelNum * 30);
  
  return `hev1.${profileSpace}.${profileIdc}.L${levelIdc}.B0`;
}

// ============================================================================
//                              解复用器服务
// ============================================================================

export class DemuxerService {
  private ffmpegPath: string;
  private ffprobePath: string;
  private metadataCache: Map<string, VideoMetadata> = new Map();
  
  constructor() {
    this.ffmpegPath = getFFmpegPath();
    this.ffprobePath = getFFprobePath();
    
    console.log('[DemuxerService] FFmpeg path:', this.ffmpegPath);
    console.log('[DemuxerService] FFprobe path:', this.ffprobePath);
  }
  
  /**
   * 获取视频元数据
   */
  async getMetadata(filePath: string): Promise<VideoMetadata> {
    // 检查缓存
    if (this.metadataCache.has(filePath)) {
      return this.metadataCache.get(filePath)!;
    }
    
    return new Promise((resolve, reject) => {
      const args = [
        '-v', 'quiet',
        '-print_format', 'json',
        '-show_format',
        '-show_streams',
        filePath
      ];
      
      const proc = spawn(this.ffprobePath, args);
      let stdout = '';
      let stderr = '';
      
      proc.stdout.on('data', (data) => {
        stdout += data.toString();
      });
      
      proc.stderr.on('data', (data) => {
        stderr += data.toString();
      });
      
      proc.on('close', (code) => {
        if (code !== 0) {
          reject(new Error(`FFprobe failed: ${stderr}`));
          return;
        }
        
        try {
          const data = JSON.parse(stdout);
          const format = data.format || {};
          const streams = data.streams || [];
          
          // 找视频流
          const videoStream = streams.find((s: any) => s.codec_type === 'video');
          const audioStream = streams.find((s: any) => s.codec_type === 'audio');
          
          if (!videoStream) {
            reject(new Error('No video stream found'));
            return;
          }
          
          // 解析帧率
          let frameRate = 30;
          if (videoStream.r_frame_rate) {
            const [num, den] = videoStream.r_frame_rate.split('/');
            frameRate = parseInt(num) / parseInt(den) || 30;
          }
          
          const metadata: VideoMetadata = {
            codec: videoStream.codec_name || 'h264',
            profile: videoStream.profile || 'High',
            level: String(videoStream.level || 40),
            width: videoStream.width || 1920,
            height: videoStream.height || 1080,
            frameRate,
            duration: parseFloat(format.duration) || 0,
            bitrate: parseInt(format.bit_rate) || 0,
            colorSpace: videoStream.color_space,
            hasAudio: !!audioStream,
            audioCodec: audioStream?.codec_name,
            sampleRate: audioStream?.sample_rate,
            channels: audioStream?.channels,
          };
          
          // 缓存结果
          this.metadataCache.set(filePath, metadata);
          
          resolve(metadata);
        } catch (error) {
          reject(new Error(`Failed to parse FFprobe output: ${error}`));
        }
      });
      
      proc.on('error', (error) => {
        reject(new Error(`FFprobe error: ${error.message}`));
      });
    });
  }
  
  /**
   * 获取 WebCodecs 编解码器配置
   */
  async getCodecConfig(filePath: string): Promise<CodecConfig> {
    const metadata = await this.getMetadata(filePath);
    
    let codecString: string;
    
    switch (metadata.codec.toLowerCase()) {
      case 'h264':
      case 'avc':
      case 'avc1':
        codecString = h264ProfileToCodec(metadata.profile, metadata.level);
        break;
        
      case 'hevc':
      case 'h265':
      case 'hev1':
      case 'hvc1':
        codecString = hevcProfileToCodec(metadata.profile, metadata.level);
        break;
        
      case 'vp9':
        codecString = 'vp09.00.10.08'; // Profile 0, Level 1.0
        break;
        
      case 'av1':
        codecString = 'av01.0.01M.08'; // Main Profile, Level 2.0
        break;
        
      default:
        // 默认 H.264
        codecString = 'avc1.640028';
    }
    
    return {
      codec: codecString,
      codedWidth: metadata.width,
      codedHeight: metadata.height,
    };
  }
  
  /**
   * 提取编码数据块
   * 
   * 使用 FFmpeg 提取指定时间范围内的视频帧数据
   */
  async extractChunks(
    filePath: string,
    startTime: number,   // 秒
    endTime: number,     // 秒
    options?: {
      maxChunks?: number;
    }
  ): Promise<EncodedChunk[]> {
    const maxChunks = options?.maxChunks || 300;
    
    return new Promise((resolve, reject) => {
      // 使用 FFmpeg 提取帧
      // 输出为 H.264 Annex B 格式（NAL 单元）
      const args = [
        '-ss', startTime.toString(),
        '-i', filePath,
        '-t', (endTime - startTime).toString(),
        '-c:v', 'copy',
        '-bsf:v', 'h264_mp4toannexb',
        '-f', 'h264',
        '-'
      ];
      
      const proc = spawn(this.ffmpegPath, args);
      const chunks: Buffer[] = [];
      
      proc.stdout.on('data', (data: Buffer) => {
        chunks.push(data);
      });
      
      proc.stderr.on('data', () => {
        // 忽略 FFmpeg 日志
      });
      
      proc.on('close', (code) => {
        if (code !== 0) {
          // FFmpeg 可能因为时间范围问题失败，返回空数组
          console.warn('[DemuxerService] FFmpeg returned non-zero code:', code);
          resolve([]);
          return;
        }
        
        // 合并所有数据
        const fullData = Buffer.concat(chunks);
        
        // 解析 NAL 单元
        const result = this.parseNALUnits(fullData, startTime);
        
        // 限制数量
        resolve(result.slice(0, maxChunks));
      });
      
      proc.on('error', (error) => {
        reject(new Error(`FFmpeg error: ${error.message}`));
      });
    });
  }
  
  /**
   * 精确 seek 到指定时间
   * 
   * 返回从最近关键帧开始的所有帧，直到目标时间
   */
  async seekToTime(
    filePath: string,
    targetTime: number  // 秒
  ): Promise<SeekResult> {
    // 先找到最近的关键帧
    const keyframeTime = await this.findNearestKeyframe(filePath, targetTime);
    
    // 提取从关键帧到目标时间的所有帧
    const chunks = await this.extractChunks(filePath, keyframeTime, targetTime + 1);
    
    return {
      keyframeTimestamp: keyframeTime * 1_000_000, // 转微秒
      chunks,
    };
  }
  
  /**
   * 找到最近的关键帧时间
   */
  private async findNearestKeyframe(filePath: string, targetTime: number): Promise<number> {
    return new Promise((resolve, reject) => {
      // 使用 FFprobe 查找关键帧
      const args = [
        '-v', 'quiet',
        '-select_streams', 'v:0',
        '-show_entries', 'packet=pts_time,flags',
        '-of', 'csv=p=0',
        '-read_intervals', `${Math.max(0, targetTime - 10)}%+10`,
        filePath
      ];
      
      const proc = spawn(this.ffprobePath, args);
      let stdout = '';
      
      proc.stdout.on('data', (data) => {
        stdout += data.toString();
      });
      
      proc.on('close', (code) => {
        if (code !== 0) {
          // 降级：返回目标时间前 2 秒
          resolve(Math.max(0, targetTime - 2));
          return;
        }
        
        try {
          const lines = stdout.trim().split('\n');
          let nearestKeyframe = 0;
          
          for (const line of lines) {
            const [ptsStr, flags] = line.split(',');
            const pts = parseFloat(ptsStr);
            
            if (isNaN(pts)) continue;
            
            // K 标志表示关键帧
            if (flags?.includes('K') && pts <= targetTime) {
              nearestKeyframe = pts;
            }
          }
          
          resolve(nearestKeyframe);
        } catch (error) {
          resolve(Math.max(0, targetTime - 2));
        }
      });
      
      proc.on('error', () => {
        resolve(Math.max(0, targetTime - 2));
      });
    });
  }
  
  /**
   * 解析 H.264 NAL 单元
   */
  private parseNALUnits(data: Buffer, startTimeSec: number): EncodedChunk[] {
    const chunks: EncodedChunk[] = [];
    let offset = 0;
    let frameIndex = 0;
    const frameDuration = 33333; // 30fps，微秒
    
    while (offset < data.length - 4) {
      // 查找起始码 (0x00 0x00 0x00 0x01 或 0x00 0x00 0x01)
      let startCodeLength = 0;
      
      if (data[offset] === 0 && data[offset + 1] === 0) {
        if (data[offset + 2] === 0 && data[offset + 3] === 1) {
          startCodeLength = 4;
        } else if (data[offset + 2] === 1) {
          startCodeLength = 3;
        }
      }
      
      if (startCodeLength === 0) {
        offset++;
        continue;
      }
      
      // 找到下一个起始码
      let nextOffset = offset + startCodeLength;
      while (nextOffset < data.length - 3) {
        if (data[nextOffset] === 0 && data[nextOffset + 1] === 0) {
          if ((data[nextOffset + 2] === 0 && data[nextOffset + 3] === 1) ||
              data[nextOffset + 2] === 1) {
            break;
          }
        }
        nextOffset++;
      }
      
      if (nextOffset >= data.length - 3) {
        nextOffset = data.length;
      }
      
      // 提取 NAL 单元
      const nalData = data.slice(offset + startCodeLength, nextOffset);
      
      if (nalData.length > 0) {
        const nalType = nalData[0] & 0x1f;
        
        // 只处理 VCL NAL 单元（slice）
        // 1 = non-IDR slice, 5 = IDR slice
        if (nalType === 1 || nalType === 5) {
          const isKeyframe = nalType === 5;
          
          chunks.push({
            type: isKeyframe ? 'key' : 'delta',
            timestamp: Math.floor(startTimeSec * 1_000_000) + frameIndex * frameDuration,
            duration: frameDuration,
            data: new Uint8Array(nalData),
          });
          
          frameIndex++;
        }
      }
      
      offset = nextOffset;
    }
    
    return chunks;
  }
  
  /**
   * 清理缓存
   */
  clearCache(): void {
    this.metadataCache.clear();
  }
}

// ============================================================================
//                              全局实例
// ============================================================================

let demuxerService: DemuxerService | null = null;

export function getDemuxerService(): DemuxerService {
  if (!demuxerService) {
    demuxerService = new DemuxerService();
  }
  return demuxerService;
}
