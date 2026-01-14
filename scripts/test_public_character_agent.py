#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
🧪 公共角色库助手 Agent 测试脚本

测试内容：
1. 工具导入测试
2. SSE 事件类型注册测试
3. Agent 创建测试
4. 工具功能测试
5. Agent 对话测试
"""

import sys
import os
import json
from datetime import datetime

# 添加项目根目录到 path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

# 测试结果收集
test_results = []

def log_test(name: str, passed: bool, message: str = "", details: str = ""):
    """记录测试结果"""
    status = "✅ PASS" if passed else "❌ FAIL"
    print(f"{status} | {name}")
    if message:
        print(f"       {message}")
    if details and not passed:
        print(f"       详情: {details}")
    test_results.append({
        "name": name,
        "passed": passed,
        "message": message,
        "details": details,
    })


def test_sse_events():
    """测试 SSE 事件类型注册"""
    print("\n" + "="*60)
    print("📋 测试 1: SSE 事件类型注册")
    print("="*60)
    
    try:
        from backend.services.message_registry import (
            SSEEvents, EventCategory, EventAction, message_registry
        )
        
        # 检查新增的事件类型
        expected_events = [
            "PUBLIC_CHARACTER_CREATED",
            "PUBLIC_CHARACTER_UPDATED",
            "PUBLIC_CHARACTER_DELETED",
            "PUBLIC_CHARACTER_IMAGE_GENERATING",
            "PUBLIC_CHARACTER_IMAGE_COMPLETED",
            "PUBLIC_CHARACTER_IMAGE_FAILED",
        ]
        
        for event_name in expected_events:
            if hasattr(SSEEvents, event_name):
                event_type = getattr(SSEEvents, event_name)
                # 检查是否在注册表中
                if message_registry.get_event(event_type):
                    log_test(f"SSE 事件: {event_name}", True, f"类型: {event_type}")
                else:
                    log_test(f"SSE 事件: {event_name}", False, "事件未在注册表中注册")
            else:
                log_test(f"SSE 事件: {event_name}", False, "事件类型常量不存在")
        
        # 检查 EventCategory
        if hasattr(EventCategory, "PUBLIC_LIBRARY"):
            log_test("EventCategory.PUBLIC_LIBRARY", True)
        else:
            log_test("EventCategory.PUBLIC_LIBRARY", False, "分类不存在")
        
        # 检查 EventAction.GENERATING
        if hasattr(EventAction, "GENERATING"):
            log_test("EventAction.GENERATING", True)
        else:
            log_test("EventAction.GENERATING", False, "动作不存在")
            
    except Exception as e:
        log_test("SSE 事件类型导入", False, str(e))


def test_tools_import():
    """测试工具导入"""
    print("\n" + "="*60)
    print("🔧 测试 2: 公共库工具导入")
    print("="*60)
    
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
        )
        
        log_test("工具模块导入", True, f"共 {len(PUBLIC_LIBRARY_TOOLS)} 个工具")
        
        # 检查每个工具
        tool_names = [
            "list_public_characters",
            "get_public_character",
            "search_public_characters",
            "create_public_character",
            "update_public_character",
            "delete_public_character",
            "generate_public_character_preview",
        ]
        
        for name in tool_names:
            tool = eval(name)
            if hasattr(tool, "name") and hasattr(tool, "description"):
                log_test(f"工具: {name}", True, f"描述: {tool.description[:50]}...")
            else:
                log_test(f"工具: {name}", False, "缺少 name 或 description 属性")
                
    except Exception as e:
        log_test("工具导入", False, str(e))


def test_agent_creation():
    """测试 Agent 创建"""
    print("\n" + "="*60)
    print("🤖 测试 3: Agent 创建")
    print("="*60)
    
    try:
        from agents.public_character_agent import PublicCharacterCreatorAgent
        
        log_test("Agent 类导入", True)
        
        # 创建 Agent（不启用详细日志）
        agent = PublicCharacterCreatorAgent(verbose=False)
        
        if agent._agent is not None:
            log_test("Agent 实例创建", True, f"Thread ID: {agent.thread_id}")
        else:
            log_test("Agent 实例创建", False, "内部 agent 为 None")
        
        if agent.tools and len(agent.tools) > 0:
            log_test("工具绑定", True, f"绑定了 {len(agent.tools)} 个工具")
        else:
            log_test("工具绑定", False, "没有绑定工具")
            
    except ImportError as e:
        log_test("Agent 导入", False, f"导入失败: {e}")
    except Exception as e:
        log_test("Agent 创建", False, str(e))


def test_list_characters_tool():
    """测试列出公共角色工具"""
    print("\n" + "="*60)
    print("📋 测试 4: list_public_characters 工具")
    print("="*60)
    
    try:
        from backend.db_tools.public_library_tools import list_public_characters
        
        # 调用工具
        result_str = list_public_characters.invoke({"limit": 5})
        result = json.loads(result_str)
        
        if result.get("success"):
            log_test(
                "list_public_characters",
                True,
                f"返回 {len(result.get('characters', []))} 个角色，总数 {result.get('total', 0)}"
            )
        else:
            log_test("list_public_characters", False, result.get("error", "未知错误"))
            
    except Exception as e:
        log_test("list_public_characters", False, str(e))


def test_create_and_delete_character():
    """测试创建和删除角色"""
    print("\n" + "="*60)
    print("✏️ 测试 5: 创建和删除角色")
    print("="*60)
    
    created_id = None
    
    try:
        from backend.db_tools.public_library_tools import (
            create_public_character,
            get_public_character,
            delete_public_character,
        )
        
        # 创建测试角色
        test_name = f"测试角色_{datetime.now().strftime('%H%M%S')}"
        create_result_str = create_public_character.invoke({
            "name": test_name,
            "gender": "male",
            "personality": "测试性格",
            "appearance": "测试外貌",
            "category": "原创",
            "tags": "测试,自动化",
        })
        create_result = json.loads(create_result_str)
        
        if create_result.get("success"):
            created_id = create_result.get("character_id")
            log_test("创建角色", True, f"ID: {created_id}, 名称: {test_name}")
            
            # 验证角色存在
            get_result_str = get_public_character.invoke({"character_id": created_id})
            get_result = json.loads(get_result_str)
            
            if get_result.get("success"):
                char = get_result.get("character", {})
                log_test("查询角色", True, f"名称: {char.get('name')}, 分类: {char.get('category')}")
            else:
                log_test("查询角色", False, get_result.get("error"))
            
            # 删除测试角色
            delete_result_str = delete_public_character.invoke({"character_id": created_id})
            delete_result = json.loads(delete_result_str)
            
            if delete_result.get("success"):
                log_test("删除角色", True, f"已删除 ID: {created_id}")
            else:
                log_test("删除角色", False, delete_result.get("error"))
        else:
            log_test("创建角色", False, create_result.get("error"))
            
    except Exception as e:
        log_test("创建/删除角色", False, str(e))
        # 清理：尝试删除测试角色
        if created_id:
            try:
                from backend.db_tools.public_library_tools import delete_public_character
                delete_public_character.invoke({"character_id": created_id})
            except:
                pass


def test_api_import():
    """测试 API 路由导入"""
    print("\n" + "="*60)
    print("🌐 测试 6: API 路由导入")
    print("="*60)
    
    try:
        from backend.api.public_character_agent import router
        
        # 检查路由
        routes = [route.path for route in router.routes]
        log_test("API 路由导入", True, f"共 {len(routes)} 个路由")
        
        expected_routes = [
            "/sessions",
            "/chat",
            "/chat/stream",
            "/chat/stream/structured",
        ]
        
        for expected in expected_routes:
            if any(expected in route for route in routes):
                log_test(f"路由: {expected}", True)
            else:
                log_test(f"路由: {expected}", False, "路由不存在")
                
    except Exception as e:
        log_test("API 路由导入", False, str(e))


def test_agent_chat():
    """测试 Agent 对话（可选，需要 LLM）"""
    print("\n" + "="*60)
    print("💬 测试 7: Agent 对话（需要 LLM 配置）")
    print("="*60)
    
    # 检查是否有 LLM 配置
    try:
        from core.config import get_llm_config
        config = get_llm_config()
        
        if not config.api_key:
            log_test("Agent 对话", True, "跳过（未配置 API Key）")
            return
            
    except Exception as e:
        log_test("LLM 配置检查", False, str(e))
        return
    
    try:
        from agents.public_character_agent import PublicCharacterCreatorAgent
        
        agent = PublicCharacterCreatorAgent(verbose=False)
        
        # 简单测试：列出角色
        response = agent.chat("列出公共角色库中的角色，只要前3个")
        
        if response and len(response) > 10:
            log_test("Agent 对话", True, f"回复长度: {len(response)} 字符")
            print(f"       回复预览: {response[:200]}...")
        else:
            log_test("Agent 对话", False, "回复为空或太短")
            
    except Exception as e:
        log_test("Agent 对话", False, str(e))


def generate_report():
    """生成测试报告"""
    print("\n")
    print("="*60)
    print("📊 测试报告")
    print("="*60)
    
    passed = sum(1 for r in test_results if r["passed"])
    failed = sum(1 for r in test_results if not r["passed"])
    total = len(test_results)
    
    print(f"\n总计: {total} 项测试")
    print(f"✅ 通过: {passed}")
    print(f"❌ 失败: {failed}")
    print(f"通过率: {passed/total*100:.1f}%")
    
    if failed > 0:
        print("\n失败的测试:")
        for r in test_results:
            if not r["passed"]:
                print(f"  - {r['name']}: {r['message']}")
    
    print("\n" + "="*60)
    
    # 返回是否全部通过
    return failed == 0


def main():
    """运行所有测试"""
    print("🧪 公共角色库助手 Agent 测试")
    print(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*60)
    
    # 运行测试
    test_sse_events()
    test_tools_import()
    test_agent_creation()
    test_list_characters_tool()
    test_create_and_delete_character()
    test_api_import()
    test_agent_chat()
    
    # 生成报告
    all_passed = generate_report()
    
    # 返回退出码
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
