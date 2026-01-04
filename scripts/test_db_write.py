#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试 NovelAnalyzer 数据库直接写入功能

测试内容:
1. 测试 AnalysisDBWriter 单独使用
2. 测试 NovelAnalyzerOrchestrator 集成数据库写入
3. 验证数据库中的数据是否正确

使用方式:
    python scripts/test_db_write.py
    python scripts/test_db_write.py --full  # 完整测试（需要 LLM API）
"""

import sys
import os
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import argparse
from datetime import datetime


def test_db_writer_basic():
    """测试 AnalysisDBWriter 基本功能"""
    print("\n" + "=" * 60)
    print("📊 测试 1: AnalysisDBWriter 基本功能")
    print("=" * 60)
    
    from agents.novel_analyzer.db_writer import AnalysisDBWriter
    
    with AnalysisDBWriter() as writer:
        # 1. 创建分析记录
        test_uuid = f"test_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        test_content = "这是一个测试小说内容。讲述了一个勇敢的少年踏上冒险之旅的故事。"
        
        print(f"\n1️⃣ 创建分析记录...")
        db_id = writer.create_analysis(
            analysis_id=test_uuid,
            source_file="test_novel.txt",
            content=test_content,
        )
        print(f"   ✅ 创建成功，db_id = {db_id}")
        
        # 2. 写入 Phase 1 结果
        print(f"\n2️⃣ 写入 Phase 1 结果...")
        synopsis_data = {
            "title": "勇者传说",
            "genre": "玄幻冒险",
            "summary": "讲述一个少年成长为勇者的故事",
            "core_conflict": "少年与黑暗势力的对抗",
            "themes": ["勇气", "成长", "友情"],
        }
        style_data = {
            "base_style": "日系动漫风",
            "style_keywords": ["二次元", "赛博朋克", "少年"],
            "mood": "热血激昂",
            "genre": "冒险",
            "matched_style_name": "新海诚风格",
        }
        highlights = [
            {"index": 1, "title": "觉醒之刻", "description": "少年觉醒了隐藏的力量", "type": "turning_point"},
            {"index": 2, "title": "决战黑龙", "description": "与黑龙的最终决战", "type": "climax"},
        ]
        
        writer.write_phase1_results(
            db_id=db_id,
            synopsis_data=synopsis_data,
            style_data=style_data,
            highlights=highlights,
        )
        print(f"   ✅ Phase 1 写入成功")
        
        # 3. 写入 Phase 2 结果
        print(f"\n3️⃣ 写入 Phase 2 结果...")
        characters = [
            {
                "elementCtx": {
                    "name": "小明",
                    "gender": "男",
                    "ageGroup": "青年",
                    "prompt": "一个勇敢的少年，黑色短发，穿着蓝色战斗服",
                }
            },
            {
                "elementCtx": {
                    "name": "小红",
                    "gender": "女",
                    "ageGroup": "青年",
                    "prompt": "温柔的女法师，长长的红色秀发，白色法袍",
                }
            },
        ]
        scenes = [
            {
                "elementCtx": {
                    "name": "神秘森林",
                    "style": "魔幻",
                    "prompt": "郁郁葱葱的魔法森林，阳光透过树叶洒下",
                }
            },
            {
                "elementCtx": {
                    "name": "黑暗城堡",
                    "style": "哥特",
                    "prompt": "高耸的黑色城堡，乌云密布，闪电交加",
                }
            },
        ]
        
        writer.write_phase2_results(
            db_id=db_id,
            characters=characters,
            scenes=scenes,
        )
        print(f"   ✅ Phase 2 写入成功")
        
        # 4. 写入 Phase 4 结果
        print(f"\n4️⃣ 写入 Phase 4 结果...")
        storyboard_data = {
            "storyboard": {
                "scenes": [
                    {
                        "scene_id": 1,
                        "scene_name": "开场",
                        "location": "村庄",
                        "shots": [
                            {
                                "shot_id": 1,
                                "shot_type": "大远景",
                                "camera_angle": "俯拍",
                                "description": "宁静的村庄全景",
                                "characters": ["小明"],
                                "dialogue": "这里就是我的家乡...",
                            },
                            {
                                "shot_id": 2,
                                "shot_type": "近景",
                                "camera_angle": "平视",
                                "description": "小明的脸部特写",
                                "characters": ["小明"],
                                "action": "小明抬头望向远方",
                            },
                        ]
                    },
                    {
                        "scene_id": 2,
                        "scene_name": "冒险开始",
                        "location": "森林入口",
                        "shots": [
                            {
                                "shot_id": 1,
                                "shot_type": "中景",
                                "description": "小明和小红站在森林入口",
                                "characters": ["小明", "小红"],
                            },
                        ]
                    },
                ]
            }
        }
        
        writer.write_phase4_results(
            db_id=db_id,
            storyboard_data=storyboard_data,
        )
        print(f"   ✅ Phase 4 写入成功")
        
        # 5. 标记完成
        print(f"\n5️⃣ 标记分析完成...")
        writer.mark_completed(db_id)
        print(f"   ✅ 标记完成")
        
        # 6. 获取摘要
        print(f"\n6️⃣ 获取分析摘要...")
        summary = writer.get_analysis_summary(db_id)
        print(f"   📋 分析摘要:")
        print(f"      - 分析ID: {summary.get('analysis_id')}")
        print(f"      - 状态: {summary.get('status')}")
        print(f"      - 角色数: {summary.get('character_count')}")
        print(f"      - 场景数: {summary.get('scene_count')}")
        print(f"      - 分镜场景数: {summary.get('storyboard_scene_count')}")
        print(f"      - 镜头数: {summary.get('shot_count')}")
        
        print(f"\n✅ AnalysisDBWriter 基本功能测试通过!")
        return True


def test_db_writer_query():
    """测试数据库查询"""
    print("\n" + "=" * 60)
    print("🔍 测试 2: 数据库查询验证")
    print("=" * 60)
    
    from backend.models.analysis_db import (
        get_database, NovelAnalysis, Synopsis, ArtStyle, 
        Character, Scene, StoryboardScene, StoryboardShot
    )
    
    db = get_database()
    session = db.get_session()
    
    try:
        # 查询最新的测试记录
        analysis = session.query(NovelAnalysis).filter(
            NovelAnalysis.analysis_id.like("test_%")
        ).order_by(NovelAnalysis.id.desc()).first()
        
        if not analysis:
            print("⚠️ 未找到测试记录")
            return False
        
        print(f"\n📋 找到测试记录: {analysis.analysis_id}")
        
        # 验证 Synopsis
        if analysis.synopsis:
            print(f"\n📖 Synopsis:")
            print(f"   - 标题: {analysis.synopsis.title}")
            print(f"   - 类型: {analysis.synopsis.genre}")
            print(f"   - 主角: {[c.character_name for c in analysis.synopsis.main_characters]}")
        else:
            print("⚠️ Synopsis 未写入")
            return False
        
        # 验证 ArtStyle
        if analysis.art_style:
            print(f"\n🎨 ArtStyle:")
            print(f"   - 画风: {analysis.art_style.base_style}")
            print(f"   - 关键词: {[k.keyword for k in analysis.art_style.keywords]}")
        else:
            print("⚠️ ArtStyle 未写入")
            return False
        
        # 验证 Characters
        char_count = session.query(Character).filter(
            Character.analysis_id == analysis.id
        ).count()
        print(f"\n👥 Characters: {char_count} 个")
        if char_count == 0:
            print("⚠️ Characters 未写入")
            return False
        
        # 验证 Scenes
        scene_count = session.query(Scene).filter(
            Scene.analysis_id == analysis.id
        ).count()
        print(f"🏠 Scenes: {scene_count} 个")
        if scene_count == 0:
            print("⚠️ Scenes 未写入")
            return False
        
        # 验证 Storyboard
        sb_scene_count = session.query(StoryboardScene).filter(
            StoryboardScene.analysis_id == analysis.id
        ).count()
        print(f"🎬 Storyboard Scenes: {sb_scene_count} 个")
        
        shot_count = session.query(StoryboardShot).join(
            StoryboardScene
        ).filter(
            StoryboardScene.analysis_id == analysis.id
        ).count()
        print(f"📷 Shots: {shot_count} 个")
        
        if sb_scene_count == 0:
            print("⚠️ Storyboard 未写入")
            return False
        
        print(f"\n✅ 数据库查询验证通过!")
        return True
        
    finally:
        session.close()


def test_orchestrator_integration():
    """测试 NovelAnalyzerOrchestrator 集成（需要 LLM API）"""
    print("\n" + "=" * 60)
    print("🤖 测试 3: NovelAnalyzerOrchestrator 集成测试")
    print("=" * 60)
    
    from agents.novel_analyzer import NovelAnalyzerOrchestrator
    
    # 测试小说内容
    test_content = """
    第一章 觉醒
    
    清晨的阳光洒在古老的学院上，十六岁的林逸站在演武场中央，周围是一群嘲笑他的同学。
    
    "废物！连最基础的气感都没有，还想当修士？"领头的是学院第一天才张浩，他手中凝聚着淡蓝色的灵气。
    
    林逸沉默着，他已经习惯了这样的嘲讽。但就在这一刻，他体内沉睡的血脉突然苏醒，一道金色的光芒从他体内爆发。
    
    "这...这是神级血脉！"院长从天而降，震惊地看着林逸。
    
    张浩的脸色瞬间惨白，他知道，一切都不一样了。
    """
    
    print(f"\n📖 测试小说内容: {len(test_content)} 字符")
    
    # 创建编排器（启用数据库写入，禁用 JSON 保存以加快测试）
    orchestrator = NovelAnalyzerOrchestrator(
        verbose=True,
        enable_db_write=True,
        auto_save=False,  # 禁用 JSON 保存
        enable_checkpoint=False,  # 禁用检查点
    )
    
    print(f"\n🚀 开始分析...")
    result = orchestrator.analyze_content(test_content)
    
    if result.get("success"):
        print(f"\n✅ 分析完成!")
        print(f"   - 任务ID: {result.get('task_id')}")
        
        # 获取数据库记录
        db_id = orchestrator.get_db_analysis_id()
        print(f"   - 数据库ID: {db_id}")
        
        if db_id:
            db_summary = orchestrator.get_db_summary()
            if db_summary:
                print(f"\n📊 数据库摘要:")
                print(f"   - 状态: {db_summary.get('status')}")
                print(f"   - 角色数: {db_summary.get('character_count')}")
                print(f"   - 场景数: {db_summary.get('scene_count')}")
                print(f"   - 分镜场景数: {db_summary.get('storyboard_scene_count')}")
                print(f"   - 镜头数: {db_summary.get('shot_count')}")
        
        print(f"\n✅ 集成测试通过!")
        return True
    else:
        print(f"\n❌ 分析失败: {result.get('error')}")
        return False


def cleanup_test_data():
    """清理测试数据"""
    print("\n" + "=" * 60)
    print("🧹 清理测试数据")
    print("=" * 60)
    
    from backend.models.analysis_db import get_database, NovelAnalysis
    
    db = get_database()
    session = db.get_session()
    
    try:
        # 删除测试记录
        deleted = session.query(NovelAnalysis).filter(
            NovelAnalysis.analysis_id.like("test_%")
        ).delete()
        session.commit()
        print(f"   ✅ 删除了 {deleted} 条测试记录")
    except Exception as e:
        session.rollback()
        print(f"   ⚠️ 清理失败: {str(e)}")
    finally:
        session.close()


def main():
    parser = argparse.ArgumentParser(description="测试 NovelAnalyzer 数据库直接写入功能")
    parser.add_argument("--full", action="store_true", help="完整测试（需要 LLM API）")
    parser.add_argument("--cleanup", action="store_true", help="清理测试数据")
    args = parser.parse_args()
    
    print("\n" + "=" * 60)
    print("🧪 NovelAnalyzer 数据库直接写入功能测试")
    print("=" * 60)
    
    if args.cleanup:
        cleanup_test_data()
        return
    
    all_passed = True
    
    # 测试 1: DBWriter 基本功能
    try:
        if not test_db_writer_basic():
            all_passed = False
    except Exception as e:
        print(f"\n❌ 测试 1 失败: {str(e)}")
        import traceback
        traceback.print_exc()
        all_passed = False
    
    # 测试 2: 数据库查询验证
    try:
        if not test_db_writer_query():
            all_passed = False
    except Exception as e:
        print(f"\n❌ 测试 2 失败: {str(e)}")
        import traceback
        traceback.print_exc()
        all_passed = False
    
    # 测试 3: 完整集成测试（可选）
    if args.full:
        try:
            if not test_orchestrator_integration():
                all_passed = False
        except Exception as e:
            print(f"\n❌ 测试 3 失败: {str(e)}")
            import traceback
            traceback.print_exc()
            all_passed = False
    
    # 总结
    print("\n" + "=" * 60)
    if all_passed:
        print("✅ 所有测试通过!")
    else:
        print("❌ 部分测试失败，请检查错误信息")
    print("=" * 60)
    
    # 清理测试数据
    cleanup_test_data()


if __name__ == "__main__":
    main()

