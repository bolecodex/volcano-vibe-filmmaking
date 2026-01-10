# AI影视 桌面应用打包指南 (Sidecar 模式)

本文档详细说明如何将 AI影视项目打包成 Mac (.dmg) 和 Windows (.exe) 安装包。

## 1. 架构概述

本指南采用 **Sidecar（边车）模式** 构建桌面应用。

* **前端/主控**：Electron (Node.js + Chromium)，负责 UI 展示和系统交互。
* **后端/计算**：Python FastAPI，负责 AI Agent、媒体处理、数据库操作。
* **交付目标**：生成单一安装包（`.exe`, `.dmg`），**用户无需安装 Python 环境，无需配置环境变量，开箱即用。**

```
┌─────────────────────────────────────────────────────────────────────────┐
│                       AI影视 桌面应用 (Sidecar 模式)                      │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌───────────────────────┐         ┌───────────────────────────────┐   │
│  │    Electron 前端       │◄──────►│    Python FastAPI 后端         │   │
│  │    (UI + 系统交互)     │  HTTP   │    (AI Agent + 媒体处理)       │   │
│  │    electron-builder    │         │    PyInstaller --onedir        │   │
│  └───────────────────────┘         └───────────────────────────────┘   │
│           │                                    │                        │
│           ▼                                    ▼                        │
│  ┌───────────────────────────────────────────────────────────────────┐ │
│  │                    extraResources 目录                             │ │
│  │  ├── ai-movie-backend/     # Python 打包产物 (文件夹)               │ │
│  │  │   ├── ai-movie-backend  # 可执行文件                            │ │
│  │  │   ├── agents/           # Agent 模块                            │ │
│  │  │   ├── core/             # 核心配置                              │ │
│  │  │   └── _internal/        # PyInstaller 依赖                      │ │
│  │  └── ffmpeg/               # FFmpeg 二进制                         │ │
│  └───────────────────────────────────────────────────────────────────┘ │
│                                    │                                    │
│                                    ▼                                    │
│  ┌───────────────────────────────────────────────────────────────────┐ │
│  │            .dmg (Mac) / .exe (Windows) 安装包                      │ │
│  └───────────────────────────────────────────────────────────────────┘ │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### 目录结构约定

```text
novel_split/
├── frontend/                   # Electron 项目源码 (UI)
│   ├── electron/               # Electron 主进程代码
│   ├── src/                    # React 前端代码
│   ├── resources/              # 额外资源 (后端 + FFmpeg)
│   │   ├── python_dist/        # Python 打包产物
│   │   │   └── ai-movie-backend/
│   │   └── ffmpeg/             # FFmpeg 二进制
│   ├── package.json
│   └── ...
├── backend/                    # Python FastAPI 后端
│   ├── server.py               # 入口文件
│   ├── api/                    # API 路由
│   ├── services/               # 业务服务
│   └── db_tools/               # 数据库工具
├── agents/                     # AI Agent 模块
├── core/                       # 公共配置模块
├── data/                       # 配置文件
├── styles/                     # 风格配置
├── backend.spec                # PyInstaller 配置
└── release/                    # 最终打包产物输出目录
```

---

## 2. 前置要求

### 开发环境

- **Python**: 3.11+ (推荐 3.11.x)
- **Node.js**: 18+ (推荐 LTS 版本)
- **PDM**: Python 包管理器 (可选)
- **FFmpeg**: 视频处理依赖

### 打包工具

```bash
# Python 打包工具
pip install pyinstaller

# 全局安装 electron-builder (可选，项目已有依赖)
npm install -g electron-builder
```

---

## 3. Python 侧改造与打包

### 3.1 路径自适应 (关键)

在生产环境中，Python 是被打包在临时或受限目录下的。**严禁**使用相对路径（如 `./config.json`）。必须使用基于"执行文件位置"的绝对路径。

在 `backend/server.py` 中添加路径自适应代码：

```python
import sys
import os
from pathlib import Path

def get_base_path() -> Path:
    """
    获取资源基准路径，兼容开发环境和打包环境
    
    - 开发环境: 返回项目根目录
    - 打包环境: 返回可执行文件所在目录
    """
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包后的运行模式
        # sys.executable 指向 exe 文件所在目录
        return Path(sys.executable).parent
    else:
        # 开发环境普通 Python 运行模式
        return Path(__file__).parent.parent


def get_data_path() -> Path:
    """获取数据目录路径"""
    # 优先使用环境变量指定的路径
    if 'DATA_DIR' in os.environ:
        return Path(os.environ['DATA_DIR'])
    
    base = get_base_path()
    
    if getattr(sys, 'frozen', False):
        # 打包环境：数据放在用户目录
        # macOS: ~/Library/Application Support/AI影视
        # Windows: %APPDATA%\AI影视
        import platform
        if platform.system() == 'Darwin':
            return Path.home() / 'Library' / 'Application Support' / 'AI影视'
        elif platform.system() == 'Windows':
            return Path(os.environ.get('APPDATA', '')) / 'AI影视'
        else:
            return Path.home() / '.ai-movie'
    else:
        # 开发环境：使用项目下的 data 目录
        return base / 'data'


def get_output_path() -> Path:
    """获取输出目录路径"""
    if 'OUTPUT_DIR' in os.environ:
        return Path(os.environ['OUTPUT_DIR'])
    
    if getattr(sys, 'frozen', False):
        return get_data_path() / 'output'
    else:
        return get_base_path() / 'output'


# 使用示例
BASE_DIR = get_base_path()
DATA_DIR = get_data_path()
OUTPUT_DIR = get_output_path()

# 配置文件路径
LLM_CONFIG_PATH = DATA_DIR / 'llm_config.json'
PROJECT_DB_PATH = DATA_DIR / 'project.db'
```

### 3.2 修改 backend/server.py 入口

在 `backend/server.py` 开头添加路径初始化：

```python
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI影视 后端服务入口
"""

import sys
import os
from pathlib import Path

# ============================================================================
#                           路径自适应配置
# ============================================================================

def get_base_path() -> Path:
    """获取资源基准路径"""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent
    else:
        return Path(__file__).parent.parent


# 在打包环境下，确保能找到项目模块
BASE_PATH = get_base_path()
if getattr(sys, 'frozen', False):
    # PyInstaller 打包后，模块在 _internal 目录下
    # 但我们通过 datas 复制的模块在可执行文件同级目录
    sys.path.insert(0, str(BASE_PATH))
else:
    # 开发环境
    sys.path.insert(0, str(BASE_PATH))

# ============================================================================
#                           正常导入
# ============================================================================

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# ... 其余导入和代码 ...
```

### 3.3 创建 PyInstaller 配置文件

在项目根目录创建 `backend.spec`：

```python
# -*- mode: python ; coding: utf-8 -*-
"""
AI影视 后端 PyInstaller 配置

