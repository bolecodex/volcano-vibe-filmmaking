"""
API 响应模型定义

用于序列化 API 响应体。
"""
from pydantic import BaseModel, Field
from typing import Optional, Dict, List, Any

from .types import (
    CharacterTypeEnum,
    RelationTypeEnum,
    TaskStatusEnum,
    TaskTypeEnum,
)
from .requests import Settings


# ============ 健康检查 ============

class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str = "ok"
    timestamp: str
    version: str = "1.0.0"
    python_backend: bool = True


# ============ 项目相关响应 ============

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


# ============ 文件上传响应 ============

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


# ============ 章节相关响应 ============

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


class ChapterOperationResponse(BaseModel):
    """章节操作响应"""
    success: bool
    message: str
    affected_chapters: List[int] = Field(default_factory=list, description="受影响的章节索引")
    total_count: Optional[int] = Field(None, description="操作后的总章节数")


# ============ 角色相关响应 ============

class KeyDialogue(BaseModel):
    """关键对白"""
    text: str = Field(..., description="对白内容")
    chapter: int = Field(..., description="章节索引")
    context: Optional[str] = Field("", description="上下文")


class VisualProfileInfo(BaseModel):
    """角色视觉档案 - 用于生成绘画提示词"""
    # 基础外貌
    age_range: Optional[str] = Field(None, description="年龄段")
    height: Optional[str] = Field(None, description="身高")
    build: Optional[str] = Field(None, description="体型")
    skin_tone: Optional[str] = Field(None, description="肤色")
    
    # 面部特征
    face_shape: Optional[str] = Field(None, description="脸型")
    eyes: Optional[str] = Field(None, description="眼睛特征")
    eye_color: Optional[str] = Field(None, description="眼睛颜色")
    nose: Optional[str] = Field(None, description="鼻子")
    lips: Optional[str] = Field(None, description="嘴唇")
    distinguishing_marks: List[str] = Field(default_factory=list, description="特殊标记")
    
    # 发型
    hair_length: Optional[str] = Field(None, description="发长")
    hair_style: Optional[str] = Field(None, description="发型")
    hair_color: Optional[str] = Field(None, description="发色")
    
    # 服装
    default_outfit: Optional[str] = Field(None, description="默认服装")
    outfit_style: Optional[str] = Field(None, description="穿衣风格")
    accessories: List[str] = Field(default_factory=list, description="配饰")
    
    # 气质神态
    aura: Optional[str] = Field(None, description="气质")
    typical_expression: Optional[str] = Field(None, description="典型表情")
    posture: Optional[str] = Field(None, description="体态")
    
    # 绘画提示词
    portrait_prompt_cn: Optional[str] = Field(None, description="中文肖像提示词")
    portrait_prompt_en: Optional[str] = Field(None, description="英文肖像提示词")
    full_body_prompt_cn: Optional[str] = Field(None, description="中文全身提示词")
    full_body_prompt_en: Optional[str] = Field(None, description="英文全身提示词")

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> Optional["VisualProfileInfo"]:
        """从字典创建 VisualProfileInfo"""
        if data is None:
            return None
        return cls(
            age_range=data.get("age_range"),
            height=data.get("height"),
            build=data.get("build"),
            skin_tone=data.get("skin_tone"),
            face_shape=data.get("face_shape"),
            eyes=data.get("eyes"),
            eye_color=data.get("eye_color"),
            nose=data.get("nose"),
            lips=data.get("lips"),
            distinguishing_marks=data.get("distinguishing_marks", []),
            hair_length=data.get("hair_length"),
            hair_style=data.get("hair_style"),
            hair_color=data.get("hair_color"),
            default_outfit=data.get("default_outfit"),
            outfit_style=data.get("outfit_style"),
            accessories=data.get("accessories", []),
            aura=data.get("aura"),
            typical_expression=data.get("typical_expression"),
            posture=data.get("posture"),
            portrait_prompt_cn=data.get("portrait_prompt_cn"),
            portrait_prompt_en=data.get("portrait_prompt_en"),
            full_body_prompt_cn=data.get("full_body_prompt_cn"),
            full_body_prompt_en=data.get("full_body_prompt_en"),
        )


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
    visual_profile: Optional[VisualProfileInfo] = Field(None, description="视觉档案")

    class Config:
        use_enum_values = True

    @classmethod
    def from_domain(cls, char) -> "CharacterInfo":
        """从领域模型创建响应模型"""
        # 处理 visual_profile
        visual_profile = None
        if hasattr(char, 'visual_profile') and char.visual_profile is not None:
            vp = char.visual_profile
            visual_profile = VisualProfileInfo(
                age_range=getattr(vp, 'age_range', None),
                height=getattr(vp, 'height', None),
                build=getattr(vp, 'build', None),
                skin_tone=getattr(vp, 'skin_tone', None),
                face_shape=getattr(vp, 'face_shape', None),
                eyes=getattr(vp, 'eyes', None),
                eye_color=getattr(vp, 'eye_color', None),
                nose=getattr(vp, 'nose', None),
                lips=getattr(vp, 'lips', None),
                distinguishing_marks=getattr(vp, 'distinguishing_marks', []),
                hair_length=getattr(vp, 'hair_length', None),
                hair_style=getattr(vp, 'hair_style', None),
                hair_color=getattr(vp, 'hair_color', None),
                default_outfit=getattr(vp, 'default_outfit', None),
                outfit_style=getattr(vp, 'outfit_style', None),
                accessories=getattr(vp, 'accessories', []),
                aura=getattr(vp, 'aura', None),
                typical_expression=getattr(vp, 'typical_expression', None),
                posture=getattr(vp, 'posture', None),
                portrait_prompt_cn=getattr(vp, 'portrait_prompt_cn', None),
                portrait_prompt_en=getattr(vp, 'portrait_prompt_en', None),
                full_body_prompt_cn=getattr(vp, 'full_body_prompt_cn', None),
                full_body_prompt_en=getattr(vp, 'full_body_prompt_en', None),
            )
        
        return cls(
            id=char.id,
            name=char.name,
            aliases=char.aliases,
            type=char.character_type.value if hasattr(char.character_type, 'value') else str(char.character_type),
            gender=char.gender,
            species=getattr(char, 'species', None),
            affiliation=char.affiliation,
            title=char.title,
            appearance=char.appearance,
            personality=char.personality,
            abilities=char.abilities,
            background=char.background,
            is_refined=char.is_refined,
            first_appearance=char.first_appearance,
            last_appearance=getattr(char, 'last_appearance', None),
            appearance_count=char.appearance_count,
            appearance_chapters=char.appearance_chapters,
            dialogue_count=char.dialogue_count,
            key_dialogues=[
                KeyDialogue(
                    text=d.get('text', ''),
                    chapter=d.get('chapter', 0),
                    context=d.get('context', '')
                ) for d in char.key_dialogues
            ],
            character_arc=getattr(char, 'character_arc', None),
            design_prompt=getattr(char, 'design_prompt', None),
            design_notes=getattr(char, 'design_notes', None),
            visual_profile=visual_profile,
        )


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


