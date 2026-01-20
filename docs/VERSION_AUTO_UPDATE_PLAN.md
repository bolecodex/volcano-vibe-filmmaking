# 版本自动更新方案设计文档

## 一、方案概述

### 1.1 功能需求

1. **服务端配置**：服务端部署一个 JSON 配置文件，包含版本号、更新说明、下载地址等信息
2. **版本检测**：应用启动时自动检测云端最新版本
3. **首次提示**：用户在新版本发布后首次打开应用时弹窗提示
4. **持续展示**：用户关闭弹窗后，右上角持续显示「发现新版本」按钮
5. **最新版本**：如果用户已是最新版本，右上角显示当前版本号

### 1.2 整体架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        服务端 (OSS/CDN)                          │
│  ├── version.json          # 版本配置文件                        │
│  ├── 速推AI-1.0.2-darwin-arm64.dmg  # macOS 安装包              │
│  └── 速推AI-1.0.2-win-x64.exe       # Windows 安装包            │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼ 启动时请求
┌─────────────────────────────────────────────────────────────────┐
│                        客户端应用                                │
│  ├── Version Service       # 版本检测服务                        │
│  ├── Version Store         # 版本状态管理 (Zustand)              │
│  ├── UpdateModal           # 更新弹窗组件                        │
│  └── TopBar                # 顶部栏版本显示                       │
└─────────────────────────────────────────────────────────────────┘
```

---

## 二、服务端 JSON 文件设计

### 2.1 文件结构 (`version.json`)

```json
{
  "version": "1.0.2",
  "title": "AI影视 1.0.2 最新版来啦！",
  "notes": [
    "- 新增 Canvas 专业播放器，支持精确帧预览",
    "- 优化了用户界面体验",
    "- 修复了一些已知问题",
    "- 提升了整体性能和稳定性"
  ],
  "forceUpdate": false,
  "downloads": {
    "darwin-arm64": "https://cdn.sutui.com/releases/速推AI-1.0.2-darwin-arm64.dmg",
    "darwin-x64": "https://cdn.sutui.com/releases/速推AI-1.0.2-darwin-x64.dmg",
    "win32-x64": "https://cdn.sutui.com/releases/速推AI-1.0.2-win-x64.exe"
  }
}
```

### 2.2 字段说明

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `version` | string | ✅ | 语义化版本号 (如 "1.0.2") |
| `title` | string | ✅ | 更新说明标题（显示在黑色框内顶部） |
| `notes` | string[] | ✅ | 更新说明列表（支持任意条数，自适应高度） |
| `forceUpdate` | boolean | ❌ | 是否强制更新，默认 false |
| `downloads` | object | ✅ | 各平台下载链接 |

### 2.3 JSON 示例

**简单更新：**
```json
{
  "version": "1.0.1",
  "title": "AI影视 1.0.1 最新版来啦！",
  "notes": [
    "- 优化了用户界面体验",
    "- 修复了一些已知问题",
    "- 提升了整体性能和稳定性"
  ],
  "downloads": {
    "darwin-arm64": "https://cdn.sutui.com/releases/速推AI-1.0.1-darwin-arm64.dmg",
    "win32-x64": "https://cdn.sutui.com/releases/速推AI-1.0.1-win-x64.exe"
  }
}
```

**重大更新（更多内容）：**
```json
{
  "version": "2.0.0",
  "title": "AI影视 2.0.0 重大更新！",
  "notes": [
    "- 全新 UI 设计，更加简洁美观",
    "- 新增角色一键生成功能",
    "- 新增批量导出分镜图片",
    "- 支持导出剪映草稿",
    "- 优化视频渲染性能",
    "- 修复音频同步问题",
    "- 修复大文件导入失败的问题"
  ],
  "forceUpdate": true,
  "downloads": {
    "darwin-arm64": "https://cdn.sutui.com/releases/速推AI-2.0.0-darwin-arm64.dmg",
    "darwin-x64": "https://cdn.sutui.com/releases/速推AI-2.0.0-darwin-x64.dmg",
    "win32-x64": "https://cdn.sutui.com/releases/速推AI-2.0.0-win-x64.exe"
  }
}
```

---

## 三、前端技术实现

### 3.1 目录结构

```
frontend/src/
├── services/
│   └── versionService.ts      # 版本检测服务
├── stores/
│   └── versionStore.ts        # 版本状态管理
├── components/
│   ├── TopBar/
│   │   └── index.tsx          # 顶部栏（修改）
│   └── UpdateModal/
│       └── index.tsx          # 更新弹窗（重构）
└── types/
    └── version.ts             # 类型定义
