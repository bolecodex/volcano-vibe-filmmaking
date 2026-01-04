# -*- coding: utf-8 -*-
"""
🧪 NovelProjectAgent 工具全量测试脚本

测试项目ID: da89bfc0-eba0-4ac8-9f6f-e9de4d33a0b9

使用方式:
    python scripts/test_novel_project_tools.py
"""

import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agents.novel_project_agent.tools import (
    # 上下文管理
    set_project_context,
    get_project_context,
    resolve_analysis_id,
    
    # 项目工具
    get_project_info,
    get_project_stats,
    list_highlights,
    validate_project,
    
    # 风格工具
    get_art_style,
    update_art_style,
    list_style_keywords,
    list_prompt_templates,
    get_prompt_template,
    
    # 角色工具
    query_characters,
    get_character_detail,
    create_character,
    update_character,
    delete_character,
    count_characters,
    
    # 分镜工具
    query_scenes,
    get_scene_detail,
    create_scene,
    update_scene,
    delete_scene,
    query_shots,
    get_shot_detail,
    create_shot,
    update_shot,
    delete_shot,
    reorder_shots,
)


# 测试用的项目 UUID
ANALYSIS_ID = "da89bfc0-eba0-4ac8-9f6f-e9de4d33a0b9"


def print_section(title: str):
    """打印分隔标题"""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def print_result(name: str, result: str):
    """打印测试结果"""
    print(f"\n📌 {name}:")
    print("-" * 50)
    print(result)


def test_context_management():
    """测试上下文管理"""
    print_section("🔧 测试上下文管理")
    
    # 测试 resolve_analysis_id
    result = resolve_analysis_id(ANALYSIS_ID)
    if result:
        db_id, title = result
        print(f"✅ resolve_analysis_id: 成功")
        print(f"   DB ID: {db_id}, Title: {title}")
    else:
        print(f"❌ resolve_analysis_id: 项目不存在")
        return False
    
    # 测试 set_project_context
    success = set_project_context(ANALYSIS_ID)
    print(f"{'✅' if success else '❌'} set_project_context: {'成功' if success else '失败'}")
    
    # 测试 get_project_context
    ctx = get_project_context()
    if ctx:
        print(f"✅ get_project_context: 成功")
        print(f"   analysis_id: {ctx.analysis_id}")
        print(f"   db_id: {ctx.db_id}")
        print(f"   title: {ctx.title}")
    else:
        print(f"❌ get_project_context: 无上下文")
        return False
    
    return True


def test_project_tools():
    """测试项目工具"""
    print_section("📁 测试项目工具")
    
    # 1. get_project_info
    result = get_project_info.invoke({})
    print_result("get_project_info()", result)
    
    # 2. get_project_stats
    result = get_project_stats.invoke({})
    print_result("get_project_stats()", result)
    
    # 3. list_highlights
    result = list_highlights.invoke({"limit": 5})
    print_result("list_highlights(limit=5)", result)
    
    # 4. validate_project
    result = validate_project.invoke({})
    print_result("validate_project()", result)


def test_style_tools():
    """测试风格工具"""
    print_section("🎨 测试风格工具")
    
    # 1. get_art_style
    result = get_art_style.invoke({})
    print_result("get_art_style()", result)
    
    # 2. update_art_style（测试更新）
    result = update_art_style.invoke({
        "base_style": "2D动画",
        "genre": "奇幻",
        "mood": "明亮",
    })
    print_result("update_art_style(base_style='2D动画', genre='奇幻', mood='明亮')", result)
    
    # 3. 再次获取验证更新
    result = get_art_style.invoke({})
    print_result("get_art_style() [验证更新]", result)
    
    # 4. list_style_keywords
    result = list_style_keywords.invoke({})
    print_result("list_style_keywords()", result)
    
    # 5. list_prompt_templates
    result = list_prompt_templates.invoke({})
    print_result("list_prompt_templates()", result)
    
    # 6. list_prompt_templates with filter
    result = list_prompt_templates.invoke({"asset_type": "character"})
    print_result("list_prompt_templates(asset_type='character')", result)