class CharacterCreateResponse(BaseModel):
    """创建角色响应"""
    success: bool
    message: str
    character_id: Optional[str] = Field(None, description="新创建的角色ID")
    character: Optional[CharacterInfo] = None
    error: Optional[str] = Field(None, description="错误信息")


class CharacterDeleteResponse(BaseModel):
    """删除角色响应"""
    success: bool
    message: str
    deleted_character: Optional[Dict[str, Any]] = Field(None, description="被删除的角色信息")
    removed_relationships: int = Field(0, description="同时删除的关系数量")


class FilteredCharacterInfo(BaseModel):
    """被过滤角色信息"""
    name: str = Field(..., description="角色名称")
    appearances: int = Field(0, description="出场章节数")
    dialogues: int = Field(0, description="对白数量")
    reason: str = Field(..., description="过滤原因")


class FilteredCharactersListResponse(BaseModel):
    """被过滤角色列表响应"""
    success: bool
    message: str
    total: int = Field(0, description="被过滤角色总数")
    characters: List[FilteredCharacterInfo] = Field(default_factory=list, description="被过滤角色列表")


class CharacterRestoreResponse(BaseModel):
    """恢复角色响应"""
    success: bool
    message: str
    character_id: Optional[str] = Field(None, description="恢复后的角色ID")
    character: Optional[CharacterInfo] = None
    note: Optional[str] = Field(None, description="备注信息")
    error: Optional[str] = Field(None, description="错误信息")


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


