# AI影视 桌面应用打包指南

本文档详细说明如何将 AI影视项目打包成 Mac (.dmg) 和 Windows (.exe) 安装包。

## 项目架构概述

```
┌─────────────────────────────────────────────────────────────┐
│                    AI影视 桌面应用                            │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────────────┐    ┌─────────────────────────────┐ │
│  │   Electron 前端      │◄──►│   Python FastAPI 后端        │ │
│  │   (electron-builder) │    │   (PyInstaller 打包)        │ │
│  └─────────────────────┘    └─────────────────────────────┘ │
│           │                            │                     │
│           ▼                            ▼                     │
│  ┌─────────────────────┐    ┌─────────────────────────────┐ │
│  │  .dmg / .exe 安装包  │    │  独立可执行后端服务           │ │
│  │  (包含前端+后端)      │    │  (内嵌于 Electron 资源)      │ │
│  └─────────────────────┘    └─────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

## 前置要求

### 开发环境

- **Python**: 3.11+ (推荐 3.11.x)
- **Node.js**: 18+ (推荐 LTS 版本)
- **PDM**: Python 包管理器
- **FFmpeg**: 视频处理依赖 (需系统安装)

### 打包工具

```bash
# Python 打包工具
pip install pyinstaller

# 全局安装 electron-builder (可选，项目已有依赖)
npm install -g electron-builder
```

## 打包流程概览

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          分步打包流程                                    │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  第一阶段：后端独立打包与测试                                             │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────────────────────┐ │
│  │ 下载 FFmpeg  │ →  │ PyInstaller │ →  │ 独立运行测试                  │ │
│  │             │    │ 打包后端     │    │ curl /api/health            │ │
│  └─────────────┘    └─────────────┘    └─────────────────────────────┘ │
│         ↓                                        ↓                      │
│         └────────────────┬───────────────────────┘                      │
│                          ↓ 测试通过                                      │
│                                                                         │
│  第二阶段：Electron 集成测试                                              │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ 复制后端到 resources → npm run preview → 验证前后端通信          │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                          ↓ 测试通过                                      │
│                                                                         │
│  第三阶段：最终打包                                                       │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ electron-builder → .dmg (Mac) / .exe (Windows)                  │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘

详细步骤:
1. 下载 FFmpeg 静态二进制 → frontend/resources/ffmpeg/
2. 打包 Python 后端 → dist/backend/ai-movie-backend
3. ⭐ 后端独立测试 → 验证可执行文件能独立运行
4. 复制后端到 resources → frontend/resources/
5. 修改 Electron 主进程 → 支持启动后端
6. ⭐ Electron 集成测试 → npm run preview 验证
7. 最终打包 → electron-builder → .dmg/.exe
```

**⭐ 标记的步骤是验证检查点，必须通过才能继续！**

---

## 第一步：打包 Python 后端

后端打包需要包含以下核心模块：

| 模块 | 说明 |
|------|------|
| `backend/` | FastAPI 后端服务、API 路由、数据库工具 |
| `agents/` | AI Agent 核心逻辑（角色创建、场景提取、剧本生成等） |
| `core/` | 公共配置模块（LLM 配置、API 配置、流式输出） |
| `data/` | 配置文件（llm_config.json） |
| `styles/` | 风格配置文件 |

### 1.1 创建 PyInstaller 配置文件

在项目根目录创建 `backend.spec`:

```python
# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path

block_cipher = None

# 项目根目录
ROOT_DIR = Path(SPECPATH)

# ============================================================================
# 收集项目模块（agents, core, backend）
# ============================================================================
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

# 收集 agents 模块的所有子模块
agents_imports = collect_submodules('agents')
core_imports = collect_submodules('core')
backend_imports = collect_submodules('backend')

# 需要包含的数据文件
datas = [
    # 数据配置文件
    (str(ROOT_DIR / 'data' / 'llm_config.json'), 'data'),
    # 风格配置
    (str(ROOT_DIR / 'styles'), 'styles'),
    
    # ======== 项目源代码模块 ========
    # agents 模块 - AI Agent 核心逻辑
    (str(ROOT_DIR / 'agents'), 'agents'),
    # core 模块 - 配置和公共模块
    (str(ROOT_DIR / 'core'), 'core'),
    # backend 模块 - 后端服务
    (str(ROOT_DIR / 'backend'), 'backend'),
]

# 隐藏导入（一些动态导入的模块）
hiddenimports = [
    # FastAPI 相关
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
    'langgraph_checkpoint_sqlite',
    # DeepAgents
    'deepagents',
    # 其他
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

# 合并自动收集的隐藏导入
hiddenimports.extend(agents_imports)
hiddenimports.extend(core_imports)
hiddenimports.extend(backend_imports)

# 去重
hiddenimports = list(set(hiddenimports))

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

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='ai-movie-backend',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # 生产环境不显示控制台
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

# macOS App Bundle (可选)
if sys.platform == 'darwin':
    app = BUNDLE(
        exe,
        name='ai-movie-backend.app',
        icon=None,
        bundle_identifier='com.sutui.aimovie.backend',
    )
```

**重要说明：**

- `agents/`、`core/`、`backend/` 模块通过 `datas` 参数作为数据文件复制到打包目录
- `collect_submodules()` 自动收集这些模块的所有子模块作为隐藏导入
- 运行时，PyInstaller 会将这些模块解压到临时目录 `sys._MEIPASS`
- 确保 `backend/server.py` 开头有正确的路径设置（已有 `sys.path.insert`）

### 1.2 打包后端脚本

创建 `scripts/build_backend.py`:

```python
#!/usr/bin/env python3
"""打包 Python 后端为可执行文件"""

import subprocess
import sys
import shutil
from pathlib import Path

def main():
    root_dir = Path(__file__).parent.parent
    dist_dir = root_dir / 'dist' / 'backend'
    
    # 清理旧构建
    if dist_dir.exists():
        shutil.rmtree(dist_dir)
    
    # 运行 PyInstaller
    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--clean',
        '--distpath', str(dist_dir),
        '--workpath', str(root_dir / 'build' / 'pyinstaller'),
        str(root_dir / 'backend.spec'),
    ]
    
    print(f"运行: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=str(root_dir))
    
    if result.returncode != 0:
        print("❌ PyInstaller 打包失败")
        sys.exit(1)
    
    print(f"✅ 后端打包完成: {dist_dir}")
    
    # 复制到 frontend 资源目录
    frontend_resources = root_dir / 'frontend' / 'resources'
    frontend_resources.mkdir(parents=True, exist_ok=True)
    
    backend_exe = dist_dir / 'ai-movie-backend'
    if sys.platform == 'win32':
        backend_exe = backend_exe.with_suffix('.exe')
    
    target = frontend_resources / backend_exe.name
    if target.exists():
        target.unlink()
    
    shutil.copy2(backend_exe, target)
    print(f"✅ 后端已复制到: {target}")

if __name__ == '__main__':
    main()
```

### 1.3 运行后端打包

```bash
# 确保依赖已安装
pdm install
pip install pyinstaller

# 运行打包脚本
python scripts/build_backend.py
```

### 1.4 后端独立测试（重要！）

**在集成到 Electron 之前，必须先验证打包后的后端能独立运行。**

#### 1.4.1 启动打包后的后端

```bash
# macOS
./dist/backend/ai-movie-backend

# Windows
.\dist\backend\ai-movie-backend.exe
```

如果启动成功，你会看到类似输出：

```
🚀 Novel-to-Anime Backend 启动中...
   工作目录: /path/to/dist/backend
   Python 版本: 3.11.x
   FFmpeg: /path/to/ffmpeg
   🎬 统一媒体 Worker 启动中...
   📥 下载 Worker 启动中...

╔══════════════════════════════════════════════════════════════╗
║           Novel-to-Anime Backend Server                      ║
║  地址: http://127.0.0.1:8765
║  文档: http://127.0.0.1:8765/docs
╚══════════════════════════════════════════════════════════════╝
```

#### 1.4.2 API 健康检查

```bash
# 检查服务是否运行
curl http://127.0.0.1:8765/api/health

# 期望输出:
# {"status":"ok","timestamp":"...","version":"1.0.0","python_backend":true}
```

#### 1.4.3 创建后端测试脚本

创建 `scripts/test_packaged_backend.py`:

