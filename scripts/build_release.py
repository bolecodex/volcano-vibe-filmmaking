#!/usr/bin/env python3
"""
🚀 速推AI 一键打包脚本

使用方式:
    # 完整打包 (后端 + 前端 + 安装包 + 公证)
    python scripts/build_release.py
    
    # 仅打包后端
    python scripts/build_release.py --backend-only
    
    # 跳过后端打包 (使用已有的后端)
    python scripts/build_release.py --skip-backend
    
    # 跳过公证 (仅打包不公证)
    python scripts/build_release.py --skip-notarize
    
    # 指定平台
    python scripts/build_release.py --platform mac
    python scripts/build_release.py --platform win
    python scripts/build_release.py --platform linux

macOS 签名和公证环境变量 (正式发布时需要):
    export APPLE_TEAM_ID="你的 Team ID"
    export APPLE_ID="你的 Apple ID 邮箱"
    export APPLE_APP_SPECIFIC_PASSWORD="app-specific-password"
    
    # 或者使用 XC_ 前缀:
    export XC_APPLE_TEAM_ID="你的 Team ID"
    export XC_APPLE_ID="你的 Apple ID 邮箱"
    export XC_APPLE_APP_SPECIFIC_PASSWORD="app-specific-password"
"""

import os
import sys
import subprocess
import argparse
import shutil
import time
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

# 应用名称
APP_NAME = "速推AI"

# 总步骤数
TOTAL_STEPS = 6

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


def print_info(text: str):
    print(f"{Colors.BLUE}ℹ️  {text}{Colors.ENDC}")


def run_command(cmd: list, cwd: Path = None, env: dict = None, capture_output: bool = False) -> tuple:
    """运行命令并返回 (是否成功, 输出)"""
    try:
        full_env = os.environ.copy()
        if env:
            full_env.update(env)
        
        result = subprocess.run(
            cmd,
            cwd=cwd or PROJECT_ROOT,
            env=full_env,
            check=True,
            capture_output=capture_output,
            text=True if capture_output else None
        )
        return True, result.stdout if capture_output else ""
    except subprocess.CalledProcessError as e:
        print_error(f"命令执行失败: {' '.join(cmd)}")
        if capture_output and e.stderr:
            print(f"   错误输出: {e.stderr}")
        return False, e.stderr if capture_output else ""


# ============================================================================
#                              环境变量获取
# ============================================================================

def get_env_var(name: str, xc_name: str = None) -> str:
    """获取环境变量，支持 XC_ 前缀"""
    value = os.environ.get(name)
    if not value and xc_name:
        value = os.environ.get(xc_name)
    return value


def get_signing_config() -> dict:
    """获取签名和公证配置"""
    config = {
        "apple_team_id": get_env_var("APPLE_TEAM_ID", "XC_APPLE_TEAM_ID"),
        "apple_id": get_env_var("APPLE_ID", "XC_APPLE_ID"),
        "apple_password": get_env_var("APPLE_APP_SPECIFIC_PASSWORD", "XC_APPLE_APP_SPECIFIC_PASSWORD"),
        "signing_identity": get_env_var("SIGNING_IDENTITY", "APPLE_SIGNING_IDENTITY") or "yi liu (3DP337K4T3)",
    }
    
    # 检查是否配置了公证
    config["notarization_enabled"] = all([
        config["apple_id"], 
        config["apple_password"], 
        config["apple_team_id"]
    ])
    
    return config


# ============================================================================
#                              打包步骤
# ============================================================================

