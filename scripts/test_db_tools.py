# -*- coding: utf-8 -*-
"""
🧪 测试 db_tools 模块
"""

import sys
import os

# 添加项目根目录到 path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_imports():
    """测试所有模块导入"""
    print("=" * 60)
    print("🧪 测试 1: 模块导入")
    print("=" * 60)
    
    errors = []
    
    # 测试基础模块
    try:
        from backend.db_tools.base_tools import (
            ProjectContext,
            set_project_context,
            get_project_context,
            get_current_db_id,
            get_current_project_id,
            get_db_session,
            db_session_scope,
            resolve_project_id,
            generate_uuid,
            now_iso,
            now_datetime,
        )
        print("✅ base_tools 导入成功")
    except Exception as e:
        errors.append(f"base_tools: {e}")
        print(f"❌ base_tools 导入失败: {e}")
    
    # 测试项目工具
    try:
        from backend.db_tools.project_tools import PROJECT_TOOLS
        print(f"✅ project_tools 导入成功 ({len(PROJECT_TOOLS)} 个工具)")
    except Exception as e:
        errors.append(f"project_tools: {e}")
        print(f"❌ project_tools 导入失败: {e}")
    
    # 测试角色工具
    try:
        from backend.db_tools.character_tools import CHARACTER_TOOLS
        print(f"✅ character_tools 导入成功 ({len(CHARACTER_TOOLS)} 个工具)")
    except Exception as e:
        errors.append(f"character_tools: {e}")
        print(f"❌ character_tools 导入失败: {e}")
    
    # 测试道具工具
    try:
        from backend.db_tools.prop_tools import PROP_TOOLS
        print(f"✅ prop_tools 导入成功 ({len(PROP_TOOLS)} 个工具)")
    except Exception as e:
        errors.append(f"prop_tools: {e}")
        print(f"❌ prop_tools 导入失败: {e}")
    
    # 测试场景工具
    try:
        from backend.db_tools.scene_tools import SCENE_TOOLS
        print(f"✅ scene_tools 导入成功 ({len(SCENE_TOOLS)} 个工具)")
    except Exception as e:
        errors.append(f"scene_tools: {e}")
        print(f"❌ scene_tools 导入失败: {e}")
    
    # 测试分镜工具
    try:
        from backend.db_tools.shot_tools import SHOT_TOOLS
        print(f"✅ shot_tools 导入成功 ({len(SHOT_TOOLS)} 个工具)")
    except Exception as e:
        errors.append(f"shot_tools: {e}")
        print(f"❌ shot_tools 导入失败: {e}")
    
    # 测试关联工具
    try:
        from backend.db_tools.relation_tools import RELATION_TOOLS
        print(f"✅ relation_tools 导入成功 ({len(RELATION_TOOLS)} 个工具)")
    except Exception as e:
        errors.append(f"relation_tools: {e}")
        print(f"❌ relation_tools 导入失败: {e}")
    
    # 测试素材工具
    try:
        from backend.db_tools.asset_tools import ASSET_TOOLS
        print(f"✅ asset_tools 导入成功 ({len(ASSET_TOOLS)} 个工具)")
    except Exception as e:
        errors.append(f"asset_tools: {e}")
        print(f"❌ asset_tools 导入失败: {e}")
    
    # 测试风格工具
    try:
        from backend.db_tools.style_tools import STYLE_TOOLS
        print(f"✅ style_tools 导入成功 ({len(STYLE_TOOLS)} 个工具)")
    except Exception as e:
        errors.append(f"style_tools: {e}")
        print(f"❌ style_tools 导入失败: {e}")
    
    # 测试公共库工具
    try:
        from backend.db_tools.public_library_tools import PUBLIC_LIBRARY_TOOLS
        print(f"✅ public_library_tools 导入成功 ({len(PUBLIC_LIBRARY_TOOLS)} 个工具)")
    except Exception as e:
        errors.append(f"public_library_tools: {e}")
        print(f"❌ public_library_tools 导入失败: {e}")
    
    # 测试工厂函数
    try:
        from backend.db_tools.tool_factory import (
            create_all_tools,
            create_entity_tools,
            create_asset_generation_tools,
            create_query_only_tools,
            create_all_tools_with_sql,
            get_all_tool_names,
            get_tool_count,
        )
        print("✅ tool_factory 导入成功")
    except Exception as e:
        errors.append(f"tool_factory: {e}")
        print(f"❌ tool_factory 导入失败: {e}")
    
    # 测试 __init__.py 导入
    try:
        from backend.db_tools import (
            ProjectContext,
            set_project_context,
            get_project_context,
            get_current_db_id,
            get_current_project_id,
            PROJECT_TOOLS,
            CHARACTER_TOOLS,
            PROP_TOOLS,
            SCENE_TOOLS,
            SHOT_TOOLS,
            RELATION_TOOLS,
            ASSET_TOOLS,
            STYLE_TOOLS,
            PUBLIC_LIBRARY_TOOLS,
            create_all_tools,
            create_entity_tools,
            create_asset_generation_tools,
            create_query_only_tools,
            create_all_tools_with_sql,
        )
        print("✅ __init__.py 导出完整")
    except Exception as e:
        errors.append(f"__init__.py: {e}")
        print(f"❌ __init__.py 导出不完整: {e}")
    
    return errors


