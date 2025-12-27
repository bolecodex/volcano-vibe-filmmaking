#!/usr/bin/env python3
"""
演示 Agent 与 OutputManager 集成使用

展示如何使用统一输出管理器管理 ChapterSplitterAgent 和 CharacterAgent 的输出
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from schemas import OutputManager, OutputPhase, ArtifactType


def demo_splitter_agent_with_output_manager():
    """演示 ChapterSplitterAgent 使用 OutputManager"""
    print("=" * 60)
    print("📖 ChapterSplitterAgent + OutputManager 演示")
    print("=" * 60)
    
    from agents.splitter_agent import ChapterSplitterAgent
    
    # 1. 创建 OutputManager 并初始化项目
    output_mgr = OutputManager("./output")
    project_id = output_mgr.create_project(
        project_name="dog_novel",
        source_novel="dog.md"
    )
    
    # 2. 创建 Agent（必须传入 OutputManager）
    agent = ChapterSplitterAgent(output_manager=output_mgr, verbose=True)
    
    # 3. 处理小说（使用快速模式）
    novel_path = "./dog.md"
    if os.path.exists(novel_path):
        result = agent.process_quick(novel_path)
        
        if result["success"]:
            print("\n✅ 章节切割完成!")
            print(f"   输出目录: {result['output'].get('output_dir')}")
            print(f"   项目ID: {result['output'].get('project_id')}")
        else:
            print(f"\n❌ 处理失败: {result.get('error')}")
    else:
        print(f"⚠️ 示例文件 {novel_path} 不存在，跳过演示")
    
    return output_mgr, project_id


def demo_character_agent_with_output_manager(output_mgr: OutputManager):
    """演示 CharacterAgent 使用 OutputManager"""
    print("\n" + "=" * 60)
    print("👤 CharacterAgent + OutputManager 演示")
    print("=" * 60)
    
    from agents.character_agent import CharacterAgent
    
    # 创建 Agent（必须传入同一个 OutputManager）
    agent = CharacterAgent(output_manager=output_mgr, verbose=True)
    
    # 处理章节目录
    chapters_dir = "./data/chapters/dog"
    if os.path.exists(chapters_dir):
        result = agent.process_quick(chapters_dir)
        
        if result["success"]:
            print("\n✅ 角色提取完成!")
            print(f"   输出文件: {result.get('output_file')}")
            print(f"   角色数量: {result['summary']['total_characters']}")
        else:
            print(f"\n❌ 处理失败: {result.get('error')}")
    else:
        print(f"⚠️ 章节目录 {chapters_dir} 不存在，跳过演示")


def demo_review_and_checkpoint(output_mgr: OutputManager):
    """演示审核和检查点"""
    print("\n" + "=" * 60)
    print("📋 审核和检查点演示")
    print("=" * 60)
    
    # 审核分析阶段
    output_mgr.save_review(
        phase=OutputPhase.ANALYSIS,
        status="approved",
        feedback="章节切割和角色提取均已完成，质量良好"
    )
    
    # 保存检查点
    state = {
        "phase": "analysis_complete",
        "chapters_processed": True,
        "characters_extracted": True
    }
    output_mgr.save_checkpoint(state, name="analysis_complete")
    
    print("✅ 审核记录和检查点已保存")


def show_project_summary(output_mgr: OutputManager):
    """显示项目摘要"""
    print("\n" + "=" * 60)
    print("📊 项目摘要")
    print("=" * 60)
    
    summary = output_mgr.get_project_summary()
    
    print(f"\n项目: {summary['project_name']}")
    print(f"项目ID: {summary['project_id']}")
    print(f"创建时间: {summary['created_at']}")
    print(f"当前阶段: {summary['current_phase']}")
    print(f"产出物总数: {summary['total_artifacts']}")
    print(f"审核记录: {summary['total_reviews']}")
    
    print("\n各阶段产出物:")
    for phase, stats in summary.get('phase_stats', {}).items():
        if stats['count'] > 0:
            print(f"  {phase}: {stats['count']} 个 ({', '.join(stats['types'])})")


def main():
    """主函数"""
    print("\n" + "🎬" * 30)
    print("   Agent + OutputManager 集成演示")
    print("🎬" * 30 + "\n")
    
    # 检查必要文件是否存在
    if not os.path.exists("./dog.md") and not os.path.exists("./data/chapters/dog"):
        print("⚠️ 示例文件不存在，仅展示代码结构")
        print("\n使用方法:")
        print("""
from schemas import OutputManager, OutputPhase
from agents.splitter_agent import ChapterSplitterAgent
from agents.character_agent import CharacterAgent

# 1. 创建 OutputManager 并初始化项目（必需）
output_mgr = OutputManager("./output")
project_id = output_mgr.create_project("my_novel", source_novel="novel.txt")

# 2. 创建 Agent（必须传入 output_manager）
splitter_agent = ChapterSplitterAgent(output_manager=output_mgr)
result = splitter_agent.process_quick("./novel.txt")

# 3. 继续使用同一个 OutputManager
character_agent = CharacterAgent(output_manager=output_mgr)
result = character_agent.process_quick("./data/chapters/my_novel")

# 4. 查看项目摘要
summary = output_mgr.get_project_summary()
print(f"产出物: {summary['total_artifacts']}")

# 5. 保存审核记录
output_mgr.save_review(OutputPhase.ANALYSIS, "approved", "分析完成")
""")
        return
    
    # 运行演示
    output_mgr, project_id = demo_splitter_agent_with_output_manager()
    demo_character_agent_with_output_manager(output_mgr)
    demo_review_and_checkpoint(output_mgr)
    show_project_summary(output_mgr)
    
    print("\n" + "=" * 60)
    print("✅ 演示完成!")
    print("=" * 60)
    print(f"\n输出目录: ./output/{project_id}/")


if __name__ == "__main__":
    main()

