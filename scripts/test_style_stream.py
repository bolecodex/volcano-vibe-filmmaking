#!/usr/bin/env python
"""
测试 StylePromptAgent 流式输出功能
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 直接导入 style_prompt_agent 模块
from agents.style_prompt_agent.agent import (
    create_style_prompt_agent,
    run_agent_stream,
    run_agent,
)


def test_streaming():
    """测试流式输出"""
    print("=" * 60)
    print("🎨 测试 StylePromptAgent 流式输出")
    print("=" * 60)
    
    # 读取测试文件
    test_file = project_root / "test_novels" / "no1.md"
    if not test_file.exists():
        print(f"❌ 测试文件不存在: {test_file}")
        return
    
    content = test_file.read_text(encoding="utf-8")
    print(f"\n📄 测试文件: {test_file}")
    print(f"   内容长度: {len(content)} 字符")
    
    # 截取前 2000 字符
    if len(content) > 2000:
        content = content[:2000] + "..."
    
    # 创建 Agent
    print("\n⚙️  创建 StylePromptAgent...")
    agent = create_style_prompt_agent(verbose=True, streaming=True)
    
    # 构建任务消息
    task_message = f"""请分析以下小说内容的风格，并从风格库中匹配最佳风格:

{content[:1000]}...

请执行以下步骤:
1. 先加载这段小说内容
2. 执行完整的风格匹配 (run_style_matching)
3. 返回匹配结果"""

    # 测试流式输出
    print("\n" + "=" * 60)
    print("📋 流式输出测试:")
    print("=" * 60)
    
    response_chunks = []
    chunk_count = 0
    
    for chunk in run_agent_stream(task_message, agent=agent):
        print(chunk, end="", flush=True)
        response_chunks.append(chunk)
        chunk_count += 1
    
    response = "".join(response_chunks)
    
    print("\n" + "=" * 60)
    print(f"✅ 流式输出完成!")
    print(f"   收到 {chunk_count} 个 chunk")
    print(f"   总响应长度: {len(response)} 字符")
    print("=" * 60)
    
    return response


def test_non_streaming():
    """测试非流式输出"""
    print("=" * 60)
    print("🎨 测试 StylePromptAgent 非流式输出")
    print("=" * 60)
    
    # 读取测试文件
    test_file = project_root / "test_novels" / "no1.md"
    if not test_file.exists():
        print(f"❌ 测试文件不存在: {test_file}")
        return
    
    content = test_file.read_text(encoding="utf-8")
    if len(content) > 2000:
        content = content[:2000] + "..."
    
    # 创建 Agent
    print("\n⚙️  创建 StylePromptAgent...")
    agent = create_style_prompt_agent(verbose=True)
    
    # 构建任务消息
    task_message = f"""请分析以下小说内容的风格，并从风格库中匹配最佳风格:

{content[:1000]}...

请执行以下步骤:
1. 先加载这段小说内容
2. 执行完整的风格匹配 (run_style_matching)
3. 返回匹配结果"""

    # 测试非流式输出
    print("\n" + "=" * 60)
    print("📋 非流式输出测试:")
    print("=" * 60)
    
    response = run_agent(task_message, agent=agent)
    print(response)
    
    print("\n" + "=" * 60)
    print(f"✅ 非流式输出完成!")
    print(f"   响应长度: {len(response)} 字符")
    print("=" * 60)
    
    return response


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="测试 StylePromptAgent 流式输出")
    parser.add_argument(
        "--no-stream",
        action="store_true",
        help="测试非流式输出",
    )
    args = parser.parse_args()
    
    if args.no_stream:
        test_non_streaming()
    else:
        test_streaming()

