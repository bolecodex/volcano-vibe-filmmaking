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
from typing import Annotated, Any, Callable, Dict, Generator, List, Optional, Tuple, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langsmith import traceable
from pydantic import BaseModel, Field

from langgraph.graph import StateGraph, START, END
from langgraph.types import Send
from langgraph.checkpoint.memory import MemorySaver

from core.config import create_llm

from agents.json_utils import parse_json_safely


# ============================================================================
#                     Pydantic 结构化输出模型（用于 LLM 强制 JSON 输出）
# ============================================================================

class CharacterAppearance(BaseModel):
    """分镜中出现的角色"""
    character_id: int = Field(..., description="角色 ID（必须来自已知角色列表）")
    character_name: str = Field(..., description="角色主名称")
    position: Optional[str] = Field(None, description="角色位置: left/center/right/background")
    action: Optional[str] = Field(None, description="角色动作")
    expression: Optional[str] = Field(None, description="角色表情")
    is_focus: bool = Field(False, description="是否为镜头焦点")


class PropAppearance(BaseModel):
    """分镜中出现的道具"""
    prop_id: int = Field(..., description="道具 ID（必须来自已知道具列表）")
    prop_name: str = Field(..., description="道具主名称")
    position: Optional[str] = Field(None, description="道具位置")
    state: Optional[str] = Field(None, description="道具状态描述")


class ReferenceImage(BaseModel):
    """参考图映射"""
    index: int = Field(..., description="参考图编号（从 1 开始）")
    type: str = Field(..., description="类型: character/scene/prop")
    entity_id: int = Field(..., description="实体 ID")
    entity_name: str = Field(..., description="实体名称")


class ShotOutput(BaseModel):
    """单个分镜的结构化输出"""
    shot_number: int = Field(..., description="分镜序号")
    shot_type: str = Field(..., description="镜头类型: extreme_wide/wide/full/medium/medium_close/close_up/extreme_close/insert/pov")
    camera_angle: str = Field("eye_level", description="相机角度: eye_level/high_angle/low_angle/dutch_angle/bird_eye/worm_eye")
    camera_movement: str = Field("static", description="相机运动: static/pan/tilt/zoom_in/zoom_out/dolly/tracking/crane/handheld")
    focal_length: Optional[str] = Field(None, description="焦距描述，如 '35-50mm标准'")
    camera_position: Optional[str] = Field(None, description="相机位置，如 '正对/侧面'")
    depth_of_field: Optional[str] = Field(None, description="景深描述")
    focus_point: Optional[str] = Field(None, description="焦点描述")
    composition: Optional[str] = Field(None, description="构图描述")
    action_description: str = Field(..., description="画面内容描述")
    duration_seconds: float = Field(3.0, description="建议时长（秒）")
    
    # 对话相关
    dialogue: Optional[str] = Field(None, description="对话内容")
    dialogue_speaker: Optional[str] = Field(None, description="说话者名称")
    dialogue_speaker_id: Optional[int] = Field(None, description="说话者角色 ID")
    dialogue_type: Optional[str] = Field(None, description="对话类型: dialogue/vo/os")
    
    # 音效和音乐
    sound_effects: Optional[str] = Field(None, description="音效描述")
    bgm_hint: Optional[str] = Field(None, description="BGM 提示")
    
    # 场景角度匹配
    matched_scene_angle_id: Optional[int] = Field(None, description="匹配的场景角度 ID")
    
    # 提示词
    image_prompt: str = Field(..., description="结构化图片提示词")
    video_prompt: Optional[str] = Field(None, description="视频提示词")
    
    # 关联元素
    appearing_characters: List[CharacterAppearance] = Field(default_factory=list, description="出现的角色列表")
    appearing_props: List[PropAppearance] = Field(default_factory=list, description="出现的道具列表")
    reference_images: List[ReferenceImage] = Field(default_factory=list, description="参考图映射列表")


