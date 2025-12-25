#!/usr/bin/env python3
"""
测试 CharacterAgent 角色提取功能
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from agents.character_agent import CharacterAgent


def main():
    """执行角色提取测试"""
    print("=" * 60)
    print("🧪 CharacterAgent 角色提取测试")
    print("=" * 60)
    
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
        
        # 执行快速模式提取
        print("\n🚀 开始执行角色提取 (快速模式)...")
        print("-" * 60)
        
        result = agent.process_quick()
        
        # 输出结果
        print("\n" + "=" * 60)
        print("📊 提取结果")
        print("=" * 60)
        
        if result.get("success"):
            print("✅ 提取成功!")
            
            summary = result.get("summary", {})
            print(f"\n📈 统计信息:")
            print(f"   • 总角色数: {summary.get('total_characters', 0)}")
            print(f"   • 总关系数: {summary.get('total_relationships', 0)}")
            print(f"   • 处理章节: {summary.get('processed_chapters', 0)}")
            print(f"   • 过滤角色: {summary.get('filtered_one_time', 0)}")
            print(f"   • 合并次数: {summary.get('merge_count', 0)}")
            
            if summary.get('top_characters'):
                print(f"\n👥 主要角色 (前10):")
                for i, char in enumerate(summary['top_characters'][:10], 1):
                    refined = "✓" if char.get('is_refined') else "○"
                    print(f"   {i:2d}. {refined} {char['name']:8s} ({char['type']:12s}) "
                          f"出场{char['appearances']:2d}章, 对白{char['dialogues']:3d}条")
            
            if result.get("output_file"):
                print(f"\n💾 输出文件: {result['output_file']}")
            
            return 0
        else:
            print(f"❌ 提取失败: {result.get('error', '未知错误')}")
            return 1
            
    except Exception as e:
        print(f"\n❌ 发生错误: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())

