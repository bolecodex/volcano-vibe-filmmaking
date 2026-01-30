# -*- coding: utf-8 -*-
"""
🎬 场景提取 Agent 测试入口

使用示例:
    python -m agents.scene_extractor_agent
    python -m agents.scene_extractor_agent --project-id <uuid>
    python -m agents.scene_extractor_agent --stream
"""

import argparse
import time
import sys

from .agent import SceneExtractorAgent, extract_scenes
from .prompts import DEMO_SCREENPLAY


def test_with_demo_screenplay(project_id: str, stream: bool = False, max_concurrent: int = 5):
    """使用示例剧本测试"""
    print("=" * 70)
    print("🎬 SceneExtractorAgent 测试 (LangGraph 版本)")
    print("=" * 70)
    print(f"项目 ID: {project_id}")
    print(f"流式输出: {stream}")
    print(f"最大并发: {max_concurrent}")
    print("=" * 70)
    print()
    
    start_time = time.time()
    
    try:
        agent = SceneExtractorAgent(
            project_id=project_id,
            max_concurrent=max_concurrent,
            verbose=True,
        )
        
        if stream:
            print("\n[SSE] 流式输出模式\n")
            result = None
            try:
                gen = agent.run_stream(DEMO_SCREENPLAY)
                while True:
                    chunk = next(gen)
                    print(chunk, end="", flush=True)
            except StopIteration as e:
                result = e.value if hasattr(e, 'value') else None
        else:
            print("\n[POLL] 非流式模式\n")
            result = agent.run(DEMO_SCREENPLAY)
        
        elapsed = time.time() - start_time
        
        print("\n" + "=" * 70)
        print("[CHART] 测试结果")
        print("=" * 70)
        
        if result:
            print(f"成功: {result.get('success', False)}")
            print(f"场景数: {result.get('scenes_count', 0)}")
            print(f"镜头角度数: {result.get('total_angles', 0)}")
            print(f"场景 IDs: {result.get('scene_ids', [])}")
            
            if result.get('errors'):
                print(f"错误: {result.get('errors')}")
        else:
            print("未获取到结果")
        
        print(f"\n⏱️  总耗时: {elapsed:.2f} 秒")
        print("=" * 70)
        
        return result
        
    except Exception as e:
        elapsed = time.time() - start_time
        print(f"\n❌ 测试失败: {e}")
        print(f"⏱️  耗时: {elapsed:.2f} 秒")
        import traceback
        traceback.print_exc()
        return None


def test_graph_structure():
    """测试 Graph 结构"""
    print("=" * 70)
    print("🔍 测试 Graph 结构")
    print("=" * 70)
    
    try:
        from .graph import create_graph
        
        graph = create_graph()
        
        print(f"Graph 类型: {type(graph)}")
        print(f"Graph 节点: {list(graph.get_graph().nodes.keys()) if hasattr(graph.get_graph(), 'nodes') else 'N/A'}")
        
        # 尝试获取图的可视化
        try:
            mermaid = graph.get_graph().draw_mermaid()
            print("\n[CHART] Mermaid 图:")
            print(mermaid)
        except Exception as e:
            print(f"无法生成 Mermaid 图: {e}")
        
        print("\n[OK] Graph 结构测试通过")
        return True
        
    except Exception as e:
        print(f"\n❌ Graph 结构测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    parser = argparse.ArgumentParser(description="场景提取 Agent 测试")
    parser.add_argument("--project-id", "-p", type=str, help="项目 UUID")
    parser.add_argument("--stream", "-s", action="store_true", help="使用流式输出")
    parser.add_argument("--max-concurrent", "-c", type=int, default=5, help="最大并发数")
    parser.add_argument("--test-graph", action="store_true", help="仅测试 Graph 结构")
    
    args = parser.parse_args()
    
    if args.test_graph:
        test_graph_structure()
        return
    
    if not args.project_id:
        print("请提供项目 ID: python -m agents.scene_extractor_agent --project-id <uuid>")
        print()
        print("可用选项:")
        print("  --project-id, -p: 项目 UUID")
        print("  --stream, -s: 使用流式输出")
        print("  --max-concurrent, -c: 最大并发数 (默认 5)")
        print("  --test-graph: 仅测试 Graph 结构")
        sys.exit(1)
    
    test_with_demo_screenplay(
        project_id=args.project_id,
        stream=args.stream,
        max_concurrent=args.max_concurrent,
    )


if __name__ == "__main__":
    main()
