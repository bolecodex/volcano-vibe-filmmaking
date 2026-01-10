# -*- coding: utf-8 -*-
"""
🧪 图片生成工具测试脚本

测试 image_generation_tools.py 迁移到 MediaGenerationService 后的功能完整性
"""

import sys
import os
import json
from datetime import datetime
from typing import Dict, List, Any

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestReport:
    """测试报告类"""
    
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.skipped = 0
        self.results: List[Dict[str, Any]] = []
        self.start_time = datetime.now()
    
    def add_result(self, name: str, status: str, message: str = "", details: str = ""):
        self.results.append({
            "name": name,
            "status": status,
            "message": message,
            "details": details,
        })
        if status == "PASS":
            self.passed += 1
        elif status == "FAIL":
            self.failed += 1
        else:
            self.skipped += 1
    
    def print_report(self):
        duration = (datetime.now() - self.start_time).total_seconds()
        
        print("\n" + "=" * 70)
        print("📊 图片生成工具测试报告")
        print("=" * 70)
        print(f"⏱️  测试时间: {duration:.2f} 秒")
        print(f"✅ 通过: {self.passed}")
        print(f"❌ 失败: {self.failed}")
        print(f"⏭️  跳过: {self.skipped}")
        print("-" * 70)
        
        for result in self.results:
            status_icon = {
                "PASS": "✅",
                "FAIL": "❌",
                "SKIP": "⏭️",
            }.get(result["status"], "❓")
            
            print(f"{status_icon} {result['name']}")
            if result["message"]:
                print(f"   📝 {result['message']}")
            if result["details"] and result["status"] == "FAIL":
                print(f"   🔍 {result['details']}")
        
        print("=" * 70)
        
        if self.failed == 0:
            print("🎉 所有测试通过!")
        else:
            print(f"⚠️  有 {self.failed} 个测试失败，请检查!")
        
        return self.failed == 0


report = TestReport()


# ============================================================================
#                              测试 1: 模块导入
# ============================================================================

def test_module_imports():
    """测试模块导入"""
    test_name = "模块导入测试"
    try:
        from backend.db_tools.image_generation_tools import (
            IMAGE_GENERATION_TOOLS,
            generate_character_image,
            generate_scene_image,
            generate_shot_image,
            generate_prop_image,
            get_entity_image_status,
            regenerate_image,
            batch_generate_character_images,
            batch_generate_scene_images,
            batch_generate_shot_images,
            batch_generate_prop_images,
        )
        report.add_result(test_name, "PASS", f"成功导入 {len(IMAGE_GENERATION_TOOLS)} 个工具")
        return True
    except ImportError as e:
        report.add_result(test_name, "FAIL", "导入失败", str(e))
        return False


# ============================================================================
#                              测试 2: 工具数量
# ============================================================================

def test_tools_count():
    """测试工具数量"""
    test_name = "工具数量验证"
    try:
        from backend.db_tools.image_generation_tools import IMAGE_GENERATION_TOOLS
        
        expected_count = 10  # 4个单独生成 + 2个辅助 + 4个批量生成
        actual_count = len(IMAGE_GENERATION_TOOLS)
        
        if actual_count == expected_count:
            report.add_result(test_name, "PASS", f"工具数量正确: {actual_count}")
            return True
        else:
            report.add_result(test_name, "FAIL", 
                f"期望 {expected_count} 个工具，实际 {actual_count} 个")
            return False
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))
        return False


# ============================================================================
#                              测试 3: 工具名称
# ============================================================================