```

### 3.2 类型定义 (`types/version.ts`)

```typescript
/**
 * 服务端版本信息结构
 */
export interface VersionInfo {
  version: string;           // 版本号，如 "1.0.2"
  title: string;             // 更新说明标题
  notes: string[];           // 更新说明列表
  forceUpdate?: boolean;     // 是否强制更新
  downloads: Record<string, string>;  // 各平台下载链接
}

/**
 * 版本状态管理
 */
export interface VersionState {
  // 状态
  currentVersion: string;
  latestVersion: VersionInfo | null;
  hasNewVersion: boolean;
  isFirstTimeSeenVersion: boolean;
  isLoading: boolean;
  error: string | null;
  
  // 操作
  checkForUpdates: () => Promise<void>;
  dismissUpdateModal: () => void;
  markVersionSeen: (version: string) => void;
  downloadUpdate: () => void;
}
```

### 3.3 版本服务 (`services/versionService.ts`)

```typescript
import type { VersionInfo } from '@/types/version';

const VERSION_CHECK_URL = 'https://cdn.sutui.com/version.json';

export const versionService = {
  /**
   * 获取远程版本信息
   */
  async fetchLatestVersion(): Promise<VersionInfo> {
    const response = await fetch(VERSION_CHECK_URL, {
      cache: 'no-cache',
      headers: {
        'Accept': 'application/json',
      },
    });
    
    if (!response.ok) {
      throw new Error(`Failed to fetch version info: ${response.status}`);
    }
    
    return response.json();
  },

  /**
   * 获取当前应用版本
   */
  getCurrentVersion(): string {
    // 从 package.json 或 electron 获取
    return window.electron?.appVersion ?? '1.0.1';
  },

  /**
   * 比较版本号（支持语义化版本）
   * 返回: 1 (a > b), -1 (a < b), 0 (a == b)
   */
  compareVersions(a: string, b: string): number {
    const partsA = a.replace(/[^\d.]/g, '').split('.').map(Number);
    const partsB = b.replace(/[^\d.]/g, '').split('.').map(Number);
    
    for (let i = 0; i < Math.max(partsA.length, partsB.length); i++) {
      const numA = partsA[i] || 0;
      const numB = partsB[i] || 0;
      if (numA > numB) return 1;
      if (numA < numB) return -1;
    }
    return 0;
  },

  /**
   * 检查是否有新版本
   */
  isNewerVersion(remoteVersion: string, currentVersion: string): boolean {
    return this.compareVersions(remoteVersion, currentVersion) > 0;
  },

  /**
   * 获取已查看的版本号列表（持久化到 localStorage）
   */
  getSeenVersions(): string[] {
    try {
      const stored = localStorage.getItem('seen_versions');
      return stored ? JSON.parse(stored) : [];
    } catch {
      return [];
    }
  },

  /**
   * 标记版本为已查看
   */
  markVersionSeen(version: string): void {
    const seen = this.getSeenVersions();
    if (!seen.includes(version)) {
      seen.push(version);
      localStorage.setItem('seen_versions', JSON.stringify(seen));
    }
  },

  /**
   * 检查是否首次看到该版本
   */
  isFirstTimeSeen(version: string): boolean {
    const seen = this.getSeenVersions();
    return !seen.includes(version);
  },

  /**
   * 获取当前平台的下载链接
   */
  getDownloadUrl(downloads: Record<string, string>): string | null {
    const platform = window.electron?.platform ?? 'darwin';
    const arch = window.electron?.arch ?? 'arm64';
    const key = `${platform}-${arch}`;
    return downloads[key] ?? null;
  },
};
```

### 3.4 状态管理 (`stores/versionStore.ts`)

```typescript
import { create } from 'zustand';
import { versionService } from '@/services/versionService';
import type { VersionInfo, VersionState } from '@/types/version';

