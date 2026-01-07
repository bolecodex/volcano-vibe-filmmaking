# -*- coding: utf-8 -*-
"""
简化测试 scene_extractor_agent
使用较短的剧本内容进行测试
"""

import sys
sys.path.insert(0, "/Users/m007/codes/novel_split")

import json
from agents.scene_extractor_agent import extract_scenes
from core.config import create_llm

# 简短的测试剧本
TEST_SCREENPLAY = """
## 场景 1：密闭空屋·觉醒

**【内景 老旧密闭房间 - 夜晚】**

> **场景地址**：破败废弃建筑内部
> **环境特征**：昏暗的房间，中央悬挂着一盏摇晃的钨丝灯，发出微弱的黄光。墙壁斑驳，地面积满灰尘。

房间四周站着几个刚刚苏醒的人，他们茫然地环顾四周。

---

## 场景 2：中央大厅

**【内景 废弃大厅 - 夜晚】**

> **场景地址**：工厂废弃的中央大厅
> **环境特征**：高大空旷的空间，残破的铁架结构，地面散落着废弃的机械零件。几盏应急灯提供微弱照明。

大厅中央摆放着一个圆形的金属平台，平台上有奇怪的符号。
"""

def test_simple_extraction():
    print("=" * 60)
    print("🎬 简化场景提取测试")
    print("=" * 60)
    
    print(f"\n📝 测试剧本长度: {len(TEST_SCREENPLAY)} 字符")
    print("-" * 40)
    print(TEST_SCREENPLAY[:300] + "...")
    print("-" * 40)
    
    print("\n⏳ 开始提取场景...")
    
    result = extract_scenes(
        screenplay=TEST_SCREENPLAY,
        batch_mode=True,
        verbose=True,
        save_to_db=False,
    )
    
    print("\n📊 提取结果:")
    print(f"  成功: {result.get('success', False)}")
    
    if result.get("success"):
        scenes = result.get("scenes", [])
        print(f"  场景数: {len(scenes)}")
        
        for scene in scenes:
            print(f"\n  🎬 场景 {scene.get('scene_number', '?')}: {scene.get('name', '未命名')}")
            print(f"     📍 地点: {scene.get('location', '未设置')}")
            print(f"     🕐 时间: {scene.get('time_of_day', '未设置')}")
            
            # 显示 Prompt
            prompt = scene.get('prompt', '')
            if prompt:
                print(f"     📝 Prompt: {prompt[:150]}..." if len(prompt) > 150 else f"     📝 Prompt: {prompt}")
            
            # 显示镜头角度
            angles = scene.get('camera_angles', [])
            print(f"     📷 镜头角度: {len(angles)} 个")
    else:
        print(f"  错误: {result.get('error', '未知错误')}")
        if "errors" in result:
            print(f"  详细错误: {result.get('errors')}")
    
    return result


if __name__ == "__main__":
    result = test_simple_extraction()
    
    print("\n" + "=" * 60)
    print("📋 完整结果 JSON:")
    print("=" * 60)
    
    # 打印简化的结果
    if result.get("success") and result.get("scenes"):
        for i, scene in enumerate(result["scenes"][:1]):  # 只打印第一个场景
            print(f"\n场景 {i+1}:")
            print(json.dumps(scene, ensure_ascii=False, indent=2)[:1000])
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    
    print("\n✅ 测试完成!")

