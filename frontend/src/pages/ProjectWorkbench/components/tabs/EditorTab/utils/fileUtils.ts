/**
 * 本地文件处理工具
 * 
 * 支持：
 * - 从拖拽事件获取文件
 * - 调用后端 API 生成缩略图（推荐）
 * - 前端 Canvas 后备方案
 * - 获取视频时长和音频信息
 * 
 * 优化说明（参考剪映等专业软件）：
 * - 本地拖入的视频会调用后端 ffmpeg 生成持久化缩略图
 * - 不再依赖前端 Canvas 截取（不稳定）
 * - 缩略图保存到本地缓存目录，可复用
 */

// 支持的文件类型
export const SUPPORTED_IMAGE_TYPES = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp'];
export const SUPPORTED_VIDEO_TYPES = ['video/mp4', 'video/webm', 'video/quicktime', 'video/x-msvideo'];

export interface ProcessedFile {
  file: File;
  type: 'image' | 'video';
  objectUrl: string;
  thumbnailUrl: string;
  localPath?: string;     // Electron 环境下的本地文件路径
  duration?: number;      // 秒
  hasAudio?: boolean;
  width?: number;
  height?: number;
}

/**
 * 检查文件是否为支持的媒体类型
 */
export function isSupportedMediaFile(file: File): boolean {
  return SUPPORTED_IMAGE_TYPES.includes(file.type) || SUPPORTED_VIDEO_TYPES.includes(file.type);
}

/**
 * 获取文件的媒体类型
 */
export function getMediaType(file: File): 'image' | 'video' | null {
  if (SUPPORTED_IMAGE_TYPES.includes(file.type)) return 'image';
  if (SUPPORTED_VIDEO_TYPES.includes(file.type)) return 'video';
  return null;
}

/**
 * 从拖拽事件中获取文件列表
 */
export function getFilesFromDragEvent(e: DragEvent | React.DragEvent): File[] {
  const files: File[] = [];
  
  if (e.dataTransfer?.files) {
    for (let i = 0; i < e.dataTransfer.files.length; i++) {
      const file = e.dataTransfer.files[i];
      if (isSupportedMediaFile(file)) {
        files.push(file);
      }
    }
  }
  
  return files;
}

/**
 * 生成图片缩略图
 */
async function generateImageThumbnail(file: File, maxSize: number = 200): Promise<string> {
  return new Promise((resolve) => {
    const img = new Image();
    const objectUrl = URL.createObjectURL(file);
    
    img.onload = () => {
      const canvas = document.createElement('canvas');
      const ctx = canvas.getContext('2d');
      
      // 计算缩略图尺寸
      let width = img.width;
      let height = img.height;
      
      if (width > height) {
        if (width > maxSize) {
          height = (height * maxSize) / width;
          width = maxSize;
        }
      } else {
        if (height > maxSize) {
          width = (width * maxSize) / height;
          height = maxSize;
        }
      }
      
      canvas.width = width;
      canvas.height = height;
      ctx?.drawImage(img, 0, 0, width, height);
      
      URL.revokeObjectURL(objectUrl);
      resolve(canvas.toDataURL('image/jpeg', 0.7));
    };
    
    img.onerror = () => {
      URL.revokeObjectURL(objectUrl);
      resolve(objectUrl); // fallback to original
    };
    
    img.src = objectUrl;
  });
}

/**
 * 生成视频缩略图并获取时长
 */
async function processVideo(file: File): Promise<{
  thumbnailUrl: string;
  duration: number;
  hasAudio: boolean;
  width: number;
  height: number;
}> {
  return new Promise((resolve, reject) => {
    const video = document.createElement('video');
    const objectUrl = URL.createObjectURL(file);
    
    video.preload = 'metadata';
    video.muted = true;
    
    const timeout = setTimeout(() => {
      URL.revokeObjectURL(objectUrl);
      video.remove();
      reject(new Error('Video processing timeout'));
    }, 10000);
    
    video.onloadedmetadata = () => {
      // 跳到第一帧（用于截取缩略图）
      video.currentTime = Math.min(1, (video.duration || 5) / 2);
    };
    
    video.onseeked = () => {
      clearTimeout(timeout);
      
      const canvas = document.createElement('canvas');
      const ctx = canvas.getContext('2d');
      
      canvas.width = 200;
      canvas.height = Math.round(200 * (video.videoHeight / video.videoWidth));
      ctx?.drawImage(video, 0, 0, canvas.width, canvas.height);
      
      const thumbnailUrl = canvas.toDataURL('image/jpeg', 0.7);
      
      // 检测音频：尝试多种方法
      const audioTracks = (video as any).audioTracks;
      const mozHasAudio = (video as any).mozHasAudio;
      
      let hasAudio = true; // 默认假设有音频
      if (audioTracks !== undefined && audioTracks !== null) {
        hasAudio = audioTracks.length > 0;
      } else if (mozHasAudio !== undefined) {
        hasAudio = mozHasAudio;
      }
      
      URL.revokeObjectURL(objectUrl);
      video.remove();
      
      resolve({
        thumbnailUrl,
        duration: video.duration || 5,
        hasAudio,
        width: video.videoWidth,
        height: video.videoHeight,
      });
    };
    
    video.onerror = () => {
      clearTimeout(timeout);
      URL.revokeObjectURL(objectUrl);
      video.remove();
      reject(new Error('Video loading failed'));
    };
    
    video.src = objectUrl;
  });
}