```python
#!/usr/bin/env python3
"""
测试打包后的后端服务

使用方式:
    1. 先启动打包后的后端: ./dist/backend/ai-movie-backend
    2. 运行此测试脚本: python scripts/test_packaged_backend.py
"""

import sys
import time
import subprocess
from pathlib import Path

# 使用 requests 或 httpx 测试（需要单独安装）
try:
    import httpx
    USE_HTTPX = True
except ImportError:
    import urllib.request
    import json
    USE_HTTPX = False


BACKEND_URL = "http://127.0.0.1:8765"


def make_request(path: str, method: str = "GET", data: dict = None):
    """发送 HTTP 请求"""
    url = f"{BACKEND_URL}{path}"
    
    if USE_HTTPX:
        with httpx.Client(timeout=30) as client:
            if method == "GET":
                resp = client.get(url)
            else:
                resp = client.post(url, json=data)
            return resp.status_code, resp.json()
    else:
        req = urllib.request.Request(url)
        if data:
            req.add_header('Content-Type', 'application/json')
            req.data = json.dumps(data).encode()
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read())


def test_health():
    """测试健康检查"""
    print("\n📋 测试: 健康检查")
    status, data = make_request("/api/health")
    assert status == 200, f"期望 200，实际 {status}"
    assert data["status"] == "ok", f"期望 ok，实际 {data['status']}"
    print(f"   ✅ 通过: {data}")


def test_worker_stats():
    """测试 Worker 状态"""
    print("\n📋 测试: Worker 状态")
    status, data = make_request("/api/worker/stats")
    assert status == 200, f"期望 200，实际 {status}"
    print(f"   ✅ Worker 运行中: {data['running']}")
    print(f"   ✅ 任务类型: {data['task_types']}")


def test_api_docs():
    """测试 API 文档"""
    print("\n📋 测试: API 文档可访问")
    try:
        if USE_HTTPX:
            with httpx.Client(timeout=10) as client:
                resp = client.get(f"{BACKEND_URL}/docs")
                assert resp.status_code == 200
        else:
            with urllib.request.urlopen(f"{BACKEND_URL}/docs") as resp:
                assert resp.status == 200
        print("   ✅ /docs 可访问")
    except Exception as e:
        print(f"   ⚠️ /docs 访问失败: {e}")


def test_llm_config():
    """测试 LLM 配置读取"""
    print("\n📋 测试: LLM 配置")
    try:
        status, data = make_request("/api/llm/config")
        if status == 200:
            print(f"   ✅ LLM 配置已加载")
        else:
            print(f"   ⚠️ LLM 配置状态: {status}")
    except Exception as e:
        print(f"   ⚠️ LLM 配置测试跳过: {e}")


def test_project_list():
    """测试项目列表"""
    print("\n📋 测试: 项目列表")
    try:
        status, data = make_request("/api/projects")
        print(f"   ✅ 项目列表可访问，状态: {status}")
    except Exception as e:
        print(f"   ⚠️ 项目列表测试跳过: {e}")


def main():
    print("╔══════════════════════════════════════════════════════════════╗")
    print("║              打包后端测试                                     ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    print(f"\n🔗 后端地址: {BACKEND_URL}")
    
    # 等待后端启动
    print("\n⏳ 检查后端是否运行...")
    max_retries = 5
    for i in range(max_retries):
        try:
            make_request("/api/health")
            print("   ✅ 后端已连接")
            break
        except Exception:
            if i < max_retries - 1:
                print(f"   等待中... ({i+1}/{max_retries})")
                time.sleep(2)
            else:
                print("   ❌ 无法连接到后端，请确保后端已启动")
                sys.exit(1)
    
    # 运行测试
    tests = [
        test_health,
        test_worker_stats,
        test_api_docs,
        test_llm_config,
        test_project_list,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            test()
            passed += 1
        except AssertionError as e:
            print(f"   ❌ 失败: {e}")
            failed += 1
        except Exception as e:
            print(f"   ⚠️ 错误: {e}")
            failed += 1
    
    # 结果汇总
    print("\n" + "=" * 60)
    print(f"📊 测试结果: {passed} 通过, {failed} 失败")
    
    if failed == 0:
        print("🎉 所有测试通过！后端打包成功，可以进行 Electron 集成。")
        return 0
    else:
        print("⚠️ 部分测试失败，请检查后端打包配置。")
        return 1


if __name__ == "__main__":
    sys.exit(main())
```

#### 1.4.4 测试核心功能

```bash
# 1. 启动打包后的后端（新终端）
./dist/backend/ai-movie-backend

# 2. 运行测试脚本（另一个终端）
python scripts/test_packaged_backend.py

# 3. 手动测试 API 文档
open http://127.0.0.1:8765/docs  # macOS
start http://127.0.0.1:8765/docs # Windows
```

#### 1.4.5 常见问题排查

如果后端启动失败，按以下步骤排查：

```bash
# 1. 查看详细错误信息（添加控制台输出）
# 修改 backend.spec 中的 console=True 重新打包

# 2. 检查打包内容
ls -la dist/backend/

# 3. 检查是否缺少模块（查看错误信息中的 ModuleNotFoundError）

# 4. 检查数据文件
ls -la dist/backend/data/
ls -la dist/backend/styles/
ls -la dist/backend/agents/
```

#### 1.4.6 后端独立测试检查清单

- [ ] 后端可执行文件存在于 `dist/backend/`
- [ ] 运行后无 ModuleNotFoundError
- [ ] 运行后无 FileNotFoundError（配置文件）
- [ ] `curl /api/health` 返回 200
- [ ] `curl /api/worker/stats` 返回 Worker 状态
- [ ] API 文档 `/docs` 可访问
- [ ] FFmpeg 测试通过（如果使用）

**只有以上测试全部通过，才能进入下一步 Electron 集成。**

---

## 第二步：修改 Electron 主进程

修改 `frontend/electron/main/index.ts` 以支持启动和管理后端进程。

### 2.1 更新后的主进程代码

```typescript
// frontend/electron/main/index.ts

import { app, shell, BrowserWindow, dialog, ipcMain, session, nativeImage, Menu } from 'electron';
import { join } from 'path';
import { spawn, ChildProcess } from 'child_process';
import { electronApp, is } from '@electron-toolkit/utils';

// 后端进程
let backendProcess: ChildProcess | null = null;
const BACKEND_PORT = 8765;

// 获取后端可执行文件路径
function getBackendPath(): string {
  if (is.dev) {
    // 开发环境：不启动打包的后端，假设开发者手动运行
    return '';
  }
  
  const platform = process.platform;
  let backendName = 'ai-movie-backend';
  
  if (platform === 'win32') {
    backendName += '.exe';
  }
  
  // 生产环境：从资源目录获取
  const resourcesPath = process.resourcesPath;
  return join(resourcesPath, backendName);
}

// 启动后端服务
async function startBackend(): Promise<boolean> {
  const backendPath = getBackendPath();
  
  if (!backendPath) {
    console.log('开发模式：跳过后端启动，请手动运行后端');
    return true;
  }
  
  console.log(`启动后端: ${backendPath}`);
  
  return new Promise((resolve) => {
    try {
      backendProcess = spawn(backendPath, [], {
        env: {
          ...process.env,
          PORT: String(BACKEND_PORT),
          HOST: '127.0.0.1',
        },
        stdio: ['ignore', 'pipe', 'pipe'],
        detached: false,
      });
      
      backendProcess.stdout?.on('data', (data) => {
        console.log(`[Backend] ${data}`);
      });
      
      backendProcess.stderr?.on('data', (data) => {
        console.error(`[Backend Error] ${data}`);
      });
      
      backendProcess.on('error', (err) => {
        console.error('后端启动失败:', err);
        resolve(false);
      });
      
      backendProcess.on('exit', (code) => {
        console.log(`后端进程退出，代码: ${code}`);
        backendProcess = null;
      });
      
      // 等待后端启动
      setTimeout(() => {
        checkBackendHealth()
          .then((healthy) => {
            if (healthy) {
              console.log('✅ 后端服务已就绪');
              resolve(true);
            } else {
              console.error('❌ 后端健康检查失败');
              resolve(false);
            }
          })
          .catch(() => resolve(false));
      }, 3000);
      
    } catch (err) {
      console.error('启动后端异常:', err);
      resolve(false);
    }
  });
}

// 检查后端健康状态
async function checkBackendHealth(): Promise<boolean> {
  const maxRetries = 10;
  const retryDelay = 1000;
  
  for (let i = 0; i < maxRetries; i++) {
    try {
      const response = await fetch(`http://127.0.0.1:${BACKEND_PORT}/api/health`);
      if (response.ok) {
        return true;
      }
    } catch {
      // 继续重试
    }
    await new Promise((r) => setTimeout(r, retryDelay));
  }
  return false;
}

