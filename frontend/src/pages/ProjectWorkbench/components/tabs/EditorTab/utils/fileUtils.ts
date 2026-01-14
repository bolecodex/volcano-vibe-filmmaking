/**
 * 本地文件处理工具
 * 
 * 支持：
 * - 从拖拽事件获取文件
 * - 创建 Object URL
 * - 获取视频时长和音频信息
 * - 生成缩略图
 */

// 支持的文件类型
export const SUPPORTED_IMAGE_TYPES = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp'];
export const SUPPORTED_VIDEO_TYPES = ['video/mp4', 'video/webm', 'video/quicktime', 'video/x-msvideo'];

export interface ProcessedFile {
  file: File;
  type: 'image' | 'video';
  objectUrl: string;
  thumbnailUrl: string;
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
 * 处理本地文件，返回可用于编辑器的数据
 */
export async function processLocalFile(file: File): Promise<ProcessedFile | null> {
  const type = getMediaType(file);
  if (!type) return null;
  
  const objectUrl = URL.createObjectURL(file);
  
  try {
    if (type === 'image') {
      const thumbnailUrl = await generateImageThumbnail(file);
      return {
        file,
        type: 'image',
        objectUrl,
        thumbnailUrl,
      };
    } else {
      const videoInfo = await processVideo(file);
      return {
        file,
        type: 'video',
        objectUrl,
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
