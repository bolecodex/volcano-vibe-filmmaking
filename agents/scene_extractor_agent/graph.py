# -*- coding: utf-8 -*-
"""
🎬 场景提取 Graph 定义

使用 LangGraph StateGraph + Send API 实现并行场景处理。
"""

from __future__ import annotations

from typing import List

from langgraph.graph import StateGraph, START, END
from langgraph.types import Send
from langgraph.checkpoint.memory import MemorySaver

from .state import (
    SceneExtractionState,
    CameraAngleWorkerState,
    ExtractedSceneInfo,
)
from .nodes import (
    load_context_node,
    extract_scenes_node,
    save_scenes_node,
    camera_angle_worker,
    aggregate_and_save_node,
)


# ============================================================================
#                              条件边函数
# ============================================================================

def assign_camera_angle_workers(state: SceneExtractionState) -> List[Send]:
    """
    条件边函数：为每个场景创建一个镜头角度 Worker
    
    使用 LangGraph Send API 实现动态并行。
    
    注意：此函数仅在 should_generate_camera_angles 返回 "generate_angles" 时调用，
    所以不需要处理空场景的情况。
    """
    scenes = state.get("extracted_scenes", [])
    style = state.get("style", {})
    
    workers = []
    for scene in scenes:
        # 只处理有 db_scene_id 的场景
        if scene.db_scene_id is None:
            continue
        
        worker_state: CameraAngleWorkerState = {
            "scene": scene,
            "style": style,
            "camera_angle_results": [],
            "errors": [],
        }
        workers.append(Send("camera_angle_worker", worker_state))
    
    return workers


def should_process_camera_angles(state: SceneExtractionState) -> str:
    """
    条件判断：是否需要生成镜头角度
    
    检查是否有已保存到数据库的场景（有 db_scene_id），
    如果没有则直接跳到 aggregate_and_save。
    
    Returns:
        "generate_angles": 有场景需要处理，进入并行 Worker
        "skip_to_aggregate": 没有场景，直接聚合结果
    """
    scenes = state.get("extracted_scenes", [])
    
    if not scenes:
        return "skip_to_aggregate"
    
    # 检查是否有场景被保存（有 db_scene_id）
    saved_scenes = [s for s in scenes if s.db_scene_id is not None]
    
    if not saved_scenes:
        return "skip_to_aggregate"
    
    return "generate_angles"


def should_generate_camera_angles(state: SceneExtractionState) -> str:
    """
    条件判断：是否需要生成镜头角度
    
    如果有场景且没有严重错误，则继续生成镜头角度。
    """
    scenes = state.get("extracted_scenes", [])
    errors = state.get("errors", [])
    
    # 检查是否有场景被保存
    saved_scenes = [s for s in scenes if s.db_scene_id is not None]
    
    if not saved_scenes:
        return "skip_to_end"
    
    return "generate_angles"


# ============================================================================
#                              Graph 构建
# ============================================================================

def create_scene_extraction_graph(
    checkpointer: bool = False,
    max_concurrency: int = 5,
) -> StateGraph:
    """
    创建场景提取 Graph
    
    Args:
        checkpointer: 是否启用检查点（用于断点恢复）
        max_concurrency: 并行 Worker 最大并发数
        
    Returns:
        编译好的 StateGraph
    """
    # 创建 Graph
    graph = StateGraph(SceneExtractionState)
    
    # 添加节点
    graph.add_node("load_context", load_context_node)
    graph.add_node("extract_scenes", extract_scenes_node)
    graph.add_node("save_scenes", save_scenes_node)
    graph.add_node("camera_angle_worker", camera_angle_worker)
    graph.add_node("aggregate_and_save", aggregate_and_save_node)
    
    # 添加边
    # START -> load_context
    graph.add_edge(START, "load_context")
    
    # load_context -> extract_scenes
    graph.add_edge("load_context", "extract_scenes")
    
    # extract_scenes -> save_scenes
    graph.add_edge("extract_scenes", "save_scenes")
    
    # save_scenes -> 条件分支
    graph.add_conditional_edges(
        "save_scenes",
        should_generate_camera_angles,
        {
            "generate_angles": "distribute_workers",
            "skip_to_end": "aggregate_and_save",
        }
    )
    
    # 添加分发节点（虚拟节点，用于触发 Send）
    # 注意：LangGraph 的 Send 需要通过 conditional_edges 触发
    # 我们使用 assign_camera_angle_workers 返回 Send 列表
    
    # 实际上需要用 add_conditional_edges 配合返回 Send 列表
    # 修正：直接从 save_scenes 分发
    
    # 重新设计：save_scenes -> assign (通过 conditional_edges 发送多个 Send)
    
    # aggregate_and_save -> END
    graph.add_edge("aggregate_and_save", END)
    
    # camera_angle_worker -> aggregate_and_save
    graph.add_edge("camera_angle_worker", "aggregate_and_save")
    
    # 编译 Graph
    compile_kwargs = {}
    
    if checkpointer:
        compile_kwargs["checkpointer"] = MemorySaver()
    
    # 注意：max_concurrency 在 invoke/stream 时通过 config 传入
    compiled = graph.compile(**compile_kwargs)
    
    return compiled


