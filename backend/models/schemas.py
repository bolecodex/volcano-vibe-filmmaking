"""
Pydantic 数据模型定义
用于 API 请求/响应验证
"""
from pydantic import BaseModel, Field
from typing import Optional, Dict, List, Any
from datetime import datetime
from enum import Enum


# ============ 枚举类型 ============

class ProjectPhase(str, Enum):
    """项目阶段"""
    INPUT = "input"
    ANALYSIS = "phase1_analysis"
    SCREENPLAY = "phase2_screenplay"
    VISUAL = "phase3_visual"
    COMPLETE = "complete"


# ============ 健康检查 ============

class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str = "ok"
    timestamp: str
    version: str = "1.0.0"
    python_backend: bool = True


# ============ 项目相关 ============

class ProjectCreate(BaseModel):
    """创建项目请求"""
    name: str = Field(..., min_length=1, max_length=100, description="项目名称")
    path: Optional[str] = Field(None, description="项目路径，不指定则自动生成")
    settings: Optional[Dict] = Field(default_factory=dict, description="项目设置")


class ProjectOpen(BaseModel):
    """打开项目请求"""
    path: str = Field(..., description="项目文件夹路径")


class ProjectStatus(BaseModel):
    """项目状态"""
    exists: bool = Field(..., description="路径是否存在")
    has_manifest: bool = Field(..., description="是否有 manifest.json")
    has_source: bool = Field(..., description="是否有源小说")
    phase: Optional[str] = Field(None, description="当前阶段")
    progress: int = Field(0, description="进度百分比")


class ProjectInfo(BaseModel):
    """项目信息"""
    name: str
    path: str
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    current_phase: str = "phase1_analysis"
    source_novel: Optional[str] = None
    artifact_count: int = 0


class ProjectResponse(BaseModel):
    """项目操作响应"""
    success: bool
    message: str
    project: Optional[ProjectInfo] = None
    project_path: Optional[str] = None


class RecentProjectsResponse(BaseModel):
    """最近项目列表响应"""
    projects: List[ProjectInfo]
    total: int


# ============ 文件上传 ============

class UploadResponse(BaseModel):
    """文件上传响应"""
    success: bool
    message: str
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    encoding: Optional[str] = None
    project_path: Optional[str] = None


class SplitChaptersResponse(BaseModel):
    """切割章节响应"""
    success: bool
    message: str
    chapter_count: Optional[int] = None
    output_dir: Optional[str] = None
    review: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


# ============ 章节相关 ============

class ChapterInfo(BaseModel):
    """章节基本信息"""
    index: int = Field(..., description="章节索引（从0开始）")
    title: str = Field(..., description="章节标题")
    char_count: int = Field(..., description="字符数")
    content_preview: Optional[str] = Field(None, description="内容预览")
    status: Optional[str] = Field(None, description="状态")
    issues: Optional[List[str]] = Field(default_factory=list, description="问题列表")


class ChaptersListResponse(BaseModel):
    """章节列表响应"""
    success: bool
    message: str
    total_count: int = Field(0, description="总章节数")
    total_chars: int = Field(0, description="总字符数")
    detected_pattern: Optional[str] = Field(None, description="检测到的章节模式")
    detected_pattern_name: Optional[str] = Field(None, description="章节模式名称")
    chapters: List[ChapterInfo] = Field(default_factory=list, description="章节列表")


class ChapterDetailResponse(BaseModel):
    """章节详情响应"""
    success: bool
    message: str
    chapter: Optional[ChapterInfo] = None
    content: Optional[str] = Field(None, description="章节完整内容")
    file_path: Optional[str] = Field(None, description="文件路径")


class ChapterCreate(BaseModel):
    """创建章节请求"""
    title: str = Field(..., min_length=1, description="章节标题")
    content: str = Field(..., min_length=1, description="章节内容")
    insert_at: Optional[int] = Field(None, description="插入位置（索引），不指定则添加到末尾")


class ChapterUpdate(BaseModel):
    """更新章节请求"""
    title: Optional[str] = Field(None, min_length=1, description="章节标题")
    content: Optional[str] = Field(None, description="章节内容")