class ShotListOutput(BaseModel):
    """分镜列表的结构化输出"""
    scene_number: int = Field(..., description="场景编号")
    shots: List[ShotOutput] = Field(..., description="分镜列表")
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
    camera_angles: List[Dict] = field(default_factory=list)  # 场景多角度信息
    
    @classmethod
    def from_extracted_scene(cls, scene: ExtractedScene) -> "SceneTaskInput":
        """从 ExtractedScene 创建"""
        # 提取场景角度信息
        camera_angles = []
        if hasattr(scene, 'camera_angles') and scene.camera_angles:
            for angle in scene.camera_angles:
                if isinstance(angle, dict):
                    camera_angles.append(angle)
                elif hasattr(angle, 'to_dict'):
                    camera_angles.append(angle.to_dict())
        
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
            camera_angles=camera_angles,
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
            "camera_angles": self.camera_angles,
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
    # 新增字段：参考图映射和匹配的场景角度
    reference_images: List[Dict] = field(default_factory=list)
    matched_scene_angle_id: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        result = {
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
        # 添加参考图相关字段
        if self.reference_images:
            result["reference_images"] = self.reference_images
        if self.matched_scene_angle_id:
            result["matched_scene_angle_id"] = self.matched_scene_angle_id
        return result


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


def _get_scene_angles_json(scene) -> str:
    """获取场景多角度信息 JSON"""
    camera_angles = []
    
    if hasattr(scene, 'camera_angles') and scene.camera_angles:
        camera_angles = scene.camera_angles
    elif isinstance(scene, dict) and scene.get("camera_angles"):
        camera_angles = scene.get("camera_angles", [])
    
    if not camera_angles:
        return "[]"
    
    return json.dumps(camera_angles, ensure_ascii=False, indent=2)


def _parse_shot_response(response: str, scene_number: int, db_scene_id: Optional[int] = None) -> Tuple[List[ShotResult], Optional[str]]:
    """解析 LLM 返回的分镜数据，包括参考图映射
    
    Returns:
        Tuple[List[ShotResult], Optional[str]]: (分镜列表, 错误信息)
        - 成功时返回 (shots, None)
        - 失败时返回 ([], error_message)
    """
    result, error = parse_json_safely(response, default=None, repair=True)
    
    if result is None:
        # 记录解析失败的详细信息
        error_preview = response[:200] if response else "(空响应)"
        error_msg = f"JSON 解析失败: {error or '未知原因'}. 响应预览: {error_preview}..."
        return [], error_msg
    
    shots = []
    shots_data = []
    
    # 处理不同的返回格式
    if isinstance(result, dict):
        shots_data = result.get("shots", [])
    elif isinstance(result, list):
        # 可能直接返回 shots 列表
        shots_data = result
    
    if not shots_data:
        return [], f"LLM 返回的数据中没有 shots 列表或列表为空"
    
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
            # 新增字段
            reference_images=shot_data.get("reference_images", []),
            matched_scene_angle_id=shot_data.get("matched_scene_angle_id"),
        )
        shots.append(shot)
    
    if not shots:
        return [], f"解析后没有有效的分镜数据（shots_data 有 {len(shots_data)} 条但都无效）"
    
    return shots, None


# ============================================================================
#                              LangGraph 节点定义
# ============================================================================

