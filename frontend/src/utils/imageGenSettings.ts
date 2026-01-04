/**
 * 图像生成设置本地存储工具
 * 
 * 用于保存和恢复用户的图像生成选项（模型、分辨率、宽高比等）
 */

const STORAGE_KEY = 'image_gen_settings';

export interface ImageGenSettings {
  model: string;              // 绘图模型，如 'seedream-4.5'
  size: '2K' | '4K';          // 图像分辨率
  aspectRatio?: '16:9' | '9:16' | '1:1' | '4:3' | '3:4';  // 宽高比（可选）
}

const DEFAULT_SETTINGS: ImageGenSettings = {
  model: 'seedream-4.5',
  size: '2K',
  aspectRatio: '16:9',
};

/**
 * 从本地存储读取图像生成设置
 */
export function loadImageGenSettings(): ImageGenSettings {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) {
      const parsed = JSON.parse(stored) as Partial<ImageGenSettings>;
      return {
        ...DEFAULT_SETTINGS,
        ...parsed,
      };
    }
  } catch (error) {
    console.warn('Failed to load image gen settings from localStorage:', error);
  }
  return { ...DEFAULT_SETTINGS };
}

/**
 * 保存图像生成设置到本地存储
 */
export function saveImageGenSettings(settings: Partial<ImageGenSettings>): void {
  try {
    const current = loadImageGenSettings();
    const updated = {
      ...current,
      ...settings,
    };
    localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
  } catch (error) {
    console.warn('Failed to save image gen settings to localStorage:', error);
  }
}

/**
 * 清除本地存储的图像生成设置
 */
export function clearImageGenSettings(): void {
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch (error) {
    console.warn('Failed to clear image gen settings from localStorage:', error);
  }
}

