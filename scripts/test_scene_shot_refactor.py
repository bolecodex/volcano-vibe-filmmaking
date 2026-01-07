# -*- coding: utf-8 -*-
"""
测试场景+分镜提取器重构

测试内容：
1. 共享模型导入
2. SceneExtractor 基本功能
3. ShotExtractor 基本功能
4. SceneShotOrchestrator 组合功能
5. 向后兼容性
"""

import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_shared_models_import():
    """测试共享模型导入"""
    print("\n" + "=" * 60)
    print("📦 测试 1: 共享模型导入")
    print("=" * 60)
    
    try:
        from agents.shared_models import (
            # 输入模型
            CharacterInfo,
            StyleAnchorInfo,
            ProjectMetaInfo,
            PropInfo,
            # 枚举
            TimeOfDay,
            ShotType,
            CameraAngle,
            CameraMovement,
            DialogueType,
            TransitionType,
            # 场景模型
            SceneSegment,
            SceneCameraAngle,
            ExtractedScene,
            SceneExtractionMetadata,
            SceneExtractionResult,
            SceneExtractorState,
            # 分镜模型
            ShotCharacterInfo,
            ShotPropInfo,
            ExtractedShot,
            ShotExtractionOptions,
            ShotExtractionMetadata,
            ShotExtractionResult,
            ShotExtractorState,
        )
        print("✅ 所有共享模型导入成功")
        
        # 测试创建实例
        char = CharacterInfo(id=1, name="测试角色", appearance="高大英俊")
        print(f"   CharacterInfo: {char.to_dict()}")
        
        style = StyleAnchorInfo(base_style="动漫", style_prompt="anime style")
        print(f"   StyleAnchorInfo: {style.to_dict()}")
        
        scene = ExtractedScene(scene_number=1, name="测试场景", location="客厅")
        print(f"   ExtractedScene: scene_number={scene.scene_number}, name={scene.name}")
        
        shot = ExtractedShot(shot_number=1, shot_type="medium", duration_seconds=3.0)
        print(f"   ExtractedShot: shot_number={shot.shot_number}, type={shot.shot_type}")
        
        return True
    except Exception as e:
        print(f"❌ 导入失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def test_scene_extractor_import():
    """测试场景提取器导入"""
    print("\n" + "=" * 60)
    print("🎬 测试 2: SceneExtractor 导入")
    print("=" * 60)
    
    try:
        from agents.scene_extractor_agent import (
            create_scene_extractor_agent,
            SceneExtractor,
            extract_scenes,
            extract_scenes_from_project,
            SCENE_EXTRACTOR_TOOLS,
        )
        print("✅ scene_extractor_agent 模块导入成功")
        print(f"   可用工具: {len(SCENE_EXTRACTOR_TOOLS)} 个")
        for tool in SCENE_EXTRACTOR_TOOLS:
            print(f"      - {tool.name}")
        
        return True
    except Exception as e:
        print(f"❌ 导入失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def test_shot_extractor_import():
    """测试分镜提取器导入"""
    print("\n" + "=" * 60)
    print("🎞️ 测试 3: ShotExtractor 导入")
    print("=" * 60)
    
    try:
        from agents.shot_extractor_agent import (
            create_shot_extractor_agent,
            ShotExtractor,
            extract_shots,
            extract_shots_from_project,
            SHOT_EXTRACTOR_TOOLS,
        )
        print("✅ shot_extractor_agent 模块导入成功")
        print(f"   可用工具: {len(SHOT_EXTRACTOR_TOOLS)} 个")
        for tool in SHOT_EXTRACTOR_TOOLS:
            print(f"      - {tool.name}")
        
        return True
    except Exception as e:
        print(f"❌ 导入失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def test_orchestrator_import():
    """测试组合编排器导入"""
    print("\n" + "=" * 60)
    print("🎭 测试 4: SceneShotOrchestrator 导入")
    print("=" * 60)
    
    try:
        from agents.scene_shot_extractor_agent import (
            SceneShotOrchestrator,
            extract_scenes_and_shots,
            extract_scenes_and_shots_from_project,
        )
        print("✅ 组合编排器导入成功")
        print("   - SceneShotOrchestrator")
        print("   - extract_scenes_and_shots")
        print("   - extract_scenes_and_shots_from_project")
        
        return True
    except Exception as e:
        print(f"❌ 导入失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def test_backward_compatibility():
    """测试向后兼容性"""
    print("\n" + "=" * 60)
    print("🔙 测试 5: 向后兼容性")
    print("=" * 60)
    
    try:
        # 测试原有的导出
        from agents.scene_shot_extractor_agent import (
            # 原有模型
            CharacterInfo,
            StyleAnchorInfo,
            ExtractedScene,
            ExtractedShot,
            ShotType,
            CameraAngle,
        )
        print("✅ 原有模型导出兼容")
        
        # 测试 create_scene_shot_agent（应该有警告）
        import warnings
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            from agents.scene_shot_extractor_agent import create_scene_shot_agent
            # 注意：实际调用会触发警告，这里只测试导入
            print("✅ create_scene_shot_agent 可导入（已标记为 deprecated）")
        
        return True
    except Exception as e:
        print(f"❌ 兼容性测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def test_extractor_initialization():
    """测试提取器初始化"""
    print("\n" + "=" * 60)
    print("⚙️ 测试 6: 提取器初始化（不调用 LLM）")
    print("=" * 60)
    
    try:
        from agents.scene_extractor_agent import SceneExtractor
        from agents.shot_extractor_agent import ShotExtractor
        from agents.shared_models import (
            CharacterInfo,
            StyleAnchorInfo,
            ExtractedScene,
        )
        
        # 创建一个 mock LLM
        class MockLLM:
            def invoke(self, messages):
                class Response:
                    content = '{"scenes": []}'
                return Response()
            
            def stream(self, messages):
                return []
        
        mock_llm = MockLLM()
        
        # 测试 SceneExtractor
        scene_extractor = SceneExtractor(llm=mock_llm)
        print("✅ SceneExtractor 初始化成功")
        
        # 加载测试剧本
        test_screenplay = """
## 场景 1：客厅 - 白天

林枫走进客厅，看到母亲正在看电视。

林枫：妈，我回来了。
母亲：回来了？吃饭没？
林枫：还没呢。

林枫放下背包，走向厨房。

## 场景 2：厨房 - 白天

林枫打开冰箱，拿出一瓶水。

旁白：这是一个普通的下午，却即将发生不普通的事。
"""
        
        result = scene_extractor.load_screenplay(test_screenplay)
        print(f"   加载剧本: {result}")
        
        # 设置角色
        characters = [
            CharacterInfo(id=1, name="林枫", gender="男", appearance="年轻男子"),
            CharacterInfo(id=2, name="母亲", gender="女", appearance="中年女性"),
        ]
        scene_extractor.set_characters(characters)
        print("   设置角色: 2 个")
        
        # 设置风格
        style = StyleAnchorInfo(
            base_style="动漫",
            style_prompt="anime style, high quality",
            style_description="日系动漫风格",
        )
        scene_extractor.set_style(style)
        print("   设置风格: 动漫")
        
        # 测试 ShotExtractor
        shot_extractor = ShotExtractor(llm=mock_llm)
        print("✅ ShotExtractor 初始化成功")
        
        # 创建测试场景
        test_scenes = [
            ExtractedScene(
                scene_number=1,
                name="客厅对话",
                scene_type="室内",
                location="客厅",
                time_of_day="afternoon",
                source_text="林枫走进客厅...",
            ),
        ]
        
        result = shot_extractor.load_scenes(test_scenes)
        print(f"   加载场景: {result}")
        
        shot_extractor.set_characters(characters)
        print("   设置角色: 2 个")
        
        return True
    except Exception as e:
        print(f"❌ 初始化测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def test_orchestrator_initialization():
    """测试编排器初始化"""
    print("\n" + "=" * 60)
    print("🎭 测试 7: 编排器初始化")
    print("=" * 60)
    
    try:
        from agents.scene_shot_extractor_agent import SceneShotOrchestrator
        from agents.shared_models import (
            CharacterInfo,
            StyleAnchorInfo,
        )
        
        # 创建一个 mock LLM
        class MockLLM:
            def invoke(self, messages):
                class Response:
                    content = '{"scenes": []}'
                return Response()
            
            def stream(self, messages):
                return []
        
        mock_llm = MockLLM()
        
        # 创建编排器
        orchestrator = SceneShotOrchestrator(llm=mock_llm, verbose=False)
        print("✅ SceneShotOrchestrator 初始化成功")
        
        # 设置配置
        characters = [
            CharacterInfo(id=1, name="林枫", gender="男"),
        ]
        orchestrator.set_characters(characters)
        print("   设置角色: 1 个")
        
        style = StyleAnchorInfo(base_style="动漫", style_prompt="anime")
        orchestrator.set_style(style)
        print("   设置风格: 动漫")
        
        return True
    except Exception as e:
        print(f"❌ 编排器测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def run_all_tests():
    """运行所有测试"""
    print("\n" + "=" * 70)
    print("🧪 场景+分镜提取器重构测试")
    print("=" * 70)
    
    results = []
    
    results.append(("共享模型导入", test_shared_models_import()))
    results.append(("SceneExtractor 导入", test_scene_extractor_import()))
    results.append(("ShotExtractor 导入", test_shot_extractor_import()))
    results.append(("Orchestrator 导入", test_orchestrator_import()))
    results.append(("向后兼容性", test_backward_compatibility()))
    results.append(("提取器初始化", test_extractor_initialization()))
    results.append(("编排器初始化", test_orchestrator_initialization()))
    
    # 打印汇总
    print("\n" + "=" * 70)
    print("📊 测试结果汇总")
    print("=" * 70)
    
    passed = 0
    failed = 0
    
    for name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"   {status} - {name}")
        if result:
            passed += 1
        else:
            failed += 1
    
    print("-" * 70)
    print(f"   总计: {passed} 通过, {failed} 失败")
    print("=" * 70)
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)

