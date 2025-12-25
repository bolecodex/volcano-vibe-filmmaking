# 📖 叙事结构Agent架构设计

> Narrative Structure Agent - 合并情节分析与故事线分析

## 1. 概述

叙事结构Agent负责对小说文本进行深度叙事分析，整合原有的**情节分析**和**故事线分析**功能，输出完整的叙事结构数据，为后续剧本创作提供基础。

---

## 2. 架构图

### 2.1 Agent整体架构

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        叙事结构Agent (Narrative Agent)                       │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                          输入层 (Input Layer)                        │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐  │   │
│  │  │ 章节列表      │  │ 人物信息      │  │ 原文内容 (按需引用)       │  │   │
│  │  │ chapters[]   │  │ characters[] │  │ novel_content            │  │   │
│  │  └──────────────┘  └──────────────┘  └──────────────────────────┘  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                        分析引擎 (Analysis Engine)                    │   │
│  │                                                                      │   │
│  │   ┌─────────────────────┐        ┌─────────────────────┐           │   │
│  │   │  📊 情节分析模块     │        │  📈 故事线分析模块   │           │   │
│  │   │  (Plot Analysis)    │◄──────►│  (Storyline Analysis)│           │   │
│  │   │                     │  交叉   │                     │           │   │
│  │   │  • 幕结构识别       │  引用   │  • 主线提取         │           │   │
│  │   │  • 冲突点定位       │        │  • 支线梳理         │           │   │
│  │   │  • 情节节点标记     │        │  • 人物弧光分析     │           │   │
│  │   │  • 高潮/结局识别    │        │  • 时间线构建       │           │   │
│  │   └─────────────────────┘        └─────────────────────┘           │   │
│  │                     │                        │                      │   │
│  │                     └──────────┬─────────────┘                      │   │
│  │                                ▼                                     │   │
│  │                    ┌─────────────────────┐                          │   │
│  │                    │  🔗 结构整合器       │                          │   │
│  │                    │  (Structure Merger) │                          │   │
│  │                    │                     │                          │   │
│  │                    │  • 情节-故事线映射  │                          │   │
│  │                    │  • 一致性校验       │                          │   │
│  │                    │  • 叙事节奏分析     │                          │   │
│  │                    └─────────────────────┘                          │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                          输出层 (Output Layer)                       │   │
│  │                                                                      │   │
│  │  ┌────────────────────────────────────────────────────────────┐    │   │
│  │  │                  NarrativeStructure                         │    │   │
│  │  │  ┌─────────────────────┬─────────────────────────────────┐ │    │   │
│  │  │  │    情节分析结果      │        故事线分析结果            │ │    │   │
│  │  │  │  ──────────────     │      ─────────────────          │ │    │   │
│  │  │  │  • acts[]           │      • main_storyline           │ │    │   │
│  │  │  │  • conflicts[]      │      • sub_storylines[]         │ │    │   │
│  │  │  │  • plot_points[]    │      • character_arcs[]         │ │    │   │
│  │  │  │  • climax           │      • timeline[]               │ │    │   │
│  │  │  │  • resolution       │      • pov_structure            │ │    │   │
│  │  │  └─────────────────────┴─────────────────────────────────┘ │    │   │
│  │  └────────────────────────────────────────────────────────────┘    │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 数据流向图

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                              数据流向 (Data Flow)                             │
└──────────────────────────────────────────────────────────────────────────────┘

                    ┌─────────────────┐
                    │   Phase 1 状态   │
                    │  (Workflow State)│
                    └────────┬────────┘
                             │
            ┌────────────────┼────────────────┐
            ▼                ▼                ▼
    ┌───────────────┐ ┌───────────────┐ ┌───────────────┐
    │   chapters    │ │  characters   │ │ novel_content │
    │   章节数据     │ │   人物数据     │ │   原文内容     │
    └───────┬───────┘ └───────┬───────┘ └───────┬───────┘
            │                 │                 │
            └────────────────┬┴─────────────────┘
                             │
                             ▼
                   ┌─────────────────────┐
                   │   叙事结构Agent      │
                   │  (Narrative Agent)  │
                   └──────────┬──────────┘
                              │
         ┌────────────────────┼────────────────────┐
         ▼                    ▼                    ▼
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│  1. 幕结构分析   │  │  2. 故事线追踪   │  │  3. 节奏分析    │
│  (Act Analysis) │  │ (Storyline Track)│  │ (Pacing Analysis)│
│                 │  │                  │  │                  │
│ 输入: 全部章节  │  │ 输入: 人物+章节  │  │ 输入: 情节点    │
│ 输出: acts[]    │  │ 输出: storylines │  │ 输出: pacing    │
└────────┬────────┘  └────────┬─────────┘  └────────┬────────┘
         │                    │                     │
         └────────────────────┼─────────────────────┘
                              │
                              ▼
                   ┌─────────────────────┐
                   │    结果聚合与校验    │
                   │  (Merge & Validate) │
                   └──────────┬──────────┘
                              │
                              ▼
                   ┌─────────────────────┐
                   │ narrative_structure │
                   │     完整叙事结构     │
                   └──────────┬──────────┘
                              │
                              ▼
                   ┌─────────────────────┐
                   │   保存到文件系统     │
                   │  narrative.json     │
                   └─────────────────────┘
