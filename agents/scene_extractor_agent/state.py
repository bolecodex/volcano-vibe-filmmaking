# -*- coding: utf-8 -*-
"""
🎬 场景提取 State 定义

定义 LangGraph 使用的 State 类型。
"""

from __future__ import annotations

import re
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
        """
        从字典创建 ExtractedSceneInfo 实例
        
        支持多种字段名别名：
        - scene_number: 支持 "id", "index", "scene_id", "scene_index"
        - name: 支持 "scene_name", "title", "场景名", "场景名称"
        
        如果 name 仍然为空，会尝试从 source_text 中自动提取场景名称
        """
        # 字段别名映射 - scene_number
        scene_number = (
            data.get("scene_number") or
            data.get("id") or
            data.get("index") or
            data.get("scene_id") or
            data.get("scene_index") or
            1
        )
        # 确保是整数
        if isinstance(scene_number, str):
            try:
                scene_number = int(scene_number)
            except ValueError:
                scene_number = 1
        
        # 字段别名映射 - name
        name = (
            data.get("name") or
            data.get("scene_name") or
            data.get("title") or
            data.get("场景名") or
            data.get("场景名称") or
            ""
        )
        
        # 获取 source_text
        source_text = data.get("source_text", "")
        
        # 如果 name 仍然为空，尝试从 source_text 中提取
        if not name and source_text:
            name = cls._extract_scene_name_from_source(source_text)
        
        # 处理 matched_props，确保所有元素都是字符串
        matched_props = data.get("matched_props", [])
        if isinstance(matched_props, list):
            # 将所有元素转换为字符串（LLM 可能错误地输出整数 ID）
            matched_props = [str(p) for p in matched_props if p is not None]
        else:
            matched_props = []
        
        # 处理 appearing_character_ids，确保所有元素都是整数
        appearing_character_ids = data.get("appearing_character_ids", [])
        if isinstance(appearing_character_ids, list):
            parsed_ids = []
            for cid in appearing_character_ids:
                if isinstance(cid, int):
                    parsed_ids.append(cid)
                elif isinstance(cid, str) and cid.isdigit():
                    parsed_ids.append(int(cid))
            appearing_character_ids = parsed_ids
        else:
            appearing_character_ids = []
        
        return cls(
            scene_number=scene_number,
            name=name,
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
            source_text=source_text,
            matched_props=matched_props,
            appearing_character_ids=appearing_character_ids,
            db_scene_id=data.get("db_scene_id"),
        )
    
    @staticmethod
    def _extract_scene_name_from_source(source_text: str) -> str:
        """
        从 source_text 中提取场景名称
        
        支持的格式：
        - "## 场景 2-1 石村·晨练场"
        - "## 场景 1: 石村训练场"
        - "# 场景名称"
        """
        if not source_text:
            return ""
        
        # 尝试匹配 "## 场景 X-Y 场景名" 格式
        match = re.search(r'^##?\s*场景\s*[\d\-\.]+\s*[：:·\s]*(.+?)(?:\n|$)', source_text, re.MULTILINE)
        if match:
            name = match.group(1).strip()
            # 清理可能的尾部标点
            name = re.sub(r'[。，、；：]+$', '', name)
            if name:
                return name
        
        # 尝试匹配 "# 任意标题" 格式
        match = re.search(r'^##?\s+(.+?)(?:\n|$)', source_text, re.MULTILINE)
        if match:
            name = match.group(1).strip()
            # 排除明显不是场景名的内容
            if not name.startswith('>') and len(name) < 50:
                return name
        
        # 尝试从 "> **日/夜 内/外** · 地点" 格式中提取地点
        match = re.search(r'>\s*\*\*[日夜]\s*[内外/]+\*\*\s*[·:：]\s*(.+?)(?:\n|$)', source_text)
        if match:
            location = match.group(1).strip()
            # 取第一个逗号前的内容作为简短名称
            short_name = location.split('，')[0].split(',')[0].strip()
            if short_name and len(short_name) < 20:
                return short_name
        
        return ""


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

