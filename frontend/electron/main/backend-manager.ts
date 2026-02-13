/**
 * Python 后端进程管理器 (Sidecar 模式)
 *
 * 特性：
 * - 优雅启动：支持进度回调
 * - 优雅关闭：先发送 shutdown API，超时后强制关闭
 * - 健康检查：等待后端完全就绪
 */

import { spawn, ChildProcess, execSync } from 'child_process';
import { join } from 'path';
import { app } from 'electron';
import { existsSync, mkdirSync } from 'fs';

// ============================================================================
//                              类型定义
// ============================================================================

export interface BackendManagerConfig {
  port: number;
  host: string;
  /** 启动超时时间 (毫秒) */
  startupTimeout?: number;
  /** 关闭超时时间 (毫秒) */
  shutdownTimeout?: number;
}

export type StartupPhase = 'checking' | 'starting' | 'waiting' | 'ready' | 'failed';

export type StartupProgressCallback = (phase: StartupPhase, message: string) => void;

// ============================================================================
//                              后端管理器
// ============================================================================

export class BackendManager {
  private process: ChildProcess | null = null;
  private config: Required<BackendManagerConfig>;
  private isDev: boolean;
  private isShuttingDown: boolean = false;
  private isExternalBackend: boolean = false; // 标记后端是否由外部启动

  constructor(config: BackendManagerConfig) {
    this.config = {
      startupTimeout: 30000, // 30秒启动超时
      shutdownTimeout: 5000, // 5秒关闭超时
      ...config
    };
    this.isDev = !app.isPackaged;
  }

  // --------------------------------------------------------------------------
  //                              路径获取
  // --------------------------------------------------------------------------

  /**
   * 获取项目根目录 (frontend 目录)
   */
  private getFrontendRoot(): string {
    if (this.isDev) {
      // electron-vite 编译后的 main 入口在 out/main/index.js
      // __dirname 指向 out/main
      // 所以 frontend 根目录是 ../..
      return join(__dirname, '..', '..');
    }
    return app.getAppPath();
  }

  /**
   * 获取项目根目录 (novel_split 目录)
   */
  private getProjectRoot(): string {
    return join(this.getFrontendRoot(), '..');
  }

  /**
   * 获取 Python 可执行文件路径
   */
  private getExecutableInfo(): { command: string; args: string[] } {
    const isWindows = process.platform === 'win32';
    const executableName = isWindows ? 'ai-movie-backend.exe' : 'ai-movie-backend';

    if (this.isDev) {
      // 开发环境
      const frontendRoot = this.getFrontendRoot();
      const projectRoot = this.getProjectRoot();

      console.log('[BackendManager] frontendRoot:', frontendRoot);
      console.log('[BackendManager] projectRoot:', projectRoot);

      // 开发模式优先使用 .venv（可加载 .env 和最新代码）
      const pythonPath = isWindows
        ? join(projectRoot, '.venv', 'Scripts', 'python.exe')
        : join(projectRoot, '.venv', 'bin', 'python');

      if (existsSync(pythonPath)) {
        console.log('[BackendManager] 使用 .venv 开发环境');
        return {
          command: pythonPath,
          args: [join(projectRoot, 'backend', 'server.py')]
        };
      }

      // 其次检查 resources/python_dist 中的打包后端 (preview 模式)
      const packagedExecPath = join(frontendRoot, 'resources', 'python_dist', 'ai-movie-backend', executableName);
      console.log('[BackendManager] 检查打包后端:', packagedExecPath);

      if (existsSync(packagedExecPath)) {
        console.log('[BackendManager] 使用打包后端 (preview 模式)');
        return { command: packagedExecPath, args: [] };
      }

      // 最后使用系统 Python
      console.log('[BackendManager] 使用系统 Python');
      const systemPython = isWindows ? 'python' : 'python3';
      return {
        command: systemPython,
        args: [join(projectRoot, 'backend', 'server.py')]
      };
    } else {
      // 生产环境：使用 extraResources 中的打包产物
      const execPath = join(process.resourcesPath, 'ai-movie-backend', executableName);

      return { command: execPath, args: [] };
    }
  }

  /**
   * 获取 FFmpeg 目录路径
   */
  private getFFmpegDir(): string {
    if (this.isDev) {
      return join(this.getFrontendRoot(), 'resources', 'ffmpeg');
    }
    return join(process.resourcesPath, 'ffmpeg');
  }

  /**
   * 获取用户数据目录
   */
  private getUserDataDir(): string {
    return app.getPath('userData');
  }

