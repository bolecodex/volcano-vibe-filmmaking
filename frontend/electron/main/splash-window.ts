/**
 * 启动画面窗口
 *
 * 在后端启动期间显示加载进度
 */

import { BrowserWindow } from 'electron';
import { is } from '@electron-toolkit/utils';

export class SplashWindow {
  private window: BrowserWindow | null = null;

  /**
   * 创建并显示启动画面
   */
  create(): void {
    this.window = new BrowserWindow({
      width: 400,
      height: 300,
      frame: false, // 无边框
      transparent: true, // 透明背景
      resizable: false,
      movable: false,
      center: true,
      alwaysOnTop: true,
      skipTaskbar: true, // 不显示在任务栏
      webPreferences: {
        nodeIntegration: false,
        contextIsolation: true
      }
    });

    // 加载启动画面 HTML (内联方式)
    this.window.loadURL(
      `data:text/html;charset=utf-8,${encodeURIComponent(this.getSplashHTML())}`
    );

    this.window.once('ready-to-show', () => {
      this.window?.show();
    });
  }

  /**
   * 更新启动进度消息
   */
  updateMessage(message: string): void {
    if (this.window && !this.window.isDestroyed()) {
      // 转义单引号
      const safeMessage = message.replace(/'/g, "\\'");
      this.window.webContents
        .executeJavaScript(`document.getElementById('message').textContent = '${safeMessage}';`)
        .catch(() => {});
    }
  }

  /**
   * 关闭启动画面
   */
  close(): void {
    if (this.window && !this.window.isDestroyed()) {
      this.window.close();
    }
    this.window = null;
  }

  /**
   * 获取启动画面 HTML
   */
  private getSplashHTML(): string {
    return `
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    
    body {
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
      height: 100vh;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      color: #fff;
      -webkit-app-region: drag;
      user-select: none;
      border-radius: 12px;
    }
    
    .logo {
      font-size: 48px;
      margin-bottom: 20px;
      animation: pulse 2s ease-in-out infinite;
    }
    
    @keyframes pulse {
      0%, 100% { transform: scale(1); opacity: 1; }
      50% { transform: scale(1.05); opacity: 0.8; }
    }
    
    .title {
      font-size: 24px;
      font-weight: 600;
      margin-bottom: 30px;
      background: linear-gradient(90deg, #e94560, #ff6b6b);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }
    
    .loader {
      width: 200px;
      height: 4px;
      background: rgba(255,255,255,0.1);
      border-radius: 2px;
      overflow: hidden;
      margin-bottom: 20px;
    }
    
    .loader-bar {
      height: 100%;
      width: 30%;
      background: linear-gradient(90deg, #e94560, #ff6b6b);
      border-radius: 2px;
      animation: loading 1.5s ease-in-out infinite;
    }
    
    @keyframes loading {
      0% { transform: translateX(-100%); }
      100% { transform: translateX(400%); }
    }
    
    #message {
      font-size: 14px;
      color: rgba(255,255,255,0.7);
      min-height: 20px;
    }
  </style>
</head>
<body>
  <div class="logo">🎬</div>
  <div class="title">AI影视</div>
  <div class="loader">
    <div class="loader-bar"></div>
  </div>
  <div id="message">正在启动...</div>
</body>
</html>
    `.trim();
  }
}