class ChapterMerge(BaseModel):
    """合并章节请求"""
    start_index: int = Field(..., ge=0, description="起始章节索引")
    end_index: int = Field(..., ge=0, description="结束章节索引")
    new_title: Optional[str] = Field(None, description="合并后的新标题，不指定则使用第一个章节标题")


class ChapterSplit(BaseModel):
    """拆分章节请求"""
    chapter_index: int = Field(..., ge=0, description="要拆分的章节索引")
    split_positions: List[int] = Field(..., min_length=1, description="拆分位置（字符偏移量列表）")
    new_titles: Optional[List[str]] = Field(None, description="拆分后的新标题列表")


class ChapterReorder(BaseModel):
    """重排章节请求"""
    from_index: int = Field(..., ge=0, description="原始位置索引")
    to_index: int = Field(..., ge=0, description="目标位置索引")


class ChapterOperationResponse(BaseModel):
    """章节操作响应"""
    success: bool
    message: str
    affected_chapters: List[int] = Field(default_factory=list, description="受影响的章节索引")
    total_count: Optional[int] = Field(None, description="操作后的总章节数")


class ChapterBatchDeleteRequest(BaseModel):
    """批量删除章节请求"""
    chapter_indices: List[int] = Field(..., min_length=1, description="要删除的章节索引列表")


# ============ 角色相关 ============

class CharacterTypeEnum(str, Enum):
    """角色类型"""
    PROTAGONIST = "protagonist"       # 主角
    DEUTERAGONIST = "deuteragonist"  # 第二主角
    ANTAGONIST = "antagonist"         # 反派
    SUPPORTING = "supporting"         # 配角
    MINOR = "minor"                   # 次要角色
    MENTIONED = "mentioned"           # 仅被提及


class RelationTypeEnum(str, Enum):
    """关系类型"""
    LOVER = "lover"
    SPOUSE = "spouse"
    FAMILY = "family"
    FRIEND = "friend"
    ALLY = "ally"
    MASTER = "master"
    DISCIPLE = "disciple"
    SUPERIOR = "superior"
    SUBORDINATE = "subordinate"
    ENEMY = "enemy"
    RIVAL = "rival"
    BETRAYER = "betrayer"
    ACQUAINTANCE = "acquaintance"
    STRANGER = "stranger"
    FORMER = "former"


class KeyDialogue(BaseModel):
    """关键对白"""
    text: str = Field(..., description="对白内容")
    chapter: int = Field(..., description="章节索引")
    context: Optional[str] = Field("", description="上下文")


class CharacterInfo(BaseModel):
    """角色信息"""
    id: str = Field(..., description="唯一标识")
    name: str = Field(..., description="主要名称")
    aliases: List[str] = Field(default_factory=list, description="别名列表")
    type: CharacterTypeEnum = Field(CharacterTypeEnum.MINOR, description="角色类型")
    gender: Optional[str] = Field(None, description="性别")
    species: Optional[str] = Field(None, description="种族")
    affiliation: Optional[str] = Field(None, description="所属势力")
    title: Optional[str] = Field(None, description="头衔/职位")
    appearance: Optional[str] = Field(None, description="外貌描述")
    personality: List[str] = Field(default_factory=list, description="性格特点")
    abilities: List[str] = Field(default_factory=list, description="技能/能力")
    background: Optional[str] = Field(None, description="背景故事")
    is_refined: bool = Field(False, description="是否已精炼")
    first_appearance: Optional[int] = Field(None, description="首次出场章节")
    last_appearance: Optional[int] = Field(None, description="最后出场章节")
    appearance_count: int = Field(0, description="出场章节数")
    appearance_chapters: List[int] = Field(default_factory=list, description="出场章节列表")
    dialogue_count: int = Field(0, description="对白数量")
    key_dialogues: List[KeyDialogue] = Field(default_factory=list, description="关键台词")
    character_arc: Optional[str] = Field(None, description="角色发展弧线")
    design_prompt: Optional[str] = Field(None, description="角色设计提示词")
    design_notes: Optional[str] = Field(None, description="设计备注")

    class Config:
        use_enum_values = True


