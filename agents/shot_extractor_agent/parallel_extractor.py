# -*- coding: utf-8 -*-
"""
🎞️ 并行分镜提取器 (基于 LangGraph)

使用 LangGraph 的 Send API 实现并行分镜提取，
支持动态数量的场景并行处理。

主要特性:
- 基于 LangGraph StateGraph + Send API
- 支持动态数量场景的并行处理
- 使用 operator.add reducer 自动合并结果
- 支持 checkpointing 断点恢复
- 支持流式进度输出
- 支持 max_concurrency 控制并发数

使用示例:
    from agents.shot_extractor_agent import extract_shots_parallel
    
    # 并行提取
    result = extract_shots_parallel(
        project_id="your-project-uuid",
        max_concurrent=5,
    )
    
    # 流式并行提取
    for event in extract_shots_parallel_stream(project_id="xxx"):
        print(event)
"""

from __future__ import annotations

import json
import operator
import time
from dataclasses import dataclass, field
from typing import Annotated, Any, Callable, Dict, Generator, List, Optional, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langsmith import traceable

from langgraph.graph import StateGraph, START, END
from langgraph.types import Send
from langgraph.checkpoint.memory import MemorySaver

from core.config import create_llm

from agents.json_utils import parse_json_safely
from agents.shared_models import (
    CharacterInfo,
    StyleAnchorInfo,
    PropInfo,
    ExtractedScene,
    ExtractedShot,
    ShotCharacterInfo,
    ShotPropInfo,
    ShotExtractionOptions,
)
from agents.shot_extractor_agent.prompts import (
    SHOT_SYSTEM_PROMPT,
    BATCH_SHOT_EXTRACTION_PROMPT,
    DEFAULT_STYLE_INFO,
)


# ============================================================================
#                              数据结构定义
# ============================================================================

@dataclass
class SceneTaskInput:
    """场景任务输入"""
    scene_number: int
    name: str
    scene_type: Optional[str] = None
    location: Optional[str] = None
    time_of_day: Optional[str] = None
    weather: Optional[str] = None
    atmosphere: Optional[str] = None
    description: Optional[str] = None
    source_text: Optional[str] = None
    db_scene_id: Optional[int] = None
    
    @classmethod
    def from_extracted_scene(cls, scene: ExtractedScene) -> "SceneTaskInput":
        """从 ExtractedScene 创建"""
        return cls(
            scene_number=scene.scene_number,
            name=scene.name,
            scene_type=scene.scene_type,
            location=scene.location,
            time_of_day=scene.time_of_day,
            weather=scene.weather,
            atmosphere=scene.atmosphere,
            description=scene.description,
            source_text=scene.source_text,
            db_scene_id=scene.db_scene_id,
        )
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_number": self.scene_number,
            "name": self.name,
            "scene_type": self.scene_type,
            "location": self.location,
            "time_of_day": self.time_of_day,
            "weather": self.weather,
            "atmosphere": self.atmosphere,
            "description": self.description,
        }


@dataclass
class ShotResult:
    """单个分镜结果"""
    scene_number: int
    shot_number: int
    shot_type: Optional[str] = None
    camera_angle: Optional[str] = None
    camera_movement: Optional[str] = None
    composition: Optional[str] = None
    focal_length: Optional[str] = None
    camera_position: Optional[str] = None
    depth_of_field: Optional[str] = None
    focus_point: Optional[str] = None
    action_description: Optional[str] = None
    duration_seconds: float = 3.0
    dialogue: Optional[str] = None
    dialogue_speaker: Optional[str] = None
    dialogue_speaker_id: Optional[int] = None
    dialogue_type: Optional[str] = None
    sound_effects: Optional[str] = None
    bgm_hint: Optional[str] = None
    image_prompt: Optional[str] = None
    video_prompt: Optional[str] = None
    appearing_characters: List[Dict] = field(default_factory=list)
    appearing_props: List[Dict] = field(default_factory=list)
    db_scene_id: Optional[int] = None
    status: str = "success"
    error_msg: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_number": self.scene_number,
            "shot_number": self.shot_number,
            "shot_type": self.shot_type,
            "camera_angle": self.camera_angle,
            "camera_movement": self.camera_movement,
            "composition": self.composition,
            "focal_length": self.focal_length,
            "camera_position": self.camera_position,
            "depth_of_field": self.depth_of_field,
            "focus_point": self.focus_point,
            "action_description": self.action_description,
            "duration_seconds": self.duration_seconds,
            "dialogue": self.dialogue,
            "dialogue_speaker": self.dialogue_speaker,
            "dialogue_speaker_id": self.dialogue_speaker_id,
            "dialogue_type": self.dialogue_type,
            "sound_effects": self.sound_effects,
            "bgm_hint": self.bgm_hint,
            "image_prompt": self.image_prompt,
            "video_prompt": self.video_prompt,
            "appearing_characters": self.appearing_characters,
            "appearing_props": self.appearing_props,
            "db_scene_id": self.db_scene_id,
            "status": self.status,
        }


