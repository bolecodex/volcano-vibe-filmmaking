#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试结构化流式对话接口

用法：
    python scripts/test_structured_stream.py
    
需要先启动后端服务：
    python -m backend.server
"""

import requests
import json
import sys


BASE_URL = "http://127.0.0.1:8765/api/novel-project"


def create_session(analysis_id: str) -> str:
    """创建会话"""
    response = requests.post(
        f"{BASE_URL}/sessions",
        json={"analysis_id": analysis_id}
    )
    
    if response.status_code != 200:
        print(f"❌ 创建会话失败: {response.text}")
        sys.exit(1)
    
    data = response.json()
    session_id = data["session_id"]
    project_title = data.get("project_title", "未知项目")
    
    print(f"✅ 会话创建成功")
    print(f"   Session ID: {session_id}")
    print(f"   Project: {project_title}")
    print()
    
    return session_id


def test_structured_stream(session_id: str, message: str):
    """测试结构化流式对话"""
    print(f"📤 发送消息: {message}")
    print("-" * 60)
    
    response = requests.post(
        f"{BASE_URL}/chat/stream/structured",
        json={"session_id": session_id, "message": message},
        stream=True,
        headers={"Accept": "text/event-stream"}
    )
    
    if response.status_code != 200:
        print(f"❌ 请求失败: {response.text}")
        return
    
    # 统计事件
    event_counts = {
        "text": 0,
        "tool_call": 0,
        "tool_result": 0,
        "error": 0,
        "usage": 0,
        "done": 0,
    }
    
    full_text = []
    tool_calls = []
    tool_results = []
    
    current_event_type = None
    current_data = ""
    
    for line in response.iter_lines(decode_unicode=True):
        if not line:
            # 空行表示事件结束
            if current_event_type and current_data:
                try:
                    event_data = json.loads(current_data)
                    event_type = event_data.get("type", current_event_type)
                    
                    event_counts[event_type] = event_counts.get(event_type, 0) + 1
                    
                    if event_type == "text":
                        content = event_data.get("content", "")
                        full_text.append(content)
                        print(content, end="", flush=True)
                    
                    elif event_type == "tool_call":
                        tool_name = event_data.get("name", "")
                        tool_args = event_data.get("args", {})
                        tool_calls.append(event_data)
                        print(f"\n🔧 [工具调用] {tool_name}")
                        if tool_args:
                            args_str = json.dumps(tool_args, ensure_ascii=False, indent=2)
                            # 缩进每一行
                            for arg_line in args_str.split("\n"):
                                print(f"   {arg_line}")
                    
                    elif event_type == "tool_result":
                        tool_name = event_data.get("name", "")
                        success = event_data.get("success", False)
                        result = event_data.get("result", "")
                        tool_results.append(event_data)
                        status = "✅" if success else "❌"
                        print(f"\n   {status} [结果] {tool_name}")
                        # 显示结果摘要（最多200字符）
                        result_str = str(result)
                        if len(result_str) > 200:
                            result_str = result_str[:200] + "..."
                        for result_line in result_str.split("\n")[:5]:
                            print(f"      {result_line}")
                    
                    elif event_type == "error":
                        error_msg = event_data.get("message", "未知错误")
                        print(f"\n❌ [错误] {error_msg}")
                    
                    elif event_type == "usage":
                        usage_data = event_data.get("data", {})
                        print(f"\n\n📊 Token 使用:")
                        print(f"   输入: {usage_data.get('input_tokens', 0)}")
                        print(f"   输出: {usage_data.get('output_tokens', 0)}")
                        print(f"   总计: {usage_data.get('total_tokens', 0)}")
                    
                    elif event_type == "done":
                        print("\n\n✅ 对话完成")
                    
                except json.JSONDecodeError:
                    pass
            
            current_event_type = None
            current_data = ""
            continue
        
        if line.startswith(":"):
            # SSE 注释行
            continue
        
        if line.startswith("event:"):
            current_event_type = line[6:].strip()
        elif line.startswith("data:"):
            current_data = line[5:].strip()
    
    print()
    print("-" * 60)
    print("📈 事件统计:")
    for event_type, count in event_counts.items():
        if count > 0:
            print(f"   {event_type}: {count}")
    
    print()
    print(f"🔧 工具调用: {len(tool_calls)} 次")
    print(f"📝 文本长度: {len(''.join(full_text))} 字符")


def test_simple_stream(session_id: str, message: str):
    """测试简单流式对话（对比用）"""
    print(f"📤 [简单模式] 发送消息: {message}")
    print("-" * 60)
    
    response = requests.post(
        f"{BASE_URL}/chat/stream",
        json={"session_id": session_id, "message": message},
        stream=True,
        headers={"Accept": "text/event-stream"}
    )
    
    if response.status_code != 200:
        print(f"❌ 请求失败: {response.text}")
        return
    
    for line in response.iter_lines(decode_unicode=True):
        if not line:
            continue
        if line.startswith("data:"):
            content = line[5:].strip()
            if content == "[DONE]":
                print("\n\n✅ 对话完成")
                break
            elif content.startswith("[ERROR]"):
                print(f"\n❌ 错误: {content[7:]}")
                break
            else:
                print(content, end="", flush=True)
    
    print()


def main():
    """主函数"""
    print("=" * 60)
    print("🧪 结构化流式对话接口测试")
    print("=" * 60)
    print()
    
    # 使用环境变量或命令行参数获取 analysis_id
    if len(sys.argv) > 1:
        analysis_id = sys.argv[1]
    else:
        # 尝试获取一个存在的项目
        try:
            response = requests.get("http://127.0.0.1:8765/api/projects")
            if response.status_code == 200:
                projects = response.json().get("projects", [])
                if projects:
                    analysis_id = projects[0].get("project_id")
                    print(f"📂 使用项目: {projects[0].get('name', analysis_id)}")
                else:
                    print("❌ 没有可用的项目，请先创建项目")
                    print("   用法: python scripts/test_structured_stream.py <analysis_id>")
                    sys.exit(1)
            else:
                print("❌ 无法获取项目列表，请手动指定 analysis_id")
                print("   用法: python scripts/test_structured_stream.py <analysis_id>")
                sys.exit(1)
        except Exception as e:
            print(f"❌ 连接后端失败: {e}")
            print("   请确保后端服务已启动: python -m backend.server")
            sys.exit(1)
    
    print()
    
    # 创建会话
    session_id = create_session(analysis_id)
    
    # 测试消息列表
    test_messages = [
        "分析一下这个项目有多少角色和场景？",
        # "创建一个叫李白的角色，性别男，25岁，性格豪放不羁",
    ]
    
    for message in test_messages:
        print("=" * 60)
        test_structured_stream(session_id, message)
        print()
    
    print("=" * 60)
    print("🎉 测试完成!")


if __name__ == "__main__":
    main()