def clean_build_artifacts():
    """清理旧的构建产物"""
    print_step(1, TOTAL_STEPS, "清理旧的构建产物...")
    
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
    print_step(2, TOTAL_STEPS, "打包 Python 后端 (PyInstaller)...")
    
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
    
    success, _ = run_command(cmd)
    if not success:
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
    print_step(3, TOTAL_STEPS, "构建 Electron 前端...")
    
    # 检查 node_modules
    node_modules = FRONTEND_DIR / "node_modules"
    if not node_modules.exists():
        print("   安装依赖...")
        success, _ = run_command(["npm", "install"], cwd=FRONTEND_DIR)
        if not success:
            return False
    
    # 构建前端
    success, _ = run_command(["npm", "run", "build"], cwd=FRONTEND_DIR)
    if not success:
        return False
    
    print_success("前端构建完成")
    return True


def package_app(platform: str):
    """打包应用"""
    print_step(4, TOTAL_STEPS, f"打包应用 ({platform})...")
    
    platform_map = {
        "mac": ["npm", "run", "package:mac"],
        "win": ["npm", "run", "package:win"],
        "linux": ["npm", "run", "package:linux"],
    }
    
    if platform not in platform_map:
        print_error(f"不支持的平台: {platform}")
        return False
    
    success, _ = run_command(platform_map[platform], cwd=FRONTEND_DIR)
    if not success:
        return False
    
    print_success(f"{platform} 平台打包完成")
    return True


def find_app_path() -> Path:
    """查找打包后的 .app 路径"""
    # 尝试不同的目录名
    possible_dirs = [
        RELEASE_DIR / "mac-arm64",
        RELEASE_DIR / "mac-x64",
        RELEASE_DIR / "mac-universal",
        RELEASE_DIR / "mac",
    ]
    
    for dir_path in possible_dirs:
        if dir_path.exists():
            app_path = dir_path / f"{APP_NAME}.app"
            if app_path.exists():
                return app_path
    
    return None


def find_dmg_path() -> Path:
    """查找打包后的 .dmg 路径"""
    if not RELEASE_DIR.exists():
        return None
    
    # 查找最新的 dmg 文件
    dmg_files = list(RELEASE_DIR.glob("*.dmg"))
    if not dmg_files:
        return None
    
    # 返回修改时间最新的
    return max(dmg_files, key=lambda f: f.stat().st_mtime)


def notarize_app():
    """公证 macOS 应用"""
    print_step(5, TOTAL_STEPS, "公证 macOS 应用...")
    
    config = get_signing_config()
    
    # 检查公证配置
    if not config["notarization_enabled"]:
        print_warning("未配置公证环境变量，跳过公证步骤")
        print("   要启用公证，请设置以下环境变量:")
        print("   export APPLE_ID=\"你的 Apple ID\"")
        print("   export APPLE_APP_SPECIFIC_PASSWORD=\"应用专用密码\"")
        print("   export APPLE_TEAM_ID=\"团队 ID\"")
        return True  # 不算失败，只是跳过
    
    # 查找 .dmg 文件（notarytool 需要 dmg/zip/pkg 格式）
    dmg_path = find_dmg_path()
    if not dmg_path:
        print_error("找不到 .dmg 文件")
        return False
    
    # 同时查找 .app 用于后续装订票据
    app_path = find_app_path()
    
    print(f"   📦 DMG 路径: {dmg_path}")
    print(f"   🆔 Apple ID: {config['apple_id'][:3]}***{config['apple_id'][-3:]}")
    print(f"   👥 团队 ID: {config['apple_team_id']}")
    
    # 获取 DMG 大小
    try:
        size_mb = dmg_path.stat().st_size / (1024 * 1024)
        print(f"   📏 DMG 大小: {size_mb:.1f} MB")
        if size_mb > 500:
            print("   ⚠️  文件较大，上传可能需要较长时间...")
    except:
        pass
    
    print("   ⏳ 正在提交公证请求，这可能需要 10-30 分钟...")
    
    # 使用 xcrun notarytool 进行公证
    cmd = [
        "xcrun", "notarytool", "submit",
        str(dmg_path),
        "--apple-id", config["apple_id"],
        "--password", config["apple_password"],
        "--team-id", config["apple_team_id"],
        "--wait"  # 等待公证完成
    ]
    
    # 创建进度提示
    start_time = time.time()
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True
    )
    
    # 读取输出
    output_lines = []
    while True:
        line = process.stdout.readline()
        if not line and process.poll() is not None:
            break
        if line:
            output_lines.append(line.strip())
            print(f"   {line.strip()}")
    
    return_code = process.wait()
    elapsed = time.time() - start_time
    
    if return_code != 0:
        print_error(f"公证失败 (耗时 {elapsed:.1f} 秒)")
        return False
    
    print_success(f"公证完成 (耗时 {elapsed:.1f} 秒)")
    
    # 装订票据到 DMG
    print("   📎 正在装订公证票据到 DMG...")
    staple_dmg_cmd = ["xcrun", "stapler", "staple", str(dmg_path)]
    success, _ = run_command(staple_dmg_cmd, capture_output=True)
    
    if success:
        print_success("DMG 票据装订成功")
    else:
        print_warning("DMG 票据装订失败")
    
    # 如果找到 .app，也装订票据
    if app_path:
        print("   📎 正在装订公证票据到 .app...")
        staple_app_cmd = ["xcrun", "stapler", "staple", str(app_path)]
        success, _ = run_command(staple_app_cmd, capture_output=True)
        
        if success:
            print_success(".app 票据装订成功")
        else:
            print_warning(".app 票据装订失败（DMG 已装订）")
    
    return True