/**
 * 调用后端 API 生成缩略图（推荐方式）
 * 
 * 使用 ffmpeg 生成持久化缩略图，比前端 Canvas 更可靠
 */
async function preprocessWithBackend(
  localPath: string,
  mediaType: 'image' | 'video'
): Promise<{
  thumbnailUrl?: string;
  thumbnailBlur?: string;
  durationMs?: number;
  width?: number;
  height?: number;
  hasAudio?: boolean;
} | null> {
  try {
    const response = await fetch('/api/media-preprocess/preprocess', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        source_path: localPath,
        media_type: mediaType,
        generate_frames: false,
        generate_proxy: false,
      }),
    });
    
    if (response.ok) {
      const data = await response.json();
      if (data.success && data.thumbnail_url) {
        return {
          thumbnailUrl: data.thumbnail_url,
          thumbnailBlur: data.thumbnail_blur,
          durationMs: data.duration_ms,
          width: data.width,
          height: data.height,
          hasAudio: data.has_audio,
        };
      }
    }
    
    console.warn('[fileUtils] 后端预处理失败，使用前端方案');
    return null;
  } catch (error) {
    console.warn('[fileUtils] 后端预处理请求失败:', error);
    return null;
  }
}

/**
 * 处理本地文件，返回可用于编辑器的数据
 * 
 * 优化流程：
 * 1. 尝试获取 Electron 环境下的本地文件路径
 * 2. 如有本地路径，调用后端 API 生成缩略图（更可靠）
 * 3. 如无本地路径或后端失败，使用前端 Canvas 方案（后备）
 */
export async function processLocalFile(file: File): Promise<ProcessedFile | null> {
  const type = getMediaType(file);
  if (!type) return null;
  
  const objectUrl = URL.createObjectURL(file);
  
  // Electron 环境下，File 对象有 path 属性
  const localPath = (file as any).path as string | undefined;
  
  try {
    // 优先使用后端预处理（如有本地路径）
    if (localPath && type === 'video') {
      const backendResult = await preprocessWithBackend(localPath, type);
      
      if (backendResult?.thumbnailUrl) {
        // 后端成功生成缩略图
        return {
          file,
          type: 'video',
          objectUrl,
          localPath,
          thumbnailUrl: backendResult.thumbnailUrl,
          duration: backendResult.durationMs ? backendResult.durationMs / 1000 : undefined,
          hasAudio: backendResult.hasAudio,
          width: backendResult.width,
          height: backendResult.height,
        };
      }
    }
    
    // 后备方案：使用前端处理
    if (type === 'image') {
      const thumbnailUrl = await generateImageThumbnail(file);
      return {
        file,
        type: 'image',
        objectUrl,
        localPath,
        thumbnailUrl,
      };
    } else {
      const videoInfo = await processVideo(file);
      return {
        file,
        type: 'video',
        objectUrl,
        localPath,
        thumbnailUrl: videoInfo.thumbnailUrl,
        duration: videoInfo.duration,
        hasAudio: videoInfo.hasAudio,
        width: videoInfo.width,
        height: videoInfo.height,
      };
    }
  } catch (error) {
    console.error('Error processing file:', error);
    // 返回基础信息
    return {
      file,
      type,
      objectUrl,
      localPath,
      thumbnailUrl: type === 'image' ? objectUrl : '',
      duration: type === 'video' ? 5 : undefined,
    };
  }
}

/**
 * 批量处理本地文件
 */
export async function processLocalFiles(files: File[]): Promise<ProcessedFile[]> {
  const results: ProcessedFile[] = [];
  
  for (const file of files) {
    const processed = await processLocalFile(file);
    if (processed) {
      results.push(processed);
    }
  }
  
  return results;
}

/**
 * 清理 Object URL（在组件卸载或不再需要时调用）
 */
export function revokeObjectUrl(url: string): void {
  if (url.startsWith('blob:')) {
    URL.revokeObjectURL(url);
  }
}