def test_tool_names():
    """测试工具名称"""
    test_name = "工具名称验证"
    try:
        from backend.db_tools.image_generation_tools import IMAGE_GENERATION_TOOLS
        
        expected_names = {
            "generate_character_image",
            "generate_scene_image",
            "generate_shot_image",
            "generate_prop_image",
            "get_entity_image_status",
            "regenerate_image",
            "batch_generate_character_images",
            "batch_generate_scene_images",
            "batch_generate_shot_images",
            "batch_generate_prop_images",
        }
        
        actual_names = {t.name for t in IMAGE_GENERATION_TOOLS}
        
        missing = expected_names - actual_names
        extra = actual_names - expected_names
        
        if not missing and not extra:
            report.add_result(test_name, "PASS", "所有工具名称正确")
            return True
        else:
            msg = []
            if missing:
                msg.append(f"缺少: {missing}")
            if extra:
                msg.append(f"多余: {extra}")
            report.add_result(test_name, "FAIL", "; ".join(msg))
            return False
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))
        return False


# ============================================================================
#                              测试 4: MediaGenerationService 可用
# ============================================================================

def test_media_service_available():
    """测试 MediaGenerationService 可用"""
    test_name = "MediaGenerationService 可用性"
    try:
        from backend.services.media import get_media_service, MediaGenerationService
        
        service = get_media_service()
        
        if isinstance(service, MediaGenerationService):
            report.add_result(test_name, "PASS", "MediaGenerationService 单例创建成功")
            return True
        else:
            report.add_result(test_name, "FAIL", f"类型错误: {type(service)}")
            return False
    except Exception as e:
        report.add_result(test_name, "FAIL", "获取服务失败", str(e))
        return False


# ============================================================================
#                              测试 5: 辅助函数
# ============================================================================

def test_helper_functions():
    """测试辅助函数"""
    test_name = "辅助函数测试"
    try:
        from backend.db_tools.image_generation_tools import (
            _get_entity_info,
            _build_prompt,
            _auto_build_prompt,
            _get_entity_display_name,
            ENTITY_CONFIG,
            VIEW_TYPE_PROMPTS,
        )
        
        # 验证配置
        assert "character" in ENTITY_CONFIG
        assert "scene" in ENTITY_CONFIG
        assert "shot" in ENTITY_CONFIG
        assert "prop" in ENTITY_CONFIG
        
        # 验证视角提示词
        assert "front" in VIEW_TYPE_PROMPTS
        assert "wide" in VIEW_TYPE_PROMPTS
        
        # 测试 _get_entity_display_name
        assert _get_entity_display_name("character") == "角色"
        assert _get_entity_display_name("scene") == "场景"
        assert _get_entity_display_name("shot") == "分镜"
        assert _get_entity_display_name("prop") == "道具"
        
        report.add_result(test_name, "PASS", "辅助函数和配置验证通过")
        return True
    except AssertionError as e:
        report.add_result(test_name, "FAIL", "断言失败", str(e))
        return False
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))
        return False


# ============================================================================
#                              测试 6: 项目上下文
# ============================================================================

def test_project_context():
    """测试项目上下文设置"""
    test_name = "项目上下文测试"
    try:
        from backend.db_tools.base_tools import set_project_context, get_current_project_id
        
        # 尝试查找一个存在的项目
        from backend.db_tools.base_tools import get_db_session
        from backend.models.project_db import Project
        
        session = get_db_session()
        try:
            project = session.query(Project).first()
            if not project:
                report.add_result(test_name, "SKIP", "没有可用的测试项目")
                return True
            
            project_id = project.project_id
        finally:
            session.close()
        
        # 设置项目上下文
        result = set_project_context(project_id)
        
        if result:
            current_id = get_current_project_id()
            if current_id == project_id:
                report.add_result(test_name, "PASS", f"项目上下文设置成功: {project_id[:8]}...")
                return True
            else:
                report.add_result(test_name, "FAIL", 
                    f"上下文不匹配: 设置={project_id[:8]}..., 获取={current_id[:8] if current_id else None}...")
                return False
        else:
            report.add_result(test_name, "FAIL", "set_project_context 返回 False")
            return False
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))
        return False


# ============================================================================
#                              测试 7: 获取实体信息
# ============================================================================

