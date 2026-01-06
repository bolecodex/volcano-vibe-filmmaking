#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试 StylePromptAgent 的数据库集成功能
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 直接导入需要的模块，避免 agents/__init__.py 的链式导入问题
import importlib.util

def load_module_directly(module_name: str, file_path: str):
    """直接加载模块，避免包导入问题"""
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def test_style_library():
    """测试 StyleLibrary 从数据库读取"""
    print("\n" + "=" * 60)
    print("🧪 测试 1: StyleLibrary 数据库读取")
    print("=" * 60)
    
    # 直接从文件导入
    extractor_path = project_root / "agents" / "style_prompt_agent" / "extractor.py"
    extractor = load_module_directly("style_extractor", str(extractor_path))
    StyleLibrary = extractor.StyleLibrary
    
    # 重置单例
    StyleLibrary.reset_instance()
    
    # 测试从数据库加载
    library = StyleLibrary.get_instance(use_database=True)
    styles = library.get_all_styles()
    
    print(f"\n📚 从数据库加载了 {len(styles)} 个风格模版:")
    for style in styles[:5]:
        print(f"   - ID {style.get('id')}: {style.get('name')}")
        if style.get('description'):
            print(f"     描述: {style.get('description')[:50]}...")
    
    if len(styles) > 5:
        print(f"   ... 还有 {len(styles) - 5} 个")
    
    # 测试 get_styles_summary_for_prompt
    summary = library.get_styles_summary_for_prompt()
    print(f"\n📝 风格库摘要预览:\n{summary[:500]}...")
    
    return len(styles) > 0


def test_style_prompt_result():
    """测试 StylePromptResult 数据结构"""
    print("\n" + "=" * 60)
    print("🧪 测试 2: StylePromptResult 数据结构")
    print("=" * 60)
    
    # 直接从文件导入
    extractor_path = project_root / "agents" / "style_prompt_agent" / "extractor.py"
    extractor = load_module_directly("style_extractor2", str(extractor_path))
    StylePromptResult = extractor.StylePromptResult
    
    # 创建测试结果
    result = StylePromptResult(
        matched_style_id=1,
        matched_style_name="国风仙侠",
        matched_style_description="二次元国风仙侠风格",
        match_reason="题材匹配",
        match_confidence=0.85,
        base_style="anime",
        style_prompt="国漫风格，仙侠题材",
        negative_prompt="低质量",
        lighting_style="dramatic",
        color_palette=["#FF0000", "#00FF00"],
        reference_images=["http://example.com/img.jpg"],
        genre="仙侠",
        mood="热血",
        era="古代",
    )
    
    print(f"\n📋 StylePromptResult 创建成功:")
    print(f"   matched_style_id: {result.matched_style_id}")
    print(f"   matched_style_name: {result.matched_style_name}")
    print(f"   match_confidence: {result.match_confidence}")
    
    # 测试 to_dict
    data = result.to_dict()
    print(f"\n📋 to_dict() 输出 {len(data)} 个字段")
    
    # 测试 to_style_anchor_dict
    anchor_data = result.to_style_anchor_dict()
    print(f"\n💾 to_style_anchor_dict() 输出:")
    for key, value in anchor_data.items():
        print(f"   {key}: {value}")
    
    # 验证关键字段
    assert anchor_data.get("template_id") == 1, "template_id 应该等于 matched_style_id"
    assert anchor_data.get("base_style") == "anime", "base_style 应该正确"
    assert anchor_data.get("style_prompt") == "国漫风格，仙侠题材", "style_prompt 应该正确"
    
    print("\n✅ 所有字段验证通过!")
    return True