使用 --onedir 模式，生成文件夹而非单文件：
- 启动速度更快
- 更容易调试
- 资源文件直接可见
"""

import sys
from pathlib import Path

block_cipher = None

# 项目根目录
ROOT_DIR = Path(SPECPATH)

# ============================================================================
#                           收集项目模块
# ============================================================================
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

# 收集各模块的所有子模块（用于 hiddenimports）
agents_imports = collect_submodules('agents')
core_imports = collect_submodules('core')
backend_imports = collect_submodules('backend')

# ============================================================================
#                           数据文件配置
# ============================================================================
datas = [
    # 配置文件
    (str(ROOT_DIR / 'data' / 'llm_config.json'), 'data'),
    (str(ROOT_DIR / 'styles'), 'styles'),
    
    # 项目源代码模块 (作为数据文件复制)
    (str(ROOT_DIR / 'agents'), 'agents'),
    (str(ROOT_DIR / 'core'), 'core'),
    (str(ROOT_DIR / 'backend'), 'backend'),
]

# ============================================================================
#                           隐藏导入
# ============================================================================
hiddenimports = [
    # FastAPI / Uvicorn
    'uvicorn.logging',
    'uvicorn.loops',
    'uvicorn.loops.auto',
    'uvicorn.protocols',
    'uvicorn.protocols.http',
    'uvicorn.protocols.http.auto',
    'uvicorn.protocols.websockets',
    'uvicorn.protocols.websockets.auto',
    'uvicorn.lifespan',
    'uvicorn.lifespan.on',
    
    # Pydantic
    'pydantic',
    'pydantic_core',
    
    # LangChain 相关
    'langchain',
    'langchain_openai',
    'langchain_core',
    'langchain_community',
    'langgraph',
    'langgraph.graph',
    'langgraph.prebuilt',
    'langgraph_checkpoint_sqlite',
    
    # DeepAgents
    'deepagents',
    
    # 其他依赖
    'aiofiles',
    'orjson',
    'sse_starlette',
    'httpx',
    'json_repair',
    
    # 媒体处理
    'PIL',
    'PIL.Image',
    'moviepy',
    'moviepy.editor',
    'mutagen',
    
    # 网络/存储
    'oss2',
    'tos',
    'replicate',
    'aiohttp',
    
    # 加密
    'cryptography',
]

# 合并自动收集的模块
hiddenimports.extend(agents_imports)
hiddenimports.extend(core_imports)
hiddenimports.extend(backend_imports)
hiddenimports = list(set(hiddenimports))  # 去重

# ============================================================================
#                           分析配置
# ============================================================================
a = Analysis(
    ['backend/server.py'],
    pathex=[str(ROOT_DIR)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter',
        'matplotlib',
        'scipy',
        'numpy.testing',
        'pytest',
        'setuptools',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# ============================================================================
#                           生成可执行文件
# ============================================================================
exe = EXE(
    pyz,
    a.scripts,
    [],  # 注意：onedir 模式下这里为空
    exclude_binaries=True,  # onedir 模式
    name='ai-movie-backend',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,  # 无控制台窗口 (--windowed)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

# ============================================================================
#                           收集到文件夹 (--onedir)
# ============================================================================
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='ai-movie-backend',
)

# macOS App Bundle (可选)
if sys.platform == 'darwin':
    app = BUNDLE(
        coll,
        name='ai-movie-backend.app',
        icon=None,
        bundle_identifier='com.sutui.aimovie.backend',
    )
```

**关键配置说明：**

| 配置项 | 说明 |
|--------|------|
| `exclude_binaries=True` | 启用 `--onedir` 模式 |
| `COLLECT(...)` | 收集所有文件到文件夹 |
| `console=False` | `--windowed` 模式，无控制台窗口 |
| `datas` | 复制项目模块和配置文件 |

### 3.4 执行打包

```bash
# 确保在项目根目录
cd /path/to/novel_split

# 激活虚拟环境
source .venv/bin/activate  # 或 pdm shell

# 安装 PyInstaller
pip install pyinstaller

# 执行打包，直接输出到 frontend/resources
pyinstaller --noconfirm --clean \
  --distpath "frontend/resources/python_dist" \
  --workpath "build/pyinstaller" \
  backend.spec
```

**打包结果：**

```
frontend/resources/python_dist/
└── ai-movie-backend/
    ├── ai-movie-backend           # 可执行文件 (Mac/Linux)
    ├── ai-movie-backend.exe       # 可执行文件 (Windows)
    ├── _internal/                 # PyInstaller 运行时依赖
    ├── agents/                    # Agent 模块
    ├── backend/                   # 后端模块
    ├── core/                      # 核心模块
    ├── data/                      # 配置文件
    └── styles/                    # 风格配置
```

### 3.5 验证打包结果

打包完成后，**必须先独立测试**后端能否正常运行：

```bash
# macOS/Linux
./frontend/resources/python_dist/ai-movie-backend/ai-movie-backend

# Windows
.\frontend\resources\python_dist\ai-movie-backend\ai-movie-backend.exe
```

如果启动成功，你会看到：

```
🚀 Novel-to-Anime Backend 启动中...
   工作目录: /path/to/ai-movie-backend
   Python 版本: 3.11.x
   FFmpeg: /path/to/ffmpeg

╔══════════════════════════════════════════════════════════════╗
║           Novel-to-Anime Backend Server                      ║
║  地址: http://127.0.0.1:8765
║  文档: http://127.0.0.1:8765/docs
╚══════════════════════════════════════════════════════════════╝
```

验证 API：

```bash
# 健康检查
curl http://127.0.0.1:8765/api/health

# 期望输出
{"status":"ok","timestamp":"...","version":"1.0.0"}
```

---

## 4. Electron 侧配置

### 4.1 配置 extraResources

修改 `frontend/package.json`，将 Python 打包产物和 FFmpeg 包含进安装包：

```json
{
  "name": "ai-movie",
  "version": "1.0.0",
  "description": "AI影视 - 智能创作工具",
  "productName": "AI影视",
  "author": {
    "name": "Your Name",
    "email": "your@email.com"
  },
  "main": "out/main/index.js",
  "build": {
    "appId": "com.sutui.aimovie",
    "productName": "AI影视",
    "artifactName": "${productName}-${version}-${platform}-${arch}.${ext}",
    "directories": {
      "buildResources": "build",
      "output": "../release"
    },
    "files": [
      "out/**/*",
      "!out/main/*.map",
      "!out/preload/*.map"
    ],
    "extraResources": [
      {
        "from": "resources/python_dist/ai-movie-backend",
        "to": "ai-movie-backend",
        "filter": ["**/*"]
      },
      {
        "from": "resources/ffmpeg",
        "to": "ffmpeg",
        "filter": ["**/*"]
      }
    ],
    "mac": {
      "category": "public.app-category.productivity",
      "icon": "build/icon.icns",
      "hardenedRuntime": true,
      "gatekeeperAssess": false,
      "entitlements": "build/entitlements.mac.plist",
      "entitlementsInherit": "build/entitlements.mac.plist",
      "target": [
        {
          "target": "dmg",
          "arch": ["x64", "arm64"]
        }
      ]
    },
    "dmg": {
      "contents": [
        { "x": 130, "y": 220 },
        { "x": 410, "y": 220, "type": "link", "path": "/Applications" }
      ],
      "window": { "width": 540, "height": 380 }
    },
    "win": {
      "target": [
        { "target": "nsis", "arch": ["x64"] }
      ],
      "icon": "build/icon.ico"
    },
    "nsis": {
      "oneClick": false,
      "allowToChangeInstallationDirectory": true,
      "installerIcon": "build/icon.ico",
      "createDesktopShortcut": true,
      "createStartMenuShortcut": true,
      "shortcutName": "AI影视"
    },
    "linux": {
      "target": ["AppImage", "deb"],
      "icon": "build/icon.png",
      "category": "Utility"
    },
    "afterPack": "./scripts/afterPack.js",
    "publish": null
  },
  "scripts": {
    "dev": "electron-vite dev",
    "build": "electron-vite build",
    "preview": "electron-vite preview",
    "build:py": "cd .. && pyinstaller --noconfirm --clean --distpath frontend/resources/python_dist --workpath build/pyinstaller backend.spec",
    "package": "electron-builder",
    "package:mac": "electron-builder --mac",
    "package:win": "electron-builder --win",
    "dist": "npm run build:py && npm run build && npm run package",
    "dist:mac": "npm run build:py && npm run build && npm run package:mac",
    "dist:win": "npm run build:py && npm run build && npm run package:win"
  }
}
```

**配置说明：**

| 配置项 | 说明 |
|--------|------|
| `extraResources.from` | 源路径（打包前的位置） |
| `extraResources.to` | 目标路径（安装包内 resources 下的子目录） |
| `afterPack` | 打包后钩子，用于修复权限问题 |

### 4.2 创建 afterPack 钩子 (修复权限)

创建 `frontend/scripts/afterPack.js`：

```javascript
/**
 * electron-builder afterPack 钩子
 * 
 * 修复 Mac/Linux 下 Python 可执行文件的权限问题
 */

const fs = require('fs');
const path = require('path');

exports.default = async function(context) {
  const { appOutDir, electronPlatformName } = context;
  
  console.log(`[afterPack] 平台: ${electronPlatformName}`);
  console.log(`[afterPack] 输出目录: ${appOutDir}`);
  
  if (electronPlatformName === 'darwin') {
    // macOS: 修复 .app 包内的权限
    const appName = context.packager.appInfo.productFilename;
    const resourcesPath = path.join(
      appOutDir, 
      `${appName}.app`, 
      'Contents', 
      'Resources'
    );
    
    fixPermissions(resourcesPath);
    
  } else if (electronPlatformName === 'linux') {
    // Linux: 修复 resources 目录内的权限
    const resourcesPath = path.join(appOutDir, 'resources');
    fixPermissions(resourcesPath);
  }
  // Windows 不需要修复权限
};


function fixPermissions(resourcesPath) {
  // 修复 Python 后端可执行文件
  const pyExecutables = [
    path.join(resourcesPath, 'ai-movie-backend', 'ai-movie-backend'),
  ];
  
  // 修复 FFmpeg 可执行文件
  const ffmpegExecutables = [
    path.join(resourcesPath, 'ffmpeg', 'ffmpeg-darwin'),
    path.join(resourcesPath, 'ffmpeg', 'ffprobe-darwin'),
    path.join(resourcesPath, 'ffmpeg', 'ffmpeg-linux'),
    path.join(resourcesPath, 'ffmpeg', 'ffprobe-linux'),
  ];
  
  const allExecutables = [...pyExecutables, ...ffmpegExecutables];
  
  for (const execPath of allExecutables) {
    if (fs.existsSync(execPath)) {
      try {
        fs.chmodSync(execPath, '755');
        console.log(`[afterPack] 已修复权限: ${execPath}`);
      } catch (err) {
        console.warn(`[afterPack] 修复权限失败: ${execPath}`, err.message);
      }
    }
  }
}
```

### 4.3 创建 macOS 授权文件

创建 `frontend/build/entitlements.mac.plist`：

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>com.apple.security.cs.allow-jit</key>
    <true/>
    <key>com.apple.security.cs.allow-unsigned-executable-memory</key>
    <true/>
    <key>com.apple.security.cs.disable-library-validation</key>
    <true/>
    <key>com.apple.security.network.client</key>
    <true/>
    <key>com.apple.security.network.server</key>
    <true/>
    <key>com.apple.security.files.user-selected.read-write</key>
    <true/>
</dict>
</plist>
```

---

## 5. 主进程生命周期管理 (优雅启动与退出)

本节实现优雅的应用启动和退出流程：

- **优雅启动**：显示启动画面 → 启动后端 → 等待就绪 → 显示主窗口
- **优雅退出**：通知后端关闭 → 等待确认 → 超时强制关闭 → 清理进程

### 5.1 创建后端管理器

创建 `frontend/electron/main/backend-manager.ts`：

```typescript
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

export type StartupPhase = 
  | 'checking'      // 检查环境
  | 'starting'      // 启动进程
  | 'waiting'       // 等待就绪
  | 'ready'         // 已就绪
  | 'failed';       // 启动失败

export type StartupProgressCallback = (phase: StartupPhase, message: string) => void;

// ============================================================================
//                              后端管理器
// ============================================================================

export class BackendManager {
  private process: ChildProcess | null = null;
  private config: Required<BackendManagerConfig>;
  private isDev: boolean;
  private isShuttingDown: boolean = false;
  
  constructor(config: BackendManagerConfig) {
    this.config = {
      startupTimeout: 30000,  // 30秒启动超时
      shutdownTimeout: 5000,  // 5秒关闭超时
      ...config,
    };
    this.isDev = !app.isPackaged;
  }
  
  // --------------------------------------------------------------------------
  //                              路径获取
  // --------------------------------------------------------------------------
  
  /**
   * 获取 Python 可执行文件路径
   */
  private getExecutableInfo(): { command: string; args: string[] } {
    const isWindows = process.platform === 'win32';
    const executableName = isWindows ? 'ai-movie-backend.exe' : 'ai-movie-backend';
    
    if (this.isDev) {
      // 开发环境：使用本地 Python 解释器运行源码
      const projectRoot = join(app.getAppPath(), '..');
      const pythonPath = isWindows 
        ? join(projectRoot, '.venv', 'Scripts', 'python.exe')
        : join(projectRoot, '.venv', 'bin', 'python');
      
      return {
        command: pythonPath,
        args: [join(projectRoot, 'backend', 'server.py')]
      };
    } else {
      // 生产环境：使用 extraResources 中的打包产物
      const execPath = join(
        process.resourcesPath, 
        'ai-movie-backend', 
        executableName
      );
      
      return { command: execPath, args: [] };
    }
  }
  
  /**
   * 获取 FFmpeg 目录路径
   */
  private getFFmpegDir(): string {
    if (this.isDev) {
      return join(app.getAppPath(), 'resources', 'ffmpeg');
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
          FFMPEG_DIR: ffmpegDir,
        },
        stdio: ['ignore', 'pipe', 'pipe'],
        detached: false,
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
        signal: controller.signal,
      });
      
      clearTimeout(timeout);
      
      if (response.ok) {
        console.log('[BackendManager] shutdown 请求已发送');
        return true;
      }
    } catch (err) {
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
```

### 5.2 创建启动画面组件

创建 `frontend/electron/main/splash-window.ts`：

```typescript
/**
 * 启动画面窗口
 * 
 * 在后端启动期间显示加载进度
 */

import { BrowserWindow } from 'electron';
import { join } from 'path';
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
      frame: false,           // 无边框
      transparent: true,      // 透明背景
      resizable: false,
      movable: false,
      center: true,
      alwaysOnTop: true,
      skipTaskbar: true,      // 不显示在任务栏
      webPreferences: {
        nodeIntegration: false,
        contextIsolation: true,
      },
    });
    
    // 加载启动画面 HTML
    if (is.dev) {
      // 开发环境：使用内联 HTML
      this.window.loadURL(`data:text/html;charset=utf-8,${encodeURIComponent(this.getSplashHTML())}`);
    } else {
      // 生产环境：加载打包的 splash.html
      const splashPath = join(__dirname, '../renderer/splash.html');
      this.window.loadFile(splashPath).catch(() => {
        // 如果 splash.html 不存在，使用内联 HTML
        this.window?.loadURL(`data:text/html;charset=utf-8,${encodeURIComponent(this.getSplashHTML())}`);
      });
    }
    
    this.window.once('ready-to-show', () => {
      this.window?.show();
    });
  }
  
  /**
   * 更新启动进度消息
   */
  updateMessage(message: string): void {
    if (this.window && !this.window.isDestroyed()) {
      this.window.webContents.executeJavaScript(
        `document.getElementById('message').textContent = '${message}';`
      ).catch(() => {});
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
```

### 5.3 更新主进程入口 (优雅启动与退出)

修改 `frontend/electron/main/index.ts`：

```typescript
/**
 * Electron 主进程入口
 * 
 * 实现优雅启动与退出流程
 */

import { app, shell, BrowserWindow, dialog } from 'electron';
import { join } from 'path';
import { electronApp, is } from '@electron-toolkit/utils';
import { BackendManager, StartupPhase } from './backend-manager';
import { SplashWindow } from './splash-window';

// ============================================================================
//                              配置
// ============================================================================

const BACKEND_PORT = 8765;
const BACKEND_HOST = '127.0.0.1';

// ============================================================================
//                              全局状态
// ============================================================================

let backendManager: BackendManager | null = null;
let mainWindow: BrowserWindow | null = null;
let splashWindow: SplashWindow | null = null;
let isQuitting = false;

// ============================================================================
//                              窗口创建
// ============================================================================

function createMainWindow(): void {
  mainWindow = new BrowserWindow({
    width: 1400,
    height: 900,
    minWidth: 1024,
    minHeight: 768,
    show: false,  // 先隐藏，等后端就绪后再显示
    autoHideMenuBar: true,
    titleBarStyle: 'hiddenInset',  // macOS 隐藏标题栏
    webPreferences: {
      preload: join(__dirname, '../preload/index.js'),
      sandbox: false,
      contextIsolation: true,
      nodeIntegration: false,
    },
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

  // 加载页面
  if (is.dev && process.env['ELECTRON_RENDERER_URL']) {
    mainWindow.loadURL(process.env['ELECTRON_RENDERER_URL']);
  } else {
    mainWindow.loadFile(join(__dirname, '../renderer/index.html'));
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
    shutdownTimeout: 5000,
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
      dialog.showMessageBox({
        type: 'warning',
        title: '后端未启动',
        message: '后端服务未能自动启动',
        detail: '请在终端手动运行:\npython backend/server.py',
        buttons: ['继续', '退出'],
      }).then((result) => {
        if (result.response === 1) {
          app.quit();
          return;
        }
        createMainWindow();
      });
      return;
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
  // 设置应用用户模型 ID (Windows)
  electronApp.setAppUserModelId('com.sutui.aimovie');
  
  // 开发环境: 监听快捷键切换开发者工具
  if (is.dev) {
    app.on('browser-window-created', (_, window) => {
      window.webContents.on('before-input-event', (event, input) => {
        if (input.control && input.shift && input.key.toLowerCase() === 'i') {
          window.webContents.toggleDevTools();
          event.preventDefault();
        }
      });
    });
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
```

### 5.4 后端 shutdown API (可选)

为了实现优雅关闭，建议在 Python 后端添加 `/api/shutdown` 端点：

```python
# backend/api/system.py

from fastapi import APIRouter
import asyncio
import os
import signal

router = APIRouter(prefix="/api", tags=["system"])

# 关闭标志
shutdown_event = asyncio.Event()


@router.post("/shutdown")
async def shutdown():
    """
    优雅关闭后端服务
    
    前端调用此接口通知后端准备关闭，后端会：
    1. 停止接受新请求
    2. 等待当前任务完成
    3. 关闭数据库连接
    4. 退出进程
    """
    async def delayed_shutdown():
        # 给一点时间返回响应
        await asyncio.sleep(0.5)
        # 发送关闭信号
        os.kill(os.getpid(), signal.SIGTERM)
    
    asyncio.create_task(delayed_shutdown())
    
    return {"status": "shutting_down", "message": "服务即将关闭"}


@router.get("/health")
async def health():
    """健康检查"""
    return {"status": "ok"}
```

在 `backend/server.py` 中注册路由：

```python
from backend.api.system import router as system_router

app.include_router(system_router)
```

---

## 6. FFmpeg 集成

### 6.1 下载 FFmpeg 静态二进制

创建 `scripts/download_ffmpeg.py`：

```python
#!/usr/bin/env python3
"""
下载 FFmpeg 静态二进制文件