# ============ 设置相关响应 ============

class SettingsResponse(BaseModel):
    """设置响应"""
    success: bool
    settings: Settings


# ============ 叙事结构相关响应 ============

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
    turning_points: List[str] = Field(default_factory=list, description="转折点列表")
    growth_description: str = Field("", description="成长描述")
    catalyst_events: List[str] = Field(default_factory=list, description="触发事件")


class NarrativeTimelineEventInfo(BaseModel):
    """时间线事件信息"""
    event_name: str = Field("", description="事件名称")
    time_description: str = Field("", description="时间描述/时间标记")
    chapter: Optional[int] = Field(None, description="对应章节")
    duration: Optional[str] = Field(None, description="持续时间")
    is_flashback: bool = Field(False, description="是否为闪回")
    related_events: List[str] = Field(default_factory=list, description="相关故事线/事件")
    related_characters: List[str] = Field(default_factory=list, description="相关人物")
    importance: int = Field(5, description="重要程度 1-10")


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


# ============ 世界观构建相关响应 ============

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


# ============ 异步任务相关响应 ============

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


# ============ 剧本相关响应 ============

class ScreenplayMetaInfo(BaseModel):
    """剧本元信息"""
    title: str = Field("", description="剧本标题")
    original_work: str = Field("", description="原著作品")
    genre: str = Field("", description="类型")
    target_episodes: int = Field(0, description="目标集数")
    episode_duration: int = Field(0, description="单集时长(分钟)")
    total_scenes: int = Field(0, description="总场景数")
    total_estimated_duration: int = Field(0, description="预估总时长(分钟)")
    adaptation_style: str = Field("", description="改编风格")
    generation_date: str = Field("", description="生成日期")


class ScreenplayDialogueInfo(BaseModel):
    """对话信息"""
    character: str = Field("", description="角色名")
    line: str = Field("", description="台词")
    parenthetical: str = Field("", description="动作/情绪提示")
    emotion_tag: str = Field("", description="情绪标签")


class ScreenplaySceneInfo(BaseModel):
    """场景信息"""
    scene_number: int = Field(0, description="场景编号")
    global_scene_number: int = Field(0, description="全局场景编号")
    location: str = Field("", description="地点")
    time: str = Field("", description="时间")
    int_ext: str = Field("INT", description="内/外景")
    description: str = Field("", description="场景描述")
    characters_present: List[str] = Field(default_factory=list, description="出场角色")
    action_lines: List[str] = Field(default_factory=list, description="动作描述")
    dialogues: List[ScreenplayDialogueInfo] = Field(default_factory=list, description="对话列表")
    estimated_duration: float = Field(1.0, description="预估时长(分钟)")
    pacing: str = Field("medium", description="节奏")
    importance: str = Field("supporting", description="重要性")


class ScreenplayEpisodeInfo(BaseModel):
    """集信息"""
    episode_number: int = Field(..., description="集数")
    title: str = Field("", description="集标题")
    summary: str = Field("", description="集概要")
    chapter_coverage: List[int] = Field(default_factory=list, description="覆盖章节")
    scene_count: int = Field(0, description="场景数量")
    dialogue_count: int = Field(0, description="对话数量")
    estimated_duration: float = Field(0, description="预估时长(分钟)")
    characters: List[str] = Field(default_factory=list, description="出场角色")
    locations: List[str] = Field(default_factory=list, description="使用地点")


class ScreenplayEpisodeDetailInfo(ScreenplayEpisodeInfo):
    """集详细信息（含场景）"""
    scenes: List[ScreenplaySceneInfo] = Field(default_factory=list, description="场景列表")


class ScreenplayCharacterStatsInfo(BaseModel):
    """剧本中角色统计"""
    name: str = Field(..., description="角色名")
    total_scenes: int = Field(0, description="出场场景数")
    total_dialogues: int = Field(0, description="对话总数")
    first_appearance: int = Field(0, description="首次出场集数")
    episodes_appeared: List[int] = Field(default_factory=list, description="出场集数列表")


class ScreenplayLocationStatsInfo(BaseModel):
    """剧本中地点统计"""
    name: str = Field(..., description="地点名")
    scene_count: int = Field(0, description="场景数量")
    episodes_used: List[int] = Field(default_factory=list, description="使用集数列表")