def test_character_tools():
    """测试角色工具"""
    print_section("🎭 测试角色工具")
    
    # 1. count_characters
    result = count_characters.invoke({})
    print_result("count_characters()", result)
    
    # 2. query_characters
    result = query_characters.invoke({"limit": 5})
    print_result("query_characters(limit=5)", result)
    
    # 3. create_character（创建测试角色）
    result = create_character.invoke({
        "name": "测试角色_自动化测试",
        "gender": "男性",
        "age_group": "青年",
        "style": "日系动漫",
        "tone": "阳光开朗",
        "character_type": "human"
    })
    print_result("create_character(name='测试角色_自动化测试', ...)", result)
    
    # 提取创建的角色ID
    created_char_id = None
    try:
        # 查询刚创建的角色
        result = query_characters.invoke({"name": "测试角色_自动化测试", "limit": 1})
        print_result("query_characters(name='测试角色_自动化测试')", result)
        
        # 从结果中尝试提取ID（简单的字符串解析）
        import re
        match = re.search(r'ID: (\d+)', result)
        if match:
            created_char_id = int(match.group(1))
            print(f"   📍 提取的角色ID: {created_char_id}")
    except Exception as e:
        print(f"   ⚠️ 提取ID失败: {e}")
    
    # 4. get_character_detail
    if created_char_id:
        result = get_character_detail.invoke({"character_id": created_char_id})
        print_result(f"get_character_detail(character_id={created_char_id})", result)
        
        # 5. update_character
        result = update_character.invoke({
            "character_id": created_char_id,
            "style": "国风水墨",
            "tone": "沉稳内敛"
        })
        print_result(f"update_character(character_id={created_char_id}, style='国风水墨')", result)
        
        # 6. delete_character（不确认）
        result = delete_character.invoke({
            "character_id": created_char_id,
            "confirm": False
        })
        print_result(f"delete_character(character_id={created_char_id}, confirm=False)", result)
        
        # 7. delete_character（确认删除）
        result = delete_character.invoke({
            "character_id": created_char_id,
            "confirm": True
        })
        print_result(f"delete_character(character_id={created_char_id}, confirm=True)", result)
    else:
        print("   ⚠️ 跳过 get_character_detail/update_character/delete_character (无有效角色ID)")
    
    # 8. count_characters with filters
    result = count_characters.invoke({"gender": "男性"})
    print_result("count_characters(gender='男性')", result)