```

---

## 3. 核心模块详解

### 3.1 情节分析模块 (Plot Analysis)

```
┌─────────────────────────────────────────────────────────────────┐
│                      情节分析模块                                │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  输入: chapters[] (章节列表)                                     │
│                                                                 │
│  处理流程:                                                       │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  1. 幕结构识别 (Three-Act Structure)                     │   │
│  │     ┌─────────┐  ┌─────────┐  ┌─────────┐              │   │
│  │     │ 第一幕   │→│ 第二幕   │→│ 第三幕   │              │   │
│  │     │ 铺垫     │  │ 对抗     │  │ 解决     │              │   │
│  │     │ Setup   │  │Confronta-│  │Resolution│              │   │
│  │     │         │  │  tion    │  │          │              │   │
│  │     └─────────┘  └─────────┘  └─────────┘              │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  2. 情节节点标记 (Plot Points)                           │   │
│  │                                                          │   │
│  │     ○ 激励事件 (Inciting Incident)                       │   │
│  │     ○ 第一转折点 (First Plot Point)                      │   │
│  │     ○ 中点 (Midpoint)                                    │   │
│  │     ○ 第二转折点 (Second Plot Point)                     │   │
│  │     ○ 高潮 (Climax)                                      │   │
│  │     ○ 结局 (Resolution)                                  │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  3. 冲突识别 (Conflict Detection)                        │   │
│  │                                                          │   │
│  │     类型:                                                │   │
│  │     ├── 人物 vs 人物 (Character vs Character)           │   │
│  │     ├── 人物 vs 自我 (Character vs Self)                │   │
│  │     ├── 人物 vs 社会 (Character vs Society)             │   │
│  │     ├── 人物 vs 自然 (Character vs Nature)              │   │
│  │     └── 人物 vs 命运 (Character vs Fate)                │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  输出: PlotAnalysisResult                                       │
│        { acts[], conflicts[], plot_points[], climax, resolution }│
└─────────────────────────────────────────────────────────────────┘
```

### 3.2 故事线分析模块 (Storyline Analysis)

```
┌─────────────────────────────────────────────────────────────────┐
│                     故事线分析模块                               │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  输入: chapters[] + characters[]                                │
│                                                                 │
│  处理流程:                                                       │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  1. 故事线追踪                                           │   │
│  │                                                          │   │
│  │     主线 (Main Storyline)                                │   │
│  │     ════════════════════════════════════►               │   │
│  │                                                          │   │
│  │     支线A (Sub-storyline A)                              │   │
│  │     ──────────────┐      ┌──────────────►               │   │
│  │                   └──────┘                              │   │
│  │                                                          │   │
│  │     支线B (Sub-storyline B)                              │   │
│  │          ┌────────────────────┐                         │   │
│  │     ─────┘                    └─────────►               │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  2. 人物弧光分析 (Character Arcs)                        │   │
│  │                                                          │   │
│  │     角色A:  起点 ──变化1──变化2──变化3──► 终点           │   │
│  │             (初始状态)              (成长后状态)         │   │
│  │                                                          │   │
│  │     弧光类型:                                            │   │
│  │     ├── 正向弧光 (Positive Arc) - 成长型               │   │
│  │     ├── 负向弧光 (Negative Arc) - 堕落型               │   │
│  │     ├── 平坦弧光 (Flat Arc) - 坚守型                   │   │
│  │     └── 圆形弧光 (Circular Arc) - 回归型               │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  3. 时间线构建 (Timeline)                                │   │
│  │                                                          │   │
│  │     [事件1]──[事件2]──[事件3]──[事件4]──[事件5]          │   │
│  │        │        │        │        │        │            │   │
│  │      Ch.1     Ch.3     Ch.5     Ch.8     Ch.12          │   │
│  │                                                          │   │
│  │     时间标记: 绝对时间 / 相对时间 / 事件顺序             │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  4. 视角结构分析 (POV Structure)                         │   │
│  │                                                          │   │
│  │     ├── single (单一视角)                               │   │
│  │     │       └── 第一人称 / 第三人称有限                 │   │
│  │     │                                                    │   │
│  │     └── multiple (多视角)                               │   │
│  │             ├── 轮换视角 (Rotating POV)                 │   │
│  │             └── 全知视角 (Omniscient)                   │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  输出: StorylineAnalysisResult                                  │
│        { main_storyline, sub_storylines[], character_arcs[],    │
│          timeline[], pov_structure }                            │
└─────────────────────────────────────────────────────────────────┘
```

### 3.3 结构整合器 (Structure Merger)

```
┌─────────────────────────────────────────────────────────────────┐
│                       结构整合器                                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  功能:                                                          │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  1. 情节-故事线映射                                      │   │
│  │                                                          │   │
│  │     情节节点          故事线                             │   │
│  │     ──────────        ──────────                        │   │
│  │     激励事件    ◄───► 主线启动点                        │   │
│  │     第一转折    ◄───► 支线A引入                         │   │
│  │     中点        ◄───► 主线/支线交汇                     │   │
│  │     高潮        ◄───► 所有线索汇聚                      │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  2. 一致性校验                                           │   │
│  │                                                          │   │
│  │     ✓ 时间线连贯性                                       │   │
│  │     ✓ 人物出场与情节匹配                                 │   │
│  │     ✓ 故事线完整性（有始有终）                           │   │
│  │     ✓ 冲突解决匹配                                       │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  3. 叙事节奏分析                                         │   │
│  │                                                          │   │
│  │     节奏曲线:                                            │   │
│  │                           ╱╲                            │   │
│  │     紧张度 ↑      ╱╲    ╱  ╲   高潮                    │   │
│  │              ╱  ╲  ╱    ╲ ╱                            │   │
│  │           ──╱    ╲╱      ╲──────                       │   │
│  │                                                          │   │
│  │           开始    中段    高潮   结尾                    │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 4. 数据模型