export const useVersionStore = create<VersionState>((set, get) => ({
  // 初始状态
  currentVersion: versionService.getCurrentVersion(),
  latestVersion: null,
  hasNewVersion: false,
  isFirstTimeSeenVersion: false,
  isLoading: false,
  error: null,

  // 检查更新
  checkForUpdates: async () => {
    set({ isLoading: true, error: null });
    
    try {
      const remoteVersion = await versionService.fetchLatestVersion();
      const currentVersion = get().currentVersion;
      
      const hasNewVersion = versionService.isNewerVersion(
        remoteVersion.version,
        currentVersion
      );
      
      const isFirstTime = hasNewVersion && 
        versionService.isFirstTimeSeen(remoteVersion.version);

      set({
        latestVersion: remoteVersion,
        hasNewVersion,
        isFirstTimeSeenVersion: isFirstTime,
        isLoading: false,
      });
    } catch (error) {
      set({
        error: (error as Error).message,
        isLoading: false,
      });
    }
  },

  // 关闭更新弹窗（记录已读）
  dismissUpdateModal: () => {
    const { latestVersion } = get();
    if (latestVersion) {
      versionService.markVersionSeen(latestVersion.version);
    }
    set({ isFirstTimeSeenVersion: false });
  },

  // 标记版本已查看
  markVersionSeen: (version: string) => {
    versionService.markVersionSeen(version);
    set({ isFirstTimeSeenVersion: false });
  },

  // 下载更新
  downloadUpdate: () => {
    const { latestVersion } = get();
    if (!latestVersion) return;

    const downloadUrl = versionService.getDownloadUrl(latestVersion.downloads);
    if (downloadUrl) {
      window.electron?.shell?.openExternal?.(downloadUrl);
    }
  },
}));
```

---

## 四、UI 交互设计

### 4.1 交互流程图

```
┌──────────────────────────────────────────────────────────────────────┐
│                           应用启动                                    │
└────────────────────────────────┬─────────────────────────────────────┘
                                 │
                                 ▼
                    ┌────────────────────────┐
                    │  请求云端 version.json  │
                    └────────────┬───────────┘
                                 │
              ┌──────────────────┼──────────────────┐
              │                  │                  │
              ▼                  ▼                  ▼
      ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
      │  请求失败    │  │ 已是最新版本  │  │  有新版本    │
      └──────┬───────┘  └──────┬───────┘  └──────┬───────┘
             │                 │                  │
             ▼                 ▼                  │
      ┌──────────────┐  ┌──────────────┐         │
      │ 右上角显示   │  │ 右上角显示   │         │
      │ 当前版本号   │  │ 当前版本号   │         │
      │ (灰色样式)   │  │ (灰色样式)   │         │
      └──────────────┘  └──────────────┘         │
                                                  │
                    ┌─────────────────────────────┼───────────────┐
                    │                             │               │
                    ▼                             ▼               ▼
           ┌──────────────┐             ┌──────────────┐  ┌──────────────┐
           │ 首次看到该版 │             │ 非首次       │  │ 强制更新     │
           │ (localStorage│             │ (已关闭过)   │  │ forceUpdate  │
           │  无记录)     │             │              │  │ = true       │
           └──────┬───────┘             └──────┬───────┘  └──────┬───────┘
                  │                            │                  │
                  ▼                            ▼                  ▼
           ┌──────────────┐             ┌──────────────┐  ┌──────────────┐
           │ 自动弹窗     │             │ 右上角显示   │  │ 强制弹窗     │
           │ 更新提示     │             │「发现新版本」│  │ 无法关闭     │
           └──────┬───────┘             │ (绿色闪烁)   │  └──────────────┘
                  │                     └──────────────┘
                  ▼
       ┌────────────────────┐
       │    用户选择操作    │
       └─────────┬──────────┘
                 │
    ┌────────────┼────────────┐
    │            │            │
    ▼            ▼            ▼