class CharacterUpdate(BaseModel):
    """角色更新请求"""
    name: Optional[str] = Field(None, description="主要名称")
    aliases: Optional[List[str]] = Field(None, description="别名列表")
    type: Optional[CharacterTypeEnum] = Field(None, description="角色类型")
    gender: Optional[str] = Field(None, description="性别")
    species: Optional[str] = Field(None, description="种族")
    affiliation: Optional[str] = Field(None, description="所属势力")
    title: Optional[str] = Field(None, description="头衔/职位")
    appearance: Optional[str] = Field(None, description="外貌描述")
    personality: Optional[List[str]] = Field(None, description="性格特点")
    abilities: Optional[List[str]] = Field(None, description="技能/能力")
    background: Optional[str] = Field(None, description="背景故事")
    character_arc: Optional[str] = Field(None, description="角色发展弧线")
    design_prompt: Optional[str] = Field(None, description="角色设计提示词")
    design_notes: Optional[str] = Field(None, description="设计备注")

    class Config:
        use_enum_values = True


class CharacterSummary(BaseModel):
    """角色摘要（用于列表）"""
    id: str
    name: str
    type: str
    appearances: int
    dialogues: int
    is_refined: bool


class CharactersListResponse(BaseModel):
    """角色列表响应"""
    success: bool
    message: str
    total_count: int = Field(0, description="总角色数")
    main_characters: List[CharacterInfo] = Field(default_factory=list, description="主要角色")
    minor_characters: List[CharacterInfo] = Field(default_factory=list, description="次要角色")
    summary: Optional[Dict[str, Any]] = Field(None, description="统计摘要")


class CharacterDetailResponse(BaseModel):
    """角色详情响应"""
    success: bool
    message: str
    character: Optional[CharacterInfo] = None


class CharacterUpdateResponse(BaseModel):
    """角色更新响应"""
    success: bool
    message: str
    character: Optional[CharacterInfo] = None


class RelationshipInfo(BaseModel):
    """关系信息"""
    from_character: str = Field(..., alias="from", description="关系发起者ID")
    to_character: str = Field(..., alias="to", description="关系对象ID")
    type: RelationTypeEnum = Field(..., description="关系类型")
    description: Optional[str] = Field(None, description="关系描述")
    is_mutual: bool = Field(False, description="是否双向")
    strength: int = Field(1, ge=1, le=5, description="关系强度 (1-5)")
    start_chapter: Optional[int] = Field(None, description="关系开始章节")
    change_events: List[Dict[str, Any]] = Field(default_factory=list, description="关系变化事件")

    class Config:
        populate_by_name = True
        use_enum_values = True


class RelationshipUpdate(BaseModel):
    """关系更新请求"""
    type: Optional[RelationTypeEnum] = Field(None, description="关系类型")
    description: Optional[str] = Field(None, description="关系描述")
    is_mutual: Optional[bool] = Field(None, description="是否双向")
    strength: Optional[int] = Field(None, ge=1, le=5, description="关系强度 (1-5)")

    class Config:
        use_enum_values = True


class RelationshipsListResponse(BaseModel):
    """关系列表响应"""
    success: bool
    message: str
    total_count: int = Field(0, description="总关系数")
    relationships: List[RelationshipInfo] = Field(default_factory=list, description="关系列表")


class RelationshipUpdateResponse(BaseModel):
    """关系更新响应"""
    success: bool
    message: str
    relationship: Optional[RelationshipInfo] = None


class CharacterRunResponse(BaseModel):
    """角色分析运行响应"""
    success: bool
    message: str
    output_file: Optional[str] = None
    character_count: Optional[int] = None
    relationship_count: Optional[int] = None


# ============ 设置相关 ============

class Settings(BaseModel):
    """全局设置"""
    default_llm_provider: str = "openrouter"
    default_llm_model: str = "deepseek/deepseek-chat"
    projects_root: Optional[str] = None
    theme: str = "dark"
    language: str = "zh-CN"
    auto_save: bool = True
    enable_telemetry: bool = False


class SettingsResponse(BaseModel):
    """设置响应"""
    success: bool
    settings: Settings


# ============ 叙事结构相关 ============

class NarrativeActInfo(BaseModel):
    """幕结构信息"""
    act_number: int = Field(..., description="幕号 (1/2/3)")
    act_type: str = Field(..., description="幕类型: setup/confrontation/resolution")
    start_chapter: int = Field(..., description="起始章节")
    end_chapter: int = Field(..., description="结束章节")
    summary: str = Field("", description="本幕摘要")
    key_events: List[str] = Field(default_factory=list, description="关键事件")