def test_get_entity_info():
    """测试获取实体信息"""
    test_name = "获取实体信息测试"
    try:
        from backend.db_tools.image_generation_tools import _get_entity_info
        from backend.db_tools.base_tools import set_project_context, get_db_session
        from backend.models.project_db import Project, Character
        
        # 获取一个项目
        session = get_db_session()
        try:
            project = session.query(Project).first()
            if not project:
                report.add_result(test_name, "SKIP", "没有可用的测试项目")
                return True
            
            set_project_context(project.project_id)
            
            # 查找角色
            character = session.query(Character).filter(
                Character.project_id == project.id
            ).first()
            
            if not character:
                report.add_result(test_name, "SKIP", "没有可用的测试角色")
                return True
            
            character_id = character.id
        finally:
            session.close()
        
        # 测试获取角色信息
        info = _get_entity_info("character", character_id)
        
        if info and "id" in info and "name" in info:
            report.add_result(test_name, "PASS", 
                f"成功获取角色信息: {info.get('name', 'Unknown')}")
            return True
        else:
            report.add_result(test_name, "FAIL", f"获取信息失败或格式不正确: {info}")
            return False
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))
        return False


# ============================================================================
#                              测试 8: 提示词构建
# ============================================================================

def test_prompt_building():
    """测试提示词构建"""
    test_name = "提示词构建测试"
    try:
        from backend.db_tools.image_generation_tools import _build_prompt, _auto_build_prompt
        
        # 测试用户提供 prompt 的情况
        entity_info = {"id": 1, "name": "测试角色", "prompt": "原始提示词"}
        result = _build_prompt("character", entity_info, "用户提示词", "front", {})
        assert result == "用户提示词", f"应使用用户提示词，但得到: {result}"
        
        # 测试使用实体 prompt 的情况
        result = _build_prompt("character", entity_info, "", "front", {})
        assert result == "原始提示词", f"应使用实体提示词，但得到: {result}"
        
        # 测试自动构建
        entity_info_no_prompt = {"id": 1, "name": "测试角色", "prompt": "", "appearance": "英俊的青年"}
        result = _auto_build_prompt("character", entity_info_no_prompt, "front")
        assert "masterpiece" in result.lower() or "英俊的青年" in result
        
        report.add_result(test_name, "PASS", "提示词构建逻辑正确")
        return True
    except AssertionError as e:
        report.add_result(test_name, "FAIL", "断言失败", str(e))
        return False
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))
        return False


# ============================================================================
#                              测试 9: 工具签名
# ============================================================================

def test_tool_signatures():
    """测试工具函数签名"""
    test_name = "工具函数签名测试"
    try:
        import inspect
        from backend.db_tools.image_generation_tools import (
            generate_character_image,
            generate_scene_image,
            generate_shot_image,
            generate_prop_image,
            batch_generate_character_images,
            batch_generate_prop_images,
        )
        
        # 检查 generate_character_image 参数
        sig = inspect.signature(generate_character_image.func)
        params = list(sig.parameters.keys())
        required_params = ["character_id", "prompt", "view_type", "model", "size", "aspect_ratio", "sync"]
        for p in required_params:
            assert p in params, f"generate_character_image 缺少参数: {p}"
        
        # 检查 batch_generate_prop_images（新增工具）
        sig = inspect.signature(batch_generate_prop_images.func)
        params = list(sig.parameters.keys())
        required_params = ["prop_ids", "view_type", "model", "size", "aspect_ratio", "pending_only"]
        for p in required_params:
            assert p in params, f"batch_generate_prop_images 缺少参数: {p}"
        
        report.add_result(test_name, "PASS", "所有工具函数签名正确")
        return True
    except AssertionError as e:
        report.add_result(test_name, "FAIL", "签名验证失败", str(e))
        return False
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))
        return False


# ============================================================================
#                              测试 10: get_entity_image_status 工具
# ============================================================================