// 停止后端服务
function stopBackend(): void {
  if (backendProcess) {
    console.log('正在停止后端服务...');
    
    if (process.platform === 'win32') {
      spawn('taskkill', ['/pid', String(backendProcess.pid), '/f', '/t']);
    } else {
      backendProcess.kill('SIGTERM');
    }
    
    backendProcess = null;
  }
}

// ... 其余代码保持不变 ...

// 修改 app.whenReady() 部分
app.whenReady().then(async () => {
  // 首先启动后端
  const backendStarted = await startBackend();
  
  if (!backendStarted && !is.dev) {
    dialog.showErrorBox(
      '启动失败',
      '无法启动后端服务，请检查应用是否完整安装。'
    );
    app.quit();
    return;
  }
  
  // ... CSP 设置和其他初始化代码 ...
  
  createWindow();
  
  // ...
});

// 应用退出时停止后端
app.on('before-quit', () => {
  stopBackend();
});

app.on('will-quit', () => {
  stopBackend();
});
```

### 2.2 创建后端管理模块

创建 `frontend/electron/main/backend-manager.ts`:

```typescript
/**
 * Python 后端进程管理器
 */

import { spawn, ChildProcess } from 'child_process';
import { join } from 'path';
import { app } from 'electron';

export interface BackendManagerConfig {
  port: number;
  host: string;
  isDev: boolean;
}

export class BackendManager {
  private process: ChildProcess | null = null;
  private config: BackendManagerConfig;
  
  constructor(config: BackendManagerConfig) {
    this.config = config;
  }
  
  /**
   * 获取后端可执行文件路径
   */
  private getExecutablePath(): string {
    const platform = process.platform;
    let execName = 'ai-movie-backend';
    
    if (platform === 'win32') {
      execName += '.exe';
    }
    
    if (this.config.isDev) {
      // 开发环境不使用打包的后端
      return '';
    }
    
    // 生产环境
    return join(process.resourcesPath, execName);
  }
  
  /**
   * 启动后端服务
   */
  async start(): Promise<boolean> {
    if (this.config.isDev) {
      console.log('[BackendManager] 开发模式，跳过后端启动');
      return true;
    }
    
    const execPath = this.getExecutablePath();
    console.log(`[BackendManager] 启动后端: ${execPath}`);
    
    return new Promise((resolve) => {
      try {
        // 设置数据目录
        const userDataPath = app.getPath('userData');
        
        this.process = spawn(execPath, [], {
          env: {
            ...process.env,
            PORT: String(this.config.port),
            HOST: this.config.host,
            // 数据目录设置
            DATA_DIR: join(userDataPath, 'data'),
            OUTPUT_DIR: join(userDataPath, 'output'),
          },
          stdio: ['ignore', 'pipe', 'pipe'],
          cwd: userDataPath,
        });
        
        this.process.stdout?.on('data', (data: Buffer) => {
          console.log(`[Backend] ${data.toString().trim()}`);
        });
        
        this.process.stderr?.on('data', (data: Buffer) => {
          console.error(`[Backend] ${data.toString().trim()}`);
        });
        
        this.process.on('error', (err) => {
          console.error('[BackendManager] 进程启动失败:', err);
          resolve(false);
        });
        
        this.process.on('exit', (code, signal) => {
          console.log(`[BackendManager] 进程退出: code=${code}, signal=${signal}`);
          this.process = null;
        });
        
        // 健康检查
        this.waitForReady()
          .then(() => resolve(true))
          .catch(() => resolve(false));
        
      } catch (err) {
        console.error('[BackendManager] 启动异常:', err);
        resolve(false);
      }
    });
  }
  
  /**
   * 等待后端就绪
   */
  private async waitForReady(maxRetries = 30, interval = 500): Promise<void> {
    const healthUrl = `http://${this.config.host}:${this.config.port}/api/health`;
    
    for (let i = 0; i < maxRetries; i++) {
      try {
        const response = await fetch(healthUrl);
        if (response.ok) {
          console.log('[BackendManager] 后端已就绪');
          return;
        }
      } catch {
        // 继续等待
      }
      await new Promise((r) => setTimeout(r, interval));
    }
    
    throw new Error('后端启动超时');
  }
  
  /**
   * 停止后端服务
   */
  stop(): void {
    if (!this.process) return;
    
    console.log('[BackendManager] 停止后端服务');
    
    if (process.platform === 'win32') {
      // Windows 需要使用 taskkill 终止进程树
      spawn('taskkill', ['/pid', String(this.process.pid), '/f', '/t']);
    } else {
      this.process.kill('SIGTERM');
    }
    
    this.process = null;
  }
  
  /**
   * 检查后端是否运行中
   */
  isRunning(): boolean {
    return this.process !== null;
  }
}
```

### 2.3 Electron 集成测试（在打包前验证）

**在最终打包之前，先测试 Electron 能否正确启动后端。**

#### 2.3.1 准备集成测试环境

```bash
# 1. 确保后端已打包
ls -la dist/backend/ai-movie-backend*

# 2. 将后端复制到 resources 目录
mkdir -p frontend/resources
cp dist/backend/ai-movie-backend frontend/resources/  # macOS
# 或
# copy dist\backend\ai-movie-backend.exe frontend\resources\  # Windows

# 3. 复制 FFmpeg（如果使用内嵌方式）
cp -r frontend/resources/ffmpeg frontend/resources/  # 如果还没复制
```

#### 2.3.2 修改 Electron 开发模式测试后端

为了在开发模式下测试打包后的后端，临时修改 `backend-manager.ts`:

```typescript
// 在 BackendManager 类中添加测试模式
private forcePackagedBackend: boolean = false;

// 修改 getExecutablePath 方法，添加测试模式支持
private getExecutablePath(): string {
  const platform = process.platform;
  let execName = 'ai-movie-backend';
  
  if (platform === 'win32') {
    execName += '.exe';
  }
  
  // 测试模式：即使在开发环境也使用打包的后端
  if (this.forcePackagedBackend || !this.config.isDev) {
    // 开发环境测试：从 resources 目录获取
    if (this.config.isDev) {
      const devPath = path.join(app.getAppPath(), 'resources', execName);
      if (fs.existsSync(devPath)) {
        return devPath;
      }
    }
    // 生产环境
    return path.join(process.resourcesPath, execName);
  }
  
  return ''; // 开发模式不启动后端
}
```

#### 2.3.3 运行集成测试

```bash
cd frontend

# 1. 安装依赖
npm install

# 2. 构建 Electron 代码
npm run build

# 3. 启动 Electron（预览模式）
npm run preview
```

#### 2.3.4 集成测试检查项

启动 Electron 应用后，检查以下内容：

1. **后端启动**
   - 观察终端输出，确认后端进程已启动
   - 应该看到 `[Backend] 🚀 Novel-to-Anime Backend 启动中...`

2. **前端连接**
   - 应用界面正常显示
   - 无网络错误提示

3. **功能测试**
   - 在应用内打开开发者工具（Ctrl+Alt+I / Cmd+Option+I）
   - 检查 Console 无错误
   - 检查 Network 面板，API 请求返回 200

4. **关闭测试**
   - 关闭应用窗口
   - 确认后端进程也已终止
   ```bash
   # 检查是否有残留进程
   ps aux | grep ai-movie-backend  # macOS/Linux
   tasklist | findstr ai-movie     # Windows
   ```

#### 2.3.5 创建集成测试脚本

创建 `scripts/test_electron_integration.sh` (macOS/Linux):

```bash
#!/bin/bash
# Electron 集成测试脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
FRONTEND_DIR="$ROOT_DIR/frontend"

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║              Electron 集成测试                                ║"
echo "╚══════════════════════════════════════════════════════════════╝"

# 检查后端是否已打包
BACKEND_EXE="$ROOT_DIR/dist/backend/ai-movie-backend"
if [ ! -f "$BACKEND_EXE" ]; then
    echo "❌ 后端未打包，请先运行: python scripts/build_backend.py"
    exit 1
