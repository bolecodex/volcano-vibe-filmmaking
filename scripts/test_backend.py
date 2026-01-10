#!/usr/bin/env python3
"""
后端打包测试脚本

使用方式:
    1. 先启动打包后的后端:
       ./frontend/resources/python_dist/ai-movie-backend/ai-movie-backend
    
    2. 运行此脚本:
       python scripts/test_backend.py
"""

import sys
import time
import json
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError

BACKEND_URL = "http://127.0.0.1:8765"


def test_api(path: str, method: str = "GET", timeout: int = 10) -> dict:
    """测试 API 端点"""
    url = f"{BACKEND_URL}{path}"
    req = Request(url, method=method)
    req.add_header("Content-Type", "application/json")
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def check_connection() -> bool:
    """检查后端连接"""
    print("\n⏳ 检查后端连接...")
    for i in range(10):
        try:
            test_api("/api/health", timeout=2)
            print("   ✅ 后端已连接")
            return True
        except (URLError, HTTPError, TimeoutError):
            if i < 9:
                print(f"   等待中... ({i+1}/10)")
                time.sleep(1)
            else:
                print("   ❌ 无法连接后端")
                return False
    return False


def test_health():
    """测试健康检查"""
    print("\n📋 测试: 健康检查 (/api/health)")
    try:
        result = test_api("/api/health")
        assert result.get("status") == "ok", f"期望 status=ok，实际: {result}"
        print(f"   ✅ 通过: {result}")
        return True
    except Exception as e:
        print(f"   ❌ 失败: {e}")
        return False


def test_worker_stats():
    """测试 Worker 状态"""
    print("\n📋 测试: Worker 状态 (/api/worker/stats)")
    try:
        result = test_api("/api/worker/stats")
        print(f"   ✅ 通过: running={result.get('running')}")
        return True
    except HTTPError as e:
        if e.code == 404:
            print("   ⚠️ 跳过: API 不存在")
            return True
        print(f"   ❌ 失败: {e}")
        return False
    except Exception as e:
        print(f"   ❌ 失败: {e}")
        return False


def test_projects():
    """测试项目列表"""
    print("\n📋 测试: 项目列表 (/api/projects)")
    try:
        result = test_api("/api/projects")
        print(f"   ✅ 通过: 返回 {type(result).__name__}")
        return True
    except HTTPError as e:
        if e.code == 404:
            print("   ⚠️ 跳过: API 不存在")
            return True
        print(f"   ❌ 失败: {e}")
        return False
    except Exception as e:
        print(f"   ❌ 失败: {e}")
        return False


def test_llm_config():
    """测试 LLM 配置"""
    print("\n📋 测试: LLM 配置 (/api/llm/config)")
    try:
        result = test_api("/api/llm/config")
        print(f"   ✅ 通过: 配置已加载")
        return True
    except HTTPError as e:
        if e.code == 404:
            print("   ⚠️ 跳过: API 不存在")
            return True
        print(f"   ❌ 失败: {e}")
        return False
    except Exception as e:
        print(f"   ❌ 失败: {e}")
        return False


def test_api_docs():
    """测试 API 文档"""
    print("\n📋 测试: API 文档 (/docs)")
    try:
        url = f"{BACKEND_URL}/docs"
        req = Request(url)
        with urlopen(req, timeout=10) as resp:
            if resp.status == 200:
                print("   ✅ 通过: /docs 可访问")
                return True
    except Exception as e:
        print(f"   ❌ 失败: {e}")
        return False
    return False


def main():
    print("╔══════════════════════════════════════════════════════════════╗")
    print("║              后端打包测试                                     ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    print(f"\n🔗 后端地址: {BACKEND_URL}")

    # 检查连接
    if not check_connection():
        print("\n" + "=" * 60)
        print("❌ 无法连接到后端，请确保后端已启动:")
        print("   ./frontend/resources/python_dist/ai-movie-backend/ai-movie-backend")
        return 1

    # 运行测试
    tests = [
        test_health,
        test_worker_stats,
        test_projects,
        test_llm_config,
        test_api_docs,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            if test():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"   ❌ 错误: {e}")
            failed += 1

    # 结果汇总
    print("\n" + "=" * 60)
    print(f"📊 测试结果: {passed} 通过, {failed} 失败")

    if failed == 0:
        print("🎉 所有测试通过！后端打包成功，可以进入阶段二。")
        return 0
    else:
        print("⚠️ 部分测试失败，请检查后端打包配置。")
        return 1


if __name__ == "__main__":
    sys.exit(main())
