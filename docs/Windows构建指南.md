# Volcano Vibe Filmmaking - Windows 构建指南

本文档说明如何在 Windows 机器上将「火山剧工坊」打包为 Windows 可执行安装程序（`.exe`）。

> **重要提示**：PyInstaller 不支持跨平台编译，因此 Windows 安装包**必须在 Windows 机器**上构建。

---

## 一、环境准备

### 必需软件

| 软件 | 版本要求 | 下载地址 |
|------|---------|---------|
| Python | 3.10+ | https://www.python.org/downloads/ |
| Node.js | 18+ | https://nodejs.org/ |
| Git | 最新版 | https://git-scm.com/download/win |

#### Python 安装注意事项
- 安装时**务必勾选** "Add Python to PATH"
- 建议使用 Python 3.10 或 3.11（与项目开发版本一致）

#### 可选软件
- **7-Zip**：用于解压 MPV 的 `.7z` 文件（如果自动下载 MPV 需要）
  - 下载：https://www.7-zip.org/
  - 或通过 Chocolatey 安装：`choco install 7zip`

---

## 二、获取项目代码

```bash
git clone <仓库地址> Volcano Vibe Filmmaking
cd Volcano Vibe Filmmaking
```

---

## 三、安装依赖

### Python 依赖

```bash
# 创建虚拟环境（推荐）
python -m venv .venv
.venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
pip install pyinstaller
```

### Node.js 依赖

```bash
cd frontend
npm install
cd ..
```

---

## 四、构建方式

### 方式一：一键构建（推荐）

项目根目录下执行：

```bash
build_win.bat
```

该脚本会自动完成以下步骤：
1. 检查构建环境
2. 清理旧的构建产物
3. 安装依赖
4. 下载 Windows 版 FFmpeg 和 MPV
5. 使用 PyInstaller 打包 Python 后端
6. 构建 Electron 前端并生成 NSIS 安装包

### 方式二：使用 npm scripts

```bash
cd frontend
npm run dist:win
```

该命令等价于依次执行：
```bash
npm run prepare:all     # 下载 FFmpeg + MPV
npm run build:py        # PyInstaller 打包后端
npm run build           # electron-vite 构建前端
npm run package:win     # electron-builder 生成安装包
```

### 方式三：使用 Python 构建脚本

```bash
python scripts/build_release.py --platform win
```

### 方式四：分步手动构建

如果需要调试构建过程，可以逐步执行：

```bash
# 步骤 1: 下载 FFmpeg
cd frontend
node scripts/download-ffmpeg.js
cd ..

# 步骤 2: 下载 MPV
cd frontend
node scripts/download-mpv.js
cd ..

# 步骤 3: 打包 Python 后端
pyinstaller --noconfirm --clean ^
    --distpath frontend\resources\python_dist ^
    --workpath build\pyinstaller ^
    backend.spec

# 步骤 4: 构建前端
cd frontend
npm run build

# 步骤 5: 生成安装包
npm run package:win
cd ..
```

---

## 五、构建产物

构建成功后，在 `release/` 目录下会生成：

| 文件 | 说明 |
|------|------|
| `Volcano Vibe Filmmaking-win-x64.exe` | NSIS 安装程序 |

### 安装程序特点
- 支持自定义安装目录
- 自动创建桌面快捷方式
- 自动创建开始菜单快捷方式
- 快捷方式名称：Volcano Vibe Filmmaking

---

## 六、常见问题

### Q: FFmpeg 或 MPV 自动下载失败？

**手动下载方式：**

- **FFmpeg**：
  1. 访问 https://www.gyan.dev/ffmpeg/builds/
  2. 下载 `ffmpeg-release-essentials.zip`
  3. 解压并将 `ffmpeg.exe` 和 `ffprobe.exe` 放到 `frontend/resources/ffmpeg/`

- **MPV**：
  1. 访问 https://mpv.io/installation/ 或 https://sourceforge.net/projects/mpv-player-windows/
  2. 下载 Windows 版 MPV
  3. 将 `mpv.exe` 及相关 DLL 文件放到 `frontend/resources/mpv/`

### Q: PyInstaller 打包失败，提示缺少模块？

```bash
# 确保在正确的虚拟环境中
.venv\Scripts\activate

# 重新安装所有依赖
pip install -r requirements.txt
pip install pyinstaller

# 清理后重试
pyinstaller --noconfirm --clean ^
    --distpath frontend\resources\python_dist ^
    --workpath build\pyinstaller ^
    backend.spec
```

### Q: electron-builder 打包报错？

```bash
# 清理 node_modules 重新安装
cd frontend
rmdir /s /q node_modules
npm install

# 重新构建
npm run build
npm run package:win
```

### Q: 安装包运行后后端无法启动？

检查 `frontend/resources/python_dist/ai-movie-backend/` 目录下是否存在 `ai-movie-backend.exe`。如果文件缺失，说明 PyInstaller 打包不完整，请检查打包日志。

### Q: 安装后应用无法找到 FFmpeg？

确保 `frontend/resources/ffmpeg/` 目录下有 `ffmpeg.exe` 和 `ffprobe.exe`。这些文件会在打包时自动复制到安装目录的 `resources/ffmpeg/` 中。

---

## 七、项目结构（Windows 构建相关）

```
Volcano Vibe Filmmaking/
├── backend.spec                    # PyInstaller 配置
├── build_win.bat                   # Windows 一键构建脚本
├── requirements.txt                # Python 依赖
├── scripts/
│   └── build_release.py            # 跨平台构建脚本
├── frontend/
│   ├── package.json                # Electron + 构建配置
│   ├── build/
│   │   └── icon.ico                # Windows 应用图标
│   ├── resources/
│   │   ├── python_dist/            # PyInstaller 输出（构建时生成）
│   │   ├── ffmpeg/                 # FFmpeg 二进制（构建时下载）
│   │   └── mpv/                    # MPV 二进制（构建时下载）
│   └── scripts/
│       ├── download-ffmpeg.js      # FFmpeg 下载脚本
│       ├── download-mpv.js         # MPV 下载脚本
│       └── sign-ffmpeg.js          # afterPack 钩子（Windows 自动跳过签名）
└── release/                        # 最终安装包输出目录
```