fi
echo "✅ 后端已打包: $BACKEND_EXE"

# 复制到 resources
RESOURCES_DIR="$FRONTEND_DIR/resources"
mkdir -p "$RESOURCES_DIR"
cp "$BACKEND_EXE" "$RESOURCES_DIR/"
echo "✅ 后端已复制到 resources"

# 检查 FFmpeg
if [ -d "$RESOURCES_DIR/ffmpeg" ]; then
    echo "✅ FFmpeg 已配置"
else
    echo "⚠️ FFmpeg 未配置，视频功能可能不可用"
fi

# 构建前端
echo ""
echo "📦 构建 Electron..."
cd "$FRONTEND_DIR"
npm install
npm run build

# 启动预览
echo ""
echo "🚀 启动 Electron 预览..."
echo "   请手动测试应用功能"
echo "   测试完成后关闭应用窗口"
echo ""

npm run preview

echo ""
echo "✅ 集成测试完成"
```

创建 `scripts/test_electron_integration.bat` (Windows):

```batch
@echo off
REM Electron 集成测试脚本

echo ╔══════════════════════════════════════════════════════════════╗
echo ║              Electron 集成测试                                ║
echo ╚══════════════════════════════════════════════════════════════╝

set ROOT_DIR=%~dp0..
set FRONTEND_DIR=%ROOT_DIR%\frontend

REM 检查后端
set BACKEND_EXE=%ROOT_DIR%\dist\backend\ai-movie-backend.exe
if not exist "%BACKEND_EXE%" (
    echo ❌ 后端未打包，请先运行: python scripts/build_backend.py
    exit /b 1
)
echo ✅ 后端已打包

REM 复制到 resources
set RESOURCES_DIR=%FRONTEND_DIR%\resources
if not exist "%RESOURCES_DIR%" mkdir "%RESOURCES_DIR%"
copy "%BACKEND_EXE%" "%RESOURCES_DIR%\"
echo ✅ 后端已复制到 resources

REM 构建前端
echo.
echo 📦 构建 Electron...
cd "%FRONTEND_DIR%"
call npm install
call npm run build

REM 启动预览
echo.
echo 🚀 启动 Electron 预览...
call npm run preview

echo.
echo ✅ 集成测试完成
pause
```

#### 2.3.6 集成测试检查清单

- [ ] 后端可执行文件已复制到 `frontend/resources/`
- [ ] FFmpeg 已复制到 `frontend/resources/ffmpeg/`
- [ ] `npm run build` 成功
- [ ] `npm run preview` 启动成功
- [ ] Electron 窗口正常显示
- [ ] 后端进程自动启动
- [ ] API 请求正常响应
- [ ] 关闭窗口后后端进程终止
- [ ] 无控制台错误

**只有以上测试全部通过，才能进入最终打包步骤。**

---

## 第三步：配置 electron-builder

### 3.1 更新 `package.json`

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
  "build": {
    "appId": "com.sutui.aimovie",
    "productName": "AI影视",
    "artifactName": "${productName}-${version}-${platform}-${arch}.${ext}",
    "directories": {
      "buildResources": "build",
      "output": "release"
    },
    "files": [
      "out/**/*",
      "!out/main/*.map",
      "!out/preload/*.map"
    ],
    "extraResources": [
      {
        "from": "resources/",
        "to": ".",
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
        },
        {
          "target": "zip",
          "arch": ["x64", "arm64"]
        }
      ]
    },
    "dmg": {
      "contents": [
        {
          "x": 130,
          "y": 220
        },
        {
          "x": 410,
          "y": 220,
          "type": "link",
          "path": "/Applications"
        }
      ],
      "window": {
        "width": 540,
        "height": 380
      }
    },
    "win": {
      "target": [
        {
          "target": "nsis",
          "arch": ["x64"]
        },
        {
          "target": "portable",
          "arch": ["x64"]
        }
      ],
      "icon": "build/icon.ico",
      "requestedExecutionLevel": "requireAdministrator"
    },
    "nsis": {
      "oneClick": false,
      "allowToChangeInstallationDirectory": true,
      "installerIcon": "build/icon.ico",
      "uninstallerIcon": "build/icon.ico",
      "installerHeaderIcon": "build/icon.ico",
      "createDesktopShortcut": true,
      "createStartMenuShortcut": true,
      "shortcutName": "AI影视",
      "include": "build/installer.nsh"
    },
    "linux": {
      "target": ["AppImage", "deb"],
      "icon": "build/icon.png",
      "category": "Utility"
    },
    "publish": null
  },
  "main": "out/main/index.js",
  "scripts": {
    "dev": "electron-vite dev",
    "build": "electron-vite build",
    "preview": "electron-vite preview",
    "package": "electron-builder",
    "package:mac": "electron-builder --mac",
    "package:win": "electron-builder --win",
    "package:linux": "electron-builder --linux",
    "build:all": "npm run build && npm run package"
  }
}
```

### 3.2 创建 macOS 授权文件

创建 `frontend/build/entitlements.mac.plist`:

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

### 3.3 创建 Windows NSIS 自定义脚本

创建 `frontend/build/installer.nsh`:

```nsis
!macro customInstall
  ; 创建数据目录
  CreateDirectory "$APPDATA\AI影视\data"
  CreateDirectory "$APPDATA\AI影视\output"
  CreateDirectory "$APPDATA\AI影视\drafts"
!macroend

!macro customUnInstall
  ; 询问是否删除数据
  MessageBox MB_YESNO "是否删除用户数据和项目文件？" IDYES deleteData IDNO skipDelete
  deleteData:
    RMDir /r "$APPDATA\AI影视"
  skipDelete:
!macroend
```

---

## 第四步：完整打包脚本

### 4.1 创建一键打包脚本

创建 `scripts/build_release.py`:

```python
#!/usr/bin/env python3
"""
AI影视 一键打包脚本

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

# 项目根目录
ROOT_DIR = Path(__file__).parent.parent
FRONTEND_DIR = ROOT_DIR / 'frontend'
DIST_DIR = ROOT_DIR / 'dist'
RESOURCES_DIR = FRONTEND_DIR / 'resources'


def run_command(cmd: list, cwd: Path = None, env: dict = None):
    """运行命令"""
    print(f"\n{'=' * 60}")
    print(f"运行: {' '.join(cmd)}")
    print(f"{'=' * 60}\n")
    
    full_env = os.environ.copy()
    if env:
        full_env.update(env)
    
    result = subprocess.run(cmd, cwd=cwd or ROOT_DIR, env=full_env)
    
    if result.returncode != 0:
        print(f"❌ 命令执行失败: {' '.join(cmd)}")
        sys.exit(1)
    
    return result


def clean_build():
    """清理旧构建"""
    print("\n🧹 清理旧构建...")
    
    dirs_to_clean = [
        DIST_DIR,
        ROOT_DIR / 'build' / 'pyinstaller',
        FRONTEND_DIR / 'out',
        FRONTEND_DIR / 'release',
    ]
    
    for d in dirs_to_clean:
        if d.exists():
            shutil.rmtree(d)
            print(f"  已删除: {d}")


def build_backend(platform: str):
    """打包 Python 后端"""
    print("\n🐍 打包 Python 后端...")
    
    # 确保 resources 目录存在
    RESOURCES_DIR.mkdir(parents=True, exist_ok=True)
    
    # 运行 PyInstaller
    spec_file = ROOT_DIR / 'backend.spec'
    
    if not spec_file.exists():
        print("❌ 未找到 backend.spec 文件")
        sys.exit(1)
    
    run_command([
        sys.executable, '-m', 'PyInstaller',
        '--clean',
        '--noconfirm',
        '--distpath', str(DIST_DIR / 'backend'),
        '--workpath', str(ROOT_DIR / 'build' / 'pyinstaller'),
        str(spec_file),
    ])
    
    # 复制到 resources 目录
    backend_name = 'ai-movie-backend'
    if platform == 'win':
        backend_name += '.exe'
    
    src = DIST_DIR / 'backend' / backend_name
    dst = RESOURCES_DIR / backend_name
    
    if src.exists():
        shutil.copy2(src, dst)
        print(f"✅ 后端已复制到: {dst}")
    else:
        print(f"❌ 未找到后端可执行文件: {src}")
        sys.exit(1)


def build_frontend():
    """构建 Electron 前端"""
    print("\n⚛️ 构建 Electron 前端...")
    
    # 安装依赖
    run_command(['npm', 'install'], cwd=FRONTEND_DIR)
    
    # 构建前端
    run_command(['npm', 'run', 'build'], cwd=FRONTEND_DIR)


def download_ffmpeg(platform: str):
    """下载 FFmpeg 静态二进制"""
    print("\n📥 下载 FFmpeg...")
    
    ffmpeg_dir = RESOURCES_DIR / 'ffmpeg'
    ffmpeg_dir.mkdir(parents=True, exist_ok=True)
    
    # 调用独立的下载脚本
    download_script = ROOT_DIR / 'scripts' / 'download_ffmpeg.py'
    
    if download_script.exists():
        run_command([
            sys.executable, str(download_script),
            '--platform', platform
        ])
    else:
        print("⚠️ 未找到 download_ffmpeg.py 脚本")
        print(f"   请手动下载 FFmpeg 到: {ffmpeg_dir}")
        print("   macOS: https://evermeet.cx/ffmpeg/")
        print("   Windows: https://www.gyan.dev/ffmpeg/builds/")


def package_app(platform: str):
    """打包应用"""
    print(f"\n📦 打包 {platform.upper()} 应用...")
    
    if platform == 'mac':
        run_command(['npm', 'run', 'package:mac'], cwd=FRONTEND_DIR)
    elif platform == 'win':
        run_command(['npm', 'run', 'package:win'], cwd=FRONTEND_DIR)
    elif platform == 'all':
        run_command(['npm', 'run', 'package:mac'], cwd=FRONTEND_DIR)
        run_command(['npm', 'run', 'package:win'], cwd=FRONTEND_DIR)


def main():
    parser = argparse.ArgumentParser(description='AI影视 打包脚本')
    parser.add_argument(
        '--platform',
        choices=['mac', 'win', 'all'],
        default='mac' if sys.platform == 'darwin' else 'win',
        help='目标平台 (默认: 当前平台)'
    )
    parser.add_argument(
        '--skip-backend',
        action='store_true',
        help='跳过后端打包'
    )
    parser.add_argument(
        '--skip-clean',
        action='store_true',
        help='跳过清理'
    )
    
    parser.add_argument(
        '--skip-ffmpeg',
        action='store_true',
        help='跳过 FFmpeg 下载'
    )
    
    args = parser.parse_args()
    
    print("""
╔══════════════════════════════════════════════════════════════╗
║                    AI影视 打包工具                            ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    # 1. 清理
    if not args.skip_clean:
        clean_build()
    
    # 2. 下载 FFmpeg
    if not args.skip_ffmpeg:
        download_ffmpeg(args.platform)
    
    # 3. 打包后端
    if not args.skip_backend:
        build_backend(args.platform)
    
    # 4. 构建前端
    build_frontend()
    
    # 5. 打包应用
    package_app(args.platform)
    
    # 完成
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║                    ✅ 打包完成!                               ║
╠══════════════════════════════════════════════════════════════╣
║  输出目录: frontend/release/                                  ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    # 列出输出文件
    release_dir = FRONTEND_DIR / 'release'
    if release_dir.exists():
        print("\n📁 输出文件:")
        for f in release_dir.iterdir():
            if f.is_file():
                size_mb = f.stat().st_size / (1024 * 1024)
                print(f"  • {f.name} ({size_mb:.1f} MB)")


if __name__ == '__main__':
    main()
```

### 4.2 创建 Shell 快捷脚本

创建 `build_mac.sh`:

```bash
#!/bin/bash
# macOS 打包脚本

set -e

echo "🍎 开始 macOS 打包..."

# 确保在项目根目录
cd "$(dirname "$0")"

# 激活虚拟环境（如果使用 pdm）
eval "$(pdm venv activate)"

# 运行打包脚本
python scripts/build_release.py --platform mac

echo "✅ macOS 打包完成!"
```

创建 `build_win.bat`:

```batch
@echo off
REM Windows 打包脚本

echo 🪟 开始 Windows 打包...

cd /d "%~dp0"

REM 运行打包脚本
python scripts/build_release.py --platform win

echo ✅ Windows 打包完成!
pause
```

---

## 第五步：集成 FFmpeg（内嵌方式）

本项目使用 FFmpeg 进行视频/音频处理，打包时需要将 FFmpeg 静态二进制文件内嵌到应用中。

### 5.1 下载 FFmpeg 静态二进制

#### macOS 版本

从 evermeet.cx 下载静态编译版本（推荐，体积小且稳定）：

```bash
# 创建 FFmpeg 下载目录
mkdir -p frontend/resources/ffmpeg

# 下载 macOS x64 版本
# 访问 https://evermeet.cx/ffmpeg/ 下载最新版本

# 或使用 curl 直接下载
curl -L https://evermeet.cx/ffmpeg/ffmpeg-7.0.zip -o ffmpeg.zip
unzip ffmpeg.zip -d frontend/resources/ffmpeg/
mv frontend/resources/ffmpeg/ffmpeg frontend/resources/ffmpeg/ffmpeg-darwin

curl -L https://evermeet.cx/ffmpeg/ffprobe-7.0.zip -o ffprobe.zip  
unzip ffprobe.zip -d frontend/resources/ffmpeg/
mv frontend/resources/ffmpeg/ffprobe frontend/resources/ffmpeg/ffprobe-darwin

# 添加执行权限
chmod +x frontend/resources/ffmpeg/ffmpeg-darwin
chmod +x frontend/resources/ffmpeg/ffprobe-darwin
```

#### macOS ARM64 (Apple Silicon)

从 osxexperts.net 下载 ARM64 原生版本：

```bash
# 访问 https://www.osxexperts.net 下载 ARM64 版本
# 或者 evermeet.cx 的版本也支持 Rosetta 2 运行
```

#### Windows 版本

从 gyan.dev 下载 Windows 静态版本：

```bash
# 访问 https://www.gyan.dev/ffmpeg/builds/
# 下载 ffmpeg-release-essentials.zip (约 80MB)

# 解压后将 bin 目录下的文件复制到:
# frontend/resources/ffmpeg/ffmpeg-win.exe
# frontend/resources/ffmpeg/ffprobe-win.exe
```

或者使用 PowerShell 自动下载：

```powershell
# PowerShell 脚本
$ffmpegUrl = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
$downloadPath = "ffmpeg-release.zip"
$extractPath = "ffmpeg-temp"
$targetPath = "frontend/resources/ffmpeg"

# 下载
Invoke-WebRequest -Uri $ffmpegUrl -OutFile $downloadPath

# 解压
Expand-Archive -Path $downloadPath -DestinationPath $extractPath

# 复制二进制文件
New-Item -ItemType Directory -Force -Path $targetPath
Copy-Item "$extractPath\ffmpeg-*-essentials_build\bin\ffmpeg.exe" "$targetPath\ffmpeg-win.exe"
Copy-Item "$extractPath\ffmpeg-*-essentials_build\bin\ffprobe.exe" "$targetPath\ffprobe-win.exe"

# 清理
Remove-Item -Recurse $downloadPath, $extractPath
```

### 5.2 目录结构

下载完成后，`frontend/resources/ffmpeg/` 目录应该如下：

```
frontend/resources/ffmpeg/
├── ffmpeg-darwin       # macOS x64/ARM64 (Universal)
├── ffmpeg-win.exe      # Windows x64
├── ffprobe-darwin      # macOS x64/ARM64
└── ffprobe-win.exe     # Windows x64
```

### 5.3 修改后端代码：支持内嵌 FFmpeg

需要修改 `backend/services/media/processors/ffmpeg_utils.py`，让它能找到内嵌的 FFmpeg：

