/**
 * Electron 主进程入口
 *
 * 实现优雅启动与退出流程
 */

import {
  app,
  shell,
  BrowserWindow,
  dialog,
  ipcMain,
  session,
  nativeImage,
  Menu
} from 'electron';
import { existsSync, mkdirSync } from 'fs';
import { join } from 'path';
import { electronApp, is } from '@electron-toolkit/utils';
import { BackendManager, StartupPhase } from './backend-manager';
import { SplashWindow } from './splash-window';
import { getMPVController, cleanupMPV, TimelineClip } from './mpv-controller';
import { getProxyManager } from './proxy-manager';
import { getDemuxerService } from './demuxer-service';

// ============================================================================
//                              配置
// ============================================================================

const BACKEND_PORT = 8765;
const BACKEND_HOST = '127.0.0.1';

const forcedUserDataDir = process.env['ELECTRON_USER_DATA_DIR'];
if (forcedUserDataDir) {
  try {
    if (!existsSync(forcedUserDataDir)) {
      mkdirSync(forcedUserDataDir, { recursive: true });
    }
    app.setPath('userData', forcedUserDataDir);
  } catch (e) {
    console.warn('[Main] 设置 userData 目录失败', e);
  }
} else if (is.dev) {
  const devUserDataDir = join(process.cwd(), '.electron_user_data');
  try {
    if (!existsSync(devUserDataDir)) {
      mkdirSync(devUserDataDir, { recursive: true });
    }
    app.setPath('userData', devUserDataDir);
  } catch (e) {
    console.warn('[Main] 设置 userData 目录失败', e);
  }
}

if (is.dev) {
  app.commandLine.appendSwitch('no-sandbox');
  app.commandLine.appendSwitch('disable-setuid-sandbox');
}

// ============================================================================
//                              全局状态
// ============================================================================

let backendManager: BackendManager | null = null;
let mainWindow: BrowserWindow | null = null;
let splashWindow: SplashWindow | null = null;
let isQuitting = false;

// ============================================================================
//                              工具函数
// ============================================================================

/**
 * 获取图标路径
 */
function getIconPath(): string {
  if (is.dev) {
    return join(__dirname, '../../build/icon.png');
  }
  return join(__dirname, '../../build/icon.png');
}

// ============================================================================
//                              窗口创建
// ============================================================================

function createMainWindow(): void {
  mainWindow = new BrowserWindow({
    width: 1400,
    height: 900,
    minWidth: 1000,
    minHeight: 700,
    show: false, // 先隐藏，等后端就绪后再显示
    autoHideMenuBar: true,
    title: 'Volcano Vibe Filmmaking',
    icon: getIconPath(),
    webPreferences: {
      preload: join(__dirname, '../preload/index.js'),
      sandbox: false,
      contextIsolation: true,
      nodeIntegration: false
    },
    titleBarStyle: process.platform === 'darwin' ? 'hiddenInset' : 'default',
    backgroundColor: '#1a1a1e'
  });

  // 页面加载完成后显示窗口
  mainWindow.once('ready-to-show', () => {
    // 关闭启动画面
    splashWindow?.close();
    splashWindow = null;

    // 显示主窗口
    mainWindow?.show();
    mainWindow?.focus();
  });

  // 注册快捷键打开/关闭 DevTools
  mainWindow.webContents.on('before-input-event', (event, input) => {
    // Cmd+Option+I (macOS) 或 Ctrl+Shift+I (Windows/Linux) 打开 DevTools
    const isMac = process.platform === 'darwin';
    const devToolsShortcut = isMac
      ? (input.meta && input.alt && input.key.toLowerCase() === 'i')
      : (input.control && input.shift && input.key.toLowerCase() === 'i');
    if (devToolsShortcut) {
      mainWindow?.webContents.toggleDevTools();
      event.preventDefault();
    }
    // F12 也可以打开 DevTools
    if (input.key === 'F12') {
      mainWindow?.webContents.toggleDevTools();
      event.preventDefault();
    }
    // 拦截 Ctrl+R，只刷新页面
    if (input.control && !input.shift && !input.alt && input.key.toLowerCase() === 'r') {
      mainWindow?.webContents.reload();
      event.preventDefault();
    }
  });

  // 外部链接用默认浏览器打开
  mainWindow.webContents.setWindowOpenHandler((details) => {
    shell.openExternal(details.url);
    return { action: 'deny' };
  });

  // 窗口关闭事件
  mainWindow.on('close', (event) => {
    if (!isQuitting && process.platform === 'darwin') {
      // macOS: 点击关闭按钮只隐藏窗口，不退出应用
      event.preventDefault();
      mainWindow?.hide();
    }
  });

  mainWindow.on('closed', () => {
    mainWindow = null;
  });

  // 监听页面加载事件
  mainWindow.webContents.on(
    'did-fail-load',
    (_event, errorCode, errorDescription, validatedURL) => {
      console.error('Page failed to load:', {
        errorCode,
        errorDescription,
        validatedURL
      });
    }
  );

  mainWindow.webContents.on('did-finish-load', () => {
    console.log('Page finished loading');
  });

  // 加载页面
  if (is.dev && process.env['ELECTRON_RENDERER_URL']) {
    const rendererUrl = process.env['ELECTRON_RENDERER_URL'];
    console.log('Loading renderer URL:', rendererUrl);
    mainWindow.loadURL(rendererUrl).catch((err) => {
      console.error('Failed to load URL:', err);
    });
  } else {
    const filePath = join(__dirname, '../renderer/index.html');
    console.log('Loading file:', filePath);
    mainWindow.loadFile(filePath);
  }
}