class ScreenplayRunResponse(BaseModel):
    """剧本生成运行响应"""
    success: bool
    message: str
    episodes_count: int = Field(0, description="生成集数")
    total_scenes: int = Field(0, description="总场景数")
    output_file: Optional[str] = Field(None, description="输出文件路径")


class ScreenplayResponse(BaseModel):
    """剧本完整数据响应"""
    success: bool
    message: str
    meta: Optional[ScreenplayMetaInfo] = None
    data: Optional[Dict[str, Any]] = None


class ScreenplaySummaryResponse(BaseModel):
    """剧本摘要响应"""
    success: bool
    message: str
    meta: Optional[ScreenplayMetaInfo] = None
    episodes_count: int = 0
    total_scenes: int = 0
    total_dialogues: int = 0
    characters_count: int = 0
    locations_count: int = 0
    strategy: str = ""
    has_data: bool = False


class ScreenplayEpisodesListResponse(BaseModel):
    """集数列表响应"""
    success: bool
    message: str
    total_count: int = 0
    episodes: List[ScreenplayEpisodeInfo] = Field(default_factory=list)


class ScreenplayEpisodeDetailResponse(BaseModel):
    """单集详细响应"""
    success: bool
    message: str
    episode: Optional[ScreenplayEpisodeDetailInfo] = None


class ScreenplayScenesListResponse(BaseModel):
    """场景列表响应"""
    success: bool
    message: str
    total_count: int = 0
    scenes: List[ScreenplaySceneInfo] = Field(default_factory=list)


class ScreenplaySceneDetailResponse(BaseModel):
    """单场景详细响应"""
    success: bool
    message: str
    scene: Optional[ScreenplaySceneInfo] = None


class ScreenplayCharactersStatsResponse(BaseModel):
    """剧本角色统计响应"""
    success: bool
    message: str
    total_count: int = 0
    characters: List[ScreenplayCharacterStatsInfo] = Field(default_factory=list)


class ScreenplayLocationsStatsResponse(BaseModel):
    """剧本地点统计响应"""
    success: bool
    message: str
    total_count: int = 0
    locations: List[ScreenplayLocationStatsInfo] = Field(default_factory=list)


class ScreenplayUpdateResponse(BaseModel):
    """剧本更新响应"""
    success: bool
    message: str
    updated_fields: List[str] = Field(default_factory=list)


# ============ 风格锚点相关响应 ============

class StyleAnchorDimensionsInfo(BaseModel):
    """风格维度信息"""
    main_style: Optional[str] = Field(None, description="主画风类别")
    art_mother: Optional[str] = Field(None, description="题材/美术母体")
    linework: Optional[str] = Field(None, description="线稿与形体倾向")
    coloring_texture: Optional[str] = Field(None, description="上色与质感")
    lighting: Optional[str] = Field(None, description="光线基调")
    color_palette: Optional[str] = Field(None, description="色彩倾向")
    clarity_detail: Optional[str] = Field(None, description="清晰度与细节")


class StyleAnchorInfo(BaseModel):
    """风格锚点信息"""
    anchor_line: str = Field(..., description="风格锚点句（25-60字中文）")
    dimensions: StyleAnchorDimensionsInfo = Field(default_factory=StyleAnchorDimensionsInfo, description="风格维度")
    confidence: Optional[float] = Field(None, description="置信度(0.0-1.0)")
    source_scope: Optional[str] = Field(None, description="数据来源范围")
    violations: List[str] = Field(default_factory=list, description="违规项")
    fix_suggestions: List[str] = Field(default_factory=list, description="修正建议")


class StyleAnchorResponse(BaseModel):
    """风格锚点完整响应"""
    success: bool
    message: str
    style_anchor: Optional[StyleAnchorInfo] = None
    created_at: Optional[str] = None
    source: Optional[str] = None


class StyleAnchorStatusResponse(BaseModel):
    """风格锚点状态响应"""
    success: bool
    message: str
    exists: bool = Field(False, description="是否存在")
    json_file: Optional[str] = Field(None, description="JSON文件路径")
    md_file: Optional[str] = Field(None, description="MD文件路径")
    in_memory: bool = Field(False, description="是否在内存中")
    file_size: Optional[int] = Field(None, description="文件大小")
    modified_at: Optional[str] = Field(None, description="修改时间")