def load_context_node(state: ParallelShotState) -> Dict:
    """
    加载项目上下文节点
    
    从数据库加载角色、风格、道具等共享上下文，包括参考图 URL。
    """
    project_id = state.get("project_id")
    
    characters = []
    style = {}
    props = []
    
    if project_id:
        try:
            from backend.db_tools.base_tools import resolve_project_id, set_project_context
            from backend.models.project_db import Character, StyleAnchor, StyleTemplate, Prop, ProjectAsset, get_project_database
            
            result = resolve_project_id(project_id)
            if result:
                db_id = result[0]
                set_project_context(project_id)
                
                db = get_project_database()
                session = db.get_session()
                
                try:
                    # 加载角色及其图片
                    chars = session.query(Character).filter(
                        Character.project_id == db_id,
                        Character.is_visible == True
                    ).all()
                    
                    for char in chars:
                        char_dict = {
                            "id": char.id,
                            "name": char.name,
                            "aliases": char.name_aliases or [],
                            "gender": char.gender,
                            "role_type": char.role_type,
                            "appearance": char.appearance,
                            "personality": char.personality,
                        }
                        
                        # 查找角色的参考图
                        char_asset = session.query(ProjectAsset).filter(
                            ProjectAsset.project_id == db_id,
                            ProjectAsset.owner_type == "character",
                            ProjectAsset.owner_id == char.id,
                            ProjectAsset.is_current == True,
                            ProjectAsset.status == "completed"
                        ).first()
                        
                        if char_asset:
                            char_dict["image_url"] = char_asset.file_url or char_asset.file_path
                            char_dict["has_reference_image"] = True
                        else:
                            char_dict["has_reference_image"] = False
                        
                        characters.append(char_dict)
                    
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
                    
                    # 加载道具及其图片
                    props_db = session.query(Prop).filter(
                        Prop.project_id == db_id,
                        Prop.is_visible == True
                    ).all()
                    
                    for prop in props_db:
                        prop_dict = {
                            "id": prop.id,
                            "name": prop.name,
                            "category": prop.category,
                            "description": prop.description,
                        }
                        
                        # 查找道具的参考图
                        prop_asset = session.query(ProjectAsset).filter(
                            ProjectAsset.project_id == db_id,
                            ProjectAsset.owner_type == "prop",
                            ProjectAsset.owner_id == prop.id,
                            ProjectAsset.is_current == True,
                            ProjectAsset.status == "completed"
                        ).first()
                        
                        if prop_asset:
                            prop_dict["image_url"] = prop_asset.file_url or prop_asset.file_path
                            prop_dict["has_reference_image"] = True
                        else:
                            prop_dict["has_reference_image"] = False
                        
                        props.append(prop_dict)
                        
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
    
    从数据库加载场景及其多角度信息，或使用传入的场景列表。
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
            from backend.models.project_db import Scene, SceneCameraAngle, get_project_database
            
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
                        
                        # 加载场景多角度信息
                        camera_angles = []
                        angles_db = session.query(SceneCameraAngle).filter(
                            SceneCameraAngle.scene_id == scene.id
                        ).order_by(SceneCameraAngle.angle_index).all()
                        
                        for angle in angles_db:
                            angle_dict = {
                                "id": angle.id,
                                "angle_index": angle.angle_index,
                                "angle_name": angle.angle_name,
                                "shot_type": angle.shot_type,
                                "camera_position": angle.camera_position,
                                "camera_height": angle.camera_height,
                                "focal_length": angle.focal_length,
                                "depth_of_field": angle.depth_of_field,
                                "composition_description": angle.composition_description,
                                "image_url": angle.image_url,
                                "has_reference_image": bool(angle.image_url and angle.status == "completed"),
                            }
                            camera_angles.append(angle_dict)
                        
                        scene_input = SceneTaskInput(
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
                        )
                        # 添加相机角度信息到场景
                        scene_input.camera_angles = camera_angles
                        
                        loaded_scenes.append(scene_input)
                finally:
                    session.close()
                    
        except ImportError:
            pass
    
    return {
        "scenes": loaded_scenes,
        "total_scenes": len(loaded_scenes),
        "scenes_processed": 0,
    }


def should_process_shots(state: ParallelShotState) -> str:
    """
    条件判断：是否需要提取分镜
    
    检查是否有场景需要处理，如果没有则直接跳到聚合节点。
    
    Returns:
        "process_shots": 有场景需要处理
        "skip_to_aggregate": 没有场景，直接聚合
    """
    scenes = state.get("scenes", [])
    
    if not scenes:
        return "skip_to_aggregate"
    
    return "process_shots"


def assign_workers(state: ParallelShotState) -> List[Send]:
    """
    条件边函数：为每个场景创建一个 Worker
    
    使用 LangGraph Send API 实现动态并行。
    每个 Send 创建一个独立的 Worker 实例。
    
    注意：此函数仅在 should_process_shots 返回 "process_shots" 时调用，
    所以不需要处理空场景的情况。
    """
    scenes = state.get("scenes", [])
    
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