class NarrativeConflictInfo(BaseModel):
    """冲突信息"""
    conflict_type: str = Field(..., description="冲突类型")
    description: str = Field("", description="冲突描述")
    parties: List[str] = Field(default_factory=list, description="冲突各方")
    start_chapter: Optional[int] = Field(None, description="开始章节")
    end_chapter: Optional[int] = Field(None, description="结束章节")
    resolution: Optional[str] = Field(None, description="解决方式")
    intensity: int = Field(3, ge=1, le=5, description="冲突强度 (1-5)")


class NarrativePlotPointInfo(BaseModel):
    """情节节点信息"""
    point_type: str = Field(..., description="节点类型")
    chapter: int = Field(..., description="所在章节")
    description: str = Field("", description="节点描述")
    impact: str = Field("", description="对故事的影响")
    characters_involved: List[str] = Field(default_factory=list, description="涉及角色")


class NarrativeStorylineInfo(BaseModel):
    """故事线信息"""
    name: str = Field(..., description="故事线名称")
    storyline_type: str = Field(..., description="类型: main/romantic/adventure/mystery等")
    description: str = Field("", description="故事线描述")
    main_characters: List[str] = Field(default_factory=list, description="主要涉及人物")
    start_chapter: Optional[int] = Field(None, description="起始章节")
    end_chapter: Optional[int] = Field(None, description="结束章节")
    key_events: List[str] = Field(default_factory=list, description="关键事件")
    is_resolved: bool = Field(False, description="是否已解决")


class NarrativeCharacterArcInfo(BaseModel):
    """人物弧光信息"""
    character_name: str = Field(..., description="角色名称")
    arc_type: str = Field("", description="弧光类型")
    start_state: str = Field("", description="起始状态")
    end_state: str = Field("", description="结束状态")
    turning_points: List[Dict[str, Any]] = Field(default_factory=list, description="转折点")
    growth_description: str = Field("", description="成长描述")


class NarrativeTimelineEventInfo(BaseModel):
    """时间线事件信息"""
    event_name: str = Field(..., description="事件名称")
    time_description: str = Field("", description="时间描述")
    chapter: Optional[int] = Field(None, description="对应章节")
    duration: Optional[str] = Field(None, description="持续时间")
    is_flashback: bool = Field(False, description="是否为闪回")
    related_events: List[str] = Field(default_factory=list, description="相关事件")


class NarrativeRunResponse(BaseModel):
    """叙事分析运行响应"""
    success: bool
    message: str
    output_file: Optional[str] = None