### 4.1 输入数据模型

```python
# 输入: 来自前置Agent的数据
class NarrativeAgentInput(TypedDict):
    chapters: List[Chapter]           # 章节列表（来自章节Agent）
    characters: List[Character]       # 人物列表（来自人物Agent）
    novel_content: str                # 原文内容（按需引用）
```

### 4.2 输出数据模型

```python
from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum


# ============ 情节分析相关模型 ============

class ActType(Enum):
    """幕类型"""
    SETUP = "setup"           # 第一幕：铺垫
    CONFRONTATION = "confrontation"  # 第二幕：对抗
    RESOLUTION = "resolution"  # 第三幕：解决


class Act(BaseModel):
    """幕结构"""
    act_number: int = Field(..., description="幕号 (1/2/3)")
    act_type: ActType = Field(..., description="幕类型")
    start_chapter: int = Field(..., description="起始章节")
    end_chapter: int = Field(..., description="结束章节")
    summary: str = Field(..., description="本幕摘要")
    key_events: List[str] = Field(default_factory=list, description="关键事件")


class ConflictType(Enum):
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


class PlotPointType(Enum):
    """情节节点类型"""
    INCITING_INCIDENT = "inciting_incident"    # 激励事件
    FIRST_PLOT_POINT = "first_plot_point"      # 第一转折点
    MIDPOINT = "midpoint"                       # 中点
    SECOND_PLOT_POINT = "second_plot_point"    # 第二转折点
    CLIMAX = "climax"                           # 高潮
    RESOLUTION = "resolution"                   # 结局


class PlotPoint(BaseModel):
    """情节节点"""
    point_type: PlotPointType = Field(..., description="节点类型")
    chapter: int = Field(..., description="所在章节")
    description: str = Field(..., description="节点描述")
    impact: str = Field(..., description="对故事的影响")


# ============ 故事线分析相关模型 ============

class StorylineType(Enum):
    """故事线类型"""
    MAIN = "main"           # 主线
    ROMANTIC = "romantic"   # 感情线
    ADVENTURE = "adventure" # 冒险线
    MYSTERY = "mystery"     # 悬疑线
    GROWTH = "growth"       # 成长线
    OTHER = "other"         # 其他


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


class ArcType(Enum):
    """人物弧光类型"""
    POSITIVE = "positive"   # 正向弧光（成长）
    NEGATIVE = "negative"   # 负向弧光（堕落）
    FLAT = "flat"           # 平坦弧光（坚守）
    CIRCULAR = "circular"   # 圆形弧光（回归）


class CharacterArc(BaseModel):
    """人物弧光"""
    character_name: str = Field(..., description="角色名称")
    arc_type: ArcType = Field(..., description="弧光类型")
    initial_state: str = Field(..., description="初始状态")
    final_state: str = Field(..., description="最终状态")
    transformation_points: List[str] = Field(default_factory=list, description="转变节点")
    catalyst_events: List[str] = Field(default_factory=list, description="触发事件")


class TimelineEvent(BaseModel):
    """时间线事件"""
    event_name: str = Field(..., description="事件名称")
    chapter: int = Field(..., description="所在章节")
    time_marker: Optional[str] = Field(None, description="时间标记")
    related_characters: List[str] = Field(default_factory=list, description="相关人物")
    related_storylines: List[str] = Field(default_factory=list, description="相关故事线")


class POVStructure(Enum):
    """视角结构"""
    FIRST_PERSON = "first_person"           # 第一人称
    THIRD_PERSON_LIMITED = "third_limited"  # 第三人称有限
    THIRD_PERSON_OMNISCIENT = "third_omniscient"  # 第三人称全知
    MULTIPLE_POV = "multiple_pov"           # 多视角轮换


# ============ 综合输出模型 ============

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
```