def test_save_to_database():
    """测试保存到数据库（仅测试数据库连接）"""
    print("\n" + "=" * 60)
    print("🧪 测试 3: 数据库连接和模型")
    print("=" * 60)
    
    from backend.models.project_db import (
        Project, StyleAnchor, StyleTemplate, get_project_database
    )
    
    # 获取数据库
    db = get_project_database()
    session = db.get_session()
    
    try:
        # 查询项目
        projects = session.query(Project).all()
        print(f"\n📁 数据库中有 {len(projects)} 个项目")
        for p in projects[:3]:
            print(f"   - {p.name} (ID: {p.project_id[:8]}...)")
        
        # 查询风格模版
        templates = session.query(StyleTemplate).all()
        print(f"\n🎨 数据库中有 {len(templates)} 个风格模版")
        for t in templates[:5]:
            print(f"   - ID {t.id}: {t.name}")
        
        # 查询风格锚点
        anchors = session.query(StyleAnchor).all()
        print(f"\n🔗 数据库中有 {len(anchors)} 个风格锚点")
        
        return True
    finally:
        session.close()


def test_db_tools():
    """测试数据库工具函数"""
    print("\n" + "=" * 60)
    print("🧪 测试 4: 数据库工具函数")
    print("=" * 60)
    
    # 直接导入 tools.py
    tools_path = project_root / "agents" / "style_prompt_agent" / "tools.py"
    tools_module = load_module_directly("style_tools", str(tools_path))
    create_db_tools = tools_module.create_db_tools
    
    tools = create_db_tools()
    print(f"\n🔧 创建了 {len(tools)} 个数据库工具:")
    for tool in tools:
        print(f"   - {tool.name}")
    
    # 测试 list_style_templates
    list_tool = next(t for t in tools if t.name == "list_style_templates")
    result = list_tool.invoke({})
    print(f"\n📚 list_style_templates 结果:\n{result}")
    
    return True


def test_style_library_json_fallback():
    """测试 StyleLibrary JSON 回退"""
    print("\n" + "=" * 60)
    print("🧪 测试 5: StyleLibrary JSON 回退")
    print("=" * 60)
    
    # 直接从文件导入
    extractor_path = project_root / "agents" / "style_prompt_agent" / "extractor.py"
    extractor = load_module_directly("style_extractor3", str(extractor_path))
    StyleLibrary = extractor.StyleLibrary
    
    # 重置单例
    StyleLibrary.reset_instance()
    
    # 测试从 JSON 加载
    library = StyleLibrary.get_instance(use_database=False)
    styles = library.get_all_styles()
    
    print(f"\n📚 从 JSON 加载了 {len(styles)} 个风格:")
    for style in styles[:5]:
        print(f"   - ID {style.get('id')}: {style.get('name')}")
    
    return len(styles) > 0


def main():
    """运行所有测试"""
    print("\n" + "=" * 60)
    print("🚀 StylePromptAgent 数据库集成测试")
    print("=" * 60)
    
    results = []
    
    # 测试 1: StyleLibrary 数据库读取
    try:
        results.append(("StyleLibrary 数据库读取", test_style_library()))
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        results.append(("StyleLibrary 数据库读取", False))
    
    # 测试 2: StylePromptResult
    try:
        results.append(("StylePromptResult 数据结构", test_style_prompt_result()))
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        results.append(("StylePromptResult 数据结构", False))
    
    # 测试 3: 数据库连接
    try:
        results.append(("数据库连接和模型", test_save_to_database()))
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        results.append(("数据库连接和模型", False))
    
    # 测试 4: 数据库工具
    try:
        results.append(("数据库工具函数", test_db_tools()))
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        results.append(("数据库工具函数", False))
    
    # 测试 5: JSON 回退
    try:
        results.append(("StyleLibrary JSON 回退", test_style_library_json_fallback()))
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        results.append(("StyleLibrary JSON 回退", False))
    
    # 汇总
    print("\n" + "=" * 60)
    print("📊 测试结果汇总")
    print("=" * 60)
    
    passed = 0
    for name, success in results:
        status = "✅" if success else "❌"
        print(f"  {status} {name}")
        if success:
            passed += 1
    
    print(f"\n总计: {passed}/{len(results)} 通过")
    
    return passed == len(results)


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