```python
# -*- coding: utf-8 -*-
"""
FFmpeg 工具封装 - 支持内嵌 FFmpeg

优先使用内嵌的 FFmpeg，如果不存在则回退到系统安装的版本。
"""

import subprocess
import json
import shutil
import os
import sys
from typing import Optional, Dict, Any, List
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# ============================================================================
#                           FFmpeg 路径管理
# ============================================================================

# 缓存 FFmpeg 路径
_ffmpeg_path: Optional[str] = None
_ffprobe_path: Optional[str] = None


def _get_bundled_ffmpeg_dir() -> Optional[Path]:
    """
    获取内嵌 FFmpeg 所在目录
    
    打包后的目录结构:
    - macOS: APP_NAME.app/Contents/Resources/ffmpeg/
    - Windows: APP_NAME/resources/ffmpeg/
    
    开发环境:
    - frontend/resources/ffmpeg/
    """
    # 方式1: 通过环境变量指定 (Electron 可以在启动后端时设置)
    if 'FFMPEG_DIR' in os.environ:
        ffmpeg_dir = Path(os.environ['FFMPEG_DIR'])
        if ffmpeg_dir.exists():
            return ffmpeg_dir
    
    # 方式2: 检测打包环境
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包后
        # sys._MEIPASS 是 PyInstaller 临时解压目录
        base_path = Path(sys._MEIPASS) if hasattr(sys, '_MEIPASS') else Path(sys.executable).parent
        
        # 检查几个可能的位置
        possible_paths = [
            base_path / 'ffmpeg',
            base_path.parent / 'Resources' / 'ffmpeg',  # macOS .app
            base_path.parent / 'resources' / 'ffmpeg',  # Windows
        ]
        
        for p in possible_paths:
            if p.exists():
                return p
    else:
        # 开发环境
        project_root = Path(__file__).parent.parent.parent.parent.parent
        ffmpeg_dir = project_root / 'frontend' / 'resources' / 'ffmpeg'
        if ffmpeg_dir.exists():
            return ffmpeg_dir
    
    return None


def _get_platform_suffix() -> str:
    """获取平台后缀"""
    if sys.platform == 'darwin':
        return '-darwin'
    elif sys.platform == 'win32':
        return '-win.exe'
    else:
        return '-linux'


def get_ffmpeg_path() -> str:
    """
    获取 FFmpeg 可执行文件路径
    
    优先级:
    1. 内嵌的 FFmpeg
    2. 系统 PATH 中的 FFmpeg
    
    Returns:
        FFmpeg 路径，如果找不到返回 'ffmpeg' (依赖 PATH)
    """
    global _ffmpeg_path
    
    if _ffmpeg_path is not None:
        return _ffmpeg_path
    
    # 尝试内嵌版本
    bundled_dir = _get_bundled_ffmpeg_dir()
    if bundled_dir:
        suffix = _get_platform_suffix()
        bundled_ffmpeg = bundled_dir / f'ffmpeg{suffix}'
        
        if bundled_ffmpeg.exists():
            _ffmpeg_path = str(bundled_ffmpeg)
            logger.info(f"使用内嵌 FFmpeg: {_ffmpeg_path}")
            return _ffmpeg_path
    
    # 回退到系统版本
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        _ffmpeg_path = system_ffmpeg
        logger.info(f"使用系统 FFmpeg: {_ffmpeg_path}")
        return _ffmpeg_path
    
    # 都找不到，返回默认值
    _ffmpeg_path = "ffmpeg"
    return _ffmpeg_path


def get_ffprobe_path() -> str:
    """
    获取 ffprobe 可执行文件路径
    """
    global _ffprobe_path
    
    if _ffprobe_path is not None:
        return _ffprobe_path
    
    # 尝试内嵌版本
    bundled_dir = _get_bundled_ffmpeg_dir()
    if bundled_dir:
        suffix = _get_platform_suffix()
        bundled_ffprobe = bundled_dir / f'ffprobe{suffix}'
        
        if bundled_ffprobe.exists():
            _ffprobe_path = str(bundled_ffprobe)
            logger.info(f"使用内嵌 ffprobe: {_ffprobe_path}")
            return _ffprobe_path
    
    # 回退到系统版本
    system_ffprobe = shutil.which("ffprobe")
    if system_ffprobe:
        _ffprobe_path = system_ffprobe
        logger.info(f"使用系统 ffprobe: {_ffprobe_path}")
        return _ffprobe_path
    
    _ffprobe_path = "ffprobe"
    return _ffprobe_path


# ============================================================================
#                              FFmpeg 检测
# ============================================================================


def check_ffmpeg() -> bool:
    """
    检查 FFmpeg 是否可用
    """
    ffmpeg = get_ffmpeg_path()
    try:
        subprocess.run(
            [ffmpeg, "-version"],
            capture_output=True,
            timeout=5
        )
        return True
    except Exception:
        return False


def check_ffprobe() -> bool:
    """
    检查 ffprobe 是否可用
    """
    ffprobe = get_ffprobe_path()
    try:
        subprocess.run(
            [ffprobe, "-version"],
            capture_output=True,
            timeout=5
        )
        return True
    except Exception:
        return False


def get_ffmpeg_version() -> Optional[str]:
    """
    获取 FFmpeg 版本号
    """
    if not check_ffmpeg():
        return None
    
    try:
        result = subprocess.run(
            [get_ffmpeg_path(), "-version"],
            capture_output=True,
            text=True,
            timeout=10
        )
        first_line = result.stdout.split("\n")[0]
        parts = first_line.split()
        if len(parts) >= 3:
            return parts[2]
        return first_line
    except Exception as e:
        logger.warning(f"获取 FFmpeg 版本失败: {e}")
        return None


def ensure_ffmpeg() -> None:
    """
    确保 FFmpeg 可用，否则抛出异常
    """
    if not check_ffmpeg():
        raise RuntimeError(
            "FFmpeg 未找到。\n"
            "如果您是通过安装包安装的应用，请联系技术支持。\n"
            "如果您是开发者，请安装 FFmpeg:\n"
            "  macOS: brew install ffmpeg\n"
            "  Ubuntu: apt install ffmpeg\n"
            "  Windows: 从 https://ffmpeg.org 下载"
        )


# ============================================================================
#                              媒体信息获取
# ============================================================================


def get_media_info(input_path: str) -> Optional[Dict[str, Any]]:
    """
    使用 ffprobe 获取媒体文件信息
    """
    if not check_ffprobe():
        logger.error("ffprobe 不可用")
        return None
    
    if not Path(input_path).exists():
        logger.error(f"文件不存在: {input_path}")
        return None
    
    try:
        cmd = [
            get_ffprobe_path(),
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            input_path
        ]
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode != 0:
            logger.error(f"ffprobe 执行失败: {result.stderr}")
            return None
        
        return json.loads(result.stdout)
    
    except subprocess.TimeoutExpired:
        logger.error("ffprobe 执行超时")
        return None
    except json.JSONDecodeError as e:
        logger.error(f"解析 ffprobe 输出失败: {e}")
        return None
    except Exception as e:
        logger.error(f"获取媒体信息失败: {e}")
        return None


# ... 其余函数使用 get_ffmpeg_path() / get_ffprobe_path() 代替硬编码的 "ffmpeg" / "ffprobe" ...


def run_ffmpeg(
    args: List[str],
    timeout: int = 600,
    capture_output: bool = True
) -> subprocess.CompletedProcess:
    """
    执行 FFmpeg 命令
    """
    ensure_ffmpeg()
    
    cmd = [get_ffmpeg_path(), "-y"] + args
    
    logger.debug(f"执行 FFmpeg: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=capture_output,
            text=True,
            timeout=timeout
        )
        
        if result.returncode != 0:
            error_msg = result.stderr if result.stderr else "未知错误"
            raise RuntimeError(f"FFmpeg 执行失败: {error_msg}")
        
        return result
    
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"FFmpeg 执行超时 ({timeout}秒)")
```

### 5.4 配置 MoviePy 使用内嵌 FFmpeg

MoviePy 使用 imageio-ffmpeg 库查找 FFmpeg。需要在后端启动时设置环境变量：

在 `backend/server.py` 的 `lifespan` 函数开头添加：

```python
import os
from backend.services.media.processors.ffmpeg_utils import get_ffmpeg_path, get_ffprobe_path

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    
    # 设置 FFmpeg 路径环境变量，让 MoviePy/imageio 能找到
    ffmpeg_path = get_ffmpeg_path()
    ffprobe_path = get_ffprobe_path()
    
    if ffmpeg_path != "ffmpeg":
        os.environ['IMAGEIO_FFMPEG_EXE'] = ffmpeg_path
        # 有些库也检查这个
        os.environ['FFMPEG_BINARY'] = ffmpeg_path
    
    if ffprobe_path != "ffprobe":
        os.environ['FFPROBE_BINARY'] = ffprobe_path
    
    print(f"   FFmpeg: {ffmpeg_path}")
    print(f"   ffprobe: {ffprobe_path}")
    
    # ... 原有启动代码 ...
```