def test_tool_counts():
    """测试工具数量统计"""
    print("\n" + "=" * 60)
    print("🧪 测试 2: 工具数量统计")
    print("=" * 60)
    
    from backend.db_tools.tool_factory import get_tool_count, get_all_tool_names
    
    counts = get_tool_count()
    names = get_all_tool_names()
    
    print(f"\n📊 工具统计:")
    for category, count in counts.items():
        if category != "total":
            print(f"   {category}: {count} 个")
    print(f"\n   🔢 总计: {counts['total']} 个工具")
    
    print(f"\n📋 工具名称列表:")
    for category, tool_names in names.items():
        print(f"\n   [{category}]")
        for name in tool_names:
            print(f"      • {name}")
    
    return counts


def test_tool_interface():
    """测试工具接口"""
    print("\n" + "=" * 60)
    print("🧪 测试 3: 工具接口检查")
    print("=" * 60)
    
    from backend.db_tools import (
        PROJECT_TOOLS, CHARACTER_TOOLS, PROP_TOOLS, SCENE_TOOLS,
        SHOT_TOOLS, RELATION_TOOLS, ASSET_TOOLS, STYLE_TOOLS,
        PUBLIC_LIBRARY_TOOLS
    )
    
    all_tools = (
        PROJECT_TOOLS + CHARACTER_TOOLS + PROP_TOOLS + SCENE_TOOLS +
        SHOT_TOOLS + RELATION_TOOLS + ASSET_TOOLS + STYLE_TOOLS +
        PUBLIC_LIBRARY_TOOLS
    )
    
    issues = []
    
    for tool in all_tools:
        # 检查必需属性
        if not hasattr(tool, 'name'):
            issues.append(f"{tool}: 缺少 name 属性")
            continue
            
        if not hasattr(tool, 'description'):
            issues.append(f"{tool.name}: 缺少 description 属性")
        elif not tool.description:
            issues.append(f"{tool.name}: description 为空")
        
        # 检查 LangChain 工具是否有 invoke 方法
        if not hasattr(tool, 'invoke'):
            issues.append(f"{tool.name}: 缺少 invoke 方法")
        
        # 检查是否有输入 schema
        if not hasattr(tool, 'args_schema') and not hasattr(tool, 'args'):
            issues.append(f"{tool.name}: 缺少参数 schema")
    
    if issues:
        print(f"\n⚠️ 发现 {len(issues)} 个问题:")
        for issue in issues:
            print(f"   • {issue}")
    else:
        print(f"\n✅ 所有 {len(all_tools)} 个工具接口检查通过")
    
    return issues


