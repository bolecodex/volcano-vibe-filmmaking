#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🧪 TTS JSONL 流式 API 测试脚本

测试重构后的 JSONL 流式响应是否正常工作。
支持两种测试模式：
1. 直接测试 Agent（不需要启动服务器）
2. 通过 HTTP 测试 API（需要启动服务器）

使用方法:
    # 测试 Agent 层
    python scripts/test_tts_jsonl.py agent
    
    # 测试 API 层（需要先启动后端服务器）
    python scripts/test_tts_jsonl.py api
    
    # 测试 JSONL 渲染器
    python scripts/test_tts_jsonl.py renderer
"""

import sys
import json
import asyncio
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def test_jsonl_renderer():
    """测试 JSONL 渲染器"""
    print("\n" + "=" * 60)
    print("🎨 测试 JSONL 渲染器")
    print("=" * 60)
    
    from backend.doubao_tts_v2.jsonl_renderer import (
        render_info,
        render_success,
        render_error,
        render_thinking,
        render_dialogue,
        render_voice_mapping,
        render_audio,
        render_progress,
        render_done,
        parse_jsonl_line,
        is_done_event,
        is_component_event,
    )
    
    # 测试各种渲染函数
    test_cases = [
        ("render_info", render_info("开始分析...")),
        ("render_success", render_success("分析完成")),
        ("render_error", render_error("发生错误", "ERR001")),
        ("render_thinking", render_thinking("正在分析输入类型...")),
        ("render_dialogue", render_dialogue(
            index=0,
            character="小明",
            text="今天天气真好！",
            instruction="开朗愉快地",
            character_desc="活泼的年轻男性"
        )),
        ("render_voice_mapping", render_voice_mapping(
            character="小明",
            voice_id="zh_male_chunhou",
            voice_name="淳厚",
            reason="声音年轻有活力，适合活泼角色"
        )),
        ("render_audio", render_audio(
            index=0,
            path="/output/001.mp3",
            duration=2.5,
            character="小明",
            text="今天天气真好！"
        )),
        ("render_progress", render_progress(5, 10, "处理中...")),
        ("render_done", render_done({
            "dialogueCount": 5,
            "inputType": "dialogue"
        })),
    ]
    
    all_passed = True
    for name, output in test_cases:
        print(f"\n📝 {name}:")
        print(f"   输出: {output.strip()}")
        
        # 验证是合法 JSON
        try:
            parsed = json.loads(output.strip())
            print(f"   解析: ✅ 合法 JSON")
            
            # 验证辅助函数
            if name == "render_done":
                if is_done_event(parsed):
                    print(f"   验证: ✅ is_done_event 返回 True")
                else:
                    print(f"   验证: ❌ is_done_event 应返回 True")
                    all_passed = False
            else:
                if is_component_event(parsed):
                    print(f"   验证: ✅ is_component_event 返回 True")
                else:
                    print(f"   验证: ❌ is_component_event 应返回 True")
                    all_passed = False
                    
        except json.JSONDecodeError as e:
            print(f"   解析: ❌ JSON 解析失败: {e}")
            all_passed = False
    
    # 测试 parse_jsonl_line
    print("\n📝 测试 parse_jsonl_line:")
    test_line = '{"component": "StatusMessage", "props": {"type": "info", "message": "test"}}'
    parsed = parse_jsonl_line(test_line)
    if parsed and parsed.get("component") == "StatusMessage":
        print(f"   ✅ 解析成功: {parsed}")
    else:
        print(f"   ❌ 解析失败")
        all_passed = False
    
    print("\n" + "-" * 60)
    if all_passed:
        print("✅ JSONL 渲染器测试全部通过！")
    else:
        print("❌ 部分测试失败")
    
    return all_passed


async def test_agent_layer():
    """测试 Agent 层（直接调用 pipeline）"""
    print("\n" + "=" * 60)
    print("🤖 测试 Agent 层")
    print("=" * 60)
    
    try:
        from agents.tts_agent import create_tts_pipeline
    except ImportError as e:
        print(f"❌ 无法导入 tts_agent: {e}")
        print("   请确保 agents/tts_agent 模块存在")
        return False
    
    # 创建 pipeline（不持久化，用于测试）
    print("\n1️⃣ 创建 TTS Pipeline...")
    try:
        pipeline = create_tts_pipeline(persist=False)
        print(f"   ✅ Pipeline 创建成功: {pipeline.session_id}")
    except Exception as e:
        print(f"   ❌ Pipeline 创建失败: {e}")
        return False
    
    # 测试分析阶段
    print("\n2️⃣ 测试对话分析...")
    test_input = """