┌────────┐ ┌────────────┐ ┌────────────┐
│ 立即   │ │ 关闭弹窗   │ │ 勾选自动   │
│ 更新   │ │            │ │ 升级       │
└────┬───┘ └─────┬──────┘ └─────┬──────┘
     │           │              │
     ▼           ▼              ▼
┌────────┐ ┌────────────┐ ┌────────────┐
│ 打开   │ │ 记录已读   │ │ 保存偏好   │
│ 下载链 │ │ 右上角显示 │ │ (localStorage)│
│ 接     │ │「发现新版本」│ │            │
└────────┘ └────────────┘ └────────────┘
```

### 4.2 TopBar 版本显示状态

| 状态 | 显示内容 | 样式说明 |
|------|----------|----------|
| 检测中 | `检测更新...` | 灰色 + loading 动画 |
| **有新版本** | `✨ 发现新版本` | 绿色渐变背景，微闪烁动画 |
| 已是最新 | `v1.0.1` | 灰色文字 |
| 请求失败 | `v1.0.1` | 灰色文字（静默失败） |

---

## 五、UI 组件设计

### 5.1 更新弹窗设计 (保持现有 UI)

```
┌───────────────────────────────────────────────────────┐
│                                                  ╳    │  ← 标题栏
│                    版本更新                           │
├───────────────────────────────────────────────────────┤
│                                                       │
│   ┌─────────┐                                         │
│   │  LOGO   │  AI影视                                │  ← Logo + 应用名
│   │         │  当前版本 1.0.0-beta1                  │     当前版本号
│   └─────────┘                                         │
│                                                       │
│   更新版本：  1.0.1                                  │  ← 新版本号（青色）
│                                                       │
│   ┌───────────────────────────────────────────────┐  │
│   │                                               │  │
│   │  AI影视 1.0.1 最新版来啦！                   │  │  ← title（黑色框）
│   │                                               │  │
│   │  - 优化了用户界面体验                        │  │  ← notes 列表
│   │  - 修复了一些已知问题                        │  │     （自适应高度）
│   │  - 提升了整体性能和稳定性                    │  │
│   │                                               │  │
│   └───────────────────────────────────────────────┘  │
│                                                       │
│   ┌───────────────────────────────────────────────┐  │
│   │                  立即更新                      │  │  ← 主按钮（青蓝渐变）
│   └───────────────────────────────────────────────┘  │
│                                                       │
│              ☐ 下次自动升级                          │  ← 可选勾选
│                                                       │
└───────────────────────────────────────────────────────┘
```

### 5.2 弹窗各区域说明

| 区域 | 数据来源 | 说明 |
|------|----------|------|
| 当前版本 | `package.json` / Electron | 本地应用版本号 |
| 更新版本 | `version.json` → `version` | 青色高亮显示 |
| 黑色框标题 | `version.json` → `title` | 如 "AI影视 1.0.1 最新版来啦！" |
| 更新说明 | `version.json` → `notes[]` | 数组，自适应高度 |
| 立即更新 | `version.json` → `downloads` | 根据平台选择下载链接 |

### 5.3 强制更新时

- `forceUpdate: true` 时隐藏关闭按钮
- 必须点击「立即更新」才能继续使用

---

## 六、组件实现代码

### 6.1 重构后的 TopBar 组件

```typescript
// frontend/src/components/TopBar/index.tsx
import { useEffect, useState } from 'react';
import { HelpCircle, Settings, Sparkles, Check, Loader2 } from 'lucide-react';
import { AnimatePresence, motion } from 'framer-motion';
import UpdateModal from '@/components/UpdateModal';
import { useVersionStore } from '@/stores/versionStore';

interface TopBarProps {
  onSettingsClick?: () => void;
}