def test_basic_functionality():
    """测试基础功能（不需要数据库）"""
    print("\n" + "=" * 60)
    print("🧪 测试 4: 基础功能")
    print("=" * 60)
    
    from backend.db_tools.base_tools import generate_uuid, now_iso, now_datetime
    
    # 测试 UUID 生成
    uuid1 = generate_uuid()
    uuid2 = generate_uuid()
    
    print(f"\n✅ UUID 生成测试:")
    print(f"   uuid1: {uuid1}")
    print(f"   uuid2: {uuid2}")
    print(f"   唯一性: {'✓' if uuid1 != uuid2 else '✗'}")
    
    # 测试时间函数
    iso_time = now_iso()
    dt_time = now_datetime()
    
    print(f"\n✅ 时间函数测试:")
    print(f"   now_iso(): {iso_time}")
    print(f"   now_datetime(): {dt_time}")


def test_database_connection():
    """测试数据库连接"""
    print("\n" + "=" * 60)
    print("🧪 测试 5: 数据库连接")
    print("=" * 60)
    
    try:
        from sqlalchemy import text
        from backend.db_tools.base_tools import get_db_session
        session = get_db_session()
        
        # 简单查询测试
        result = session.execute(text("SELECT 1")).fetchone()
        session.close()
        
        print(f"\n✅ 数据库连接成功")
        print(f"   测试查询结果: {result}")
        return True
    except Exception as e:
        print(f"\n❌ 数据库连接失败: {e}")
        return False


def test_list_projects():
    """测试项目列表查询"""
    print("\n" + "=" * 60)
    print("🧪 测试 6: 项目列表查询")
    print("=" * 60)
    
    try:
        from backend.db_tools.project_tools import list_projects
        
        result = list_projects.invoke({})
        print(f"\n{result}")
        return True
    except Exception as e:
        print(f"\n❌ 查询失败: {e}")
        return False


def test_create_tools_factory():
    """测试工具工厂函数"""
    print("\n" + "=" * 60)
    print("🧪 测试 7: 工具工厂函数")
    print("=" * 60)
    
    from backend.db_tools.tool_factory import create_query_only_tools
    from backend.db_tools.base_tools import get_db_session, Project
    
    # 获取一个现有项目
    session = get_db_session()
    try:
        project = session.query(Project).first()
        if project:
            project_id = project.project_id
            print(f"\n   找到项目: {project.name} ({project_id[:8]}...)")
            
            # 测试创建只读工具
            try:
                tools = create_query_only_tools(project_id)
                print(f"   ✅ create_query_only_tools 成功，返回 {len(tools)} 个工具")
                print(f"   只读工具: {[t.name for t in tools[:5]]}...")
            except Exception as e:
                print(f"   ❌ create_query_only_tools 失败: {e}")
        else:
            print("\n   ⚠️ 数据库中没有项目，跳过工厂函数测试")
    finally:
        session.close()


