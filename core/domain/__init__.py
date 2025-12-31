"""
领域模型模块

提供统一的领域模型定义（单一真相来源）。
所有 agent 和 backend 都应该引用这里的模型。
"""

# 章节相关
from .chapter import (
    InputType,
    ChapterStatus,
    ChapterInfo,
    SplitState,
)

# 角色相关
from .character import (
    CharacterType,
    RelationType,
    SnippetType,
    RawSnippet,
    ChapterCharacter,
    Character,
    Relationship,
    MergeLog,
    FilteredCharacter,
    CharacterState,
    VisualProfile,  # 角色视觉档案
)

# 叙事结构相关
from .narrative import (
    ActType,
    Act,
    ConflictType,
    Conflict,
    PlotPointType,
    PlotPoint,
    StorylineType,
    Storyline,
    ArcType,
    CharacterArc,
    TimelineEvent,
    POVStructure,
    POVAnalysis,
    ChapterAnalysis,
    BatchNarrativeAnalysis,
    NarrativeStructure,
    NarrativeState,
)

# 世界观相关
from .worldbuilding import (
    NovelType,
    WorldType,
    PeriodType,
    RegionType,
    LocationType,
    FactionType,
    ArtifactType as WorldArtifactType,
    CreatureType,
    PowerSystemType,
    HistoricalEvent,
    Era,
    Region,
    Location,
    Geography,
    SocialClass,
    EconomySystem,
    CulturalPractice,
    Society,
    PowerLevel,
    Ability,
    PowerSystem,
    Faction,
    Artifact as WorldArtifact,
    Creature,
    Honorific,
    Term,
    LanguageTerms,
    VisualGuidelines,
    ChapterWorldbuildingClues,
    GroupWorldbuildingData,
    WorldbuildingMeta,
    WorldbuildingData,
    WorldbuildingState,
)

# 剧本相关
from .screenplay import (
    ProcessingStrategy,
    BatchMode,
    AdaptationStyle,
    ToneStyle,
    PacingPreference,
    SceneImportance,
    ScenePacing,
    TransitionType,
    DialogueExtension,
    ScreenplayConfig,
    ContextManagementConfig,
    SceneHeading,
    Dialogue,
    TechnicalNotes,
    SourceReference,
    Scene,
    Transition,
    EpisodeStructure,
    EpisodeStats,
    EndHook,
    Episode,
    ScreenplayMeta,
    AdaptationNote,
    CharacterInScreenplay,
    LocationInfo,
    ChapterSceneData,
    ProcessingBatch,
    ScreenplayState,
    ScreenplayData,
)

# 概要相关
from .summary import (
    ChapterSummary,
    OverallSummary,
    SectionSummary,
    SummaryState,
)

# 分镜相关
from .storyboard import (
    ShotType,
    CameraMovement,
    CameraAngle,
    FrameType,
    StoryboardFrame,
    SceneStoryboard,
    EpisodeStoryboard,
    StoryboardConfig,
    ValidationResult,
    StoryboardState,
)

# 配音相关
from .voice import (
    PitchRange,
    Resonance,
    DialogueType,
    VoiceProfile,
    PerformanceParams,
    DialogueClip,
    VoiceScript,
    VoiceState,
)

# 风格锚点相关
from .style_anchor import (
    StyleAnchor,
    StyleAnchorState,
)

# 亮点分析相关
from .highlight import (
    HighlightType,
    Highlight,
    Synopsis,
    HighlightAnalysis,
    HighlightState,
)

# 实体提取相关
from .entity import (
    EntityType,
    GenderType,
    AgeGroup,
    CharacterEntityType,
    CharacterImages,
    CharacterContext,
    CharacterEntity,
    SceneContext,
    SceneEntity,
    EntityExtractionResult,
    EntityState,
)

# 场景相关
from .scene import (
    Scene as EnvironmentScene,  # 避免与 screenplay.Scene 冲突
    SceneState,
)

__all__ = [
    # Chapter
    "InputType",
    "ChapterStatus",
    "ChapterInfo",
    "SplitState",
    # Character
    "CharacterType",
    "RelationType",
    "SnippetType",
    "RawSnippet",
    "ChapterCharacter",
    "Character",
    "Relationship",
    "MergeLog",
    "FilteredCharacter",
    "CharacterState",
    "VisualProfile",
    # Narrative
    "ActType",
    "Act",
    "ConflictType",
    "Conflict",
    "PlotPointType",
    "PlotPoint",
    "StorylineType",
    "Storyline",
    "ArcType",
    "CharacterArc",
    "TimelineEvent",
    "POVStructure",
    "POVAnalysis",
    "ChapterAnalysis",
    "BatchNarrativeAnalysis",
    "NarrativeStructure",
    "NarrativeState",
    # Worldbuilding
    "NovelType",
    "WorldType",
    "PeriodType",
    "RegionType",
    "LocationType",
    "FactionType",
    "WorldArtifactType",
    "CreatureType",
    "PowerSystemType",
    "HistoricalEvent",
    "Era",
    "Region",
    "Location",
    "Geography",
    "SocialClass",
    "EconomySystem",
    "CulturalPractice",
    "Society",
    "PowerLevel",
    "Ability",
    "PowerSystem",
    "Faction",
    "WorldArtifact",
    "Creature",
    "Honorific",
    "Term",
    "LanguageTerms",
    "VisualGuidelines",
    "ChapterWorldbuildingClues",
    "GroupWorldbuildingData",
    "WorldbuildingMeta",
    "WorldbuildingData",
    "WorldbuildingState",
    # Screenplay
    "ProcessingStrategy",
    "BatchMode",
    "AdaptationStyle",
    "ToneStyle",
    "PacingPreference",
    "SceneImportance",
    "ScenePacing",
    "TransitionType",
    "DialogueExtension",
    "ScreenplayConfig",
    "ContextManagementConfig",
    "SceneHeading",
    "Dialogue",
    "TechnicalNotes",
    "SourceReference",
    "Scene",
    "Transition",
    "EpisodeStructure",
    "EpisodeStats",
    "EndHook",
    "Episode",
    "ScreenplayMeta",
    "AdaptationNote",
    "CharacterInScreenplay",
    "LocationInfo",
    "ChapterSceneData",
    "ProcessingBatch",
    "ScreenplayState",
    "ScreenplayData",
    # Summary
    "ChapterSummary",
    "OverallSummary",
    "SectionSummary",
    "SummaryState",
    # Storyboard
    "ShotType",
    "CameraMovement",
    "CameraAngle",
    "FrameType",
    "StoryboardFrame",
    "SceneStoryboard",
    "EpisodeStoryboard",
    "StoryboardConfig",
    "ValidationResult",
    "StoryboardState",
    # Voice
    "PitchRange",
    "Resonance",
    "DialogueType",
    "VoiceProfile",
    "PerformanceParams",
    "DialogueClip",
    "VoiceScript",
    "VoiceState",
    # Style Anchor
    "StyleAnchor",
    "StyleAnchorState",
    # Highlight
    "HighlightType",
    "Highlight",
    "Synopsis",
    "HighlightAnalysis",
    "HighlightState",
    # Entity
    "EntityType",
    "GenderType",
    "AgeGroup",
    "CharacterEntityType",
    "CharacterImages",
    "CharacterContext",
    "CharacterEntity",
    "SceneContext",
    "SceneEntity",
    "EntityExtractionResult",
    "EntityState",
    # Scene
    "EnvironmentScene",
    "SceneState",
]

