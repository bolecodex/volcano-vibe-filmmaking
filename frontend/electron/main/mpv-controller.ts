/**
 * MPV 播放器控制器
 *
 * 集成 MPV 播放器实现专业级视频预览：
 * - 硬件加速解码
 * - 精确帧控制
 * - EDL 播放列表支持
 * - IPC 通信控制
 *
 * MPV 通过 JSON IPC 协议控制，支持：
 * - 播放/暂停
 * - 精确 seek
 * - 时间同步
 * - 属性监听
 */

import { spawn, ChildProcess } from 'child_process';
import { createServer, Socket, Server } from 'net';
import { join } from 'path';
import { existsSync, writeFileSync, unlinkSync, mkdirSync } from 'fs';
import { app } from 'electron';
import { is } from '@electron-toolkit/utils';

// ============================================================================
//                              类型定义
// ============================================================================

export interface TimelineClip {
  id: string;
  assetId: string;
  assetType: 'image' | 'video';
  startTime: number; // 微秒
  duration: number; // 微秒
  sourceUrl: string;
  proxyUrl?: string; // 代理文件路径
}

export interface MPVState {
  isPlaying: boolean;
  currentTime: number; // 秒
  duration: number; // 秒
  volume: number;
  muted: boolean;
  ready: boolean;
}

export interface MPVEventCallback {
  onTimeUpdate?: (time: number) => void;
  onStateChange?: (state: Partial<MPVState>) => void;
  onError?: (error: string) => void;
  onClipChange?: (clipId: string) => void;
}

// ============================================================================
//                              常量
// ============================================================================

const MICROSECONDS_PER_SECOND = 1_000_000;
const IPC_SOCKET_NAME = 'mpv-socket';
const EDL_FILE_NAME = 'timeline.edl';

// ============================================================================
//                              MPV 控制器
// ============================================================================

export class MPVController {
  private process: ChildProcess | null = null;
  private socket: Socket | null = null;
  private server: Server | null = null;
  private socketPath: string;
  private edlPath: string;
  private tempDir: string;

  private state: MPVState = {
    isPlaying: false,
    currentTime: 0,
    duration: 0,
    volume: 100,
    muted: false,
    ready: false
  };

  private callbacks: MPVEventCallback = {};
  private requestId = 0;
  private pendingRequests: Map<number, { resolve: Function; reject: Function }> = new Map();
  private messageBuffer = '';

  // 当前时间轴
  private currentClips: TimelineClip[] = [];
  private currentClipIndex = -1;

  constructor() {
    // 设置临时目录
    if (is.dev) {
      this.tempDir = join(app.getAppPath(), '..', 'temp', 'mpv');
    } else {
      this.tempDir = join(app.getPath('userData'), 'temp', 'mpv');
    }

    // 确保目录存在
    if (!existsSync(this.tempDir)) {
      mkdirSync(this.tempDir, { recursive: true });
    }

    this.socketPath = join(this.tempDir, IPC_SOCKET_NAME);
    this.edlPath = join(this.tempDir, EDL_FILE_NAME);

    console.log('[MPV] 临时目录:', this.tempDir);
  }

  // ==========================================================================
  //                              初始化
  // ==========================================================================

  /**
   * 获取 MPV 可执行文件路径
   */
  private getMPVPath(): string {
    if (is.dev) {
      // 开发环境：使用系统 MPV
      return 'mpv';
    }

    // 生产环境：使用打包的 MPV
    const appPath = app.getAppPath();
    if (process.platform === 'darwin') {
      return join(appPath, '..', 'mpv', 'mpv');
    } else if (process.platform === 'win32') {
      return join(appPath, '..', 'mpv', 'mpv.exe');
    }
    return 'mpv';
  }

  /**
   * 检查 MPV 是否可用
   */
  async checkMPV(): Promise<boolean> {
    return new Promise((resolve) => {
      const mpvPath = this.getMPVPath();
      const proc = spawn(mpvPath, ['--version']);

      proc.on('error', () => {
        console.log('[MPV] MPV 不可用');
        resolve(false);
      });

      proc.on('close', (code) => {
        resolve(code === 0);
      });
    });
  }

