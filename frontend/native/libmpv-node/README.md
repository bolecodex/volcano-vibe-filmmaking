# libmpv-node

Node.js N-API bindings for libmpv - 专业级视频播放。

## 功能特性

- 硬件加速视频解码
- 支持几乎所有视频格式
- 精确帧级控制
- 低延迟播放

## 安装

### 前置条件

#### macOS

```bash
# 使用 Homebrew 安装 mpv
brew install mpv
```

#### Windows

下载 mpv 开发包并解压到 `deps/mpv/` 目录：
- https://mpv.io/installation/

#### Linux

```bash
# Ubuntu/Debian
sudo apt install libmpv-dev

# Fedora
sudo dnf install mpv-devel
```

### 构建

```bash
cd frontend/native/libmpv-node
npm install
npm run rebuild
```

## 使用示例

```javascript
const { MPVPlayer, isAvailable } = require('libmpv-node');

// 检查是否可用
if (!isAvailable()) {
  console.error('libmpv not available');
  process.exit(1);
}

// 创建播放器
const player = new MPVPlayer();

// 初始化
player.initialize();

// 加载文件
player.loadFile('/path/to/video.mp4');

// 播放控制
player.play();
player.pause();
player.seek(10); // 跳转到 10 秒

// 获取状态
const state = player.getState();
console.log(state);
// { ready: true, isPlaying: true, currentTime: 10.5, duration: 120, volume: 100, muted: false }

// 事件轮询
player.startEventPolling((event) => {
  console.log('Event:', event.event_name);
  
  if (event.property) {
    console.log('Property changed:', event.property.name, '=', event.property.data);
  }
});

// 清理
player.stopEventPolling();
player.destroy();
```

## API

### MPVPlayer

#### 构造函数

```typescript
new MPVPlayer(options?: {
  vo?: string;      // 视频输出 (default: 'libmpv')
  hwdec?: string;   // 硬件解码 (default: 'auto')
  volume?: number;  // 初始音量 (0-100)
})
```

#### 方法

- `initialize(): boolean` - 初始化播放器
- `destroy(): void` - 销毁播放器
- `isInitialized(): boolean` - 检查是否已初始化
- `loadFile(path: string): boolean` - 加载视频文件
- `play(): boolean` - 开始播放
- `pause(): boolean` - 暂停播放
- `stop(): boolean` - 停止播放
- `seek(seconds: number, mode?: 'absolute' | 'relative'): boolean` - 跳转
- `getProperty(name: string): any` - 获取属性
- `setProperty(name: string, value: any): boolean` - 设置属性
- `setVolume(volume: number): boolean` - 设置音量 (0-100)
- `setMute(muted: boolean): boolean` - 设置静音
- `waitEvent(timeout?: number): MPVEvent | null` - 等待事件
- `getState(): MPVState` - 获取播放器状态

### 辅助函数

- `isAvailable(): boolean` - 检查 libmpv 是否可用
- `getVersion(): string` - 获取版本

## 注意事项

1. **渲染集成**：当前版本主要用于控制播放，视频渲染需要额外的平台特定代码。

2. **Electron 集成**：在 Electron 中使用时，需要在主进程中运行，并通过 IPC 与渲染进程通信。

3. **跨平台打包**：需要在每个目标平台上分别构建，或使用 `prebuild` 预编译。

## 许可证

MIT