使用方式:
    python scripts/download_ffmpeg.py
    python scripts/download_ffmpeg.py --platform mac
    python scripts/download_ffmpeg.py --platform win
"""

import argparse
import os
import platform
import shutil
import urllib.request
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).parent.parent
FFMPEG_DIR = ROOT_DIR / 'frontend' / 'resources' / 'ffmpeg'

FFMPEG_URLS = {
    'mac': {
        'ffmpeg': 'https://evermeet.cx/ffmpeg/getrelease/ffmpeg/zip',
        'ffprobe': 'https://evermeet.cx/ffmpeg/getrelease/ffprobe/zip',
    },
    'win': {
        'bundle': 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip'
    }
}


def download_file(url: str, dest: Path) -> bool:
    print(f"  下载: {url}")
    try:
        urllib.request.urlretrieve(url, dest)
        return True
    except Exception as e:
        print(f"  ❌ 下载失败: {e}")
        return False


def download_mac():
    print("\n🍎 下载 macOS FFmpeg...")
    temp_dir = FFMPEG_DIR / 'temp'
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    for name in ['ffmpeg', 'ffprobe']:
        zip_file = temp_dir / f'{name}.zip'
        if download_file(FFMPEG_URLS['mac'][name], zip_file):
            with zipfile.ZipFile(zip_file, 'r') as z:
                z.extractall(temp_dir)
            
            for f in temp_dir.glob(f'**/{name}'):
                if f.is_file():
                    dest = FFMPEG_DIR / f'{name}-darwin'
                    shutil.move(str(f), dest)
                    os.chmod(dest, 0o755)
                    print(f"  ✅ {name} -> {dest}")
                    break
    
    shutil.rmtree(temp_dir, ignore_errors=True)


def download_win():
    print("\n🪟 下载 Windows FFmpeg...")
    temp_dir = FFMPEG_DIR / 'temp'
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    zip_file = temp_dir / 'ffmpeg-win.zip'
    if download_file(FFMPEG_URLS['win']['bundle'], zip_file):
        with zipfile.ZipFile(zip_file, 'r') as z:
            z.extractall(temp_dir)
        
        for bin_dir in temp_dir.glob('**/bin'):
            for name in ['ffmpeg', 'ffprobe']:
                src = bin_dir / f'{name}.exe'
                if src.exists():
                    dest = FFMPEG_DIR / f'{name}-win.exe'
                    shutil.copy2(src, dest)
                    print(f"  ✅ {name}.exe -> {dest}")
            break
    
    shutil.rmtree(temp_dir, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--platform', choices=['mac', 'win', 'all'], default='all')
    args = parser.parse_args()
    
    print("╔══════════════════════════════════════════════════════════════╗")
    print("║              FFmpeg 下载工具                                  ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    
    FFMPEG_DIR.mkdir(parents=True, exist_ok=True)
    
    if args.platform in ('mac', 'all'):
        download_mac()
    if args.platform in ('win', 'all'):
        download_win()
    
    print("\n✅ FFmpeg 下载完成!")
    print(f"📁 文件位置: {FFMPEG_DIR}")


if __name__ == '__main__':
    main()
```

### 6.2 修改后端支持内嵌 FFmpeg

在 `backend/services/media/processors/ffmpeg_utils.py` 中添加路径查找逻辑：

```python
import os
import sys
import shutil
from pathlib import Path
from typing import Optional

# 缓存路径
_ffmpeg_path: Optional[str] = None
_ffprobe_path: Optional[str] = None


def _get_bundled_ffmpeg_dir() -> Optional[Path]:
    """获取内嵌 FFmpeg 目录"""
    # 优先使用环境变量 (由 Electron 传入)
    if 'FFMPEG_DIR' in os.environ:
        ffmpeg_dir = Path(os.environ['FFMPEG_DIR'])
        if ffmpeg_dir.exists():
            return ffmpeg_dir
    
    # 打包环境
    if getattr(sys, 'frozen', False):
        base = Path(sys.executable).parent
        possible_paths = [
            base / 'ffmpeg',
            base.parent / 'Resources' / 'ffmpeg',  # macOS .app
            base.parent / 'resources' / 'ffmpeg',  # Windows
        ]
        for p in possible_paths:
            if p.exists():
                return p
    
    # 开发环境
    project_root = Path(__file__).parent.parent.parent.parent.parent
    ffmpeg_dir = project_root / 'frontend' / 'resources' / 'ffmpeg'
    if ffmpeg_dir.exists():
        return ffmpeg_dir
    
    return None


def _get_platform_suffix() -> str:
    if sys.platform == 'darwin':
        return '-darwin'
    elif sys.platform == 'win32':
        return '-win.exe'
    else:
        return '-linux'


def get_ffmpeg_path() -> str:
    """获取 FFmpeg 路径"""
    global _ffmpeg_path
    if _ffmpeg_path:
        return _ffmpeg_path
    
    bundled_dir = _get_bundled_ffmpeg_dir()
    if bundled_dir:
        suffix = _get_platform_suffix()
        bundled = bundled_dir / f'ffmpeg{suffix}'
        if bundled.exists():
            _ffmpeg_path = str(bundled)
            return _ffmpeg_path
    
    system = shutil.which("ffmpeg")
    if system:
        _ffmpeg_path = system
        return _ffmpeg_path
    
    _ffmpeg_path = "ffmpeg"
    return _ffmpeg_path


def get_ffprobe_path() -> str:
    """获取 ffprobe 路径"""
    global _ffprobe_path
    if _ffprobe_path:
        return _ffprobe_path
    
    bundled_dir = _get_bundled_ffmpeg_dir()
    if bundled_dir:
        suffix = _get_platform_suffix()
        bundled = bundled_dir / f'ffprobe{suffix}'
        if bundled.exists():
            _ffprobe_path = str(bundled)
            return _ffprobe_path
    
    system = shutil.which("ffprobe")
    if system:
        _ffprobe_path = system
        return _ffprobe_path
    
    _ffprobe_path = "ffprobe"
    return _ffprobe_path
```

---

## 7. 一键构建脚本

### 7.1 创建统一打包脚本

创建 `scripts/build_release.py`：

```python
#!/usr/bin/env python3
"""
AI影视 一键打包脚本 (Sidecar 模式)