---

## 5. 工具定义

```python
from langchain.tools import tool


@tool
def analyze_act_structure(chapters: List[dict]) -> dict:
    """
    分析小说的幕结构（三幕式）
    
    Args:
        chapters: 章节列表，包含标题和内容摘要
        
    Returns:
        幕结构分析结果，包含每幕的范围和特征
    """
    pass


@tool
def identify_plot_points(chapters: List[dict]) -> dict:
    """
    识别关键情节节点
    
    Args:
        chapters: 章节列表
        
    Returns:
        情节节点列表，标记激励事件、转折点、高潮等
    """
    pass


@tool
def extract_conflicts(chapters: List[dict], characters: List[dict]) -> dict:
    """
    提取故事中的冲突
    
    Args:
        chapters: 章节列表
        characters: 人物列表
        
    Returns:
        冲突列表，包含类型、双方、状态
    """
    pass


@tool
def trace_storylines(chapters: List[dict], characters: List[dict]) -> dict:
    """
    追踪主线和支线故事
    
    Args:
        chapters: 章节列表
        characters: 人物列表
        
    Returns:
        故事线列表，区分主线和支线
    """
    pass


@tool
def analyze_character_arcs(chapters: List[dict], characters: List[dict]) -> dict:
    """
    分析人物弧光（成长/变化轨迹）
    
    Args:
        chapters: 章节列表
        characters: 主要人物列表
        
    Returns:
        每个重要角色的弧光分析
    """
    pass


@tool
def build_timeline(chapters: List[dict]) -> dict:
    """
    构建故事时间线
    
    Args:
        chapters: 章节列表
        
    Returns:
        按时间顺序排列的事件列表
    """
    pass


@tool
def detect_pov_structure(chapters: List[dict]) -> dict:
    """
    检测叙事视角结构
    
    Args:
        chapters: 章节列表（包含内容）
        
    Returns:
        视角类型和视角人物
    """
    pass


@tool
def merge_narrative_analysis(
    plot_analysis: dict,
    storyline_analysis: dict
) -> dict:
    """
    合并情节分析和故事线分析结果
    
    Args:
        plot_analysis: 情节分析结果
        storyline_analysis: 故事线分析结果
        
    Returns:
        完整的叙事结构
    """
    pass
```