  /**
   * 启动 MPV 进程
   */
  async start(windowId?: number): Promise<boolean> {
    if (this.process) {
      console.log('[MPV] 已经在运行');
      return true;
    }

    // 清理旧的 socket
    try {
      if (existsSync(this.socketPath)) {
        unlinkSync(this.socketPath);
      }
    } catch {
      // 忽略
    }

    const mpvPath = this.getMPVPath();
    console.log('[MPV] 启动路径:', mpvPath);

    // MPV 启动参数
    const args = [
      '--idle=yes', // 空闲模式，等待命令
      '--force-window=no', // 不创建窗口（由外部提供）
      '--keep-open=yes', // 播放完毕不退出
      '--hwdec=auto', // 硬件加速
      '--vo=libmpv', // 使用 libmpv 输出
      '--input-ipc-server=' + this.socketPath, // IPC socket
      '--msg-level=all=warn', // 日志级别
      '--cache=yes', // 启用缓存
      '--demuxer-max-bytes=50M', // 预读缓冲
      '--demuxer-readahead-secs=5', // 预读秒数
    ];

    // 如果提供了窗口 ID，嵌入到该窗口
    if (windowId) {
      if (process.platform === 'darwin') {
        args.push(`--wid=${windowId}`);
      } else if (process.platform === 'win32') {
        args.push(`--wid=${windowId}`);
      }
    }

    return new Promise((resolve) => {
      this.process = spawn(mpvPath, args, {
        stdio: ['pipe', 'pipe', 'pipe']
      });

      this.process.on('error', (err) => {
        console.error('[MPV] 启动失败:', err);
        this.process = null;
        resolve(false);
      });

      this.process.on('close', (code) => {
        console.log('[MPV] 进程退出:', code);
        this.process = null;
        this.state.ready = false;
      });

      this.process.stdout?.on('data', (data) => {
        console.log('[MPV stdout]', data.toString());
      });

      this.process.stderr?.on('data', (data) => {
        console.log('[MPV stderr]', data.toString());
      });

      // 等待 IPC socket 就绪
      this.waitForSocket().then((connected) => {
        if (connected) {
          this.state.ready = true;
          this.setupPropertyObservers();
        }
        resolve(connected);
      });
    });
  }

  /**
   * 等待 IPC socket 就绪
   */
  private async waitForSocket(timeout = 5000): Promise<boolean> {
    const startTime = Date.now();

    while (Date.now() - startTime < timeout) {
      if (await this.connectSocket()) {
        console.log('[MPV] Socket 连接成功');
        return true;
      }
      await new Promise((r) => setTimeout(r, 100));
    }

    console.error('[MPV] Socket 连接超时');
    return false;
  }

  /**
   * 连接到 MPV socket
   */
  private async connectSocket(): Promise<boolean> {
    if (!existsSync(this.socketPath)) {
      return false;
    }

    return new Promise((resolve) => {
      this.socket = new Socket();

      this.socket.on('connect', () => {
        console.log('[MPV] Socket 已连接');
        resolve(true);
      });

      this.socket.on('error', () => {
        this.socket = null;
        resolve(false);
      });

      this.socket.on('data', (data) => {
        this.handleSocketData(data);
      });

      this.socket.on('close', () => {
        console.log('[MPV] Socket 已关闭');
        this.socket = null;
      });

      this.socket.connect(this.socketPath);
    });
  }

  /**
   * 处理 socket 数据
   */
  private handleSocketData(data: Buffer): void {
    this.messageBuffer += data.toString();

    // 按行分割消息
    const lines = this.messageBuffer.split('\n');
    this.messageBuffer = lines.pop() || '';

    for (const line of lines) {
      if (!line.trim()) continue;

      try {
        const message = JSON.parse(line);
        this.handleMessage(message);
      } catch {
        console.warn('[MPV] 解析消息失败:', line);
      }
    }
  }