使用方式:
    python scripts/build_release.py --platform mac
    python scripts/build_release.py --platform win
    python scripts/build_release.py --platform all
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).parent.parent
FRONTEND_DIR = ROOT_DIR / 'frontend'
RESOURCES_DIR = FRONTEND_DIR / 'resources'


def run_command(cmd: list, cwd: Path = None):
    print(f"\n{'=' * 60}")
    print(f"运行: {' '.join(cmd)}")
    print(f"{'=' * 60}\n")
    
    result = subprocess.run(cmd, cwd=cwd or ROOT_DIR)
    if result.returncode != 0:
        print(f"❌ 命令失败")
        sys.exit(1)


def clean_build():
    print("\n🧹 清理旧构建...")
    dirs = [
        ROOT_DIR / 'build' / 'pyinstaller',
        RESOURCES_DIR / 'python_dist',
        FRONTEND_DIR / 'out',
        ROOT_DIR / 'release',
    ]
    for d in dirs:
        if d.exists():
            shutil.rmtree(d)
            print(f"  已删除: {d}")


def download_ffmpeg(platform: str):
    print("\n📥 下载 FFmpeg...")
    script = ROOT_DIR / 'scripts' / 'download_ffmpeg.py'
    if script.exists():
        run_command([sys.executable, str(script), '--platform', platform])
    else:
        print("  ⚠️ 跳过 FFmpeg 下载（脚本不存在）")