def test_crud_operations():
    """测试 CRUD 操作"""
    print("\n" + "=" * 60)
    print("🧪 测试 9: CRUD 操作")
    print("=" * 60)
    
    import json
    from backend.db_tools.base_tools import get_db_session, Project, set_project_context
    
    # 获取一个现有项目
    session = get_db_session()
    project = session.query(Project).first()
    session.close()
    
    if not project:
        print("\n   ⚠️ 没有项目，跳过 CRUD 测试")
        return 0, 0
    
    project_id = project.project_id
    set_project_context(project_id)
    
    success = 0
    failed = 0
    
    # 测试创建角色
    print(f"\n   🎭 角色 CRUD 测试:")
    from backend.db_tools.character_tools import create_character, get_character, update_character, delete_character
    
    # Create
    try:
        result = create_character.invoke({
            "name": "测试角色_CRUD",
            "gender": "男",
            "age": "25岁",
            "role_type": "minor",
            "personality": "沉默寡言"
        })
        result_data = json.loads(result) if result.startswith("{") else {"success": "创建成功" in result}
        
        if result_data.get("success") or "创建成功" in result:
            print(f"      ✅ create_character")
            success += 1
            
            # 获取创建的角色 ID
            # 查询刚创建的角色
            session = get_db_session()
            from backend.db_tools.base_tools import Character, get_current_db_id
            char = session.query(Character).filter(
                Character.project_id == get_current_db_id(),
                Character.name == "测试角色_CRUD"
            ).first()
            
            if char:
                char_id = char.id
                session.close()
                
                # Read
                try:
                    result = get_character.invoke({"character_id": char_id})
                    if "测试角色_CRUD" in result:
                        print(f"      ✅ get_character")
                        success += 1
                    else:
                        print(f"      ❌ get_character: 未找到创建的角色")
                        failed += 1
                except Exception as e:
                    print(f"      ❌ get_character: {e}")
                    failed += 1
                
                # Update
                try:
                    result = update_character.invoke({
                        "character_id": char_id,
                        "personality": "热情开朗"
                    })
                    if "更新成功" in result:
                        print(f"      ✅ update_character")
                        success += 1
                    else:
                        print(f"      ❌ update_character: {result[:50]}...")
                        failed += 1
                except Exception as e:
                    print(f"      ❌ update_character: {e}")
                    failed += 1
                
                # Delete
                try:
                    result = delete_character.invoke({
                        "character_id": char_id,
                        "confirm": True
                    })
                    if "已删除" in result:
                        print(f"      ✅ delete_character")
                        success += 1
                    else:
                        print(f"      ❌ delete_character: {result[:50]}...")
                        failed += 1
                except Exception as e:
                    print(f"      ❌ delete_character: {e}")
                    failed += 1
            else:
                session.close()
                print(f"      ❌ 无法查询到创建的角色")
                failed += 3
        else:
            print(f"      ❌ create_character: {result[:50]}...")
            failed += 4
    except Exception as e:
        print(f"      ❌ create_character: {e}")
        failed += 4
    
    # 测试创建场景
    print(f"\n   🎬 场景 CRUD 测试:")
    from backend.db_tools.scene_tools import create_scene, get_scene, update_scene, delete_scene
    
    # Create
    try:
        result = create_scene.invoke({
            "name": "测试场景_CRUD",
            "description": "这是一个测试场景",
            "location": "测试地点"
        })
        
        if "创建成功" in result:
            print(f"      ✅ create_scene")
            success += 1
            
            # 查询刚创建的场景
            session = get_db_session()
            from backend.db_tools.base_tools import Scene
            scene = session.query(Scene).filter(
                Scene.project_id == get_current_db_id(),
                Scene.name == "测试场景_CRUD"
            ).first()
            
            if scene:
                scene_id = scene.id
                session.close()
                
                # Read
                try:
                    result = get_scene.invoke({"scene_id": scene_id})
                    if "测试场景_CRUD" in result:
                        print(f"      ✅ get_scene")
                        success += 1
                    else:
                        print(f"      ❌ get_scene: 未找到创建的场景")
                        failed += 1
                except Exception as e:
                    print(f"      ❌ get_scene: {e}")
                    failed += 1
                
                # Update
                try:
                    result = update_scene.invoke({
                        "scene_id": scene_id,
                        "description": "更新后的描述"
                    })
                    if "更新成功" in result:
                        print(f"      ✅ update_scene")
                        success += 1
                    else:
                        print(f"      ❌ update_scene: {result[:50]}...")
                        failed += 1
                except Exception as e:
                    print(f"      ❌ update_scene: {e}")
                    failed += 1
                
                # Delete
                try:
                    result = delete_scene.invoke({
                        "scene_id": scene_id,
                        "confirm": True
                    })
                    if "已删除" in result:
                        print(f"      ✅ delete_scene")
                        success += 1
                    else:
                        print(f"      ❌ delete_scene: {result[:50]}...")
                        failed += 1
                except Exception as e:
                    print(f"      ❌ delete_scene: {e}")
                    failed += 1
            else:
                session.close()
                print(f"      ❌ 无法查询到创建的场景")
                failed += 3
        else:
            print(f"      ❌ create_scene: {result[:50]}...")
            failed += 4
    except Exception as e:
        print(f"      ❌ create_scene: {e}")
        failed += 4
    
    print(f"\n   📊 CRUD 测试结果: {success} 成功, {failed} 失败")
    return success, failed