@dataclass
class SceneError:
    """场景处理错误"""
    scene_number: int
    error: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_number": self.scene_number,
            "error": self.error,
        }


# ============================================================================
#                              LangGraph State 定义
# ============================================================================

class ParallelShotState(TypedDict):
    """
    主 Graph 状态
    
    使用 Annotated 类型配合 operator.add 作为 reducer，
    自动合并并行 Worker 的输出。
    """
    # 输入参数
    project_id: str
    
    # 场景列表
    scenes: List[SceneTaskInput]
    
    # 共享上下文
    characters: List[Dict]
    style: Dict
    props: List[Dict]
    
    # 选项
    max_shots_per_scene: int
    dialogue_strategy: str
    generate_prompts: bool
    
    # 并行结果收集 (使用 reducer 自动合并)
    completed_shots: Annotated[List[ShotResult], operator.add]
    errors: Annotated[List[SceneError], operator.add]
    
    # 处理状态
    scenes_processed: int
    total_scenes: int
    
    # 最终结果
    final_result: Dict


class WorkerState(TypedDict):
    """
    Worker 节点状态
    
    每个 Worker 处理一个场景，状态独立。
    """
    # 当前场景
    scene: SceneTaskInput
    
    # 共享上下文 (从主 State 传入)
    characters: List[Dict]
    style: Dict
    props: List[Dict]
    
    # 选项
    max_shots_per_scene: int
    dialogue_strategy: str
    generate_prompts: bool
    
    # 输出 (写入主 State)
    completed_shots: Annotated[List[ShotResult], operator.add]
    errors: Annotated[List[SceneError], operator.add]


# ============================================================================
#                              LLM 相关辅助函数
# ============================================================================

# 全局 LLM 实例缓存
_llm_instance = None


def get_llm():
    """获取 LLM 实例（单例）"""
    global _llm_instance
    if _llm_instance is None:
        _llm_instance = create_llm()
    return _llm_instance


def set_llm(llm):
    """设置 LLM 实例"""
    global _llm_instance
    _llm_instance = llm


def _get_style_context(style: Dict) -> str:
    """获取风格上下文"""
    if not style:
        return DEFAULT_STYLE_INFO
    
    context = f"风格名称: {style.get('base_style', '自定义风格')}\n"
    
    if style.get("style_description"):
        context += f"style_description: {style['style_description']}\n"
    elif style.get("style_prompt"):
        context += f"style_description: {style['style_prompt']}\n"
    
    if style.get("style_prompt"):
        context += f"提示词: {style['style_prompt']}\n"
    if style.get("negative_prompt"):
        context += f"负向提示词: {style['negative_prompt']}\n"
    if style.get("lighting_style"):
        context += f"光影风格: {style['lighting_style']}\n"
    
    return context


def _get_characters_json(characters: List[Dict]) -> str:
    """获取角色列表 JSON"""
    if not characters:
        return "[]"
    return json.dumps(characters, ensure_ascii=False, indent=2)


def _get_props_json(props: List[Dict]) -> str:
    """获取道具列表 JSON"""
    if not props:
        return "[]"
    return json.dumps(props, ensure_ascii=False, indent=2)