def build_python_backend():
    print("\n🐍 打包 Python 后端 (--onedir 模式)...")
    
    RESOURCES_DIR.mkdir(parents=True, exist_ok=True)
    
    spec_file = ROOT_DIR / 'backend.spec'
    if not spec_file.exists():
        print(f"❌ 未找到 {spec_file}")
        sys.exit(1)
    
    run_command([
        sys.executable, '-m', 'PyInstaller',
        '--noconfirm',
        '--clean',
        '--distpath', str(RESOURCES_DIR / 'python_dist'),
        '--workpath', str(ROOT_DIR / 'build' / 'pyinstaller'),
        str(spec_file),
    ])
    
    # 验证打包结果
    backend_dir = RESOURCES_DIR / 'python_dist' / 'ai-movie-backend'
    if not backend_dir.exists():
        print(f"❌ 打包产物不存在: {backend_dir}")
        sys.exit(1)
    
    print(f"✅ 后端打包完成: {backend_dir}")


def build_frontend():
    print("\n⚛️ 构建 Electron 前端...")
    run_command(['npm', 'install'], cwd=FRONTEND_DIR)
    run_command(['npm', 'run', 'build'], cwd=FRONTEND_DIR)


def package_app(platform: str):
    print(f"\n📦 打包 {platform.upper()} 应用...")
    
    if platform == 'mac':
        run_command(['npm', 'run', 'package:mac'], cwd=FRONTEND_DIR)
    elif platform == 'win':
        run_command(['npm', 'run', 'package:win'], cwd=FRONTEND_DIR)
    elif platform == 'all':
        run_command(['npm', 'run', 'package'], cwd=FRONTEND_DIR)


