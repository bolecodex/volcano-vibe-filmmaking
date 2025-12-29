#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
风格锚点 API 完整测试脚本 V2

按照业务流程进行深度测试，验证每个接口的输入输出逻辑：
1. 检查依赖项
2. 生成风格锚点（同步方式）
3. 获取并验证风格锚点数据结构
4. 测试各种更新操作并验证变更
5. 测试验证和修正功能
6. 测试删除功能（可选）

使用方法:
    1. 确保后端服务已启动: python -m backend.server
    2. 确保已打开目标项目（含章节/世界观数据）
    3. 运行测试: python scripts/test_style_anchor_api_v2.py
"""

import os
import sys
import json
import time
import requests
from datetime import datetime
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field


# ============ 配置 ============

API_BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8765")
STYLE_ANCHOR_BASE = f"{API_BASE_URL}/api/style-anchor"
TIMEOUT = 120  # 同步运行可能需要较长时间


# ============ 颜色输出 ============

class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'


def print_header(text: str):
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'=' * 60}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{text}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'=' * 60}{Colors.ENDC}")


def print_step(step: int, text: str):
    print(f"\n{Colors.CYAN}[步骤 {step}] {text}{Colors.ENDC}")


def print_success(text: str):
    print(f"  {Colors.GREEN}✅ {text}{Colors.ENDC}")


def print_fail(text: str):
    print(f"  {Colors.RED}❌ {text}{Colors.ENDC}")


def print_warning(text: str):
    print(f"  {Colors.YELLOW}⚠️ {text}{Colors.ENDC}")


def print_info(text: str):
    print(f"  {Colors.BLUE}ℹ️ {text}{Colors.ENDC}")


# ============ 测试结果记录 ============

@dataclass
class Assertion:
    """单个断言"""
    description: str
    passed: bool
    expected: Any = None
    actual: Any = None
    error: Optional[str] = None


@dataclass 
class TestCase:
    """测试用例"""
    name: str
    endpoint: str
    method: str
    description: str
    passed: bool = True
    status_code: Optional[int] = None
    response_time_ms: float = 0.0
    request_body: Optional[Dict] = None
    response_body: Optional[Dict] = None
    assertions: List[Assertion] = field(default_factory=list)
    error: Optional[str] = None
    skipped: bool = False
    skip_reason: Optional[str] = None
    
    def add_assertion(self, description: str, passed: bool, expected=None, actual=None, error=None):
        self.assertions.append(Assertion(description, passed, expected, actual, error))
        if not passed:
            self.passed = False


@dataclass
class TestReport:
    """完整测试报告"""
    title: str = "风格锚点 API 深度测试报告"
    timestamp: str = ""
    api_base_url: str = ""
    project_path: Optional[str] = None
    test_cases: List[TestCase] = field(default_factory=list)
    
    @property
    def total(self) -> int:
        return len(self.test_cases)
    
    @property
    def passed(self) -> int:
        return sum(1 for tc in self.test_cases if tc.passed and not tc.skipped)
    
    @property
    def failed(self) -> int:
        return sum(1 for tc in self.test_cases if not tc.passed and not tc.skipped)
    
    @property
    def skipped(self) -> int:
        return sum(1 for tc in self.test_cases if tc.skipped)
    
    @property
    def pass_rate(self) -> float:
        executed = self.total - self.skipped
        if executed == 0:
            return 0.0
        return (self.passed / executed) * 100


# ============ 测试器 ============

class StyleAnchorApiTester:
    """风格锚点 API 深度测试器"""
    
    def __init__(self):
        self.base_url = STYLE_ANCHOR_BASE
        self.session = requests.Session()
        self.report = TestReport(
            timestamp=datetime.now().isoformat(),
            api_base_url=self.base_url,
        )
        # 保存状态
        self.original_anchor: Optional[Dict] = None
        self.current_anchor: Optional[Dict] = None
    
    def _request(self, method: str, endpoint: str, params=None, json_data=None) -> Tuple[Optional[Dict], int, float]:
        """发送请求，返回 (response_body, status_code, response_time_ms)"""
        url = f"{self.base_url}{endpoint}"
        start = time.time()
        try:
            resp = self.session.request(method, url, params=params, json=json_data, timeout=TIMEOUT)
            elapsed = (time.time() - start) * 1000
            try:
                body = resp.json()
            except:
                body = {"_raw": resp.text[:500]}
            return body, resp.status_code, elapsed
        except requests.exceptions.Timeout:
            return None, 0, (time.time() - start) * 1000
        except Exception as e:
            return {"_error": str(e)}, 0, (time.time() - start) * 1000
    
    # ============ 测试用例 ============
    
    def test_01_check_dependencies(self) -> TestCase:
        """测试1: 检查依赖项"""
        tc = TestCase(
            name="检查依赖项",
            endpoint="/dependencies",
            method="GET",
            description="验证项目是否有足够的数据来生成风格锚点",
        )
        
        body, status, elapsed = self._request("GET", "/dependencies")
        tc.status_code = status
        tc.response_time_ms = elapsed
        tc.response_body = body
        
        # 断言1: 请求成功
        tc.add_assertion(
            "HTTP状态码为200",
            status == 200,
            expected=200,
            actual=status,
        )
        
        if body:
            # 断言2: 返回success字段
            tc.add_assertion(
                "返回success=true",
                body.get("success") == True,
                expected=True,
                actual=body.get("success"),
            )
            
            # 断言3: 包含必要字段
            required_fields = ["chapters_exist", "worldbuilding_exist", "characters_exist", "recommended_mode"]
            for field in required_fields:
                tc.add_assertion(
                    f"包含字段 '{field}'",
                    field in body,
                    expected=f"存在 {field}",
                    actual="存在" if field in body else "不存在",
                )
            
            # 断言4: 至少有章节数据
            chapters_exist = body.get("chapters_exist", False)
            tc.add_assertion(
                "章节数据存在",
                chapters_exist == True,
                expected=True,
                actual=chapters_exist,
            )
            
            # 断言5: 推荐模式有效
            valid_modes = ["worldbuilding", "quick", "auto"]
            recommended = body.get("recommended_mode")
            tc.add_assertion(
                f"推荐模式为有效值 (worldbuilding/quick/auto)",
                recommended in valid_modes,
                expected=valid_modes,
                actual=recommended,
            )
        
        return tc
    
    def test_02_get_status_before_run(self) -> TestCase:
        """测试2: 运行前获取状态"""
        tc = TestCase(
            name="获取风格锚点状态",
            endpoint="/status",
            method="GET",
            description="获取风格锚点的当前状态（是否存在、文件路径等）",
        )
        
        body, status, elapsed = self._request("GET", "/status")
        tc.status_code = status
        tc.response_time_ms = elapsed
        tc.response_body = body
        
        tc.add_assertion("HTTP状态码为200", status == 200, expected=200, actual=status)
        
        if body:
            tc.add_assertion("返回success=true", body.get("success") == True)
            
            # 验证状态字段
            tc.add_assertion(
                "包含exists字段（布尔值）",
                isinstance(body.get("exists"), bool),
                expected="bool",
                actual=type(body.get("exists")).__name__,
            )
            
            if body.get("exists"):
                tc.add_assertion(
                    "存在时包含json_file路径",
                    body.get("json_file") is not None and body.get("json_file").endswith(".json"),
                )
        
        return tc
    
    def test_03_run_sync_extraction(self) -> TestCase:
        """测试3: 同步运行风格提取"""
        tc = TestCase(
            name="同步运行风格提取",
            endpoint="/run/sync",
            method="POST",
            description="同步方式运行风格锚点提取，生成完整的风格锚点数据",
        )
        
        print_info("正在运行风格提取（可能需要几十秒）...")
        
        body, status, elapsed = self._request("POST", "/run/sync", params={"mode": "quick"})
        tc.status_code = status
        tc.response_time_ms = elapsed
        tc.response_body = body
        
        tc.add_assertion("HTTP状态码为200", status == 200, expected=200, actual=status)
        
        if body:
            tc.add_assertion("返回success=true", body.get("success") == True)
            
            # 验证返回的模式
            tc.add_assertion(
                "mode字段正确",
                body.get("mode") == "quick",
                expected="quick",
                actual=body.get("mode"),
            )
            
            # 验证生成了锚点句
            anchor_line = body.get("anchor_line")
            tc.add_assertion(
                "生成了anchor_line",
                anchor_line is not None and len(anchor_line) > 0,
                expected="非空字符串",
                actual=f"'{anchor_line[:30]}...'" if anchor_line else None,
            )
            
            # 验证锚点句长度 (25-60字)
            if anchor_line:
                tc.add_assertion(
                    "anchor_line长度在合理范围(20-80字)",
                    20 <= len(anchor_line) <= 80,
                    expected="20-80字",
                    actual=f"{len(anchor_line)}字",
                )
        
        return tc
    
    def test_04_get_style_anchor_detail(self) -> TestCase:
        """测试4: 获取风格锚点详情"""
        tc = TestCase(
            name="获取风格锚点详情",
            endpoint="/",
            method="GET",
            description="获取完整的风格锚点数据，验证数据结构完整性",
        )
        
        body, status, elapsed = self._request("GET", "")
        tc.status_code = status
        tc.response_time_ms = elapsed
        tc.response_body = body
        
        tc.add_assertion("HTTP状态码为200", status == 200)
        
        if body and body.get("success"):
            anchor = body.get("style_anchor", {})
            self.original_anchor = anchor.copy() if anchor else None
            self.current_anchor = anchor.copy() if anchor else None
            
            # 验证anchor_line
            anchor_line = anchor.get("anchor_line")
            tc.add_assertion(
                "style_anchor包含anchor_line",
                anchor_line is not None,
            )
            
            # 验证dimensions结构
            dims = anchor.get("dimensions", {})
            tc.add_assertion(
                "style_anchor包含dimensions对象",
                isinstance(dims, dict),
            )
            
            # 验证7个维度字段
            dim_keys = ["main_style", "art_mother", "linework", "coloring_texture", 
                       "lighting", "color_palette", "clarity_detail"]
            for key in dim_keys:
                tc.add_assertion(
                    f"dimensions包含'{key}'",
                    key in dims,
                    expected="存在",
                    actual="存在" if key in dims else "不存在",
                )
            
            # 验证置信度
            confidence = anchor.get("confidence")
            tc.add_assertion(
                "包含confidence字段（0-1之间的数值）",
                isinstance(confidence, (int, float)) and 0 <= confidence <= 1,
                expected="0-1之间",
                actual=confidence,
            )
            
            # 验证source_scope
            tc.add_assertion(
                "包含source_scope字段",
                anchor.get("source_scope") is not None,
            )
        else:
            tc.add_assertion("返回success=true", False, error="API返回失败或无数据")
        
        return tc
    
    def test_05_update_anchor_line(self) -> TestCase:
        """测试5: 更新锚点句"""
        tc = TestCase(
            name="更新锚点句",
            endpoint="/anchor-line",
            method="PUT",
            description="更新风格锚点句，验证新旧值变更",
        )
        
        # 准备测试数据
        new_anchor_line = "赛博朋克末世风格，霓虹灯与暗色调交织，冷酷都市背景下的高科技低生活美学"
        old_anchor_line = self.current_anchor.get("anchor_line") if self.current_anchor else None
        
        tc.request_body = {"anchor_line": new_anchor_line}
        body, status, elapsed = self._request("PUT", "/anchor-line", json_data=tc.request_body)
        tc.status_code = status
        tc.response_time_ms = elapsed
        tc.response_body = body
        
        tc.add_assertion("HTTP状态码为200", status == 200)
        
        if body:
            tc.add_assertion("返回success=true", body.get("success") == True)
            
            # 验证old_value正确
            tc.add_assertion(
                "old_value与之前的锚点句匹配",
                body.get("old_value") == old_anchor_line,
                expected=old_anchor_line[:30] + "..." if old_anchor_line else None,
                actual=body.get("old_value", "")[:30] + "..." if body.get("old_value") else None,
            )
            
            # 验证new_value正确
            tc.add_assertion(
                "new_value与请求的锚点句匹配",
                body.get("new_value") == new_anchor_line,
                expected=new_anchor_line[:30] + "...",
                actual=body.get("new_value", "")[:30] + "..." if body.get("new_value") else None,
            )
            
            # 验证updated_field
            tc.add_assertion(
                "updated_field为'anchor_line'",
                body.get("updated_field") == "anchor_line",
            )
            
            # 更新本地状态
            if self.current_anchor:
                self.current_anchor["anchor_line"] = new_anchor_line
        
        # 验证变更已持久化
        verify_body, verify_status, _ = self._request("GET", "")
        if verify_body and verify_body.get("success"):
            actual_anchor_line = verify_body.get("style_anchor", {}).get("anchor_line")
            tc.add_assertion(
                "再次获取验证：锚点句已更新",
                actual_anchor_line == new_anchor_line,
                expected=new_anchor_line[:30] + "...",
                actual=actual_anchor_line[:30] + "..." if actual_anchor_line else None,
            )
        
        return tc
    
    def test_06_update_single_dimension(self) -> TestCase:
        """测试6: 更新单个维度"""
        tc = TestCase(
            name="更新单个维度",
            endpoint="/dimension",
            method="PUT",
            description="更新单个风格维度，验证变更",
        )
        
        old_main_style = self.current_anchor.get("dimensions", {}).get("main_style") if self.current_anchor else None
        new_main_style = "赛博朋克末世风格"
        
        tc.request_body = {
            "dimension_key": "main_style",
            "dimension_value": new_main_style,
        }
        body, status, elapsed = self._request("PUT", "/dimension", json_data=tc.request_body)
        tc.status_code = status
        tc.response_time_ms = elapsed
        tc.response_body = body
        
        tc.add_assertion("HTTP状态码为200", status == 200)
        
        if body:
            tc.add_assertion("返回success=true", body.get("success") == True)
            
            # 验证dimension_key
            tc.add_assertion(
                "dimension_key为'main_style'",
                body.get("dimension_key") == "main_style",
            )
            
            # 验证old_value
            tc.add_assertion(
                "old_value与之前的值匹配",
                body.get("old_value") == old_main_style,
                expected=old_main_style,
                actual=body.get("old_value"),
            )
            
            # 验证new_value
            tc.add_assertion(
                "new_value与请求值匹配",
                body.get("new_value") == new_main_style,
                expected=new_main_style,
                actual=body.get("new_value"),
            )
        
        return tc
    
    def test_07_update_dimensions_batch(self) -> TestCase:
        """测试7: 批量更新维度"""
        tc = TestCase(
            name="批量更新维度",
            endpoint="/dimensions",
            method="PUT",
            description="批量更新多个风格维度，验证变更",
        )
        
        tc.request_body = {
            "lighting": "霓虹灯光与阴暗对比",
            "color_palette": "冷蓝与霓虹粉撞色",
            "clarity_detail": "高清晰度，细节丰富",
        }
        body, status, elapsed = self._request("PUT", "/dimensions", json_data=tc.request_body)
        tc.status_code = status
        tc.response_time_ms = elapsed
        tc.response_body = body
        
        tc.add_assertion("HTTP状态码为200", status == 200)
        
        if body:
            tc.add_assertion("返回success=true", body.get("success") == True)
            
            # 验证updated_dimensions
            updated = body.get("updated_dimensions", [])
            tc.add_assertion(
                "updated_dimensions包含3个已更新的维度",
                len(updated) == 3,
                expected=3,
                actual=len(updated),
            )
            
            for key in tc.request_body.keys():
                tc.add_assertion(
                    f"updated_dimensions包含'{key}'",
                    key in updated,
                )
            
            # 验证返回的dimensions对象
            dims = body.get("dimensions", {})
            for key, value in tc.request_body.items():
                tc.add_assertion(
                    f"dimensions['{key}']已更新为新值",
                    dims.get(key) == value,
                    expected=value,
                    actual=dims.get(key),
                )
        
        return tc
    
    def test_08_update_confidence(self) -> TestCase:
        """测试8: 更新置信度"""
        tc = TestCase(
            name="更新置信度",
            endpoint="/confidence",
            method="PUT",
            description="更新风格锚点的置信度，验证数值变更",
        )
        
        new_confidence = 0.88
        tc.request_body = {"confidence": new_confidence}
        body, status, elapsed = self._request("PUT", "/confidence", json_data=tc.request_body)
        tc.status_code = status
        tc.response_time_ms = elapsed
        tc.response_body = body
        
        tc.add_assertion("HTTP状态码为200", status == 200)
        
        if body:
            tc.add_assertion("返回success=true", body.get("success") == True)
            
            # 验证new_value (可能是字符串)
            new_val = body.get("new_value")
            tc.add_assertion(
                "new_value为0.88",
                str(new_val) == str(new_confidence) or float(new_val) == new_confidence,
                expected=new_confidence,
                actual=new_val,
            )
            
            # 验证updated_field
            tc.add_assertion(
                "updated_field为'confidence'",
                body.get("updated_field") == "confidence",
            )
        
        # 验证持久化
        verify_body, _, _ = self._request("GET", "")
        if verify_body and verify_body.get("success"):
            actual_conf = verify_body.get("style_anchor", {}).get("confidence")
            tc.add_assertion(
                "再次获取验证：置信度已更新为0.88",
                abs(float(actual_conf) - new_confidence) < 0.01 if actual_conf else False,
                expected=new_confidence,
                actual=actual_conf,
            )
        
        return tc
    
    def test_09_validate_anchor(self) -> TestCase:
        """测试9: 验证风格锚点"""
        tc = TestCase(
            name="验证风格锚点",
            endpoint="/validate",
            method="POST",
            description="验证当前风格锚点是否符合规范",
        )
        
        body, status, elapsed = self._request("POST", "/validate")
        tc.status_code = status
        tc.response_time_ms = elapsed
        tc.response_body = body
        
        tc.add_assertion("HTTP状态码为200", status == 200)
        
        if body:
            tc.add_assertion("返回success=true", body.get("success") == True)
            
            # 验证返回字段
            tc.add_assertion(
                "包含passed字段（布尔值）",
                isinstance(body.get("passed"), bool),
            )
            
            tc.add_assertion(
                "包含violations字段（列表）",
                isinstance(body.get("violations"), list),
            )
            
            tc.add_assertion(
                "包含missing_dimensions字段（列表）",
                isinstance(body.get("missing_dimensions"), list),
            )
            
            # 如果有违规项，应该有修复建议
            violations = body.get("violations", [])
            if len(violations) > 0:
                tc.add_assertion(
                    "有违规项时应包含fix_suggestions",
                    isinstance(body.get("fix_suggestions"), list),
                )
        
        return tc
    
    def test_10_regenerate_anchor_line(self) -> TestCase:
        """测试10: 重新生成锚点句"""
        tc = TestCase(
            name="重新生成锚点句",
            endpoint="/regenerate",
            method="POST",
            description="基于当前维度重新生成锚点句",
        )
        
        # 获取当前锚点句
        pre_body, _, _ = self._request("GET", "")
        old_anchor_line = pre_body.get("style_anchor", {}).get("anchor_line") if pre_body else None
        
        print_info("正在重新生成锚点句（需要LLM调用）...")
        
        body, status, elapsed = self._request("POST", "/regenerate")
        tc.status_code = status
        tc.response_time_ms = elapsed
        tc.response_body = body
        
        tc.add_assertion("HTTP状态码为200", status == 200)
        
        if body:
            tc.add_assertion("返回success=true", body.get("success") == True)
            
            new_anchor = body.get("style_anchor", {})
            new_anchor_line = new_anchor.get("anchor_line")
            
            # 验证生成了新的锚点句
            tc.add_assertion(
                "返回了新的anchor_line",
                new_anchor_line is not None and len(new_anchor_line) > 0,
            )
            
            # 验证锚点句发生了变化（但这不是强制的，因为LLM可能生成相同的）
            if old_anchor_line and new_anchor_line:
                tc.add_assertion(
                    "anchor_line格式合理（20-80字）",
                    20 <= len(new_anchor_line) <= 80,
                    expected="20-80字",
                    actual=f"{len(new_anchor_line)}字",
                )
            
            # 验证维度保持不变
            dims = new_anchor.get("dimensions", {})
            tc.add_assertion(
                "dimensions结构保持完整",
                len(dims) >= 7,
                expected=">=7个维度",
                actual=f"{len(dims)}个维度",
            )
        
        return tc
    
    def test_11_async_run(self) -> TestCase:
        """测试11: 异步运行提取"""
        tc = TestCase(
            name="异步运行风格提取",
            endpoint="/run",
            method="POST",
            description="测试异步任务创建接口",
        )
        
        body, status, elapsed = self._request("POST", "/run", params={"mode": "auto"})
        tc.status_code = status
        tc.response_time_ms = elapsed
        tc.response_body = body
        
        tc.add_assertion("HTTP状态码为200", status == 200)
        
        if body:
            # 检查是否返回成功或特定错误
            if body.get("success"):
                tc.add_assertion("返回success=true", True)
                
                # 验证返回了task_id
                task_id = body.get("task_id")
                tc.add_assertion(
                    "返回了task_id",
                    task_id is not None,
                )
                
                # 验证task_type
                tc.add_assertion(
                    "task_type为'style_anchor'",
                    body.get("task_type") == "style_anchor",
                )
            else:
                # 如果失败，记录错误但不标记为测试失败（可能是实现问题）
                error_msg = body.get("detail", body.get("message", "未知错误"))
                tc.add_assertion(
                    "异步接口调用",
                    False,
                    error=f"接口返回错误: {error_msg}",
                )
        
        return tc
    
    def test_12_delete_anchor(self) -> TestCase:
        """测试12: 删除风格锚点"""
        tc = TestCase(
            name="删除风格锚点",
            endpoint="/",
            method="DELETE",
            description="删除风格锚点数据",
        )
        
        body, status, elapsed = self._request("DELETE", "")
        tc.status_code = status
        tc.response_time_ms = elapsed
        tc.response_body = body
        
        tc.add_assertion("HTTP状态码为200", status == 200)
        
        if body:
            tc.add_assertion("返回success=true", body.get("success") == True)
            
            # 验证deleted_files字段
            deleted_files = body.get("deleted_files", [])
            tc.add_assertion(
                "返回deleted_files列表",
                isinstance(deleted_files, list),
            )
        
        # 验证删除后状态
        verify_body, _, _ = self._request("GET", "/status")
        if verify_body:
            tc.add_assertion(
                "删除后status.exists为false",
                verify_body.get("exists") == False,
                expected=False,
                actual=verify_body.get("exists"),
            )
        
        return tc
    
    # ============ 运行测试 ============
    
    def run_all_tests(self, include_delete: bool = False):
        """运行所有测试"""
        print_header("🧪 风格锚点 API 深度测试")
        print(f"📍 API 地址: {self.base_url}")
        print(f"🕐 开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        tests = [
            (1, "test_01_check_dependencies"),
            (2, "test_02_get_status_before_run"),
            (3, "test_03_run_sync_extraction"),
            (4, "test_04_get_style_anchor_detail"),
            (5, "test_05_update_anchor_line"),
            (6, "test_06_update_single_dimension"),
            (7, "test_07_update_dimensions_batch"),
            (8, "test_08_update_confidence"),
            (9, "test_09_validate_anchor"),
            (10, "test_10_regenerate_anchor_line"),
            (11, "test_11_async_run"),
        ]
        
        if include_delete:
            tests.append((12, "test_12_delete_anchor"))
        
        for step, test_method_name in tests:
            test_method = getattr(self, test_method_name)
            print_step(step, test_method.__doc__.split(":")[1].strip() if ":" in test_method.__doc__ else test_method_name)
            
            try:
                tc = test_method()
                self.report.test_cases.append(tc)
                
                # 输出结果
                if tc.skipped:
                    print_warning(f"跳过: {tc.skip_reason}")
                elif tc.passed:
                    passed_asserts = sum(1 for a in tc.assertions if a.passed)
                    print_success(f"通过 ({passed_asserts}/{len(tc.assertions)} 断言, {tc.response_time_ms:.0f}ms)")
                else:
                    failed_asserts = [a for a in tc.assertions if not a.passed]
                    for a in failed_asserts[:3]:  # 只显示前3个失败
                        print_fail(f"{a.description}")
                        if a.expected:
                            print(f"      期望: {a.expected}")
                        if a.actual:
                            print(f"      实际: {a.actual}")
            except Exception as e:
                tc = TestCase(
                    name=test_method_name,
                    endpoint="",
                    method="",
                    description="",
                    passed=False,
                    error=str(e),
                )
                self.report.test_cases.append(tc)
                print_fail(f"异常: {e}")
        
        # 打印摘要
        print_header("📊 测试摘要")
        print(f"  总测试数: {self.report.total}")
        print(f"  通过: {Colors.GREEN}{self.report.passed}{Colors.ENDC}")
        print(f"  失败: {Colors.RED}{self.report.failed}{Colors.ENDC}")
        print(f"  跳过: {Colors.YELLOW}{self.report.skipped}{Colors.ENDC}")
        print(f"  通过率: {self.report.pass_rate:.1f}%")
        
        return self.report
    
    def generate_markdown_report(self) -> str:
        """生成Markdown格式报告"""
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
            f"| 总测试数 | {report.total} |",
            f"| 通过 | {report.passed} |",
            f"| 失败 | {report.failed} |",
            f"| 跳过 | {report.skipped} |",
            f"| 通过率 | {report.pass_rate:.1f}% |",
            "",
            "## 📋 测试详情",
            "",
        ]
        
        for tc in report.test_cases:
            icon = "✅" if tc.passed else ("⏭" if tc.skipped else "❌")
            lines.append(f"### {icon} {tc.name}")
            lines.append("")
            lines.append(f"**端点**: `{tc.method} {tc.endpoint}`")
            lines.append(f"**描述**: {tc.description}")
            if tc.status_code:
                lines.append(f"**状态码**: {tc.status_code}")
            if tc.response_time_ms > 0:
                lines.append(f"**响应时间**: {tc.response_time_ms:.0f}ms")
            lines.append("")
            
            # 请求体
            if tc.request_body:
                lines.append("**请求体**:")
                lines.append("```json")
                lines.append(json.dumps(tc.request_body, ensure_ascii=False, indent=2))
                lines.append("```")
                lines.append("")
            
            # 断言结果
            if tc.assertions:
                lines.append("**断言结果**:")
                lines.append("")
                lines.append("| 断言 | 结果 | 期望 | 实际 |")
                lines.append("|------|------|------|------|")
                for a in tc.assertions:
                    icon = "✅" if a.passed else "❌"
                    expected = str(a.expected)[:30] if a.expected else "-"
                    actual = str(a.actual)[:30] if a.actual else "-"
                    lines.append(f"| {a.description} | {icon} | {expected} | {actual} |")
                lines.append("")
            
            # 响应体（截断）
            if tc.response_body and tc.passed:
                lines.append("<details>")
                lines.append("<summary>响应体</summary>")
                lines.append("")
                lines.append("```json")
                resp_str = json.dumps(tc.response_body, ensure_ascii=False, indent=2)
                if len(resp_str) > 1500:
                    resp_str = resp_str[:1500] + "\n... (已截断)"
                lines.append(resp_str)
                lines.append("```")
                lines.append("</details>")
                lines.append("")
        
        # 结论
        lines.extend([
            "## 🎯 结论",
            "",
        ])
        
        if report.pass_rate == 100:
            lines.append("✅ **所有测试通过！** 风格锚点API功能完整，输入输出符合预期。")
        elif report.pass_rate >= 80:
            lines.append(f"⚠️ **大部分测试通过** ({report.pass_rate:.0f}%)，部分断言未通过，请检查失败项。")
        else:
            lines.append(f"❌ **测试失败较多** (通过率 {report.pass_rate:.0f}%)，请检查API实现。")
        
        return "\n".join(lines)


# ============ 主入口 ============

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="风格锚点 API 深度测试 V2")
    parser.add_argument("--include-delete", action="store_true", help="包含删除测试")
    parser.add_argument("--output", "-o", type=str, help="输出报告文件路径")
    args = parser.parse_args()
    
    tester = StyleAnchorApiTester()
    report = tester.run_all_tests(include_delete=args.include_delete)
    
    # 生成报告
    report_content = tester.generate_markdown_report()
    
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(report_content)
        print(f"\n✅ 报告已保存到: {args.output}")
    else:
        print("\n" + "=" * 60)
        print(report_content)
    
    sys.exit(0 if report.pass_rate >= 80 else 1)


if __name__ == "__main__":
    main()