  /**
   * 获取后端 API 地址
   */
  private getApiUrl(path: string): string {
    return `http://${this.config.host}:${this.config.port}${path}`;
  }

  // --------------------------------------------------------------------------
  //                              优雅启动
  // --------------------------------------------------------------------------

  /**
   * 检查后端是否已在运行
   */
  private async isBackendRunning(): Promise<boolean> {
    const healthUrl = this.getApiUrl('/api/health');
    try {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 2000);
      const response = await fetch(healthUrl, { signal: controller.signal });
      clearTimeout(timeout);
      return response.ok;
    } catch {
      return false;
    }
  }

  /**
   * 启动后端服务 (优雅启动)
   *
   * @param onProgress 进度回调函数
   * @returns 是否启动成功
   */
  async start(onProgress?: StartupProgressCallback): Promise<boolean> {
    const notify = (phase: StartupPhase, message: string) => {
      console.log(`[BackendManager] ${phase}: ${message}`);
      onProgress?.(phase, message);
    };

    // 阶段 1: 检查环境
    notify('checking', '正在检查环境...');

    // 开发环境：先检查后端是否已在运行（可能由 dev-with-backend.js 启动）
    if (this.isDev) {
      const alreadyRunning = await this.isBackendRunning();
      if (alreadyRunning) {
        console.log('[BackendManager] 后端已在运行（外部启动），跳过启动');
        this.isExternalBackend = true; // 标记为外部启动，退出时不关闭
        notify('ready', '后端服务已就绪（外部启动）');
        return true;
      }
    }

    const { command, args } = this.getExecutableInfo();

    console.log(`[BackendManager] 环境: ${this.isDev ? '开发' : '生产'}`);
    console.log(`[BackendManager] 启动命令: ${command} ${args.join(' ')}`);

    if (!existsSync(command)) {
      notify('failed', `可执行文件不存在: ${command}`);
      return false;
    }

    // 阶段 2: 启动进程
    notify('starting', '正在启动后端服务...');

    try {
      const userDataDir = this.getUserDataDir();
      const ffmpegDir = this.getFFmpegDir();

      // 确保数据目录存在
      const dataDir = join(userDataDir, 'data');
      const outputDir = join(userDataDir, 'output');

      mkdirSync(dataDir, { recursive: true });
      mkdirSync(outputDir, { recursive: true });

      this.process = spawn(command, args, {
        env: {
          ...process.env,
          PORT: String(this.config.port),
          HOST: this.config.host,
          DATA_DIR: dataDir,
          OUTPUT_DIR: outputDir,
          FFMPEG_DIR: ffmpegDir
        },
        stdio: ['ignore', 'pipe', 'pipe'],
        detached: false
      });

      // 监听输出
      this.process.stdout?.on('data', (data: Buffer) => {
        const output = data.toString().trim();
        console.log(`[Backend] ${output}`);
      });

      this.process.stderr?.on('data', (data: Buffer) => {
        const output = data.toString().trim();
        console.error(`[Backend] ${output}`);
      });

      this.process.on('error', (err) => {
        console.error('[BackendManager] 进程错误:', err);
      });

      this.process.on('close', (code, signal) => {
        if (!this.isShuttingDown) {
          console.warn(`[BackendManager] 进程意外退出: code=${code}, signal=${signal}`);
        } else {
          console.log(`[BackendManager] 进程已关闭: code=${code}, signal=${signal}`);
        }
        this.process = null;
      });
    } catch (err) {
      notify('failed', `启动异常: ${err}`);
      return false;
    }

    // 阶段 3: 等待就绪
    notify('waiting', '等待后端就绪...');

    try {
      await this.waitForReady();
      notify('ready', '后端服务已就绪');
      return true;
    } catch (err) {
      notify('failed', `后端启动超时: ${err}`);
      // 启动失败，清理进程
      this.forceKill();
      return false;
    }
  }

  /**
   * 等待后端就绪 (健康检查)
   */
  private async waitForReady(): Promise<void> {
    const startTime = Date.now();
    const healthUrl = this.getApiUrl('/api/health');
    const checkInterval = 300; // 300ms 检查一次

    while (Date.now() - startTime < this.config.startupTimeout) {
      // 检查进程是否还在运行
      if (!this.process) {
        throw new Error('进程已退出');
      }

      try {
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 2000);

        const response = await fetch(healthUrl, { signal: controller.signal });
        clearTimeout(timeout);

        if (response.ok) {
          return; // 后端已就绪
        }
      } catch {
        // 继续等待
      }

      await new Promise((r) => setTimeout(r, checkInterval));
    }

    throw new Error('启动超时');
  }

  // --------------------------------------------------------------------------
  //                              优雅关闭
  // --------------------------------------------------------------------------

  /**
   * 优雅关闭后端服务
   *
   * 流程：
   * 1. 发送 shutdown API 请求通知后端
   * 2. 等待后端确认关闭 (或进程退出)
   * 3. 超时后强制关闭
   *
   * @returns 是否成功关闭
   */
  async gracefulStop(): Promise<boolean> {
    // 如果是外部启动的后端，不负责关闭
    if (this.isExternalBackend) {
      console.log('[BackendManager] 后端由外部启动，不负责关闭');
      return true;
    }

    if (!this.process) {
      console.log('[BackendManager] 后端未运行，无需关闭');
      return true;
    }

    this.isShuttingDown = true;
    console.log('[BackendManager] 正在优雅关闭后端服务...');

    // 步骤 1: 发送 shutdown 请求
    const shutdownSuccess = await this.sendShutdownRequest();

    if (shutdownSuccess) {
      // 步骤 2: 等待进程退出
      const exited = await this.waitForExit(this.config.shutdownTimeout);

      if (exited) {
        console.log('[BackendManager] ✅ 后端已优雅关闭');
        return true;
      }
    }

    // 步骤 3: 超时，强制关闭
    console.warn('[BackendManager] 优雅关闭超时，强制终止进程...');
    this.forceKill();

    // 等待强制关闭完成
    await this.waitForExit(2000);

    console.log('[BackendManager] ✅ 后端已强制关闭');
    return true;
  }

  /**
   * 发送 shutdown 请求
   */
  private async sendShutdownRequest(): Promise<boolean> {
    try {
      const shutdownUrl = this.getApiUrl('/api/shutdown');

      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 3000);

      const response = await fetch(shutdownUrl, {
        method: 'POST',
        signal: controller.signal
      });

      clearTimeout(timeout);

      if (response.ok) {
        console.log('[BackendManager] shutdown 请求已发送');
        return true;
      }
    } catch {
      // shutdown API 可能不存在或已关闭，这是正常的
      console.log('[BackendManager] shutdown 请求失败 (可能后端已关闭)');
    }

    return false;
  }

  /**
   * 等待进程退出
   */
  private async waitForExit(timeout: number): Promise<boolean> {
    const startTime = Date.now();
    const checkInterval = 100;

    while (Date.now() - startTime < timeout) {
      if (!this.process) {
        return true; // 进程已退出
      }
      await new Promise((r) => setTimeout(r, checkInterval));
    }

    return false;
  }

  /**
   * 强制终止进程
   */
  private forceKill(): void {
    if (!this.process) return;

    const pid = this.process.pid;
    console.log(`[BackendManager] 强制终止进程 PID: ${pid}`);

    try {
      if (process.platform === 'win32') {
        // Windows: 使用 taskkill 终止进程树
        execSync(`taskkill /pid ${pid} /f /t`, { stdio: 'ignore' });
      } else {
        // Mac/Linux: 先 SIGTERM，再 SIGKILL
        this.process.kill('SIGTERM');

        // 如果 SIGTERM 不够，1秒后 SIGKILL
        setTimeout(() => {
          if (this.process) {
            this.process.kill('SIGKILL');
          }
        }, 1000);
      }
    } catch (err) {
      console.warn('[BackendManager] 强制终止失败:', err);
    }
  }

  /**
   * 同步停止 (用于 will-quit 事件)
   *
   * 注意：这是阻塞操作，仅在必要时使用
   */
  stopSync(): void {
    // 如果是外部启动的后端，不负责关闭
    if (this.isExternalBackend) return;
    if (!this.process) return;

    this.isShuttingDown = true;
    console.log('[BackendManager] 同步停止后端服务...');

    const pid = this.process.pid;

    try {
      if (process.platform === 'win32') {
        execSync(`taskkill /pid ${pid} /f /t`, { stdio: 'ignore' });
      } else {
        this.process.kill('SIGTERM');
      }
    } catch {
      // 忽略错误
    }

    this.process = null;
  }

  // --------------------------------------------------------------------------
  //                              状态查询
  // --------------------------------------------------------------------------

  /**
   * 检查后端是否运行中
   */
  isRunning(): boolean {
    return this.process !== null && !this.isShuttingDown;
  }

  /**
   * 获取后端进程 PID
   */
  getPid(): number | undefined {
    return this.process?.pid;
  }
}