class StyleAnchorUpdateResponse(BaseModel):
    """风格锚点更新响应"""
    success: bool
    message: str
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    updated_field: Optional[str] = None


class StyleAnchorDimensionUpdateResponse(BaseModel):
    """风格维度更新响应"""
    success: bool
    message: str
    dimension_key: Optional[str] = None
    old_value: Optional[str] = None
    new_value: Optional[str] = None


class StyleAnchorDimensionsBatchUpdateResponse(BaseModel):
    """风格维度批量更新响应"""
    success: bool
    message: str
    updated_dimensions: List[str] = Field(default_factory=list)
    dimensions: Optional[Dict[str, str]] = None


class StyleAnchorDeleteResponse(BaseModel):
    """风格锚点删除响应"""
    success: bool
    message: str
    deleted_files: List[str] = Field(default_factory=list)


class StyleAnchorValidateResponse(BaseModel):
    """风格锚点验证响应"""
    success: bool
    message: str
    passed: bool = Field(False, description="是否通过验证")
    violations: List[str] = Field(default_factory=list, description="违规项")
    missing_dimensions: List[str] = Field(default_factory=list, description="缺失维度")
    fix_suggestions: List[str] = Field(default_factory=list, description="修正建议")


class StyleAnchorRunResponse(BaseModel):
    """风格锚点提取运行响应"""
    success: bool
    message: str
    mode: str = Field("auto", description="运行模式(auto/quick/worldbuilding)")
    anchor_line: Optional[str] = Field(None, description="生成的锚点句")
    output_file: Optional[str] = Field(None, description="输出文件路径")


# ============ 角色视觉相关响应 ============

class CharacterVisualImageInfo(BaseModel):
    """角色图像信息"""
    urls: List[str] = Field(default_factory=list, description="图像 URL 列表")
    files: List[str] = Field(default_factory=list, description="本地文件路径列表")
    generation_type: str = Field("txt2img", description="生成类型")
    success: bool = Field(True, description="是否成功")
    error: Optional[str] = Field(None, description="错误信息")


class CharacterVisualPromptsInfo(BaseModel):
    """角色提示词信息"""
    portrait_cn: Optional[str] = Field(None, description="头像中文提示词")
    portrait_en: Optional[str] = Field(None, description="头像英文提示词")
    full_body_cn: Optional[str] = Field(None, description="全身照中文提示词")
    full_body_en: Optional[str] = Field(None, description="全身照英文提示词")


class CharacterVisualInfo(BaseModel):
    """角色视觉信息"""
    character_id: str = Field(..., description="角色ID")
    character_name: str = Field(..., description="角色名称")
    prompts: Optional[Dict[str, str]] = Field(None, description="提示词")
    images: Optional[Dict[str, CharacterVisualImageInfo]] = Field(None, description="图像信息")
    status: str = Field("pending", description="状态")
    error: Optional[str] = Field(None, description="错误信息")
    started_at: Optional[str] = Field(None, description="开始时间")
    completed_at: Optional[str] = Field(None, description="完成时间")


class CharacterVisualSummaryInfo(BaseModel):
    """角色视觉摘要信息"""
    character_name: str = Field(..., description="角色名称")
    status: str = Field("pending", description="状态")
    has_portrait: bool = Field(False, description="是否有头像")
    has_full_body: bool = Field(False, description="是否有全身照")


class CharacterVisualListResponse(BaseModel):
    """角色视觉列表响应"""
    success: bool
    message: str
    total: int = Field(0, description="总数")
    visuals: List[CharacterVisualSummaryInfo] = Field(default_factory=list, description="视觉数据列表")


class CharacterVisualDetailResponse(BaseModel):
    """角色视觉详情响应"""
    success: bool
    message: str
    visual: Optional[CharacterVisualInfo] = None


class CharacterVisualUpdateResponse(BaseModel):
    """角色视觉更新响应"""
    success: bool
    message: str
    character_name: Optional[str] = None
    prompts: Optional[Dict[str, str]] = None


class CharacterVisualDeleteResponse(BaseModel):
    """角色视觉删除响应"""
    success: bool
    message: str
    character_name: Optional[str] = None
    deleted_files: List[str] = Field(default_factory=list, description="已删除文件列表")