export default function TopBar({ onSettingsClick }: TopBarProps) {
  const [showUpdateModal, setShowUpdateModal] = useState(false);
  
  const {
    currentVersion,
    hasNewVersion,
    isFirstTimeSeenVersion,
    isLoading,
    latestVersion,
    checkForUpdates,
    dismissUpdateModal,
  } = useVersionStore();

  // 应用启动时检查更新
  useEffect(() => {
    checkForUpdates();
  }, []);

  // 首次看到新版本时自动弹窗
  useEffect(() => {
    if (isFirstTimeSeenVersion && !latestVersion?.forceUpdate) {
      setShowUpdateModal(true);
    }
  }, [isFirstTimeSeenVersion]);

  // 强制更新时显示弹窗
  useEffect(() => {
    if (latestVersion?.forceUpdate && hasNewVersion) {
      setShowUpdateModal(true);
    }
  }, [latestVersion, hasNewVersion]);

  const handleCloseModal = () => {
    // 强制更新时不允许关闭
    if (latestVersion?.forceUpdate) return;
    
    dismissUpdateModal();
    setShowUpdateModal(false);
  };

  const handleHelpClick = () => {
    window.electron?.shell?.openExternal?.('https://help.sutui.com');
  };

  return (
    <>
      <div className="h-12 bg-transparent flex items-center justify-between px-6 window-drag-region relative z-20">
        {/* 左侧 - macOS 窗口控制按钮区域 */}
        <div className="w-20" />

        {/* 中间 - 留白 */}
        <div className="flex-1" />

        {/* 右侧 - 功能按钮 */}
        <div className="flex items-center gap-1 window-no-drag">
          {/* 版本信息/更新按钮 */}
          {isLoading ? (
            // 检测中状态
            <div className="flex items-center gap-2 px-3 py-1.5 text-xs text-gray-500">
              <Loader2 size={12} className="animate-spin" />
              <span>检测更新...</span>
            </div>
          ) : hasNewVersion ? (
            // 有新版本
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => setShowUpdateModal(true)}
              className="flex items-center gap-2 px-3 py-1.5 text-xs font-medium
                        bg-gradient-to-r from-emerald-500/20 to-teal-500/20
                        text-emerald-400 border border-emerald-500/30 rounded-lg
                        hover:border-emerald-400/50 hover:from-emerald-500/25 hover:to-teal-500/25
                        transition-all cursor-pointer shadow-sm relative overflow-hidden"
            >
              {/* 闪烁动画背景 */}
              <motion.div
                className="absolute inset-0 bg-gradient-to-r from-emerald-400/10 to-teal-400/10"
                animate={{ opacity: [0.5, 1, 0.5] }}
                transition={{ duration: 2, repeat: Infinity }}
              />
              <Sparkles size={12} className="relative z-10" />
              <span className="relative z-10">发现新版本</span>
            </motion.button>
          ) : (
            // 已是最新版本
            <motion.div
              whileHover={{ scale: 1.02 }}
              className="flex items-center gap-2 px-3 py-1.5 text-xs text-gray-500 
                        hover:text-gray-400 cursor-default rounded-lg hover:bg-white/5
                        transition-all"
              title="当前已是最新版本"
            >
              <Check size={12} />
              <span>v{currentVersion}</span>
            </motion.div>
          )}

          {/* 帮助中心 */}
          <motion.button
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            onClick={handleHelpClick}
            className="p-2 text-gray-500 hover:text-gray-300 hover:bg-white/5 
                      rounded-lg transition-all cursor-pointer"
            title="帮助中心"
          >
            <HelpCircle size={18} />
          </motion.button>

          {/* 设置 */}
          <motion.button
            whileHover={{ scale: 1.05, rotate: 45 }}
            whileTap={{ scale: 0.95 }}
            transition={{ type: 'spring', stiffness: 400 }}
            onClick={onSettingsClick}
            className="p-2 text-gray-500 hover:text-gray-300 hover:bg-white/5 
                      rounded-lg transition-colors cursor-pointer"
            title="设置"
          >
            <Settings size={18} />
          </motion.button>
        </div>
      </div>

      {/* 版本更新弹窗 */}
      <AnimatePresence>
        {showUpdateModal && latestVersion && (
          <UpdateModal
            versionInfo={latestVersion}
            currentVersion={currentVersion}
            forceUpdate={latestVersion.forceUpdate ?? false}
            onClose={handleCloseModal}
          />
        )}
      </AnimatePresence>
    </>
  );
}
```

### 6.2 重构后的 UpdateModal 组件（保持现有 UI 风格）

```typescript
// frontend/src/components/UpdateModal/index.tsx
import { useState } from 'react';
import { motion } from 'framer-motion';
import { X } from 'lucide-react';
import logoImg from '@/assets/logo/logo.png';
import { useVersionStore } from '@/stores/versionStore';
import type { VersionInfo } from '@/types/version';

