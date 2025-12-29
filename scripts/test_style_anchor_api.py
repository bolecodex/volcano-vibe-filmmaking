#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
风格锚点 API 测试脚本

测试所有风格锚点相关的 API 接口，并生成详细的测试报告。

使用方法:
    1. 确保后端服务已启动: python -m backend.server
    2. 确保已打开目标项目
    3. 运行测试: python scripts/test_style_anchor_api.py

环境变量:
    API_BASE_URL: API 基础地址 (默认: http://127.0.0.1:8765)
"""

import os
import sys
import json
import time
import requests
from datetime import datetime
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field


# ============ 配置 ============

API_BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8765")
STYLE_ANCHOR_BASE = f"{API_BASE_URL}/api/style-anchor"

# 测试超时时间（秒）
TIMEOUT = 30


# ============ 数据模型 ============

@dataclass
class TestResult:
    """单个测试结果"""
    endpoint: str
    method: str
    description: str
    success: bool
    status_code: Optional[int] = None
    response_time_ms: float = 0.0
    request_body: Optional[Dict] = None
    response_body: Optional[Dict] = None
    error_message: Optional[str] = None
    
    def to_dict(self) -> Dict:
        return {
            "endpoint": self.endpoint,
            "method": self.method,
            "description": self.description,
            "success": self.success,
            "status_code": self.status_code,
            "response_time_ms": round(self.response_time_ms, 2),
            "request_body": self.request_body,
            "response_body": self.response_body,
            "error_message": self.error_message,
        }


@dataclass
class TestReport:
    """测试报告"""
    title: str
    timestamp: str
    api_base_url: str
    total_tests: int = 0
    passed_tests: int = 0
    failed_tests: int = 0
    skipped_tests: int = 0
    total_time_ms: float = 0.0
    results: List[TestResult] = field(default_factory=list)
    
    def add_result(self, result: TestResult):
        self.results.append(result)
        self.total_tests += 1
        if result.success:
            self.passed_tests += 1
        else:
            self.failed_tests += 1
        self.total_time_ms += result.response_time_ms
    
    def skip_test(self, endpoint: str, method: str, description: str, reason: str):
        result = TestResult(
            endpoint=endpoint,
            method=method,
            description=description,
            success=False,
            error_message=f"跳过: {reason}",
        )
        self.results.append(result)
        self.total_tests += 1
        self.skipped_tests += 1
    
    @property
    def pass_rate(self) -> float:
        if self.total_tests == 0:
            return 0.0
        return (self.passed_tests / self.total_tests) * 100
    
    def to_dict(self) -> Dict:
        return {
            "title": self.title,
            "timestamp": self.timestamp,
            "api_base_url": self.api_base_url,
            "summary": {
                "total_tests": self.total_tests,
                "passed_tests": self.passed_tests,
                "failed_tests": self.failed_tests,
                "skipped_tests": self.skipped_tests,
                "pass_rate": f"{self.pass_rate:.1f}%",
                "total_time_ms": round(self.total_time_ms, 2),
            },
            "results": [r.to_dict() for r in self.results],
        }


# ============ 测试工具 ============

class StyleAnchorApiTester:
    """风格锚点 API 测试器"""
    
    def __init__(self, base_url: str = STYLE_ANCHOR_BASE):
        self.base_url = base_url
        self.session = requests.Session()
        self.report = TestReport(
            title="风格锚点 API 测试报告",
            timestamp=datetime.now().isoformat(),
            api_base_url=base_url,
        )
        # 保存状态供后续测试使用
        self.style_anchor_exists = False
        self.has_violations = False
    
    def _request(
        self,
        method: str,
        endpoint: str,
        description: str,
        params: Optional[Dict] = None,
        json_data: Optional[Dict] = None,
        expected_success: bool = True,
    ) -> TestResult:
        """发送请求并记录结果"""
        url = f"{self.base_url}{endpoint}"
        
        start_time = time.time()
        try:
            response = self.session.request(
                method=method,
                url=url,
                params=params,
                json=json_data,
                timeout=TIMEOUT,
            )
            elapsed_ms = (time.time() - start_time) * 1000
            
            # 尝试解析 JSON 响应
            try:
                response_body = response.json()
            except:
                response_body = {"raw": response.text[:500]}
            
            # 判断成功条件
            api_success = response_body.get("success", False) if isinstance(response_body, dict) else False
            is_success = response.status_code < 400 and (api_success or not expected_success)
            
            result = TestResult(
                endpoint=endpoint,
                method=method,
                description=description,
                success=is_success,
                status_code=response.status_code,
                response_time_ms=elapsed_ms,
                request_body=json_data,
                response_body=response_body,
                error_message=None if is_success else response_body.get("detail", response_body.get("message", "请求失败")),
            )
            
        except requests.exceptions.ConnectionError:
            result = TestResult(
                endpoint=endpoint,
                method=method,
                description=description,
                success=False,
                response_time_ms=(time.time() - start_time) * 1000,
                request_body=json_data,
                error_message="连接失败: 请确保后端服务已启动",
            )
        except requests.exceptions.Timeout:
            result = TestResult(
                endpoint=endpoint,
                method=method,
                description=description,
                success=False,
                response_time_ms=(time.time() - start_time) * 1000,
                request_body=json_data,
                error_message=f"请求超时 ({TIMEOUT}s)",
            )
        except Exception as e:
            result = TestResult(
                endpoint=endpoint,
                method=method,
                description=description,
                success=False,
                response_time_ms=(time.time() - start_time) * 1000,
                request_body=json_data,
                error_message=str(e),
            )
        
        self.report.add_result(result)
        return result
    
    # ============ 测试用例 ============
    
    def test_01_status(self):
        """测试获取风格锚点状态"""
        result = self._request(
            method="GET",
            endpoint="/status",
            description="获取风格锚点状态",
        )
        if result.success and result.response_body:
            self.style_anchor_exists = result.response_body.get("exists", False)
        return result
    
    def test_02_get_style_anchor(self):
        """测试获取风格锚点详情"""
        result = self._request(
            method="GET",
            endpoint="",
            description="获取风格锚点详情",
        )
        return result
    
    def test_03_check_dependencies(self):
        """测试检查依赖项"""
        result = self._request(
            method="GET",
            endpoint="/dependencies",
            description="检查依赖项",
        )
        return result
    
    def test_04_validate(self):
        """测试验证风格锚点"""
        if not self.style_anchor_exists:
            self.report.skip_test(
                endpoint="/validate",
                method="POST",
                description="验证风格锚点",
                reason="风格锚点不存在",
            )
            return None
        
        result = self._request(
            method="POST",
            endpoint="/validate",
            description="验证风格锚点",
        )
        if result.success and result.response_body:
            violations = result.response_body.get("violations", [])
            self.has_violations = len(violations) > 0
        return result
    
    def test_05_update_anchor_line(self):
        """测试更新锚点句"""
        if not self.style_anchor_exists:
            self.report.skip_test(
                endpoint="/anchor-line",
                method="PUT",
                description="更新锚点句",
                reason="风格锚点不存在",
            )
            return None
        
        # 使用一个有效的测试锚点句 (25-60字)
        test_anchor_line = "赛博朋克风格，霓虹灯与暗色调交织，冷酷都市背景下的高科技低生活美学"
        
        result = self._request(
            method="PUT",
            endpoint="/anchor-line",
            description="更新锚点句",
            json_data={"anchor_line": test_anchor_line},
        )
        return result
    
    def test_06_update_dimension(self):
        """测试更新单个维度"""
        if not self.style_anchor_exists:
            self.report.skip_test(
                endpoint="/dimension",
                method="PUT",
                description="更新单个维度",
                reason="风格锚点不存在",
            )
            return None
        
        result = self._request(
            method="PUT",
            endpoint="/dimension",
            description="更新单个维度",
            json_data={
                "dimension_key": "main_style",
                "dimension_value": "写实风格",
            },
        )
        return result
    
    def test_07_update_dimensions_batch(self):
        """测试批量更新维度"""
        if not self.style_anchor_exists:
            self.report.skip_test(
                endpoint="/dimensions",
                method="PUT",
                description="批量更新维度",
                reason="风格锚点不存在",
            )
            return None
        
        result = self._request(
            method="PUT",
            endpoint="/dimensions",
            description="批量更新维度",
            json_data={
                "main_style": "赛博朋克",
                "lighting": "霓虹灯光",
                "color_palette": "冷色调",
            },
        )
        return result
    
    def test_08_update_confidence(self):
        """测试更新置信度"""
        if not self.style_anchor_exists:
            self.report.skip_test(
                endpoint="/confidence",
                method="PUT",
                description="更新置信度",
                reason="风格锚点不存在",
            )
            return None
        
        result = self._request(
            method="PUT",
            endpoint="/confidence",
            description="更新置信度",
            json_data={"confidence": 0.85},
        )
        return result
    
    def test_09_fix(self):
        """测试修正风格锚点"""
        if not self.style_anchor_exists:
            self.report.skip_test(
                endpoint="/fix",
                method="POST",
                description="修正风格锚点",
                reason="风格锚点不存在",
            )
            return None
        
        result = self._request(
            method="POST",
            endpoint="/fix",
            description="修正风格锚点",
        )
        return result
    
    def test_10_regenerate(self):
        """测试重新生成锚点句"""
        if not self.style_anchor_exists:
            self.report.skip_test(
                endpoint="/regenerate",
                method="POST",
                description="重新生成锚点句",
                reason="风格锚点不存在",
            )
            return None
        
        result = self._request(
            method="POST",
            endpoint="/regenerate",
            description="重新生成锚点句",
        )
        return result
    
    def test_11_run_async(self):
        """测试异步运行风格提取"""
        result = self._request(
            method="POST",
            endpoint="/run",
            description="异步运行风格提取",
            params={"mode": "auto"},
        )
        return result
    
    def test_12_run_sync(self):
        """测试同步运行风格提取"""
        # 注意：同步运行可能耗时较长
        result = self._request(
            method="POST",
            endpoint="/run/sync",
            description="同步运行风格提取",
            params={"mode": "quick"},
        )
        return result
    
    def test_13_delete(self):
        """测试删除风格锚点 (可选，默认不执行)"""
        # 默认跳过删除测试以避免破坏数据
        self.report.skip_test(
            endpoint="",
            method="DELETE",
            description="删除风格锚点",
            reason="保护性跳过，避免删除数据",
        )
        return None
        
        # 如需测试删除，取消下面的注释:
        # result = self._request(
        #     method="DELETE",
        #     endpoint="",
        #     description="删除风格锚点",
        # )
        # return result
    
    def run_all_tests(self, skip_slow: bool = False, skip_destructive: bool = True):
        """运行所有测试"""
        print("=" * 60)
        print("🧪 风格锚点 API 测试")
        print("=" * 60)
        print(f"📍 API 地址: {self.base_url}")
        print(f"🕐 开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("-" * 60)
        
        # 按顺序运行测试
        tests = [
            ("test_01_status", "获取状态"),
            ("test_02_get_style_anchor", "获取详情"),
            ("test_03_check_dependencies", "检查依赖"),
            ("test_04_validate", "验证锚点"),
            ("test_05_update_anchor_line", "更新锚点句"),
            ("test_06_update_dimension", "更新单个维度"),
            ("test_07_update_dimensions_batch", "批量更新维度"),
            ("test_08_update_confidence", "更新置信度"),
            ("test_09_fix", "修正锚点"),
            ("test_10_regenerate", "重新生成"),
        ]
        
        # 可选的耗时测试
        if not skip_slow:
            tests.extend([
                ("test_11_run_async", "异步运行"),
                ("test_12_run_sync", "同步运行"),
            ])
        
        # 可选的破坏性测试
        if not skip_destructive:
            tests.append(("test_13_delete", "删除锚点"))
        
        for test_method, test_name in tests:
            print(f"▶ 测试: {test_name}...", end=" ")
            sys.stdout.flush()
            
            method = getattr(self, test_method)
            result = method()
            
            if result is None:
                print("⏭ 跳过")
            elif result.success:
                print(f"✅ 通过 ({result.response_time_ms:.0f}ms)")
            else:
                print(f"❌ 失败 - {result.error_message}")
        
        print("-" * 60)
        return self.report
    
    def generate_markdown_report(self) -> str:
        """生成 Markdown 格式的测试报告"""
        report = self.report
        lines = [
            f"# {report.title}",
            "",
            f"**测试时间**: {report.timestamp}",
            f"**API 地址**: `{report.api_base_url}`",
            "",
            "## 📊 测试摘要",
            "",
            "| 指标 | 值 |",
            "|------|-----|",
            f"| 总测试数 | {report.total_tests} |",
            f"| 通过数 | {report.passed_tests} |",
            f"| 失败数 | {report.failed_tests} |",
            f"| 跳过数 | {report.skipped_tests} |",
            f"| 通过率 | {report.pass_rate:.1f}% |",
            f"| 总耗时 | {report.total_time_ms:.0f}ms |",
            "",
            "## 📋 测试详情",
            "",
        ]
        
        # 按端点分组
        for result in report.results:
            status_icon = "✅" if result.success else ("⏭" if "跳过" in (result.error_message or "") else "❌")
            lines.append(f"### {status_icon} {result.method} `{result.endpoint or '/'}`")
            lines.append("")
            lines.append(f"**描述**: {result.description}")
            
            if result.status_code:
                lines.append(f"**状态码**: {result.status_code}")
            if result.response_time_ms > 0:
                lines.append(f"**响应时间**: {result.response_time_ms:.0f}ms")
            
            if result.error_message and not result.success:
                lines.append(f"**错误**: {result.error_message}")
            
            if result.request_body:
                lines.append("")
                lines.append("**请求体**:")
                lines.append("```json")
                lines.append(json.dumps(result.request_body, ensure_ascii=False, indent=2))
                lines.append("```")
            
            if result.response_body and result.success:
                lines.append("")
                lines.append("**响应**:")
                lines.append("```json")
                # 截断过长的响应
                response_str = json.dumps(result.response_body, ensure_ascii=False, indent=2)
                if len(response_str) > 1000:
                    response_str = response_str[:1000] + "\n... (已截断)"
                lines.append(response_str)
                lines.append("```")
            
            lines.append("")
        
        # 结论
        lines.extend([
            "## 🎯 结论",
            "",
        ])
        
        if report.pass_rate == 100:
            lines.append("✅ **所有测试通过！** API 功能正常。")
        elif report.pass_rate >= 80:
            lines.append(f"⚠️ **大部分测试通过** ({report.pass_rate:.0f}%)，部分功能需要检查。")
        else:
            lines.append(f"❌ **测试失败率较高** (通过率 {report.pass_rate:.0f}%)，请检查 API 服务和项目状态。")
        
        return "\n".join(lines)


# ============ 主入口 ============

def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="风格锚点 API 测试")
    parser.add_argument("--skip-slow", action="store_true", help="跳过耗时测试(run_sync)")
    parser.add_argument("--include-delete", action="store_true", help="包含删除测试(危险)")
    parser.add_argument("--output", "-o", type=str, help="输出报告文件路径")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式")
    args = parser.parse_args()
    
    # 运行测试
    tester = StyleAnchorApiTester()
    report = tester.run_all_tests(
        skip_slow=args.skip_slow,
        skip_destructive=not args.include_delete,
    )
    
    # 生成报告
    print("\n" + "=" * 60)
    print("📄 测试报告")
    print("=" * 60)
    
    if args.json:
        report_content = json.dumps(report.to_dict(), ensure_ascii=False, indent=2)
    else:
        report_content = tester.generate_markdown_report()
    
    # 输出报告
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(report_content)
        print(f"✅ 报告已保存到: {args.output}")
    else:
        print(report_content)
    
    # 返回退出码
    sys.exit(0 if report.pass_rate >= 80 else 1)


if __name__ == "__main__":
    main()