class CharacterVisualRegenerateResponse(BaseModel):
    """角色视觉重新生成响应"""
    success: bool
    message: str
    character_name: Optional[str] = None
    status: Optional[str] = None
    prompts: Optional[Dict[str, str]] = None
    images: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class CharacterVisualImagePathResponse(BaseModel):
    """角色图像路径响应"""
    success: bool
    message: str
    character_name: Optional[str] = None
    image_type: Optional[str] = None
    path: Optional[str] = None


class CharacterVisualStatisticsResponse(BaseModel):
    """角色视觉统计响应"""
    success: bool
    message: str
    exists: bool = Field(False, description="是否存在数据")
    total_characters: int = Field(0, description="总角色数")
    success_count: int = Field(0, description="成功数")
    failed_count: int = Field(0, description="失败数")
    portrait_count: int = Field(0, description="头像数")
    full_body_count: int = Field(0, description="全身照数")
    generated_at: Optional[str] = Field(None, description="生成时间")


class CharacterVisualExportResponse(BaseModel):
    """角色视觉导出响应"""
    success: bool
    message: str
    export_dir: Optional[str] = None
    exported_files: List[str] = Field(default_factory=list, description="已导出文件列表")
    total_files: int = Field(0, description="总文件数")


class CharacterVisualRunResponse(BaseModel):
    """角色视觉生成运行响应"""
    success: bool
    message: str
    total_characters: int = Field(0, description="处理角色数")
    success_count: int = Field(0, description="成功数")
    failed_count: int = Field(0, description="失败数")
    elapsed_time: Optional[str] = Field(None, description="耗时")
    output_file: Optional[str] = Field(None, description="输出文件")


# ============ 图像生成对话相关响应 ============

class ImageGenSessionResponse(BaseModel):
    """图像生成会话创建响应"""
    success: bool
    message: str
    session_id: str = Field(..., description="会话ID")
    analysis_id: str = Field(..., description="分析ID")
    scene_id: int = Field(..., description="场景ID")
    shot_id: int = Field(..., description="镜头ID")
    scene_name: Optional[str] = Field(None, description="场景名称")
    characters: List[str] = Field(default_factory=list, description="镜头中的角色列表")
    has_image: bool = Field(False, description="是否已有图片")


class ImageGenChatResponse(BaseModel):
    """图像生成对话响应"""
    success: bool
    message: str
    response: str = Field(..., description="助手回复内容")
    session_id: str = Field(..., description="会话ID")
    generated_image: Optional[str] = Field(None, description="生成的图片URL（如有）")
    image_path: Optional[str] = Field(None, description="生成的图片本地路径（如有）")
    mode: Optional[str] = Field(None, description="生成模式（text_to_image/image_to_image）")
    error: Optional[str] = Field(None, description="错误信息（如有）")


class ImageGenSessionInfo(BaseModel):
    """会话信息"""
    session_id: str
    analysis_id: str
    scene_id: int
    shot_id: int
    scene_name: Optional[str] = None
    characters: List[str] = Field(default_factory=list)
    has_image: bool = False
    conversation_count: int = Field(0, description="对话轮数")
    generation_count: int = Field(0, description="生成图片次数")
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class ImageGenSessionDetailResponse(BaseModel):
    """会话详情响应"""
    success: bool
    message: str
    session: ImageGenSessionInfo


class ImageGenSessionListResponse(BaseModel):
    """会话列表响应"""
    success: bool
    message: str
    total: int = Field(0, description="会话总数")
    sessions: List[ImageGenSessionInfo] = Field(default_factory=list)


class ImageGenConversationMessage(BaseModel):
    """对话消息"""
    role: str = Field(..., description="消息角色 (user/assistant/system)")
    content: str = Field(..., description="消息内容")
    timestamp: str = Field(..., description="时间戳")
    image_url: Optional[str] = Field(None, description="生成的图片URL（如果有）")
    image_path: Optional[str] = Field(None, description="图片本地路径（如果有）")


class ImageGenConversationHistoryResponse(BaseModel):
    """对话历史响应"""
    success: bool
    message: str
    session_id: str
    total: int = Field(0, description="消息总数")
    messages: List[ImageGenConversationMessage] = Field(default_factory=list)

