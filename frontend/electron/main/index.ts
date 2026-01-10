import { app, shell, BrowserWindow, dialog, ipcMain, session, nativeImage, Menu } from 'electron';
import { join } from 'path';
import { electronApp, is } from '@electron-toolkit/utils';

// 获取图标路径
function getIconPath(): string {
  if (is.dev) {
    return join(__dirname, '../../build/icon.png');
  }
  return join(__dirname, '../../build/icon.png');
}

function createWindow(): void {
  // 创建浏览器窗口
  const mainWindow = new BrowserWindow({
    width: 1400,
    height: 900,
    minWidth: 1000,
    minHeight: 700,
    show: false,
    autoHideMenuBar: true,
    title: 'AI影视',
    icon: getIconPath(),
    webPreferences: {
      preload: join(__dirname, '../preload/index.js'),
      sandbox: false,
      contextIsolation: true,
      nodeIntegration: false,
    },
    titleBarStyle: process.platform === 'darwin' ? 'hiddenInset' : 'default',
    backgroundColor: '#1a1a1e',
  });

  mainWindow.on('ready-to-show', () => {
    mainWindow.show();
    // 开发模式下自动打开 DevTools（已禁用）
    // if (is.dev) {
    //   mainWindow.webContents.openDevTools();
    // }
  });

  // 注册快捷键打开/关闭 DevTools
  mainWindow.webContents.on('before-input-event', (event, input) => {
    // Ctrl+Alt+I 打开 DevTools
    if (input.control && input.alt && input.key.toLowerCase() === 'i') {
      mainWindow.webContents.toggleDevTools();
      event.preventDefault();
    }
    // 拦截 Ctrl+R，只刷新页面，不打开 DevTools
    if (input.control && !input.shift && !input.alt && input.key.toLowerCase() === 'r') {
      mainWindow.webContents.reload();
      event.preventDefault();
    }
    // 禁用 Ctrl+Shift+I 打开 DevTools 的默认快捷键
    if (input.control && input.shift && input.key.toLowerCase() === 'i') {
      event.preventDefault();
    }
    // 禁用 F12 打开 DevTools
    if (input.key === 'F12') {
      event.preventDefault();
    }
  });

  mainWindow.webContents.setWindowOpenHandler((details) => {
    shell.openExternal(details.url);
    return { action: 'deny' };
  });

  // 加载应用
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

  // 监听页面加载事件
  mainWindow.webContents.on('did-fail-load', (_event, errorCode, errorDescription, validatedURL) => {
    console.error('Page failed to load:', {
      errorCode,
      errorDescription,
      validatedURL,
    });
  });

  mainWindow.webContents.on('did-finish-load', () => {
    console.log('Page finished loading');
  });
}

// 当 Electron 完成初始化并准备创建浏览器窗口时调用此方法
app.whenReady().then(() => {
  // 设置 Content Security Policy（必须在创建窗口之前设置）
  session.defaultSession.webRequest.onHeadersReceived((details, callback) => {
    callback({
      responseHeaders: {
        ...details.responseHeaders,
        'Content-Security-Policy': [
          "default-src 'self'; " +
          "script-src 'self' 'unsafe-inline' 'unsafe-eval'; " +
          "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; " +
          "style-src-elem 'self' 'unsafe-inline' https://fonts.googleapis.com; " +
          "img-src 'self' data: https: http://localhost:* http://127.0.0.1:*; " +
          "media-src 'self' http://localhost:* http://127.0.0.1:* https:; " +
          "font-src 'self' data: https://fonts.gstatic.com; " +
          "connect-src 'self' http://localhost:* http://127.0.0.1:* ws://localhost:* wss://localhost:* ws://127.0.0.1:* wss://127.0.0.1:*;"
        ],
      },
    });
  });

  // 设置应用名称
  app.setName('AI影视');

  // 设置自定义菜单，移除默认的 DevTools 快捷键
  const template: Electron.MenuItemConstructorOptions[] = [
    {
      label: '文件',
      submenu: [
        { role: 'quit', label: '退出' }
      ]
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

  // 默认情况下，macOS 应用在点击 dock 图标时会重新创建窗口
  app.on('activate', function () {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });

  // 创建窗口
  createWindow();

  app.on('window-all-closed', () => {
    if (process.platform !== 'darwin') {
      app.quit();
    }
  });
});

// ========== IPC 处理器 ==========

// 文件操作
ipcMain.handle('file:openFolder', async () => {
  const result = await dialog.showOpenDialog({
    properties: ['openDirectory'],
    title: '选择项目文件夹',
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
      { name: '所有文件', extensions: ['*'] },
    ],
    ...options,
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
ipcMain.handle('app:getPath', (_, name: 'home' | 'appData' | 'userData' | 'desktop' | 'documents') => {
  return app.getPath(name);
});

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

