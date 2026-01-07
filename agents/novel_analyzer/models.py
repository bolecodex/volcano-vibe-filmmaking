"""
📦 NovelAnalyzer 领域模型 (重构版)

编排器的数据结构定义。
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from enum import Enum


class AnalysisPhase(str, Enum):
    """分析阶段"""
    IDLE = "idle"
    LOADING = "loading"
    PHASE0_SCREENPLAY = "phase0_screenplay"  # 剧本改编（第一步）
    PHASE1_SUMMARY = "phase1_summary"        # 概要分析
    PHASE2_STYLE = "phase2_style"            # 风格提取
    PHASE3_ENTITY = "phase3_entity"          # 实体提取
    PHASE4_SCENE = "phase4_scene"            # 场景提取
    PHASE5_SHOT = "phase5_shot"              # 分镜头提取
    PHASE6_AGGREGATE = "phase6_aggregate"    # 聚合
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class SummaryResult:
    """项目概要结果"""
    name: str = ""
    description: str = ""
    genre: str = ""
    target_audience: str = ""
    tone: str = ""
    era: str = ""
    world_setting: str = ""
    synopsis: str = ""
    themes: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "genre": self.genre,
            "target_audience": self.target_audience,
            "tone": self.tone,
            "era": self.era,
            "world_setting": self.world_setting,
            "synopsis": self.synopsis,
            "themes": self.themes,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SummaryResult":
        return cls(
            name=data.get("name", ""),
            description=data.get("description", ""),
            genre=data.get("genre", ""),
            target_audience=data.get("target_audience", ""),
            tone=data.get("tone", ""),
            era=data.get("era", ""),
            world_setting=data.get("world_setting", ""),
            synopsis=data.get("synopsis", ""),
            themes=data.get("themes", []),
        )


@dataclass
class EntityResult:
    """实体提取结果"""
    characters: List[Dict[str, Any]] = field(default_factory=list)
    items: List[Dict[str, Any]] = field(default_factory=list)
    characters_count: int = 0
    items_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "characters": self.characters,
            "items": self.items,
            "characters_count": self.characters_count,
            "items_count": self.items_count,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EntityResult":
        return cls(
            characters=data.get("characters", []),
            items=data.get("items", []),
            characters_count=data.get("characters_count", 0),
            items_count=data.get("items_count", 0),
        )


@dataclass
class SceneShotResult:
    """场景分镜提取结果"""
    scenes: List[Dict[str, Any]] = field(default_factory=list)
    total_scenes: int = 0
    total_shots: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scenes": self.scenes,
            "total_scenes": self.total_scenes,
            "total_shots": self.total_shots,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SceneShotResult":
        return cls(
            scenes=data.get("scenes", []),
            total_scenes=data.get("total_scenes", 0),
            total_shots=data.get("total_shots", 0),
        )


@dataclass
class ScreenplayResult:
    """剧本改编结果"""
    screenplay: str = ""
    screenplay_length: int = 0
    project_name: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "screenplay": self.screenplay,
            "screenplay_length": self.screenplay_length,
            "project_name": self.project_name,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ScreenplayResult":
        return cls(
            screenplay=data.get("screenplay", ""),
            screenplay_length=data.get("screenplay_length", 0),
            project_name=data.get("project_name", ""),
        )


@dataclass
class StyleResult:
    """风格提取结果"""
    base_style: str = ""
    style_prompt: str = ""
    negative_prompt: str = ""
    lighting_style: str = ""
    color_palette: List[str] = field(default_factory=list)
    reference_images: List[str] = field(default_factory=list)
    matched_style_id: Optional[int] = None
    matched_style_name: str = ""
    confidence: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "base_style": self.base_style,
            "style_prompt": self.style_prompt,
            "negative_prompt": self.negative_prompt,
            "lighting_style": self.lighting_style,
            "color_palette": self.color_palette,
            "reference_images": self.reference_images,
            "matched_style_id": self.matched_style_id,
            "matched_style_name": self.matched_style_name,
            "confidence": self.confidence,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StyleResult":
        return cls(
            base_style=data.get("base_style", ""),
            style_prompt=data.get("style_prompt", ""),
            negative_prompt=data.get("negative_prompt", ""),
            lighting_style=data.get("lighting_style", ""),
            color_palette=data.get("color_palette", []),
            reference_images=data.get("reference_images", []),
            matched_style_id=data.get("matched_style_id"),
            matched_style_name=data.get("matched_style_name", ""),
            confidence=data.get("confidence", 0.0),
        )


@dataclass
class SceneResult:
    """场景提取结果"""
    scenes: List[Dict[str, Any]] = field(default_factory=list)
    total_scenes: int = 0
    total_camera_angles: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scenes": self.scenes,
            "total_scenes": self.total_scenes,
            "total_camera_angles": self.total_camera_angles,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SceneResult":
        return cls(
            scenes=data.get("scenes", []),
            total_scenes=data.get("total_scenes", 0),
            total_camera_angles=data.get("total_camera_angles", 0),
        )


@dataclass
class ShotResult:
    """分镜提取结果"""
    shots: List[Dict[str, Any]] = field(default_factory=list)
    scenes_with_shots: List[Dict[str, Any]] = field(default_factory=list)
    total_shots: int = 0
    total_duration_seconds: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "shots": self.shots,
            "scenes_with_shots": self.scenes_with_shots,
            "total_shots": self.total_shots,
            "total_duration_seconds": self.total_duration_seconds,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ShotResult":
        return cls(
            shots=data.get("shots", []),
            scenes_with_shots=data.get("scenes_with_shots", []),
            total_shots=data.get("total_shots", 0),
            total_duration_seconds=data.get("total_duration_seconds", 0.0),
        )


@dataclass
class OrchestratorState:
    """编排器状态"""
    
    # 输入
    project_id: Optional[str] = None
    content: str = ""
    content_length: int = 0
    
    # 子Agent结果 (原始)
    screenplay_result: Optional[Dict[str, Any]] = None  # 剧本改编结果
    summary_result: Optional[Dict[str, Any]] = None
    entity_result: Optional[Dict[str, Any]] = None
    scene_result: Optional[Dict[str, Any]] = None      # 场景提取结果
    shot_result: Optional[Dict[str, Any]] = None       # 分镜提取结果
    scene_shot_result: Optional[Dict[str, Any]] = None  # 兼容旧版合并结果
    style_result: Optional[Dict[str, Any]] = None
    
    # 解析后的结果
    screenplay: Optional["ScreenplayResult"] = None  # 剧本改编
    summary: Optional[SummaryResult] = None
    entities: Optional[EntityResult] = None
    scenes: Optional["SceneResult"] = None           # 场景
    shots: Optional["ShotResult"] = None             # 分镜
    scene_shots: Optional[SceneShotResult] = None    # 兼容旧版
    style: Optional["StyleResult"] = None
    
    # 进度
    current_phase: AnalysisPhase = AnalysisPhase.IDLE
    phase_status: Dict[str, str] = field(default_factory=dict)
    
    # 错误追踪
    errors: List[str] = field(default_factory=list)
    
    # 日志
    messages: List[str] = field(default_factory=list)
    
    def reset(self):
        """重置状态"""
        self.project_id = None
        self.content = ""
        self.content_length = 0
        self.screenplay_result = None
        self.summary_result = None
        self.entity_result = None
        self.scene_result = None
        self.shot_result = None
        self.scene_shot_result = None
        self.style_result = None
        self.screenplay = None
        self.summary = None
        self.entities = None
        self.scenes = None
        self.shots = None
        self.scene_shots = None
        self.style = None
        self.current_phase = AnalysisPhase.IDLE
        self.phase_status = {}
        self.errors = []
        self.messages = []
    
    def to_dict(self) -> Dict[str, Any]:
        """转为字典"""
        return {
            "project_id": self.project_id,
            "content_length": self.content_length,
            "current_phase": self.current_phase.value,
            "phase_status": self.phase_status,
            "screenplay": self.screenplay.to_dict() if self.screenplay else None,
            "summary": self.summary.to_dict() if self.summary else None,
            "entities": self.entities.to_dict() if self.entities else None,
            "scenes": self.scenes.to_dict() if self.scenes else None,
            "shots": self.shots.to_dict() if self.shots else None,
            "scene_shots": self.scene_shots.to_dict() if self.scene_shots else None,
            "style": self.style.to_dict() if self.style else None,
            "errors": self.errors,
        }
    
    def get_summary(self) -> Dict[str, Any]:
        """获取状态摘要"""
        scenes_count = self.scenes.total_scenes if self.scenes else (self.scene_shots.total_scenes if self.scene_shots else 0)
        shots_count = self.shots.total_shots if self.shots else (self.scene_shots.total_shots if self.scene_shots else 0)
        
        return {
            "phase": self.current_phase.value,
            "project_id": self.project_id,
            "has_screenplay": self.screenplay is not None,
            "has_summary": self.summary is not None,
            "has_entities": self.entities is not None,
            "has_scenes": self.scenes is not None,
            "has_shots": self.shots is not None,
            "has_scene_shots": self.scene_shots is not None,
            "has_style": self.style is not None,
            "screenplay_length": self.screenplay.screenplay_length if self.screenplay else 0,
            "characters_count": self.entities.characters_count if self.entities else 0,
            "items_count": self.entities.items_count if self.entities else 0,
            "scenes_count": scenes_count,
            "shots_count": shots_count,
            "error_count": len(self.errors),
        }
    
    def get_completed_phases(self) -> List[str]:
        """获取已完成的阶段列表"""
        completed = []
        if self.screenplay_result is not None:
            completed.append("phase0")
        if self.summary_result is not None:
            completed.append("phase1")
        if self.style_result is not None:
            completed.append("phase2")
        if self.entity_result is not None:
            completed.append("phase3")
        if self.scene_result is not None:
            completed.append("phase4")
        if self.shot_result is not None:
            completed.append("phase5")
        if self.summary is not None or self.entities is not None or self.scenes is not None or self.shots is not None:
            completed.append("phase6")
        return completed


@dataclass
class NovelAnalysisResult:
    """小说分析综合结果"""
    
    success: bool = False
    
    # 元信息
    project_id: Optional[str] = None
    
    # 剧本改编
    screenplay: Optional[Dict[str, Any]] = None
    
    # 项目概要
    summary: Optional[Dict[str, Any]] = None
    
    # 实体列表
    entities: Optional[Dict[str, Any]] = None
    
    # 场景（新版分离）
    scenes: Optional[Dict[str, Any]] = None
    
    # 分镜（新版分离）
    shots: Optional[Dict[str, Any]] = None
    
    # 场景分镜（兼容旧版合并结果）
    scene_shots: Optional[Dict[str, Any]] = None
    
    # 风格锚点
    style_anchor: Optional[Dict[str, Any]] = None
    
    # 格式化输出
    formatted_output: str = ""
    
    # 错误
    errors: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "project_id": self.project_id,
            "screenplay": self.screenplay,
            "summary": self.summary,
            "entities": self.entities,
            "scenes": self.scenes,
            "shots": self.shots,
            "scene_shots": self.scene_shots,
            "style_anchor": self.style_anchor,
            "formatted_output": self.formatted_output,
            "errors": self.errors,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NovelAnalysisResult":
        return cls(
            success=data.get("success", False),
            project_id=data.get("project_id"),
            screenplay=data.get("screenplay"),
            summary=data.get("summary"),
            entities=data.get("entities"),
            scenes=data.get("scenes"),
            shots=data.get("shots"),
            scene_shots=data.get("scene_shots"),
            style_anchor=data.get("style_anchor"),
            formatted_output=data.get("formatted_output", ""),
            errors=data.get("errors", []),
        )


# ============================================================================
# 兼容性别名 (保留旧的模型名称)
# ============================================================================

# 保留旧的模型用于向后兼容
ArtStyleResult = SummaryResult  # 旧名称别名
SynopsisResult = SummaryResult  # 旧名称别名


@dataclass
class HighlightItem:
    """亮点条目 (保留用于兼容性)"""
    index: int = 0
    title: str = ""
    description: str = ""
    highlight_type: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "title": self.title,
            "description": self.description,
            "type": self.highlight_type,
        }
