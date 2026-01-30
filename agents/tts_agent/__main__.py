# -*- coding: utf-8 -*-
"""
🎤 TTS Agent 命令行入口

使用方法:
    python -m agents.tts_agent                           # 显示帮助
    python -m agents.tts_agent --test                    # 运行测试
    python -m agents.tts_agent -i                        # 交互模式
    python -m agents.tts_agent -q "职场面试"              # 单次分析
    python -m agents.tts_agent --voices                  # 查看音色列表
    python -m agents.tts_agent --voices --gender female  # 查看女声列表
"""

import argparse
import asyncio
import uuid

from .dialogue_analyzer import DialogueAnalyzerAgent, create_dialogue_analyzer
from .voice_matcher import VoiceMatcherAgent, create_voice_matcher
from .controller import TTSPipelineController, create_tts_pipeline
from .templates import (
    format_category_voices,
    format_all_voices_brief,
    get_voices_by_gender,
    format_voice_list,
)


def interactive_mode(stream: bool = True):
    """
    交互模式
    
    Args:
        stream: 是否使用流式输出
    """
    print("\n" + "=" * 60)
    print("🎤 TTS Agent 交互模式")
    if stream:
        print("🌊 流式输出已启用")
    print("🧠 对话记忆已启用")
    print("=" * 60)
    print("\n可用命令:")
    print("  'exit' 或 'quit' - 退出")
    print("  'clear' 或 '清空' - 开启新对话")
    print("  'voices' 或 '音色' - 查看可用音色")
    print("  'pipeline' 或 '流水线' - 启动完整合成流水线")
    print("=" * 60 + "\n")
    
    # 创建对话分析 Agent（默认模式）
    agent = create_dialogue_analyzer()
    
    try:
        from agents.llm_config import get_current_model
        model_name = get_current_model()
        print(f"🤖 当前模型: {model_name}")
    except ImportError:
        pass
    
    thread_id = f"tts_session_{uuid.uuid4().hex[:8]}"
    print(f"[LOG] 对话 ID: {thread_id}")
    
    while True:
        try:
            query = input("\n🧑 你: ").strip()
            
            if query.lower() in ['exit', 'quit', '退出']:
                print("[BYE] 再见!")
                break
            
            if query.lower() in ['clear', '清空']:
                thread_id = agent.new_session()
                print(f"🗑️ 已开启新对话! 新对话 ID: {thread_id}")
                continue
            
            if query.lower() in ['voices', '音色']:
                print("\n" + format_all_voices_brief())
                continue
            
            if query.lower() in ['pipeline', '流水线']:
                print("\n[POLL] 启动完整合成流水线...")
                print("请输入要合成的内容（主题/对话/长文）：")
                content = input("[LOG] 内容: ").strip()
                if content:
                    asyncio.run(run_pipeline(content))
                continue
            
            if not query:
                continue
            
            print("\n🤖 助手: ", end="", flush=True)
            
            if stream:
                for content in agent.chat_stream(query, thread_id=thread_id):
                    print(content, end="", flush=True)
                print()
            else:
                response = agent.chat(query, thread_id=thread_id)
                print(response)
            
        except KeyboardInterrupt:
            print("\n[BYE] 再见!")
            break
        except Exception as e:
            import traceback
            print(f"\n❌ 错误: {str(e)}")
            traceback.print_exc()


