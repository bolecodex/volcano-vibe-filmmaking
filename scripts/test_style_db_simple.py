#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
简化测试 - 仅测试 StylePromptAgent 的数据库集成部分
"""

import sys
import json
from pathlib import Path
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# 添加项目根目录
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def test_database_models():
    """测试数据库模型"""
    print("\n" + "=" * 60)
    print("🧪 测试 1: 数据库模型")
    print("=" * 60)
    
    from backend.models.project_db import (
        StyleTemplate, StyleAnchor, Project, get_project_database
    )
    
    db = get_project_database()
    session = db.get_session()
    
    try:
        # 1. 查询风格模版
        templates = session.query(StyleTemplate).filter(
            StyleTemplate.is_public == True
        ).all()
        
        print(f"\n📚 StyleTemplate 表有 {len(templates)} 条记录:")
        for t in templates[:5]:
            print(f"   ID {t.id}: {t.name} ({t.category or '无分类'})")
            print(f"      描述: {(t.description or '')[:40]}...")
            print(f"      style_prompt: {(t.style_prompt or '')[:40]}...")
        
        # 2. 查询项目
        projects = session.query(Project).all()
        print(f"\n📁 Project 表有 {len(projects)} 条记录")
        
        # 3. 查询风格锚点
        anchors = session.query(StyleAnchor).all()
        print(f"\n🔗 StyleAnchor 表有 {len(anchors)} 条记录")
        
        for anchor in anchors:
            print(f"   项目ID: {anchor.project_id}")
            print(f"   模版ID: {anchor.template_id}")
            print(f"   基础风格: {anchor.base_style}")
            print(f"   style_prompt: {(anchor.style_prompt or '')[:40]}...")
        
        return len(templates) > 0
    finally:
        session.close()


def test_style_library_from_db():
    """测试从数据库读取风格库"""
    print("\n" + "=" * 60)
    print("🧪 测试 2: 从数据库读取风格库")
    print("=" * 60)
    
    from backend.models.project_db import StyleTemplate, get_project_database
    
    db = get_project_database()
    session = db.get_session()
    
    try:
        templates = session.query(StyleTemplate).filter(
            StyleTemplate.is_public == True
        ).order_by(StyleTemplate.usage_count.desc()).all()
        
        styles = []
        for template in templates:
            styles.append({
                "id": template.id,
                "name": template.name,
                "description": template.description or "",
                "image": template.preview_image_path or "",
                "category": template.category,
                "style_prompt": template.style_prompt,
                "negative_prompt": template.negative_prompt,
                "lighting_style": template.lighting_style,
                "color_palette": template.color_palette,
                "reference_images": template.reference_images,
                "tags": template.tags,
                "is_builtin": template.is_builtin,
            })
        
        print(f"\n📚 转换为 styles 格式: {len(styles)} 个")
        for s in styles[:3]:
            print(f"\n   ID {s['id']}: {s['name']}")
            print(f"   category: {s['category']}")
            print(f"   style_prompt: {(s['style_prompt'] or '')[:50]}...")
            print(f"   is_builtin: {s['is_builtin']}")
        
        # 生成 LLM Prompt 摘要
        lines = []
        for style in styles:
            lines.append(f"- **ID {style['id']}: {style['name']}**")
            desc = style.get('description', '')
            if desc:
                lines.append(f"  描述: {desc[:60]}...")
        
        summary = "\n".join(lines)
        print(f"\n📝 Prompt 摘要预览:\n{summary[:500]}")
        
        return len(styles) > 0
    finally:
        session.close()


def test_style_prompt_result_structure():
    """测试 StylePromptResult 的结构（模拟）"""
    print("\n" + "=" * 60)
    print("🧪 测试 3: StylePromptResult 结构")
    print("=" * 60)
    
    # 模拟 StylePromptResult 的 to_style_anchor_dict 方法
    @dataclass
    class StylePromptResultMock:
        matched_style_id: int = 0
        matched_style_name: str = ""
        matched_style_description: str = ""
        base_style: str = ""
        style_prompt: str = ""
        negative_prompt: str = ""
        lighting_style: str = ""
        color_palette: List[str] = field(default_factory=list)
        reference_images: List[str] = field(default_factory=list)
        
        def to_style_anchor_dict(self) -> Dict[str, Any]:
            return {
                "template_id": self.matched_style_id if self.matched_style_id > 0 else None,
                "base_style": self.base_style or self.matched_style_name,
                "style_prompt": self.style_prompt or self.matched_style_description,
                "negative_prompt": self.negative_prompt,
                "lighting_style": self.lighting_style,
                "color_palette": self.color_palette if self.color_palette else None,
                "reference_images": self.reference_images if self.reference_images else None,
            }
    
    # 创建测试数据
    result = StylePromptResultMock(
        matched_style_id=5,
        matched_style_name="国风仙侠",
        matched_style_description="二次元国风仙侠风格",
        base_style="anime",
        style_prompt="国漫风格，仙侠题材，高清",
        negative_prompt="低质量，模糊",
        lighting_style="dramatic",
        color_palette=["#FF5733", "#33FF57"],
    )
    
    anchor_data = result.to_style_anchor_dict()
    
    print(f"\n💾 to_style_anchor_dict() 输出:")
    for key, value in anchor_data.items():
        print(f"   {key}: {value}")
    
    # 验证
    assert anchor_data["template_id"] == 5
    assert anchor_data["base_style"] == "anime"
    assert anchor_data["style_prompt"] == "国漫风格，仙侠题材，高清"
    
    print("\n✅ 结构验证通过!")
    return True


def test_save_style_anchor():
    """测试保存 StyleAnchor"""
    print("\n" + "=" * 60)
    print("🧪 测试 4: 保存 StyleAnchor")
    print("=" * 60)
    
    from backend.models.project_db import (
        Project, StyleAnchor, get_project_database
    )
    from datetime import datetime
    
    db = get_project_database()
    session = db.get_session()
    
    try:
        # 查找项目
        project = session.query(Project).first()
        if not project:
            print("\n⚠️ 没有项目，跳过测试")
            return True
        
        print(f"\n📁 使用项目: {project.name} (ID: {project.id})")
        
        # 模拟 StylePromptResult 的输出
        anchor_data = {
            "template_id": 5,  # 国风仙侠
            "base_style": "anime",
            "style_prompt": "测试风格提示词 - 国漫仙侠风格",
            "negative_prompt": "低质量",
            "lighting_style": "dramatic",
        }
        
        # 查找或创建 StyleAnchor
        style_anchor = session.query(StyleAnchor).filter(
            StyleAnchor.project_id == project.id
        ).first()
        
        if style_anchor:
            print(f"\n🔄 更新现有 StyleAnchor (ID: {style_anchor.id})")
            for key, value in anchor_data.items():
                if value is not None:
                    setattr(style_anchor, key, value)
            style_anchor.updated_at = datetime.utcnow()
            action = "updated"
        else:
            print("\n➕ 创建新 StyleAnchor")
            style_anchor = StyleAnchor(
                project_id=project.id,
                **anchor_data
            )
            session.add(style_anchor)
            action = "created"
        
        session.commit()
        
        print(f"\n✅ StyleAnchor {action}!")
        print(f"   ID: {style_anchor.id}")
        print(f"   template_id: {style_anchor.template_id}")
        print(f"   base_style: {style_anchor.base_style}")
        print(f"   style_prompt: {style_anchor.style_prompt}")
        
        return True
    except Exception as e:
        session.rollback()
        print(f"\n❌ 失败: {e}")
        return False
    finally:
        session.close()


def test_db_tools():
    """测试数据库工具"""
    print("\n" + "=" * 60)
    print("🧪 测试 5: 数据库工具函数")
    print("=" * 60)
    
    from backend.db_tools.style_tools import STYLE_TOOLS
    
    print(f"\n🔧 STYLE_TOOLS 有 {len(STYLE_TOOLS)} 个工具:")
    for tool in STYLE_TOOLS:
        print(f"   - {tool.name}")
    
    # 测试 list_style_templates
    list_tool = next(t for t in STYLE_TOOLS if t.name == "list_style_templates")
    result = list_tool.invoke({})
    print(f"\n📚 list_style_templates 结果:\n{result[:500]}...")
    
    # 测试 get_style_template
    get_tool = next(t for t in STYLE_TOOLS if t.name == "get_style_template")
    result = get_tool.invoke({"template_id": 5})
    print(f"\n🎨 get_style_template(5) 结果:\n{result}")
    
    return True


def main():
    """运行所有测试"""
    print("\n" + "=" * 60)
    print("🚀 StylePromptAgent 数据库集成简化测试")
    print("=" * 60)
    
    results = []
    
    tests = [
        ("数据库模型", test_database_models),
        ("从数据库读取风格库", test_style_library_from_db),
        ("StylePromptResult 结构", test_style_prompt_result_structure),
        ("保存 StyleAnchor", test_save_style_anchor),
        ("数据库工具函数", test_db_tools),
    ]
    
    for name, test_func in tests:
        try:
            results.append((name, test_func()))
        except Exception as e:
            print(f"\n❌ 测试失败: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))
    
    # 汇总
    print("\n" + "=" * 60)
    print("📊 测试结果汇总")
    print("=" * 60)
    
    passed = sum(1 for _, success in results if success)
    for name, success in results:
        status = "✅" if success else "❌"
        print(f"  {status} {name}")
    
    print(f"\n总计: {passed}/{len(results)} 通过")
    
    return passed == len(results)


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