def verify_build(platform: str):
    """验证构建结果"""
    print_step(6, TOTAL_STEPS, "验证构建结果...")
    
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
    
    # macOS 验证签名
    if platform == "mac":
        app_path = find_app_path()
        if app_path:
            print("\n🔐 验证签名...")
            verify_cmd = ["codesign", "--verify", "--deep", "--strict", "--verbose=2", str(app_path)]
            success, _ = run_command(verify_cmd, capture_output=True)
            if success:
                print_success("签名验证通过")
            else:
                print_warning("签名验证失败")
            
            # 检查公证状态
            print("\n📋 检查公证状态...")
            spctl_cmd = ["spctl", "--assess", "--verbose=4", "--type", "execute", str(app_path)]
            success, output = run_command(spctl_cmd, capture_output=True)
            if success:
                print_success("公证验证通过 - 应用可以安全分发")
            else:
                print_warning("应用未通过 Gatekeeper 验证")
    
    print_success("验证完成")
    return True


# ============================================================================
#                              主函数
# ============================================================================

def main():
    parser = argparse.ArgumentParser(description="速推AI 一键打包脚本")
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
    parser.add_argument(
        "--skip-notarize",
        action="store_true",
        help="跳过公证步骤"
    )
    
    args = parser.parse_args()
    
    print_header("速推AI 一键打包")
    print(f"📅 时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"📂 项目: {PROJECT_ROOT}")
    print(f"🖥️  平台: {args.platform}")
    
    # 显示签名配置状态
    if args.platform == "mac":
        config = get_signing_config()
        print(f"\n🔐 签名配置:")
        print(f"   签名身份: {config['signing_identity']}")
        if config["notarization_enabled"]:
            print_success("   公证: 已配置")
        else:
            print_warning("   公证: 未配置")
    
    start_time = datetime.now()
    
    # 步骤 1: 清理
    if not args.skip_clean:
        if not clean_build_artifacts():
            return 1
    else:
        print_step(1, TOTAL_STEPS, "跳过清理步骤")
    
    # 步骤 2: 打包后端
    if not args.skip_backend:
        if not build_python_backend():
            return 1
    else:
        print_step(2, TOTAL_STEPS, "跳过后端打包 (使用已有的后端)")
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
    
    # 步骤 5: 公证 (仅 macOS)
    if args.platform == "mac" and not args.skip_notarize:
        if not notarize_app():
            return 1
    else:
        print_step(5, TOTAL_STEPS, "跳过公证步骤")
    
    # 步骤 6: 验证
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
