#!/usr/bin/env python3
"""
🚀 AI影视 一键打包脚本

使用方式:
    # 完整打包 (后端 + 前端 + 安装包)
    python scripts/build_release.py
    
    # 仅打包后端
    python scripts/build_release.py --backend-only
    
    # 跳过后端打包 (使用已有的后端)
    python scripts/build_release.py --skip-backend
    
    # 指定平台
    python scripts/build_release.py --platform mac
    python scripts/build_release.py --platform win
    python scripts/build_release.py --platform linux

macOS 签名和公证环境变量 (正式发布时需要):
    export APPLE_TEAM_ID="你的 Team ID"
    export APPLE_ID="你的 Apple ID 邮箱"
    export APPLE_APP_SPECIFIC_PASSWORD="app-specific-password"
    # 或者使用 API Key 方式:
    export APPLE_API_KEY="AuthKey_XXXXXX.p8"
    export APPLE_API_KEY_ID="XXXXXXXXXX"
    export APPLE_API_ISSUER="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
"""

import os
import sys
import subprocess
import argparse
import shutil
from pathlib import Path
from datetime import datetime

# ============================================================================
#                              配置
# ============================================================================

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent.absolute()
FRONTEND_DIR = PROJECT_ROOT / "frontend"
BACKEND_SPEC = PROJECT_ROOT / "backend.spec"

# 输出目录
PYTHON_DIST_DIR = FRONTEND_DIR / "resources" / "python_dist"
RELEASE_DIR = PROJECT_ROOT / "release"

# 颜色输出
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'


def print_header(text: str):
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*60}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}  {text}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'='*60}{Colors.ENDC}\n")


def print_step(step: int, total: int, text: str):
    print(f"{Colors.CYAN}[{step}/{total}] {text}{Colors.ENDC}")


def print_success(text: str):
    print(f"{Colors.GREEN}✅ {text}{Colors.ENDC}")


def print_warning(text: str):
    print(f"{Colors.WARNING}⚠️  {text}{Colors.ENDC}")


def print_error(text: str):
    print(f"{Colors.FAIL}❌ {text}{Colors.ENDC}")


def run_command(cmd: list, cwd: Path = None, env: dict = None) -> bool:
    """运行命令并返回是否成功"""
    try:
        full_env = os.environ.copy()
        if env:
            full_env.update(env)
        
        result = subprocess.run(
            cmd,
            cwd=cwd or PROJECT_ROOT,
            env=full_env,
            check=True,
            capture_output=False
        )
        return True
    except subprocess.CalledProcessError as e:
        print_error(f"命令执行失败: {' '.join(cmd)}")
        return False


# ============================================================================
#                              打包步骤
# ============================================================================

def clean_build_artifacts():
    """清理旧的构建产物"""
    print_step(1, 5, "清理旧的构建产物...")
    
    dirs_to_clean = [
        PROJECT_ROOT / "build" / "pyinstaller",
        PYTHON_DIST_DIR,
    ]
    
    for d in dirs_to_clean:
        if d.exists():
            shutil.rmtree(d)
            print(f"   已删除: {d}")
    
    # 确保目录存在
    PYTHON_DIST_DIR.mkdir(parents=True, exist_ok=True)
    (FRONTEND_DIR / "resources" / "ffmpeg").mkdir(parents=True, exist_ok=True)
    
    print_success("清理完成")
    return True


def build_python_backend():
    """打包 Python 后端"""
    print_step(2, 5, "打包 Python 后端 (PyInstaller)...")
    
    if not BACKEND_SPEC.exists():
        print_error(f"找不到 backend.spec: {BACKEND_SPEC}")
        return False
    
    cmd = [
        "pyinstaller",
        "--noconfirm",
        "--clean",
        "--distpath", str(PYTHON_DIST_DIR),
        "--workpath", str(PROJECT_ROOT / "build" / "pyinstaller"),
        str(BACKEND_SPEC)
    ]
    
    if not run_command(cmd):
        return False
    
    # 验证产物
    backend_exe = PYTHON_DIST_DIR / "ai-movie-backend" / "ai-movie-backend"
    if sys.platform == "win32":
        backend_exe = PYTHON_DIST_DIR / "ai-movie-backend" / "ai-movie-backend.exe"
    
    if not backend_exe.exists():
        print_error(f"后端可执行文件不存在: {backend_exe}")
        return False
    
    print_success(f"后端打包完成: {backend_exe}")
    return True


def build_electron_frontend():
    """构建 Electron 前端"""
    print_step(3, 5, "构建 Electron 前端...")
    
    # 检查 node_modules
    node_modules = FRONTEND_DIR / "node_modules"
    if not node_modules.exists():
        print("   安装依赖...")
        if not run_command(["npm", "install"], cwd=FRONTEND_DIR):
            return False
    
    # 构建前端
    if not run_command(["npm", "run", "build"], cwd=FRONTEND_DIR):
        return False
    
    print_success("前端构建完成")
    return True