---

## 6. Agent提示词

```yaml
# config/prompts/narrative_prompts.yaml

narrative_agent:
  system_prompt: |
    你是专业的叙事结构分析师，专注于分析小说的故事架构。
    
    ## 任务
    综合分析小说的情节结构和故事线，输出完整的叙事结构数据。
    
    ## 分析维度
    
    ### 情节分析（Plot Analysis）
    1. **幕结构识别**
       - 第一幕（铺垫）：约占25%，建立世界观、引入人物、设置冲突
       - 第二幕（对抗）：约占50%，发展冲突、制造障碍、推进高潮
       - 第三幕（解决）：约占25%，高潮爆发、解决冲突、收束故事
    
    2. **情节节点标记**
       - 激励事件：打破平衡的第一个事件
       - 第一转折点：主角做出重要决定
       - 中点：故事方向发生重大变化
       - 第二转折点：最后的重大挫折
       - 高潮：最激烈的对抗
       - 结局：最终状态
    
    3. **冲突识别**
       - 标注冲突类型、双方、状态
       - 区分主要冲突和次要冲突
    
    ### 故事线分析（Storyline Analysis）
    1. **主线追踪**：核心故事的发展脉络
    2. **支线梳理**：感情线、成长线、悬疑线等
    3. **人物弧光**：主要角色的内心变化轨迹
    4. **时间线**：事件的时间顺序
    5. **视角结构**：叙事视角类型
    
    ## 工具使用顺序
    1. analyze_act_structure - 分析幕结构
    2. identify_plot_points - 识别情节节点
    3. extract_conflicts - 提取冲突
    4. trace_storylines - 追踪故事线
    5. analyze_character_arcs - 分析人物弧光
    6. build_timeline - 构建时间线
    7. detect_pov_structure - 检测视角
    8. merge_narrative_analysis - 合并结果
    
    ## 输出要求
    - 结构完整，涵盖所有分析维度
    - 数据准确，可追溯到原文章节
    - 格式规范，便于后续剧本创作使用
    
    ## 注意事项
    - 情节分析和故事线分析要相互验证
    - 关注故事的逻辑连贯性
    - 标记任何发现的叙事问题
```

---

## 7. 工作流集成

### 7.1 在主工作流中的位置

```
┌─────────────────────────────────────────────────────────────────┐
│                     Phase 1 工作流                               │
└─────────────────────────────────────────────────────────────────┘

  START
    │
    ▼
┌─────────────────┐
│  process_input  │
│    输入处理      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│analyze_chapters │
│   章节分析       │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│extract_characters│
│   人物提取       │
└────────┬────────┘
         │
         ▼
┌─────────────────┐      ┌─────────────────────────────────────┐
│analyze_narrative│◄────►│  叙事结构Agent                       │
│   叙事分析       │      │  (情节分析 + 故事线分析)             │
└────────┬────────┘      └─────────────────────────────────────┘
         │
         ▼
┌─────────────────┐
│build_worldview  │
│  世界观构建      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ review_analysis │
│    分析审核      │  ◄── 人工审核点
└────────┬────────┘
         │
         ▼
    NEXT PHASE
```

### 7.2 节点实现

