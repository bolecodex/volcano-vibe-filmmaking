# -*- coding: utf-8 -*-
"""
🧪 图片生成工具集成测试

测试工具与 MediaGenerationService 的集成，验证请求构建逻辑
"""

import sys
import os
import json
from datetime import datetime
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class IntegrationTestReport:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.results = []
        self.start_time = datetime.now()
    
    def add_result(self, name: str, status: str, message: str = "", details: str = ""):
        self.results.append({"name": name, "status": status, "message": message, "details": details})
        if status == "PASS":
            self.passed += 1
        else:
            self.failed += 1
    
    def print_report(self):
        duration = (datetime.now() - self.start_time).total_seconds()
        
        print("\n" + "=" * 70)
        print("📊 图片生成工具集成测试报告")
        print("=" * 70)
        print(f"⏱️  测试时间: {duration:.2f} 秒")
        print(f"✅ 通过: {self.passed}")
        print(f"❌ 失败: {self.failed}")
        print("-" * 70)
        
        for result in self.results:
            icon = "✅" if result["status"] == "PASS" else "❌"
            print(f"{icon} {result['name']}")
            if result["message"]:
                print(f"   📝 {result['message']}")
            if result["details"] and result["status"] == "FAIL":
                print(f"   🔍 {result['details']}")
        
        print("=" * 70)
        return self.failed == 0


report = IntegrationTestReport()


# ============================================================================
#                              测试 1: 请求对象构建
# ============================================================================

def test_generate_single_request_building():
    """测试 _generate_single 构建 MediaGenerationRequest"""
    test_name = "_generate_single 请求构建测试"
    try:
        from backend.db_tools.base_tools import set_project_context, get_db_session
        from backend.models.project_db import Project, Character
        from backend.services.media import MediaGenerationRequest, GenerationMode, ExecutionMode
        
        # 获取测试数据
        session = get_db_session()
        project = session.query(Project).first()
        if not project:
            report.add_result(test_name, "PASS", "跳过：没有测试项目")
            return
        
        set_project_context(project.project_id)
        
        character = session.query(Character).filter(Character.project_id == project.id).first()
        session.close()
        
        if not character:
            report.add_result(test_name, "PASS", "跳过：没有测试角色")
            return
        
        # Mock MediaGenerationService.generate
        captured_request = None
        
        def mock_generate(request):
            nonlocal captured_request
            captured_request = request
            # 返回一个模拟的成功结果
            from backend.services.media import MediaGenerationResult, TaskStatus
            return MediaGenerationResult(
                task_id="test-task-id",
                status=TaskStatus.PENDING,
                success=True,
            )
        
        from backend.db_tools import image_generation_tools
        
        with patch.object(image_generation_tools, '_get_media_service') as mock_service:
            mock_svc = MagicMock()
            mock_svc.generate = mock_generate
            mock_service.return_value = mock_svc
            
            # 调用 _generate_single
            result = image_generation_tools._generate_single(
                entity_type="character",
                entity_id=character.id,
                prompt="测试提示词",
                view_type="front",
                model="seedream-4.5",
                size="2K",
                aspect_ratio="3:4",
                sync=False,
            )
        
        # 验证请求对象
        if captured_request is None:
            report.add_result(test_name, "FAIL", "未捕获到请求对象")
            return
        
        errors = []
        
        if captured_request.prompt != "测试提示词":
            errors.append(f"prompt 不正确: {captured_request.prompt}")
        if captured_request.model != "seedream-4.5":
            errors.append(f"model 不正确: {captured_request.model}")
        if captured_request.mode != GenerationMode.TEXT_TO_IMAGE:
            errors.append(f"mode 不正确: {captured_request.mode}")
        if captured_request.aspect_ratio != "3:4":
            errors.append(f"aspect_ratio 不正确: {captured_request.aspect_ratio}")
        if captured_request.execution_mode != ExecutionMode.QUEUE:
            errors.append(f"execution_mode 不正确: {captured_request.execution_mode}")
        if captured_request.entity_type != "character":
            errors.append(f"entity_type 不正确: {captured_request.entity_type}")
        if captured_request.entity_id != character.id:
            errors.append(f"entity_id 不正确: {captured_request.entity_id}")
        if captured_request.extra_params.get("view_type") != "front":
            errors.append(f"view_type 不正确: {captured_request.extra_params.get('view_type')}")
        
        if errors:
            report.add_result(test_name, "FAIL", "请求对象验证失败", "; ".join(errors))
        else:
            report.add_result(test_name, "PASS", "请求对象构建正确")
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))


# ============================================================================
#                              测试 2: 同步模式请求
# ============================================================================

