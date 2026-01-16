/**
 * 图片/视频/资源 URL 工具
 * 
 * 通过文件服务 API 直接访问本地绝对路径的文件
 * 不需要路径转换，直接使用数据库中存储的绝对路径
 */

const API_BASE = 'http://127.0.0.1:8765';

/**
 * 获取可访问的图片 URL
 * 
 * 优先级：
 * 1. 如果 imagePath 存在，优先使用本地路径通过文件服务 API 访问
 * 2. 如果 imageUrl 存在且是有效的远程 URL，作为备选返回
 * 3. 返回 null
 * 
 * @param imageUrl - 远程图片 URL（可能为 null）
 * @param imagePath - 本地绝对路径（可能为 null）
 * @returns 可访问的图片 URL 或 null
 * 
 * @example
 * ```tsx
 * const url = getImageUrl(scene.image_url, scene.image_path);
 * // 如果 image_path 是 "/Users/xxx/output/xxx.png"
 * // 返回 "http://127.0.0.1:8765/api/files/serve?path=%2FUsers%2Fxxx%2Foutput%2Fxxx.png"
 * // 如果 image_path 是 null，image_url 是 "https://xxx.com/image.png"，返回该 URL
 * ```
 */
export function getImageUrl(
  imageUrl: string | null | undefined,
  imagePath: string | null | undefined
): string | null {
  // 优先使用本地路径通过文件服务 API 访问
  if (imagePath) {
    return getFileServeUrl(imagePath);
  }
  
  // 备选：使用远程 URL
  if (imageUrl) {
    // 如果已经是完整的远程 URL，直接返回
    if (imageUrl.startsWith('http://') || imageUrl.startsWith('https://')) {
      return imageUrl;
    }
    // 如果是静态路径格式（/static/...），拼接 API_BASE
    if (imageUrl.startsWith('/static/')) {
      return `${API_BASE}${imageUrl}`;
    }
    // 如果是文件服务路径格式（/api/files/...），拼接 API_BASE
    if (imageUrl.startsWith('/api/files/')) {
      return `${API_BASE}${imageUrl}`;
    }
  }
  
  return null;
}

/**
 * 通过文件服务 API 获取本地文件的访问 URL
 * 
 * 直接使用绝对路径，不做任何路径转换
 * 
 * @param absolutePath - 本地文件的绝对路径
 * @returns 文件服务 API 的完整 URL
 * 
 * @example
 * ```ts
 * getFileServeUrl("/Users/xxx/output/image.png")
 * // 返回: "http://127.0.0.1:8765/api/files/serve?path=%2FUsers%2Fxxx%2Foutput%2Fimage.png"
 * ```
 */
export function getFileServeUrl(absolutePath: string): string | null {
  if (!absolutePath) return null;
  
  // 如果已经是 URL，直接返回
  if (absolutePath.startsWith('http://') || absolutePath.startsWith('https://')) {
    return absolutePath;
  }
  
  // 通过文件服务 API 访问
  return `${API_BASE}/api/files/serve?path=${encodeURIComponent(absolutePath)}`;
}

/**
 * 获取视频 URL
 * 
 * @param videoUrl - 远程视频 URL（可能为 null）
 * @param videoPath - 本地绝对路径（可能为 null）
 * @returns 可访问的视频 URL 或 null
 */
export function getVideoUrl(
  videoUrl: string | null | undefined,
  videoPath: string | null | undefined
): string | null {
  return getImageUrl(videoUrl, videoPath);
}

/**
 * 获取音频 URL
 * 
 * 将本地音频文件路径转换为可访问的 URL
 * 
 * @param audioUrl - 远程音频 URL（可能为 null）
 * @param audioPath - 本地绝对路径（可能为 null）
 * @returns 可访问的音频 URL 或 null
 * 
 * @example
 * ```ts
 * const url = getAudioUrl(null, "/Users/xxx/.tts_agent/session/dialogue_001.mp3");
 * // 返回: "http://127.0.0.1:8765/api/files/serve?path=%2FUsers%2Fxxx%2F.tts_agent%2Fsession%2Fdialogue_001.mp3"
 * ```
 */
export function getAudioUrl(
  audioUrl: string | null | undefined,
  audioPath: string | null | undefined
): string | null {
  return getImageUrl(audioUrl, audioPath);
}

/**
 * 获取资源 URL（通用方法）
 * 
 * @param remoteUrl - 远程 URL（可能为 null）
 * @param localPath - 本地绝对路径（可能为 null）
 * @returns 可访问的 URL 或 null
 */
export function getAssetUrl(
  remoteUrl: string | null | undefined,
  localPath: string | null | undefined
): string | null {
  return getImageUrl(remoteUrl, localPath);
}