interface UpdateModalProps {
  versionInfo: VersionInfo;
  currentVersion: string;
  forceUpdate: boolean;
  onClose: () => void;
}

export default function UpdateModal({
  versionInfo,
  currentVersion,
  forceUpdate,
  onClose,
}: UpdateModalProps) {
  const [autoUpdate, setAutoUpdate] = useState(false);
  const { downloadUpdate, markVersionSeen } = useVersionStore();

  const handleUpdate = () => {
    // 保存自动升级偏好
    if (autoUpdate) {
      localStorage.setItem('auto_update', 'true');
    }
    
    downloadUpdate();
    
    if (!forceUpdate) {
      markVersionSeen(versionInfo.version);
      onClose();
    }
  };

  const handleClose = () => {
    if (forceUpdate) return;
    markVersionSeen(versionInfo.version);
    onClose();
  };

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm"
      onClick={forceUpdate ? undefined : handleClose}
    >
      <motion.div
        initial={{ scale: 0.95, opacity: 0, y: 10 }}
        animate={{ scale: 1, opacity: 1, y: 0 }}
        exit={{ scale: 0.95, opacity: 0, y: 10 }}
        transition={{ type: 'spring', duration: 0.3 }}
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-sm bg-[#1c1c1e] rounded-xl shadow-2xl overflow-hidden"
      >
        {/* 标题栏 */}
        <div className="flex items-center justify-center py-3 border-b border-white/[0.06] relative">
          <span className="text-sm font-medium text-gray-300">版本更新</span>
          {!forceUpdate && (
            <button
              onClick={handleClose}
              className="absolute right-3 top-1/2 -translate-y-1/2 p-1 text-gray-500 
                        hover:text-white hover:bg-white/[0.06] rounded-md transition-all"
            >
              <X size={16} />
            </button>
          )}
        </div>

        {/* 内容区 */}
        <div className="p-5">
          {/* Logo和应用信息 */}
          <div className="flex items-center gap-4 mb-5">
            <div className="w-16 h-16 rounded-xl overflow-hidden bg-[#0d0d0f] flex items-center justify-center p-1">
              <img src={logoImg} alt="AI影视" className="w-full h-full object-contain" />
            </div>
            <div>
              <h3 className="text-lg font-semibold text-white">AI影视</h3>
              <p className="text-xs text-gray-500 mt-0.5">当前版本 {currentVersion}</p>
            </div>
          </div>

          {/* 新版本信息 */}
          <div className="mb-5">
            <div className="flex items-center gap-2 mb-3">
              <span className="text-sm text-gray-300">更新版本：</span>
              <span className="text-sm font-medium text-cyan-400">{versionInfo.version}</span>
            </div>
            
            {/* 更新说明（黑色框区域，自适应高度） */}
            <div className="p-3 bg-[#0d0d0f] rounded-lg">
              <p className="text-sm text-gray-400 mb-2">{versionInfo.title}</p>
              {versionInfo.notes.map((note, index) => (
                <p key={index} className="text-xs text-gray-500 leading-relaxed">{note}</p>
              ))}
            </div>
          </div>

          {/* 更新按钮 */}
          <button
            onClick={handleUpdate}
            className="w-full py-3 bg-gradient-to-r from-cyan-500 to-blue-500 
                      hover:from-cyan-400 hover:to-blue-400
                      text-white font-medium rounded-lg transition-all
                      shadow-lg shadow-cyan-500/20"
          >
            立即更新
          </button>

          {/* 下次自动升级 */}
          <div className="flex items-center justify-center gap-2 mt-4">
            <label className="flex items-center gap-2 cursor-pointer">
              <div 
                onClick={() => setAutoUpdate(!autoUpdate)}
                className={`w-4 h-4 rounded border flex items-center justify-center transition-all
                          ${autoUpdate 
                            ? 'bg-cyan-500 border-cyan-500' 
                            : 'border-gray-600 hover:border-gray-500'
                          }`}
              >
                {autoUpdate && (
                  <svg className="w-3 h-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                  </svg>
                )}
              </div>
              <span className="text-xs text-gray-500">下次自动升级</span>
            </label>
          </div>
        </div>
      </motion.div>
    </motion.div>
  );
}
```

---

## 七、Electron 主进程支持

### 7.1 暴露版本信息到渲染进程

```typescript
// frontend/electron/preload/index.ts
import { contextBridge, shell } from 'electron';
import { electronAPI } from '@electron-toolkit/preload';