async def run_pipeline(user_input: str):
    """
    运行完整的 TTS 合成流水线
    
    Args:
        user_input: 用户输入
    """
    pipeline = create_tts_pipeline()
    
    print("\n" + "=" * 50)
    print("[QUEUE] 阶段一：对话分析")
    print("=" * 50)
    
    result = await pipeline.stage1_analyze(user_input)
    
    if not result.get("success"):
        print(f"❌ 分析失败: {result.get('error')}")
        return
    
    print(f"[OK] 识别输入类型: {result.get('input_type')}")
    print(f"[LOG] 生成 {len(result.get('dialogue_list', []))} 条对话")
    
    # 显示对话列表
    for item in result.get("dialogue_list", []):
        print(f"\n  #{item.get('index', '?')} [{item.get('character', '?')}]")
        print(f"     指令: {item.get('instruction', '-')}")
        print(f"     台词: {item.get('text', '-')[:50]}...")
    
    # 确认
    confirm = input("\n是否继续匹配音色？(y/n): ").strip().lower()
    if confirm != 'y':
        print("已取消")
        return
    
    print("\n" + "=" * 50)
    print("🎧 阶段二：音色匹配")
    print("=" * 50)
    
    result = await pipeline.stage2_match()
    
    if not result.get("success"):
        print(f"❌ 匹配失败: {result.get('error')}")
        return
    
    print(f"[OK] 已为 {len(result.get('voice_mapping', []))} 个角色匹配音色")
    
    for mapping in result.get("voice_mapping", []):
        print(f"\n  [{mapping.get('character', '?')}]")
        print(f"     音色: {mapping.get('voice_name', '?')} ({mapping.get('voice_id', '?')})")
        print(f"     理由: {mapping.get('reason', '-')}")
    
    # 确认
    confirm = input("\n是否继续合成音频？(y/n): ").strip().lower()
    if confirm != 'y':
        print("已取消")
        return
    
    print("\n" + "=" * 50)
    print("🔊 阶段三：批量合成")
    print("=" * 50)
    
    result = await pipeline.stage3_synthesize()
    
    if not result.get("success"):
        print(f"❌ 合成失败: {result.get('error')}")
        return
    
    print(f"[OK] 合成完成!")
    print(f"   成功: {result.get('succeeded', 0)}")
    print(f"   失败: {result.get('failed', 0)}")
    print(f"   输出目录: {result.get('output_dir')}")
    
    if result.get("merged_audio"):
        print(f"   合并音频: {result.get('merged_audio')}")


def test_tools():
    """测试工具函数"""
    print("🧪 测试 TTS Agent 工具...\n")
    
    print("1. 查看音色列表摘要:")
    print(format_all_voices_brief())
    print()
    
    print("2. 查看女声列表:")
    voices = get_voices_by_gender("female")
    print(format_voice_list(voices[:5], show_details=False))
    print()
    
    print("3. 查看男声列表:")
    voices = get_voices_by_gender("male")
    print(format_voice_list(voices[:5], show_details=False))


async def test_analyze(query: str):
    """测试对话分析"""
    print(f"🧪 测试对话分析: {query}\n")
    
    agent = create_dialogue_analyzer()
    result = await agent.analyze(query)
    
    if result.get("success"):
        print(f"[OK] 分析成功!")
        print(f"   输入类型: {result.get('input_type')}")
        print(f"   对话数量: {len(result.get('dialogue_list', []))}")
        
        for item in result.get("dialogue_list", [])[:3]:
            print(f"\n   #{item.get('index', '?')} [{item.get('character', '?')}]")
            print(f"      {item.get('text', '-')[:50]}...")
    else:
        print(f"❌ 分析失败: {result.get('error')}")


def main():
    parser = argparse.ArgumentParser(
        description="🎤 TTS Agent - 智能语音合成助手"
    )
    parser.add_argument(
        "--query", "-q",
        type=str,
        help="执行单次对话分析"
    )
    parser.add_argument(
        "--interactive", "-i",
        action="store_true",
        help="交互模式"
    )
    parser.add_argument(
        "--no-stream",
        action="store_true",
        help="禁用流式输出"
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="运行测试"
    )
    parser.add_argument(
        "--voices",
        action="store_true",
        help="查看可用音色列表"
    )
    parser.add_argument(
        "--gender",
        type=str,
        choices=["male", "female"],
        help="按性别筛选音色"
    )
    parser.add_argument(
        "--pipeline",
        type=str,
        help="运行完整合成流水线"
    )
    parser.add_argument(
        "--model", "-m",
        type=str,
        default=None,
        help="使用的模型名称"
    )
    
    args = parser.parse_args()
    
    if args.test:
        test_tools()
        
    elif args.voices:
        if args.gender:
            print(f"\n🎤 {args.gender} 音色列表:\n")
            voices = get_voices_by_gender(args.gender)
            print(format_voice_list(voices))
        else:
            print(format_category_voices())
        
    elif args.query:
        asyncio.run(test_analyze(args.query))
        
    elif args.pipeline:
        asyncio.run(run_pipeline(args.pipeline))
        
    elif args.interactive:
        interactive_mode(stream=not args.no_stream)
        
    else:
        parser.print_help()
        print("\n示例:")
        print("  python -m agents.tts_agent --test")
        print("  python -m agents.tts_agent --voices")
        print("  python -m agents.tts_agent --voices --gender female")
        print("  python -m agents.tts_agent -q '职场面试'")
        print("  python -m agents.tts_agent --pipeline '职场面试'")
        print("  python -m agents.tts_agent -i  # 交互模式")


if __name__ == "__main__":
    main()