// ============================================================================
//                              优雅启动
// ============================================================================

async function gracefulStartup(): Promise<void> {
  console.log('[Main] 开始优雅启动流程...');

  // 步骤 1: 显示启动画面
  splashWindow = new SplashWindow();
  splashWindow.create();

  // 步骤 2: 创建后端管理器
  backendManager = new BackendManager({
    port: BACKEND_PORT,
    host: BACKEND_HOST,
    startupTimeout: 30000,
    shutdownTimeout: 5000
  });

  // 步骤 3: 启动后端 (带进度回调)
  const backendStarted = await backendManager.start((phase: StartupPhase, message: string) => {
    // 更新启动画面消息
    splashWindow?.updateMessage(message);
  });

  // 步骤 4: 处理启动结果
  if (!backendStarted) {
    splashWindow?.close();

    if (app.isPackaged) {
      // 生产环境：显示错误对话框
      dialog.showErrorBox(
        '启动失败',
        '无法启动后端服务，请检查应用是否完整安装。\n\n' +
          '如问题持续，请尝试：\n' +
          '1. 重启应用\n' +
          '2. 重新安装应用\n' +
          '3. 联系技术支持'
      );
      app.quit();
      return;
    } else {
      // 开发环境：警告但继续运行
      console.warn('[Main] ⚠️ 后端未启动，请手动运行: python backend/server.py');
      const result = await dialog.showMessageBox({
        type: 'warning',
        title: '后端未启动',
        message: '后端服务未能自动启动',
        detail: '请在终端手动运行:\npython backend/server.py',
        buttons: ['继续', '退出']
      });
      if (result.response === 1) {
        app.quit();
        return;
      }
    }
  }

  // 步骤 5: 创建主窗口
  splashWindow?.updateMessage('正在加载界面...');
  createMainWindow();
}

// ============================================================================
//                              优雅退出
// ============================================================================

async function gracefulShutdown(): Promise<void> {
  if (isQuitting) return;
  isQuitting = true;

  console.log('[Main] 开始优雅退出流程...');

  // 关闭 MPV 播放器
  try {
    await cleanupMPV();
    console.log('[Main] MPV 已关闭');
  } catch (err) {
    console.error('[Main] MPV 关闭异常:', err);
  }

  // 关闭所有窗口
  const windows = BrowserWindow.getAllWindows();
  for (const win of windows) {
    if (!win.isDestroyed()) {
      win.close();
    }
  }

  // 优雅关闭后端
  if (backendManager) {
    try {
      await backendManager.gracefulStop();
    } catch (err) {
      console.error('[Main] 后端关闭异常:', err);
    }
    backendManager = null;
  }

  console.log('[Main] ✅ 优雅退出完成');
}

