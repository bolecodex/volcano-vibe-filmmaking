"""
📦 NovelAnalyzer 领域模型

编排器的数据结构定义。
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from enum import Enum


class AnalysisPhase(str, Enum):
    """分析阶段"""
    IDLE = "idle"
    LOADING = "loading"
    PHASE1_PARALLEL = "phase1_parallel"  # 并行: highlight + style
    PHASE2_ENTITY = "phase2_entity"       # 串行: entity
    PHASE3_AGGREGATE = "phase3_aggregate" # 聚合
    PHASE4_STORYBOARD = "phase4_storyboard"  # 分镜生成（可选）
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class ArtStyleResult:
    """美术风格结果"""
    base_style: str = ""                    # 基础画风
    style_keywords: List[str] = field(default_factory=list)  # 风格关键词
    detailed_prompt: str = ""               # 详细风格描述
    mood: str = ""                          # 情绪基调
    genre: str = ""                         # 题材类型
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "base_style": self.base_style,
            "style_keywords": self.style_keywords,
            "detailed_prompt": self.detailed_prompt,
            "mood": self.mood,
            "genre": self.genre,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ArtStyleResult":
        return cls(
            base_style=data.get("base_style", ""),
            style_keywords=data.get("style_keywords", []),
            detailed_prompt=data.get("detailed_prompt", ""),
            mood=data.get("mood", ""),
            genre=data.get("genre", ""),
        )


@dataclass
class SynopsisResult:
    """故事梗概结果"""
    title: str = ""
    genre: str = ""
    summary: str = ""
    core_conflict: str = ""
    themes: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "genre": self.genre,
            "summary": self.summary,
            "core_conflict": self.core_conflict,
            "themes": self.themes,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SynopsisResult":
        return cls(
            title=data.get("title", ""),
            genre=data.get("genre", ""),
            summary=data.get("summary", ""),
            core_conflict=data.get("core_conflict", ""),
            themes=data.get("themes", []),
        )


@dataclass
class HighlightItem:
    """亮点条目"""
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


@dataclass
class EntityResult:
    """实体提取结果"""
    characters: List[Dict[str, Any]] = field(default_factory=list)
    scenes: List[Dict[str, Any]] = field(default_factory=list)
    character_count: int = 0
    scene_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "characters": self.characters,
            "scenes": self.scenes,
            "character_count": self.character_count,
            "scene_count": self.scene_count,
        }


@dataclass
class OrchestratorState:
    """编排器状态"""
    
    # 输入
    content: str = ""
    source_file: Optional[str] = None
    content_length: int = 0
    
    # 子Agent结果 (原始)
    highlight_result: Optional[Dict[str, Any]] = None
    style_result: Optional[Dict[str, Any]] = None
    entity_result: Optional[Dict[str, Any]] = None
    storyboard_result: Optional[Dict[str, Any]] = None  # 分镜生成结果
    
    # 解析后的结果
    synopsis: Optional[SynopsisResult] = None
    highlights: List[HighlightItem] = field(default_factory=list)
    art_style: Optional[ArtStyleResult] = None
    entities: Optional[EntityResult] = None
    
    # 中间状态
    derived_style: Optional[str] = None  # 从 StyleAgent 提取的画风
    
    # 进度
    current_phase: AnalysisPhase = AnalysisPhase.IDLE
    phase_status: Dict[str, str] = field(default_factory=dict)
    
    # 错误追踪
    errors: List[str] = field(default_factory=list)
    
    # 日志
    messages: List[str] = field(default_factory=list)
    
    def reset(self):
        """重置状态"""
        self.content = ""
        self.source_file = None
        self.content_length = 0
        self.highlight_result = None
        self.style_result = None
        self.entity_result = None
        self.storyboard_result = None
        self.synopsis = None
        self.highlights = []
        self.art_style = None
        self.entities = None
        self.derived_style = None
        self.current_phase = AnalysisPhase.IDLE
        self.phase_status = {}
        self.errors = []
        self.messages = []
    
    def to_dict(self) -> Dict[str, Any]:
        """转为字典"""
        return {
            "source_file": self.source_file,
            "content_length": self.content_length,
            "current_phase": self.current_phase.value,
            "phase_status": self.phase_status,
            "derived_style": self.derived_style,
            "synopsis": self.synopsis.to_dict() if self.synopsis else None,
            "highlights": [h.to_dict() for h in self.highlights],
            "art_style": self.art_style.to_dict() if self.art_style else None,
            "entities": self.entities.to_dict() if self.entities else None,
            "storyboard": self.storyboard_result,
            "errors": self.errors,
        }
    
    def get_summary(self) -> Dict[str, Any]:
        """获取状态摘要"""
        return {
            "phase": self.current_phase.value,
            "content_length": self.content_length,
            "has_synopsis": self.synopsis is not None,
            "has_art_style": self.art_style is not None,
            "has_entities": self.entities is not None,
            "highlight_count": len(self.highlights),
            "character_count": self.entities.character_count if self.entities else 0,
            "scene_count": self.entities.scene_count if self.entities else 0,
            "error_count": len(self.errors),
        }
    
    def get_completed_phases(self) -> List[str]:
        """获取已完成的阶段列表"""
        completed = []
        if self.highlight_result is not None and self.style_result is not None:
            completed.append("phase1")
        if self.entity_result is not None:
            completed.append("phase2")
        if self.synopsis is not None or self.art_style is not None or self.entities is not None:
            completed.append("phase3")
        if self.storyboard_result is not None:
            completed.append("phase4")
        return completed
    
    def get_phase_results_snapshot(self) -> Dict[str, Any]:
        """获取各阶段结果的快照（用于检查点保存）"""
        return {
            "phase1_highlight": self.highlight_result,
            "phase1_style": self.style_result,
            "phase2_entity": self.entity_result,
            "phase4_storyboard": self.storyboard_result,
        }
    
    def restore_from_phase_results(self, phase_results: Dict[str, Any]):
        """从阶段结果快照恢复状态（用于检查点恢复）"""
        self.highlight_result = phase_results.get("phase1_highlight")
        self.style_result = phase_results.get("phase1_style")
        self.entity_result = phase_results.get("phase2_entity")
        self.storyboard_result = phase_results.get("phase4_storyboard")


@dataclass
class NovelAnalysisResult:
    """小说分析综合结果"""
    
    success: bool = False
    
    # 元信息
    source_file: Optional[str] = None
    content_length: int = 0
    
    # 故事梗概
    synopsis: Optional[Dict[str, Any]] = None
    highlights: List[Dict[str, Any]] = field(default_factory=list)
    
    # 美术风格
    art_style: Optional[Dict[str, Any]] = None
    
    # 主体列表
    entities: Optional[Dict[str, Any]] = None
    
    # 分镜数据（可选）
    storyboard: Optional[Dict[str, Any]] = None
    
    # 格式化输出
    formatted_output: str = ""
    
    # 错误
    errors: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "source_file": self.source_file,
            "content_length": self.content_length,
            "synopsis": self.synopsis,
            "highlights": self.highlights,
            "art_style": self.art_style,
            "entities": self.entities,
            "storyboard": self.storyboard,
            "formatted_output": self.formatted_output,
            "errors": self.errors,
        }