class NarrativeStructureResponse(BaseModel):
    """叙事结构响应"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


class NarrativeSummaryResponse(BaseModel):
    """叙事摘要响应"""
    success: bool
    message: str
    summary: Dict[str, Any] = Field(default_factory=dict)


class NarrativeActsListResponse(BaseModel):
    """幕结构列表响应"""
    success: bool
    message: str
    total_count: int = 0
    acts: List[NarrativeActInfo] = Field(default_factory=list)


class NarrativeConflictsListResponse(BaseModel):
    """冲突列表响应"""
    success: bool
    message: str
    total_count: int = 0
    conflicts: List[NarrativeConflictInfo] = Field(default_factory=list)


class NarrativePlotPointsListResponse(BaseModel):
    """情节节点列表响应"""
    success: bool
    message: str
    total_count: int = 0
    plot_points: List[NarrativePlotPointInfo] = Field(default_factory=list)


class NarrativeStorylinesResponse(BaseModel):
    """故事线响应"""
    success: bool
    message: str
    total_count: int = 0
    main_storyline: Optional[NarrativeStorylineInfo] = None
    sub_storylines: List[NarrativeStorylineInfo] = Field(default_factory=list)


class NarrativeCharacterArcsListResponse(BaseModel):
    """人物弧光列表响应"""
    success: bool
    message: str
    total_count: int = 0
    character_arcs: List[NarrativeCharacterArcInfo] = Field(default_factory=list)


class NarrativeTimelineResponse(BaseModel):
    """时间线响应"""
    success: bool
    message: str
    total_count: int = 0
    timeline: List[NarrativeTimelineEventInfo] = Field(default_factory=list)


# ============ 世界观构建相关 ============

class WorldbuildingEraInfo(BaseModel):
    """时代设定信息"""
    period_type: str = Field("", description="时代类型: ancient/medieval/modern/future/fantasy")
    period_name: str = Field("", description="时代名称")
    time_description: str = Field("", description="时间描述")
    historical_events: List[Dict[str, Any]] = Field(default_factory=list, description="历史事件")


class WorldbuildingGeographyInfo(BaseModel):
    """地理设定信息"""
    world_scope: str = Field("", description="世界范围")
    main_regions: List[Dict[str, Any]] = Field(default_factory=list, description="主要区域")
    special_locations: List[Dict[str, Any]] = Field(default_factory=list, description="特殊地点")


class WorldbuildingSocietyInfo(BaseModel):
    """社会体系信息"""
    political_structure: str = Field("", description="政治结构描述")
    social_classes: List[Dict[str, Any]] = Field(default_factory=list, description="社会阶层")
    economy: Dict[str, Any] = Field(default_factory=dict, description="经济体系")
    cultural_practices: List[Dict[str, Any]] = Field(default_factory=list, description="文化习俗")


class WorldbuildingPowerSystemInfo(BaseModel):
    """力量体系信息"""
    system_type: str = Field("", description="体系类型: cultivation/magic/technology/martial/none")
    system_name: str = Field("", description="体系名称")
    power_source: str = Field("", description="力量来源")
    levels: List[Dict[str, Any]] = Field(default_factory=list, description="等级列表")
    special_abilities: List[Dict[str, Any]] = Field(default_factory=list, description="特殊能力")
    rules_and_limits: List[str] = Field(default_factory=list, description="规则与限制")


class WorldbuildingFactionInfo(BaseModel):
    """势力组织信息"""
    name: str = Field(..., description="势力名称")
    faction_type: str = Field("", description="势力类型")
    description: str = Field("", description="势力描述")
    leader: Optional[str] = Field(None, description="领导者")
    notable_members: List[str] = Field(default_factory=list, description="著名成员")
    headquarters: Optional[str] = Field(None, description="总部")
    ideology: Optional[str] = Field(None, description="理念")
    allies: List[str] = Field(default_factory=list, description="盟友")
    enemies: List[str] = Field(default_factory=list, description="敌人")
    power_level: Optional[str] = Field(None, description="势力等级")


class WorldbuildingLocationInfo(BaseModel):
    """重要地点信息"""
    name: str = Field(..., description="地点名称")
    location_type: str = Field("", description="地点类型")
    description: str = Field("", description="地点描述")
    region: Optional[str] = Field(None, description="所在区域")
    importance: str = Field("", description="重要性")
    features: List[str] = Field(default_factory=list, description="特征")
    inhabitants: List[str] = Field(default_factory=list, description="居民")
    events: List[str] = Field(default_factory=list, description="相关事件")


class WorldbuildingArtifactInfo(BaseModel):
    """重要物品信息"""
    name: str = Field(..., description="物品名称")
    artifact_type: str = Field("", description="物品类型")
    description: str = Field("", description="物品描述")
    abilities: List[str] = Field(default_factory=list, description="能力")
    origin: Optional[str] = Field(None, description="来源")
    current_owner: Optional[str] = Field(None, description="当前拥有者")
    rarity: Optional[str] = Field(None, description="稀有度")


class WorldbuildingCreatureInfo(BaseModel):
    """生物种族信息"""
    name: str = Field(..., description="种族名称")
    creature_type: str = Field("", description="种族类型")
    description: str = Field("", description="种族描述")
    habitat: Optional[str] = Field(None, description="栖息地")
    abilities: List[str] = Field(default_factory=list, description="能力")
    threat_level: Optional[str] = Field(None, description="威胁等级")
    notable_individuals: List[str] = Field(default_factory=list, description="著名个体")


class WorldbuildingVisualGuidelinesInfo(BaseModel):
    """视觉指南信息"""
    overall_aesthetic: str = Field("", description="整体美学风格")
    architecture_style: str = Field("", description="建筑风格")
    clothing_style: str = Field("", description="服饰风格")
    weapon_style: str = Field("", description="武器风格")
    color_palette: List[str] = Field(default_factory=list, description="主色调")
    lighting_atmosphere: str = Field("", description="光影氛围")
    reference_inspirations: List[str] = Field(default_factory=list, description="参考灵感来源")
    aesthetic_keywords: List[str] = Field(default_factory=list, description="美学关键词")


class WorldbuildingLanguageTermsInfo(BaseModel):
    """语言术语信息"""
    honorifics: List[Dict[str, Any]] = Field(default_factory=list, description="称谓体系")
    special_terms: List[Dict[str, Any]] = Field(default_factory=list, description="专有名词")
    speech_style: str = Field("", description="整体语言风格")


class WorldbuildingRunResponse(BaseModel):
    """世界观分析运行响应"""
    success: bool
    message: str
    output_file: Optional[str] = None
    novel_type: Optional[str] = None


class WorldbuildingResponse(BaseModel):
    """世界观数据响应"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