  /**
   * 处理 MPV 消息
   */
  private handleMessage(message: any): void {
    // 响应消息
    if ('request_id' in message) {
      const pending = this.pendingRequests.get(message.request_id);
      if (pending) {
        if (message.error === 'success') {
          pending.resolve(message.data);
        } else {
          pending.reject(new Error(message.error));
        }
        this.pendingRequests.delete(message.request_id);
      }
    }

    // 事件消息
    if (message.event) {
      this.handleEvent(message);
    }
  }

  /**
   * 处理 MPV 事件
   */
  private handleEvent(message: any): void {
    switch (message.event) {
      case 'property-change':
        this.handlePropertyChange(message.name, message.data);
        break;

      case 'playback-restart':
        console.log('[MPV] 播放重启');
        break;

      case 'end-file':
        console.log('[MPV] 文件结束:', message.reason);
        if (message.reason === 'eof') {
          // 播放结束，检查是否有下一个片段
          this.handleClipEnd();
        }
        break;

      case 'file-loaded':
        console.log('[MPV] 文件已加载');
        break;
    }
  }

  /**
   * 处理属性变化
   */
  private handlePropertyChange(name: string, value: any): void {
    switch (name) {
      case 'time-pos':
        if (typeof value === 'number') {
          this.state.currentTime = value;
          this.callbacks.onTimeUpdate?.(value);
        }
        break;

      case 'pause':
        this.state.isPlaying = !value;
        this.callbacks.onStateChange?.({ isPlaying: !value });
        break;

      case 'duration':
        if (typeof value === 'number') {
          this.state.duration = value;
          this.callbacks.onStateChange?.({ duration: value });
        }
        break;

      case 'volume':
        if (typeof value === 'number') {
          this.state.volume = value;
          this.callbacks.onStateChange?.({ volume: value });
        }
        break;

      case 'mute':
        this.state.muted = value;
        this.callbacks.onStateChange?.({ muted: value });
        break;
    }
  }

  /**
   * 设置属性监听
   */
  private async setupPropertyObservers(): Promise<void> {
    const properties = ['time-pos', 'pause', 'duration', 'volume', 'mute'];

    for (const prop of properties) {
      await this.sendCommand('observe_property', 1, prop);
    }
  }

  // ==========================================================================
  //                              命令发送
  // ==========================================================================

  /**
   * 发送命令到 MPV
   */
  private async sendCommand(command: string, ...args: any[]): Promise<any> {
    if (!this.socket) {
      throw new Error('MPV socket 未连接');
    }

    const requestId = ++this.requestId;

    const message = {
      command: [command, ...args],
      request_id: requestId
    };

    return new Promise((resolve, reject) => {
      this.pendingRequests.set(requestId, { resolve, reject });

      const timeout = setTimeout(() => {
        this.pendingRequests.delete(requestId);
        reject(new Error('命令超时'));
      }, 5000);

      this.socket!.write(JSON.stringify(message) + '\n', (err) => {
        if (err) {
          clearTimeout(timeout);
          this.pendingRequests.delete(requestId);
          reject(err);
        }
      });

      // 成功后清除超时
      const pending = this.pendingRequests.get(requestId);
      if (pending) {
        const originalResolve = pending.resolve;
        pending.resolve = (data: any) => {
          clearTimeout(timeout);
          originalResolve(data);
        };
      }
    });
  }

  /**
   * 设置属性
   */
  private async setProperty(name: string, value: any): Promise<void> {
    await this.sendCommand('set_property', name, value);
  }

  /**
   * 获取属性
   */
  private async getProperty(name: string): Promise<any> {
    return this.sendCommand('get_property', name);
  }

  // ==========================================================================
  //                              播放控制
  // ==========================================================================

  /**
   * 加载文件
   */
  async loadFile(filePath: string): Promise<void> {
    console.log('[MPV] 加载文件:', filePath);
    await this.sendCommand('loadfile', filePath);
  }

  /**
   * 加载 EDL 时间轴
   */
  async loadTimeline(clips: TimelineClip[]): Promise<void> {
    this.currentClips = clips;
    this.currentClipIndex = 0;

    // 生成 EDL 文件
    const edlContent = this.generateEDL(clips);
    writeFileSync(this.edlPath, edlContent);

    console.log('[MPV] 加载时间轴:', clips.length, '个片段');
    console.log('[MPV] EDL 内容:\n', edlContent);

    // 加载 EDL
    await this.loadFile('edl://' + this.edlPath);
  }

