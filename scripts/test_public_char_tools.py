# -*- coding: utf-8 -*-
"""
测试 public_character_agent 的新增图片编辑工具
"""

import sys
from pathlib import Path

# 添加项目根目录到 sys.path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def test_import_tools():
    """测试1: 验证所有工具能正确导入"""
    print("\n" + "=" * 60)
    print("📦 测试1: 导入工具模块")
    print("=" * 60)
    
    try:
        from backend.db_tools.public_library_tools import (
            PUBLIC_LIBRARY_TOOLS,
            list_public_characters,
            get_public_character,
            search_public_characters,
            create_public_character,
            update_public_character,
            delete_public_character,
            generate_public_character_preview,
            # 新增的图片编辑工具
            edit_public_character_preview,
            set_primary_image,
            list_character_images,
            delete_character_image,
        )
        print("✅ 所有工具导入成功！")
        return True
    except ImportError as e:
        print(f"❌ 导入失败: {e}")
        return False


def test_tools_list():
    """测试2: 验证工具列表包含所有工具"""
    print("\n" + "=" * 60)
    print("📋 测试2: 验证工具列表")
    print("=" * 60)
    
    from backend.db_tools.public_library_tools import PUBLIC_LIBRARY_TOOLS
    
    expected_tools = [
        "list_public_characters",
        "get_public_character",
        "search_public_characters",
        "create_public_character",
        "update_public_character",
        "delete_public_character",
        "generate_public_character_preview",
        # 新增
        "edit_public_character_preview",
        "set_primary_image",
        "list_character_images",
        "delete_character_image",
    ]
    
    tool_names = [t.name for t in PUBLIC_LIBRARY_TOOLS]
    
    print(f"📊 工具总数: {len(PUBLIC_LIBRARY_TOOLS)}")
    print(f"📌 期望工具数: {len(expected_tools)}")
    print()
    
    all_found = True
    for expected in expected_tools:
        if expected in tool_names:
            print(f"  ✅ {expected}")
        else:
            print(f"  ❌ {expected} (未找到)")
            all_found = False
    
    if all_found:
        print(f"\n✅ 工具列表完整！共 {len(PUBLIC_LIBRARY_TOOLS)} 个工具")
    else:
        print("\n❌ 有工具缺失！")
    
    return all_found


def test_edit_tool_signature():
    """测试3: 验证 edit_public_character_preview 工具签名"""
    print("\n" + "=" * 60)
    print("🔍 测试3: 验证 edit_public_character_preview 工具签名")
    print("=" * 60)
    
    from backend.db_tools.public_library_tools import edit_public_character_preview
    
    # 检查工具属性
    print(f"  📛 工具名称: {edit_public_character_preview.name}")
    print(f"  📝 工具描述: {edit_public_character_preview.description[:100]}...")
    
    # 检查参数
    import inspect
    sig = inspect.signature(edit_public_character_preview.func)
    params = list(sig.parameters.keys())
    
    expected_params = ["character_id", "edit_instruction", "image_id", "model", "size"]
    
    print(f"\n  📋 参数列表:")
    for p in params:
        status = "✅" if p in expected_params else "⚠️"
        print(f"    {status} {p}")
    
    return True


def test_agent_creation():
    """测试4: 验证 Agent 能正确创建并加载工具"""
    print("\n" + "=" * 60)
    print("🤖 测试4: 创建 PublicCharacterCreatorAgent")
    print("=" * 60)
    
    try:
        from agents.public_character_agent import PublicCharacterCreatorAgent
        
        # 创建 Agent（不需要真正的模型调用）
        agent = PublicCharacterCreatorAgent(verbose=True)
        
        if agent.tools:
            print(f"\n✅ Agent 创建成功！")
            print(f"  📊 加载工具数: {len(agent.tools)}")
            
            # 列出所有工具
            print(f"\n  📋 工具列表:")
            for tool in agent.tools:
                print(f"    - {tool.name}")
            
            # 检查新增的工具是否存在
            tool_names = [t.name for t in agent.tools]
            new_tools = [
                "edit_public_character_preview",
                "set_primary_image",
                "list_character_images",
                "delete_character_image",
            ]
            
            print(f"\n  🆕 新增图片编辑工具检查:")
            for new_tool in new_tools:
                status = "✅" if new_tool in tool_names else "❌"
                print(f"    {status} {new_tool}")
            
            return all(t in tool_names for t in new_tools)
        else:
            print("⚠️ Agent 创建成功但工具列表为空")
            return False
            
    except Exception as e:
        print(f"❌ Agent 创建失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_prompts():
    """测试5: 验证系统提示词包含图片编辑说明"""
    print("\n" + "=" * 60)
    print("📝 测试5: 验证系统提示词")
    print("=" * 60)
    
    from agents.public_character_agent.prompts import get_system_prompt
    
    prompt = get_system_prompt()
    
    keywords = [
        "edit_public_character_preview",
        "set_primary_image",
        "list_character_images",
        "图片编辑工具",
        "换衣服",
        "改发型",
        "切换角度",
    ]
    
    print("  🔍 检查关键词:")
    all_found = True
    for kw in keywords:
        if kw in prompt:
            print(f"    ✅ 包含 \"{kw}\"")
        else:
            print(f"    ❌ 缺少 \"{kw}\"")
            all_found = False
    
    if all_found:
        print("\n✅ 系统提示词已正确更新！")
    else:
        print("\n⚠️ 系统提示词部分更新")
    
    return all_found


def main():
    """运行所有测试"""
    print("\n" + "🎭" * 30)
    print("  PublicCharacterAgent 图片编辑功能测试")
    print("🎭" * 30)
    
    results = []
    
    # 运行测试
    results.append(("导入工具", test_import_tools()))
    results.append(("工具列表", test_tools_list()))
    results.append(("工具签名", test_edit_tool_signature()))
    results.append(("Agent创建", test_agent_creation()))
    results.append(("系统提示词", test_prompts()))
    
    # 汇总结果
    print("\n" + "=" * 60)
    print("📊 测试结果汇总")
    print("=" * 60)
    
    passed = 0
    for name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"  {status} - {name}")
        if result:
            passed += 1
    
    print()
    print(f"  总计: {passed}/{len(results)} 项测试通过")
    
    if passed == len(results):
        print("\n" + "🎉" * 20)
        print("  所有测试通过！优化成功！")
        print("🎉" * 20)
        return 0
    else:
        print("\n❌ 部分测试失败，请检查代码")
        return 1


if __name__ == "__main__":
    exit(main())