def _convert_structured_output_to_shots(
    structured_result: ShotListOutput, 
    scene_number: int, 
    db_scene_id: Optional[int]
) -> List[ShotResult]:
    """
    将 Pydantic 结构化输出转换为 ShotResult 列表
    """
    shots = []
    for shot_output in structured_result.shots:
        # 转换 appearing_characters
        appearing_characters = []
        for char in shot_output.appearing_characters:
            appearing_characters.append({
                "character_id": char.character_id,
                "character_name": char.character_name,
                "position": char.position,
                "action": char.action,
                "expression": char.expression,
                "is_focus": char.is_focus,
            })
        
        # 转换 appearing_props
        appearing_props = []
        for prop in shot_output.appearing_props:
            appearing_props.append({
                "prop_id": prop.prop_id,
                "prop_name": prop.prop_name,
                "position": prop.position,
                "state": prop.state,
            })
        
        # 转换 reference_images
        reference_images = []
        for ref in shot_output.reference_images:
            reference_images.append({
                "index": ref.index,
                "type": ref.type,
                "entity_id": ref.entity_id,
                "entity_name": ref.entity_name,
            })
        
        shot = ShotResult(
            scene_number=scene_number,
            shot_number=shot_output.shot_number,
            shot_type=shot_output.shot_type,
            camera_angle=shot_output.camera_angle,
            camera_movement=shot_output.camera_movement,
            composition=shot_output.composition,
            focal_length=shot_output.focal_length,
            camera_position=shot_output.camera_position,
            depth_of_field=shot_output.depth_of_field,
            focus_point=shot_output.focus_point,
            action_description=shot_output.action_description,
            duration_seconds=shot_output.duration_seconds,
            dialogue=shot_output.dialogue,
            dialogue_speaker=shot_output.dialogue_speaker,
            dialogue_speaker_id=shot_output.dialogue_speaker_id,
            dialogue_type=shot_output.dialogue_type,
            sound_effects=shot_output.sound_effects,
            bgm_hint=shot_output.bgm_hint,
            image_prompt=shot_output.image_prompt,
            video_prompt=shot_output.video_prompt,
            appearing_characters=appearing_characters,
            appearing_props=appearing_props,
            db_scene_id=db_scene_id,
            status="success",
            reference_images=reference_images,
            matched_scene_angle_id=shot_output.matched_scene_angle_id,
        )
        shots.append(shot)
    
    return shots