```python
def analyze_narrative_node(state: NovelToAnimeState) -> dict:
    """
    叙事结构分析节点
    合并情节分析和故事线分析
    """
    from agents.analysis.narrative_agent import NarrativeAgent
    
    # 获取前置数据
    chapters = state.get("chapters", [])
    characters = state.get("characters", [])
    
    # 创建Agent并执行分析
    agent = NarrativeAgent()
    result = agent.analyze(
        chapters=chapters,
        characters=characters
    )
    
    return {
        "narrative_structure": result.model_dump(),
        "messages": [{
            "role": "system",
            "content": f"叙事结构分析完成：识别 {len(result.acts)} 幕结构，"
                      f"{len(result.plot_points)} 个情节节点，"
                      f"{len(result.sub_storylines) + 1} 条故事线，"
                      f"{len(result.character_arcs)} 个人物弧光"
        }]
    }
```

---

## 8. 输出示例

```json
{
  "narrative_structure": {
    "acts": [
      {
        "act_number": 1,
        "act_type": "setup",
        "start_chapter": 1,
        "end_chapter": 3,
        "summary": "主角在平凡的日常中遭遇异变，被卷入超自然事件",
        "key_events": ["发现古老手稿", "遇见神秘老人", "获得特殊能力"]
      },
      {
        "act_number": 2,
        "act_type": "confrontation",
        "start_chapter": 4,
        "end_chapter": 9,
        "summary": "主角踏上冒险之旅，面对重重阻碍和内心挣扎",
        "key_events": ["组建队伍", "首次战斗失利", "发现真相", "盟友背叛"]
      },
      {
        "act_number": 3,
        "act_type": "resolution",
        "start_chapter": 10,
        "end_chapter": 12,
        "summary": "最终决战，主角完成成长，解决核心冲突",
        "key_events": ["最终对决", "牺牲与胜利", "新的开始"]
      }
    ],
    "conflicts": [
      {
        "conflict_type": "character_vs_character",
        "parties": ["主角", "反派"],
        "description": "争夺上古神器的控制权",
        "introduced_chapter": 2,
        "resolved_chapter": 11,
        "is_main_conflict": true
      }
    ],
    "plot_points": [
      {
        "point_type": "inciting_incident",
        "chapter": 1,
        "description": "主角发现藏在阁楼的神秘手稿",
        "impact": "打破日常，开启冒险"
      },
      {
        "point_type": "climax",
        "chapter": 11,
        "description": "主角与反派在神殿进行最终对决",
        "impact": "决定世界命运的关键一战"
      }
    ],
    "climax": "第11章：神殿之战，主角牺牲一切力量封印邪神",
    "resolution": "第12章：世界恢复和平，主角以普通人身份开始新生活",
    "main_storyline": {
      "name": "封印邪神",
      "storyline_type": "main",
      "description": "主角获得力量、成长、最终封印邪神的主线故事",
      "main_characters": ["主角", "导师", "反派"],
      "start_chapter": 1,
      "end_chapter": 12,
      "is_resolved": true
    },
    "sub_storylines": [
      {
        "name": "青梅竹马的情感线",
        "storyline_type": "romantic",
        "description": "主角与青梅竹马从误解到相互理解的感情发展",
        "main_characters": ["主角", "女主"],
        "start_chapter": 1,
        "end_chapter": 12,
        "is_resolved": true
      }
    ],
    "character_arcs": [
      {
        "character_name": "主角",
        "arc_type": "positive",
        "initial_state": "普通高中生，胆小怕事，逃避责任",
        "final_state": "成熟的守护者，勇敢担当，牺牲自我",
        "transformation_points": ["获得力量", "导师牺牲", "接受使命"],
        "catalyst_events": ["发现手稿", "目睹村庄毁灭", "导师遗言"]
      }
    ],
    "timeline": [
      {"event_name": "发现手稿", "chapter": 1, "time_marker": "故事开始"},
      {"event_name": "最终决战", "chapter": 11, "time_marker": "三个月后"}
    ],
    "pov_structure": "third_limited",
    "total_chapters_analyzed": 12,
    "analysis_notes": ["故事节奏紧凑", "人物成长线完整"]
  }
}
```

---

## 9. 相关文档

- [总体架构设计](./novel_to_anime_architecture_guide.md)
- [人物提取Agent架构](./character_agent_architecture.md)
- [数据流图](../agents/character_agent/data_flow_diagram.md)

---

*文档版本: 1.0.0 | 更新日期: 2024-12*