def create_scene_extraction_graph_v2(
    checkpointer: bool = False,
) -> StateGraph:
    """
    创建场景提取 Graph (改进版)
    
    使用两阶段条件边：
    1. 先判断是否有场景需要处理
    2. 如果有，则分发到并行 Worker
    3. 如果没有，直接跳到聚合节点
    
    修复了空场景时跳过 aggregate_and_save 的问题。
    
    Args:
        checkpointer: 是否启用检查点
        
    Returns:
        编译好的 StateGraph
    """
    # 创建 Graph
    graph = StateGraph(SceneExtractionState)
    
    # 添加节点
    graph.add_node("load_context", load_context_node)
    graph.add_node("extract_scenes", extract_scenes_node)
    graph.add_node("save_scenes", save_scenes_node)
    graph.add_node("camera_angle_worker", camera_angle_worker)
    graph.add_node("aggregate_and_save", aggregate_and_save_node)
    
    # 定义边
    graph.add_edge(START, "load_context")
    graph.add_edge("load_context", "extract_scenes")
    graph.add_edge("extract_scenes", "save_scenes")
    
    # 第一步：判断是否需要生成镜头角度
    # - "generate_angles": 有场景需要处理
    # - "skip_to_aggregate": 没有场景，直接跳到聚合
    graph.add_conditional_edges(
        "save_scenes",
        should_process_camera_angles,
        {
            "generate_angles": "dispatch_workers",
            "skip_to_aggregate": "aggregate_and_save",
        }
    )
    
    # 添加一个虚拟的分发节点，用于触发 Send
    # 这个节点不做任何处理，只是作为 Send 的来源
    def dispatch_workers_node(state: SceneExtractionState):
        """分发节点 - 空操作，只用于触发 conditional edges"""
        return {}
    
    graph.add_node("dispatch_workers", dispatch_workers_node)
    
    # 第二步：从分发节点创建并行 Worker
    graph.add_conditional_edges(
        "dispatch_workers",
        assign_camera_angle_workers,  # 返回 List[Send]
        ["camera_angle_worker"],  # 可能的目标节点
    )
    
    # 所有 worker 完成后汇聚到 aggregate_and_save
    graph.add_edge("camera_angle_worker", "aggregate_and_save")
    graph.add_edge("aggregate_and_save", END)
    
    # 编译
    compile_kwargs = {}
    if checkpointer:
        compile_kwargs["checkpointer"] = MemorySaver()
    
    return graph.compile(**compile_kwargs)


# 默认使用 v2 版本
def create_graph(checkpointer: bool = False) -> StateGraph:
    """创建场景提取 Graph（别名）"""
    return create_scene_extraction_graph_v2(checkpointer=checkpointer)


# ============================================================================
#                              导出
# ============================================================================

__all__ = [
    "create_scene_extraction_graph",
    "create_scene_extraction_graph_v2",
    "create_graph",
    "assign_camera_angle_workers",
]

