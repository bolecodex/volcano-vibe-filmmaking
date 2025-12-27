"""
🌍 世界观构建Agent数据模型定义

定义世界观分析所需的数据结构：
- 基础设定模型：Era, Region, Location, SocialClass, CulturalPractice
- 力量体系模型：PowerLevel, Ability, PowerSystem
- 势力组织模型：Faction
- 重要元素模型：Artifact, Creature
- 语言术语模型：Honorific, Term, LanguageTerms
- 视觉指南模型：VisualGuidelines
- 章节级分析中间结果：ChapterWorldbuildingClues, GroupWorldbuildingData
- 综合输出模型：WorldbuildingData
- 状态管理：WorldbuildingState
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


# ============================================================================
# 基础枚举类型
# ============================================================================

class NovelType(str, Enum):
    """小说类型"""
    XIANXIA = "仙侠"        # 仙侠
    XUANHUAN = "玄幻"       # 玄幻
    WUXIA = "武侠"          # 武侠
    URBAN = "都市"          # 都市
    SCIFI = "科幻"          # 科幻
    HISTORY = "历史"        # 历史
    FANTASY = "奇幻"        # 奇幻
    HORROR = "恐怖"         # 恐怖
    OTHER = "其他"          # 其他


class WorldType(str, Enum):
    """世界类型"""
    REAL = "real"              # 现实世界
    FICTIONAL = "fictional"     # 虚构世界
    PARALLEL = "parallel"       # 平行世界


class PeriodType(str, Enum):
    """时代类型"""
    ANCIENT = "ancient"        # 古代
    MEDIEVAL = "medieval"      # 中世纪
    MODERN = "modern"          # 现代
    FUTURE = "future"          # 未来
    FANTASY = "fantasy"        # 架空


class RegionType(str, Enum):
    """区域类型"""
    CONTINENT = "continent"    # 大陆
    COUNTRY = "country"        # 国家
    CITY = "city"              # 城市
    REALM = "realm"            # 界域


class LocationType(str, Enum):
    """地点类型"""
    CITY = "city"              # 城市
    SECT = "sect"              # 宗门
    DUNGEON = "dungeon"        # 副本/秘境
    REALM = "realm"            # 界域
    LANDMARK = "landmark"      # 地标


class FactionType(str, Enum):
    """势力类型"""
    SECT = "sect"              # 宗门
    KINGDOM = "kingdom"        # 王国
    ORGANIZATION = "organization"  # 组织
    FAMILY = "family"          # 家族


class ArtifactType(str, Enum):
    """物品类型"""
    WEAPON = "weapon"          # 武器
    TREASURE = "treasure"      # 宝物
    TOOL = "tool"              # 工具
    MATERIAL = "material"      # 材料


class CreatureType(str, Enum):
    """生物类型"""
    RACE = "race"              # 种族
    BEAST = "beast"            # 野兽
    SPIRIT = "spirit"          # 灵体
    MONSTER = "monster"        # 怪物


class PowerSystemType(str, Enum):
    """力量体系类型"""
    CULTIVATION = "cultivation"  # 修仙
    MAGIC = "magic"              # 魔法
    TECHNOLOGY = "technology"    # 科技
    MARTIAL = "martial"          # 武道
    NONE = "none"                # 无


# ============================================================================
# 时代与历史相关模型
# ============================================================================

class HistoricalEvent(BaseModel):
    """历史事件"""
    name: str = Field(..., description="事件名称")
    time: str = Field(..., description="发生时间")
    description: str = Field(..., description="事件描述")
    impact: str = Field(..., description="对世界的影响")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "time": self.time,
            "description": self.description,
            "impact": self.impact
        }


class Era(BaseModel):
    """时代设定"""
    period_type: PeriodType = Field(PeriodType.FANTASY, description="时代类型")
    period_name: str = Field("", description="时代名称")
    time_description: str = Field("", description="时间描述")
    historical_events: List[HistoricalEvent] = Field(default_factory=list, description="历史事件")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "period_type": self.period_type.value,
            "period_name": self.period_name,
            "time_description": self.time_description,
            "historical_events": [e.to_dict() for e in self.historical_events]
        }


# ============================================================================
# 地理相关模型
# ============================================================================

class Region(BaseModel):
    """区域"""
    name: str = Field(..., description="区域名称")
    region_type: RegionType = Field(..., description="区域类型")
    description: str = Field("", description="环境描述")
    climate: str = Field("", description="气候特征")
    significance: str = Field("", description="在故事中的重要性")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": self.region_type.value,
            "description": self.description,
            "climate": self.climate,
            "significance": self.significance
        }


class Location(BaseModel):
    """重要地点"""
    name: str = Field(..., description="地点名称")
    location_type: LocationType = Field(..., description="地点类型")
    region: str = Field("", description="所属区域")
    description: str = Field("", description="描述")
    visual_description: str = Field("", description="视觉描述")
    atmosphere: str = Field("", description="氛围")
    significance: str = Field("", description="故事中的重要性")
    first_appearance: Optional[int] = Field(None, description="首次出现章节")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": self.location_type.value,
            "region": self.region,
            "description": self.description,
            "visual_description": self.visual_description,
            "atmosphere": self.atmosphere,
            "significance": self.significance,
            "first_appearance": self.first_appearance
        }


class Geography(BaseModel):
    """地理设定"""
    world_scope: str = Field("", description="世界范围")
    main_regions: List[Region] = Field(default_factory=list, description="主要区域")
    special_locations: List[Location] = Field(default_factory=list, description="特殊地点")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "world_scope": self.world_scope,
            "main_regions": [r.to_dict() for r in self.main_regions],
            "special_locations": [l.to_dict() for l in self.special_locations]
        }


# ============================================================================
# 社会体系相关模型
# ============================================================================

class SocialClass(BaseModel):
    """社会阶层"""
    name: str = Field(..., description="阶层名称")
    characteristics: str = Field("", description="特征描述")
    population_ratio: str = Field("", description="大致比例")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "characteristics": self.characteristics,
            "population_ratio": self.population_ratio
        }


class EconomySystem(BaseModel):
    """经济体系"""
    currency: str = Field("", description="货币体系")
    trade_goods: List[str] = Field(default_factory=list, description="重要商品")
    occupations: List[str] = Field(default_factory=list, description="常见职业")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "currency": self.currency,
            "trade_goods": self.trade_goods,
            "occupations": self.occupations
        }


class CulturalPractice(BaseModel):
    """文化习俗"""
    name: str = Field(..., description="习俗名称")
    practice_type: str = Field("custom", description="类型: festival/ritual/taboo/custom")
    description: str = Field("", description="描述")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": self.practice_type,
            "description": self.description
        }


class Society(BaseModel):
    """社会体系"""
    political_structure: str = Field("", description="政治结构描述")
    social_classes: List[SocialClass] = Field(default_factory=list, description="社会阶层")
    economy: Optional[EconomySystem] = Field(None, description="经济体系")
    cultural_practices: List[CulturalPractice] = Field(default_factory=list, description="文化习俗")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "political_structure": self.political_structure,
            "social_classes": [sc.to_dict() for sc in self.social_classes],
            "economy": self.economy.to_dict() if self.economy else None,
            "cultural_practices": [cp.to_dict() for cp in self.cultural_practices]
        }


# ============================================================================
# 力量体系相关模型
# ============================================================================

class PowerLevel(BaseModel):
    """力量等级"""
    level_number: int = Field(..., description="等级序号")
    name: str = Field(..., description="等级名称")
    description: str = Field("", description="等级描述")
    abilities: List[str] = Field(default_factory=list, description="该等级能力")
    requirements: str = Field("", description="晋级条件")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "level_number": self.level_number,
            "name": self.name,
            "description": self.description,
            "abilities": self.abilities,
            "requirements": self.requirements
        }


class Ability(BaseModel):
    """特殊能力/技能"""
    name: str = Field(..., description="技能/法术名称")
    ability_type: str = Field("", description="类型")
    effect: str = Field("", description="效果")
    user: str = Field("", description="使用者")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": self.ability_type,
            "effect": self.effect,
            "user": self.user
        }


class PowerSystem(BaseModel):
    """力量体系"""
    system_type: PowerSystemType = Field(PowerSystemType.NONE, description="体系类型")
    system_name: str = Field("", description="体系名称")
    power_source: str = Field("", description="力量来源")
    levels: List[PowerLevel] = Field(default_factory=list, description="等级列表")
    special_abilities: List[Ability] = Field(default_factory=list, description="特殊能力")
    rules_and_limits: List[str] = Field(default_factory=list, description="规则与限制")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "system_type": self.system_type.value,
            "system_name": self.system_name,
            "power_source": self.power_source,
            "levels": [l.to_dict() for l in self.levels],
            "special_abilities": [a.to_dict() for a in self.special_abilities],
            "rules_and_limits": self.rules_and_limits
        }


# ============================================================================
# 势力组织模型
# ============================================================================

class Faction(BaseModel):
    """势力组织"""
    name: str = Field(..., description="势力名称")
    faction_type: FactionType = Field(..., description="势力类型")
    description: str = Field("", description="描述")
    power_level: str = Field("", description="势力等级")
    territory: str = Field("", description="势力范围")
    leader: str = Field("", description="领导者")
    key_members: List[str] = Field(default_factory=list, description="重要成员")
    allies: List[str] = Field(default_factory=list, description="盟友")
    enemies: List[str] = Field(default_factory=list, description="敌对势力")
    signature_elements: List[str] = Field(default_factory=list, description="标志性元素")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": self.faction_type.value,
            "description": self.description,
            "power_level": self.power_level,
            "territory": self.territory,
            "leader": self.leader,
            "key_members": self.key_members,
            "allies": self.allies,
            "enemies": self.enemies,
            "signature_elements": self.signature_elements
        }


# ============================================================================
# 重要物品模型
# ============================================================================

class Artifact(BaseModel):
    """重要物品"""
    name: str = Field(..., description="物品名称")
    artifact_type: ArtifactType = Field(..., description="物品类型")
    rarity: str = Field("", description="稀有度")
    description: str = Field("", description="描述")
    visual_description: str = Field("", description="外观描述")
    abilities: List[str] = Field(default_factory=list, description="能力/效果")
    owner: str = Field("", description="拥有者")
    significance: str = Field("", description="重要性")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": self.artifact_type.value,
            "rarity": self.rarity,
            "description": self.description,
            "visual_description": self.visual_description,
            "abilities": self.abilities,
            "owner": self.owner,
            "significance": self.significance
        }


# ============================================================================
# 生物/种族模型
# ============================================================================

class Creature(BaseModel):
    """生物/种族"""
    name: str = Field(..., description="种族/生物名称")
    creature_type: CreatureType = Field(..., description="类型")
    description: str = Field("", description="描述")
    visual_description: str = Field("", description="外观描述")
    abilities: List[str] = Field(default_factory=list, description="特殊能力")
    habitat: str = Field("", description="栖息地")
    relation_to_humans: str = Field("", description="与人类关系")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": self.creature_type.value,
            "description": self.description,
            "visual_description": self.visual_description,
            "abilities": self.abilities,
            "habitat": self.habitat,
            "relation_to_humans": self.relation_to_humans
        }


# ============================================================================
# 语言术语模型
# ============================================================================

class Honorific(BaseModel):
    """称谓"""
    term: str = Field(..., description="称谓")
    usage: str = Field("", description="使用场景")
    social_level: str = Field("", description="对应社会等级")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "term": self.term,
            "usage": self.usage,
            "social_level": self.social_level
        }


class Term(BaseModel):
    """专有名词"""
    term: str = Field(..., description="术语")
    meaning: str = Field("", description="含义")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "term": self.term,
            "meaning": self.meaning
        }


class LanguageTerms(BaseModel):
    """语言术语"""
    honorifics: List[Honorific] = Field(default_factory=list, description="称谓体系")
    special_terms: List[Term] = Field(default_factory=list, description="专有名词")
    speech_style: str = Field("", description="整体语言风格")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "honorifics": [h.to_dict() for h in self.honorifics],
            "special_terms": [t.to_dict() for t in self.special_terms],
            "speech_style": self.speech_style
        }


# ============================================================================
# 视觉指南模型
# ============================================================================

class VisualGuidelines(BaseModel):
    """视觉指南"""
    overall_aesthetic: str = Field("", description="整体美学风格")
    architecture_style: str = Field("", description="建筑风格")
    clothing_style: str = Field("", description="服饰风格")
    weapon_style: str = Field("", description="武器风格")
    color_palette: List[str] = Field(default_factory=list, description="主色调")
    lighting_atmosphere: str = Field("", description="光影氛围")
    reference_inspirations: List[str] = Field(default_factory=list, description="参考灵感来源")
    aesthetic_keywords: List[str] = Field(default_factory=list, description="美学关键词")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "overall_aesthetic": self.overall_aesthetic,
            "architecture_style": self.architecture_style,
            "clothing_style": self.clothing_style,
            "weapon_style": self.weapon_style,
            "color_palette": self.color_palette,
            "lighting_atmosphere": self.lighting_atmosphere,
            "reference_inspirations": self.reference_inspirations,
            "aesthetic_keywords": self.aesthetic_keywords
        }


# ============================================================================
# 章节级分析中间结果
# ============================================================================

@dataclass
class ChapterWorldbuildingClues:
    """
    章节世界观线索（第一层提取）
    
    用于存储从单个章节提取的世界观相关信息片段。
    """
    chapter_id: int                                              # 章节编号
    chapter_title: str = ""                                      # 章节标题
    
    # 地点相关
    locations_mentioned: List[Dict] = field(default_factory=list)
    # [{"name": "青云宗", "description": "山巅宗门，云雾缭绕", "type": "sect"}]
    
    # 时间相关
    temporal_clues: List[str] = field(default_factory=list)
    # ["距离神魔大战已过千年", "正值灵气复苏之际"]
    
    # 力量体系相关
    power_mentions: List[Dict] = field(default_factory=list)
    # [{"level": "金丹期", "description": "可御剑飞行", "character": "张三"}]
    
    # 社会/文化相关
    social_clues: List[str] = field(default_factory=list)
    # ["宗门弟子分内门外门", "炼器师地位崇高"]
    
    # 物品相关
    artifact_mentions: List[Dict] = field(default_factory=list)
    # [{"name": "玄铁剑", "description": "通体漆黑", "owner": "主角"}]
    
    # 势力相关
    faction_mentions: List[Dict] = field(default_factory=list)
    # [{"name": "魔教", "description": "与正道对立"}]
    
    # 规则/法则相关
    rule_mentions: List[str] = field(default_factory=list)
    # ["境界压制一个大境界可碾压", "天道誓言不可违背"]
    
    # 视觉相关
    visual_descriptions: List[str] = field(default_factory=list)
    # ["宗门建筑飞檐斗拱", "弟子身着青色道袍"]
    
    # 置信度
    confidence: float = 0.5  # 0-1, 信息明确程度
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "chapter_id": self.chapter_id,
            "chapter_title": self.chapter_title,
            "locations_mentioned": self.locations_mentioned,
            "temporal_clues": self.temporal_clues,
            "power_mentions": self.power_mentions,
            "social_clues": self.social_clues,
            "artifact_mentions": self.artifact_mentions,
            "faction_mentions": self.faction_mentions,
            "rule_mentions": self.rule_mentions,
            "visual_descriptions": self.visual_descriptions,
            "confidence": self.confidence
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ChapterWorldbuildingClues":
        return cls(
            chapter_id=data.get("chapter_id", 0),
            chapter_title=data.get("chapter_title", ""),
            locations_mentioned=data.get("locations_mentioned", []),
            temporal_clues=data.get("temporal_clues", []),
            power_mentions=data.get("power_mentions", []),
            social_clues=data.get("social_clues", []),
            artifact_mentions=data.get("artifact_mentions", []),
            faction_mentions=data.get("faction_mentions", []),
            rule_mentions=data.get("rule_mentions", []),
            visual_descriptions=data.get("visual_descriptions", []),
            confidence=data.get("confidence", 0.5)
        )


@dataclass
class GroupWorldbuildingData:
    """
    分组世界观数据（第二层整合）
    
    用于存储一组章节的世界观分析，作为第三层全局合成的输入。
    """
    group_id: int                                                # 组编号
    chapter_range: List[int] = field(default_factory=list)       # [start, end]
    
    # 整合后的地点列表
    consolidated_locations: List[Dict] = field(default_factory=list)
    
    # 整合后的力量体系片段
    power_system_fragments: Dict = field(default_factory=dict)
    # {"levels": [...], "abilities": [...], "rules": [...]}
    
    # 整合后的势力信息
    faction_info: List[Dict] = field(default_factory=list)
    
    # 整合后的社会信息
    society_fragments: Dict = field(default_factory=dict)
    
    # 整合后的物品列表
    artifacts_list: List[Dict] = field(default_factory=list)
    
    # 时代/历史线索
    temporal_info: Dict = field(default_factory=dict)
    
    # 视觉风格关键词
    visual_keywords: List[str] = field(default_factory=list)
    
    # 矛盾/待确认项
    conflicts_or_uncertainties: List[str] = field(default_factory=list)
    # ["第3章说是三界，第8章说是九界"]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "group_id": self.group_id,
            "chapter_range": self.chapter_range,
            "consolidated_locations": self.consolidated_locations,
            "power_system_fragments": self.power_system_fragments,
            "faction_info": self.faction_info,
            "society_fragments": self.society_fragments,
            "artifacts_list": self.artifacts_list,
            "temporal_info": self.temporal_info,
            "visual_keywords": self.visual_keywords,
            "conflicts_or_uncertainties": self.conflicts_or_uncertainties
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GroupWorldbuildingData":
        return cls(
            group_id=data.get("group_id", 0),
            chapter_range=data.get("chapter_range", []),
            consolidated_locations=data.get("consolidated_locations", []),
            power_system_fragments=data.get("power_system_fragments", {}),
            faction_info=data.get("faction_info", []),
            society_fragments=data.get("society_fragments", {}),
            artifacts_list=data.get("artifacts_list", []),
            temporal_info=data.get("temporal_info", {}),
            visual_keywords=data.get("visual_keywords", []),
            conflicts_or_uncertainties=data.get("conflicts_or_uncertainties", [])
        )


# ============================================================================
# 元信息模型
# ============================================================================

class WorldbuildingMeta(BaseModel):
    """世界观元信息"""
    novel_type: str = Field("", description="小说类型")
    world_type: WorldType = Field(WorldType.FICTIONAL, description="世界类型")
    analysis_confidence: float = Field(0.5, description="分析置信度 0-1")
    extraction_notes: List[str] = Field(default_factory=list, description="提取备注")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "novel_type": self.novel_type,
            "world_type": self.world_type.value,
            "analysis_confidence": self.analysis_confidence,
            "extraction_notes": self.extraction_notes
        }


# ============================================================================
# 综合输出模型
# ============================================================================

class WorldbuildingData(BaseModel):
    """
    世界观数据 - 综合输出模型
    
    合并所有世界观分析的结果
    """
    # 元信息
    meta: WorldbuildingMeta = Field(default_factory=WorldbuildingMeta, description="元信息")
    
    # 时代设定
    era: Era = Field(default_factory=Era, description="时代设定")
    
    # 地理设定
    geography: Geography = Field(default_factory=Geography, description="地理设定")
    
    # 社会体系
    society: Society = Field(default_factory=Society, description="社会体系")
    
    # 力量体系
    power_system: PowerSystem = Field(default_factory=PowerSystem, description="力量体系")
    
    # 势力组织
    factions: List[Faction] = Field(default_factory=list, description="势力组织")
    
    # 重要地点（详细）
    locations: List[Location] = Field(default_factory=list, description="重要地点")
    
    # 重要物品
    artifacts: List[Artifact] = Field(default_factory=list, description="重要物品")
    
    # 生物种族
    creatures: List[Creature] = Field(default_factory=list, description="生物种族")
    
    # 语言术语
    language_and_terms: LanguageTerms = Field(default_factory=LanguageTerms, description="语言术语")
    
    # 视觉指南
    visual_guidelines: VisualGuidelines = Field(default_factory=VisualGuidelines, description="视觉指南")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "meta": self.meta.to_dict(),
            "era": self.era.to_dict(),
            "geography": self.geography.to_dict(),
            "society": self.society.to_dict(),
            "power_system": self.power_system.to_dict(),
            "factions": [f.to_dict() for f in self.factions],
            "locations": [l.to_dict() for l in self.locations],
            "artifacts": [a.to_dict() for a in self.artifacts],
            "creatures": [c.to_dict() for c in self.creatures],
            "language_and_terms": self.language_and_terms.to_dict(),
            "visual_guidelines": self.visual_guidelines.to_dict()
        }


# ============================================================================
# 状态管理
# ============================================================================

@dataclass
class WorldbuildingState:
    """世界观构建状态"""
    # 输入信息
    chapters_dir: Optional[str] = None
    chapter_count: int = 0
    
    # 分析配置
    chapters_per_group: int = 10
    num_groups: int = 0
    
    # 第一层结果
    chapter_clues: List[ChapterWorldbuildingClues] = field(default_factory=list)
    
    # 第二层结果
    group_data: List[GroupWorldbuildingData] = field(default_factory=list)
    
    # 最终结果
    worldbuilding_data: Optional[WorldbuildingData] = None
    
    # 处理进度
    processed_chapters: int = 0
    processed_groups: int = 0
    current_layer: int = 0  # 0=未开始, 1=章节提取, 2=分组整合, 3=全局合成
    
    # 人物数据（来自 CharacterAgent）
    characters: List[Dict[str, Any]] = field(default_factory=list)
    
    # 叙事数据（来自 NarrativeAgent）
    narrative: Optional[Dict[str, Any]] = None
    
    # 检测到的小说类型
    detected_novel_type: Optional[str] = None
    
    # 处理日志
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    # 输出
    output_file: Optional[str] = None
    
    def add_chapter_clues(self, clues: ChapterWorldbuildingClues):
        """添加章节线索"""
        # 检查是否已存在
        for i, c in enumerate(self.chapter_clues):
            if c.chapter_id == clues.chapter_id:
                self.chapter_clues[i] = clues
                return
        self.chapter_clues.append(clues)
        self.chapter_clues.sort(key=lambda x: x.chapter_id)
        self.processed_chapters = len(self.chapter_clues)
    
    def add_group_data(self, data: GroupWorldbuildingData):
        """添加分组数据"""
        for i, g in enumerate(self.group_data):
            if g.group_id == data.group_id:
                self.group_data[i] = data
                return
        self.group_data.append(data)
        self.group_data.sort(key=lambda x: x.group_id)
        self.processed_groups = len(self.group_data)
    
    def get_chapter_clues(self, chapter_id: int) -> Optional[ChapterWorldbuildingClues]:
        """获取指定章节的线索"""
        for c in self.chapter_clues:
            if c.chapter_id == chapter_id:
                return c
        return None
    
    def get_group_data(self, group_id: int) -> Optional[GroupWorldbuildingData]:
        """获取指定分组的数据"""
        for g in self.group_data:
            if g.group_id == group_id:
                return g
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "chapters_dir": self.chapters_dir,
            "chapter_count": self.chapter_count,
            "chapters_per_group": self.chapters_per_group,
            "num_groups": self.num_groups,
            "chapter_clues": [c.to_dict() for c in self.chapter_clues],
            "group_data": [g.to_dict() for g in self.group_data],
            "worldbuilding_data": self.worldbuilding_data.to_dict() if self.worldbuilding_data else None,
            "processed_chapters": self.processed_chapters,
            "processed_groups": self.processed_groups,
            "current_layer": self.current_layer,
            "characters_count": len(self.characters),
            "has_narrative": self.narrative is not None,
            "detected_novel_type": self.detected_novel_type,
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
            "layer_names": {0: "未开始", 1: "章节提取", 2: "分组整合", 3: "全局合成"},
            "detected_novel_type": self.detected_novel_type,
            "has_result": self.worldbuilding_data is not None
        }
        
        if self.worldbuilding_data:
            wb = self.worldbuilding_data
            summary["result"] = {
                "factions_count": len(wb.factions),
                "locations_count": len(wb.locations),
                "artifacts_count": len(wb.artifacts),
                "creatures_count": len(wb.creatures),
                "power_levels_count": len(wb.power_system.levels),
                "historical_events_count": len(wb.era.historical_events),
                "visual_keywords_count": len(wb.visual_guidelines.aesthetic_keywords)
            }
        
        return summary
    
    def reset(self):
        """重置状态"""
        self.chapters_dir = None
        self.chapter_count = 0
        self.chapters_per_group = 10
        self.num_groups = 0
        self.chapter_clues = []
        self.group_data = []
        self.worldbuilding_data = None
        self.processed_chapters = 0
        self.processed_groups = 0
        self.current_layer = 0
        self.characters = []
        self.narrative = None
        self.detected_novel_type = None
        self.messages = []
        self.errors = []
        self.output_file = None


# 别名导出（避免与 core.state.ArtifactType 冲突）
WorldArtifact = Artifact
WorldArtifactType = ArtifactType
