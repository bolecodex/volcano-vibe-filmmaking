# -*- coding: utf-8 -*-
"""
测试 scene_extractor_agent
从项目剧本中提取场景信息
"""

import json
import sys
sys.path.insert(0, "/Users/m007/codes/novel_split")

from agents.scene_extractor_agent import (
    extract_scenes_from_project,
    create_scene_extractor_agent,
    run_agent,
)


def test_extract_scenes():
    """测试场景提取功能"""
    # 使用 "十日" 项目进行测试
    project_id = "fe79d6ce-ff26-43f7-b708-a5a9c1805d37"
    
    print("=" * 60)
    print("🎬 场景提取 Agent 测试")
    print("=" * 60)
    print(f"\n📁 测试项目 ID: {project_id}")
    
    # 方法 1: 使用便捷函数 extract_scenes_from_project
    print("\n" + "-" * 40)
    print("📋 方法 1: 使用便捷函数 extract_scenes_from_project")
    print("-" * 40)
    
    result = extract_scenes_from_project(
        project_id=project_id,
        batch_mode=True,  # 批量模式效率更高
        verbose=True,
        save_to_db=False,  # 测试时不保存到数据库
    )
    
    print("\n📊 提取结果:")
    print(f"  成功: {result.get('success', False)}")
    
    if result.get("success"):
        scenes = result.get("scenes", [])
        print(f"  场景数: {len(scenes)}")
        print(f"  总镜头角度数: {result.get('metadata', {}).get('total_camera_angles', 0)}")
        
        # 显示每个场景的简要信息
        print("\n📝 场景列表:")
        for scene in scenes:
            print(f"\n  🎬 场景 {scene.get('scene_number', '?')}: {scene.get('name', '未命名')}")
            print(f"     📍 地点: {scene.get('location', '未设置')}")
            print(f"     🕐 时间: {scene.get('time_of_day', '未设置')}")
            print(f"     ✨ 氛围: {scene.get('atmosphere', '未设置')}")
            
            # 显示 Prompt
            prompt = scene.get('prompt', '')
            if prompt:
                prompt_preview = prompt[:100] + "..." if len(prompt) > 100 else prompt
                print(f"     📝 Prompt: {prompt_preview}")
            
            # 显示镜头角度
            angles = scene.get('camera_angles', [])
            if angles:
                print(f"     📷 镜头角度 ({len(angles)} 个):")
                for angle in angles[:2]:  # 只显示前2个
                    print(f"        - {angle.get('angle_name', '?')}: {angle.get('shot_type', '?')}")
                if len(angles) > 2:
                    print(f"        ... 还有 {len(angles) - 2} 个角度")
    else:
        print(f"  错误: {result.get('error', '未知错误')}")
    
    return result


def test_with_agent():
    """测试使用 Agent 进行场景提取"""
    project_id = "fe79d6ce-ff26-43f7-b708-a5a9c1805d37"
    
    print("\n" + "=" * 60)
    print("🤖 方法 2: 使用 Agent 进行场景提取")
    print("=" * 60)
    
    # 创建 Agent
    agent = create_scene_extractor_agent(
        project_id=project_id,
        verbose=True,
    )
    
    # 运行 Agent
    query = f"从项目 {project_id} 的剧本中提取场景，并显示提取结果摘要"
    print(f"\n📤 发送请求: {query}")
    
    response = run_agent(query, agent=agent)
    print(f"\n📥 Agent 响应:\n{response}")
    
    return response


if __name__ == "__main__":
    print("🚀 开始测试 scene_extractor_agent\n")
    
    # 测试便捷函数
    result = test_extract_scenes()
    
    # 打印完整 JSON 结果
    print("\n" + "=" * 60)
    print("📋 完整 JSON 结果 (部分):")
    print("=" * 60)
    
    if result.get("success"):
        # 只打印部分结果以避免输出过长
        summary = {
            "success": result.get("success"),
            "scenes_count": len(result.get("scenes", [])),
            "metadata": result.get("metadata"),
            "warnings": result.get("warnings", [])[:3],
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    
    print("\n✅ 测试完成!")

