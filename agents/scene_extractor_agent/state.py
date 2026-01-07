# -*- coding: utf-8 -*-
"""
🎬 场景提取 State 定义

定义 LangGraph 使用的 State 类型。
"""

from __future__ import annotations

import operator
from dataclasses import dataclass, field
from typing import Annotated, Any, Dict, List, Optional, TypedDict


# ============================================================================
#                              数据类定义
# ============================================================================

@dataclass
class ExtractedSceneInfo:
    """提取的场景信息"""
    scene_number: int
    name: str
    scene_type: str = "室内"
    location: str = ""
    time_of_day: str = ""
    weather: str = ""
    atmosphere: str = ""
    environment_elements: str = ""
    spatial_structure: str = ""
    lighting_description: str = ""
    texture_quality: str = ""
    description: str = ""
    prompt: str = ""
    source_text: str = ""
    matched_props: List[str] = field(default_factory=list)
    appearing_character_ids: List[int] = field(default_factory=list)
    db_scene_id: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_number": self.scene_number,
            "name": self.name,
            "scene_type": self.scene_type,
            "location": self.location,
            "time_of_day": self.time_of_day,
            "weather": self.weather,
            "atmosphere": self.atmosphere,
            "environment_elements": self.environment_elements,
            "spatial_structure": self.spatial_structure,
            "lighting_description": self.lighting_description,
            "texture_quality": self.texture_quality,
            "description": self.description,
            "prompt": self.prompt,
            "source_text": self.source_text,
            "matched_props": self.matched_props,
            "appearing_character_ids": self.appearing_character_ids,
            "db_scene_id": self.db_scene_id,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ExtractedSceneInfo":
        return cls(
            scene_number=data.get("scene_number", 1),
            name=data.get("name", ""),
            scene_type=data.get("scene_type", "室内"),
            location=data.get("location", ""),
            time_of_day=data.get("time_of_day", ""),
            weather=data.get("weather", ""),
            atmosphere=data.get("atmosphere", ""),
            environment_elements=data.get("environment_elements", ""),
            spatial_structure=data.get("spatial_structure", ""),
            lighting_description=data.get("lighting_description", ""),
            texture_quality=data.get("texture_quality", ""),
            description=data.get("description", ""),
            prompt=data.get("prompt", ""),
            source_text=data.get("source_text", ""),
            matched_props=data.get("matched_props", []),
            appearing_character_ids=data.get("appearing_character_ids", []),
            db_scene_id=data.get("db_scene_id"),
        )


@dataclass
class CameraAngleInfo:
    """镜头角度信息"""
    scene_id: int
    angle_index: int
    angle_name: str
    shot_type: str = "wide"
    camera_position: str = ""
    camera_height: str = ""
    focal_length: str = ""
    shooting_distance: str = ""
    depth_of_field: str = ""
    focus_point: str = ""
    camera_angle_sentence: str = ""
    composition_description: str = ""
    prompt: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_id": self.scene_id,
            "angle_index": self.angle_index,
            "angle_name": self.angle_name,
            "shot_type": self.shot_type,
            "camera_position": self.camera_position,
            "camera_height": self.camera_height,
            "focal_length": self.focal_length,
            "shooting_distance": self.shooting_distance,
            "depth_of_field": self.depth_of_field,
            "focus_point": self.focus_point,
            "camera_angle_sentence": self.camera_angle_sentence,
            "composition_description": self.composition_description,
            "prompt": self.prompt,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any], scene_id: int) -> "CameraAngleInfo":
        return cls(
            scene_id=scene_id,
            angle_index=data.get("angle_index", 0),
            angle_name=data.get("angle_name", "正对"),
            shot_type=data.get("shot_type", "wide"),
            camera_position=data.get("camera_position", ""),
            camera_height=data.get("camera_height", ""),
            focal_length=data.get("focal_length", ""),
            shooting_distance=data.get("shooting_distance", ""),
            depth_of_field=data.get("depth_of_field", ""),
            focus_point=data.get("focus_point", ""),
            camera_angle_sentence=data.get("camera_angle_sentence", ""),
            composition_description=data.get("composition_description", ""),
            prompt=data.get("prompt", ""),
        )


@dataclass
class SceneError:
    """场景处理错误"""
    scene_number: int
    error: str
    phase: str = "unknown"  # "extraction" or "camera_angle"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_number": self.scene_number,
            "error": self.error,
            "phase": self.phase,
        }


@dataclass
class CameraAngleResult:
    """镜头角度生成结果"""
    scene_id: int
    scene_number: int
    angles: List[CameraAngleInfo] = field(default_factory=list)
    success: bool = True
    error: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_id": self.scene_id,
            "scene_number": self.scene_number,
            "angles": [a.to_dict() for a in self.angles],
            "angles_count": len(self.angles),
            "success": self.success,
            "error": self.error,
        }


# ============================================================================
#                              LangGraph State 定义
# ============================================================================

class SceneExtractionState(TypedDict):
    """
    主 Graph 状态
    
    使用 Annotated 类型配合 operator.add 作为 reducer，
    自动合并并行 Worker 的输出。
    """
    # 输入
    project_id: str
    screenplay: str
    
    # 共享上下文
    characters: List[Dict]
    props: List[Dict]
    style: Dict
    project_meta: Dict  # era, genre, tone, world_setting
    
    # Stage 1 结果
    extracted_scenes: List[ExtractedSceneInfo]
    
    # Stage 2 并行结果（使用 reducer 自动合并）
    camera_angle_results: Annotated[List[CameraAngleResult], operator.add]
    errors: Annotated[List[SceneError], operator.add]
    
    # 统计信息
    total_scenes: int
    total_angles: int
    
    # 最终结果
    final_result: Dict


class CameraAngleWorkerState(TypedDict):
    """
    Worker 节点状态
    
    每个 Worker 处理一个场景的镜头角度生成。
    """
    # 输入
    scene: ExtractedSceneInfo
    style: Dict
    
    # 输出（写回主 State）
    camera_angle_results: Annotated[List[CameraAngleResult], operator.add]
    errors: Annotated[List[SceneError], operator.add]


# ============================================================================
#                              导出
# ============================================================================

__all__ = [
    "ExtractedSceneInfo",
    "CameraAngleInfo",
    "CameraAngleResult",
    "SceneError",
    "SceneExtractionState",
    "CameraAngleWorkerState",
]