// 从 package.json 获取版本号
const appVersion = process.env.npm_package_version || '1.0.0';

contextBridge.exposeInMainWorld('electron', {
  ...electronAPI,
  appVersion,
  platform: process.platform,
  arch: process.arch,
  shell: {
    openExternal: (url: string) => shell.openExternal(url),
  },
});
```

### 7.2 TypeScript 类型声明

```typescript
// frontend/src/types/electron.d.ts
interface Window {
  electron?: {
    appVersion: string;
    platform: 'darwin' | 'win32' | 'linux';
    arch: 'arm64' | 'x64';
    shell?: {
      openExternal?: (url: string) => Promise<void>;
    };
  };
}
```

---

## 八、服务端部署

### 8.1 目录结构

```
https://cdn.sutui.com/
├── version.json                           # 版本配置文件
└── releases/
    ├── 速推AI-1.0.2-darwin-arm64.dmg     # macOS ARM
    ├── 速推AI-1.0.2-darwin-x64.dmg       # macOS Intel
    └── 速推AI-1.0.2-win-x64.exe          # Windows
```

### 8.2 发布新版本流程

1. 修改 `version.json` 中的 `version`、`title`、`notes`
2. 上传对应平台的安装包到 `releases/` 目录
3. 更新 `downloads` 中的下载链接

### 8.3 CDN 配置

```nginx
# Nginx 配置示例
location /version.json {
    add_header Cache-Control "max-age=300";      # 5分钟缓存
    add_header Access-Control-Allow-Origin "*";   # 允许跨域
}

location /releases/ {
    add_header Cache-Control "max-age=86400";
    add_header Content-Disposition "attachment";
}
```

---

## 九、测试清单

### 功能测试

- [ ] 应用启动时自动检测版本
- [ ] 网络异常时静默失败（显示当前版本号）
- [ ] 新版本首次弹窗正常显示
- [ ] 关闭弹窗后不再自动弹出（同一版本）
- [ ] 右上角正确显示「发现新版本」或版本号
- [ ] 点击「发现新版本」可再次打开弹窗
- [ ] 「立即更新」正确打开下载链接
- [ ] 勾选「下次自动升级」正确保存
- [ ] 强制更新时无法关闭弹窗
- [ ] macOS / Windows 下载链接正确匹配

### 边界测试

- [ ] version.json 格式错误时的处理
- [ ] 版本号格式异常时的处理（如 "1.0.0-beta1"）
- [ ] localStorage 被禁用时的处理
- [ ] 网络超时的处理

---

## 十、关键逻辑说明

### 10.1 版本比较算法

```typescript
// 支持语义化版本，忽略非数字后缀（如 -beta1）
compareVersions("1.0.2", "1.0.1")   // => 1  (新版本)
compareVersions("1.0.0", "1.0.0")   // => 0  (相同)
compareVersions("1.0.0-beta1", "1.0.0")  // => 0 (忽略后缀，视为相同)
```

### 10.2 localStorage 键值

| Key | 说明 |
|-----|------|
| `seen_versions` | 已查看过的版本号数组 `["1.0.1", "1.0.2"]` |
| `auto_update` | 是否勾选了自动升级 `"true"` |

### 10.3 弹窗触发条件

```
首次弹窗 = hasNewVersion && !seen_versions.includes(newVersion)
右上角按钮 = hasNewVersion ? "发现新版本" : "v当前版本"
```

---

## 更新历史

| 版本 | 日期 | 作者 | 说明 |
|------|------|------|------|
| 1.0 | 2026-01-20 | - | 初始版本 |
| 1.1 | 2026-01-20 | - | 简化 JSON 结构，适配现有弹窗 UI |