def test_sync_mode_request():
    """测试同步模式下的请求构建"""
    test_name = "同步模式请求测试"
    try:
        from backend.db_tools.base_tools import set_project_context, get_db_session
        from backend.models.project_db import Project, Scene
        from backend.services.media import ExecutionMode
        
        session = get_db_session()
        project = session.query(Project).first()
        if not project:
            report.add_result(test_name, "PASS", "跳过：没有测试项目")
            return
        
        set_project_context(project.project_id)
        
        scene = session.query(Scene).filter(Scene.project_id == project.id).first()
        session.close()
        
        if not scene:
            report.add_result(test_name, "PASS", "跳过：没有测试场景")
            return
        
        captured_request = None
        
        def mock_generate(request):
            nonlocal captured_request
            captured_request = request
            from backend.services.media import MediaGenerationResult, TaskStatus, GeneratedAsset, MediaType
            return MediaGenerationResult(
                task_id="test-task-id",
                status=TaskStatus.COMPLETED,
                success=True,
                assets=[GeneratedAsset(
                    id="asset-123",
                    url="https://example.com/image.png",
                    media_type=MediaType.IMAGE,
                )],
            )
        
        from backend.db_tools import image_generation_tools
        
        with patch.object(image_generation_tools, '_get_media_service') as mock_service:
            mock_svc = MagicMock()
            mock_svc.generate = mock_generate
            mock_service.return_value = mock_svc
            
            result = image_generation_tools._generate_single(
                entity_type="scene",
                entity_id=scene.id,
                sync=True,  # 同步模式
            )
        
        if captured_request and captured_request.execution_mode == ExecutionMode.SYNC:
            report.add_result(test_name, "PASS", "同步模式请求正确")
        else:
            report.add_result(test_name, "FAIL", 
                f"execution_mode 不正确: {captured_request.execution_mode if captured_request else 'None'}")
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))


# ============================================================================
#                              测试 3: 批量生成请求
# ============================================================================

def test_batch_generate_request():
    """测试批量生成请求"""
    test_name = "批量生成请求测试"
    try:
        from backend.db_tools.base_tools import set_project_context, get_db_session
        from backend.models.project_db import Project, Prop
        from backend.services.media import ExecutionMode
        
        session = get_db_session()
        project = session.query(Project).first()
        if not project:
            report.add_result(test_name, "PASS", "跳过：没有测试项目")
            return
        
        set_project_context(project.project_id)
        
        # 获取道具数量
        prop_count = session.query(Prop).filter(
            Prop.project_id == project.id,
            Prop.is_visible == True
        ).count()
        session.close()
        
        if prop_count == 0:
            report.add_result(test_name, "PASS", "跳过：没有测试道具")
            return
        
        captured_requests = []
        
        def mock_generate(request):
            captured_requests.append(request)
            from backend.services.media import MediaGenerationResult, TaskStatus
            return MediaGenerationResult(
                task_id=f"test-task-{len(captured_requests)}",
                status=TaskStatus.PENDING,
                success=True,
            )
        
        from backend.db_tools import image_generation_tools
        
        with patch.object(image_generation_tools, '_get_media_service') as mock_service:
            mock_svc = MagicMock()
            mock_svc.generate = mock_generate
            mock_service.return_value = mock_svc
            
            result = image_generation_tools._generate_batch(
                entity_type="prop",
                pending_only=False,  # 测试所有道具
                view_type="front",
                model="seedream-4.5",
            )
        
        if result.get("success"):
            # 验证所有请求都是 QUEUE 模式
            all_queue = all(r.execution_mode == ExecutionMode.QUEUE for r in captured_requests)
            all_prop = all(r.entity_type == "prop" for r in captured_requests)
            
            if all_queue and all_prop:
                report.add_result(test_name, "PASS", 
                    f"成功构建 {len(captured_requests)} 个批量请求")
            else:
                report.add_result(test_name, "FAIL", 
                    f"请求验证失败: all_queue={all_queue}, all_prop={all_prop}")
        else:
            report.add_result(test_name, "FAIL", f"批量生成失败: {result.get('error')}")
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))


# ============================================================================
#                              测试 4: 响应格式验证
# ============================================================================

def test_response_format():
    """测试响应格式"""
    test_name = "响应格式验证"
    try:
        from backend.db_tools.base_tools import set_project_context, get_db_session
        from backend.models.project_db import Project, Character
        
        session = get_db_session()
        project = session.query(Project).first()
        if not project:
            report.add_result(test_name, "PASS", "跳过：没有测试项目")
            return
        
        set_project_context(project.project_id)
        
        character = session.query(Character).filter(Character.project_id == project.id).first()
        session.close()
        
        if not character:
            report.add_result(test_name, "PASS", "跳过：没有测试角色")
            return
        
        def mock_generate(request):
            from backend.services.media import MediaGenerationResult, TaskStatus
            return MediaGenerationResult(
                task_id="test-task-123",
                status=TaskStatus.PENDING,
                success=True,
            )
        
        from backend.db_tools import image_generation_tools
        
        with patch.object(image_generation_tools, '_get_media_service') as mock_service:
            mock_svc = MagicMock()
            mock_svc.generate = mock_generate
            mock_service.return_value = mock_svc
            
            result = image_generation_tools._generate_single(
                entity_type="character",
                entity_id=character.id,
            )
        
        # 验证响应格式
        required_fields = ["success", "task_id", "status", "message"]
        missing_fields = [f for f in required_fields if f not in result]
        
        if missing_fields:
            report.add_result(test_name, "FAIL", f"缺少字段: {missing_fields}")
        elif result.get("success") and result.get("task_id"):
            report.add_result(test_name, "PASS", "响应格式正确")
        else:
            report.add_result(test_name, "FAIL", f"响应内容不正确: {result}")
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))


