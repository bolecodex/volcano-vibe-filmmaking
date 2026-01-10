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
