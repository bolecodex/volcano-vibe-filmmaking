"""
📝 剧本编剧Agent 数据模型定义

定义剧本创作所需的数据结构：
- ScreenplayConfig: 用户配置
- ProcessingStrategy: 处理策略枚举
- BatchMode: 分批模式枚举
- Scene: 场景数据
- Dialogue: 对白数据
- Episode: 单集数据
- ScreenplayData: 完整剧本数据
- ScreenplayState: 处理状态
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime


class ProcessingStrategy(Enum):
    """处理策略"""
    COMPRESSED = "compressed"   # 高度压缩模式
    STANDARD = "standard"       # 标准处理模式
    EXPANDED = "expanded"       # 扩展处理模式


class BatchMode(Enum):
    """分批处理模式"""
    SINGLE_PASS = "single_pass"       # 单次处理
    SIMPLE_BATCH = "simple_batch"     # 简单分批
    HIERARCHICAL = "hierarchical"     # 层级摘要+分批


class AdaptationStyle(Enum):
    """改编风格"""
    FAITHFUL = "faithful"       # 忠实原著
    CONDENSED = "condensed"     # 压缩改编
    EXPANDED = "expanded"       # 扩展改编
    REIMAGINED = "reimagined"   # 重新诠释


class ToneStyle(Enum):
    """整体基调"""
    FAITHFUL_TO_SOURCE = "faithful_to_source"  # 忠于原著基调
    DARKER = "darker"                           # 更黑暗/严肃
    LIGHTER = "lighter"                         # 更轻松/幽默
    BALANCED = "balanced"                       # 平衡处理


class PacingPreference(Enum):
    """节奏偏好"""
    FAST = "fast"           # 快节奏
    MODERATE = "moderate"   # 中等节奏
    SLOW = "slow"           # 慢节奏


class SceneImportance(Enum):
    """场景重要性"""
    KEY = "key"                 # 关键场景
    SUPPORTING = "supporting"  # 支撑场景
    TRANSITIONAL = "transitional"  # 过渡场景


class ScenePacing(Enum):
    """场景节奏"""
    SLOW = "slow"
    MEDIUM = "medium"
    FAST = "fast"


class TransitionType(Enum):
    """转场类型"""
    CUT_TO = "CUT TO:"
    DISSOLVE_TO = "DISSOLVE TO:"
    FADE_IN = "FADE IN:"
    FADE_OUT = "FADE OUT:"
    FADE_TO_BLACK = "FADE TO BLACK:"
    SMASH_CUT_TO = "SMASH CUT TO:"
    MATCH_CUT_TO = "MATCH CUT TO:"
    JUMP_CUT = "JUMP CUT:"
    TIME_CUT = "TIME CUT:"
    INTERCUT = "INTERCUT:"


class DialogueExtension(Enum):
    """对白扩展类型"""
    NONE = ""
    VOICE_OVER = "V.O."      # 画外音/内心独白
    OFF_SCREEN = "O.S."       # 画外
    CONTINUED = "CONT'D"      # 续接
    PRELAP = "PRELAP"         # 声音先行
    ECHO = "ECHO"             # 回声


@dataclass
class ScreenplayConfig:
    """
    用户配置参数
    
    用户在启动剧本创作前可以指定的配置参数
    """
    # 基础配置
    target_episodes: int = 12                    # 目标集数
    episode_duration: int = 24                   # 单集时长(分钟)
    season_structure: str = "single"             # 季度结构: single/multi/movie
    
    # 改编风格
    adaptation_style: str = "condensed"          # 改编风格
    tone: str = "faithful_to_source"             # 整体基调
    pacing_preference: str = "moderate"          # 节奏偏好
    
    # 改编重点
    focus_areas: List[str] = field(default_factory=lambda: ["plot"])  # 重点强调
    de_emphasis_areas: List[str] = field(default_factory=list)        # 弱化方面
    
    # 角色配置
    main_characters: List[str] = field(default_factory=list)          # 指定主角
    focus_characters: List[str] = field(default_factory=list)         # 重点刻画
    reduce_characters: List[str] = field(default_factory=list)        # 减少戏份
    
    # 特殊要求
    must_include_scenes: List[str] = field(default_factory=list)      # 必须保留
    must_exclude_content: List[str] = field(default_factory=list)     # 必须删除
    age_rating: str = "teen"                                          # 年龄分级
    custom_notes: str = ""                                            # 自定义备注
    
    # 技术配置
    parallel_processing: bool = True             # 是否并行处理
    include_camera_notes: bool = True            # 是否包含镜头建议
    include_music_notes: bool = True             # 是否包含配乐建议
    output_format: List[str] = field(default_factory=lambda: ["json"])
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "target_episodes": self.target_episodes,
            "episode_duration": self.episode_duration,
            "season_structure": self.season_structure,
            "adaptation_style": self.adaptation_style,
            "tone": self.tone,
            "pacing_preference": self.pacing_preference,
            "focus_areas": self.focus_areas,
            "de_emphasis_areas": self.de_emphasis_areas,
            "main_characters": self.main_characters,
            "focus_characters": self.focus_characters,
            "reduce_characters": self.reduce_characters,
            "must_include_scenes": self.must_include_scenes,
            "must_exclude_content": self.must_exclude_content,
            "age_rating": self.age_rating,
            "custom_notes": self.custom_notes,
            "parallel_processing": self.parallel_processing,
            "include_camera_notes": self.include_camera_notes,
            "include_music_notes": self.include_music_notes,
            "output_format": self.output_format,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ScreenplayConfig":
        return cls(
            target_episodes=data.get("target_episodes", 12),
            episode_duration=data.get("episode_duration", 24),
            season_structure=data.get("season_structure", "single"),
            adaptation_style=data.get("adaptation_style", "condensed"),
            tone=data.get("tone", "faithful_to_source"),
            pacing_preference=data.get("pacing_preference", "moderate"),
            focus_areas=data.get("focus_areas", ["plot"]),
            de_emphasis_areas=data.get("de_emphasis_areas", []),
            main_characters=data.get("main_characters", []),
            focus_characters=data.get("focus_characters", []),
            reduce_characters=data.get("reduce_characters", []),
            must_include_scenes=data.get("must_include_scenes", []),
            must_exclude_content=data.get("must_exclude_content", []),
            age_rating=data.get("age_rating", "teen"),
            custom_notes=data.get("custom_notes", ""),
            parallel_processing=data.get("parallel_processing", True),
            include_camera_notes=data.get("include_camera_notes", True),
            include_music_notes=data.get("include_music_notes", True),
            output_format=data.get("output_format", ["json"]),
        )


@dataclass
class ContextManagementConfig:
    """上下文管理配置"""
    # 基础参数
    context_limit: int = 128000                  # 模型上下文限制 (tokens)
    safety_margin: float = 0.7                   # 安全使用比例
    reserve_for_output: int = 20000              # 预留输出空间
    
    # 分批参数
    min_batch_size: int = 5                      # 最小批次章节数
    max_batch_size: int = 15                     # 最大批次章节数
    overlap_chapters: int = 2                    # 批次重叠章节数
    prefer_arc_boundary: bool = True             # 优先在故事弧边界切分
    
    # 摘要参数
    chapter_summary_length: int = 800            # 章节摘要字数
    arc_summary_length: int = 1500               # 故事弧摘要字数
    global_summary_length: int = 4000            # 全局摘要字数
    
    # 窗口参数
    prev_context_budget: int = 10000             # 前序上下文token预算
    next_preview_budget: int = 5000              # 后序预览token预算
    current_batch_budget: int = 50000            # 当前批次token预算
    
    @property
    def effective_limit(self) -> int:
        return int(self.context_limit * self.safety_margin)


@dataclass
class SceneHeading:
    """场景标题"""
    int_ext: str                    # "INT" / "EXT" / "INT./EXT."
    location: str                   # 地点名称
    sub_location: str = ""          # 子地点 (可选)
    time: str = "日"                # 时间 "日/夜/黄昏/连续"
    
    def to_string(self) -> str:
        loc = self.location
        if self.sub_location:
            loc = f"{self.location}·{self.sub_location}"
        return f"{self.int_ext}. {loc} - {self.time}"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "int_ext": self.int_ext,
            "location": self.location,
            "sub_location": self.sub_location,
            "time": self.time,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SceneHeading":
        return cls(
            int_ext=data.get("int_ext", "INT"),
            location=data.get("location", ""),
            sub_location=data.get("sub_location", ""),
            time=data.get("time", "日"),
        )


@dataclass
class Dialogue:
    """对白数据"""
    character: str                           # 角色名
    line: str                                # 台词内容
    parenthetical: str = ""                  # 表演指示
    extension: str = ""                      # V.O./O.S./CONT'D
    emotion_tag: str = ""                    # 情感标签
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "character": self.character,
            "line": self.line,
            "parenthetical": self.parenthetical,
            "extension": self.extension,
            "emotion_tag": self.emotion_tag,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Dialogue":
        return cls(
            character=data.get("character", ""),
            line=data.get("line", ""),
            parenthetical=data.get("parenthetical", ""),
            extension=data.get("extension", ""),
            emotion_tag=data.get("emotion_tag", ""),
        )


@dataclass
class TechnicalNotes:
    """技术备注"""
    camera_suggestions: List[str] = field(default_factory=list)  # 镜头建议
    sound_notes: str = ""                                         # 音效备注
    music_notes: str = ""                                         # 配乐备注
    vfx_notes: str = ""                                           # 特效备注
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "camera_suggestions": self.camera_suggestions,
            "sound_notes": self.sound_notes,
            "music_notes": self.music_notes,
            "vfx_notes": self.vfx_notes,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TechnicalNotes":
        return cls(
            camera_suggestions=data.get("camera_suggestions", []),
            sound_notes=data.get("sound_notes", ""),
            music_notes=data.get("music_notes", ""),
            vfx_notes=data.get("vfx_notes", ""),
        )


@dataclass
class SourceReference:
    """来源引用"""
    chapter_id: int                          # 来源章节
    position_in_chapter: str = "middle"      # "early/middle/late"
    adaptation_type: str = "direct"          # "direct/condensed/expanded/original"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "chapter_id": self.chapter_id,
            "position_in_chapter": self.position_in_chapter,
            "adaptation_type": self.adaptation_type,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SourceReference":
        return cls(
            chapter_id=data.get("chapter_id", 0),
            position_in_chapter=data.get("position_in_chapter", "middle"),
            adaptation_type=data.get("adaptation_type", "direct"),
        )


@dataclass
class Scene:
    """场景数据"""
    scene_number: int                                # 场景号(集内)
    global_scene_number: int                         # 全局场景号
    
    heading: SceneHeading                            # 场景标题
    description: str                                 # 场景描述(环境/氛围)
    characters_present: List[str] = field(default_factory=list)  # 在场角色
    
    action_lines: List[str] = field(default_factory=list)        # 动作描写列表
    dialogues: List[Dialogue] = field(default_factory=list)      # 对白列表
    
    technical_notes: Optional[TechnicalNotes] = None             # 技术备注
    source_reference: Optional[SourceReference] = None           # 来源引用
    
    estimated_duration: float = 1.0                  # 预估时长(分钟)
    pacing: str = "medium"                           # 节奏 "slow/medium/fast"
    importance: str = "supporting"                   # 重要性 "key/supporting/transitional"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_number": self.scene_number,
            "global_scene_number": self.global_scene_number,
            "heading": self.heading.to_dict(),
            "description": self.description,
            "characters_present": self.characters_present,
            "action_lines": self.action_lines,
            "dialogues": [d.to_dict() for d in self.dialogues],
            "technical_notes": self.technical_notes.to_dict() if self.technical_notes else None,
            "source_reference": self.source_reference.to_dict() if self.source_reference else None,
            "estimated_duration": self.estimated_duration,
            "pacing": self.pacing,
            "importance": self.importance,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Scene":
        return cls(
            scene_number=data.get("scene_number", 0),
            global_scene_number=data.get("global_scene_number", 0),
            heading=SceneHeading.from_dict(data.get("heading", {})),
            description=data.get("description", ""),
            characters_present=data.get("characters_present", []),
            action_lines=data.get("action_lines", []),
            dialogues=[Dialogue.from_dict(d) for d in data.get("dialogues", [])],
            technical_notes=TechnicalNotes.from_dict(data["technical_notes"]) if data.get("technical_notes") else None,
            source_reference=SourceReference.from_dict(data["source_reference"]) if data.get("source_reference") else None,
            estimated_duration=data.get("estimated_duration", 1.0),
            pacing=data.get("pacing", "medium"),
            importance=data.get("importance", "supporting"),
        )


@dataclass
class Transition:
    """转场"""
    after_scene: int                         # 在哪个场景后
    type: str = "CUT TO:"                    # 转场类型
    note: str = ""                           # 转场说明
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "after_scene": self.after_scene,
            "type": self.type,
            "note": self.note,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Transition":
        return cls(
            after_scene=data.get("after_scene", 0),
            type=data.get("type", "CUT TO:"),
            note=data.get("note", ""),
        )


@dataclass
class EpisodeStructure:
    """集结构"""
    cold_open_scene: Optional[int] = None            # 冷开场场景ID
    op_position: int = 0                             # OP插入位置(场景序号后)
    a_part_scenes: List[int] = field(default_factory=list)   # A Part场景ID列表
    eyecatch_position: int = 0                       # 眼卡位置
    b_part_scenes: List[int] = field(default_factory=list)   # B Part场景ID列表
    ed_position: int = 0                             # ED插入位置
    preview_scenes: List[int] = field(default_factory=list)  # 预告使用的场景
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "cold_open_scene": self.cold_open_scene,
            "op_position": self.op_position,
            "a_part_scenes": self.a_part_scenes,
            "eyecatch_position": self.eyecatch_position,
            "b_part_scenes": self.b_part_scenes,
            "ed_position": self.ed_position,
            "preview_scenes": self.preview_scenes,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EpisodeStructure":
        return cls(
            cold_open_scene=data.get("cold_open_scene"),
            op_position=data.get("op_position", 0),
            a_part_scenes=data.get("a_part_scenes", []),
            eyecatch_position=data.get("eyecatch_position", 0),
            b_part_scenes=data.get("b_part_scenes", []),
            ed_position=data.get("ed_position", 0),
            preview_scenes=data.get("preview_scenes", []),
        )


@dataclass
class EpisodeStats:
    """集统计"""
    scene_count: int = 0
    dialogue_count: int = 0
    total_dialogue_chars: int = 0
    estimated_duration: float = 0
    character_appearances: Dict[str, int] = field(default_factory=dict)
    locations_used: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "scene_count": self.scene_count,
            "dialogue_count": self.dialogue_count,
            "total_dialogue_chars": self.total_dialogue_chars,
            "estimated_duration": self.estimated_duration,
            "character_appearances": self.character_appearances,
            "locations_used": self.locations_used,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EpisodeStats":
        return cls(
            scene_count=data.get("scene_count", 0),
            dialogue_count=data.get("dialogue_count", 0),
            total_dialogue_chars=data.get("total_dialogue_chars", 0),
            estimated_duration=data.get("estimated_duration", 0),
            character_appearances=data.get("character_appearances", {}),
            locations_used=data.get("locations_used", []),
        )


@dataclass
class EndHook:
    """集末悬念"""
    type: str                   # 悬念类型: crisis/revelation/choice/twist
    description: str            # 悬念描述
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type,
            "description": self.description,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EndHook":
        return cls(
            type=data.get("type", ""),
            description=data.get("description", ""),
        )


@dataclass
class Episode:
    """单集数据"""
    episode_number: int                              # 集数
    title: str                                       # 集标题
    summary: str                                     # 集概要
    chapter_coverage: List[int] = field(default_factory=list)  # 覆盖的原著章节
    
    structure: EpisodeStructure = field(default_factory=EpisodeStructure)
    scenes: List[Scene] = field(default_factory=list)
    transitions: List[Transition] = field(default_factory=list)
    episode_stats: EpisodeStats = field(default_factory=EpisodeStats)
    end_hook: Optional[EndHook] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "episode_number": self.episode_number,
            "title": self.title,
            "summary": self.summary,
            "chapter_coverage": self.chapter_coverage,
            "structure": self.structure.to_dict(),
            "scenes": [s.to_dict() for s in self.scenes],
            "transitions": [t.to_dict() for t in self.transitions],
            "episode_stats": self.episode_stats.to_dict(),
            "end_hook": self.end_hook.to_dict() if self.end_hook else None,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Episode":
        return cls(
            episode_number=data.get("episode_number", 0),
            title=data.get("title", ""),
            summary=data.get("summary", ""),
            chapter_coverage=data.get("chapter_coverage", []),
            structure=EpisodeStructure.from_dict(data.get("structure", {})),
            scenes=[Scene.from_dict(s) for s in data.get("scenes", [])],
            transitions=[Transition.from_dict(t) for t in data.get("transitions", [])],
            episode_stats=EpisodeStats.from_dict(data.get("episode_stats", {})),
            end_hook=EndHook.from_dict(data["end_hook"]) if data.get("end_hook") else None,
        )


@dataclass
class ScreenplayMeta:
    """剧本元信息"""
    title: str                                       # 剧本标题
    original_work: str                               # 原著名称
    genre: str = ""                                  # 类型
    target_episodes: int = 12                        # 目标集数
    episode_duration: int = 24                       # 单集时长
    total_scenes: int = 0                            # 总场景数
    total_estimated_duration: int = 0                # 总预估时长
    adaptation_style: str = ""                       # 改编风格
    generation_date: str = ""                        # 生成日期
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "original_work": self.original_work,
            "genre": self.genre,
            "target_episodes": self.target_episodes,
            "episode_duration": self.episode_duration,
            "total_scenes": self.total_scenes,
            "total_estimated_duration": self.total_estimated_duration,
            "adaptation_style": self.adaptation_style,
            "generation_date": self.generation_date,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ScreenplayMeta":
        return cls(
            title=data.get("title", ""),
            original_work=data.get("original_work", ""),
            genre=data.get("genre", ""),
            target_episodes=data.get("target_episodes", 12),
            episode_duration=data.get("episode_duration", 24),
            total_scenes=data.get("total_scenes", 0),
            total_estimated_duration=data.get("total_estimated_duration", 0),
            adaptation_style=data.get("adaptation_style", ""),
            generation_date=data.get("generation_date", ""),
        )


@dataclass
class AdaptationNote:
    """改编记录"""
    chapter_id: int
    decision: str                            # 改编决策
    reason: str                              # 原因
    type: str                                # "merge/split/expand/cut/add"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "chapter_id": self.chapter_id,
            "decision": self.decision,
            "reason": self.reason,
            "type": self.type,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AdaptationNote":
        return cls(
            chapter_id=data.get("chapter_id", 0),
            decision=data.get("decision", ""),
            reason=data.get("reason", ""),
            type=data.get("type", ""),
        )


@dataclass
class CharacterInScreenplay:
    """角色剧本信息"""
    name: str
    total_scenes: int = 0
    total_dialogues: int = 0
    first_appearance_episode: int = 0
    key_moments: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "total_scenes": self.total_scenes,
            "total_dialogues": self.total_dialogues,
            "first_appearance_episode": self.first_appearance_episode,
            "key_moments": self.key_moments,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CharacterInScreenplay":
        return cls(
            name=data.get("name", ""),
            total_scenes=data.get("total_scenes", 0),
            total_dialogues=data.get("total_dialogues", 0),
            first_appearance_episode=data.get("first_appearance_episode", 0),
            key_moments=data.get("key_moments", []),
        )


@dataclass
class LocationInfo:
    """地点信息"""
    name: str
    scene_count: int = 0
    worldbuilding_ref: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "scene_count": self.scene_count,
            "worldbuilding_ref": self.worldbuilding_ref,
        }


@dataclass
class ChapterSceneData:
    """章节级场景提取数据"""
    chapter_index: int
    scenes: List[Scene] = field(default_factory=list)
    summary: str = ""
    key_events: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "chapter_index": self.chapter_index,
            "scenes": [s.to_dict() for s in self.scenes],
            "summary": self.summary,
            "key_events": self.key_events,
        }


@dataclass
class ProcessingBatch:
    """处理批次"""
    batch_index: int
    chapter_range: List[int]                 # 章节范围 [start, end]
    chapter_indices: List[int] = field(default_factory=list)
    is_processed: bool = False
    scenes_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "batch_index": self.batch_index,
            "chapter_range": self.chapter_range,
            "chapter_indices": self.chapter_indices,
            "is_processed": self.is_processed,
            "scenes_count": self.scenes_count,
        }


@dataclass
class ScreenplayState:
    """剧本创作状态"""
    # 配置
    config: Optional[ScreenplayConfig] = None
    strategy: Optional[ProcessingStrategy] = None
    batch_mode: Optional[BatchMode] = None
    
    # 输入信息
    chapters_dir: Optional[str] = None
    chapter_count: int = 0
    total_chars: int = 0
    
    # 处理进度
    current_layer: int = 0                   # 0=未开始, 1=章节转换, 2=全局优化, 3=集数划分, 4=输出
    processed_chapters: List[int] = field(default_factory=list)
    processing_batches: List[ProcessingBatch] = field(default_factory=list)
    
    # 中间结果
    chapter_scenes: Dict[int, ChapterSceneData] = field(default_factory=dict)
    chapter_summaries: Dict[int, str] = field(default_factory=dict)
    arc_summaries: List[Dict[str, Any]] = field(default_factory=list)
    global_summary: str = ""
    
    # 输出结果
    optimized_scenes: List[Scene] = field(default_factory=list)
    episodes: List[Episode] = field(default_factory=list)
    adaptation_log: List[AdaptationNote] = field(default_factory=list)
    characters_in_screenplay: Dict[str, CharacterInScreenplay] = field(default_factory=dict)
    locations_used: List[LocationInfo] = field(default_factory=list)
    
    # 输出文件
    output_files: List[str] = field(default_factory=list)
    
    # 日志
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    def get_compression_ratio(self) -> float:
        """计算压缩比"""
        if not self.config or self.config.target_episodes == 0:
            return 1.0
        return self.chapter_count / self.config.target_episodes
    
    def get_minutes_per_chapter(self) -> float:
        """计算每章可用分钟数"""
        if self.chapter_count == 0:
            return 0
        total_minutes = (self.config.target_episodes if self.config else 12) * \
                       (self.config.episode_duration if self.config else 24)
        return total_minutes / self.chapter_count
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "config": self.config.to_dict() if self.config else None,
            "strategy": self.strategy.value if self.strategy else None,
            "batch_mode": self.batch_mode.value if self.batch_mode else None,
            "chapters_dir": self.chapters_dir,
            "chapter_count": self.chapter_count,
            "total_chars": self.total_chars,
            "current_layer": self.current_layer,
            "processed_chapters": self.processed_chapters,
            "processing_batches": [b.to_dict() for b in self.processing_batches],
            "chapter_scenes_count": len(self.chapter_scenes),
            "optimized_scenes_count": len(self.optimized_scenes),
            "episodes_count": len(self.episodes),
            "output_files": self.output_files,
            "messages": self.messages[-20:],  # 只保留最近20条
            "errors": self.errors,
        }
    
    def get_summary(self) -> Dict[str, Any]:
        """获取摘要信息"""
        total_scenes = sum(len(cd.scenes) for cd in self.chapter_scenes.values())
        total_dialogues = sum(
            len(s.dialogues) 
            for cd in self.chapter_scenes.values() 
            for s in cd.scenes
        )
        
        return {
            "chapter_count": self.chapter_count,
            "processed_chapters": len(self.processed_chapters),
            "strategy": self.strategy.value if self.strategy else None,
            "batch_mode": self.batch_mode.value if self.batch_mode else None,
            "compression_ratio": round(self.get_compression_ratio(), 2),
            "total_scenes_extracted": total_scenes,
            "total_dialogues": total_dialogues,
            "episodes_generated": len(self.episodes),
            "current_layer": self.current_layer,
        }
    
    def reset(self):
        """重置状态"""
        self.config = None
        self.strategy = None
        self.batch_mode = None
        self.chapters_dir = None
        self.chapter_count = 0
        self.total_chars = 0
        self.current_layer = 0
        self.processed_chapters = []
        self.processing_batches = []
        self.chapter_scenes = {}
        self.chapter_summaries = {}
        self.arc_summaries = []
        self.global_summary = ""
        self.optimized_scenes = []
        self.episodes = []
        self.adaptation_log = []
        self.characters_in_screenplay = {}
        self.locations_used = []
        self.output_files = []
        self.messages = []
        self.errors = []


@dataclass
class ScreenplayData:
    """完整剧本数据"""
    meta: ScreenplayMeta
    user_config: ScreenplayConfig
    episodes: List[Episode] = field(default_factory=list)
    characters_in_screenplay: Dict[str, CharacterInScreenplay] = field(default_factory=dict)
    locations_used: List[LocationInfo] = field(default_factory=list)
    adaptation_log: List[AdaptationNote] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "meta": self.meta.to_dict(),
            "user_config": self.user_config.to_dict(),
            "episodes": [ep.to_dict() for ep in self.episodes],
            "characters_in_screenplay": {
                name: char.to_dict() 
                for name, char in self.characters_in_screenplay.items()
            },
            "locations_used": [loc.to_dict() for loc in self.locations_used],
            "adaptation_log": [note.to_dict() for note in self.adaptation_log],
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ScreenplayData":
        return cls(
            meta=ScreenplayMeta.from_dict(data.get("meta", {})),
            user_config=ScreenplayConfig.from_dict(data.get("user_config", {})),
            episodes=[Episode.from_dict(ep) for ep in data.get("episodes", [])],
            characters_in_screenplay={
                name: CharacterInScreenplay.from_dict(char)
                for name, char in data.get("characters_in_screenplay", {}).items()
            },
            locations_used=[LocationInfo(**loc) for loc in data.get("locations_used", [])],
            adaptation_log=[AdaptationNote.from_dict(note) for note in data.get("adaptation_log", [])],
        )