def _parse_shot_response(response: str, scene_number: int, db_scene_id: Optional[int] = None) -> List[ShotResult]:
    """解析 LLM 返回的分镜数据"""
    result, error = parse_json_safely(response, default=None, repair=True)
    
    if result is None:
        return []
    
    shots = []
    shots_data = []
    
    # 处理不同的返回格式
    if isinstance(result, dict):
        shots_data = result.get("shots", [])
    elif isinstance(result, list):
        # 可能直接返回 shots 列表
        shots_data = result
    
    for idx, shot_data in enumerate(shots_data):
        if not isinstance(shot_data, dict):
            continue
        
        shot = ShotResult(
            scene_number=scene_number,
            shot_number=shot_data.get("shot_number", idx + 1),
            shot_type=shot_data.get("shot_type"),
            camera_angle=shot_data.get("camera_angle"),
            camera_movement=shot_data.get("camera_movement"),
            composition=shot_data.get("composition"),
            focal_length=shot_data.get("focal_length"),
            camera_position=shot_data.get("camera_position"),
            depth_of_field=shot_data.get("depth_of_field"),
            focus_point=shot_data.get("focus_point"),
            action_description=shot_data.get("action_description"),
            duration_seconds=shot_data.get("duration_seconds", 3.0),
            dialogue=shot_data.get("dialogue"),
            dialogue_speaker=shot_data.get("dialogue_speaker"),
            dialogue_speaker_id=shot_data.get("dialogue_speaker_id"),
            dialogue_type=shot_data.get("dialogue_type"),
            sound_effects=shot_data.get("sound_effects"),
            bgm_hint=shot_data.get("bgm_hint"),
            image_prompt=shot_data.get("image_prompt"),
            video_prompt=shot_data.get("video_prompt"),
            appearing_characters=shot_data.get("appearing_characters", []),
            appearing_props=shot_data.get("appearing_props", []),
            db_scene_id=db_scene_id,
            status="success",
        )
        shots.append(shot)
    
    return shots


# ============================================================================
#                              LangGraph 节点定义
# ============================================================================

def load_context_node(state: ParallelShotState) -> Dict:
    """
    加载项目上下文节点
    
    从数据库加载角色、风格、道具等共享上下文。
    """
    project_id = state.get("project_id")
    
    characters = []
    style = {}
    props = []
    
    if project_id:
        try:
            from backend.db_tools.base_tools import resolve_project_id, set_project_context
            from backend.models.project_db import Character, StyleAnchor, StyleTemplate, Prop, get_project_database
            
            result = resolve_project_id(project_id)
            if result:
                db_id = result[0]
                set_project_context(project_id)
                
                db = get_project_database()
                session = db.get_session()
                
                try:
                    # 加载角色
                    chars = session.query(Character).filter(
                        Character.project_id == db_id,
                        Character.is_visible == True
                    ).all()
                    
                    for char in chars:
                        characters.append({
                            "id": char.id,
                            "name": char.name,
                            "aliases": char.name_aliases or [],
                            "gender": char.gender,
                            "role_type": char.role_type,
                            "appearance": char.appearance,
                            "personality": char.personality,
                        })
                    
                    # 加载风格
                    anchor = session.query(StyleAnchor).filter(
                        StyleAnchor.project_id == db_id
                    ).first()
                    
                    if anchor:
                        style_description = ""
                        if anchor.template_id:
                            template = session.query(StyleTemplate).filter(
                                StyleTemplate.id == anchor.template_id
                            ).first()
                            if template and template.description:
                                style_description = template.description
                        
                        if not style_description:
                            style_description = anchor.art_style or f"{anchor.base_style}风格"
                        
                        style = {
                            "base_style": anchor.base_style or "",
                            "style_prompt": anchor.style_prompt or "",
                            "style_description": style_description,
                            "negative_prompt": anchor.negative_prompt or "",
                            "lighting_style": anchor.lighting_style or "",
                        }
                    
                    # 加载道具
                    props_db = session.query(Prop).filter(
                        Prop.project_id == db_id,
                        Prop.is_visible == True
                    ).all()
                    
                    for prop in props_db:
                        props.append({
                            "id": prop.id,
                            "name": prop.name,
                            "category": prop.category,
                            "description": prop.description,
                        })
                        
                finally:
                    session.close()
                    
        except ImportError:
            pass
    
    return {
        "characters": characters,
        "style": style,
        "props": props,
    }


