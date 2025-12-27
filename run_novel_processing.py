#!/usr/bin/env python
"""
小说处理脚本
1. 分割小说章节
2. 提取人物信息
"""

import os
from schemas import OutputManager
from agents.splitter_agent import ChapterSplitterAgent
from agents.character_agent import CharacterAgent
from agents.llm_config import LLMConfig

# 配置 LLM（使用 OpenRouter 作为 OpenAI 兼容接口）
llm_config = LLMConfig(
    provider="custom",
    model=os.getenv("OPENROUTER_MODEL", "deepseek/deepseek-v3.2-exp"),
    base_url=os.getenv("LLM_API_URL", "https://openrouter.ai/api/v1"),
    api_key=os.getenv("LLM_API_KEY"),
    temperature=0.7
)

print("=" * 60)
print("📖 开始处理小说")
print("=" * 60)
print(f"🤖 使用模型: {llm_config.model}")
print(f"🔗 API地址: {llm_config.base_url}")

# 1. 在工作目录中初始化项目并分割章节
print("\n🔹 Step 1: 初始化项目并分割章节")
agent1 = ChapterSplitterAgent(work_dir="./my_novel_project", llm_config=llm_config)
result1 = agent1.process_quick(novel_file="./novel.txt", project_name="我的小说")

if result1["success"]:
    print("\n✅ 章节分割完成!")
    print(f"   输出目录: {result1.get('output', {}).get('output_dir', 'N/A')}")
else:
    print(f"\n❌ 章节分割失败: {result1.get('error', '未知错误')}")
    exit(1)

print("\n" + "=" * 60)

# 2. 在同一目录中提取角色（自动找到章节）
print("\n🔹 Step 2: 提取角色信息")
agent2 = CharacterAgent(work_dir="./my_novel_project", llm_config=llm_config)
result2 = agent2.process_quick()  # 不需要传入章节目录

if result2["success"]:
    print("\n✅ 角色提取完成!")
    summary = result2.get("summary", {})
    print(f"   总角色数: {summary.get('total_characters', 0)}")
    print(f"   总关系数: {summary.get('total_relationships', 0)}")
    print(f"   输出文件: {result2.get('output_file', 'N/A')}")
else:
    print(f"\n❌ 角色提取失败: {result2.get('error', '未知错误')}")
    exit(1)

print("\n" + "=" * 60)
print("🎉 处理完成!")
print("=" * 60)