@traceable(name="extract_shot_worker", run_type="chain")
def extract_shot_worker(state: WorkerState) -> Dict:
    """
    分镜提取 Worker 节点
    
    为单个场景提取分镜，多个 Worker 并行执行。
    支持场景多角度匹配和结构化参考图输出。
    
    增强功能：
    - 使用 Pydantic 结构化输出保证 JSON 格式正确（主策略）
    - 如果结构化输出不支持，降级为传统 JSON 解析（备用策略）
    - 解析失败时自动重试（最多 3 次），使用指数退避
    """
    scene = state["scene"]
    scene_number = scene.scene_number if hasattr(scene, 'scene_number') else scene.get("scene_number", 1)
    db_scene_id = scene.db_scene_id if hasattr(scene, 'db_scene_id') else scene.get("db_scene_id")
    
    MAX_RETRIES = 3
    RETRY_DELAYS = [2, 5, 10]  # 指数退避延迟
    last_error = None
    use_structured_output = True  # 优先使用结构化输出
    
    for attempt in range(MAX_RETRIES + 1):
        try:
            llm = get_llm()
            
            # 构建 Prompt
            characters_json = _get_characters_json(state.get("characters", []))
            props_json = _get_props_json(state.get("props", []))
            scene_angles_json = _get_scene_angles_json(scene)
            style_info = _get_style_context(state.get("style", {}))
            
            scene_info = scene.to_dict() if hasattr(scene, 'to_dict') else scene
            
            prompt = BATCH_SHOT_EXTRACTION_PROMPT.format(
                scene_info_json=json.dumps(scene_info, ensure_ascii=False, indent=2),
                characters_json=characters_json,
                props_json=props_json,
                scene_angles_json=scene_angles_json,
                style_info=style_info,
                dialogue_strategy=state.get("dialogue_strategy", "shot_reverse"),
                scene_number=scene_number,
                scene_text=scene.source_text if hasattr(scene, 'source_text') else scene.get("source_text", "") or 
                          (scene.description if hasattr(scene, 'description') else scene.get("description", "")),
            )
            
            messages = [
                SystemMessage(content=SHOT_SYSTEM_PROMPT),
                HumanMessage(content=prompt),
            ]
            
            shots = []
            
            # 策略 1: 使用 Pydantic 结构化输出（最稳定）
            if use_structured_output:
                try:
                    structured_llm = llm.with_structured_output(ShotListOutput)
                    structured_result = structured_llm.invoke(messages)
                    
                    if structured_result and structured_result.shots:
                        shots = _convert_structured_output_to_shots(
                            structured_result, scene_number, db_scene_id
                        )
                except Exception as structured_error:
                    # 结构化输出失败，记录并降级到传统解析
                    error_msg = str(structured_error)
                    if "not supported" in error_msg.lower() or "does not support" in error_msg.lower():
                        # API 不支持结构化输出，永久降级
                        use_structured_output = False
                        print(f"   [WARN]️ API 不支持结构化输出，降级为传统 JSON 解析")
                    else:
                        # 其他错误，本次降级
                        print(f"   [WARN]️ 结构化输出失败: {error_msg[:100]}，降级为传统解析")
            
            # 策略 2: 降级为传统 JSON 解析
            if not shots:
                response = llm.invoke(messages)
                response_text = response.content
                
                # 解析结果（现在返回元组）
                shots, parse_error = _parse_shot_response(response_text, scene_number, db_scene_id)
                
                if not shots and parse_error:
                    last_error = parse_error
            
            # 解析成功且有分镜
            if shots:
                # 限制数量
                max_shots = state.get("max_shots_per_scene", 30)
                if len(shots) > max_shots:
                    shots = shots[:max_shots]
                
                return {
                    "completed_shots": shots,
                }
            
            # 解析失败或无分镜，记录错误并尝试重试
            if not last_error:
                last_error = "LLM 未返回有效分镜数据"
            
            if attempt < MAX_RETRIES:
                delay = RETRY_DELAYS[attempt] if attempt < len(RETRY_DELAYS) else RETRY_DELAYS[-1]
                print(f"   [WARN]️ 场景 {scene_number} 提取失败，{delay}s 后重试 ({attempt + 2}/{MAX_RETRIES + 1}): {last_error[:50]}...")
                time.sleep(delay)
                continue
            
            # 达到最大重试次数，返回错误
            return {
                "completed_shots": [],
                "errors": [SceneError(
                    scene_number=scene_number,
                    error=f"场景 {scene_number} 分镜提取失败（重试 {MAX_RETRIES} 次）: {last_error}",
                )]
            }
            
        except Exception as e:
            last_error = str(e)
            
            if attempt < MAX_RETRIES:
                delay = RETRY_DELAYS[attempt] if attempt < len(RETRY_DELAYS) else RETRY_DELAYS[-1]
                print(f"   [WARN]️ 场景 {scene_number} 异常，{delay}s 后重试 ({attempt + 2}/{MAX_RETRIES + 1}): {last_error[:50]}...")
                time.sleep(delay)
                continue
            
            # 达到最大重试次数，返回错误
            return {
                "completed_shots": [],
                "errors": [SceneError(
                    scene_number=scene_number,
                    error=f"场景 {scene_number} 分镜提取异常（重试 {MAX_RETRIES} 次）: {last_error}",
                )]
            }
    
    # 理论上不会到达这里，但作为安全兜底
    return {
        "completed_shots": [],
        "errors": [SceneError(
            scene_number=scene_number,
            error=f"场景 {scene_number} 分镜提取失败: {last_error or '未知错误'}",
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
    
    批量保存分镜到数据库，包括参考图映射、匹配的场景角度、角色关联和道具关联。
    """
    project_id = state.get("project_id")
    final_result = state.get("final_result", {})
    all_shots = state.get("completed_shots", [])
    characters_context = state.get("characters", [])  # 获取角色上下文用于名称匹配
    props_context = state.get("props", [])  # 获取道具上下文用于名称匹配
    
    if not project_id or not all_shots:
        return {"final_result": final_result}
    
    saved_count = 0
    saved_char_relations = 0
    saved_prop_relations = 0
    save_errors = []
    
    # 构建角色名到 ID 的映射（用于名称匹配）
    name_to_char_id = {}
    for char in characters_context:
        if char.get("id") and char.get("name"):
            name_to_char_id[char["name"]] = char["id"]
            # 也添加别名
            for alias in char.get("aliases", []):
                if alias:
                    name_to_char_id[alias] = char["id"]
    
    # 构建道具名到 ID 的映射
    name_to_prop_id = {}
    for prop in props_context:
        if prop.get("id") and prop.get("name"):
            name_to_prop_id[prop["name"]] = prop["id"]
    
    try:
        from backend.db_tools.base_tools import set_project_context, get_db_session
        from backend.models.project_db import Shot, Scene, ShotCharacter, ShotProp
        from sqlalchemy import func
        
        set_project_context(project_id)
        session = get_db_session()
        
        try:
            # 按场景分组处理
            shots_by_scene = {}
            for shot in all_shots:
                if shot.db_scene_id is None:
                    continue
                if shot.db_scene_id not in shots_by_scene:
                    shots_by_scene[shot.db_scene_id] = []
                shots_by_scene[shot.db_scene_id].append(shot)
            
            from datetime import datetime
            now = datetime.utcnow()
            
            for scene_id, scene_shots in shots_by_scene.items():
                # 验证场景存在
                scene = session.query(Scene).filter(Scene.id == scene_id).first()
                if not scene:
                    continue
                
                # 获取当前最大序号
                max_num = session.query(func.max(Shot.shot_number)).filter(
                    Shot.scene_id == scene_id
                ).scalar() or 0
                
                # 按 shot_number 排序
                scene_shots_sorted = sorted(scene_shots, key=lambda x: x.shot_number)
                
                for i, shot_data in enumerate(scene_shots_sorted):
                    try:
                        # 构建 extra_data
                        extra_data = {}
                        if shot_data.reference_images:
                            extra_data["reference_images"] = shot_data.reference_images
                        if shot_data.matched_scene_angle_id:
                            extra_data["matched_scene_angle_id"] = shot_data.matched_scene_angle_id
                        
                        shot = Shot(
                            scene_id=scene_id,
                            shot_number=max_num + i + 1,
                            shot_type=shot_data.shot_type or "medium",
                            camera_angle=shot_data.camera_angle or "eye_level",
                            camera_movement=shot_data.camera_movement or "static",
                            composition=shot_data.composition,
                            action_description=shot_data.action_description,
                            dialogue=shot_data.dialogue,
                            dialogue_speaker=shot_data.dialogue_speaker,
                            dialogue_type=shot_data.dialogue_type,
                            image_prompt=shot_data.image_prompt,
                            video_prompt=shot_data.video_prompt,
                            duration_seconds=shot_data.duration_seconds,
                            sound_effects=shot_data.sound_effects,
                            bgm_hint=shot_data.bgm_hint,
                            is_visible=True,
                            created_at=now,
                            updated_at=now
                        )
                        
                        # 设置 extra_data
                        if extra_data:
                            shot.extra_data = extra_data
                        
                        session.add(shot)
                        session.flush()  # 刷新以获取 shot.id
                        saved_count += 1
                        
                        # 保存分镜-角色关联（先去重，避免唯一约束冲突）
                        seen_char_ids_for_shot = set()  # 用于去重同一分镜内的重复角色
                        for char_info in shot_data.appearing_characters:
                            if not isinstance(char_info, dict):
                                continue
                            
                            # 获取角色 ID：优先使用 LLM 返回的 ID，否则通过名称匹配
                            char_id = char_info.get("character_id")
                            char_name = char_info.get("character_name", "")
                            
                            # 验证 ID 是否有效
                            if char_id:
                                valid_id = any(c.get("id") == char_id for c in characters_context)
                                if not valid_id:
                                    # ID 无效，尝试用名字匹配
                                    char_id = name_to_char_id.get(char_name)
                            elif char_name:
                                # 没有 ID，用名字匹配
                                char_id = name_to_char_id.get(char_name)
                            
                            # 跳过重复角色和无效 ID
                            if not char_id or char_id in seen_char_ids_for_shot:
                                continue
                            seen_char_ids_for_shot.add(char_id)
                            
                            try:
                                shot_char = ShotCharacter(
                                    shot_id=shot.id,
                                    character_id=char_id,
                                    position_hint=char_info.get("position_hint"),
                                    action=char_info.get("action"),
                                    expression=char_info.get("expression"),
                                    is_main_focus=char_info.get("is_main_focus", False),
                                )
                                session.add(shot_char)
                                saved_char_relations += 1
                            except Exception:
                                pass  # 忽略重复或无效的关联
                        
                        # 保存分镜-道具关联（先去重，避免唯一约束冲突）
                        seen_prop_ids_for_shot = set()  # 用于去重同一分镜内的重复道具
                        for prop_info in shot_data.appearing_props:
                            if not isinstance(prop_info, dict):
                                continue
                            
                            # 获取道具 ID：优先使用 LLM 返回的 ID，否则通过名称匹配
                            prop_id = prop_info.get("prop_id")
                            prop_name = prop_info.get("prop_name", "")
                            
                            # 验证 ID 是否有效
                            if prop_id:
                                valid_id = any(p.get("id") == prop_id for p in props_context)
                                if not valid_id:
                                    prop_id = name_to_prop_id.get(prop_name)
                            elif prop_name:
                                prop_id = name_to_prop_id.get(prop_name)
                            
                            # 跳过重复道具和无效 ID
                            if not prop_id or prop_id in seen_prop_ids_for_shot:
                                continue
                            seen_prop_ids_for_shot.add(prop_id)
                            
                            try:
                                shot_prop = ShotProp(
                                    shot_id=shot.id,
                                    prop_id=prop_id,
                                    position_hint=prop_info.get("position_hint"),
                                    state=prop_info.get("state"),
                                    is_main_focus=prop_info.get("is_main_focus", False),
                                )
                                session.add(shot_prop)
                                saved_prop_relations += 1
                            except Exception:
                                pass  # 忽略重复或无效的关联
                        
                    except Exception as e:
                        save_errors.append({
                            "scene_number": shot_data.scene_number,
                            "shot_number": shot_data.shot_number,
                            "error": str(e),
                        })
            
            session.commit()
            
        except Exception as e:
            session.rollback()
            save_errors.append({"error": f"保存失败: {str(e)}"})
        finally:
            session.close()
                
    except ImportError as e:
        save_errors.append({"error": f"无法导入数据库工具: {str(e)}"})
    
    # 更新最终结果
    final_result["saved_count"] = saved_count
    final_result["saved_char_relations"] = saved_char_relations
    final_result["saved_prop_relations"] = saved_prop_relations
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
    
    使用两阶段条件边：
    1. 先判断是否有场景需要处理
    2. 如果有，则分发到并行 Worker
    3. 如果没有，直接跳到聚合节点
    
    修复了空场景时跳过 aggregate_shots 的问题。
    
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
    
    # 第一步：判断是否有场景需要处理
    builder.add_conditional_edges(
        "prepare_scenes",
        should_process_shots,
        {
            "process_shots": "dispatch_workers",
            "skip_to_aggregate": "aggregate_shots",
        }
    )
    
    # 添加分发节点
    def dispatch_workers_node(state: ParallelShotState):
        """分发节点 - 空操作，只用于触发 conditional edges"""
        return {}
    
    builder.add_node("dispatch_workers", dispatch_workers_node)
    
    # 第二步：从分发节点创建并行 Worker
    builder.add_conditional_edges(
        "dispatch_workers",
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
                "saved_char_relations": final_result.get("saved_char_relations", 0),
                "saved_prop_relations": final_result.get("saved_prop_relations", 0),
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