def prepare_scenes_node(state: ParallelShotState) -> Dict:
    """
    准备场景列表节点
    
    从数据库加载场景，或使用传入的场景列表。
    """
    project_id = state.get("project_id")
    scenes = state.get("scenes", [])
    
    # 如果已有场景，直接使用
    if scenes:
        return {
            "total_scenes": len(scenes),
            "scenes_processed": 0,
        }
    
    # 从数据库加载场景
    loaded_scenes = []
    
    if project_id:
        try:
            from backend.db_tools.base_tools import resolve_project_id, set_project_context
            from backend.models.project_db import Scene, get_project_database
            
            result = resolve_project_id(project_id)
            if result:
                db_id = result[0]
                set_project_context(project_id)
                
                db = get_project_database()
                session = db.get_session()
                
                try:
                    scenes_db = session.query(Scene).filter(
                        Scene.project_id == db_id
                    ).order_by(Scene.scene_number).all()
                    
                    for scene in scenes_db:
                        extra_data = scene.extra_data or {}
                        scene_type = extra_data.get("scene_type") if extra_data else None
                        
                        loaded_scenes.append(SceneTaskInput(
                            scene_number=scene.scene_number,
                            name=scene.name,
                            scene_type=scene_type,
                            location=scene.location,
                            time_of_day=scene.time_of_day,
                            weather=scene.weather,
                            atmosphere=scene.atmosphere,
                            description=scene.description,
                            source_text=scene.source_text,
                            db_scene_id=scene.id,
                        ))
                finally:
                    session.close()
                    
        except ImportError:
            pass
    
    return {
        "scenes": loaded_scenes,
        "total_scenes": len(loaded_scenes),
        "scenes_processed": 0,
    }


def assign_workers(state: ParallelShotState) -> List[Send]:
    """
    条件边函数：为每个场景创建一个 Worker
    
    使用 LangGraph Send API 实现动态并行。
    每个 Send 创建一个独立的 Worker 实例。
    """
    scenes = state.get("scenes", [])
    
    if not scenes:
        # 没有场景，直接跳到聚合
        return []
    
    workers = []
    for scene in scenes:
        worker_state = {
            "scene": scene,
            "characters": state.get("characters", []),
            "style": state.get("style", {}),
            "props": state.get("props", []),
            "max_shots_per_scene": state.get("max_shots_per_scene", 30),
            "dialogue_strategy": state.get("dialogue_strategy", "shot_reverse"),
            "generate_prompts": state.get("generate_prompts", True),
            "completed_shots": [],
            "errors": [],
        }
        workers.append(Send("extract_shot_worker", worker_state))
    
    return workers