  /**
   * 生成 EDL 内容
   */
  private generateEDL(clips: TimelineClip[]): string {
    // EDL 格式: %开始时间,持续时间,文件路径
    // 参考: https://mpv.io/manual/master/#edl-files

    const lines: string[] = ['# mpv EDL v0'];

    for (const clip of clips) {
      if (clip.assetType !== 'video') {
        // 暂时跳过图片
        // TODO: 图片可以使用 --image-display-duration
        continue;
      }

      // 使用代理文件（如果有）
      const filePath = clip.proxyUrl || clip.sourceUrl;

      // 时间单位：秒
      const durationSec = clip.duration / MICROSECONDS_PER_SECOND;

      // EDL 行格式
      lines.push(`%0,${durationSec.toFixed(3)},${filePath}`);
    }

    return lines.join('\n');
  }

  /**
   * 播放
   */
  async play(): Promise<void> {
    await this.setProperty('pause', false);
  }

  /**
   * 暂停
   */
  async pause(): Promise<void> {
    await this.setProperty('pause', true);
  }

  /**
   * 切换播放/暂停
   */
  async togglePlay(): Promise<void> {
    const isPaused = await this.getProperty('pause');
    await this.setProperty('pause', !isPaused);
  }

  /**
   * 精确跳转
   */
  async seek(timeSeconds: number, mode: 'absolute' | 'relative' = 'absolute'): Promise<void> {
    console.log('[MPV] Seek:', timeSeconds, mode);

    if (mode === 'absolute') {
      await this.sendCommand('seek', timeSeconds, 'absolute');
    } else {
      await this.sendCommand('seek', timeSeconds, 'relative');
    }
  }

  /**
   * 跳转到时间轴位置（微秒）
   */
  async seekToTimelineMicros(timeMicros: number): Promise<void> {
    const timeSeconds = timeMicros / MICROSECONDS_PER_SECOND;
    await this.seek(timeSeconds);
  }

  /**
   * 设置音量
   */
  async setVolume(volume: number): Promise<void> {
    await this.setProperty('volume', Math.max(0, Math.min(100, volume)));
  }

  /**
   * 设置静音
   */
  async setMute(muted: boolean): Promise<void> {
    await this.setProperty('mute', muted);
  }

  /**
   * 处理片段结束
   */
  private handleClipEnd(): void {
    // EDL 模式下 MPV 会自动处理片段切换
    // 这里可以添加额外逻辑，如更新当前片段索引
  }

  // ==========================================================================
  //                              回调设置
  // ==========================================================================

  /**
   * 设置事件回调
   */
  setCallbacks(callbacks: MPVEventCallback): void {
    this.callbacks = callbacks;
  }

  /**
   * 获取当前状态
   */
  getState(): MPVState {
    return { ...this.state };
  }

  // ==========================================================================
  //                              清理
  // ==========================================================================

  /**
   * 停止 MPV
   */
  async stop(): Promise<void> {
    if (this.socket) {
      try {
        await this.sendCommand('quit');
      } catch {
        // 忽略
      }
      this.socket.destroy();
      this.socket = null;
    }

    if (this.process) {
      this.process.kill();
      this.process = null;
    }

    // 清理临时文件
    try {
      if (existsSync(this.socketPath)) {
        unlinkSync(this.socketPath);
      }
      if (existsSync(this.edlPath)) {
        unlinkSync(this.edlPath);
      }
    } catch {
      // 忽略
    }

    this.state.ready = false;
    console.log('[MPV] 已停止');
  }
}

// ============================================================================
//                              全局实例
// ============================================================================

let mpvController: MPVController | null = null;

export function getMPVController(): MPVController {
  if (!mpvController) {
    mpvController = new MPVController();
  }
  return mpvController;
}

export async function cleanupMPV(): Promise<void> {
  if (mpvController) {
    await mpvController.stop();
    mpvController = null;
  }
}
