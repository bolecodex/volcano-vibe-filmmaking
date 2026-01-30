import { useState, useEffect, useCallback } from 'react';

// ============================================================================
//                              类型定义
// ============================================================================

interface VersionInfo {
  version: string;
  downloadUrl: string;
}

interface UpdateInfo {
  title: string;
  notes: string[];
}

interface CloudVersionData {
  latestVersion: {
    mac: VersionInfo;
    win: VersionInfo;
  };
  updateInfo: UpdateInfo;
}

interface UpdateCheckState {
  hasUpdate: boolean;
  currentVersion: string;
  latestVersion: string;
  versionInfo: VersionInfo | null;
  updateInfo: UpdateInfo | null;
  isLoading: boolean;
  error: string | null;
}

export interface UpdateCheckResult extends UpdateCheckState {
  checkForUpdate: () => Promise<void>;
  openDownloadUrl: () => void;
}

// ============================================================================
//                              配置
// ============================================================================

// 云端版本配置文件地址
const VERSION_CHECK_URL = 'https://ts-web.oss-cn-hongkong.aliyuncs.com/novel_split/version.json';

// 检查间隔（毫秒）- 默认1小时
const CHECK_INTERVAL = 60 * 60 * 1000;

// ============================================================================
//                              工具函数
// ============================================================================

/**
 * 比较版本号
 * @returns 1(v1>v2), -1(v1<v2), 0(相等)
 */
function compareVersions(v1: string, v2: string): number {
  const clean1 = v1.replace(/^v/, '');
  const clean2 = v2.replace(/^v/, '');
  
  const parts1 = clean1.split('.').map(Number);
  const parts2 = clean2.split('.').map(Number);
  
  for (let i = 0; i < Math.max(parts1.length, parts2.length); i++) {
    const num1 = parts1[i] || 0;
    const num2 = parts2[i] || 0;
    
    if (num1 > num2) return 1;
    if (num1 < num2) return -1;
  }
  
  return 0;
}

// ============================================================================
//                              Hook
// ============================================================================

export function useUpdateChecker(): UpdateCheckResult {
  const [state, setState] = useState<UpdateCheckState>({
    hasUpdate: false,
    currentVersion: '',
    latestVersion: '',
    versionInfo: null,
    updateInfo: null,
    isLoading: true,
    error: null,
  });

  /**
   * 检查更新
   */
  const checkForUpdate = useCallback(async () => {
    try {
      setState(prev => ({ ...prev, isLoading: true, error: null }));
      
      // 1. 获取当前版本和平台信息
      const currentVersion = await window.electron?.app?.getVersion?.() || '1.0.0';
      const platform = await window.electron?.app?.getPlatform?.() || 'darwin';
      const platformKey = platform === 'win32' ? 'win' : 'mac';
      
      // 2. 请求云端版本信息（添加时间戳避免缓存）
      const response = await fetch(`${VERSION_CHECK_URL}?t=${Date.now()}`, {
        cache: 'no-cache',
        headers: {
          'Cache-Control': 'no-cache',
        },
      });
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: 获取版本信息失败`);
      }
      
      const data: CloudVersionData = await response.json();
      
      // 3. 获取对应平台的版本信息
      const versionInfo = data.latestVersion[platformKey];
      const updateInfo = data.updateInfo;
      
      if (!versionInfo || !versionInfo.version) {
        throw new Error('版本信息格式错误');
      }
      
      // 4. 比较版本
      const hasUpdate = compareVersions(versionInfo.version, currentVersion) > 0;
      
      // 5. 更新状态
      setState({
        hasUpdate,
        currentVersion,
        latestVersion: versionInfo.version,
        versionInfo,
        updateInfo,
        isLoading: false,
        error: null,
      });
      
    } catch (error) {
      console.error('检查更新失败:', error);
      
      // 获取当前版本用于显示（即使检查失败）
      let currentVersion = '1.0.0';
      try {
        currentVersion = await window.electron?.app?.getVersion?.() || '1.0.0';
      } catch {
        // 忽略
      }
      
      setState(prev => ({
        ...prev,
        currentVersion,
        isLoading: false,
        error: error instanceof Error ? error.message : '检查更新失败',
      }));
    }
  }, []);

  /**
   * 打开下载链接
   */
  const openDownloadUrl = useCallback(() => {
    if (state.versionInfo?.downloadUrl) {
      window.electron?.shell?.openExternal?.(state.versionInfo.downloadUrl);
    }
  }, [state.versionInfo]);

  // 应用启动时自动检查更新
  useEffect(() => {
    checkForUpdate();
    
    // 定期检查更新
    const interval = setInterval(checkForUpdate, CHECK_INTERVAL);
    
    return () => clearInterval(interval);
  }, [checkForUpdate]);

  return {
    ...state,
    checkForUpdate,
    openDownloadUrl,
  };
}

export default useUpdateChecker;
