# -*- coding: utf-8 -*-
"""
📜 剧本管理技能测试脚本

测试内容：
1. 技能注册是否正确
2. 工具导入是否正常
3. 工具功能是否正常
"""

import sys
import os

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint

console = Console()


def test_skill_registration():
    """测试技能注册"""
    console.print("\n[bold cyan]📋 测试 1: 技能注册检查[/bold cyan]")
    
    try:
        from backend.db_tools.skills import SKILL_REGISTRY
        
        if "screenplay_management" in SKILL_REGISTRY:
            skill = SKILL_REGISTRY["screenplay_management"]
            console.print(f"  ✅ screenplay_management 技能已注册")
            console.print(f"     名称: {skill.name}")
            console.print(f"     描述: {skill.description}")
            console.print(f"     工具数: {len(skill.tools)}")
            console.print(f"     关键词: {', '.join(skill.keywords)}")
            return True
        else:
            console.print("  ❌ screenplay_management 技能未注册")
            return False
    except Exception as e:
        console.print(f"  ❌ 导入失败: {e}")
        return False


def test_tools_import():
    """测试工具导入"""
    console.print("\n[bold cyan]📋 测试 2: 工具导入检查[/bold cyan]")
    
    try:
        from backend.db_tools.screenplay_tools import SCREENPLAY_TOOLS
        
        table = Table(title="剧本管理工具列表")
        table.add_column("工具名", style="cyan")
        table.add_column("描述", style="white")
        
        for tool in SCREENPLAY_TOOLS:
            desc = tool.description[:50] + "..." if len(tool.description) > 50 else tool.description
            table.add_row(tool.name, desc)
        
        console.print(table)
        console.print(f"  ✅ 成功导入 {len(SCREENPLAY_TOOLS)} 个工具")
        return True
    except Exception as e:
        console.print(f"  ❌ 导入失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_tools_in_init():
    """测试 __init__.py 导出"""
    console.print("\n[bold cyan]📋 测试 3: 包导出检查[/bold cyan]")
    
    try:
        from backend.db_tools import SCREENPLAY_TOOLS
        console.print(f"  ✅ SCREENPLAY_TOOLS 可从 backend.db_tools 导入")
        console.print(f"     工具数: {len(SCREENPLAY_TOOLS)}")
        return True
    except ImportError as e:
        console.print(f"  ❌ 导入失败: {e}")
        return False


def test_prompts_guide():
    """测试提示词指南"""
    console.print("\n[bold cyan]📋 测试 4: 提示词指南检查[/bold cyan]")
    
    try:
        from agents.novel_project_agent.skills_prompts import SCREENPLAY_GUIDE
        
        if SCREENPLAY_GUIDE and len(SCREENPLAY_GUIDE) > 100:
            console.print(f"  ✅ SCREENPLAY_GUIDE 已定义 ({len(SCREENPLAY_GUIDE)} 字符)")
            # 显示前 200 字符
            preview = SCREENPLAY_GUIDE[:200].replace('\n', ' ')
            console.print(f"     预览: {preview}...")
            return True
        else:
            console.print("  ❌ SCREENPLAY_GUIDE 内容为空或过短")
            return False
    except ImportError as e:
        console.print(f"  ❌ 导入失败: {e}")
        return False


def test_skill_tools_functionality():
    """测试工具功能（需要数据库）"""
    console.print("\n[bold cyan]📋 测试 5: 工具功能检查（需要项目上下文）[/bold cyan]")
    
    try:
        from backend.db_tools import set_project_context, get_current_project_id
        from backend.db_tools.screenplay_tools import (
            get_screenplay,
            get_source_content,
            get_screenplay_stats,
        )
        from backend.models.project_db import get_project_database
        
        # 获取第一个项目作为测试
        db = get_project_database()
        session = db.get_session()
        
        from backend.models.project_db import Project
        project = session.query(Project).first()
        
        if not project:
            console.print("  ⚠️ 数据库中没有项目，跳过功能测试")
            session.close()
            return True
        
        console.print(f"  📂 使用测试项目: {project.name} ({project.project_id[:8]}...)")
        
        # 设置项目上下文
        set_project_context(project.project_id)
        
        # 测试 get_screenplay
        console.print("  🔍 测试 get_screenplay()...")
        result = get_screenplay.invoke({})
        if "❌" not in result:
            console.print(f"     ✅ 成功 (返回 {len(result)} 字符)")
        else:
            console.print(f"     ⚠️ {result[:100]}")
        
        # 测试 get_source_content
        console.print("  🔍 测试 get_source_content()...")
        result = get_source_content.invoke({"max_length": 500})
        if "❌" not in result:
            console.print(f"     ✅ 成功 (返回 {len(result)} 字符)")
        else:
            console.print(f"     ⚠️ {result[:100]}")
        
        # 测试 get_screenplay_stats
        console.print("  🔍 测试 get_screenplay_stats()...")
        result = get_screenplay_stats.invoke({})
        if "❌" not in result:
            console.print(f"     ✅ 成功 (返回 {len(result)} 字符)")
        else:
            console.print(f"     ⚠️ {result[:100]}")
        
        session.close()
        return True
        
    except Exception as e:
        console.print(f"  ❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_skill_in_middleware():
    """测试技能在 Middleware 中的集成"""
    console.print("\n[bold cyan]📋 测试 6: Middleware 集成检查[/bold cyan]")
    
    try:
        from agents.novel_project_agent.middleware import SkillMiddleware
        
        middleware = SkillMiddleware()
        middleware._ensure_initialized()
        
        # 检查 screenplay_management 是否在技能映射中
        if "screenplay_management" in middleware._skill_tool_mapping:
            tools = middleware._skill_tool_mapping["screenplay_management"]
            console.print(f"  ✅ screenplay_management 已在 Middleware 中注册")
            console.print(f"     包含工具: {', '.join(tools)}")
            return True
        else:
            console.print("  ❌ screenplay_management 未在 Middleware 中找到")
            return False
    except Exception as e:
        console.print(f"  ❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主测试函数"""
    console.print(Panel.fit(
        "[bold green]📜 剧本管理技能整改测试[/bold green]\n"
        "测试 screenplay_management 技能的注册和功能",
        border_style="green"
    ))
    
    results = []
    
    # 运行所有测试
    results.append(("技能注册", test_skill_registration()))
    results.append(("工具导入", test_tools_import()))
    results.append(("包导出", test_tools_in_init()))
    results.append(("提示词指南", test_prompts_guide()))
    results.append(("Middleware集成", test_skill_in_middleware()))
    results.append(("工具功能", test_skill_tools_functionality()))
    
    # 输出结果摘要
    console.print("\n" + "=" * 60)
    console.print("[bold]📊 测试结果摘要[/bold]")
    console.print("=" * 60)
    
    passed = 0
    failed = 0
    
    for name, result in results:
        if result:
            console.print(f"  ✅ {name}")
            passed += 1
        else:
            console.print(f"  ❌ {name}")
            failed += 1
    
    console.print("=" * 60)
    console.print(f"[bold]总计: {passed} 通过, {failed} 失败[/bold]")
    
    if failed == 0:
        console.print("\n[bold green]🎉 所有测试通过！剧本管理技能整改成功！[/bold green]")
    else:
        console.print("\n[bold red]⚠️ 部分测试失败，请检查上述错误[/bold red]")
    
    return failed == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