def test_get_entity_image_status():
    """测试 get_entity_image_status 工具"""
    test_name = "get_entity_image_status 工具测试"
    try:
        from backend.db_tools.image_generation_tools import get_entity_image_status
        from backend.db_tools.base_tools import set_project_context, get_db_session
        from backend.models.project_db import Project, Character
        
        # 获取测试数据
        session = get_db_session()
        try:
            project = session.query(Project).first()
            if not project:
                report.add_result(test_name, "SKIP", "没有可用的测试项目")
                return True
            
            set_project_context(project.project_id)
            
            character = session.query(Character).filter(
                Character.project_id == project.id
            ).first()
            
            if not character:
                report.add_result(test_name, "SKIP", "没有可用的测试角色")
                return True
            
            character_id = character.id
        finally:
            session.close()
        
        # 调用工具
        result_str = get_entity_image_status.invoke({
            "entity_type": "character",
            "entity_id": character_id,
        })
        
        result = json.loads(result_str)
        
        if result.get("success"):
            report.add_result(test_name, "PASS", 
                f"成功获取状态，共 {result.get('total_images', 0)} 张图片")
            return True
        else:
            report.add_result(test_name, "FAIL", f"工具返回失败: {result.get('error')}")
            return False
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))
        return False


# ============================================================================
#                              测试 11: skills.py 中的工具注册
# ============================================================================

def test_skills_registration():
    """测试工具在 skills.py 中的注册"""
    test_name = "Skills 注册验证"
    try:
        from backend.db_tools.skills import SKILL_REGISTRY
        
        # 检查 asset_generation 技能是否包含图片生成工具
        asset_skill = SKILL_REGISTRY.get("asset_generation")
        
        if not asset_skill:
            report.add_result(test_name, "FAIL", "找不到 asset_generation 技能")
            return False
        
        tool_names = [t.name for t in asset_skill.tools]
        
        # 检查关键工具是否注册
        required_tools = [
            "generate_character_image",
            "generate_scene_image",
            "generate_shot_image",
            "generate_prop_image",
        ]
        
        missing = [t for t in required_tools if t not in tool_names]
        
        if missing:
            report.add_result(test_name, "FAIL", f"缺少工具: {missing}")
            return False
        
        # 检查新工具是否在提示词中
        if "batch_generate_prop_images" in asset_skill.prompt:
            report.add_result(test_name, "PASS", 
                f"asset_generation 技能包含 {len(tool_names)} 个工具")
            return True
        else:
            report.add_result(test_name, "FAIL", "提示词中缺少 batch_generate_prop_images")
            return False
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))
        return False


# ============================================================================
#                              测试 12: API 层迁移验证
# ============================================================================

def test_api_layer_migration():
    """验证 API 层是否已迁移到新服务"""
    test_name = "API 层迁移验证"
    try:
        import ast
        
        # 读取 assets.py 文件
        api_file = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "backend", "api", "assets.py"
        )
        
        with open(api_file, "r", encoding="utf-8") as f:
            content = f.read()
        
        # 检查是否还有老服务的引用
        if "get_image_service" in content or "ImageGenerationService" in content:
            report.add_result(test_name, "FAIL", "API 层仍有老服务引用")
            return False
        
        # 检查是否使用新服务
        if "get_media_service" in content and "MediaGenerationRequest" in content:
            report.add_result(test_name, "PASS", "API 层已迁移到 MediaGenerationService")
            return True
        else:
            report.add_result(test_name, "FAIL", "未找到新服务引用")
            return False
    except Exception as e:
        report.add_result(test_name, "FAIL", "测试异常", str(e))
        return False


# ============================================================================
#                              运行所有测试
# ============================================================================

def run_all_tests():
    """运行所有测试"""
    print("\n🧪 开始测试图片生成工具...\n")
    
    tests = [
        test_module_imports,
        test_tools_count,
        test_tool_names,
        test_media_service_available,
        test_helper_functions,
        test_project_context,
        test_get_entity_info,
        test_prompt_building,
        test_tool_signatures,
        test_get_entity_image_status,
        test_skills_registration,
        test_api_layer_migration,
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
