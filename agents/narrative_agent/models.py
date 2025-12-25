"""
📖 叙事结构Agent数据模型定义

定义叙事分析所需的数据结构：
- 情节分析模型：ActType, Act, ConflictType, Conflict, PlotPointType, PlotPoint
- 故事线分析模型：StorylineType, Storyline, ArcType, CharacterArc, TimelineEvent, POVStructure
- 章节分析中间结果：ChapterAnalysis, BatchNarrativeAnalysis
- 综合输出模型：NarrativeStructure
- 状态管理：NarrativeState
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


# ============================================================================
# 情节分析相关模型
# ============================================================================

class ActType(str, Enum):
    """幕类型"""
    SETUP = "setup"                    # 第一幕：铺垫
    CONFRONTATION = "confrontation"    # 第二幕：对抗
    RESOLUTION = "resolution"          # 第三幕：解决


class Act(BaseModel):
    """幕结构"""
    act_number: int = Field(..., description="幕号 (1/2/3)")
    act_type: ActType = Field(..., description="幕类型")
    start_chapter: int = Field(..., description="起始章节")
    end_chapter: int = Field(..., description="结束章节")
    summary: str = Field(..., description="本幕摘要")
    key_events: List[str] = Field(default_factory=list, description="关键事件")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "act_number": self.act_number,
            "act_type": self.act_type.value,
            "start_chapter": self.start_chapter,
            "end_chapter": self.end_chapter,
            "summary": self.summary,
            "key_events": self.key_events
        }


class ConflictType(str, Enum):
    """冲突类型"""
    CHARACTER_VS_CHARACTER = "character_vs_character"
    CHARACTER_VS_SELF = "character_vs_self"
    CHARACTER_VS_SOCIETY = "character_vs_society"
    CHARACTER_VS_NATURE = "character_vs_nature"
    CHARACTER_VS_FATE = "character_vs_fate"


class Conflict(BaseModel):
    """冲突"""
    conflict_type: ConflictType = Field(..., description="冲突类型")
    parties: List[str] = Field(..., description="冲突双方")
    description: str = Field(..., description="冲突描述")
    introduced_chapter: int = Field(..., description="引入章节")
    resolved_chapter: Optional[int] = Field(None, description="解决章节")
    is_main_conflict: bool = Field(False, description="是否主要冲突")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "conflict_type": self.conflict_type.value,
            "parties": self.parties,
            "description": self.description,
            "introduced_chapter": self.introduced_chapter,
            "resolved_chapter": self.resolved_chapter,
            "is_main_conflict": self.is_main_conflict
        }


class PlotPointType(str, Enum):
    """情节节点类型"""
    INCITING_INCIDENT = "inciting_incident"      # 激励事件
    FIRST_PLOT_POINT = "first_plot_point"        # 第一转折点
    MIDPOINT = "midpoint"                        # 中点
    SECOND_PLOT_POINT = "second_plot_point"      # 第二转折点
    CLIMAX = "climax"                            # 高潮
    RESOLUTION = "resolution"                    # 结局
    # 补充类型
    RISING_ACTION = "rising_action"              # 上升动作
    FALLING_ACTION = "falling_action"            # 下降动作
    PINCH_POINT = "pinch_point"                  # 紧要点


class PlotPoint(BaseModel):
    """情节节点"""
    point_type: PlotPointType = Field(..., description="节点类型")
    chapter: int = Field(..., description="所在章节")
    description: str = Field(..., description="节点描述")
    impact: str = Field(..., description="对故事的影响")
    characters_involved: List[str] = Field(default_factory=list, description="涉及角色")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "point_type": self.point_type.value,
            "chapter": self.chapter,
            "description": self.description,
            "impact": self.impact,
            "characters_involved": self.characters_involved
        }


# ============================================================================
# 故事线分析相关模型
# ============================================================================

class StorylineType(str, Enum):
    """故事线类型"""
    MAIN = "main"                # 主线
    ROMANTIC = "romantic"        # 感情线
    ADVENTURE = "adventure"      # 冒险线
    MYSTERY = "mystery"          # 悬疑线
    GROWTH = "growth"            # 成长线
    REVENGE = "revenge"          # 复仇线
    REDEMPTION = "redemption"    # 救赎线
    POLITICAL = "political"      # 政治线
    OTHER = "other"              # 其他


class Storyline(BaseModel):
    """故事线"""
    name: str = Field(..., description="故事线名称")
    storyline_type: StorylineType = Field(..., description="故事线类型")
    description: str = Field(..., description="故事线描述")
    main_characters: List[str] = Field(..., description="主要涉及人物")
    start_chapter: int = Field(..., description="起始章节")
    end_chapter: Optional[int] = Field(None, description="结束章节")
    key_events: List[str] = Field(default_factory=list, description="关键事件")
    is_resolved: bool = Field(False, description="是否已解决")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "storyline_type": self.storyline_type.value,
            "description": self.description,
            "main_characters": self.main_characters,
            "start_chapter": self.start_chapter,
            "end_chapter": self.end_chapter,
            "key_events": self.key_events,
            "is_resolved": self.is_resolved
        }


class ArcType(str, Enum):
    """人物弧光类型"""
    POSITIVE = "positive"    # 正向弧光（成长）
    NEGATIVE = "negative"    # 负向弧光（堕落）
    FLAT = "flat"            # 平坦弧光（坚守）
    CIRCULAR = "circular"    # 圆形弧光（回归）


class CharacterArc(BaseModel):
    """人物弧光"""
    character_name: str = Field(..., description="角色名称")
    arc_type: ArcType = Field(..., description="弧光类型")
    initial_state: str = Field(..., description="初始状态")
    final_state: str = Field(..., description="最终状态")
    transformation_points: List[str] = Field(default_factory=list, description="转变节点")
    catalyst_events: List[str] = Field(default_factory=list, description="触发事件")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "character_name": self.character_name,
            "arc_type": self.arc_type.value,
            "initial_state": self.initial_state,
            "final_state": self.final_state,
            "transformation_points": self.transformation_points,
            "catalyst_events": self.catalyst_events
        }


class TimelineEvent(BaseModel):
    """时间线事件"""
    event_name: str = Field(..., description="事件名称")
    chapter: int = Field(..., description="所在章节")
    time_marker: Optional[str] = Field(None, description="时间标记")
    related_characters: List[str] = Field(default_factory=list, description="相关人物")
    related_storylines: List[str] = Field(default_factory=list, description="相关故事线")
    importance: int = Field(5, description="重要程度 1-10")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_name": self.event_name,
            "chapter": self.chapter,
            "time_marker": self.time_marker,
            "related_characters": self.related_characters,
            "related_storylines": self.related_storylines,
            "importance": self.importance
        }


class POVStructure(str, Enum):
    """视角结构"""
    FIRST_PERSON = "first_person"                       # 第一人称
    THIRD_PERSON_LIMITED = "third_limited"              # 第三人称有限
    THIRD_PERSON_OMNISCIENT = "third_omniscient"        # 第三人称全知
    MULTIPLE_POV = "multiple_pov"                       # 多视角轮换


class POVAnalysis(BaseModel):
    """视角分析结果"""
    pov_type: POVStructure = Field(..., description="视角类型")
    pov_characters: List[str] = Field(default_factory=list, description="视角人物")
    pov_changes: List[Dict[str, Any]] = Field(default_factory=list, description="视角切换点")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "pov_type": self.pov_type.value,
            "pov_characters": self.pov_characters,
            "pov_changes": self.pov_changes
        }


# ============================================================================
# 章节级分析中间结果
# ============================================================================

@dataclass
class ChapterAnalysis:
    """
    章节分析结果（第一层压缩）
    
    用于存储单个章节的分析结果，
    作为第二层分组分析的输入。
    """
    chapter_id: int                                          # 章节编号
    chapter_title: str = ""                                  # 章节标题
    summary: str = ""                                        # 300-500字摘要
    key_events: List[str] = field(default_factory=list)      # 关键事件列表
    characters_present: List[str] = field(default_factory=list)  # 出场人物
    emotional_tone: str = ""                                 # 情感基调
    tension_level: int = 5                                   # 紧张度 1-10
    time_markers: List[str] = field(default_factory=list)    # 时间标记
    location: str = ""                                       # 主要场景
    cliffhanger: bool = False                                # 是否有悬念
    potential_plot_points: List[str] = field(default_factory=list)  # 可能的情节节点
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "chapter_id": self.chapter_id,
            "chapter_title": self.chapter_title,
            "summary": self.summary,
            "key_events": self.key_events,
            "characters_present": self.characters_present,
            "emotional_tone": self.emotional_tone,
            "tension_level": self.tension_level,
            "time_markers": self.time_markers,
            "location": self.location,
            "cliffhanger": self.cliffhanger,
            "potential_plot_points": self.potential_plot_points
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ChapterAnalysis":
        return cls(
            chapter_id=data.get("chapter_id", 0),
            chapter_title=data.get("chapter_title", ""),
            summary=data.get("summary", ""),
            key_events=data.get("key_events", []),
            characters_present=data.get("characters_present", []),
            emotional_tone=data.get("emotional_tone", ""),
            tension_level=data.get("tension_level", 5),
            time_markers=data.get("time_markers", []),
            location=data.get("location", ""),
            cliffhanger=data.get("cliffhanger", False),
            potential_plot_points=data.get("potential_plot_points", [])
        )


@dataclass
class BatchNarrativeAnalysis:
    """
    分组分析结果（第二层）
    
    用于存储一组章节的叙事分析，
    作为第三层全局合成的输入。
    """
    group_id: int                                           # 组编号
    chapter_range: List[int] = field(default_factory=list)  # [start, end]
    group_summary: str = ""                                 # 组摘要
    local_act_guess: str = ""                               # 猜测属于哪一幕
    storyline_segments: List[Dict] = field(default_factory=list)  # 故事线片段
    key_plot_points: List[Dict] = field(default_factory=list)     # 可能的情节节点
    character_development: List[Dict] = field(default_factory=list)  # 人物发展
    tension_curve: List[int] = field(default_factory=list)  # 紧张度曲线
    conflicts_identified: List[Dict] = field(default_factory=list)  # 识别的冲突
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "group_id": self.group_id,
            "chapter_range": self.chapter_range,
            "group_summary": self.group_summary,
            "local_act_guess": self.local_act_guess,
            "storyline_segments": self.storyline_segments,
            "key_plot_points": self.key_plot_points,
            "character_development": self.character_development,
            "tension_curve": self.tension_curve,
            "conflicts_identified": self.conflicts_identified
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BatchNarrativeAnalysis":
        return cls(
            group_id=data.get("group_id", 0),
            chapter_range=data.get("chapter_range", []),
            group_summary=data.get("group_summary", ""),
            local_act_guess=data.get("local_act_guess", ""),
            storyline_segments=data.get("storyline_segments", []),
            key_plot_points=data.get("key_plot_points", []),
            character_development=data.get("character_development", []),
            tension_curve=data.get("tension_curve", []),
            conflicts_identified=data.get("conflicts_identified", [])
        )


# ============================================================================
# 综合输出模型
# ============================================================================

class NarrativeStructure(BaseModel):
    """
    叙事结构 - 综合输出模型
    合并情节分析和故事线分析的结果
    """
    # ====== 情节分析结果 ======
    acts: List[Act] = Field(default_factory=list, description="幕结构")
    conflicts: List[Conflict] = Field(default_factory=list, description="冲突列表")
    plot_points: List[PlotPoint] = Field(default_factory=list, description="情节节点")
    climax: Optional[str] = Field(None, description="高潮描述")
    resolution: Optional[str] = Field(None, description="结局描述")
    
    # ====== 故事线分析结果 ======
    main_storyline: Optional[Storyline] = Field(None, description="主故事线")
    sub_storylines: List[Storyline] = Field(default_factory=list, description="支线列表")
    character_arcs: List[CharacterArc] = Field(default_factory=list, description="人物弧光")
    timeline: List[TimelineEvent] = Field(default_factory=list, description="时间线")
    pov_structure: POVStructure = Field(POVStructure.THIRD_PERSON_LIMITED, description="视角结构")
    
    # ====== 元数据 ======
    total_chapters_analyzed: int = Field(0, description="分析的章节数")
    analysis_notes: List[str] = Field(default_factory=list, description="分析备注")
    narrative_pace: str = Field("", description="叙事节奏评估")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "acts": [act.to_dict() for act in self.acts],
            "conflicts": [c.to_dict() for c in self.conflicts],
            "plot_points": [pp.to_dict() for pp in self.plot_points],
            "climax": self.climax,
            "resolution": self.resolution,
            "main_storyline": self.main_storyline.to_dict() if self.main_storyline else None,
            "sub_storylines": [sl.to_dict() for sl in self.sub_storylines],
            "character_arcs": [ca.to_dict() for ca in self.character_arcs],
            "timeline": [te.to_dict() for te in self.timeline],
            "pov_structure": self.pov_structure.value,
            "total_chapters_analyzed": self.total_chapters_analyzed,
            "analysis_notes": self.analysis_notes,
            "narrative_pace": self.narrative_pace
        }


# ============================================================================
# 状态管理
# ============================================================================

@dataclass
class NarrativeState:
    """叙事分析状态"""
    # 输入信息
    chapters_dir: Optional[str] = None
    chapter_count: int = 0
    
    # 分析配置
    chapters_per_group: int = 10
    num_groups: int = 0
    
    # 第一层结果
    chapter_analyses: List[ChapterAnalysis] = field(default_factory=list)
    
    # 第二层结果
    group_analyses: List[BatchNarrativeAnalysis] = field(default_factory=list)
    
    # 最终结果
    narrative_structure: Optional[NarrativeStructure] = None
    
    # 处理进度
    processed_chapters: int = 0
    processed_groups: int = 0
    current_layer: int = 0  # 0=未开始, 1=章节分析, 2=分组分析, 3=全局合成
    
    # 人物数据（来自 CharacterAgent）
    characters: List[Dict[str, Any]] = field(default_factory=list)
    
    # 处理日志
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    # 输出
    output_file: Optional[str] = None
    
    def add_chapter_analysis(self, analysis: ChapterAnalysis):
        """添加章节分析结果"""
        # 检查是否已存在
        for i, ca in enumerate(self.chapter_analyses):
            if ca.chapter_id == analysis.chapter_id:
                self.chapter_analyses[i] = analysis
                return
        self.chapter_analyses.append(analysis)
        self.chapter_analyses.sort(key=lambda x: x.chapter_id)
        self.processed_chapters = len(self.chapter_analyses)
    
    def add_group_analysis(self, analysis: BatchNarrativeAnalysis):
        """添加分组分析结果"""
        for i, ga in enumerate(self.group_analyses):
            if ga.group_id == analysis.group_id:
                self.group_analyses[i] = analysis
                return
        self.group_analyses.append(analysis)
        self.group_analyses.sort(key=lambda x: x.group_id)
        self.processed_groups = len(self.group_analyses)
    
    def get_chapter_analysis(self, chapter_id: int) -> Optional[ChapterAnalysis]:
        """获取指定章节的分析"""
        for ca in self.chapter_analyses:
            if ca.chapter_id == chapter_id:
                return ca
        return None
    
    def get_group_analyses_for_chapter(self, chapter_id: int) -> Optional[BatchNarrativeAnalysis]:
        """获取包含指定章节的分组分析"""
        for ga in self.group_analyses:
            if ga.chapter_range and ga.chapter_range[0] <= chapter_id <= ga.chapter_range[1]:
                return ga
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "chapters_dir": self.chapters_dir,
            "chapter_count": self.chapter_count,
            "chapters_per_group": self.chapters_per_group,
            "num_groups": self.num_groups,
            "chapter_analyses": [ca.to_dict() for ca in self.chapter_analyses],
            "group_analyses": [ga.to_dict() for ga in self.group_analyses],
            "narrative_structure": self.narrative_structure.to_dict() if self.narrative_structure else None,
            "processed_chapters": self.processed_chapters,
            "processed_groups": self.processed_groups,
            "current_layer": self.current_layer,
            "characters_count": len(self.characters),
            "output_file": self.output_file,
            "messages": self.messages[-10:],  # 只保留最近10条
            "errors": self.errors
        }
    
    def get_summary(self) -> Dict[str, Any]:
        """获取摘要信息"""
        summary = {
            "chapter_count": self.chapter_count,
            "chapters_per_group": self.chapters_per_group,
            "num_groups": self.num_groups,
            "processed_chapters": self.processed_chapters,
            "processed_groups": self.processed_groups,
            "current_layer": self.current_layer,
            "layer_names": {0: "未开始", 1: "章节分析", 2: "分组分析", 3: "全局合成"},
            "has_result": self.narrative_structure is not None
        }
        
        if self.narrative_structure:
            summary["result"] = {
                "acts_count": len(self.narrative_structure.acts),
                "conflicts_count": len(self.narrative_structure.conflicts),
                "plot_points_count": len(self.narrative_structure.plot_points),
                "storylines_count": len(self.narrative_structure.sub_storylines) + (1 if self.narrative_structure.main_storyline else 0),
                "character_arcs_count": len(self.narrative_structure.character_arcs),
                "timeline_events_count": len(self.narrative_structure.timeline)
            }
        
        return summary
    
    def reset(self):
        """重置状态"""
        self.chapters_dir = None
        self.chapter_count = 0
        self.chapters_per_group = 10
        self.num_groups = 0
        self.chapter_analyses = []
        self.group_analyses = []
        self.narrative_structure = None
        self.processed_chapters = 0
        self.processed_groups = 0
        self.current_layer = 0
        self.characters = []
        self.messages = []
        self.errors = []
        self.output_file = None