// ============================================================================
//                              应用生命周期
// ============================================================================

// 应用就绪
app.whenReady().then(async () => {
  // 设置 Content Security Policy
  // 支持 file:// 协议以直接访问本地媒体文件（提升性能）
  session.defaultSession.webRequest.onHeadersReceived((details, callback) => {
    callback({
      responseHeaders: {
        ...details.responseHeaders,
        'Content-Security-Policy': [
          "default-src 'self'; " +
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; " +
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; " +
            "style-src-elem 'self' 'unsafe-inline' https://fonts.googleapis.com; " +
            "img-src 'self' data: file: https: http://localhost:* http://127.0.0.1:*; " +
            "media-src 'self' file: http://localhost:* http://127.0.0.1:* https:; " +
            "font-src 'self' data: https://fonts.gstatic.com; " +
            "connect-src 'self' http://localhost:* http://127.0.0.1:* ws://localhost:* wss://localhost:* ws://127.0.0.1:* wss://127.0.0.1:* https://*.aliyuncs.com;"
        ]
      }
    });
  });

  // 设置应用名称
  app.setName('火山剧工坊');

  // 设置自定义菜单
  const template: Electron.MenuItemConstructorOptions[] = [
    {
      label: '文件',
      submenu: [{ role: 'quit', label: '退出' }]
    },
    {
      label: '编辑',
      submenu: [
        { role: 'undo', label: '撤销' },
        { role: 'redo', label: '重做' },
        { type: 'separator' },
        { role: 'cut', label: '剪切' },
        { role: 'copy', label: '复制' },
        { role: 'paste', label: '粘贴' },
        { role: 'selectAll', label: '全选' }
      ]
    },
    {
      label: '视图',
      submenu: [
        { role: 'reload', label: '刷新' },
        { role: 'forceReload', label: '强制刷新' },
        { role: 'toggleDevTools', label: '开发者工具' },
        { type: 'separator' },
        { role: 'resetZoom', label: '重置缩放' },
        { role: 'zoomIn', label: '放大' },
        { role: 'zoomOut', label: '缩小' },
        { type: 'separator' },
        { role: 'togglefullscreen', label: '全屏' }
      ]
    },
    {
      label: '窗口',
      submenu: [
        { role: 'minimize', label: '最小化' },
        { role: 'close', label: '关闭' }
      ]
    }
  ];

  const menu = Menu.buildFromTemplate(template);
  Menu.setApplicationMenu(menu);

  // 设置应用用户模型 ID (Windows)
  electronApp.setAppUserModelId('com.sutui.aimovie');

  // 设置 macOS Dock 图标
  if (process.platform === 'darwin' && app.dock) {
    const iconPath = getIconPath();
    const icon = nativeImage.createFromPath(iconPath);
    if (!icon.isEmpty()) {
      app.dock.setIcon(icon);
    }
  }

  // 开始优雅启动
  await gracefulStartup();

  // macOS: 点击 dock 图标时重新显示窗口
  app.on('activate', () => {
    if (mainWindow) {
      mainWindow.show();
    } else if (BrowserWindow.getAllWindows().length === 0) {
      createMainWindow();
    }
  });
});

// 所有窗口关闭
app.on('window-all-closed', () => {
  // 非 macOS: 关闭所有窗口时退出应用
  if (process.platform !== 'darwin') {
    app.quit();
  }
});

// 应用退出前 (可异步)
app.on('before-quit', async (event) => {
  if (!isQuitting) {
    event.preventDefault();
    await gracefulShutdown();
    app.quit();
  }
});

