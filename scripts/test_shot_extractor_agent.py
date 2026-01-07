# -*- coding: utf-8 -*-
"""
测试 shot_extractor_agent
从场景数据中提取分镜序列

shot_extractor_agent 的输入是场景数据（来自 scene_extractor_agent 的输出）
输出是每个场景的分镜头序列
"""

import sys
sys.path.insert(0, "/Users/m007/codes/novel_split")

import json
import time

from agents.shot_extractor_agent import (
    init_context,
    extract_shots,
    extract_shots_from_project,
    load_scenes_from_db,
    load_project_config,
    extract_all_shots,
    get_shots_summary,
    get_context,
)
from agents.shared_models import ExtractedScene


# 测试用的场景数据（模拟 scene_extractor_agent 的输出）
TEST_SCENES = [
    ExtractedScene(
        scene_number=1,
        name="密闭空屋觉醒",
        scene_type="室内",
        location="神秘密闭房间",
        time_of_day="night",
        weather="无",
        atmosphere="压抑、诡异、紧张",
        description="一个完全封闭的方形密闭空间，中央悬挂着一盏摇晃的钨丝灯泡，房间正中央摆放着一张斑驳的大圆桌。十个衣着各异的男女围坐在圆桌旁，刚刚苏醒。",
        source_text="""
（一个老旧的钨丝灯泡被黑色电线悬在屋子中央，发出昏暗而闪烁的光。房间正中央摆着一张斑驳的大圆桌。）

（十个衣着各异、满身灰尘的男女围坐在圆桌旁，有的趴在桌上，有的仰靠在椅背上，全都陷入沉睡。）

（一个戴着腐烂山羊头面具、身穿黑色西服的男人静静站在他们身边。）

（座钟响起，众人开始苏醒。）

齐夏（揉着太阳穴）：这是哪里...？

甜甜（惊慌四顾）：我怎么在这儿？！

山羊头（沙哑的声音）：欢迎来到说谎者游戏。
""",
        prompt="风格：日漫新海诚风格\n场景：室内；密闭房间，钨丝灯，圆桌\n道具：钨丝灯、大圆桌、座钟\n画面描述：俯视角度，昏暗的密闭空间",
        db_scene_id=1,  # 模拟数据库 ID
    ),
    ExtractedScene(
        scene_number=2,
        name="第一次死亡",
        scene_type="室内",
        location="神秘密闭房间",
        time_of_day="night",
        weather="无",
        atmosphere="恐怖、惊悚",
        description="幸福青年突然倒地死亡，脸上带着诡异的微笑，其他人惊恐万分。",
        source_text="""
（幸福青年突然身体僵硬，缓缓倒下。）

（众人惊呼，甜甜尖叫起来。）

花臂男（冲过去查看）：死了...他死了！

齐夏（冷静观察）：他脸上...还在笑...

山羊头（平静地）：第一轮结束。说谎者胜出。
""",
        prompt="风格：日漫新海诚风格\n场景：室内；密闭房间，死亡场景\n道具：无\n画面描述：震惊的众人围着倒地的尸体",
        db_scene_id=2,
    ),
]


def test_with_mock_scenes():
    """使用模拟场景数据测试分镜提取"""
    print("=" * 60)
    print("🎞️ 分镜提取 Agent 测试 (使用模拟场景)")
    print("=" * 60)
    
    print(f"\n📋 测试场景数: {len(TEST_SCENES)}")
    for scene in TEST_SCENES:
        print(f"   - 场景 {scene.scene_number}: {scene.name}")
    
    print("\n⏳ 开始提取分镜...")
    start_time = time.time()
    
    # 使用便捷函数提取分镜
    result = extract_shots(
        scenes=TEST_SCENES,
        verbose=True,
        save_to_db=False,
        generate_prompts=True,
    )
    
    elapsed = time.time() - start_time
    print(f"\n⏱️ 提取耗时: {elapsed:.1f} 秒")
    
    print("\n📊 提取结果:")
    print(f"  成功: {result.get('success', False)}")
    
    if result.get("success"):
        metadata = result.get("metadata", {})
        print(f"  场景数: {metadata.get('total_scenes', 0)}")
        print(f"  总分镜数: {metadata.get('total_shots', 0)}")
        print(f"  总时长: {metadata.get('total_duration_seconds', 0):.1f} 秒")
        
        # 显示每个场景的分镜
        scenes_with_shots = result.get("scenes_with_shots", [])
        print("\n📝 分镜详情:")
        
        for scene_data in scenes_with_shots:
            scene_num = scene_data.get("scene_number", "?")
            scene_name = scene_data.get("name", "未命名")
            shots = scene_data.get("shots", [])
            
            print(f"\n  🎬 场景 {scene_num}: {scene_name}")
            print(f"     分镜数: {len(shots)}")
            
            for shot in shots[:5]:  # 只显示前5个分镜
                shot_num = shot.get("shot_number", "?")
                shot_type = shot.get("shot_type", "medium")
                camera_angle = shot.get("camera_angle", "eye_level")
                action = shot.get("action_description", "")[:50]
                duration = shot.get("duration_seconds", 0)
                
                # 角色信息
                chars = shot.get("appearing_characters", [])
                char_names = [c.get("character_name", "") for c in chars if c.get("character_name")]
                char_info = f" [{', '.join(char_names)}]" if char_names else ""
                
                print(f"     🎞️ [{shot_num}] {shot_type}/{camera_angle} ({duration}s){char_info}")
                if action:
                    print(f"        {action}...")
                
                # 显示 Prompt
                img_prompt = shot.get("image_prompt", "")
                if img_prompt:
                    print(f"        📷 Prompt: {img_prompt[:80]}...")
            
            if len(shots) > 5:
                print(f"     ... 还有 {len(shots) - 5} 个分镜")
    else:
        print(f"  错误: {result.get('error', '未知错误')}")
        if result.get("errors"):
            print(f"  详细错误: {result.get('errors')}")
    
    return result