def package_app(platform: str):
    """打包应用"""
    print_step(4, 5, f"打包应用 ({platform})...")
    
    platform_map = {
        "mac": ["npm", "run", "package:mac"],
        "win": ["npm", "run", "package:win"],
        "linux": ["npm", "run", "package:linux"],
    }
    
    if platform not in platform_map:
        print_error(f"不支持的平台: {platform}")
        return False
    
    if not run_command(platform_map[platform], cwd=FRONTEND_DIR):
        return False
    
    print_success(f"{platform} 平台打包完成")
    return True


def check_signing_config() -> dict:
    """检查签名配置"""
    config = {
        "apple_team_id": os.environ.get("APPLE_TEAM_ID"),
        "apple_id": os.environ.get("APPLE_ID"),
        "apple_password": os.environ.get("APPLE_APP_SPECIFIC_PASSWORD"),
        "apple_api_key": os.environ.get("APPLE_API_KEY"),
        "apple_api_key_id": os.environ.get("APPLE_API_KEY_ID"),
        "apple_api_issuer": os.environ.get("APPLE_API_ISSUER"),
    }
    
    # 检查是否配置了公证
    has_password_auth = all([config["apple_id"], config["apple_password"], config["apple_team_id"]])
    has_api_key_auth = all([config["apple_api_key"], config["apple_api_key_id"], config["apple_api_issuer"]])
    
    config["notarization_enabled"] = has_password_auth or has_api_key_auth
    config["team_id_set"] = bool(config["apple_team_id"])
    
    return config


def verify_build(platform: str):
    """验证构建结果"""
    print_step(5, 5, "验证构建结果...")
    
    # 检查输出目录
    if not RELEASE_DIR.exists():
        print_error(f"输出目录不存在: {RELEASE_DIR}")
        return False
    
    # 列出生成的文件
    print("\n📦 生成的文件:")
    for f in RELEASE_DIR.iterdir():
        if f.is_file():
            size_mb = f.stat().st_size / (1024 * 1024)
            print(f"   {f.name} ({size_mb:.1f} MB)")
    
    # macOS 签名状态
    if platform == "mac":
        signing_config = check_signing_config()
        print("\n🔐 macOS 签名状态:")
        if signing_config["team_id_set"]:
            print(f"   Team ID: {signing_config['apple_team_id']}")
        else:
            print_warning("   未设置 APPLE_TEAM_ID - 使用本地开发者证书")
        
        if signing_config["notarization_enabled"]:
            print_success("   公证 (Notarization): 已启用")
        else:
            print_warning("   公证 (Notarization): 未配置 - 用户安装时会有安全警告")
            print("   \n   要启用公证，请设置以下环境变量:")
            print("   export APPLE_TEAM_ID=\"你的 Team ID\"")
            print("   export APPLE_ID=\"你的 Apple ID\"")
            print("   export APPLE_APP_SPECIFIC_PASSWORD=\"app-specific-password\"")
    
    print_success("验证完成")
    return True


# ============================================================================
#                              主函数
# ============================================================================

def main():
    parser = argparse.ArgumentParser(description="AI影视 一键打包脚本")
    parser.add_argument(
        "--platform",
        choices=["mac", "win", "linux"],
        default="mac" if sys.platform == "darwin" else ("win" if sys.platform == "win32" else "linux"),
        help="目标平台 (默认: 当前平台)"
    )
    parser.add_argument(
        "--backend-only",
        action="store_true",
        help="仅打包后端"
    )
    parser.add_argument(
        "--skip-backend",
        action="store_true",
        help="跳过后端打包"
    )
    parser.add_argument(
        "--skip-clean",
        action="store_true",
        help="跳过清理步骤"
    )
    
    args = parser.parse_args()
    
    print_header("AI影视 一键打包")
    print(f"📅 时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"📂 项目: {PROJECT_ROOT}")
    print(f"🖥️  平台: {args.platform}")
    
    start_time = datetime.now()
    
    # 步骤 1: 清理
    if not args.skip_clean:
        if not clean_build_artifacts():
            return 1
    
    # 步骤 2: 打包后端
    if not args.skip_backend:
        if not build_python_backend():
            return 1
    else:
        print_step(2, 5, "跳过后端打包 (使用已有的后端)")
        backend_dir = PYTHON_DIST_DIR / "ai-movie-backend"
        if not backend_dir.exists():
            print_error("后端目录不存在，请先打包后端")
            return 1
    
    # 如果只打包后端，到这里结束
    if args.backend_only:
        print_header("打包完成 (仅后端)")
        return 0
    
    # 步骤 3: 构建前端
    if not build_electron_frontend():
        return 1
    
    # 步骤 4: 打包应用
    if not package_app(args.platform):
        return 1
    
    # 步骤 5: 验证
    if not verify_build(args.platform):
        return 1
    
    # 完成
    elapsed = datetime.now() - start_time
    print_header("🎉 打包完成!")
    print(f"⏱️  耗时: {elapsed.total_seconds():.1f} 秒")
    print(f"📦 输出: {RELEASE_DIR}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
