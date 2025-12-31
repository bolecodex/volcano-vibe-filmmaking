#!/usr/bin/env python
"""
🧪 StoryboardGeneratorAgent 测试脚本

测试分镜生成 Agent 的功能:
1. 直接从小说内容生成分镜
2. 通过 NovelAnalyzerOrchestrator 集成测试
"""

import json
import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


# 测试用小说内容（简短示例）
TEST_NOVEL_CONTENT = """
第一章 神秘的小店

在城市一角，有一家不起眼的小店。傍晚时分，街道上的行人渐渐稀少，昏黄的路灯亮起，映照着这家古朴的店铺。

店内，一位白发苍苍的老人坐在柜台后，他就是钟爷爷。他低头翻看着一本泛黄的旧书，怀表吊坠在胸前轻轻晃动。柜台上，一只蓝眼睛的猫咪蹲坐着，它叫时间，是钟爷爷的伙伴。

"又是平静的一天呢。"钟爷爷自言自语。

时间猫咪的耳朵突然竖起，蓝色的眼睛望向门口。

门外，一个扎着马尾的小女孩正好奇地趴在玻璃门上往里张望。她叫小诺，今年十岁，是个充满好奇心的孩子。

小诺推开玻璃门走进店内，清脆的门铃声响起。

"欢迎光临。"钟爷爷温和地微笑。

"爷爷，这里卖什么呀？"小诺好奇地环顾四周，货架上摆满了各种古董和奇怪的物件。

"这里啊，"钟爷爷站起身来，"是修复时间的小店。"

小诺眨眨眼睛，"修复时间？"

钟爷爷走到墙边，按下一个按钮。墙上嵌着的一台奇特机器开始发出蓝色的光芒，齿轮缓缓转动。

"这是时间修复机器，"钟爷爷解释道，"可以帮助人们修复历史中的遗憾。"

小诺的眼睛亮了起来，"我可以试试吗？"

钟爷爷点点头，"当然，不过你需要做好准备。"

"我准备好了！"小诺握紧拳头，眼神坚定。

时间猫咪跳到小诺脚边，蓝色的眼睛闪烁着神秘的光芒。蓝色的光芒越来越强，逐渐笼罩住了三人的身影。

一场奇妙的冒险，即将开始。
"""