def test_with_project():
    """从项目数据库测试分镜提取"""
    project_id = 'fe79d6ce-ff26-43f7-b708-a5a9c1805d37'
    
    print("\n" + "=" * 60)
    print("🎞️ 分镜提取 Agent 测试 (从项目数据库)")
    print("=" * 60)
    print(f"\n📁 项目 ID: {project_id}")
    
    # 检查项目是否有场景数据
    from backend.models.project_db import Scene, get_project_database
    from backend.db_tools.base_tools import resolve_project_id
    
    result = resolve_project_id(project_id)
    if not result:
        print("❌ 项目不存在")
        return None
    
    db_id = result[0]
    db = get_project_database()
    session = db.get_session()
    
    scenes = session.query(Scene).filter(Scene.project_id == db_id).all()
    session.close()
    
    if not scenes:
        print("⚠️ 项目没有场景数据，请先运行 SceneExtractorAgent")
        print("   使用模拟数据继续测试...")
        return test_with_mock_scenes()
    
    print(f"✅ 找到 {len(scenes)} 个场景")
    
    # 使用便捷函数
    print("\n⏳ 开始提取分镜...")
    start_time = time.time()
    
    result = extract_shots_from_project(
        project_id=project_id,
        verbose=True,
        save_to_db=False,
        generate_prompts=True,
    )
    
    elapsed = time.time() - start_time
    print(f"\n⏱️ 提取耗时: {elapsed:.1f} 秒")
    
    if result.get("success"):
        metadata = result.get("metadata", {})
        print(f"\n📊 提取结果:")
        print(f"  场景数: {metadata.get('total_scenes', 0)}")
        print(f"  总分镜数: {metadata.get('total_shots', 0)}")
        print(f"  总时长: {metadata.get('total_duration_seconds', 0):.1f} 秒")
    else:
        print(f"❌ 提取失败: {result.get('error')}")
    
    return result


def print_io_summary():
    """打印输入输出总结"""
    print("\n" + "=" * 60)
    print("📋 Shot Extractor Agent 输入输出总结")
    print("=" * 60)
    
    print("""
## 📥 输入

| 输入项 | 类型 | 说明 |
|--------|------|------|
| **场景列表** | `List[ExtractedScene]` | 来自 SceneExtractorAgent 的输出（必需） |
| **project_id** | `str` | 项目 UUID（可选，用于加载配置） |
| **角色列表** | `List[CharacterInfo]` | 已知角色信息（自动从数据库加载） |
| **道具列表** | `List[PropInfo]` | 已知道具信息（自动从数据库加载） |
| **风格设定** | `StyleAnchorInfo` | 视觉风格锚点（自动从数据库加载） |

每个 **ExtractedScene** 输入包含：
- scene_number: 场景编号
- name: 场景名称
- location: 地点
- atmosphere: 氛围
- description: 场景描述
- source_text: 原始剧本文本
- db_scene_id: 数据库 ID（用于保存分镜）

## 📤 输出

| 输出项 | 类型 | 说明 |
|--------|------|------|
| **scenes_with_shots** | `List[Dict]` | 带分镜的场景列表 |
| **all_shots** | `List[ExtractedShot]` | 所有分镜平铺列表 |
| **metadata** | `ShotExtractionMetadata` | 提取统计信息 |

每个 **ExtractedShot** 输出包含：
```json
{
  "shot_number": 1,
  "scene_id": 1,
  "duration_seconds": 3.0,
  "shot_type": "medium",         // 镜头类型
  "camera_angle": "eye_level",   // 相机角度
  "camera_movement": "static",   // 相机运动
  "focal_length": "35-50mm",     // 焦段
  "composition": "居中构图",      // 构图
  "action_description": "画面内容描述",
  "dialogue": "对话内容",
  "dialogue_speaker": "齐夏",
  "dialogue_type": "dialogue",
  "image_prompt": "英文图片提示词",
  "video_prompt": "英文视频提示词",
  "appearing_characters": [
    {
      "character_id": 1,
      "character_name": "齐夏",
      "position_hint": "center",
      "action": "站立",
      "expression": "惊讶",
      "is_main_focus": true
    }
  ],
  "appearing_props": [...]
}
```
""")


if __name__ == "__main__":
    print("🚀 开始测试 shot_extractor_agent\n")
    
    # 测试 1: 使用模拟场景数据
    result1 = test_with_mock_scenes()
    
    # 打印输入输出总结
    print_io_summary()
    
    # 打印部分 JSON 结果
    print("\n" + "=" * 60)
    print("📋 JSON 结果示例 (第一个场景的第一个分镜):")
    print("=" * 60)
    
    if result1 and result1.get("success"):
        scenes_with_shots = result1.get("scenes_with_shots", [])
        if scenes_with_shots and scenes_with_shots[0].get("shots"):
            first_shot = scenes_with_shots[0]["shots"][0]
            print(json.dumps(first_shot, ensure_ascii=False, indent=2))
    
    print("\n✅ 测试完成!")