// 应用即将退出 (同步，最后的清理机会)
app.on('will-quit', () => {
  // 确保后端已关闭 (同步操作)
  backendManager?.stopSync();
});

// 强制退出信号处理
process.on('SIGTERM', async () => {
  console.log('[Main] 收到 SIGTERM 信号');
  await gracefulShutdown();
  process.exit(0);
});

process.on('SIGINT', async () => {
  console.log('[Main] 收到 SIGINT 信号');
  await gracefulShutdown();
  process.exit(0);
});

// ============================================================================
//                              IPC 处理器
// ============================================================================

// 文件操作
ipcMain.handle('file:openFolder', async () => {
  const result = await dialog.showOpenDialog({
    properties: ['openDirectory'],
    title: '选择项目文件夹'
  });

  if (result.canceled) {
    return null;
  }

  return result.filePaths[0];
});

ipcMain.handle('file:openFile', async (_, options?: Electron.OpenDialogOptions) => {
  const result = await dialog.showOpenDialog({
    properties: ['openFile'],
    filters: [
      { name: '文本文件', extensions: ['txt', 'md'] },
      { name: '所有文件', extensions: ['*'] }
    ],
    ...options
  });

  if (result.canceled) {
    return null;
  }

  return result.filePaths[0];
});

// 窗口操作
ipcMain.handle('window:minimize', (event) => {
  const window = BrowserWindow.fromWebContents(event.sender);
  window?.minimize();
});

ipcMain.handle('window:maximize', (event) => {
  const window = BrowserWindow.fromWebContents(event.sender);
  if (window?.isMaximized()) {
    window.unmaximize();
  } else {
    window?.maximize();
  }
});

ipcMain.handle('window:close', (event) => {
  const window = BrowserWindow.fromWebContents(event.sender);
  window?.close();
});

ipcMain.handle('window:isMaximized', (event) => {
  const window = BrowserWindow.fromWebContents(event.sender);
  return window?.isMaximized() ?? false;
});

// Shell 操作
ipcMain.handle('shell:openExternal', (_, url: string) => {
  shell.openExternal(url);
});

ipcMain.handle('shell:showItemInFolder', (_, path: string) => {
  shell.showItemInFolder(path);
});

// 获取应用路径
ipcMain.handle(
  'app:getPath',
  (_, name: 'home' | 'appData' | 'userData' | 'desktop' | 'documents') => {
    return app.getPath(name);
  }
);

// 获取应用安装路径
ipcMain.handle('app:getAppPath', () => {
  return app.getAppPath();
});

// 获取默认草稿储存路径
ipcMain.handle('app:getDefaultDraftsPath', () => {
  if (is.dev) {
    // 开发环境：使用项目根目录下的 drafts 文件夹
    const appPath = app.getAppPath(); // 返回 /xxx/novel_split/frontend
    return join(appPath, '..', 'drafts');
  } else {
    // 生产环境：使用系统应用数据目录
    return join(app.getPath('userData'), 'Drafts');
  }
});

// 检查是否为开发环境
ipcMain.handle('app:isDev', () => {
  return is.dev;
});

// 获取应用版本号
ipcMain.handle('app:getVersion', () => {
  return app.getVersion();
});

// 获取运行平台
ipcMain.handle('app:getPlatform', () => {
  return process.platform; // 'darwin' | 'win32' | 'linux'
});

// ============================================================================
//                              MPV 播放器 IPC
// ============================================================================

// 检查 MPV 是否可用
ipcMain.handle('mpv:check', async () => {
  const mpv = getMPVController();
  return mpv.checkMPV();
});

// 启动 MPV
ipcMain.handle('mpv:start', async () => {
  const mpv = getMPVController();
  return mpv.start();
});

// 停止 MPV
ipcMain.handle('mpv:stop', async () => {
  await cleanupMPV();
  return true;
});

// 加载文件
ipcMain.handle('mpv:loadFile', async (_, filePath: string) => {
  const mpv = getMPVController();
  await mpv.loadFile(filePath);
  return true;
});