def test_tool_invocations():
    """测试工具实际调用"""
    print("\n" + "=" * 60)
    print("🧪 测试 8: 工具实际调用")
    print("=" * 60)
    
    from backend.db_tools.base_tools import get_db_session, Project, set_project_context
    
    # 获取一个现有项目
    session = get_db_session()
    project = session.query(Project).first()
    session.close()
    
    if not project:
        print("\n   ⚠️ 没有项目，跳过工具调用测试")
        return 0, 0
    
    project_id = project.project_id
    print(f"\n   使用项目: {project.name} ({project_id[:8]}...)")
    
    # 设置项目上下文
    set_project_context(project_id)
    
    success = 0
    failed = 0
    
    # 测试 project_tools
    print(f"\n   📁 项目工具测试:")
    try:
        from backend.db_tools.project_tools import get_project_info, get_project_stats
        
        result = get_project_info.invoke({})
        if "项目信息" in result or project.name in result:
            print(f"      ✅ get_project_info")
            success += 1
        else:
            print(f"      ❌ get_project_info: {result[:50]}...")
            failed += 1
    except Exception as e:
        print(f"      ❌ get_project_info: {e}")
        failed += 1
    
    try:
        result = get_project_stats.invoke({})
        if "统计" in result or "角色" in result:
            print(f"      ✅ get_project_stats")
            success += 1
        else:
            print(f"      ❌ get_project_stats: {result[:50]}...")
            failed += 1
    except Exception as e:
        print(f"      ❌ get_project_stats: {e}")
        failed += 1
    
    # 测试 character_tools
    print(f"\n   🎭 角色工具测试:")
    try:
        from backend.db_tools.character_tools import query_characters, count_characters
        
        result = query_characters.invoke({})
        if "角色列表" in result or "暂无角色" in result:
            print(f"      ✅ query_characters")
            success += 1
        else:
            print(f"      ❌ query_characters: {result[:50]}...")
            failed += 1
    except Exception as e:
        print(f"      ❌ query_characters: {e}")
        failed += 1
    
    try:
        result = count_characters.invoke({})
        if "统计" in result or "总数" in result:
            print(f"      ✅ count_characters")
            success += 1
        else:
            print(f"      ❌ count_characters: {result[:50]}...")
            failed += 1
    except Exception as e:
        print(f"      ❌ count_characters: {e}")
        failed += 1
    
    # 测试 scene_tools
    print(f"\n   🎬 场景工具测试:")
    try:
        from backend.db_tools.scene_tools import query_scenes
        
        result = query_scenes.invoke({})
        if "场景列表" in result or "暂无场景" in result:
            print(f"      ✅ query_scenes")
            success += 1
        else:
            print(f"      ❌ query_scenes: {result[:50]}...")
            failed += 1
    except Exception as e:
        print(f"      ❌ query_scenes: {e}")
        failed += 1
    
    # 测试 asset_tools
    print(f"\n   📸 素材工具测试:")
    try:
        from backend.db_tools.asset_tools import get_asset_stats, get_pending_assets
        
        result = get_asset_stats.invoke({})
        if "统计" in result:
            print(f"      ✅ get_asset_stats")
            success += 1
        else:
            print(f"      ❌ get_asset_stats: {result[:50]}...")
            failed += 1
    except Exception as e:
        print(f"      ❌ get_asset_stats: {e}")
        failed += 1
    
    try:
        result = get_pending_assets.invoke({})
        if "待生成" in result or "暂无" in result:
            print(f"      ✅ get_pending_assets")
            success += 1
        else:
            print(f"      ❌ get_pending_assets: {result[:50]}...")
            failed += 1
    except Exception as e:
        print(f"      ❌ get_pending_assets: {e}")
        failed += 1
    
    # 测试 style_tools
    print(f"\n   🎨 风格工具测试:")
    try:
        from backend.db_tools.style_tools import get_style_anchor, list_style_templates
        
        result = get_style_anchor.invoke({})
        if "风格" in result or "未设置" in result:
            print(f"      ✅ get_style_anchor")
            success += 1
        else:
            print(f"      ❌ get_style_anchor: {result[:50]}...")
            failed += 1
    except Exception as e:
        print(f"      ❌ get_style_anchor: {e}")
        failed += 1
    
    try:
        result = list_style_templates.invoke({})
        if "模版" in result or "暂无" in result:
            print(f"      ✅ list_style_templates")
            success += 1
        else:
            print(f"      ❌ list_style_templates: {result[:50]}...")
            failed += 1
    except Exception as e:
        print(f"      ❌ list_style_templates: {e}")
        failed += 1
    
    # 测试 public_library_tools
    print(f"\n   📚 公共库工具测试:")
    try:
        from backend.db_tools.public_library_tools import list_popular_resources
        
        result = list_popular_resources.invoke({})
        if "热门" in result or "暂无" in result:
            print(f"      ✅ list_popular_resources")
            success += 1
        else:
            print(f"      ❌ list_popular_resources: {result[:50]}...")
            failed += 1
    except Exception as e:
        print(f"      ❌ list_popular_resources: {e}")
        failed += 1
    
    print(f"\n   📊 调用测试结果: {success} 成功, {failed} 失败")
    return success, failed


