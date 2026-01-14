# -*- coding: utf-8 -*-
"""
🧪 PublicCharacterAgent 页面上下文功能测试

测试前端上下文注入功能是否正常工作。
"""

import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_page_context_model():
    """测试 PageContext 模型"""
    print("\n" + "=" * 60)
    print("📋 测试 1: PageContext 模型")
    print("=" * 60)
    
    from backend.api.common.page_context import (
        PageContext,
        EntityFocus,
        SelectedEntity,
        enhance_message_with_page_context,
    )
    
    # 测试 1.1: 基础页面上下文
    ctx = PageContext(
        page="character-library",
        tab="public-characters",
    )
    text = ctx.to_prompt_text()
    print(f"\n✅ 基础上下文:\n{text}")
    assert "公共角色库" in text
    
    # 测试 1.2: 带聚焦实体的上下文
    ctx = PageContext(
        page="character-library",
        tab="public-characters",
        focus=EntityFocus(
            type="public_character",
            id=42,
            name="白衣剑客",
            context={"category": "古风", "gender": "男"}
        ),
    )
    text = ctx.to_prompt_text()
    print(f"\n✅ 带聚焦实体的上下文:\n{text}")
    assert "白衣剑客" in text
    assert "ID:42" in text
    assert "古风" in text
    
    # 测试 1.3: 带选中实体的上下文
    ctx = PageContext(
        page="character-library",
        tab="public-characters",
        selected=[
            SelectedEntity(type="public_character", id=42, name="白衣剑客"),
            SelectedEntity(type="public_character", id=43, name="红衣少女"),
        ],
    )
    text = ctx.to_prompt_text()
    print(f"\n✅ 带选中实体的上下文:\n{text}")
    assert "已选: 2 个公共角色" in text
    assert "ID:42" in text
    assert "ID:43" in text
    
    print("\n✅ PageContext 模型测试通过!")
    return True


def test_enhance_message():
    """测试消息增强函数"""
    print("\n" + "=" * 60)
    print("📋 测试 2: enhance_message_with_page_context 函数")
    print("=" * 60)
    
    from backend.api.common.page_context import (
        PageContext,
        EntityFocus,
        enhance_message_with_page_context,
    )
    
    # 测试 2.1: 无上下文时返回原消息
    message = "生成预览图"
    result = enhance_message_with_page_context(message, None)
    assert result == message
    print(f"\n✅ 无上下文时返回原消息: '{result}'")
    
    # 测试 2.2: 有上下文时注入标签
    ctx = PageContext(
        page="character-library",
        tab="public-characters",
        focus=EntityFocus(
            type="public_character",
            id=42,
            name="白衣剑客",
        ),
    )
    result = enhance_message_with_page_context(message, ctx)
    print(f"\n✅ 增强后的消息:\n{result}")
    assert "<page_context>" in result
    assert "</page_context>" in result
    assert "白衣剑客" in result
    assert "ID:42" in result
    assert "生成预览图" in result
    
    print("\n✅ 消息增强函数测试通过!")
    return True


def test_api_import():
    """测试 API 导入"""
    print("\n" + "=" * 60)
    print("📋 测试 3: API 模块导入")
    print("=" * 60)
    
    # 测试 novel_project.py 导入
    try:
        from backend.api.novel_project import (
            PageContext,
            ChatRequest,
            enhance_message_with_page_context,
        )
        print("✅ novel_project.py 导入成功")
    except ImportError as e:
        print(f"❌ novel_project.py 导入失败: {e}")
        return False
    
    # 测试 public_character_agent.py 导入
    try:
        from backend.api.public_character_agent import (
            ChatRequest,
            router,
        )
        # 检查 ChatRequest 是否有 page_context 字段
        fields = ChatRequest.model_fields
        assert "page_context" in fields, "ChatRequest 缺少 page_context 字段"
        print("✅ public_character_agent.py 导入成功")
        print(f"   ChatRequest 字段: {list(fields.keys())}")
    except ImportError as e:
        print(f"❌ public_character_agent.py 导入失败: {e}")
        return False
    except AssertionError as e:
        print(f"❌ {e}")
        return False
    
    print("\n✅ API 模块导入测试通过!")
    return True


def test_prompts():
    """测试提示词更新"""
    print("\n" + "=" * 60)
    print("📋 测试 4: 系统提示词")
    print("=" * 60)
    
    from agents.public_character_agent.prompts import get_system_prompt
    
    prompt = get_system_prompt()
    
    # 检查关键内容
    checks = [
        ("页面上下文理解", "📍 页面上下文理解" in prompt or "页面上下文" in prompt),
        ("<page_context> 标签说明", "<page_context>" in prompt),
        ("聚焦实体说明", "🎯 聚焦" in prompt),
        ("已选实体说明", "☑️ 已选" in prompt),
        ("示例对话", "白衣剑客" in prompt or "generate_public_character_preview" in prompt),
    ]
    
    all_passed = True
    for name, passed in checks:
        status = "✅" if passed else "❌"
        print(f"   {status} {name}")
        if not passed:
            all_passed = False
    
    if all_passed:
        print("\n✅ 系统提示词测试通过!")
    else:
        print("\n❌ 系统提示词测试失败!")
    
    return all_passed


def run_all_tests():
    """运行所有测试"""
    print("\n" + "🧪" * 30)
    print("PublicCharacterAgent 页面上下文功能测试")
    print("🧪" * 30)
    
    results = []
    
    # 运行各项测试
    results.append(("PageContext 模型", test_page_context_model()))
    results.append(("消息增强函数", test_enhance_message()))
    results.append(("API 模块导入", test_api_import()))
    results.append(("系统提示词", test_prompts()))
    
    # 输出总结
    print("\n" + "=" * 60)
    print("📊 测试结果汇总")
    print("=" * 60)
    
    passed = 0
    failed = 0
    for name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"   {status} - {name}")
        if result:
            passed += 1
        else:
            failed += 1
    
    print(f"\n总计: {passed} 通过, {failed} 失败")
    
    if failed == 0:
        print("\n🎉 所有测试通过!")
        return True
    else:
        print("\n⚠️ 存在失败的测试!")
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
