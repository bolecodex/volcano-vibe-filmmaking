#!/usr/bin/env python3
"""
测试打包后的后端服务

使用方式:
    1. 先启动打包后的后端: ./dist/backend/ai-movie-backend
    2. 运行此测试脚本: python scripts/test_packaged_backend.py
    
选项:
    --url URL    后端地址 (默认: http://127.0.0.1:8765)
    --wait       等待后端启动
"""

import argparse
import sys
import time
import json
import urllib.request
import urllib.error
from typing import Tuple, Any, Optional


def make_request(
    url: str, 
    method: str = "GET", 
    data: dict = None,
    timeout: int = 30
) -> Tuple[int, Any]:
    """发送 HTTP 请求"""
    req = urllib.request.Request(url, method=method)
    
    if data:
        req.add_header('Content-Type', 'application/json')
        req.data = json.dumps(data).encode('utf-8')
    
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode('utf-8')
            try:
                return resp.status, json.loads(body)
            except json.JSONDecodeError:
                return resp.status, body
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8') if e.fp else ""
        try:
            return e.code, json.loads(body)
        except json.JSONDecodeError:
            return e.code, body
    except urllib.error.URLError as e:
        raise ConnectionError(f"无法连接: {e.reason}")


class BackendTester:
    """后端测试器"""
    
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip('/')
        self.passed = 0
        self.failed = 0
        self.warnings = 0
    
    def test(self, name: str, path: str, expected_status: int = 200, 
             method: str = "GET", data: dict = None,
             check_fn: callable = None) -> bool:
        """运行单个测试"""
        print(f"\n📋 测试: {name}")
        print(f"   {method} {path}")
        
        try:
            url = f"{self.base_url}{path}"
            status, response = make_request(url, method, data)
            
            # 检查状态码
            if status != expected_status:
                print(f"   ❌ 状态码错误: 期望 {expected_status}, 实际 {status}")
                self.failed += 1
                return False
            
            # 自定义检查
            if check_fn:
                try:
                    check_fn(response)
                except AssertionError as e:
                    print(f"   ❌ 检查失败: {e}")
                    self.failed += 1
                    return False
            
            # 打印响应摘要
            if isinstance(response, dict):
                # 只显示关键字段
                summary = {k: v for k, v in list(response.items())[:5]}
                print(f"   ✅ 响应: {summary}")
            else:
                print(f"   ✅ 响应长度: {len(str(response))} 字符")
            
            self.passed += 1
            return True
            
        except ConnectionError as e:
            print(f"   ❌ 连接失败: {e}")
            self.failed += 1
            return False
        except Exception as e:
            print(f"   ❌ 错误: {e}")
            self.failed += 1
            return False
    
    def wait_for_backend(self, max_retries: int = 30, interval: float = 1.0) -> bool:
        """等待后端启动"""
        print(f"\n⏳ 等待后端启动...")
        print(f"   地址: {self.base_url}")
        
        for i in range(max_retries):
            try:
                url = f"{self.base_url}/api/health"
                status, _ = make_request(url, timeout=5)
                if status == 200:
                    print(f"   ✅ 后端已就绪 (尝试 {i+1}/{max_retries})")
                    return True
            except Exception:
                pass
            
            if i < max_retries - 1:
                print(f"   等待中... ({i+1}/{max_retries})")
                time.sleep(interval)
        
        print(f"   ❌ 后端启动超时")
        return False
    
    def run_all_tests(self) -> bool:
        """运行所有测试"""
        print("\n" + "=" * 60)
        print("  开始测试")
        print("=" * 60)
        
        # 1. 健康检查
        self.test(
            "健康检查",
            "/api/health",
            check_fn=lambda r: (
                assert_(r.get("status") == "ok", f"status 应为 ok, 实际: {r.get('status')}"),
                assert_(r.get("python_backend") == True, "python_backend 应为 True"),
            )
        )
        
        # 2. Worker 状态
        self.test(
            "Worker 状态",
            "/api/worker/stats",
            check_fn=lambda r: (
                assert_("running" in r, "响应应包含 running 字段"),
                assert_("task_types" in r, "响应应包含 task_types 字段"),
            )
        )
        
        # 3. OpenAPI 文档
        self.test(
            "OpenAPI Schema",
            "/openapi.json",
            check_fn=lambda r: assert_("paths" in r, "应包含 paths")
        )
        
        # 4. 项目列表
        self.test(
            "项目列表",
            "/api/projects",
        )
        
        # 5. LLM 设置
        self.test(
            "LLM 设置",
            "/api/llm/settings",
        )
        
        # 6. 静态文件服务
        # 注意：目录列表返回 404 是正常的（Starlette 默认禁止目录列表）
        # 实际文件访问才是关键测试
        print(f"\n📋 测试: 静态文件服务")
        try:
            # 检查静态路由是否已挂载
            url = f"{self.base_url}/api/debug/paths"
            status, data = make_request(url)
            if status == 200:
                routes = data.get("mounted_routes", [])
                has_static = "/static/output" in routes or "/static/data" in routes
                if has_static:
                    print(f"   ✅ 静态文件服务已挂载")
                    self.passed += 1
                else:
                    print(f"   ⚠️  静态文件服务未挂载")
                    self.warnings += 1
            else:
                # debug/paths 接口不存在，回退到旧测试
                url = f"{self.base_url}/static/output/"
                status, _ = make_request(url)
                # 404 表示目录列表被禁止（正常）
                print(f"   ⚠️  静态文件目录访问状态: {status} (目录列表禁止是正常的)")
                self.warnings += 1
        except Exception as e:
            print(f"   ⚠️  静态文件服务检查失败: {e}")
            self.warnings += 1
        
        return self.failed == 0
    
    def print_summary(self):
        """打印测试摘要"""
        print("\n" + "=" * 60)
        print("  测试结果汇总")
        print("=" * 60)
        print(f"\n  ✅ 通过: {self.passed}")
        print(f"  ❌ 失败: {self.failed}")
        print(f"  ⚠️  警告: {self.warnings}")
        
        if self.failed == 0:
            print("\n  🎉 所有测试通过！")
            print("     后端打包验证成功，可以进行 Electron 集成。")
        else:
            print("\n  ⚠️  部分测试失败")
            print("     请检查后端打包配置和日志。")


