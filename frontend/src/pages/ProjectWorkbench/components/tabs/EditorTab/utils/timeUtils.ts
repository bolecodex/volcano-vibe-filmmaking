/**
 * 时间工具函数
 * 
 * 时间单位：微秒（1秒 = 1,000,000 微秒）
 * 与剪映格式兼容
 */

// 时间常量
export const MICROSECONDS_PER_SECOND = 1_000_000;
export const MICROSECONDS_PER_MILLISECOND = 1_000;

// 默认图片时长：5秒
export const DEFAULT_IMAGE_DURATION = 5 * MICROSECONDS_PER_SECOND;

// 默认视频时长（无法获取真实时长时使用）：5秒
export const DEFAULT_VIDEO_DURATION = 5 * MICROSECONDS_PER_SECOND;

// 缓冲区时长：10秒（轨道末尾预留空间）
export const BUFFER_DURATION = 10 * MICROSECONDS_PER_SECOND;

// 最小轨道时长：30秒
export const MIN_TIMELINE_DURATION = 30 * MICROSECONDS_PER_SECOND;

/**
 * 秒转微秒
 */
export function secondsToMicroseconds(seconds: number): number {
  return Math.round(seconds * MICROSECONDS_PER_SECOND);
}

/**
 * 微秒转秒
 */
export function microsecondsToSeconds(microseconds: number): number {
  return microseconds / MICROSECONDS_PER_SECOND;
}

/**
 * 毫秒转微秒
 */
export function millisecondsToMicroseconds(milliseconds: number): number {
  return milliseconds * MICROSECONDS_PER_MILLISECOND;
}

/**
 * 微秒转毫秒
 */
export function microsecondsToMilliseconds(microseconds: number): number {
  return microseconds / MICROSECONDS_PER_MILLISECOND;
}

/**
 * 格式化时间显示（微秒 -> MM:SS.ms）
 */
export function formatTime(microseconds: number): string {
  const totalSeconds = Math.floor(microseconds / MICROSECONDS_PER_SECOND);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  const ms = Math.floor((microseconds % MICROSECONDS_PER_SECOND) / 10000); // 取两位小数
  
  return `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}.${ms.toString().padStart(2, '0')}`;
}

/**
 * 格式化时间显示（微秒 -> MM:SS）简洁版
 */
export function formatTimeSimple(microseconds: number): string {
  const totalSeconds = Math.floor(microseconds / MICROSECONDS_PER_SECOND);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  
  return `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
}

/**
 * 格式化时长显示（秒数，如 "4.2s"）
 */
export function formatDuration(microseconds: number): string {
  const seconds = microseconds / MICROSECONDS_PER_SECOND;
  if (seconds < 10) {
    return `${seconds.toFixed(1)}s`;
  }
  return `${Math.round(seconds)}s`;
}

/**
 * 像素转时间（微秒）
 * @param pixels 像素位置
 * @param pixelsPerSecond 每秒像素数
 * @param scrollX 水平滚动偏移
 */
export function pixelsToTime(
  pixels: number,
  pixelsPerSecond: number,
  scrollX: number = 0
): number {
  return Math.round(((pixels + scrollX) / pixelsPerSecond) * MICROSECONDS_PER_SECOND);
}

/**
 * 时间转像素
 * @param microseconds 时间（微秒）
 * @param pixelsPerSecond 每秒像素数
 * @param scrollX 水平滚动偏移
 */
export function timeToPixels(
  microseconds: number,
  pixelsPerSecond: number,
  scrollX: number = 0
): number {
  return (microseconds / MICROSECONDS_PER_SECOND) * pixelsPerSecond - scrollX;
}

/**
 * 计算时间刻度间隔
 * 根据缩放级别返回合适的刻度间隔（微秒）
 */
export function calculateTickInterval(pixelsPerSecond: number): number {
  // 目标：每个刻度间隔 60-120 像素
  const targetPixelGap = 80;
  const secondsPerTick = targetPixelGap / pixelsPerSecond;
  
  // 标准刻度间隔（秒）
  const standardIntervals = [0.1, 0.25, 0.5, 1, 2, 5, 10, 15, 30, 60];
  
  // 找到最接近的标准间隔
  let bestInterval = 1;
  let minDiff = Infinity;
  
  for (const interval of standardIntervals) {
    const diff = Math.abs(interval - secondsPerTick);
    if (diff < minDiff) {
      minDiff = diff;
      bestInterval = interval;
    }
  }
  
  return secondsToMicroseconds(bestInterval);
}

/**
 * 生成时间刻度数组
 * @param totalDuration 总时长（微秒）
 * @param tickInterval 刻度间隔（微秒）
 */
export function generateTicks(totalDuration: number, tickInterval: number): number[] {
  const ticks: number[] = [];
  let time = 0;
  
  while (time <= totalDuration) {
    ticks.push(time);
    time += tickInterval;
  }
  
  return ticks;
}

/**
 * 磁吸计算 - 找到最近的吸附点
 * @param time 当前时间（微秒）
 * @param snapPoints 吸附点数组（微秒）
 * @param threshold 吸附阈值（微秒）
 */
export function findSnapPoint(
  time: number,
  snapPoints: number[],
  threshold: number
): number | null {
  let closestPoint: number | null = null;
  let minDistance = Infinity;
  
  for (const point of snapPoints) {
    const distance = Math.abs(time - point);
    if (distance < threshold && distance < minDistance) {
      minDistance = distance;
      closestPoint = point;
    }
  }
  
  return closestPoint;
}

/**
 * 计算磁吸阈值（像素转时间）
 */
export function calculateSnapThreshold(pixelsPerSecond: number): number {
  const SNAP_THRESHOLD_PX = 15; // 15像素
  return (SNAP_THRESHOLD_PX / pixelsPerSecond) * MICROSECONDS_PER_SECOND;
}
