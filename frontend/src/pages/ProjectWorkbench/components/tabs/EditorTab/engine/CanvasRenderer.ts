/**
 * CanvasRenderer - Canvas 渲染器
 * 
 * 设计原则：
 * 1. 统一处理视频帧和图片的渲染
 * 2. 支持多种缩放模式（contain, cover, fill）
 * 3. 提供加载和错误状态渲染
 */

// ========== 类型定义 ==========

export type ScaleMode = 'contain' | 'cover' | 'fill';

export interface CanvasRendererConfig {
  scaleMode?: ScaleMode;
  backgroundColor?: string;
  letterboxColor?: string;
}

export interface RenderRect {
  x: number;
  y: number;
  width: number;
  height: number;
}

// ========== CanvasRenderer ==========

export class CanvasRenderer {
  // ========== 渲染目标 ==========
  private canvas: HTMLCanvasElement | null = null;
  private ctx: CanvasRenderingContext2D | null = null;
  
  // ========== 配置 ==========
  private scaleMode: ScaleMode;
  private backgroundColor: string;
  private letterboxColor: string;
  
  // ========== 尺寸 ==========
  private _width: number = 0;
  private _height: number = 0;
  
  constructor(config?: CanvasRendererConfig) {
    this.scaleMode = config?.scaleMode ?? 'contain';
    this.backgroundColor = config?.backgroundColor ?? '#000000';
    this.letterboxColor = config?.letterboxColor ?? '#000000';
  }
  
  // ========== 公共属性 ==========
  
  get width(): number {
    return this._width;
  }
  
  get height(): number {
    return this._height;
  }
  
  // ========== 设置 ==========
  
