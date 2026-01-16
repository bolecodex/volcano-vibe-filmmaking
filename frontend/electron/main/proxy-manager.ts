/**
 * 代理文件管理器
 *
 * 管理视频代理文件的生成和状态：
 * - 调用后端 API 生成代理
 * - 缓存代理状态
 * - 提供代理路径查询
 */

import { join } from 'path';
import { existsSync, mkdirSync } from 'fs';
import { app } from 'electron';
import { is } from '@electron-toolkit/utils';

// ============================================================================
//                              类型定义
// ============================================================================

export interface ProxyVideoInfo {
  sourcePath: string;
  proxyPath: string;
  status: 'pending' | 'generating' | 'ready' | 'error';
  progress: number;
  errorMessage?: string;
}

export interface ProxyGenerateRequest {
  sourcePath: string;
  force?: boolean;
}

export interface ProxyBatchRequest {
  sourcePaths: string[];
}

// ============================================================================
//                              常量
// ============================================================================

const BACKEND_HOST = '127.0.0.1';
const BACKEND_PORT = 8765;

// ============================================================================
//                              代理管理器
// ============================================================================

export class ProxyManager {
  private cacheDir: string;
  private proxyCache: Map<string, ProxyVideoInfo> = new Map();

  constructor() {
    // 设置缓存目录
    if (is.dev) {
      this.cacheDir = join(app.getAppPath(), '..', 'output', 'proxy_cache');
    } else {
      this.cacheDir = join(app.getPath('userData'), 'proxy_cache');
    }

    // 确保目录存在
    if (!existsSync(this.cacheDir)) {
      mkdirSync(this.cacheDir, { recursive: true });
    }

    console.log('[ProxyManager] 缓存目录:', this.cacheDir);
  }

  /**
   * 获取后端 API URL
   */
  private getApiUrl(endpoint: string): string {
    return `http://${BACKEND_HOST}:${BACKEND_PORT}${endpoint}`;
  }

  /**
   * 获取或创建代理
   */
  async getOrCreateProxy(sourcePath: string, force = false): Promise<ProxyVideoInfo> {
    // 检查缓存
    if (!force && this.proxyCache.has(sourcePath)) {
      const cached = this.proxyCache.get(sourcePath)!;
      if (cached.status === 'ready') {
        return cached;
      }
    }

    try {
      const response = await fetch(this.getApiUrl('/api/proxy/generate'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          source_path: sourcePath,
          force: force
        })
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data = await response.json();

      if (data.success) {
        const info: ProxyVideoInfo = {
          sourcePath: data.data.source_path,
          proxyPath: data.data.proxy_path,
          status: data.data.status,
          progress: data.data.progress || 0
        };

        this.proxyCache.set(sourcePath, info);
        return info;
      } else {
        throw new Error(data.error || '生成代理失败');
      }
    } catch (error) {
      console.error('[ProxyManager] 生成代理失败:', error);

      const info: ProxyVideoInfo = {
        sourcePath,
        proxyPath: sourcePath, // 降级使用原文件
        status: 'error',
        progress: 0,
        errorMessage: String(error)
      };

      return info;
    }
  }

  /**
   * 批量生成代理
   */
  async generateBatch(sourcePaths: string[]): Promise<Map<string, ProxyVideoInfo>> {
    const results = new Map<string, ProxyVideoInfo>();

    try {
      const response = await fetch(this.getApiUrl('/api/proxy/batch'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          source_paths: sourcePaths
        })
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data = await response.json();

      if (data.success) {
        for (const [path, proxyData] of Object.entries(data.data)) {
          const pd = proxyData as any;
          const info: ProxyVideoInfo = {
            sourcePath: pd.source_path,
            proxyPath: pd.proxy_path,
            status: pd.status,
            progress: pd.progress || 0
          };

          results.set(path, info);
          this.proxyCache.set(path, info);
        }
      }
    } catch (error) {
      console.error('[ProxyManager] 批量生成失败:', error);

      // 降级处理
      for (const path of sourcePaths) {
        results.set(path, {
          sourcePath: path,
          proxyPath: path,
          status: 'error',
          progress: 0,
          errorMessage: String(error)
        });
      }
    }

    return results;
  }

  /**
   * 获取代理状态
   */
  async getProxyStatus(sourcePath: string): Promise<ProxyVideoInfo> {
    if (this.proxyCache.has(sourcePath)) {
      return this.proxyCache.get(sourcePath)!;
    }

    try {
      const response = await fetch(
        this.getApiUrl(`/api/proxy/status?path=${encodeURIComponent(sourcePath)}`)
      );

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data = await response.json();

      if (data.success) {
        const info: ProxyVideoInfo = {
          sourcePath: data.data.source_path,
          proxyPath: data.data.proxy_path,
          status: data.data.status,
          progress: data.data.progress || 0
        };

        this.proxyCache.set(sourcePath, info);
        return info;
      }
    } catch (error) {
      console.error('[ProxyManager] 获取状态失败:', error);
    }

    return {
      sourcePath,
      proxyPath: sourcePath,
      status: 'pending',
      progress: 0
    };
  }

  /**
   * 清理缓存
   */
  clearCache(): void {
    this.proxyCache.clear();
  }

  /**
   * 获取缓存目录
   */
  getCacheDir(): string {
    return this.cacheDir;
  }
}

// ============================================================================
//                              全局实例
// ============================================================================

let proxyManager: ProxyManager | null = null;

export function getProxyManager(): ProxyManager {
  if (!proxyManager) {
    proxyManager = new ProxyManager();
  }
  return proxyManager;
}
