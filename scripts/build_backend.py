#!/usr/bin/env python3
"""
AI影视 后端打包脚本

使用方式:
    python scripts/build_backend.py
    python scripts/build_backend.py --clean  # 清理后重新打包
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

# 项目根目录
ROOT_DIR = Path(__file__).parent.parent
DIST_DIR = ROOT_DIR / 'dist' / 'backend'
BUILD_DIR = ROOT_DIR / 'build' / 'pyinstaller'
SPEC_FILE = ROOT_DIR / 'backend.spec'


def print_header(text: str):
    """打印标题"""
    print(f"\n{'=' * 60}")
    print(f"  {text}")
    print(f"{'=' * 60}\n")


def clean_build():
    """清理旧构建"""
    print_header("清理旧构建")
    
    dirs_to_clean = [DIST_DIR, BUILD_DIR]
    
    for d in dirs_to_clean:
        if d.exists():
            shutil.rmtree(d)
            print(f"  ✅ 已删除: {d}")
        else:
            print(f"  ⏭️  跳过 (不存在): {d}")


def check_dependencies():
    """检查依赖"""
    print_header("检查依赖")
    
    # 检查 PyInstaller
    try:
        import PyInstaller
        print(f"  ✅ PyInstaller: {PyInstaller.__version__}")
    except ImportError:
        print("  ❌ PyInstaller 未安装")
        print("     请运行: pip install pyinstaller")
        sys.exit(1)
    
    # 检查 spec 文件
    if not SPEC_FILE.exists():
        print(f"  ❌ spec 文件不存在: {SPEC_FILE}")
        sys.exit(1)
    print(f"  ✅ spec 文件: {SPEC_FILE}")
    
    # 检查必要的目录
    required_dirs = [
        ROOT_DIR / 'backend',
        ROOT_DIR / 'agents',
        ROOT_DIR / 'core',
    ]
    
    for d in required_dirs:
        if d.exists():
            print(f"  ✅ 目录存在: {d.name}/")
        else:
            print(f"  ❌ 目录不存在: {d}")
            sys.exit(1)
    
    # 检查配置文件
    config_files = [
        ROOT_DIR / 'data' / 'llm_config.json',
        ROOT_DIR / 'styles' / 'style.json',
    ]
    
    for f in config_files:
        if f.exists():
            print(f"  ✅ 配置文件: {f.name}")
        else:
            print(f"  ⚠️  配置文件不存在: {f} (可能影响运行)")


def run_pyinstaller():
    """运行 PyInstaller"""
    print_header("运行 PyInstaller")
    
    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--clean',
        '--noconfirm',
        '--distpath', str(DIST_DIR),
        '--workpath', str(BUILD_DIR),
        str(SPEC_FILE),
    ]
    
    print(f"  命令: {' '.join(cmd)}")
    print()
    
    result = subprocess.run(cmd, cwd=str(ROOT_DIR))
    
    if result.returncode != 0:
        print("\n  ❌ PyInstaller 打包失败!")
        sys.exit(1)
    
    print("\n  ✅ PyInstaller 打包完成")


def verify_output():
    """验证输出"""
    print_header("验证打包输出")
    
    # 检查可执行文件
    if sys.platform == 'darwin':
        exe_name = 'ai-movie-backend'
        exe_path = DIST_DIR / exe_name
    elif sys.platform == 'win32':
        exe_name = 'ai-movie-backend.exe'
        exe_path = DIST_DIR / exe_name
    else:
        exe_name = 'ai-movie-backend'
        exe_path = DIST_DIR / exe_name
    
    if exe_path.exists():
        size_mb = exe_path.stat().st_size / (1024 * 1024)
        print(f"  ✅ 可执行文件: {exe_path}")
        print(f"     大小: {size_mb:.1f} MB")
    else:
        print(f"  ❌ 可执行文件不存在: {exe_path}")
        sys.exit(1)
    
    # 列出打包目录内容
    print(f"\n  📁 打包目录内容:")
    for item in DIST_DIR.iterdir():
        if item.is_file():
            size = item.stat().st_size / (1024 * 1024)
            print(f"     📄 {item.name} ({size:.1f} MB)")
        else:
            print(f"     📁 {item.name}/")
    
    return exe_path


def main():
    parser = argparse.ArgumentParser(description='AI影视 后端打包脚本')
    parser.add_argument(
        '--clean',
        action='store_true',
        help='清理旧构建后重新打包'
    )
    parser.add_argument(
        '--skip-clean',
        action='store_true',
        help='跳过清理步骤'
    )
    
    args = parser.parse_args()
    
    print("""
╔══════════════════════════════════════════════════════════════╗
║              AI影视 后端打包工具                              ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    print(f"  项目目录: {ROOT_DIR}")
    print(f"  Python: {sys.version}")
    print(f"  平台: {sys.platform}")
    
    # 清理
    if args.clean or not args.skip_clean:
        clean_build()
    
    # 检查依赖
    check_dependencies()
    
    # 打包
    run_pyinstaller()
    
    # 验证
    exe_path = verify_output()
    
    # 完成
    print_header("打包完成!")
    print(f"  可执行文件: {exe_path}")
    print()
    print("  下一步:")
    print(f"    1. 启动后端: {exe_path}")
    print(f"    2. 测试接口: python scripts/test_packaged_backend.py")
    print()


if __name__ == '__main__':
    main()