def assert_(condition: bool, message: str):
    """断言辅助函数"""
    if not condition:
        raise AssertionError(message)


def main():
    parser = argparse.ArgumentParser(description='测试打包后的后端服务')
    parser.add_argument(
        '--url',
        default='http://127.0.0.1:8765',
        help='后端地址 (默认: http://127.0.0.1:8765)'
    )
    parser.add_argument(
        '--wait',
        action='store_true',
        help='等待后端启动'
    )
    parser.add_argument(
        '--wait-timeout',
        type=int,
        default=30,
        help='等待超时秒数 (默认: 30)'
    )
    
    args = parser.parse_args()
    
    print("""
╔══════════════════════════════════════════════════════════════╗
║              AI影视 后端打包测试                              ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    print(f"  后端地址: {args.url}")
    
    tester = BackendTester(args.url)
    
    # 等待后端
    if args.wait:
        if not tester.wait_for_backend(max_retries=args.wait_timeout):
            print("\n❌ 无法连接到后端，请确保后端已启动")
            print(f"   启动命令: ./dist/backend/ai-movie-backend")
            sys.exit(1)
    else:
        # 快速检查连接
        try:
            make_request(f"{args.url}/api/health", timeout=5)
        except Exception:
            print("\n❌ 无法连接到后端")
            print(f"   请先启动后端: ./dist/backend/ai-movie-backend")
            print(f"   或使用 --wait 参数等待后端启动")
            sys.exit(1)
    
    # 运行测试
    success = tester.run_all_tests()
    
    # 打印摘要
    tester.print_summary()
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