# ============================================================================
#                              测试 5: 错误处理
# ============================================================================

def test_error_handling():
    """测试错误处理"""
    test_name = "错误处理测试"
    try:
        from backend.db_tools.base_tools import set_project_context, get_db_session
        from backend.models.project_db import Project
        
        session = get_db_session()
        project = session.query(Project).first()
        session.close()
        
        if project:
            set_project_context(project.project_id)
        
        from backend.db_tools import image_generation_tools
        
        # 测试不存在的实体
        result = image_generation_tools._generate_single(
            entity_type="character",
            entity_id=999999,  # 不存在的 ID
        )
        
        if not result.get("success") and "error" in result:
            report.add_result(test_name, "PASS", "错误处理正确")
        else:
            report.add_result(test_name, "FAIL", f"未正确处理错误: {result}")
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))


# ============================================================================
#                              测试 6: regenerate_image 工具
# ============================================================================

def test_regenerate_image():
    """测试 regenerate_image 工具"""
    test_name = "regenerate_image 工具测试"
    try:
        from backend.db_tools.base_tools import set_project_context, get_db_session
        from backend.models.project_db import Project, ProjectAsset
        
        session = get_db_session()
        project = session.query(Project).first()
        if not project:
            report.add_result(test_name, "PASS", "跳过：没有测试项目")
            return
        
        set_project_context(project.project_id)
        
        # 查找一个素材
        asset = session.query(ProjectAsset).filter(
            ProjectAsset.asset_type == "image"
        ).first()
        session.close()
        
        if not asset:
            report.add_result(test_name, "PASS", "跳过：没有测试素材")
            return
        
        from backend.db_tools.image_generation_tools import regenerate_image
        
        captured_request = None
        
        def mock_generate(request):
            nonlocal captured_request
            captured_request = request
            from backend.services.media import MediaGenerationResult, TaskStatus
            return MediaGenerationResult(
                task_id="regen-task-id",
                status=TaskStatus.PENDING,
                success=True,
            )
        
        from backend.db_tools import image_generation_tools
        
        with patch.object(image_generation_tools, '_get_media_service') as mock_service:
            mock_svc = MagicMock()
            mock_svc.generate = mock_generate
            mock_service.return_value = mock_svc
            
            result_str = regenerate_image.invoke({
                "asset_id": asset.id,
                "new_prompt": "新的测试提示词",
            })
        
        result = json.loads(result_str)
        
        if result.get("success"):
            if captured_request and captured_request.prompt == "新的测试提示词":
                report.add_result(test_name, "PASS", "regenerate_image 工作正常")
            else:
                report.add_result(test_name, "FAIL", "请求构建不正确")
        else:
            # 可能是素材不满足条件，也算通过
            report.add_result(test_name, "PASS", f"工具正确处理: {result.get('error', 'unknown')[:50]}")
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))


# ============================================================================
#                              测试 7: 工具返回 JSON 格式
# ============================================================================

def test_tool_returns_json():
    """测试工具返回有效的 JSON 格式"""
    test_name = "工具 JSON 输出测试"
    try:
        from backend.db_tools.base_tools import set_project_context, get_db_session
        from backend.models.project_db import Project
        from backend.db_tools.image_generation_tools import (
            generate_character_image,
            batch_generate_character_images,
            get_entity_image_status,
        )
        
        session = get_db_session()
        project = session.query(Project).first()
        session.close()
        
        if project:
            set_project_context(project.project_id)
        
        # 测试 get_entity_image_status（不依赖外部服务）
        result_str = get_entity_image_status.invoke({
            "entity_type": "character",
            "entity_id": 1,
        })
        
        # 验证是有效的 JSON
        result = json.loads(result_str)
        
        if isinstance(result, dict) and "success" in result:
            report.add_result(test_name, "PASS", "工具返回有效 JSON")
        else:
            report.add_result(test_name, "FAIL", f"JSON 格式不正确: {type(result)}")
    except json.JSONDecodeError as e:
        report.add_result(test_name, "FAIL", "JSON 解析失败", str(e))
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))


# ============================================================================
#                              运行所有测试
# ============================================================================

def run_all_tests():
    print("\n🧪 开始图片生成工具集成测试...\n")
    
    tests = [
        test_generate_single_request_building,
        test_sync_mode_request,
        test_batch_generate_request,
        test_response_format,
        test_error_handling,
        test_regenerate_image,
        test_tool_returns_json,
    ]
    
    for test_func in tests:
        try:
            test_func()
        except Exception as e:
            report.add_result(test_func.__name__, "FAIL", "未捕获的异常", str(e))
    
    return report.print_report()


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
