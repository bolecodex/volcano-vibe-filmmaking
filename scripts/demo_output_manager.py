#!/usr/bin/env python3
"""
OutputManager 使用示例

演示如何使用统一输出管理器管理 Agent 产出物
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from schemas import (
    OutputManager,
    OutputPhase,
    ArtifactType,
    ReviewStatus,
)


def demo_basic_usage():
    """基础用法演示"""
    print("=" * 60)
    print("📚 OutputManager 基础用法演示")
    print("=" * 60)
    
    # 1. 创建输出管理器
    output_mgr = OutputManager("./output")
    
    # 2. 创建新项目
    project_id = output_mgr.create_project(
        project_name="示例小说改编",
        source_novel="example_novel.txt",
        settings={"style": "anime", "target_episodes": 12}
    )
    print(f"\n项目ID: {project_id}")
    
    # 3. 保存章节分析结果
    chapters_data = {
        "total_chapters": 10,
        "chapters": [
            {"index": 1, "title": "第一章 起始", "char_count": 5000},
            {"index": 2, "title": "第二章 冒险", "char_count": 4500},
            {"index": 3, "title": "第三章 挑战", "char_count": 5200},
        ]
    }
    
    artifact = output_mgr.save_artifact(
        artifact_type=ArtifactType.CHAPTERS_METADATA,
        data=chapters_data,
        agent_name="chapter_agent",
        metadata={"pattern": "第X章"}
    )
    print(f"\n保存的章节元数据 ID: {artifact.id}, 版本: {artifact.version}")
    
    # 4. 保存角色分析结果
    characters_data = {
        "characters": [
            {
                "id": "char_001",
                "name": "张小明",
                "aliases": ["小明", "明哥"],
                "description": "一个勇敢的年轻人",
                "importance": "main"
            },
            {
                "id": "char_002", 
                "name": "李小红",
                "aliases": ["小红"],
                "description": "聪明的女孩",
                "importance": "main"
            }
        ],
        "relationships": [
            {"from": "char_001", "to": "char_002", "type": "friend"}
        ]
    }
    
    output_mgr.save_artifact(
        artifact_type=ArtifactType.CHARACTERS,
        data=characters_data,
        agent_name="character_agent"
    )
    
    # 5. 读取产出物
    print("\n--- 读取保存的产出物 ---")
    result = output_mgr.load_artifact(ArtifactType.CHARACTERS)
    if result:
        print(f"角色数据版本: {result['artifact']['version']}")
        print(f"角色数量: {len(result['data']['characters'])}")
    
    # 6. 查看项目摘要
    print("\n--- 项目摘要 ---")
    summary = output_mgr.get_project_summary()
    print(f"项目名称: {summary['project_name']}")
    print(f"产出物总数: {summary['total_artifacts']}")
    print(f"当前阶段: {summary['current_phase']}")
    
    return project_id


def demo_review_workflow(project_id: str):
    """审核流程演示"""
    print("\n" + "=" * 60)
    print("📋 审核流程演示")
    print("=" * 60)
    
    output_mgr = OutputManager("./output")
    output_mgr.load_project(project_id)
    
    # 1. 保存审核（通过）
    review = output_mgr.save_review(
        phase=OutputPhase.ANALYSIS,
        status=ReviewStatus.APPROVED,
        feedback="分析结果很好，可以进入下一阶段",
        reviewer="human_reviewer"
    )
    print(f"\n审核记录 ID: {review['id']}")
    
    # 2. 查看审核历史
    history = output_mgr.get_review_history()
    print(f"审核历史数量: {len(history)}")
    
    # 3. 查看当前阶段（应该已经推进）
    summary = output_mgr.get_project_summary()
    print(f"当前阶段: {summary['current_phase']}")


def demo_checkpoint(project_id: str):
    """检查点演示"""
    print("\n" + "=" * 60)
    print("💾 检查点演示")
    print("=" * 60)
    
    output_mgr = OutputManager("./output")
    output_mgr.load_project(project_id)
    
    # 1. 保存检查点
    state = {
        "current_phase": "analysis",
        "processed_chapters": 5,
        "total_chapters": 10,
        "characters_found": 15
    }
    
    checkpoint_path = output_mgr.save_checkpoint(state, name="after_chapter_5")
    print(f"检查点路径: {checkpoint_path}")
    
    # 2. 列出所有检查点
    checkpoints = output_mgr.list_checkpoints()
    print(f"\n检查点列表:")
    for cp in checkpoints:
        print(f"  - {cp['filename']}: {cp.get('name', 'unnamed')}")
    
    # 3. 加载检查点
    loaded = output_mgr.load_checkpoint(name="after_chapter_5")
    if loaded:
        print(f"\n加载的检查点状态:")
        print(f"  已处理章节: {loaded['state']['processed_chapters']}")


def demo_file_operations(project_id: str):
    """文件操作演示"""
    print("\n" + "=" * 60)
    print("📁 文件操作演示")
    print("=" * 60)
    
    output_mgr = OutputManager("./output")
    output_mgr.load_project(project_id)
    
    # 1. 保存章节文件到 chapters 目录
    chapter_content = """第一章 起始

在一个阳光明媚的早晨，张小明踏上了他的冒险之旅...
"""
    
    filepath = output_mgr.save_file(
        artifact_type=ArtifactType.CHAPTERS,
        filename="chapter_001.txt",
        content=chapter_content,
        agent_name="chapter_agent"
    )
    print(f"章节文件路径: {filepath}")
    
    # 2. 读取文件
    content = output_mgr.load_file(ArtifactType.CHAPTERS, "chapter_001.txt")
    if content:
        print(f"文件内容预览: {content[:50]}...")


def demo_list_projects():
    """列出所有项目"""
    print("\n" + "=" * 60)
    print("📚 所有项目列表")
    print("=" * 60)
    
    output_mgr = OutputManager("./output")
    projects = output_mgr.list_projects()
    
    if not projects:
        print("暂无项目")
        return
    
    for p in projects:
        print(f"\n项目: {p['project_name']}")
        print(f"  ID: {p['project_id']}")
        print(f"  创建时间: {p['created_at']}")
        print(f"  当前阶段: {p['current_phase']}")
        print(f"  产出物数量: {p['artifact_count']}")


def main():
    """主函数"""
    print("\n" + "🎬" * 30)
    print("   OutputManager 功能演示")
    print("🎬" * 30 + "\n")
    
    # 运行演示
    project_id = demo_basic_usage()
    demo_review_workflow(project_id)
    demo_checkpoint(project_id)
    demo_file_operations(project_id)
    demo_list_projects()
    
    print("\n" + "=" * 60)
    print("✅ 演示完成！")
    print("=" * 60)
    print(f"\n输出目录: ./output/{project_id}/")
    print("你可以查看该目录下的文件结构")


if __name__ == "__main__":
    main()