def test_storyboard_generator_standalone():
    """测试1: 独立使用 StoryboardGeneratorAgent"""
    print("\n" + "=" * 70)
    print("🧪 测试1: StoryboardGeneratorAgent 独立测试")
    print("=" * 70)
    
    from agents.storyboard_generator import StoryboardGeneratorAgent
    
    # 创建 Agent
    agent = StoryboardGeneratorAgent(
        verbose=True,
        output_dir="./output/storyboard_test",
        auto_save=True,
    )
    
    # 生成分镜
    result = agent.generate(
        content=TEST_NOVEL_CONTENT,
        art_style="淡水彩治愈风",
        art_style_prompt="温柔米黄色与淡橙色为主，辅以浅灰蓝和豆绿色，局部点缀梦幻蔚蓝与微光金，氛围温馨神秘",
        characters=[
            {"name": "钟爷爷", "description": "白发苍苍的老人，温和慈祥"},
            {"name": "小诺", "description": "十岁女孩，扎着马尾，好奇活泼"},
            {"name": "时间", "description": "蓝眼睛的猫咪，神秘优雅"},
        ]
    )
    
    print("\n" + "-" * 40)
    print("📊 测试结果:")
    print("-" * 40)
    print(f"成功: {result.get('success')}")
    
    if result.get("success"):
        storyboard = result.get("storyboard", {})
        scenes = storyboard.get("storyboard", {}).get("scenes", [])
        print(f"场景数: {len(scenes)}")
        
        total_shots = sum(len(s.get("shots", [])) for s in scenes)
        print(f"镜头数: {total_shots}")
        
        # 打印第一个场景的详情
        if scenes:
            first_scene = scenes[0]
            print(f"\n第一个场景:")
            print(f"  - sceneId: {first_scene.get('sceneId')}")
            print(f"  - sceneName: {first_scene.get('sceneName')}")
            print(f"  - location: {first_scene.get('location')}")
            print(f"  - timeOfDay: {first_scene.get('timeOfDay')}")
            print(f"  - atmosphere: {first_scene.get('atmosphere')}")
            print(f"  - shots count: {len(first_scene.get('shots', []))}")
            
            # 打印第一个镜头
            if first_scene.get("shots"):
                first_shot = first_scene["shots"][0]
                print(f"\n  第一个镜头:")
                print(f"    - shotNumber: {first_shot.get('shotNumber')}")
                print(f"    - shotType: {first_shot.get('shotType')}")
                print(f"    - camera: {first_shot.get('camera')}")
                print(f"    - composition: {first_shot.get('composition', '')[:60]}...")
                
                prompts = first_shot.get("prompts", {})
                if prompts.get("image"):
                    print(f"    - image prompt: {prompts['image'][:80]}...")
        
        # 保存完整结果到文件
        output_path = Path("./output/storyboard_test")
        output_path.mkdir(parents=True, exist_ok=True)
        
        with open(output_path / "test_result.json", "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"\n💾 完整结果已保存到: {output_path / 'test_result.json'}")
    else:
        print(f"错误: {result.get('error')}")
    
    return result.get("success", False)


def test_storyboard_with_novel_analyzer():
    """测试2: 通过 NovelAnalyzerOrchestrator 集成测试"""
    print("\n" + "=" * 70)
    print("🧪 测试2: NovelAnalyzerOrchestrator + StoryboardGenerator 集成测试")
    print("=" * 70)
    
    from agents.novel_analyzer import NovelAnalyzerOrchestrator
    
    # 创建编排器（启用分镜生成）
    orchestrator = NovelAnalyzerOrchestrator(
        verbose=True,
        output_dir="./output/novel_analysis_with_storyboard",
        auto_save=True,
        enable_storyboard=True,  # 启用 Phase 4
    )
    
    # 分析内容
    result = orchestrator.analyze_content(TEST_NOVEL_CONTENT)
    
    print("\n" + "-" * 40)
    print("📊 测试结果:")
    print("-" * 40)
    print(f"成功: {result.get('success')}")
    
    if result.get("success"):
        # 检查分镜数据
        storyboard = result.get("storyboard")
        if storyboard:
            scenes = storyboard.get("storyboard", {}).get("scenes", [])
            print(f"分镜场景数: {len(scenes)}")
            total_shots = sum(len(s.get("shots", [])) for s in scenes)
            print(f"分镜镜头数: {total_shots}")
        else:
            print("⚠️ 未生成分镜数据")
        
        # 检查其他结果
        synopsis = result.get("synopsis")
        if synopsis:
            print(f"梗概标题: {synopsis.get('title', 'N/A')}")
        
        art_style = result.get("art_style")
        if art_style:
            print(f"画风: {art_style.get('base_style', 'N/A')}")
        
        entities = result.get("entities")
        if entities:
            print(f"角色数: {entities.get('character_count', 0)}")
            print(f"场景数: {entities.get('scene_count', 0)}")
    else:
        print(f"错误: {result.get('error')}")
    
    return result.get("success", False) and result.get("storyboard") is not None


def test_generate_storyboard_function():
    """测试3: 使用便捷函数"""
    print("\n" + "=" * 70)
    print("🧪 测试3: generate_storyboard 便捷函数测试")
    print("=" * 70)
    
    from agents.storyboard_generator import generate_storyboard
    
    result = generate_storyboard(
        content=TEST_NOVEL_CONTENT,
        art_style="日系动漫风",
        verbose=True,
        output_dir="./output/storyboard_quick_test",
        auto_save=True,
    )
    
    print("\n" + "-" * 40)
    print("📊 测试结果:")
    print("-" * 40)
    print(f"成功: {result.get('success')}")
    
    if result.get("success"):
        summary = result.get("summary", {})
        print(f"总场景数: {summary.get('total_scenes', 0)}")
        print(f"总镜头数: {summary.get('total_shots', 0)}")
    else:
        print(f"错误: {result.get('error')}")
    
    return result.get("success", False)


def main():
    """运行所有测试"""
    print("\n" + "=" * 70)
    print("🚀 StoryboardGeneratorAgent 测试套件")
    print("=" * 70)
    
    results = {}
    
    # 测试1: 独立测试
    try:
        results["standalone"] = test_storyboard_generator_standalone()
    except Exception as e:
        print(f"❌ 测试1失败: {e}")
        import traceback
        traceback.print_exc()
        results["standalone"] = False
    
    # 测试2: 集成测试（可选，可能耗时较长）
    run_integration_test = input("\n是否运行集成测试? (y/n, 默认n): ").strip().lower()
    if run_integration_test == "y":
        try:
            results["integration"] = test_storyboard_with_novel_analyzer()
        except Exception as e:
            print(f"❌ 测试2失败: {e}")
            import traceback
            traceback.print_exc()
            results["integration"] = False
    else:
        print("跳过集成测试")
        results["integration"] = "skipped"
    
    # 测试3: 便捷函数测试（可选）
    run_quick_test = input("\n是否运行便捷函数测试? (y/n, 默认n): ").strip().lower()
    if run_quick_test == "y":
        try:
            results["quick"] = test_generate_storyboard_function()
        except Exception as e:
            print(f"❌ 测试3失败: {e}")
            import traceback
            traceback.print_exc()
            results["quick"] = False
    else:
        print("跳过便捷函数测试")
        results["quick"] = "skipped"
    
    # 汇总结果
    print("\n" + "=" * 70)
    print("📋 测试汇总")
    print("=" * 70)
    
    for test_name, passed in results.items():
        if passed == "skipped":
            status = "⏭️ 跳过"
        elif passed:
            status = "✅ 通过"
        else:
            status = "❌ 失败"
        print(f"  {test_name}: {status}")
    
    # 计算通过率
    actual_tests = [v for v in results.values() if v != "skipped"]
    if actual_tests:
        passed_count = sum(1 for v in actual_tests if v)
        print(f"\n通过率: {passed_count}/{len(actual_tests)}")
    
    return all(v in [True, "skipped"] for v in results.values())


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