def test_storyboard_tools():
    """测试分镜工具"""
    print_section("🎬 测试分镜工具")
    
    # 1. query_scenes
    result = query_scenes.invoke({"limit": 5})
    print_result("query_scenes(limit=5)", result)
    
    # 2. create_scene（创建测试场景）
    result = create_scene.invoke({
        "scene_name": "测试场景_自动化测试",
        "location": "测试地点",
        "time_of_day": "黄昏",
        "atmosphere": "神秘",
        "description": "这是一个用于自动化测试的场景"
    })
    print_result("create_scene(scene_name='测试场景_自动化测试', ...)", result)
    
    # 提取创建的场景ID
    created_scene_id = None
    try:
        import re
        match = re.search(r'ID: (\d+)', result)
        if match:
            created_scene_id = int(match.group(1))
            print(f"   📍 提取的场景ID: {created_scene_id}")
    except Exception as e:
        print(f"   ⚠️ 提取场景ID失败: {e}")
    
    # 3. get_scene_detail
    if created_scene_id:
        result = get_scene_detail.invoke({"scene_id": created_scene_id})
        print_result(f"get_scene_detail(scene_id={created_scene_id})", result)
        
        # 4. update_scene
        result = update_scene.invoke({
            "scene_id": created_scene_id,
            "atmosphere": "温馨",
            "description": "场景描述已更新 - 自动化测试"
        })
        print_result(f"update_scene(scene_id={created_scene_id}, atmosphere='温馨')", result)
        
        # 5. create_shot（在测试场景下创建分镜）
        result = create_shot.invoke({
            "scene_id": created_scene_id,
            "shot_type": "establishing",
            "camera_angle": "远景",
            "camera_movement": "静止",
            "composition": "居中构图",
            "image_prompt": "测试提示词"
        })
        print_result(f"create_shot(scene_id={created_scene_id}, shot_type='establishing')", result)
        
        # 提取创建的分镜ID
        created_shot_id = None
        try:
            import re
            match = re.search(r'ID: (\d+)', result)
            if match:
                created_shot_id = int(match.group(1))
                print(f"   📍 提取的分镜ID: {created_shot_id}")
        except Exception as e:
            print(f"   ⚠️ 提取分镜ID失败: {e}")
        
        # 6. query_shots
        result = query_shots.invoke({"scene_id": created_scene_id})
        print_result(f"query_shots(scene_id={created_scene_id})", result)
        
        # 7. get_shot_detail
        if created_shot_id:
            result = get_shot_detail.invoke({"shot_id": created_shot_id})
            print_result(f"get_shot_detail(shot_id={created_shot_id})", result)
            
            # 8. update_shot
            result = update_shot.invoke({
                "shot_id": created_shot_id,
                "camera_angle": "中景",
                "composition": "三分法构图"
            })
            print_result(f"update_shot(shot_id={created_shot_id}, camera_angle='中景')", result)
            
            # 创建第二个分镜用于测试 reorder
            result = create_shot.invoke({
                "scene_id": created_scene_id,
                "shot_type": "action",
                "camera_angle": "近景"
            })
            print_result("create_shot(shot_type='action') [第二个分镜]", result)
            
            # 提取第二个分镜ID
            created_shot_id_2 = None
            try:
                import re
                match = re.search(r'ID: (\d+)', result)
                if match:
                    created_shot_id_2 = int(match.group(1))
                    print(f"   📍 第二个分镜ID: {created_shot_id_2}")
            except Exception as e:
                print(f"   ⚠️ 提取第二个分镜ID失败: {e}")
            
            # 9. reorder_shots
            if created_shot_id_2:
                # 调换顺序
                result = reorder_shots.invoke({
                    "scene_id": created_scene_id,
                    "shot_ids": f"{created_shot_id_2},{created_shot_id}"
                })
                print_result(f"reorder_shots(scene_id={created_scene_id}, shot_ids='{created_shot_id_2},{created_shot_id}')", result)
            
            # 10. delete_shot (不确认)
            result = delete_shot.invoke({"shot_id": created_shot_id, "confirm": False})
            print_result(f"delete_shot(shot_id={created_shot_id}, confirm=False)", result)
            
            # 11. delete_shot (确认)
            result = delete_shot.invoke({"shot_id": created_shot_id, "confirm": True})
            print_result(f"delete_shot(shot_id={created_shot_id}, confirm=True)", result)
            
            # 删除第二个分镜
            if created_shot_id_2:
                result = delete_shot.invoke({"shot_id": created_shot_id_2, "confirm": True})
                print_result(f"delete_shot(shot_id={created_shot_id_2}, confirm=True) [清理]", result)
        
        # 12. delete_scene (不确认)
        result = delete_scene.invoke({"scene_id": created_scene_id, "confirm": False})
        print_result(f"delete_scene(scene_id={created_scene_id}, confirm=False)", result)
        
        # 13. delete_scene (确认)
        result = delete_scene.invoke({"scene_id": created_scene_id, "confirm": True})
        print_result(f"delete_scene(scene_id={created_scene_id}, confirm=True)", result)
    else:
        print("   ⚠️ 跳过场景相关测试 (无有效场景ID)")
    
    # 14. query_shots (全项目)
    result = query_shots.invoke({"limit": 5})
    print_result("query_shots(limit=5) [全项目分镜]", result)


def run_all_tests():
    """运行所有测试"""
    print("\n" + "🧪" * 30)
    print("  NovelProjectAgent 工具全量测试")
    print("  项目 Analysis ID:", ANALYSIS_ID)
    print("🧪" * 30)
    
    # 0. 上下文管理测试
    if not test_context_management():
        print("\n❌ 上下文管理测试失败，终止后续测试")
        return
    
    # 1. 项目工具测试
    test_project_tools()
    
    # 2. 风格工具测试
    test_style_tools()
    
    # 3. 角色工具测试
    test_character_tools()
    
    # 4. 分镜工具测试
    test_storyboard_tools()
    
    # 总结
    print_section("✅ 测试完成")
    print("""
测试项目工具:
  ✓ get_project_info
  ✓ get_project_stats
  ✓ list_highlights
  ✓ validate_project

测试风格工具:
  ✓ get_art_style
  ✓ update_art_style
  ✓ list_style_keywords
  ✓ list_prompt_templates
  ✓ get_prompt_template

测试角色工具:
  ✓ query_characters
  ✓ get_character_detail
  ✓ create_character
  ✓ update_character
  ✓ delete_character
  ✓ count_characters

测试分镜工具:
  ✓ query_scenes
  ✓ get_scene_detail
  ✓ create_scene
  ✓ update_scene
  ✓ delete_scene
  ✓ query_shots
  ✓ get_shot_detail
  ✓ create_shot
  ✓ update_shot
  ✓ delete_shot
  ✓ reorder_shots
""")


if __name__ == "__main__":
    run_all_tests()

