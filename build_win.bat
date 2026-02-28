@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo.
echo ╔═══════════════════════════════════════════════════════╗
echo ║          火山剧工坊 - Windows 一键构建脚本           ║
echo ╚═══════════════════════════════════════════════════════╝
echo.

:: ============================================================================
::                          环境检查
:: ============================================================================

echo [1/6] 检查构建环境...

:: 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ 未找到 Python，请安装 Python 3.10+ 并添加到 PATH
    echo    下载地址: https://www.python.org/downloads/
    goto :error
)
for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do echo    Python: %%v

:: 检查 Node.js
node --version >nul 2>&1
if errorlevel 1 (
    echo ❌ 未找到 Node.js，请安装 Node.js 18+ 并添加到 PATH
    echo    下载地址: https://nodejs.org/
    goto :error
)
for /f %%v in ('node --version') do echo    Node.js: %%v

:: 检查 npm
npm --version >nul 2>&1
if errorlevel 1 (
    echo ❌ 未找到 npm
    goto :error
)
for /f %%v in ('npm --version') do echo    npm: %%v

:: 检查 PyInstaller
pyinstaller --version >nul 2>&1
if errorlevel 1 (
    echo ⚠️  未找到 PyInstaller，正在安装...
    pip install pyinstaller
    if errorlevel 1 (
        echo ❌ PyInstaller 安装失败
        goto :error
    )
)
for /f %%v in ('pyinstaller --version 2^>^&1') do echo    PyInstaller: %%v

:: 检查 icon.ico
if not exist "frontend\build\icon.ico" (
    echo ❌ 未找到 frontend\build\icon.ico
    echo    请将应用图标文件放到 frontend\build\icon.ico
    goto :error
)
echo    图标文件: frontend\build\icon.ico ✓

echo ✅ 环境检查通过
echo.

:: ============================================================================
::                          清理旧产物
:: ============================================================================

echo [2/6] 清理旧的构建产物...

if exist "build\pyinstaller" (
    rmdir /s /q "build\pyinstaller"
    echo    已删除: build\pyinstaller
)
if exist "frontend\resources\python_dist" (
    rmdir /s /q "frontend\resources\python_dist"
    echo    已删除: frontend\resources\python_dist
)

:: 确保输出目录存在
if not exist "frontend\resources\python_dist" mkdir "frontend\resources\python_dist"
if not exist "frontend\resources\ffmpeg" mkdir "frontend\resources\ffmpeg"
if not exist "frontend\resources\mpv" mkdir "frontend\resources\mpv"

echo ✅ 清理完成
echo.

:: ============================================================================
::                       安装依赖
:: ============================================================================

echo [3/6] 安装依赖...

:: 安装 Python 依赖
if exist "requirements.txt" (
    echo    安装 Python 依赖...
    pip install -r requirements.txt -q
    if errorlevel 1 (
        echo ❌ Python 依赖安装失败
        goto :error
    )
)

:: 安装 Node 依赖
if not exist "frontend\node_modules" (
    echo    安装 Node.js 依赖...
    cd frontend
    call npm install
    if errorlevel 1 (
        echo ❌ Node.js 依赖安装失败
        cd ..
        goto :error
    )
    cd ..
) else (
    echo    Node.js 依赖已存在，跳过安装
)

echo ✅ 依赖安装完成
echo.

:: ============================================================================
::                    下载 FFmpeg 和 MPV
:: ============================================================================

echo [4/6] 准备 FFmpeg 和 MPV...

cd frontend
call npm run prepare:all
if errorlevel 1 (
    echo ⚠️  FFmpeg/MPV 自动下载失败，请手动下载：
    echo    FFmpeg: https://www.gyan.dev/ffmpeg/builds/ → 放到 frontend\resources\ffmpeg\
    echo    MPV: https://mpv.io/installation/ → 放到 frontend\resources\mpv\
    echo    继续构建流程...
)
cd ..

echo ✅ 资源准备完成
echo.

:: ============================================================================
::                    PyInstaller 打包后端
:: ============================================================================

echo [5/6] 打包 Python 后端 (PyInstaller)...

pyinstaller --noconfirm --clean ^
    --distpath frontend\resources\python_dist ^
    --workpath build\pyinstaller ^
    backend.spec

if errorlevel 1 (
    echo ❌ PyInstaller 打包失败
    goto :error
)

:: 验证产物
if not exist "frontend\resources\python_dist\ai-movie-backend\ai-movie-backend.exe" (
    echo ❌ 后端可执行文件未生成
    goto :error
)

echo ✅ 后端打包完成
echo.

:: ============================================================================
::                 构建前端 + 生成安装包
:: ============================================================================

echo [6/6] 构建 Electron 应用并生成安装包...

cd frontend

:: 构建前端
echo    构建前端代码...
call npm run build
if errorlevel 1 (
    echo ❌ 前端构建失败
    cd ..
    goto :error
)

:: 生成 Windows 安装包
echo    生成 NSIS 安装包...
call npm run package:win
if errorlevel 1 (
    echo ❌ 安装包生成失败
    cd ..
    goto :error
)

cd ..

echo ✅ 安装包生成完成
echo.

:: ============================================================================
::                          完成
:: ============================================================================

echo ╔═══════════════════════════════════════════════════════╗
echo ║               🎉 构建成功！                          ║
echo ╚═══════════════════════════════════════════════════════╝
echo.
echo 📦 输出目录: release\
echo.

:: 列出生成的文件
if exist "release" (
    echo 生成的文件:
    for %%f in (release\*.exe) do (
        echo    %%~nxf
    )
)

echo.
echo 完成！请在 release 目录中找到安装程序。
goto :end

:error
echo.
echo ╔═══════════════════════════════════════════════════════╗
echo ║               ❌ 构建失败                            ║
echo ╚═══════════════════════════════════════════════════════╝
echo.
echo 请查看上方的错误信息并修复后重试。
exit /b 1

:end
endlocal