/**
 * 多尺寸缩略图类型
 */
export interface Thumbnails {
  blur?: string | null;    // 8x8 base64 模糊占位图
  small?: string | null;   // 100px 小缩略图
  medium?: string | null;  // 300px 中缩略图
  large?: string | null;   // 600px 大缩略图
}

/**
 * 缩略图尺寸类型
 */
export type ThumbnailSize = 'blur' | 'small' | 'medium' | 'large';

/**
 * 获取指定尺寸的缩略图 URL
 * 
 * 按需求尺寸获取最合适的缩略图，如果请求的尺寸不存在，会自动 fallback 到更大尺寸
 * 
 * @param thumbnails - 多尺寸缩略图对象
 * @param size - 请求的尺寸 ('blur' | 'small' | 'medium' | 'large')
 * @param fallbackUrl - 如果没有缩略图时使用的原图 URL
 * @returns 可访问的图片 URL
 * 
 * @example
 * ```tsx
 * // 获取小缩略图（用于列表项）
 * const url = getThumbnailUrl(item.thumbnails, 'small', item.image_url);
 * 
 * // 获取中等缩略图（用于卡片）
 * const url = getThumbnailUrl(item.thumbnails, 'medium', item.image_url);
 * ```
 */
export function getThumbnailUrl(
  thumbnails: Thumbnails | null | undefined,
  size: ThumbnailSize,
  fallbackUrl?: string | null
): string | null {
  if (!thumbnails) {
    return fallbackUrl ? processUrl(fallbackUrl) : null;
  }
  
  // blur 直接返回（base64 data URL）
  if (size === 'blur' && thumbnails.blur) {
    return thumbnails.blur;
  }
  
  // 按尺寸优先级 fallback
  const sizeOrder: ThumbnailSize[] = ['small', 'medium', 'large'];
  const startIndex = sizeOrder.indexOf(size as Exclude<ThumbnailSize, 'blur'>);
  
  if (startIndex >= 0) {
    for (let i = startIndex; i < sizeOrder.length; i++) {
      const thumbUrl = thumbnails[sizeOrder[i]];
      if (thumbUrl) {
        return processUrl(thumbUrl);
      }
    }
  }
  
  // 没有任何缩略图，返回原图
  return fallbackUrl ? processUrl(fallbackUrl) : null;
}

/**
 * 获取带有 blur 占位图的图片 URL 信息
 * 
 * 返回原图 URL 和 blur 占位图，用于渐进式加载
 * 
 * @param thumbnails - 多尺寸缩略图对象
 * @param size - 目标尺寸
 * @param originalUrl - 原图 URL
 * @returns { url: 目标图片 URL, blur: 模糊占位图 base64 }
 */
export function getProgressiveImageUrls(
  thumbnails: Thumbnails | null | undefined,
  size: ThumbnailSize,
  originalUrl?: string | null
): { url: string | null; blur: string | null } {
  const url = getThumbnailUrl(thumbnails, size, originalUrl);
  const blur = thumbnails?.blur || null;
  return { url, blur };
}

/**
 * 处理 URL，确保可访问
 * 
 * @param url - 原始 URL
 * @returns 处理后的 URL
 */
function processUrl(url: string): string {
  if (!url) return url;
  
  // 如果是 base64 data URL，直接返回
  if (url.startsWith('data:')) {
    return url;
  }
  
  // 如果已经是完整 URL，直接返回
  if (url.startsWith('http://') || url.startsWith('https://')) {
    return url;
  }
  
  // 如果是静态路径，拼接 API_BASE
  if (url.startsWith('/static/') || url.startsWith('/api/files/')) {
    return `${API_BASE}${url}`;
  }
  
  // 如果是绝对路径，通过文件服务 API
  if (url.startsWith('/')) {
    return `${API_BASE}/api/files/serve?path=${encodeURIComponent(url)}`;
  }
  
  return url;
}

/**
 * 根据显示区域尺寸选择最合适的缩略图尺寸
 * 
 * @param displayWidth - 显示区域宽度
 * @returns 推荐的缩略图尺寸
 * 
 * @example
 * ```tsx
 * // 88x72 的分镜卡片
 * const size = getSuggestedThumbnailSize(88); // returns 'small'
 * 
 * // 300px 的道具卡片
 * const size = getSuggestedThumbnailSize(300); // returns 'medium'
 * ```
 */
export function getSuggestedThumbnailSize(displayWidth: number): ThumbnailSize {
  if (displayWidth <= 120) return 'small';    // 100px 缩略图够用
  if (displayWidth <= 350) return 'medium';   // 300px 缩略图够用
  return 'large';                              // 600px 缩略图
}
