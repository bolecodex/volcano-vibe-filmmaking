# MPV 播放器集成指南

## 概述

本项目集成了 MPV 播放器用于专业级视频预览，提供：

- 硬件加速解码（VideoToolbox/NVDEC/VAAPI）
- 精确帧控制（< 50ms seek 响应）
- EDL 播放列表支持（无缝片段切换）
- 代理文件自动生成（优化大文件播放）

## 架构

```
┌─────────────────────────────────────────────────────────────────────┐
│  Electron 客户端                                                     │
│                                                                     │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────────────┐ │
│  │  React UI    │ IPC │  主进程      │ IPC │  MPV 子进程          │ │
│  │              │◄───►│              │◄───►│                      │ │
│  │  - 时间轴    │     │  - 文件管理  │     │  - 硬件解码          │ │
│  │  - 素材库    │     │  - FFmpeg    │     │  - GPU 渲染          │ │
│  │  - 控制面板  │     │  - MPV 控制  │     │  - 精确帧控制        │ │
│  └──────────────┘     └──────────────┘     └──────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
```

## 安装 MPV

### macOS

```bash
# 使用 Homebrew 安装
brew install mpv
```

### Windows

1. 从 [mpv.io](https://mpv.io/installation/) 下载 Windows 版本
2. 解压到 `frontend/resources/mpv/` 目录
3. 确保 `mpv.exe` 在该目录下

### Linux

```bash
# Ubuntu/Debian
sudo apt install mpv

# Fedora
sudo dnf install mpv

# Arch Linux
sudo pacman -S mpv
```

## 代理文件

### 工作原理

1. 导入素材时，后端自动生成代理文件
2. 代理文件参数：
   - 分辨率：1920x1080（最大）
   - 编码：H.264
   - 关键帧间隔：15 帧（约 0.5 秒）
   - 无 B 帧（便于精确 seek）
3. 预览时使用代理文件，导出时使用原文件

### 代理缓存

代理文件存储位置：
- 开发环境：`output/proxy_cache/`
- 生产环境：`%APPDATA%/速推AI/proxy_cache/`（Windows）或 `~/Library/Application Support/速推AI/proxy_cache/`（macOS）

清理缓存：
```bash
# 后端 API
POST /api/proxy/clear-cache?max_age_days=7
```

## 文件结构

```
frontend/
├── electron/
│   └── main/
│       ├── mpv-controller.ts    # MPV 控制器
│       └── proxy-manager.ts     # 代理文件管理
├── src/
│   └── pages/.../EditorTab/
│       ├── components/
│       │   └── MPVPreviewPanel.tsx  # MPV 预览面板
│       └── hooks/
│           └── useMPVPlayer.ts      # MPV Hook

backend/
├── api/
│   └── proxy.py                 # 代理 API
└── services/
    └── proxy_video_service.py   # 代理服务
```

## API 接口

### 后端 API

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/proxy/generate` | POST | 生成代理文件 |
| `/api/proxy/batch` | POST | 批量生成代理 |
| `/api/proxy/status` | GET | 获取代理状态 |
| `/api/proxy/clear-cache` | POST | 清理缓存 |
| `/api/proxy/cache-size` | GET | 获取缓存大小 |

### 前端 IPC

```typescript
// MPV 控制
window.electron.mpv.check()              // 检查可用性
window.electron.mpv.start()              // 启动
window.electron.mpv.loadTimeline(clips)  // 加载时间轴
window.electron.mpv.play()               // 播放
window.electron.mpv.pause()              // 暂停
window.electron.mpv.seek(seconds)        // 跳转
window.electron.mpv.setVolume(0-100)     // 音量
window.electron.mpv.setMute(boolean)     // 静音

// 代理管理
window.electron.proxy.getOrCreate(path)  // 获取/创建代理
window.electron.proxy.batch(paths)       // 批量生成
window.electron.proxy.status(path)       // 查询状态
```

## EDL 格式

MPV 使用 EDL（Edit Decision List）格式管理时间轴：

```
# mpv EDL v0
%0,5.0,/path/to/clip1_proxy.mp4
%0,3.5,/path/to/clip2_proxy.mp4
%1.5,4.0,/path/to/clip3_proxy.mp4
```

格式：`%开始时间,持续时间,文件路径`

## 降级策略

如果 MPV 不可用，系统自动降级到 HTML5 播放器：

1. 检查 `window.electron.mpv.check()`
2. 如果返回 `false`，使用 `PreviewPanel`（HTML5）
3. 如果返回 `true`，使用 `MPVPreviewPanel`（MPV）

## 打包配置

### 自动下载 MPV

项目已配置自动下载脚本，打包时会自动准备 MPV：

```bash
# 手动准备 MPV（可选，dist 命令会自动执行）
npm run prepare:mpv

# 打包（自动包含 MPV）
npm run dist:mac   # macOS
npm run dist:win   # Windows
```

### 脚本工作流程

```
npm run dist:mac
      ↓
npm run prepare:mpv  ←  自动下载/复制 MPV
      ↓
npm run build:py     ←  打包 Python 后端
      ↓
npm run build        ←  构建 Electron
      ↓
npm run package:mac  ←  打包应用
```

### package.json 配置

```json
{
  "scripts": {
    "prepare:mpv": "node scripts/download-mpv.js",
    "dist:mac": "npm run prepare:mpv && npm run build:py && npm run build && npm run package:mac"
  },
  "build": {
    "extraResources": [
      {
        "from": "resources/mpv",
        "to": "mpv",
        "filter": ["**/*"]
      }
    ]
  }
}
```

### 各平台 MPV 来源

| 平台 | 来源 | 大小 |
|------|------|------|
| macOS | Homebrew 或预编译包 | ~50MB |
| Windows | shinchiro 构建 | ~80MB |
| Linux | 系统包管理器 | 符号链接 |

## 故障排查

### MPV 未找到

1. 检查 MPV 是否已安装：`mpv --version`
2. 确保 MPV 在 PATH 中
3. 生产环境检查 `resources/mpv/` 目录

### 代理生成失败

1. 检查 FFmpeg 是否已安装
2. 检查源文件是否存在
3. 查看后端日志获取详细错误

### 播放卡顿

1. 确认使用的是代理文件而非原文件
2. 检查代理文件参数是否正确
3. 考虑降低代理分辨率

## 性能对比

| 指标 | HTML5 播放器 | MPV 播放器 |
|------|-------------|-----------|
| Seek 响应 | 200-500ms | < 50ms |
| 片段切换 | 有明显卡顿 | 无感知 |
| 4K 支持 | 有限 | 完全支持 |
| CPU 占用 | 较高 | 较低（硬件加速） |