小明：今天天气真好啊！
小红：是呀，我们去公园走走吧。
小明：好主意！我带点水和零食。
小红：那我们走吧！
    """.strip()
    
    chunks_received = []
    
    def on_chunk(chunk: str):
        chunks_received.append(chunk)
        print(f"   📝 收到 chunk: {chunk[:50]}..." if len(chunk) > 50 else f"   📝 收到 chunk: {chunk}")
    
    try:
        result = await pipeline.stage1_analyze(test_input, on_chunk=on_chunk)
        
        if result.get("success"):
            dialogue_list = result.get("dialogue_list", [])
            print(f"   ✅ 分析成功！")
            print(f"   - 输入类型: {result.get('input_type')}")
            print(f"   - 对话数量: {len(dialogue_list)}")
            print(f"   - 流式 chunks: {len(chunks_received)}")
            
            # 打印对话列表
            print("\n   📋 对话列表:")
            for item in dialogue_list[:3]:  # 只显示前3条
                print(f"      [{item.get('index')}] {item.get('character')}: {item.get('text')[:30]}...")
        else:
            print(f"   ❌ 分析失败: {result.get('error')}")
            return False
            
    except Exception as e:
        print(f"   ❌ 分析异常: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # 测试音色匹配阶段
    print("\n3️⃣ 测试音色匹配...")
    try:
        result = await pipeline.stage2_match()
        
        if result.get("success"):
            voice_mapping = result.get("voice_mapping", [])
            print(f"   ✅ 匹配成功！")
            print(f"   - 角色数量: {len(voice_mapping)}")
            
            # 打印音色映射
            print("\n   🎤 音色映射:")
            for mapping in voice_mapping:
                print(f"      {mapping.get('character')}: {mapping.get('voice_name')} ({mapping.get('voice_id')})")
        else:
            print(f"   ❌ 匹配失败: {result.get('error')}")
            # 匹配失败不算致命错误，继续测试
            
    except Exception as e:
        print(f"   ❌ 匹配异常: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "-" * 60)
    print("✅ Agent 层测试完成！")
    return True


async def test_api_layer():
    """测试 API 层（通过 HTTP 请求）"""
    print("\n" + "=" * 60)
    print("🌐 测试 API 层")
    print("=" * 60)
    
    try:
        import httpx
    except ImportError:
        print("❌ 需要安装 httpx: pip install httpx")
        return False
    
    base_url = "http://localhost:8000/api/tts"
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        # 1. 创建会话
        print("\n1️⃣ 创建 TTS 会话...")
        try:
            response = await client.post(f"{base_url}/sessions")
            if response.status_code == 200:
                data = response.json()
                session_id = data.get("session_id")
                print(f"   ✅ 会话创建成功: {session_id}")
            else:
                print(f"   ❌ 会话创建失败: {response.status_code} {response.text}")
                return False
        except httpx.ConnectError:
            print("   ❌ 无法连接到服务器，请先启动后端: python -m backend.main")
            return False
        
        # 2. 测试分析接口（JSONL 流）
        print("\n2️⃣ 测试分析接口（JSONL 流）...")
        test_input = "小明：你好！\n小红：你好呀！"
        
        try:
            async with client.stream(
                "POST",
                f"{base_url}/sessions/{session_id}/analyze",
                json={"user_input": test_input},
            ) as response:
                if response.status_code != 200:
                    print(f"   ❌ 请求失败: {response.status_code}")
                    return False
                
                print(f"   📡 接收 JSONL 流...")
                line_count = 0
                components = []
                done_event = None
                
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    
                    line_count += 1
                    try:
                        data = json.loads(line)
                        
                        if data.get("done"):
                            done_event = data
                            print(f"   ✅ 收到完成事件: {data.get('summary')}")
                        elif data.get("component"):
                            components.append(data)
                            comp_type = data.get("component")
                            if comp_type == "DialogueItem":
                                props = data.get("props", {})
                                print(f"   📝 {comp_type}: {props.get('character')}: {props.get('text', '')[:30]}...")
                            else:
                                print(f"   📦 {comp_type}")
                    except json.JSONDecodeError:
                        print(f"   ⚠️ 无法解析: {line[:50]}...")
                
                print(f"\n   📊 统计:")
                print(f"      - 总行数: {line_count}")
                print(f"      - 组件数: {len(components)}")
                print(f"      - 完成事件: {'有' if done_event else '无'}")
                
                if done_event:
                    print("   ✅ 分析接口测试通过！")
                else:
                    print("   ⚠️ 未收到完成事件")
                    
        except Exception as e:
            print(f"   ❌ 分析接口异常: {e}")
            import traceback
            traceback.print_exc()
            return False
        
        # 3. 测试音色匹配接口
        print("\n3️⃣ 测试音色匹配接口（JSONL 流）...")
        
        # 先确认对话列表
        await client.post(f"{base_url}/sessions/{session_id}/dialogue/confirm")
        
        try:
            async with client.stream(
                "POST",
                f"{base_url}/sessions/{session_id}/match",
            ) as response:
                if response.status_code != 200:
                    print(f"   ❌ 请求失败: {response.status_code}")
                    return False
                
                print(f"   📡 接收 JSONL 流...")
                line_count = 0
                
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    
                    line_count += 1
                    try:
                        data = json.loads(line)
                        
                        if data.get("done"):
                            print(f"   ✅ 收到完成事件")
                        elif data.get("component"):
                            comp_type = data.get("component")
                            if comp_type == "VoiceMapping":
                                props = data.get("props", {})
                                print(f"   🎤 {props.get('character')}: {props.get('voiceName')}")
                            else:
                                print(f"   📦 {comp_type}")
                    except json.JSONDecodeError:
                        pass
                
                print(f"   📊 总行数: {line_count}")
                print("   ✅ 音色匹配接口测试通过！")
                    
        except Exception as e:
            print(f"   ❌ 音色匹配接口异常: {e}")
        
        # 4. 清理：删除会话
        print("\n4️⃣ 清理测试会话...")
        try:
            await client.delete(f"{base_url}/sessions/{session_id}")
            print("   ✅ 会话已删除")
        except:
            pass
    
    print("\n" + "-" * 60)
    print("✅ API 层测试完成！")
    return True


def main():
    """主函数"""
    print("\n" + "=" * 60)
    print("🧪 TTS JSONL 流式 API 测试")
    print("=" * 60)
    
    if len(sys.argv) < 2:
        print("\n用法:")
        print("  python scripts/test_tts_jsonl.py renderer  # 测试渲染器")
        print("  python scripts/test_tts_jsonl.py agent     # 测试 Agent 层")
        print("  python scripts/test_tts_jsonl.py api       # 测试 API 层")
        print("  python scripts/test_tts_jsonl.py all       # 测试全部")
        return
    
    mode = sys.argv[1].lower()
    
    if mode == "renderer":
        test_jsonl_renderer()
    elif mode == "agent":
        asyncio.run(test_agent_layer())
    elif mode == "api":
        asyncio.run(test_api_layer())
    elif mode == "all":
        test_jsonl_renderer()
        asyncio.run(test_agent_layer())
        asyncio.run(test_api_layer())
    else:
        print(f"未知模式: {mode}")


if __name__ == "__main__":
    main()