### 5.5 更新 electron-builder 配置

确保 `package.json` 的 `extraResources` 包含 FFmpeg：

```json
{
  "build": {
    "extraResources": [
      {
        "from": "resources/",
        "to": ".",
        "filter": ["**/*"]
      }
    ],
    "mac": {
      "extraResources": [
        {
          "from": "resources/ffmpeg/ffmpeg-darwin",
          "to": "ffmpeg/ffmpeg-darwin"
        },
        {
          "from": "resources/ffmpeg/ffprobe-darwin",
          "to": "ffmpeg/ffprobe-darwin"
        }
      ]
    },
    "win": {
      "extraResources": [
        {
          "from": "resources/ffmpeg/ffmpeg-win.exe",
          "to": "ffmpeg/ffmpeg-win.exe"
        },
        {
          "from": "resources/ffmpeg/ffprobe-win.exe",
          "to": "ffmpeg/ffprobe-win.exe"
        }
      ]
    }
  }
}
```

### 5.6 Electron 启动后端时传递 FFmpeg 路径

修改 `frontend/electron/main/backend-manager.ts`，在启动后端时设置 `FFMPEG_DIR` 环境变量：

```typescript
async start(): Promise<boolean> {
  // ...
  
  // 获取 FFmpeg 目录
  const ffmpegDir = this.config.isDev
    ? path.join(app.getAppPath(), 'resources', 'ffmpeg')
    : path.join(process.resourcesPath, 'ffmpeg');
  
  this.process = spawn(execPath, [], {
    env: {
      ...process.env,
      PORT: String(this.config.port),
      HOST: this.config.host,
      FFMPEG_DIR: ffmpegDir,  // 传递 FFmpeg 目录
      DATA_DIR: path.join(userDataPath, 'data'),
      OUTPUT_DIR: path.join(userDataPath, 'output'),
    },
    // ...
  });
  
  // ...
}
```

### 5.7 下载 FFmpeg 的自动化脚本

创建 `scripts/download_ffmpeg.py` 自动下载 FFmpeg：

```python
#!/usr/bin/env python3
"""
自动下载 FFmpeg 静态二进制文件

用法:
    python scripts/download_ffmpeg.py
    python scripts/download_ffmpeg.py --platform mac
    python scripts/download_ffmpeg.py --platform win
    python scripts/download_ffmpeg.py --platform all
"""

import argparse
import os
import platform
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

# 项目根目录
ROOT_DIR = Path(__file__).parent.parent
FFMPEG_DIR = ROOT_DIR / 'frontend' / 'resources' / 'ffmpeg'

# 下载链接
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
    """下载文件"""
    print(f"  下载: {url}")
    print(f"  保存到: {dest}")
    
    try:
        urllib.request.urlretrieve(url, dest)
        return True
    except Exception as e:
        print(f"  ❌ 下载失败: {e}")
        return False


def download_mac_ffmpeg():
    """下载 macOS 版本的 FFmpeg"""
    print("\n🍎 下载 macOS FFmpeg...")
    
    temp_dir = FFMPEG_DIR / 'temp'
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    # 下载 ffmpeg
    ffmpeg_zip = temp_dir / 'ffmpeg.zip'
    if download_file(FFMPEG_URLS['mac']['ffmpeg'], ffmpeg_zip):
        with zipfile.ZipFile(ffmpeg_zip, 'r') as z:
            z.extractall(temp_dir)
        
        # 查找并移动 ffmpeg
        for f in temp_dir.glob('**/ffmpeg'):
            if f.is_file():
                dest = FFMPEG_DIR / 'ffmpeg-darwin'
                shutil.move(str(f), dest)
                os.chmod(dest, 0o755)
                print(f"  ✅ ffmpeg -> {dest}")
                break
    
    # 下载 ffprobe
    ffprobe_zip = temp_dir / 'ffprobe.zip'
    if download_file(FFMPEG_URLS['mac']['ffprobe'], ffprobe_zip):
        with zipfile.ZipFile(ffprobe_zip, 'r') as z:
            z.extractall(temp_dir)
        
        for f in temp_dir.glob('**/ffprobe'):
            if f.is_file():
                dest = FFMPEG_DIR / 'ffprobe-darwin'
                shutil.move(str(f), dest)
                os.chmod(dest, 0o755)
                print(f"  ✅ ffprobe -> {dest}")
                break
    
    # 清理
    shutil.rmtree(temp_dir, ignore_errors=True)


def download_win_ffmpeg():
    """下载 Windows 版本的 FFmpeg"""
    print("\n🪟 下载 Windows FFmpeg...")
    
    temp_dir = FFMPEG_DIR / 'temp'
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    bundle_zip = temp_dir / 'ffmpeg-win.zip'
    if download_file(FFMPEG_URLS['win']['bundle'], bundle_zip):
        with zipfile.ZipFile(bundle_zip, 'r') as z:
            z.extractall(temp_dir)
        
        # 查找 bin 目录
        for bin_dir in temp_dir.glob('**/bin'):
            ffmpeg_exe = bin_dir / 'ffmpeg.exe'
            ffprobe_exe = bin_dir / 'ffprobe.exe'
            
            if ffmpeg_exe.exists():
                dest = FFMPEG_DIR / 'ffmpeg-win.exe'
                shutil.copy2(ffmpeg_exe, dest)
                print(f"  ✅ ffmpeg.exe -> {dest}")
            
            if ffprobe_exe.exists():
                dest = FFMPEG_DIR / 'ffprobe-win.exe'
                shutil.copy2(ffprobe_exe, dest)
                print(f"  ✅ ffprobe.exe -> {dest}")
            
            break
    
    # 清理
    shutil.rmtree(temp_dir, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description='下载 FFmpeg 静态二进制')
    parser.add_argument(
        '--platform',
        choices=['mac', 'win', 'all'],
        default='all' if platform.system() == 'Darwin' else ('win' if platform.system() == 'Windows' else 'all'),
        help='目标平台'
    )
    
    args = parser.parse_args()
    
    print("╔══════════════════════════════════════════════════════════════╗")
    print("║              FFmpeg 下载工具                                  ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    
    # 创建目录
    FFMPEG_DIR.mkdir(parents=True, exist_ok=True)
    
    if args.platform in ('mac', 'all'):
        download_mac_ffmpeg()
    
    if args.platform in ('win', 'all'):
        download_win_ffmpeg()
    
    print("\n✅ FFmpeg 下载完成!")
    print(f"\n📁 文件位置: {FFMPEG_DIR}")
    
    # 列出下载的文件
    for f in FFMPEG_DIR.iterdir():
        if f.is_file():
            size_mb = f.stat().st_size / (1024 * 1024)
            print(f"  • {f.name} ({size_mb:.1f} MB)")


if __name__ == '__main__':
    main()
```

### 5.8 验证 FFmpeg 集成

创建 `scripts/test_ffmpeg_integration.py` 测试脚本：

```python
#!/usr/bin/env python3
"""测试 FFmpeg 集成是否正常"""

import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.services.media.processors.ffmpeg_utils import (
    check_ffmpeg,
    check_ffprobe,
    get_ffmpeg_path,
    get_ffprobe_path,
    get_ffmpeg_version
)


def main():
    print("╔══════════════════════════════════════════════════════════════╗")
    print("║              FFmpeg 集成测试                                  ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    
    print(f"\n📍 FFmpeg 路径: {get_ffmpeg_path()}")
    print(f"📍 ffprobe 路径: {get_ffprobe_path()}")
    
    print(f"\n✅ FFmpeg 可用: {check_ffmpeg()}")
    print(f"✅ ffprobe 可用: {check_ffprobe()}")
    
    version = get_ffmpeg_version()
    if version:
        print(f"📦 FFmpeg 版本: {version}")
    else:
        print("❌ 无法获取 FFmpeg 版本")
        sys.exit(1)
    
    print("\n🎉 FFmpeg 集成测试通过!")


if __name__ == '__main__':
    main()
```

---

## 第六步：处理其他原生依赖

### 6.1 处理原生模块

如果有 Node.js 原生模块，需要在 package.json 中配置 rebuild:

```json
{
  "build": {
    "npmRebuild": true
  }
}
```

---

## 第六步：代码签名（生产环境必需）

### 6.1 macOS 代码签名

1. 获取 Apple Developer ID:
   - Developer ID Application 证书
   - Developer ID Installer 证书