@traceable(name="extract_shot_worker", run_type="chain")
def extract_shot_worker(state: WorkerState) -> Dict:
    """
    分镜提取 Worker 节点
    
    为单个场景提取分镜，多个 Worker 并行执行。
    """
    scene = state["scene"]
    
    try:
        llm = get_llm()
        
        # 构建 Prompt
        characters_json = _get_characters_json(state.get("characters", []))
        props_json = _get_props_json(state.get("props", []))
        style_info = _get_style_context(state.get("style", {}))
        
        scene_info = scene.to_dict() if hasattr(scene, 'to_dict') else scene
        
        prompt = BATCH_SHOT_EXTRACTION_PROMPT.format(
            scene_info_json=json.dumps(scene_info, ensure_ascii=False, indent=2),
            characters_json=characters_json,
            props_json=props_json,
            style_info=style_info,
            dialogue_strategy=state.get("dialogue_strategy", "shot_reverse"),
            scene_number=scene.scene_number if hasattr(scene, 'scene_number') else scene.get("scene_number", 1),
            scene_text=scene.source_text if hasattr(scene, 'source_text') else scene.get("source_text", "") or 
                      (scene.description if hasattr(scene, 'description') else scene.get("description", "")),
        )
        
        # 调用 LLM
        messages = [
            SystemMessage(content=SHOT_SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]
        
        response = llm.invoke(messages)
        response_text = response.content
        
        # 解析结果
        scene_number = scene.scene_number if hasattr(scene, 'scene_number') else scene.get("scene_number", 1)
        db_scene_id = scene.db_scene_id if hasattr(scene, 'db_scene_id') else scene.get("db_scene_id")
        
        shots = _parse_shot_response(response_text, scene_number, db_scene_id)
        
        # 限制数量
        max_shots = state.get("max_shots_per_scene", 30)
        if len(shots) > max_shots:
            shots = shots[:max_shots]
        
        return {
            "completed_shots": shots,
        }
        
    except Exception as e:
        scene_number = scene.scene_number if hasattr(scene, 'scene_number') else scene.get("scene_number", 1)
        return {
            "errors": [SceneError(
                scene_number=scene_number,
                error=str(e),
            )]
        }


def aggregate_shots_node(state: ParallelShotState) -> Dict:
    """
    聚合分镜结果节点
    
    合并所有 Worker 的结果，重新编号，统计信息。
    """
    all_shots = state.get("completed_shots", [])
    errors = state.get("errors", [])
    
    # 按场景编号和分镜编号排序
    sorted_shots = sorted(
        all_shots, 
        key=lambda x: (x.scene_number, x.shot_number)
    )
    
    # 全局重新编号
    for i, shot in enumerate(sorted_shots, 1):
        shot.global_shot_number = i
    
    # 按场景分组
    shots_by_scene = {}
    for shot in sorted_shots:
        if shot.scene_number not in shots_by_scene:
            shots_by_scene[shot.scene_number] = []
        shots_by_scene[shot.scene_number].append(shot.to_dict())
    
    # 统计信息
    total_shots = len(sorted_shots)
    total_duration = sum(shot.duration_seconds for shot in sorted_shots)
    
    success_count = len([s for s in sorted_shots if s.status == "success"])
    error_count = len(errors)
    
    final_result = {
        "success": error_count == 0 or success_count > 0,
        "total_scenes": state.get("total_scenes", 0),
        "total_shots": total_shots,
        "success_count": success_count,
        "error_count": error_count,
        "total_duration_seconds": total_duration,
        "shots_by_scene": shots_by_scene,
        "all_shots": [shot.to_dict() for shot in sorted_shots],
        "errors": [e.to_dict() if hasattr(e, 'to_dict') else e for e in errors],
    }
    
    return {
        "final_result": final_result,
        "scenes_processed": state.get("total_scenes", 0),
    }


def save_to_db_node(state: ParallelShotState) -> Dict:
    """
    保存到数据库节点
    
    批量保存分镜到数据库。
    """
    project_id = state.get("project_id")
    final_result = state.get("final_result", {})
    all_shots = state.get("completed_shots", [])
    
    if not project_id or not all_shots:
        return {"final_result": final_result}
    
    saved_count = 0
    save_errors = []
    
    try:
        from backend.db_tools.shot_tools import create_shot
        from backend.db_tools.base_tools import set_project_context
        import re
        
        set_project_context(project_id)
        
        for shot in all_shots:
            try:
                if shot.db_scene_id is None:
                    continue
                
                result = create_shot.invoke({
                    "scene_id": shot.db_scene_id,
                    "shot_type": shot.shot_type or "medium",
                    "camera_angle": shot.camera_angle or "eye_level",
                    "camera_movement": shot.camera_movement or "static",
                    "composition": shot.composition or "",
                    "action_description": shot.action_description or "",
                    "dialogue": shot.dialogue or "",
                    "dialogue_speaker": shot.dialogue_speaker or "",
                    "dialogue_type": shot.dialogue_type or "dialogue",
                    "image_prompt": shot.image_prompt or "",
                    "video_prompt": shot.video_prompt or "",
                    "duration_seconds": shot.duration_seconds,
                })
                
                if "创建成功" in result:
                    saved_count += 1
                else:
                    save_errors.append({
                        "scene_number": shot.scene_number,
                        "shot_number": shot.shot_number,
                        "error": result,
                    })
                    
            except Exception as e:
                save_errors.append({
                    "scene_number": shot.scene_number,
                    "shot_number": shot.shot_number,
                    "error": str(e),
                })
                
    except ImportError as e:
        save_errors.append({"error": f"无法导入数据库工具: {str(e)}"})
    
    # 更新最终结果
    final_result["saved_count"] = saved_count
    final_result["save_errors"] = save_errors
    
    return {"final_result": final_result}


# ============================================================================
#                              Graph 构建
# ============================================================================

def create_parallel_shot_extractor_graph(
    checkpointer=None,
    save_to_db: bool = False,
):
    """
    创建并行分镜提取 Graph
    
    Args:
        checkpointer: 检查点存储（用于断点恢复）
        save_to_db: 是否保存到数据库
        
    Returns:
        编译后的 LangGraph 实例
    """
    builder = StateGraph(ParallelShotState)
    
    # 添加节点
    builder.add_node("load_context", load_context_node)
    builder.add_node("prepare_scenes", prepare_scenes_node)
    builder.add_node("extract_shot_worker", extract_shot_worker)
    builder.add_node("aggregate_shots", aggregate_shots_node)
    
    if save_to_db:
        builder.add_node("save_to_db", save_to_db_node)
    
    # 添加边
    builder.add_edge(START, "load_context")
    builder.add_edge("load_context", "prepare_scenes")
    
    # 使用 Send API 实现动态并行
    builder.add_conditional_edges(
        "prepare_scenes",
        assign_workers,
        ["extract_shot_worker"]
    )
    
    # Worker 完成后汇聚到 aggregate
    builder.add_edge("extract_shot_worker", "aggregate_shots")
    
    if save_to_db:
        builder.add_edge("aggregate_shots", "save_to_db")
        builder.add_edge("save_to_db", END)
    else:
        builder.add_edge("aggregate_shots", END)
    
    # 编译
    if checkpointer is None:
        checkpointer = MemorySaver()
    
    graph = builder.compile(checkpointer=checkpointer)
    
    return graph


# ============================================================================
#                              便捷函数
# ============================================================================

def extract_shots_parallel(
    project_id: str,
    scenes: Optional[List[ExtractedScene]] = None,
    llm=None,
    max_concurrent: int = 5,
    max_shots_per_scene: int = 30,
    dialogue_strategy: str = "shot_reverse",
    generate_prompts: bool = True,
    save_to_db: bool = False,
    thread_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    并行提取分镜（主入口函数）
    
    使用 LangGraph 的 Send API 并行处理多个场景。
    
    Args:
        project_id: 项目 UUID
        scenes: 场景列表（可选，不传则从数据库加载）
        llm: LLM 实例（可选，不传则使用默认配置）
        max_concurrent: 最大并发数
        max_shots_per_scene: 每个场景最大分镜数
        dialogue_strategy: 对话处理策略
        generate_prompts: 是否生成 Prompt
        save_to_db: 是否保存到数据库
        thread_id: 线程 ID（用于断点恢复）
        
    Returns:
        提取结果字典
        
    使用示例:
        ```python
        from agents.shot_extractor_agent import extract_shots_parallel
        
        result = extract_shots_parallel(
            project_id="your-project-uuid",
            max_concurrent=5,
        )
        
        print(f"提取完成: {result['total_shots']} 个分镜")
        ```
    """
    start_time = time.time()
    
    # 设置 LLM
    if llm:
        set_llm(llm)
    
    # 创建 Graph
    graph = create_parallel_shot_extractor_graph(save_to_db=save_to_db)
    
    # 准备输入
    scenes_input = []
    if scenes:
        scenes_input = [
            SceneTaskInput.from_extracted_scene(s) if isinstance(s, ExtractedScene) else s
            for s in scenes
        ]
    
    input_state = {
        "project_id": project_id,
        "scenes": scenes_input,
        "characters": [],
        "style": {},
        "props": [],
        "max_shots_per_scene": max_shots_per_scene,
        "dialogue_strategy": dialogue_strategy,
        "generate_prompts": generate_prompts,
        "completed_shots": [],
        "errors": [],
        "scenes_processed": 0,
        "total_scenes": 0,
        "final_result": {},
    }
    
    # 配置
    config = {
        "configurable": {
            "thread_id": thread_id or f"parallel-shot-{project_id}",
            "max_concurrency": max_concurrent,
        }
    }
    
    # 执行
    result = graph.invoke(input_state, config=config)
    
    # 添加处理时间
    processing_time = int((time.time() - start_time) * 1000)
    
    final_result = result.get("final_result", {})
    final_result["processing_time_ms"] = processing_time
    
    return final_result


def extract_shots_parallel_stream(
    project_id: str,
    scenes: Optional[List[ExtractedScene]] = None,
    llm=None,
    max_concurrent: int = 5,
    max_shots_per_scene: int = 30,
    dialogue_strategy: str = "shot_reverse",
    generate_prompts: bool = True,
    save_to_db: bool = False,
    thread_id: Optional[str] = None,
    on_scene_complete: Optional[Callable[[int, int], None]] = None,
) -> Generator[Dict[str, Any], None, Dict[str, Any]]:
    """
    流式并行提取分镜
    
    实时输出处理进度。
    
    Args:
        project_id: 项目 UUID
        scenes: 场景列表（可选）
        llm: LLM 实例（可选）
        max_concurrent: 最大并发数
        max_shots_per_scene: 每个场景最大分镜数
        dialogue_strategy: 对话处理策略
        generate_prompts: 是否生成 Prompt
        save_to_db: 是否保存到数据库
        thread_id: 线程 ID
        on_scene_complete: 场景完成回调
        
    Yields:
        进度事件字典
        
    Returns:
        最终结果字典
        
    使用示例:
        ```python
        from agents.shot_extractor_agent import extract_shots_parallel_stream
        
        result = None
        for event in extract_shots_parallel_stream(project_id="xxx"):
            print(f"进度: {event}")
            result = event
            
        print(f"最终结果: {result}")
        ```
    """
    start_time = time.time()
    
    # 设置 LLM
    if llm:
        set_llm(llm)
    
    # 创建 Graph
    graph = create_parallel_shot_extractor_graph(save_to_db=save_to_db)
    
    # 准备输入
    scenes_input = []
    if scenes:
        scenes_input = [
            SceneTaskInput.from_extracted_scene(s) if isinstance(s, ExtractedScene) else s
            for s in scenes
        ]
    
    input_state = {
        "project_id": project_id,
        "scenes": scenes_input,
        "characters": [],
        "style": {},
        "props": [],
        "max_shots_per_scene": max_shots_per_scene,
        "dialogue_strategy": dialogue_strategy,
        "generate_prompts": generate_prompts,
        "completed_shots": [],
        "errors": [],
        "scenes_processed": 0,
        "total_scenes": 0,
        "final_result": {},
    }
    
    # 配置
    config = {
        "configurable": {
            "thread_id": thread_id or f"parallel-shot-stream-{project_id}",
            "max_concurrency": max_concurrent,
        }
    }
    
    # 流式执行
    scenes_completed = 0
    final_result = None
    
    for step in graph.stream(input_state, config=config):
        node_name = list(step.keys())[0]
        node_output = step[node_name]
        
        if node_name == "load_context":
            yield {
                "event": "context_loaded",
                "characters_count": len(node_output.get("characters", [])),
                "has_style": bool(node_output.get("style")),
                "props_count": len(node_output.get("props", [])),
            }
            
        elif node_name == "prepare_scenes":
            total_scenes = node_output.get("total_scenes", 0)
            yield {
                "event": "scenes_prepared",
                "total_scenes": total_scenes,
            }
            
        elif node_name == "extract_shot_worker":
            completed_shots = node_output.get("completed_shots", [])
            errors = node_output.get("errors", [])
            
            scenes_completed += 1
            
            if completed_shots:
                scene_number = completed_shots[0].scene_number
                shots_count = len(completed_shots)
                
                yield {
                    "event": "scene_completed",
                    "scene_number": scene_number,
                    "shots_count": shots_count,
                    "scenes_completed": scenes_completed,
                }
                
                if on_scene_complete:
                    on_scene_complete(scene_number, shots_count)
                    
            if errors:
                for error in errors:
                    yield {
                        "event": "scene_error",
                        "scene_number": error.scene_number if hasattr(error, 'scene_number') else error.get("scene_number"),
                        "error": error.error if hasattr(error, 'error') else error.get("error"),
                    }
                    
        elif node_name == "aggregate_shots":
            final_result = node_output.get("final_result", {})
            yield {
                "event": "aggregation_complete",
                "total_shots": final_result.get("total_shots", 0),
                "error_count": final_result.get("error_count", 0),
            }
            
        elif node_name == "save_to_db":
            final_result = node_output.get("final_result", {})
            yield {
                "event": "saved_to_db",
                "saved_count": final_result.get("saved_count", 0),
            }
    
    # 添加处理时间
    processing_time = int((time.time() - start_time) * 1000)
    
    if final_result:
        final_result["processing_time_ms"] = processing_time
        return final_result
    
    return {
        "success": False,
        "error": "未获取到结果",
        "processing_time_ms": processing_time,
    }


# ============================================================================
#                              导出
# ============================================================================

__all__ = [
    # 数据结构
    "SceneTaskInput",
    "ShotResult",
    "SceneError",
    "ParallelShotState",
    "WorkerState",
    
    # Graph 创建
    "create_parallel_shot_extractor_graph",
    
    # 便捷函数
    "extract_shots_parallel",
    "extract_shots_parallel_stream",
    
    # LLM 管理
    "get_llm",
    "set_llm",
]