class WorldbuildingSummaryResponse(BaseModel):
    """世界观摘要响应"""
    success: bool
    message: str
    summary: Dict[str, Any] = Field(default_factory=dict)


class WorldbuildingFactionsListResponse(BaseModel):
    """势力组织列表响应"""
    success: bool
    message: str
    total_count: int = 0
    factions: List[WorldbuildingFactionInfo] = Field(default_factory=list)


class WorldbuildingLocationsListResponse(BaseModel):
    """重要地点列表响应"""
    success: bool
    message: str
    total_count: int = 0
    locations: List[WorldbuildingLocationInfo] = Field(default_factory=list)


class WorldbuildingArtifactsListResponse(BaseModel):
    """重要物品列表响应"""
    success: bool
    message: str
    total_count: int = 0
    artifacts: List[WorldbuildingArtifactInfo] = Field(default_factory=list)


class WorldbuildingCreaturesListResponse(BaseModel):
    """生物种族列表响应"""
    success: bool
    message: str
    total_count: int = 0
    creatures: List[WorldbuildingCreatureInfo] = Field(default_factory=list)


# ============ 异步任务相关 ============

class TaskStatusEnum(str, Enum):
    """任务状态"""
    PENDING = "pending"         # 等待执行
    RUNNING = "running"         # 正在运行
    COMPLETED = "completed"     # 已完成
    FAILED = "failed"           # 失败
    CANCELLED = "cancelled"     # 已取消


class TaskTypeEnum(str, Enum):
    """任务类型"""
    CHAPTER_SPLITTING = "chapter_splitting"
    CHARACTER_EXTRACTION = "character_extraction"
    NARRATIVE_EXTRACTION = "narrative_extraction"
    WORLDBUILDING_EXTRACTION = "worldbuilding_extraction"
    SCREENPLAY_GENERATION = "screenplay_generation"
    ANALYSIS_PHASE = "analysis_phase"


class TaskInfo(BaseModel):
    """任务信息"""
    task_id: str = Field(..., description="任务ID")
    task_type: str = Field(..., description="任务类型")
    project_path: str = Field(..., description="项目路径")
    status: TaskStatusEnum = Field(..., description="任务状态")
    progress: int = Field(0, ge=0, le=100, description="进度百分比")
    current_step: str = Field("", description="当前步骤描述")
    result: Optional[Dict[str, Any]] = Field(None, description="任务结果（完成后）")
    error: Optional[str] = Field(None, description="错误信息（失败时）")
    created_at: Optional[str] = Field(None, description="创建时间")
    started_at: Optional[str] = Field(None, description="开始时间")
    completed_at: Optional[str] = Field(None, description="完成时间")

    class Config:
        use_enum_values = True


class TaskCreateResponse(BaseModel):
    """任务创建响应"""
    success: bool
    message: str
    task_id: str = Field(..., description="创建的任务ID")
    task_type: str = Field(..., description="任务类型")


class TaskStatusResponse(BaseModel):
    """任务状态响应"""
    success: bool
    message: str
    task: Optional[TaskInfo] = None


class TaskListResponse(BaseModel):
    """任务列表响应"""
    success: bool
    message: str
    total_count: int = 0
    tasks: List[TaskInfo] = Field(default_factory=list)


class TaskCancelResponse(BaseModel):
    """任务取消响应"""
    success: bool
    message: str
    task_id: str