  /**
   * 设置 Canvas
   */
  setCanvas(canvas: HTMLCanvasElement): void {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d', {
      alpha: false,
      desynchronized: true,  // 提升性能
    });
    
    // 使用逻辑尺寸（从 CSS 样式获取，如果有的话）
    const dpr = window.devicePixelRatio || 1;
    const styleWidth = parseInt(canvas.style.width) || (canvas.width / dpr);
    const styleHeight = parseInt(canvas.style.height) || (canvas.height / dpr);
    
    this._width = styleWidth;
    this._height = styleHeight;
    
    // 应用 DPR 缩放
    if (this.ctx) {
      this.ctx.resetTransform();
      this.ctx.scale(dpr, dpr);
    }
    
    console.log('[CanvasRenderer] 设置 Canvas:', this._width, 'x', this._height, 'DPR:', dpr);
  }
  
  /**
   * 调整 Canvas 尺寸
   */
  resize(width: number, height: number): void {
    if (!this.canvas) return;
    
    // 使用设备像素比获得更清晰的渲染
    const dpr = window.devicePixelRatio || 1;
    
    // 物理尺寸（高分辨率）
    this.canvas.width = width * dpr;
    this.canvas.height = height * dpr;
    
    // CSS 尺寸（逻辑尺寸）
    this.canvas.style.width = `${width}px`;
    this.canvas.style.height = `${height}px`;
    
    // 存储逻辑尺寸（用于绘制计算）
    // 因为 context 会被 scale(dpr) 缩放，所以绘制时使用逻辑尺寸
    this._width = width;
    this._height = height;
    
    // 重置变换后再缩放 context（修复 DPR 叠加问题）
    if (this.ctx) {
      this.ctx.resetTransform();
      this.ctx.scale(dpr, dpr);
    }
  }
  
  /**
   * 设置缩放模式
   */
  setScaleMode(mode: ScaleMode): void {
    this.scaleMode = mode;
  }
  
  /**
   * 设置背景色
   */
  setBackgroundColor(color: string): void {
    this.backgroundColor = color;
  }
  
  // ========== 渲染方法 ==========
  
  /**
   * 渲染视频帧
   * 
   * 设计原则：
   * - 永不显示 loading 动画（专业剪辑软件做法）
   * - 视频未就绪时显示黑屏
   */
  renderVideoFrame(video: HTMLVideoElement): void {
    if (!this.ctx || !this.canvas) return;
    
    const sourceWidth = video.videoWidth || video.width;
    const sourceHeight = video.videoHeight || video.height;
    
    // 视频未就绪时显示黑屏，不显示 loading 动画
    if (sourceWidth === 0 || sourceHeight === 0) {
      this.ctx.fillStyle = this.letterboxColor;
      this.ctx.fillRect(0, 0, this._width, this._height);
      return;
    }
    
    const rect = this.calculateDrawRect(sourceWidth, sourceHeight);
    
    // 清除背景
    this.ctx.fillStyle = this.letterboxColor;
    this.ctx.fillRect(0, 0, this._width, this._height);
    
    // 绘制视频帧
    this.ctx.drawImage(video, rect.x, rect.y, rect.width, rect.height);
  }
  
  /**
   * 渲染图片
   * 
   * 支持 ImageBitmap 和 HTMLImageElement
   * 
   * 设计原则：
   * - 永不显示 loading 动画（专业剪辑软件做法）
   * - 图片未加载完成时显示黑屏
   * - 图片加载失败时显示黑屏
   */
  renderImage(image: ImageBitmap | HTMLImageElement): void {
    if (!this.ctx || !this.canvas) return;
    
    // 获取尺寸（ImageBitmap 和 HTMLImageElement 都有 width/height）
    const sourceWidth = image.width;
    const sourceHeight = image.height;
    
    // 如果尺寸为 0，图片可能还在加载中或加载失败
    // 显示黑屏而不是 loading 动画
    if (sourceWidth === 0 || sourceHeight === 0) {
      // 只清除背景，不显示任何指示器
      this.ctx.fillStyle = this.letterboxColor;
      this.ctx.fillRect(0, 0, this._width, this._height);
      return;
    }
    
    const rect = this.calculateDrawRect(sourceWidth, sourceHeight);
    
    // 清除背景
    this.ctx.fillStyle = this.letterboxColor;
    this.ctx.fillRect(0, 0, this._width, this._height);
    
    // 绘制图片（drawImage 支持 ImageBitmap 和 HTMLImageElement）
    this.ctx.drawImage(image, rect.x, rect.y, rect.width, rect.height);
  }
  
  /**
   * 渲染加载状态
   */
  renderLoading(): void {
    if (!this.ctx || !this.canvas) return;
    
    // 背景
    this.ctx.fillStyle = this.backgroundColor;
    this.ctx.fillRect(0, 0, this._width, this._height);
    
    // 加载指示器
    const centerX = this._width / 2;
    const centerY = this._height / 2;
    const radius = Math.min(this._width, this._height) * 0.05;
    
    // 旋转动画（基于时间）
    const angle = (Date.now() / 1000) * Math.PI * 2;
    
    this.ctx.save();
    this.ctx.translate(centerX, centerY);
    this.ctx.rotate(angle);
    
    // 绘制加载圆弧
    this.ctx.strokeStyle = 'rgba(0, 200, 255, 0.8)';
    this.ctx.lineWidth = radius * 0.3;
    this.ctx.lineCap = 'round';
    this.ctx.beginPath();
    this.ctx.arc(0, 0, radius, 0, Math.PI * 1.5);
    this.ctx.stroke();
    
    this.ctx.restore();
    
    // 文字
    this.ctx.fillStyle = 'rgba(255, 255, 255, 0.5)';
    this.ctx.font = `${Math.max(12, this._height * 0.02)}px sans-serif`;
    this.ctx.textAlign = 'center';
    this.ctx.fillText('加载中...', centerX, centerY + radius * 3);
  }
  
  /**
   * 渲染错误状态
   */
  renderError(message: string = '加载失败'): void {
    if (!this.ctx || !this.canvas) return;
    
    // 背景
    this.ctx.fillStyle = this.backgroundColor;
    this.ctx.fillRect(0, 0, this._width, this._height);
    
    const centerX = this._width / 2;
    const centerY = this._height / 2;
    
    // 错误图标
    const iconSize = Math.min(this._width, this._height) * 0.1;
    
    this.ctx.strokeStyle = 'rgba(255, 100, 100, 0.8)';
    this.ctx.lineWidth = iconSize * 0.15;
    this.ctx.lineCap = 'round';
    
    // X 图标
    this.ctx.beginPath();
    this.ctx.moveTo(centerX - iconSize / 2, centerY - iconSize / 2);
    this.ctx.lineTo(centerX + iconSize / 2, centerY + iconSize / 2);
    this.ctx.moveTo(centerX + iconSize / 2, centerY - iconSize / 2);
    this.ctx.lineTo(centerX - iconSize / 2, centerY + iconSize / 2);
    this.ctx.stroke();
    
    // 文字
    this.ctx.fillStyle = 'rgba(255, 100, 100, 0.8)';
    this.ctx.font = `${Math.max(12, this._height * 0.02)}px sans-serif`;
    this.ctx.textAlign = 'center';
    this.ctx.fillText(message, centerX, centerY + iconSize);
  }
  
  /**
   * 渲染空状态
   */
  renderEmpty(message: string = '暂无内容'): void {
    if (!this.ctx || !this.canvas) return;
    
    // 背景
    this.ctx.fillStyle = this.backgroundColor;
    this.ctx.fillRect(0, 0, this._width, this._height);
    
    const centerX = this._width / 2;
    const centerY = this._height / 2;
    
    // 图标 - 电影胶片
    const iconSize = Math.min(this._width, this._height) * 0.08;
    
    this.ctx.strokeStyle = 'rgba(255, 255, 255, 0.2)';
    this.ctx.lineWidth = 2;
    
    // 矩形边框
    this.ctx.strokeRect(
      centerX - iconSize,
      centerY - iconSize * 0.7,
      iconSize * 2,
      iconSize * 1.4
    );
    
    // 文字
    this.ctx.fillStyle = 'rgba(255, 255, 255, 0.3)';
    this.ctx.font = `${Math.max(12, this._height * 0.02)}px sans-serif`;
    this.ctx.textAlign = 'center';
    this.ctx.fillText(message, centerX, centerY + iconSize * 1.5);
  }
  
  /**
   * 清除画布
   */
  clear(): void {
    if (!this.ctx || !this.canvas) return;
    
    this.ctx.fillStyle = this.backgroundColor;
    this.ctx.fillRect(0, 0, this._width, this._height);
  }
  
  /**
   * 销毁
   */
  destroy(): void {
    this.canvas = null;
    this.ctx = null;
    console.log('[CanvasRenderer] 销毁');
  }
  
  // ========== 私有方法 ==========
  
  /**
   * 计算绘制区域
   */
  private calculateDrawRect(sourceWidth: number, sourceHeight: number): RenderRect {
    const targetWidth = this._width;
    const targetHeight = this._height;
    
    const targetRatio = targetWidth / targetHeight;
    const sourceRatio = sourceWidth / sourceHeight;
    
    let drawWidth: number;
    let drawHeight: number;
    
    switch (this.scaleMode) {
      case 'contain':
        // 保持比例，完整显示
        if (sourceRatio > targetRatio) {
          drawWidth = targetWidth;
          drawHeight = targetWidth / sourceRatio;
        } else {
          drawHeight = targetHeight;
          drawWidth = targetHeight * sourceRatio;
        }
        break;
        
      case 'cover':
        // 保持比例，填满区域
        if (sourceRatio > targetRatio) {
          drawHeight = targetHeight;
          drawWidth = targetHeight * sourceRatio;
        } else {
          drawWidth = targetWidth;
          drawHeight = targetWidth / sourceRatio;
        }
        break;
        
      case 'fill':
      default:
        // 拉伸填满
        drawWidth = targetWidth;
        drawHeight = targetHeight;
        break;
    }
    
    const x = (targetWidth - drawWidth) / 2;
    const y = (targetHeight - drawHeight) / 2;
    
    return { x, y, width: drawWidth, height: drawHeight };
  }
}

/**
 * 工厂函数
 */
export function createCanvasRenderer(config?: CanvasRendererConfig): CanvasRenderer {
  return new CanvasRenderer(config);
}
