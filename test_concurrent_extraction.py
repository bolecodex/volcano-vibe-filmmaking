#!/usr/bin/env python3
"""
🚀 测试 LangGraph 并发章节提取功能

测试 DeepAgent + LangGraph 并发提取工具
"""

import sys
import time
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from agents.character_agent import CharacterAgent


def test_concurrent_extraction():
    """测试并发提取"""
    print("=" * 70)
    print("🚀 测试 LangGraph 并发章节提取")
    print("=" * 70)
    
    # 项目目录
    project_dir = project_root / "my_novel_project"
    
    if not project_dir.exists():
        print(f"❌ 项目目录不存在: {project_dir}")
        return 1
    
    print(f"\n📂 项目目录: {project_dir}")
    
    try:
        # 创建 Agent
        print("\n🤖 初始化 CharacterAgent...")
        agent = CharacterAgent(
            work_dir=str(project_dir),
            verbose=True
        )
        
        # 加载章节
        print("\n📂 加载章节...")
        load_result = agent.extractor.load_chapters_from_project()
        print(f"   ✅ 已加载 {load_result['chapter_count']} 个章节")
        
        # 测试并发提取
        print("\n" + "=" * 70)
        print("🚀 测试并发提取 (50 并发)")
        print("=" * 70)
        
        start_time = time.time()
        
        # 使用并发提取工具
        from agents.character_agent.concurrent_extractor import LangGraphConcurrentExtractor
        
        concurrent_extractor = LangGraphConcurrentExtractor(
            llm=agent.llm,
            max_concurrency=50,
            verbose=True
        )
        
        chapters = agent.extractor.read_all_chapters()
        print(f"\n📖 待处理章节: {len(chapters)} 个")
        
        # 执行并发提取
        result = concurrent_extractor.extract_all_concurrent_threadpool(chapters)
        
        elapsed = time.time() - start_time
        
        # 输出结果
        print("\n" + "=" * 70)
        print("📊 提取结果")
        print("=" * 70)
        
        if result["success"]:
            print(f"✅ 提取成功!")
            print(f"   • 总章节: {result['total_chapters']}")
            print(f"   • 成功: {result['success_count']}")
            print(f"   • 失败: {result['failed_count']}")
            print(f"   • 提取角色: {result['total_characters']}")
            print(f"   • 耗时: {elapsed:.2f} 秒")
            print(f"   • 平均每章: {elapsed/len(chapters):.2f} 秒")
            
            # 显示部分角色
            if result["all_characters"]:
                print(f"\n👥 部分提取的角色 (前10个):")
                for i, char in enumerate(result["all_characters"][:10], 1):
                    print(f"   {i}. {char.name} - {char.gender or '未知'}")
            
            return 0
        else:
            print(f"❌ 提取失败: {result.get('error', '未知错误')}")
            return 1
            
    except Exception as e:
        print(f"\n❌ 发生错误: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1


def test_agent_with_concurrent_tool():
    """测试 DeepAgent 使用并发工具"""
    print("\n" + "=" * 70)
    print("🤖 测试 DeepAgent 调用并发提取工具")
    print("=" * 70)
    
    project_dir = project_root / "my_novel_project"
    
    try:
        agent = CharacterAgent(
            work_dir=str(project_dir),
            verbose=True
        )
        
        # 使用 DeepAgent 模式处理
        # 由于系统提示词已更新，Agent 应该会优先选择 extract_chapters_concurrent
        print("\n🚀 启动 DeepAgent 处理...")
        print("   (Agent 应该会自动选择并发提取工具)")
        
        result = agent.process()
        
        if result.get("success"):
            print("\n✅ DeepAgent 处理完成!")
            return 0
        else:
            print(f"\n❌ 处理失败: {result.get('error')}")
            return 1
            
    except Exception as e:
        print(f"\n❌ 发生错误: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="测试并发章节提取")
    parser.add_argument(
        "--mode",
        choices=["concurrent", "agent", "both"],
        default="concurrent",
        help="测试模式: concurrent=直接并发, agent=DeepAgent调用, both=两者都测试"
    )
    
    args = parser.parse_args()
    
    if args.mode == "concurrent":
        return test_concurrent_extraction()
    elif args.mode == "agent":
        return test_agent_with_concurrent_tool()
    else:
        ret1 = test_concurrent_extraction()
        ret2 = test_agent_with_concurrent_tool()
        return ret1 or ret2


if __name__ == "__main__":
    sys.exit(main())