def main():
    """主测试函数"""
    print("\n" + "🔧" * 30)
    print("    db_tools 模块测试")
    print("🔧" * 30)
    
    # 测试 1: 模块导入
    import_errors = test_imports()
    
    if import_errors:
        print(f"\n❌ 导入测试失败，有 {len(import_errors)} 个错误")
        for err in import_errors:
            print(f"   • {err}")
        return
    
    # 测试 2: 工具数量
    counts = test_tool_counts()
    
    # 测试 3: 工具接口
    issues = test_tool_interface()
    
    # 测试 4: 基础功能
    test_basic_functionality()
    
    # 测试 5: 数据库连接
    db_ok = test_database_connection()
    
    invoke_success = 0
    invoke_failed = 0
    crud_success = 0
    crud_failed = 0
    
    if db_ok:
        # 测试 6: 项目列表
        test_list_projects()
        
        # 测试 7: 工具工厂
        test_create_tools_factory()
        
        # 测试 8: 工具实际调用
        invoke_success, invoke_failed = test_tool_invocations()
        
        # 测试 9: CRUD 操作
        crud_success, crud_failed = test_crud_operations()
    
    print("\n" + "=" * 60)
    print("✅ 测试完成!")
    print("=" * 60)
    print(f"\n📊 总结:")
    print(f"   导入错误: {len(import_errors)}")
    print(f"   接口问题: {len(issues)}")
    print(f"   工具总数: {counts['total']}")
    print(f"   数据库连接: {'正常' if db_ok else '失败'}")
    print(f"   工具调用: {invoke_success} 成功, {invoke_failed} 失败")
    print(f"   CRUD 操作: {crud_success} 成功, {crud_failed} 失败")


if __name__ == "__main__":
    main()

