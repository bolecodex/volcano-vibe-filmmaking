#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
🧪 并行分镜提取器测试脚本

测试基于 LangGraph 的并行分镜提取功能。

使用方式:
    # 使用模拟场景测试
    python scripts/test_parallel_shot_extractor.py
    
    # 使用项目 ID 测试
    python scripts/test_parallel_shot_extractor.py --project YOUR_PROJECT_UUID
    
    # 设置并发数
    python scripts/test_parallel_shot_extractor.py --max-concurrent 3
"""

import argparse
import sys
import time
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))


def create_mock_scenes():
    """创建模拟场景数据用于测试"""
    from agents.shared_models import ExtractedScene
    
    scenes = [
        ExtractedScene(
            scene_number=1,
            name="石村外的荒野",
            scene_type="establishing",
            location="石村外的荒野",
            time_of_day="清晨",
            weather="微雾",
            atmosphere="神秘而宁静",
            description="一片广阔的荒野，远处是破败的石村轮廓。晨雾缭绕，隐约可见一条蜿蜒的小路通向村庄。",
            source_text="""
            天刚蒙蒙亮，石村外的荒野一片寂静。
            晨雾如轻纱般笼罩着大地，远处的石村在雾中若隐若现。
            一个身穿破旧青衣的少年站在小路尽头，目光坚定地望向远方。
            他握紧了手中的木棍，深吸一口气，迈开步伐向村庄走去。
            """,
        ),
        ExtractedScene(
            scene_number=2,
            name="村中祠堂",
            scene_type="dialogue",
            location="石村祠堂内",
            time_of_day="上午",
            weather="晴朗",
            atmosphere="庄严肃穆",
            description="古老的祠堂内，光线昏暗，供桌上摆放着先祖牌位。",
            source_text="""
            祠堂内香烟袅袅，几位村中长老围坐在一起。
            "石昊，你真的决定要去那里？"长老问道，声音沉重。
            少年点了点头："我必须去，这是我的使命。"
            长老叹了口气："既然如此，这件东西你收好。"
            他从怀中取出一块古朴的玉佩，递给了少年。
            """,
        ),
        ExtractedScene(
            scene_number=3,
            name="山道追逐",
            scene_type="action",
            location="深山小道",
            time_of_day="午后",
            weather="阴天",
            atmosphere="紧张危险",
            description="陡峭的山间小道，两侧是茂密的树林和悬崖。",
            source_text="""
            石昊在山道上飞速奔跑，身后传来追兵的脚步声。
            "站住！休想逃跑！"
            少年纵身一跃，跳过一道深涧，在半空中翻转身体。
            追兵们措手不及，纷纷停在深涧边缘。
            石昊稳稳落地，回头看了一眼，嘴角露出一丝笑容。
            """,
        ),
    ]
    
    return scenes


def test_parallel_extraction_basic():
    """基础并行提取测试"""
    print("\n" + "=" * 60)
    print("🧪 测试1: 基础并行提取")
    print("=" * 60)
    
    from agents.shot_extractor_agent import extract_shots_parallel
    
    scenes = create_mock_scenes()
    
    print(f"\n📋 测试场景: {len(scenes)} 个")
    for scene in scenes:
        print(f"   - 场景 {scene.scene_number}: {scene.name}")
    
    print("\n🚀 开始并行提取...")
    start_time = time.time()
    
    result = extract_shots_parallel(
        project_id="test-project",
        scenes=scenes,
        max_concurrent=3,
        max_shots_per_scene=10,
        save_to_db=False,
    )
    
    elapsed = time.time() - start_time
    
    print(f"\n✅ 提取完成!")
    print(f"   - 总耗时: {elapsed:.2f} 秒")
    print(f"   - 总场景: {result.get('total_scenes', 0)}")
    print(f"   - 总分镜: {result.get('total_shots', 0)}")
    print(f"   - 成功数: {result.get('success_count', 0)}")
    print(f"   - 错误数: {result.get('error_count', 0)}")
    
    # 显示各场景分镜数
    shots_by_scene = result.get("shots_by_scene", {})
    for scene_num, shots in shots_by_scene.items():
        print(f"   - 场景 {scene_num}: {len(shots)} 个分镜")
    
    return result


def test_parallel_extraction_stream():
    """流式并行提取测试"""
    print("\n" + "=" * 60)
    print("🧪 测试2: 流式并行提取")
    print("=" * 60)
    
    from agents.shot_extractor_agent import extract_shots_parallel_stream
    
    scenes = create_mock_scenes()
    
    print(f"\n📋 测试场景: {len(scenes)} 个")
    print("\n🚀 开始流式并行提取...")
    
    start_time = time.time()
    final_result = None
    
    for event in extract_shots_parallel_stream(
        project_id="test-project-stream",
        scenes=scenes,
        max_concurrent=3,
        max_shots_per_scene=10,
        save_to_db=False,
    ):
        event_type = event.get("event", "unknown")
        
        if event_type == "context_loaded":
            print(f"   📦 上下文加载: {event.get('characters_count', 0)} 角色")
            
        elif event_type == "scenes_prepared":
            print(f"   📋 场景准备完成: {event.get('total_scenes', 0)} 个场景")
            
        elif event_type == "scene_completed":
            scene_num = event.get("scene_number", "?")
            shots_count = event.get("shots_count", 0)
            completed = event.get("scenes_completed", 0)
            print(f"   ✅ 场景 {scene_num} 完成: {shots_count} 个分镜 ({completed} 已完成)")
            
        elif event_type == "scene_error":
            scene_num = event.get("scene_number", "?")
            error = event.get("error", "未知错误")
            print(f"   ❌ 场景 {scene_num} 错误: {error}")
            
        elif event_type == "aggregation_complete":
            total_shots = event.get("total_shots", 0)
            error_count = event.get("error_count", 0)
            print(f"   📊 聚合完成: {total_shots} 个分镜, {error_count} 个错误")
            final_result = event
    
    elapsed = time.time() - start_time
    print(f"\n✅ 流式提取完成! 总耗时: {elapsed:.2f} 秒")
    
    return final_result


def test_with_project(project_id: str, max_concurrent: int = 5):
    """使用实际项目测试"""
    print("\n" + "=" * 60)
    print(f"🧪 测试3: 使用项目 {project_id}")
    print("=" * 60)
    
    from agents.shot_extractor_agent import extract_shots_parallel_stream
    
    print(f"\n🚀 开始从项目加载场景并提取...")
    
    start_time = time.time()
    total_scenes = 0
    
    for event in extract_shots_parallel_stream(
        project_id=project_id,
        max_concurrent=max_concurrent,
        max_shots_per_scene=20,
        save_to_db=False,
    ):
        event_type = event.get("event", "unknown")
        
        if event_type == "context_loaded":
            chars = event.get("characters_count", 0)
            props = event.get("props_count", 0)
            print(f"   📦 上下文: {chars} 角色, {props} 道具")
            
        elif event_type == "scenes_prepared":
            total_scenes = event.get("total_scenes", 0)
            print(f"   📋 场景数: {total_scenes}")
            
            if total_scenes == 0:
                print("   ⚠️ 项目没有场景数据，请先运行 SceneExtractorAgent")
                return None
            
        elif event_type == "scene_completed":
            scene_num = event.get("scene_number", "?")
            shots_count = event.get("shots_count", 0)
            completed = event.get("scenes_completed", 0)
            progress = (completed / total_scenes * 100) if total_scenes > 0 else 0
            print(f"   ✅ 场景 {scene_num}: {shots_count} 分镜 ({progress:.0f}%)")
            
        elif event_type == "scene_error":
            print(f"   ❌ 场景 {event.get('scene_number')}: {event.get('error')}")
            
        elif event_type == "aggregation_complete":
            print(f"\n   📊 总计: {event.get('total_shots', 0)} 个分镜")
    
    elapsed = time.time() - start_time
    print(f"\n✅ 完成! 总耗时: {elapsed:.2f} 秒")


def test_graph_visualization():
    """测试 Graph 可视化"""
    print("\n" + "=" * 60)
    print("🧪 测试4: Graph 结构")
    print("=" * 60)
    
    from agents.shot_extractor_agent import create_parallel_shot_extractor_graph
    
    graph = create_parallel_shot_extractor_graph(save_to_db=False)
    
    print("\n📊 Graph 节点:")
    for node_name in graph.nodes:
        print(f"   - {node_name}")
    
    print("\n🔗 Graph 结构已创建")
    print("   (可使用 graph.get_graph().draw_mermaid_png() 生成可视化图)")


def compare_serial_vs_parallel():
    """对比串行和并行性能"""
    print("\n" + "=" * 60)
    print("🧪 测试5: 串行 vs 并行性能对比")
    print("=" * 60)
    
    from agents.shot_extractor_agent import extract_shots, extract_shots_parallel
    
    scenes = create_mock_scenes()
    
    print(f"\n📋 测试场景: {len(scenes)} 个")
    
    # 测试并行
    print("\n🚀 并行提取...")
    start_parallel = time.time()
    
    result_parallel = extract_shots_parallel(
        project_id="test-compare",
        scenes=scenes,
        max_concurrent=3,
        max_shots_per_scene=10,
        save_to_db=False,
    )
    
    time_parallel = time.time() - start_parallel
    
    print(f"   ✅ 并行完成: {result_parallel.get('total_shots', 0)} 分镜, {time_parallel:.2f} 秒")
    
    # 测试串行
    print("\n🔄 串行提取...")
    start_serial = time.time()
    
    result_serial = extract_shots(
        scenes=scenes,
        verbose=False,
        save_to_db=False,
    )
    
    time_serial = time.time() - start_serial
    
    serial_shots = result_serial.get("total_shots", 0)
    print(f"   ✅ 串行完成: {serial_shots} 分镜, {time_serial:.2f} 秒")
    
    # 对比
    print("\n📊 性能对比:")
    print(f"   - 串行耗时: {time_serial:.2f} 秒")
    print(f"   - 并行耗时: {time_parallel:.2f} 秒")
    
    if time_serial > 0:
        speedup = time_serial / time_parallel if time_parallel > 0 else 0
        print(f"   - 加速比: {speedup:.2f}x")


def main():
    parser = argparse.ArgumentParser(description="测试并行分镜提取器")
    parser.add_argument("--project", type=str, help="项目 UUID")
    parser.add_argument("--max-concurrent", type=int, default=5, help="最大并发数")
    parser.add_argument("--test", type=str, choices=["basic", "stream", "graph", "compare", "all"], 
                        default="all", help="测试类型")
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("🎞️ 并行分镜提取器测试")
    print("=" * 60)
    
    if args.project:
        # 使用实际项目测试
        test_with_project(args.project, args.max_concurrent)
    else:
        # 使用模拟数据测试
        if args.test in ["basic", "all"]:
            test_parallel_extraction_basic()
        
        if args.test in ["stream", "all"]:
            test_parallel_extraction_stream()
        
        if args.test in ["graph", "all"]:
            test_graph_visualization()
        
        if args.test in ["compare", "all"]:
            compare_serial_vs_parallel()
    
    print("\n" + "=" * 60)
    print("✅ 所有测试完成!")
    print("=" * 60)


if __name__ == "__main__":
    main()

