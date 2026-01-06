# -*- coding: utf-8 -*-
"""
🧪 NovelProjectAgent 测试脚本

测试重构后的 NovelProjectAgent，验证:
1. 项目创建和查询
2. 角色管理
3. 场景管理
4. 分镜管理
5. 风格管理
6. 工具调用
"""

import os
import sys

# 添加项目根目录到 Python 路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)


def test_imports():
    """测试模块导入"""
    print("=" * 60)
    print("📦 测试模块导入...")
    print("=" * 60)
    
    try:
        # 测试主模块导入
        from agents.novel_project_agent import (
            NovelProjectAgent,
            create_novel_project_agent,
            create_all_tools,
            set_project_context,
            get_project_context,
            get_current_db_id,
            resolve_project_id,
        )
        print("✅ 主模块导入成功")
        
        # 测试数据模型导入
        from agents.novel_project_agent.schemas import (
            AssetStatus,
            RoleType,
            ShotType,
            CharacterInfo,
            SceneInfo,
            ShotInfo,
            ProjectStats,
        )
        print("✅ 数据模型导入成功")
        
        # 测试工具导入
        from agents.novel_project_agent.tools import (
            ALL_TOOLS,
            PROJECT_TOOLS,
            CHARACTER_TOOLS,
            SCENE_TOOLS,
            SHOT_TOOLS,
            STYLE_TOOLS,
        )
        print(f"✅ 工具导入成功 (共 {len(ALL_TOOLS)} 个工具)")
        
        # 测试 backend 模块导入
        from backend.db_tools import (
            create_all_tools as backend_create_all_tools,
            set_project_context as backend_set_project_context,
        )
        print("✅ backend/db_tools 导入成功")
        
        from backend.models.project_db import (
            Project,
            Character,
            Scene,
            Shot,
            get_project_database,
        )
        print("✅ backend/models/project_db 导入成功")
        
        return True
    except ImportError as e:
        print(f"❌ 导入失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_database_connection():
    """测试数据库连接"""
    print("\n" + "=" * 60)
    print("🗄️ 测试数据库连接...")
    print("=" * 60)
    
    try:
        from backend.models.project_db import get_project_database, Project
        
        db = get_project_database()
        session = db.get_session()
        
        # 测试查询
        project_count = session.query(Project).count()
        print(f"✅ 数据库连接成功")
        print(f"   项目数量: {project_count}")
        
        session.close()
        return True
    except Exception as e:
        print(f"❌ 数据库连接失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_project_creation():
    """测试项目创建"""
    print("\n" + "=" * 60)
    print("📁 测试项目创建...")
    print("=" * 60)
    
    try:
        from backend.db_tools.project_tools import create_project, list_projects, delete_project
        from backend.db_tools import set_project_context, get_current_db_id
        
        # 创建测试项目
        result = create_project.invoke({
            "name": "测试项目-自动化测试",
            "description": "用于自动化测试的临时项目",
            "source_type": "original"
        })
        print(f"   创建结果: {result[:100]}...")
        
        import json
        result_data = json.loads(result)
        
        if result_data.get("success"):
            project_id = result_data["project_id"]
            print(f"✅ 项目创建成功")
            print(f"   Project ID: {project_id}")
            
            # 验证上下文设置
            db_id = get_current_db_id()
            print(f"   DB ID: {db_id}")
            
            # 删除测试项目
            delete_result = delete_project.invoke({
                "project_id": project_id,
                "confirm": True
            })
            print(f"   删除结果: {delete_result}")
            
            return True
        else:
            print(f"❌ 创建失败: {result_data.get('error')}")
            return False
            
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_tools_list():
    """测试工具列表"""
    print("\n" + "=" * 60)
    print("🔧 测试工具列表...")
    print("=" * 60)
    
    try:
        from agents.novel_project_agent import (
            ALL_TOOLS,
            PROJECT_TOOLS,
            CHARACTER_TOOLS,
            PROP_TOOLS,
            SCENE_TOOLS,
            SHOT_TOOLS,
            STYLE_TOOLS,
            ASSET_TOOLS,
            RELATION_TOOLS,
            PUBLIC_LIBRARY_TOOLS,
        )
        
        print(f"📊 工具统计:")
        print(f"   项目管理: {len(PROJECT_TOOLS)} 个")
        print(f"   角色管理: {len(CHARACTER_TOOLS)} 个")
        print(f"   道具管理: {len(PROP_TOOLS)} 个")
        print(f"   场景管理: {len(SCENE_TOOLS)} 个")
        print(f"   分镜管理: {len(SHOT_TOOLS)} 个")
        print(f"   风格管理: {len(STYLE_TOOLS)} 个")
        print(f"   素材管理: {len(ASSET_TOOLS)} 个")
        print(f"   关联管理: {len(RELATION_TOOLS)} 个")
        print(f"   公共库管理: {len(PUBLIC_LIBRARY_TOOLS)} 个")
        print(f"   总计: {len(ALL_TOOLS)} 个")
        
        # 列出所有工具名称
        print("\n📋 工具列表:")
        for i, tool in enumerate(ALL_TOOLS, 1):
            print(f"   {i:2d}. {tool.name}")
        
        print("✅ 工具列表测试成功")
        return True
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_character_tools():
    """测试角色工具"""
    print("\n" + "=" * 60)
    print("🎭 测试角色工具...")
    print("=" * 60)
    
    try:
        from backend.db_tools.project_tools import create_project, delete_project
        from backend.db_tools.character_tools import (
            create_character, get_character, update_character,
            delete_character, query_characters, count_characters
        )
        from backend.db_tools import set_project_context
        import json
        
        # 创建测试项目
        result = create_project.invoke({
            "name": "角色测试项目",
            "description": "用于测试角色工具",
            "source_type": "original"
        })
        result_data = json.loads(result)
        project_id = result_data["project_id"]
        print(f"   创建测试项目: {project_id[:8]}...")
        
        # 创建角色
        char_result = create_character.invoke({
            "name": "测试角色-李白",
            "gender": "男",
            "age": "30岁",
            "role_type": "protagonist",
            "personality": "豪放不羁",
            "appearance": "白衣飘飘，手持长剑"
        })
        print(f"   创建角色结果: {char_result[:80]}...")
        
        # 查询角色
        query_result = query_characters.invoke({})
        print(f"   查询结果: {query_result[:100]}...")
        
        # 统计角色
        count_result = count_characters.invoke({})
        print(f"   统计结果: {count_result[:100]}...")
        
        # 删除测试项目
        delete_project.invoke({"project_id": project_id, "confirm": True})
        print(f"   清理完成")
        
        print("✅ 角色工具测试成功")
        return True
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_scene_shot_tools():
    """测试场景和分镜工具"""
    print("\n" + "=" * 60)
    print("🎬 测试场景和分镜工具...")
    print("=" * 60)
    
    try:
        from backend.db_tools.project_tools import create_project, delete_project
        from backend.db_tools.scene_tools import (
            create_scene, get_scene, query_scenes
        )
        from backend.db_tools.shot_tools import (
            create_shot, get_shot, query_shots
        )
        from backend.db_tools import set_project_context
        import json
        
        # 创建测试项目
        result = create_project.invoke({
            "name": "场景分镜测试项目",
            "source_type": "original"
        })
        result_data = json.loads(result)
        project_id = result_data["project_id"]
        print(f"   创建测试项目: {project_id[:8]}...")
        
        # 创建场景
        scene_result = create_scene.invoke({
            "name": "测试场景-城门口",
            "location": "城门外",
            "time_of_day": "dusk",
            "atmosphere": "紧张肃杀"
        })
        print(f"   创建场景结果: {scene_result[:80]}...")
        
        # 获取场景ID（从结果中解析）
        scene_id = None
        for line in scene_result.split('\n'):
            if 'ID:' in line:
                try:
                    scene_id = int(line.split('ID:')[1].strip().split()[0])
                    break
                except:
                    pass
        
        if scene_id:
            # 创建分镜
            shot_result = create_shot.invoke({
                "scene_id": scene_id,
                "shot_type": "wide",
                "camera_angle": "eye_level",
                "action_description": "主角站在城门前回望"
            })
            print(f"   创建分镜结果: {shot_result[:80]}...")
            
            # 查询分镜
            shots_result = query_shots.invoke({"scene_id": scene_id})
            print(f"   查询分镜结果: {shots_result[:100]}...")
        
        # 查询场景
        scenes_result = query_scenes.invoke({})
        print(f"   查询场景结果: {scenes_result[:100]}...")
        
        # 删除测试项目
        delete_project.invoke({"project_id": project_id, "confirm": True})
        print(f"   清理完成")
        
        print("✅ 场景分镜工具测试成功")
        return True
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_style_tools():
    """测试风格工具"""
    print("\n" + "=" * 60)
    print("🎨 测试风格工具...")
    print("=" * 60)
    
    try:
        from backend.db_tools.style_tools import (
            list_style_templates, get_style_template
        )
        
        # 列出风格模版
        templates_result = list_style_templates.invoke({})
        print(f"   模版列表: {templates_result[:200]}...")
        
        print("✅ 风格工具测试成功")
        return True
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def run_all_tests():
    """运行所有测试"""
    print("\n" + "=" * 60)
    print("🚀 NovelProjectAgent 重构测试")
    print("=" * 60)
    
    results = {}
    
    # 运行测试
    results["imports"] = test_imports()
    results["database"] = test_database_connection()
    results["project_creation"] = test_project_creation()
    results["tools_list"] = test_tools_list()
    results["character_tools"] = test_character_tools()
    results["scene_shot_tools"] = test_scene_shot_tools()
    results["style_tools"] = test_style_tools()
    
    # 总结
    print("\n" + "=" * 60)
    print("📊 测试结果总结")
    print("=" * 60)
    
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    for name, passed_test in results.items():
        status = "✅" if passed_test else "❌"
        print(f"   {status} {name}")
    
    print(f"\n   通过: {passed}/{total}")
    
    if passed == total:
        print("\n🎉 所有测试通过！重构成功！")
        return 0
    else:
        print(f"\n⚠️ {total - passed} 个测试失败")
        return 1


if __name__ == "__main__":
    exit_code = run_all_tests()
    sys.exit(exit_code)