def main():
    parser = argparse.ArgumentParser(description='AI影视 打包脚本')
    parser.add_argument('--platform', choices=['mac', 'win', 'all'],
                        default='mac' if sys.platform == 'darwin' else 'win')
    parser.add_argument('--skip-clean', action='store_true')
    parser.add_argument('--skip-ffmpeg', action='store_true')
    parser.add_argument('--skip-backend', action='store_true')
    
    args = parser.parse_args()
    
    print("""
╔══════════════════════════════════════════════════════════════╗
║              AI影视 打包工具 (Sidecar 模式)                   ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    if not args.skip_clean:
        clean_build()
    
    if not args.skip_ffmpeg:
        download_ffmpeg(args.platform)
    
    if not args.skip_backend:
        build_python_backend()
    
    build_frontend()
    package_app(args.platform)
    
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║                    ✅ 打包完成!                               ║
╠══════════════════════════════════════════════════════════════╣
║  输出目录: release/                                           ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    release_dir = ROOT_DIR / 'release'
    if release_dir.exists():
        print("\n📁 输出文件:")
        for f in release_dir.iterdir():
            if f.is_file():
                size_mb = f.stat().st_size / (1024 * 1024)
                print(f"  • {f.name} ({size_mb:.1f} MB)")


if __name__ == '__main__':
    main()
```

### 7.2 Shell 快捷脚本

创建 `build_mac.sh`：

```bash
#!/bin/bash
set -e
cd "$(dirname "$0")"
source .venv/bin/activate 2>/dev/null || true
python scripts/build_release.py --platform mac
```

创建 `build_win.bat`：

```batch
@echo off
cd /d "%~dp0"
python scripts/build_release.py --platform win
pause
```

---

## 8. 分步打包与测试 (推荐)

**推荐使用分步测试流程**，在每个阶段验证通过后再进入下一阶段，可以更早发现问题：

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         分步打包测试流程                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  阶段 1: 后端独立打包与测试                                               │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────────────────────┐ │
│  │ PyInstaller │ →  │ 独立运行     │ →  │ API 测试                     │ │
│  │ 打包后端     │    │ 后端服务     │    │ curl /api/health            │ │
│  └─────────────┘    └─────────────┘    └─────────────────────────────┘ │
│         ↓                                        ↓                      │
│         └────────────────┬───────────────────────┘                      │
│                          ↓ ✅ 测试通过                                   │
│                                                                         │
│  阶段 2: Electron 集成测试                                               │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ 复制后端到 resources → npm run preview → 验证前后端通信          │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                          ↓ ✅ 测试通过                                   │
│                                                                         │
│  阶段 3: 最终打包                                                        │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ electron-builder → .dmg (Mac) / .exe (Windows)                  │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### 8.1 阶段一：后端独立打包与测试

#### 步骤 1: 打包后端

```bash
# 确保在项目根目录
cd /path/to/novel_split

# 激活虚拟环境
source .venv/bin/activate  # 或 pdm shell

# 安装 PyInstaller (如未安装)
pip install pyinstaller

# 执行打包
pyinstaller --noconfirm --clean \
  --distpath "frontend/resources/python_dist" \
  --workpath "build/pyinstaller" \
  backend.spec
```

#### 步骤 2: 验证打包产物

```bash
# 检查产物目录结构
ls -la frontend/resources/python_dist/ai-movie-backend/

# 应该看到:
# ai-movie-backend     (可执行文件)
# _internal/           (PyInstaller 依赖)
# agents/              (Agent 模块)
# backend/             (后端模块)
# core/                (核心模块)
# data/                (配置文件)
```

#### 步骤 3: 独立运行后端

```bash
# macOS/Linux
./frontend/resources/python_dist/ai-movie-backend/ai-movie-backend

# Windows
.\frontend\resources\python_dist\ai-movie-backend\ai-movie-backend.exe
```

如果启动成功，你会看到：

```
🚀 Novel-to-Anime Backend 启动中...
   工作目录: /path/to/ai-movie-backend
   Python 版本: 3.11.x
   FFmpeg: /path/to/ffmpeg

╔══════════════════════════════════════════════════════════════╗
║           Novel-to-Anime Backend Server                      ║
║  地址: http://127.0.0.1:8765
║  文档: http://127.0.0.1:8765/docs
╚══════════════════════════════════════════════════════════════╝
```

#### 步骤 4: API 测试

打开另一个终端，测试 API：

```bash
# 健康检查
curl http://127.0.0.1:8765/api/health
# 期望: {"status":"ok","timestamp":"..."}

# Worker 状态
curl http://127.0.0.1:8765/api/worker/stats
# 期望: {"running":true,"task_types":[...]}

# 打开 API 文档
open http://127.0.0.1:8765/docs  # macOS
start http://127.0.0.1:8765/docs # Windows
```

#### 步骤 5: 创建后端测试脚本

创建 `scripts/test_backend.py`：

```python
#!/usr/bin/env python3
"""
后端打包测试脚本

使用方式:
    1. 先启动打包后的后端
    2. 运行此脚本: python scripts/test_backend.py
"""

import sys
import time
import json
from urllib.request import urlopen, Request
from urllib.error import URLError

BACKEND_URL = "http://127.0.0.1:8765"

def test_api(path: str, method: str = "GET") -> dict:
    """测试 API 端点"""
    url = f"{BACKEND_URL}{path}"
    req = Request(url, method=method)
    with urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())

def main():
    print("╔══════════════════════════════════════════════════════════════╗")
    print("║              后端打包测试                                     ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    
    # 等待后端启动
    print("\n⏳ 检查后端连接...")
    for i in range(10):
        try:
            test_api("/api/health")
            print("   ✅ 后端已连接")
            break
        except URLError:
            if i < 9:
                print(f"   等待中... ({i+1}/10)")
                time.sleep(1)
            else:
                print("   ❌ 无法连接后端")
                sys.exit(1)
    
    # 测试列表
    tests = [
        ("健康检查", "/api/health", "GET"),
        ("Worker 状态", "/api/worker/stats", "GET"),
        ("项目列表", "/api/projects", "GET"),
    ]
    
    passed = 0
    failed = 0
    
    for name, path, method in tests:
        try:
            print(f"\n📋 测试: {name}")
            result = test_api(path, method)
            print(f"   ✅ 通过")
            passed += 1
        except Exception as e:
            print(f"   ❌ 失败: {e}")
            failed += 1
    
    # 结果
    print("\n" + "=" * 60)
    print(f"📊 测试结果: {passed} 通过, {failed} 失败")
    
    if failed == 0:
        print("🎉 所有测试通过！可以进入阶段二。")
        return 0
    else:
        print("⚠️ 部分测试失败，请检查后端打包配置。")
        return 1

if __name__ == "__main__":
    sys.exit(main())
```

运行测试：

```bash
# 终端 1: 启动后端
./frontend/resources/python_dist/ai-movie-backend/ai-movie-backend

# 终端 2: 运行测试
python scripts/test_backend.py
```

#### 阶段一检查清单

- [ ] PyInstaller 打包成功
- [ ] `ai-movie-backend` 目录结构正确
- [ ] 后端可独立启动，无 ModuleNotFoundError
- [ ] 无 FileNotFoundError（配置文件）
- [ ] `/api/health` 返回 200
- [ ] `/api/worker/stats` 返回正常
- [ ] `/docs` 可访问

**⚠️ 必须全部通过才能进入阶段二！**

---

### 8.2 阶段二：Electron 集成测试

#### 步骤 1: 确认后端已打包

```bash
# 确认后端产物存在
ls frontend/resources/python_dist/ai-movie-backend/ai-movie-backend*
```

#### 步骤 2: 下载 FFmpeg (如未下载)

```bash
python scripts/download_ffmpeg.py --platform mac  # 或 win
```

#### 步骤 3: 构建 Electron

```bash
cd frontend

# 安装依赖
npm install

# 构建 Electron 代码
npm run build
```

#### 步骤 4: 启动 Electron 预览

```bash
# 在 frontend 目录下
npm run preview
```

#### 步骤 5: 集成测试验证

启动后检查以下内容：

1. **后端自动启动**
   - 观察终端，应该看到 `[Backend] 🚀 Novel-to-Anime Backend 启动中...`
   - 看到 `[BackendManager] ✅ 后端已就绪`

2. **前端正常显示**
   - 启动画面显示后消失
   - 主窗口正常加载

3. **API 通信正常**
   - 打开开发者工具 (Ctrl+Shift+I / Cmd+Option+I)
   - 检查 Network 面板，API 请求返回 200
   - 检查 Console 无错误

4. **关闭测试**
   - 关闭窗口
   - 确认终端显示 `[BackendManager] ✅ 后端已优雅关闭`
   - 检查无残留进程：
     ```bash
     ps aux | grep ai-movie-backend  # Mac/Linux
     tasklist | findstr ai-movie     # Windows
     ```

#### 创建集成测试脚本

创建 `scripts/test_electron_integration.sh` (Mac/Linux):

```bash
#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
FRONTEND_DIR="$ROOT_DIR/frontend"

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║              Electron 集成测试                                ║"
echo "╚══════════════════════════════════════════════════════════════╝"

# 检查后端
BACKEND_DIR="$FRONTEND_DIR/resources/python_dist/ai-movie-backend"
if [ ! -d "$BACKEND_DIR" ]; then
    echo "❌ 后端未打包，请先完成阶段一"
    exit 1
fi
echo "✅ 后端已打包"

# 检查 FFmpeg
FFMPEG_DIR="$FRONTEND_DIR/resources/ffmpeg"
if [ -d "$FFMPEG_DIR" ]; then
    echo "✅ FFmpeg 已配置"
else
    echo "⚠️ FFmpeg 未配置，视频功能可能不可用"
fi

# 构建
echo ""
echo "📦 构建 Electron..."
cd "$FRONTEND_DIR"
npm install
npm run build

# 启动
echo ""
echo "🚀 启动 Electron 预览..."
echo "   请手动测试以下功能："
echo "   1. 后端自动启动"
echo "   2. 界面正常加载"
echo "   3. API 请求正常"
echo "   4. 关闭时后端正确退出"
echo ""

npm run preview

echo ""
echo "✅ 集成测试完成"
```

#### 阶段二检查清单

- [ ] 后端产物已在 `frontend/resources/python_dist/`
- [ ] FFmpeg 已在 `frontend/resources/ffmpeg/`
- [ ] `npm run build` 成功
- [ ] `npm run preview` 启动成功
- [ ] 启动画面正常显示
- [ ] 后端进程自动启动
- [ ] 前端界面正常加载
- [ ] API 请求正常返回
- [ ] 关闭窗口后后端进程终止
- [ ] 无控制台错误

**⚠️ 必须全部通过才能进入阶段三！**

---

### 8.3 阶段三：最终打包

#### 步骤 1: 执行打包

```bash
cd frontend

# macOS
npm run package:mac

# Windows
npm run package:win

# 或使用一键脚本（跳过已完成的步骤）
cd ..
python scripts/build_release.py --platform mac --skip-backend --skip-ffmpeg
```

#### 步骤 2: 验证安装包

安装包输出在 `release/` 目录：

```bash
ls -la release/

# 应该看到:
# AI影视-1.0.0-mac-arm64.dmg
# AI影视-1.0.0-mac-x64.dmg
# AI影视-1.0.0-win-x64.exe
```

#### 步骤 3: 安装测试

**macOS:**
```bash
# 打开 DMG
open release/AI影视-1.0.0-mac-arm64.dmg

# 拖动到 Applications
# 启动应用
open /Applications/AI影视.app
```

**Windows:**
```batch
# 运行安装程序
release\AI影视-1.0.0-win-x64.exe

# 按安装向导完成
# 从开始菜单启动应用
```

#### 步骤 4: 功能验证

在干净系统上（无 Python 环境）测试：

- [ ] 安装成功
- [ ] 应用启动正常
- [ ] 后端自动启动
- [ ] 主要功能正常
- [ ] FFmpeg 功能正常（视频处理）
- [ ] 关闭应用正常退出
- [ ] 卸载正常

#### 阶段三检查清单

- [ ] `npm run package` 成功
- [ ] 安装包在 `release/` 目录
- [ ] 安装包大小合理
- [ ] 安装成功
- [ ] 在干净系统上运行正常
- [ ] 所有核心功能可用

---

### 8.4 分步打包命令汇总

```bash
# ============ 阶段一：后端打包与测试 ============

# 打包后端
pyinstaller --noconfirm --clean \
  --distpath "frontend/resources/python_dist" \
  --workpath "build/pyinstaller" \
  backend.spec

# 测试后端
./frontend/resources/python_dist/ai-movie-backend/ai-movie-backend
python scripts/test_backend.py


# ============ 阶段二：Electron 集成测试 ============

# 下载 FFmpeg (可选)
python scripts/download_ffmpeg.py

# 构建并预览
cd frontend
npm install
npm run build
npm run preview


# ============ 阶段三：最终打包 ============

# 打包（跳过已完成步骤）
python scripts/build_release.py --skip-backend --skip-ffmpeg

# 或单独打包
cd frontend
npm run package:mac
npm run package:win
```

---

## 9. 开发流程

### 9.1 开发环境启动

```bash
# 终端 1: 启动 Python 后端
cd /path/to/novel_split
source .venv/bin/activate
python backend/server.py

# 终端 2: 启动 Electron 前端
cd frontend
npm run dev
```

### 9.2 构建发布版本

```bash
# 一键打包 (自动下载 FFmpeg + 打包后端 + 打包前端)
python scripts/build_release.py --platform mac    # macOS
python scripts/build_release.py --platform win    # Windows
python scripts/build_release.py --platform all    # 全平台

# 或使用 npm 脚本
cd frontend
npm run dist:mac
npm run dist:win
```

---

## 9. 常见问题排查

### Q1: 安装后双击运行，功能没反应？

**原因**：通常是 Python 进程启动失败。

**调试方法**：
1. 从命令行启动应用，观察控制台输出：
   ```bash
   # macOS
   /Applications/AI影视.app/Contents/MacOS/AI影视
   
   # Windows
   "C:\Program Files\AI影视\AI影视.exe"
   ```
2. 查看 `[Backend]` 前缀的日志，找到具体错误信息。

### Q2: ModuleNotFoundError: No module named 'xxx'

**原因**：PyInstaller 未正确收集依赖模块。

**解决**：
1. 在 `backend.spec` 的 `hiddenimports` 中添加缺失的模块
2. 如果是项目模块，检查 `datas` 配置是否正确
3. 重新打包并测试

### Q3: Mac/Linux 提示权限错误 (EACCES)

**原因**：打包进去的 Python 二进制文件丢失了执行权限。

**解决**：
1. 确保 `afterPack.js` 钩子正确配置
2. 手动修复权限：
   ```bash
   chmod +x /Applications/AI影视.app/Contents/Resources/ai-movie-backend/ai-movie-backend
   ```

### Q4: Windows 提示缺少 DLL

**原因**：缺少 VC++ Runtime。

**解决**：
1. 安装 [Visual C++ Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe)
2. 或在打包时确保环境干净完整

### Q5: 端口被占用

**现象**：提示 `Address already in use`

**解决**：
1. 检查是否有残留进程：
   ```bash
   lsof -i :8765        # Mac/Linux
   netstat -ano | findstr 8765  # Windows
   ```
2. 杀掉占用进程后重启应用

### Q6: macOS 安全警告

**现象**："无法打开 xxx，因为无法验证开发者"

**解决**：
1. 右键点击应用 → 打开
2. 或进行代码签名（生产环境必需）

### Q7: FFmpeg 未找到

**现象**：视频处理功能失败

**解决**：
1. 确保 `frontend/resources/ffmpeg/` 目录包含正确的文件：
   - macOS: `ffmpeg-darwin`, `ffprobe-darwin`
   - Windows: `ffmpeg-win.exe`, `ffprobe-win.exe`
2. 运行 `python scripts/download_ffmpeg.py` 重新下载
3. macOS 需要确保有执行权限

---

## 10. 发布检查清单

> **重要：每个阶段必须全部通过才能进入下一阶段！**

### 阶段一：后端打包测试 ⭐

| 检查项 | 状态 | 说明 |
|--------|------|------|
| PyInstaller 打包成功 | [ ] | `pyinstaller backend.spec` 无错误 |
| 产物目录存在 | [ ] | `frontend/resources/python_dist/ai-movie-backend/` |
| 目录结构正确 | [ ] | 包含 `_internal/`, `agents/`, `backend/`, `core/` |
| 独立启动无错误 | [ ] | 无 ModuleNotFoundError |
| 无配置文件缺失 | [ ] | 无 FileNotFoundError |
| 健康检查通过 | [ ] | `curl /api/health` 返回 200 |
| Worker 状态正常 | [ ] | `curl /api/worker/stats` 返回正常 |
| API 文档可访问 | [ ] | `/docs` 页面可打开 |

**验证命令：**
```bash
./frontend/resources/python_dist/ai-movie-backend/ai-movie-backend
python scripts/test_backend.py
```

---

### 阶段二：Electron 集成测试 ⭐

| 检查项 | 状态 | 说明 |
|--------|------|------|
| 后端产物就绪 | [ ] | 阶段一已通过 |
| FFmpeg 已配置 | [ ] | `frontend/resources/ffmpeg/` 包含二进制 |
| npm install 成功 | [ ] | 依赖安装完成 |
| npm run build 成功 | [ ] | Electron 构建完成 |
| npm run preview 启动 | [ ] | 预览模式正常启动 |
| 启动画面显示 | [ ] | 显示加载动画后消失 |
| 后端自动启动 | [ ] | 控制台显示 `[Backend]` 日志 |
| 后端就绪提示 | [ ] | 显示 `✅ 后端已就绪` |
| 主窗口正常加载 | [ ] | 界面显示正确 |
| API 请求正常 | [ ] | Network 面板显示 200 |
| Console 无错误 | [ ] | 无红色错误信息 |
| 优雅关闭成功 | [ ] | 关闭后显示 `✅ 后端已优雅关闭` |
| 无残留进程 | [ ] | `ps aux \| grep ai-movie` 无结果 |

**验证命令：**
```bash
cd frontend && npm install && npm run build && npm run preview
```

---

### 阶段三：最终打包

| 检查项 | 状态 | 说明 |
|--------|------|------|
| 打包命令成功 | [ ] | `npm run package:mac/win` 无错误 |
| 安装包生成 | [ ] | `release/` 目录有 .dmg 或 .exe |
| 安装包大小合理 | [ ] | 通常 200-500MB |
| 安装成功 | [ ] | 安装过程无错误 |
| 应用启动正常 | [ ] | 双击打开正常 |
| 后端自动启动 | [ ] | 功能正常工作 |
| 核心功能可用 | [ ] | 测试主要功能 |
| FFmpeg 功能正常 | [ ] | 视频处理可用 |
| 关闭应用正常 | [ ] | 无残留进程 |
| 卸载正常 | [ ] | 清理干净 |

**验证命令：**
```bash
python scripts/build_release.py --skip-backend --skip-ffmpeg
```

---

### 阶段四：生产发布

| 检查项 | 状态 | 说明 |
|--------|------|------|
| 版本号已更新 | [ ] | `package.json` 版本正确 |
| 代码签名完成 | [ ] | Mac: Developer ID, Win: EV 证书 |
| 干净系统测试 | [ ] | 在无 Python 的电脑上测试 |
| 更新 CHANGELOG | [ ] | 记录版本变更 |
| 上传发布渠道 | [ ] | 上传到分发平台 |

---

### 快速检查命令

```bash
# 阶段一：后端测试
./frontend/resources/python_dist/ai-movie-backend/ai-movie-backend &
sleep 3
curl -s http://127.0.0.1:8765/api/health | jq
kill %1

# 阶段二：Electron 测试
cd frontend && npm run preview

# 阶段三：打包
cd frontend && npm run package:mac

# 检查残留进程
ps aux | grep -E "(ai-movie|electron)" | grep -v grep
```

---

## 11. 目录结构参考

打包完成后的目录结构：

```
novel_split/
├── frontend/
│   ├── build/                     # 构建资源
│   │   ├── entitlements.mac.plist
│   │   ├── icon.icns
│   │   └── icon.ico
│   ├── resources/                 # 额外资源
│   │   ├── python_dist/           # Python 打包产物
│   │   │   └── ai-movie-backend/
│   │   │       ├── ai-movie-backend
│   │   │       ├── _internal/
│   │   │       ├── agents/
│   │   │       ├── backend/
│   │   │       ├── core/
│   │   │       └── data/
│   │   └── ffmpeg/
│   │       ├── ffmpeg-darwin
│   │       ├── ffmpeg-win.exe
│   │       ├── ffprobe-darwin
│   │       └── ffprobe-win.exe
│   ├── scripts/
│   │   └── afterPack.js
│   └── ...
├── backend.spec                   # PyInstaller 配置
├── scripts/
│   ├── build_release.py           # 统一打包脚本
│   └── download_ffmpeg.py         # FFmpeg 下载脚本
├── build_mac.sh
├── build_win.bat
└── release/                       # 输出目录
    ├── AI影视-1.0.0-mac-arm64.dmg
    ├── AI影视-1.0.0-mac-x64.dmg
    └── AI影视-1.0.0-win-x64.exe
```

---

## 更新历史

| 日期 | 版本 | 变更内容 |
|------|------|----------|
| 2026-01-10 | 2.2 | 添加分步打包与测试流程，详细的阶段检查清单 |
| 2026-01-10 | 2.1 | 添加优雅启动与退出实现，启动画面组件 |
| 2026-01-10 | 2.0 | 重构为 Sidecar 模式，使用 --onedir 打包 |
| 2026-01-10 | 1.0 | 初始版本 |