// 加载时间轴
ipcMain.handle('mpv:loadTimeline', async (_, clips: TimelineClip[]) => {
  const mpv = getMPVController();
  await mpv.loadTimeline(clips);
  return true;
});

// 播放
ipcMain.handle('mpv:play', async () => {
  const mpv = getMPVController();
  await mpv.play();
  return true;
});

// 暂停
ipcMain.handle('mpv:pause', async () => {
  const mpv = getMPVController();
  await mpv.pause();
  return true;
});

// Seek
ipcMain.handle('mpv:seek', async (_, timeSeconds: number) => {
  const mpv = getMPVController();
  await mpv.seek(timeSeconds);
  return true;
});

// Seek 到时间轴位置（微秒）
ipcMain.handle('mpv:seekTimeline', async (_, timeMicros: number) => {
  const mpv = getMPVController();
  await mpv.seekToTimelineMicros(timeMicros);
  return true;
});

// 设置音量
ipcMain.handle('mpv:setVolume', async (_, volume: number) => {
  const mpv = getMPVController();
  await mpv.setVolume(volume);
  return true;
});

// 设置静音
ipcMain.handle('mpv:setMute', async (_, muted: boolean) => {
  const mpv = getMPVController();
  await mpv.setMute(muted);
  return true;
});

// 获取状态
ipcMain.handle('mpv:getState', () => {
  const mpv = getMPVController();
  return mpv.getState();
});

// ============================================================================
//                              代理视频 IPC
// ============================================================================

// 获取或创建代理
ipcMain.handle('proxy:getOrCreate', async (_, sourcePath: string, force?: boolean) => {
  const proxy = getProxyManager();
  return proxy.getOrCreateProxy(sourcePath, force);
});

// 批量生成代理
ipcMain.handle('proxy:batch', async (_, sourcePaths: string[]) => {
  const proxy = getProxyManager();
  const results = await proxy.generateBatch(sourcePaths);
  // 转换 Map 为对象
  const obj: Record<string, any> = {};
  results.forEach((v, k) => {
    obj[k] = v;
  });
  return obj;
});

// 获取代理状态
ipcMain.handle('proxy:status', async (_, sourcePath: string) => {
  const proxy = getProxyManager();
  return proxy.getProxyStatus(sourcePath);
});

// 获取缓存目录
ipcMain.handle('proxy:getCacheDir', () => {
  const proxy = getProxyManager();
  return proxy.getCacheDir();
});

// ============================================================================
//                              解复用器 IPC
// ============================================================================

// 获取视频元数据
ipcMain.handle('demuxer:getMetadata', async (_, filePath: string) => {
  const demuxer = getDemuxerService();
  return demuxer.getMetadata(filePath);
});

// 获取编解码器配置
ipcMain.handle('demuxer:getCodecConfig', async (_, filePath: string) => {
  const demuxer = getDemuxerService();
  return demuxer.getCodecConfig(filePath);
});

// 提取编码数据块
ipcMain.handle('demuxer:extractChunks', async (_, filePath: string, startTime: number, endTime: number, options?: { maxChunks?: number }) => {
  const demuxer = getDemuxerService();
  const chunks = await demuxer.extractChunks(filePath, startTime, endTime, options);
  // 转换 Uint8Array 为可序列化格式
  return chunks.map(chunk => ({
    type: chunk.type,
    timestamp: chunk.timestamp,
    duration: chunk.duration,
    data: Array.from(chunk.data), // 转为普通数组以便 IPC 传输
  }));
});

// 精确 seek
ipcMain.handle('demuxer:seekToTime', async (_, filePath: string, targetTime: number) => {
  const demuxer = getDemuxerService();
  const result = await demuxer.seekToTime(filePath, targetTime);
  return {
    keyframeTimestamp: result.keyframeTimestamp,
    chunks: result.chunks.map(chunk => ({
      type: chunk.type,
      timestamp: chunk.timestamp,
      duration: chunk.duration,
      data: Array.from(chunk.data),
    })),
  };
});