2. 配置环境变量：
   ```bash
   export CSC_LINK=/path/to/certificate.p12
   export CSC_KEY_PASSWORD=your_password
   export APPLE_ID=your@apple.id
   export APPLE_APP_SPECIFIC_PASSWORD=xxxx-xxxx-xxxx-xxxx
   export APPLE_TEAM_ID=XXXXXXXXXX
   ```

3. 在 package.json 中配置公证：
   ```json
   {
     "build": {
       "mac": {
         "notarize": {
           "teamId": "XXXXXXXXXX"
         }
       }
     }
   }
   ```

### 6.2 Windows 代码签名

1. 获取 EV 代码签名证书（推荐）或标准代码签名证书

2. 配置环境变量：
   ```batch
   set CSC_LINK=path\to\certificate.pfx
   set CSC_KEY_PASSWORD=your_password
   ```

---

## 常见问题排查

### Q1: 后端启动失败

**症状**: 应用启动后显示"无法连接到后端服务"

**解决方案**:
1. 检查后端可执行文件是否存在于 resources 目录
2. 检查端口 8765 是否被占用
3. 查看应用日志（开发者工具控制台）

### Q2: macOS 安全警告

**症状**: "无法打开 xxx，因为无法验证开发者"

**解决方案**:
1. 进行代码签名和公证
2. 或者右键点击应用选择"打开"

### Q3: Windows 安全警告

**症状**: Windows Defender SmartScreen 阻止

**解决方案**:
1. 使用 EV 代码签名证书
2. 或者点击"更多信息" → "仍要运行"

### Q4: PyInstaller 打包后缺少模块

**症状**: 运行时报 ModuleNotFoundError

**解决方案**:
1. 在 backend.spec 的 hiddenimports 中添加缺失的模块
2. 如果是项目模块（agents/core/backend）缺失，检查 datas 配置
3. 运行以下命令查看打包了哪些模块：
   ```bash
   # 解压查看打包内容
   # macOS
   cd dist/backend/ai-movie-backend.app/Contents/Resources/
   
   # Windows  
   cd dist\backend\
   ```

### Q4.1: agents 模块导入失败

**症状**: `ModuleNotFoundError: No module named 'agents'`

**解决方案**:
1. 确保 backend.spec 的 datas 中包含了 agents 目录：
   ```python
   datas = [
       # ...
       (str(ROOT_DIR / 'agents'), 'agents'),
   ]
   ```
2. 确保 collect_submodules('agents') 被添加到 hiddenimports
3. 检查 agents/__init__.py 是否存在

### Q4.2: LangChain/LangGraph 相关错误

**症状**: `ImportError: cannot import name 'xxx' from 'langchain'`

**解决方案**:
LangChain 有复杂的模块结构，需要显式添加：
```python
hiddenimports = [
    'langchain',
    'langchain_core',
    'langchain_openai', 
    'langchain_community',
    'langgraph',
    'langgraph.graph',
    'langgraph.prebuilt',
    'langgraph_checkpoint_sqlite',
    # 如果还有问题，添加更多具体模块
]
```

### Q5: 应用体积过大

**优化建议**:
1. 在 backend.spec 的 excludes 中排除不需要的包
2. 使用 UPX 压缩
3. 精简 node_modules

### Q6: FFmpeg 未找到或视频处理失败

**症状**: 提示 "FFmpeg 未找到" 或视频处理/转码失败

**解决方案**:
1. 确保 `frontend/resources/ffmpeg/` 目录包含正确的 FFmpeg 文件
2. 检查文件名是否正确：
   - macOS: `ffmpeg-darwin`, `ffprobe-darwin`
   - Windows: `ffmpeg-win.exe`, `ffprobe-win.exe`
3. macOS 需要确保文件有执行权限: `chmod +x ffmpeg-darwin ffprobe-darwin`
4. 运行 `python scripts/test_ffmpeg_integration.py` 验证集成

### Q7: macOS 上 FFmpeg 二进制被 Gatekeeper 阻止

**症状**: 执行 FFmpeg 时提示 "无法打开，因为 Apple 无法检查是否包含恶意软件"

**解决方案**:
1. 解除 quarantine 属性:
   ```bash
   xattr -d com.apple.quarantine frontend/resources/ffmpeg/ffmpeg-darwin
   xattr -d com.apple.quarantine frontend/resources/ffmpeg/ffprobe-darwin
   ```
2. 或在系统偏好设置 → 安全性与隐私 中允许运行
3. 生产版本需要进行代码签名

### Q8: Windows 上 FFmpeg 被杀毒软件误报

**症状**: FFmpeg 文件被 Windows Defender 或其他杀毒软件删除/隔离

**解决方案**:
1. 将 `frontend/resources/ffmpeg/` 目录添加到杀毒软件白名单
2. 使用正规渠道（gyan.dev）下载的 FFmpeg
3. 对最终安装包进行代码签名

---

## 发布检查清单

### 阶段一：准备工作
- [ ] 版本号已更新（package.json）
- [ ] FFmpeg 已下载并放入 `frontend/resources/ffmpeg/`
- [ ] FFmpeg 集成测试通过 (`python scripts/test_ffmpeg_integration.py`)

### 阶段二：后端独立测试 ⭐
- [ ] PyInstaller 打包成功，生成 `dist/backend/ai-movie-backend`
- [ ] 后端可执行文件能独立启动（无 ModuleNotFoundError）
- [ ] `curl /api/health` 返回 200
- [ ] `curl /api/worker/stats` 返回 Worker 状态
- [ ] API 文档 `/docs` 可访问
- [ ] agents 模块正常加载（测试相关 API）

### 阶段三：Electron 集成测试 ⭐
- [ ] 后端已复制到 `frontend/resources/`
- [ ] `npm run build` 成功
- [ ] `npm run preview` 启动成功
- [ ] Electron 窗口正常显示
- [ ] 后端进程自动启动（查看控制台日志）
- [ ] 前端能正常调用后端 API
- [ ] 关闭窗口后后端进程正确终止

### 阶段四：最终打包与验证
- [ ] `npm run package` 成功
- [ ] 安装包可正常安装
- [ ] 安装后的应用可正常启动
- [ ] 所有核心功能正常工作
- [ ] FFmpeg 功能正常（视频处理）
- [ ] 安装包可正常卸载

### 阶段五：发布准备（生产环境）
- [ ] 代码已签名（Mac: Developer ID, Win: EV 证书）
- [ ] 在干净系统上测试安装（无 Python/FFmpeg 预装）
- [ ] README 已更新
- [ ] 更新日志已记录

**注意：⭐ 标记的阶段是关键检查点，必须全部通过才能进入下一阶段！**

---

## 目录结构参考

打包完成后的目录结构：

```
novel_split/
├── frontend/
│   ├── build/                   # 构建资源
│   │   ├── entitlements.mac.plist
│   │   ├── icon.icns
│   │   ├── icon.ico
│   │   ├── icon.png
│   │   └── installer.nsh
│   ├── resources/               # 额外资源（包含后端和 FFmpeg）
│   │   ├── ai-movie-backend     # macOS 后端可执行文件
│   │   ├── ai-movie-backend.exe # Windows 后端可执行文件
│   │   └── ffmpeg/              # FFmpeg 目录
│   │       ├── ffmpeg-darwin    # macOS FFmpeg
│   │       ├── ffmpeg-win.exe   # Windows FFmpeg
│   │       ├── ffprobe-darwin   # macOS ffprobe
│   │       └── ffprobe-win.exe  # Windows ffprobe
│   ├── release/                 # 输出目录
│   │   ├── AI影视-1.0.0-mac-arm64.dmg
│   │   ├── AI影视-1.0.0-mac-x64.dmg
│   │   ├── AI影视-1.0.0-win-x64.exe
│   │   └── AI影视-1.0.0-win-x64-portable.exe
│   └── ...
├── backend.spec                 # PyInstaller 配置
├── build_mac.sh                 # macOS 打包脚本
├── build_win.bat                # Windows 打包脚本
└── scripts/
    ├── build_release.py         # 统一打包脚本
    ├── download_ffmpeg.py       # FFmpeg 下载脚本
    └── test_ffmpeg_integration.py  # FFmpeg 集成测试
```

---

## 更新历史

| 日期 | 版本 | 变更内容 |
|------|------|----------|
| 2026-01-10 | 1.0 | 初始版本 |
