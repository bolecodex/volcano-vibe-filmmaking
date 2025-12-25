#!/usr/bin/env python3
"""
环境检查脚本
用于验证开发环境是否满足项目要求
"""

import sys
import importlib.metadata
from typing import Tuple

# 最低 Python 版本要求
REQUIRED_PYTHON: Tuple[int, int] = (3, 11)

# 包版本要求 (包名: 最低版本)
REQUIRED_PACKAGES = {
    "langchain": "1.0.0",
    "langgraph": "1.0.0",
    "deepagents": "0.3.0",
    "python-dotenv": "1.0.0",
}

# 可选包
OPTIONAL_PACKAGES = {
    "langchain-anthropic": "1.0.0",
    "langchain-openai": "0.1.0",
}


def version_tuple(version_str: str) -> Tuple[int, ...]:
    """将版本字符串转换为元组以便比较"""
    # 处理 rc、dev 等后缀
    version_str = version_str.split("rc")[0].split("dev")[0].split("a")[0].split("b")[0]
    return tuple(int(x) for x in version_str.strip().split("."))


def check_python_version() -> bool:
    """检查 Python 版本"""
    print("\n📌 Python 版本检查")
    print("-" * 40)
    
    current = sys.version_info[:2]
    full_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    
    if current < REQUIRED_PYTHON:
        print(f"❌ Python 版本过低: {full_version}")
        print(f"   需要: Python {REQUIRED_PYTHON[0]}.{REQUIRED_PYTHON[1]}+")
        print(f"\n💡 提示: 请使用 python3.11 或更高版本运行此脚本")
        return False
    
    print(f"✅ Python {full_version}")
    print(f"   路径: {sys.executable}")
    return True


def check_pip_version() -> bool:
    """检查 pip 版本"""
    print("\n📌 pip 版本检查")
    print("-" * 40)
    
    try:
        pip_version = importlib.metadata.version("pip")
        print(f"✅ pip {pip_version}")
        return True
    except importlib.metadata.PackageNotFoundError:
        print("❌ pip 未找到")
        return False


def check_required_packages() -> bool:
    """检查必需的包"""
    print("\n📌 必需依赖检查")
    print("-" * 40)
    
    all_ok = True
    for pkg, min_ver in REQUIRED_PACKAGES.items():
        try:
            installed = importlib.metadata.version(pkg)
            if version_tuple(installed) >= version_tuple(min_ver):
                print(f"✅ {pkg}: {installed}")
            else:
                print(f"⚠️  {pkg}: {installed} (需要 >={min_ver})")
                all_ok = False
        except importlib.metadata.PackageNotFoundError:
            print(f"❌ {pkg}: 未安装 (需要 >={min_ver})")
            all_ok = False
    
    return all_ok


def check_optional_packages() -> None:
    """检查可选的包"""
    print("\n📌 可选依赖检查")
    print("-" * 40)
    
    for pkg, min_ver in OPTIONAL_PACKAGES.items():
        try:
            installed = importlib.metadata.version(pkg)
            if version_tuple(installed) >= version_tuple(min_ver):
                print(f"✅ {pkg}: {installed}")
            else:
                print(f"⚠️  {pkg}: {installed} (建议 >={min_ver})")
        except importlib.metadata.PackageNotFoundError:
            print(f"⬚  {pkg}: 未安装 (可选)")


def print_header() -> None:
    """打印报告头部"""
    print("=" * 50)
    print("       🔍 开发环境检查报告")
    print("=" * 50)


def print_footer(success: bool) -> None:
    """打印报告底部"""
    print("\n" + "=" * 50)
    if success:
        print("✅ 环境检查通过！可以正常运行项目。")
    else:
        print("❌ 环境检查失败，请修复上述问题。")
        print("\n💡 修复建议:")
        print("   1. 确保使用 Python 3.11+")
        print("   2. 运行: pip3.11 install -r requirements.txt")
        print("   3. 或创建虚拟环境:")
        print("      python3.11 -m venv .venv")
        print("      source .venv/bin/activate")
        print("      pip install -r requirements.txt")
    print("=" * 50)


def main() -> int:
    """主函数"""
    print_header()
    
    # 执行检查
    py_ok = check_python_version()
    pip_ok = check_pip_version()
    pkg_ok = check_required_packages()
    check_optional_packages()  # 可选包不影响结果
    
    # 汇总结果
    success = py_ok and pip_ok and pkg_ok
    print_footer(success)
    
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())

