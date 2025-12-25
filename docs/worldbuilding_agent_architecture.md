# 🌍 世界观构建Agent架构设计

> Worldbuilding Agent - 从小说中提取和构建完整的故事世界设定

## 1. 概述

世界观构建Agent负责从小说文本中提取和构建完整的**故事世界设定**，包括时空背景、社会体系、力量规则、重要元素等，为后续Phase 2剧本创作和Phase 3视觉制作提供设定基础。

### 1.1 核心价值

| 下游需求 | 依赖的世界观信息 |
|---------|----------------|
| 场景绘制Agent | 地理环境、建筑风格、场景氛围 |
| 角色设计Agent | 服饰风格、武器装备、时代特征 |
| 分镜设计Agent | 科技水平、交通工具、战斗方式 |
| 对白优化Agent | 语言风格、称谓体系、禁忌用语 |

### 1.2 输入输出

```
输入: chapters/ (章节文件) + characters.json (人物数据)
输出: worldbuilding.json (世界观设定)
```

---

## 2. 架构图

### 2.1 Agent整体架构

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      世界观构建Agent (Worldbuilding Agent)                   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                          输入层 (Input Layer)                        │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐  │   │
│  │  │ 章节列表      │  │ 人物信息      │  │ 原文内容 (按需引用)       │  │   │
│  │  │ chapters[]   │  │ characters[] │  │ chapter_files/           │  │   │
│  │  └──────────────┘  └──────────────┘  └──────────────────────────┘  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                       分析引擎 (Analysis Engine)                     │   │
│  │                                                                      │   │
│  │   ┌────────────────────┐    ┌────────────────────┐                 │   │
│  │   │  🕐 时空分析模块    │    │  🏛️ 社会分析模块    │                 │   │
│  │   │  (Temporal-Spatial)│    │  (Social System)   │                 │   │
│  │   │                    │    │                    │                 │   │
│  │   │  • 时代背景识别    │    │  • 权力结构分析    │                 │   │
│  │   │  • 地理环境提取    │    │  • 势力派系梳理    │                 │   │
│  │   │  • 历史事件追溯    │    │  • 文化习俗提取    │                 │   │
│  │   └─────────┬──────────┘    └──────────┬─────────┘                 │   │
│  │             │                          │                            │   │
│  │             │    ┌─────────────────────┘                            │   │
│  │             │    │                                                  │   │
│  │             ▼    ▼                                                  │   │
│  │   ┌────────────────────┐    ┌────────────────────┐                 │   │
│  │   │  ⚡ 规则分析模块    │    │  🎨 视觉分析模块    │                 │   │
│  │   │  (Rule System)     │    │  (Visual Guide)    │                 │   │
│  │   │                    │    │                    │                 │   │
│  │   │  • 力量体系解析    │    │  • 建筑风格提取    │                 │   │
│  │   │  • 战斗规则梳理    │    │  • 服饰特征识别    │                 │   │
│  │   │  • 世界法则总结    │    │  • 色彩美学分析    │                 │   │
│  │   └─────────┬──────────┘    └──────────┬─────────┘                 │   │
│  │             │                          │                            │   │
│  │             └──────────┬───────────────┘                            │   │
│  │                        ▼                                            │   │
│  │            ┌─────────────────────┐                                  │   │
│  │            │  🔗 世界观整合器     │                                  │   │
│  │            │ (World Synthesizer) │                                  │   │
│  │            │                     │                                  │   │
│  │            │  • 设定一致性校验   │                                  │   │
│  │            │  • 矛盾点消解      │                                  │   │
│  │            │  • 缺失补全推断    │                                  │   │
│  │            └─────────────────────┘                                  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                          输出层 (Output Layer)                       │   │
│  │                                                                      │   │
│  │  ┌────────────────────────────────────────────────────────────┐    │   │
│  │  │                    WorldbuildingData                        │    │   │
│  │  │  ┌───────────────────────┬────────────────────────────┐   │    │   │
│  │  │  │     基础设定           │         规则系统            │   │    │   │
│  │  │  │  ──────────────       │      ─────────────────     │   │    │   │
│  │  │  │  • era (时代)         │      • power_system        │   │    │   │
│  │  │  │  • geography (地理)   │      • combat_rules        │   │    │   │
│  │  │  │  • society (社会)     │      • world_laws          │   │    │   │
│  │  │  │  • history (历史)     │      • restrictions        │   │    │   │
│  │  │  ├───────────────────────┼────────────────────────────┤   │    │   │
│  │  │  │     重要元素           │         视觉指南            │   │    │   │
│  │  │  │  ──────────────       │      ─────────────────     │   │    │   │
│  │  │  │  • locations[]        │      • architecture_style  │   │    │   │
│  │  │  │  • artifacts[]        │      • clothing_style      │   │    │   │
│  │  │  │  • factions[]         │      • color_palette       │   │    │   │
│  │  │  │  • creatures[]        │      • aesthetic_keywords  │   │    │   │
│  │  │  └───────────────────────┴────────────────────────────┘   │    │   │
│  │  └────────────────────────────────────────────────────────────┘    │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 数据流向图（分层处理策略）

与叙事Agent类似，采用**分层压缩 + 分批处理 + 渐进合成**策略：

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                    数据流向 - 分层处理策略 (Hierarchical Processing)          │
└──────────────────────────────────────────────────────────────────────────────┘

                    ┌─────────────────┐
                    │   Phase 1 状态   │
                    │  (Workflow State)│
                    └────────┬────────┘
                             │
     ┌───────────────────────┼───────────────────────┐
     ▼                       ▼                       ▼
┌──────────────┐     ┌──────────────┐     ┌────────────────────┐
│  chapters[]  │     │ characters[] │     │   chapter_files/   │
│  章节元数据   │     │   人物数据    │     │   原文文件(按需读)  │
│ (标题/摘要)  │     │ (势力/能力)  │     │                    │
└──────┬───────┘     └──────┬───────┘     └─────────┬──────────┘
       │                    │                       │
       │    ╔═══════════════╧═══════════════╗      │
       │    ║  世界观信息分散在全文各处       ║      │
       │    ║  需要逐章提取 + 全局整合        ║      │
       │    ╚═══════════════╤═══════════════╝      │
       │                    │                       │
       ▼                    ▼                       ▼
┌─────────────────────────────────────────────────────────────────┐
│               第一层：章节级世界观线索提取 (Per-Chapter)          │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  并行处理每个章节，提取世界观相关信息片段                  │   │
│  │                                                          │   │
│  │   Ch.1 ──► 地点描述 + 时代线索 + 社会背景片段            │   │
│  │   Ch.2 ──► 力量体系描述 + 势力信息 + 物品描述            │   │
│  │   ...                                                    │   │
│  │   Ch.N ──► 历史背景 + 规则说明 + 文化习俗                │   │
│  │                                                          │   │
│  │  输入: 单章原文 (约 3K-8K tokens)                        │   │
│  │  输出: ChapterWorldbuildingClues (约 300-800 tokens)    │   │
│  │                                                          │   │
│  │  提取维度:                                               │   │
│  │  ├── 地点/场景描述 (locations)                          │   │
│  │  ├── 时间/时代线索 (temporal_clues)                     │   │
│  │  ├── 力量/能力描述 (power_mentions)                     │   │
│  │  ├── 社会/文化信息 (social_clues)                       │   │
│  │  ├── 物品/器物描述 (artifact_mentions)                  │   │
│  │  └── 规则/法则说明 (rule_mentions)                      │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼ (章节级线索汇总)
┌─────────────────────────────────────────────────────────────────┐
│                 第二层：分组归纳整合 (Batch Consolidation)        │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  将章节分组，整合同类世界观信息，消除重复                  │   │
│  │                                                          │   │
│  │   组1 (Ch.1-10)  ──► 地点汇总 + 初步力量体系              │   │
│  │   组2 (Ch.11-20) ──► 势力关系 + 社会结构                  │   │
│  │   组3 (Ch.21-30) ──► 历史补充 + 规则完善                  │   │
│  │                                                          │   │
│  │  输入: 10章的世界观线索 (约 3K-8K tokens)                │   │
│  │  输出: GroupWorldbuildingData (约 1.5K tokens)           │   │
│  │                                                          │   │
│  │  处理重点:                                               │   │
│  │  ├── 合并同一地点的多次描述                              │   │
│  │  ├── 整合力量等级的不同描述                              │   │
│  │  ├── 梳理势力关系演变                                   │   │
│  │  └── 标记矛盾/待确认的设定                              │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼ (分组整合结果)
┌─────────────────────────────────────────────────────────────────┐
│                  第三层：全局合成 (Global Synthesis)              │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  合成所有分组结果，生成完整世界观设定                      │   │
│  │                                                          │   │
│  │   输入:                                                  │   │
│  │   ├── 所有分组的世界观数据                               │   │
│  │   ├── 人物列表 (用于校验势力归属)                        │   │
│  │   ├── 叙事结构 (用于历史时间线对齐)                      │   │
│  │   └── 小说类型/题材 (用于推断默认设定)                   │   │
│  │                                                          │   │
│  │   处理:                                                  │   │
│  │   ├── 1. 构建时代背景 (era)                             │   │
│  │   ├── 2. 绘制地理版图 (geography)                       │   │
│  │   ├── 3. 梳理社会结构 (society)                         │   │
│  │   ├── 4. 完善力量体系 (power_system)                    │   │
│  │   ├── 5. 整理重要地点 (locations)                       │   │
│  │   ├── 6. 汇总重要物品 (artifacts)                       │   │
│  │   ├── 7. 定义视觉风格 (visual_guidelines)               │   │
│  │   └── 8. 一致性校验 + 矛盾消解                          │   │
│  │                                                          │   │
│  │   输入: 约 10K-20K tokens (可控)                        │   │
│  │   输出: WorldbuildingData                               │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
                   ┌─────────────────────┐
                   │  worldbuilding.json │
                   │    完整世界观设定    │
                   └─────────────────────┘
```

### 2.3 模块协作图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      Phase 1: 文本分析阶段 - Agent协作                       │
└─────────────────────────────────────────────────────────────────────────────┘

                         ┌─────────────────┐
                         │  章节切割Agent   │
                         │ (Chapter Agent) │
                         └────────┬────────┘
                                  │ chapters/
                                  │ index.json
                                  ▼
        ┌─────────────────────────┼─────────────────────────┐
        │                         │                         │
        ▼                         ▼                         ▼
┌───────────────┐       ┌───────────────┐       ┌───────────────┐
│ 人物提取Agent  │       │ 叙事结构Agent  │       │ 世界观构建Agent │
│ (Character)   │       │ (Narrative)   │       │ (Worldbuilding)│
└───────┬───────┘       └───────┬───────┘       └───────┬───────┘
        │                       │                       │
        │ characters.json       │ narrative.json        │ worldbuilding.json
        │                       │                       │
        │         ┌─────────────┼───────────────────────┤
        │         │             │                       │
        │         ▼             │                       │
        │    ┌─────────┐        │                       │
        │    │ 数据交叉 │◄───────┘                       │
        │    │ 引用校验 │◄───────────────────────────────┘
        │    └────┬────┘
        │         │
        └─────────┼──────────────────────────────────────┐
                  │                                      │
                  ▼                                      ▼
        ┌─────────────────┐                   ┌─────────────────┐
        │   审核点 1       │                   │  analysis_report│
        │  (人工确认)      │                   │   分析报告汇总   │
        └─────────────────┘                   └─────────────────┘


数据依赖关系:
══════════════════════════════════════════════════════════════════════════════

┌─────────────────┐          ┌─────────────────┐
│  characters[]   │          │  narrative.json │
│    人物数据     │          │    叙事结构     │
└────────┬────────┘          └────────┬────────┘
         │                            │
         │ 提供:                      │ 提供:
         │ • 人物势力归属             │ • 时间线参考
         │ • 能力等级信息             │ • 重大事件节点
         │ • 人物外貌描述             │ • 地点出现顺序
         │                            │
         └──────────┬─────────────────┘
                    │
                    ▼
          ┌─────────────────┐
          │ 世界观构建Agent  │
          │ (Worldbuilding) │
          └────────┬────────┘
                   │
                   │ 输出:
                   │ • 时代背景设定
                   │ • 地理环境描述
                   │ • 力量体系定义
                   │ • 社会结构说明
                   │ • 视觉风格指南
                   │
                   ▼
         ┌──────────────────┐
         │ worldbuilding.json│
         └──────────────────┘
                   │
    ┌──────────────┼──────────────┐
    │              │              │
    ▼              ▼              ▼
┌────────┐   ┌────────┐   ┌────────┐
│ Phase2 │   │ Phase3 │   │ Phase3 │
│剧本创作│   │角色设计│   │场景绘制│
└────────┘   └────────┘   └────────┘
```

---

## 3. 数据模型

### 3.1 世界观数据结构 (WorldbuildingData)

```
WorldbuildingData
│
├── meta (元信息)
│   ├── novel_type: str              # 小说类型: "仙侠/玄幻/都市/科幻/历史"
│   ├── world_type: str              # 世界类型: "real/fictional/parallel"
│   ├── analysis_confidence: float   # 分析置信度 0-1
│   └── extraction_notes: List[str]  # 提取备注
│
├── era (时代设定)
│   ├── period_type: str             # "ancient/medieval/modern/future/fantasy"
│   ├── period_name: str             # 时代名称: "大唐盛世/末法时代"
│   ├── time_description: str        # 时间描述
│   └── historical_events: List[HistoricalEvent]
│       ├── name: str                # 事件名称
│       ├── time: str                # 发生时间
│       ├── description: str         # 事件描述
│       └── impact: str              # 对世界的影响
│
├── geography (地理设定)
│   ├── world_scope: str             # 世界范围: "单一大陆/多界/星际"
│   ├── main_regions: List[Region]   # 主要区域
│   │   ├── name: str                # 区域名称
│   │   ├── type: str                # 类型: "continent/country/city/realm"
│   │   ├── description: str         # 环境描述
│   │   ├── climate: str             # 气候特征
│   │   └── significance: str        # 在故事中的重要性
│   └── special_locations: List[Location]  # 特殊地点（见下）
│
├── society (社会体系)
│   ├── political_structure: str     # 政治结构描述
│   ├── social_classes: List[SocialClass]
│   │   ├── name: str                # 阶层名称
│   │   ├── characteristics: str     # 特征描述
│   │   └── population_ratio: str    # 大致比例
│   ├── economy: EconomySystem
│   │   ├── currency: str            # 货币体系
│   │   ├── trade_goods: List[str]   # 重要商品
│   │   └── occupations: List[str]   # 常见职业
│   └── cultural_practices: List[CulturalPractice]
│       ├── name: str                # 习俗名称
│       ├── type: str                # 类型: "festival/ritual/taboo/custom"
│       └── description: str         # 描述
│
├── power_system (力量体系)
│   ├── system_type: str             # "cultivation/magic/technology/martial/none"
│   ├── system_name: str             # 体系名称: "修仙/斗气/原力"
│   ├── power_source: str            # 力量来源
│   ├── levels: List[PowerLevel]
│   │   ├── level_number: int        # 等级序号
│   │   ├── name: str                # 等级名称
│   │   ├── description: str         # 等级描述
│   │   ├── abilities: List[str]     # 该等级能力
│   │   └── requirements: str        # 晋级条件
│   ├── special_abilities: List[Ability]
│   │   ├── name: str                # 技能/法术名称
│   │   ├── type: str                # 类型
│   │   ├── effect: str              # 效果
│   │   └── user: str                # 使用者(如特定角色专属)
│   └── rules_and_limits: List[str]  # 规则与限制
│
├── factions (势力组织)
│   └── List[Faction]
│       ├── name: str                # 势力名称
│       ├── type: str                # 类型: "sect/kingdom/organization/family"
│       ├── description: str         # 描述
│       ├── power_level: str         # 势力等级
│       ├── territory: str           # 势力范围
│       ├── leader: str              # 领导者
│       ├── key_members: List[str]   # 重要成员
│       ├── allies: List[str]        # 盟友
│       ├── enemies: List[str]       # 敌对势力
│       └── signature_elements: List[str]  # 标志性元素(服饰/徽章等)
│
├── locations (重要地点)
│   └── List[Location]
│       ├── name: str                # 地点名称
│       ├── type: str                # 类型: "city/sect/dungeon/realm/landmark"
│       ├── region: str              # 所属区域
│       ├── description: str         # 描述
│       ├── visual_description: str  # 视觉描述 (供场景设计)
│       ├── atmosphere: str          # 氛围
│       ├── significance: str        # 故事中的重要性
│       └── first_appearance: int    # 首次出现章节
│
├── artifacts (重要物品)
│   └── List[Artifact]
│       ├── name: str                # 物品名称
│       ├── type: str                # 类型: "weapon/treasure/tool/material"
│       ├── rarity: str              # 稀有度
│       ├── description: str         # 描述
│       ├── visual_description: str  # 外观描述
│       ├── abilities: List[str]     # 能力/效果
│       ├── owner: str               # 拥有者
│       └── significance: str        # 重要性
│
├── creatures (生物种族)
│   └── List[Creature]
│       ├── name: str                # 种族/生物名称
│       ├── type: str                # 类型: "race/beast/spirit/monster"
│       ├── description: str         # 描述
│       ├── visual_description: str  # 外观描述
│       ├── abilities: List[str]     # 特殊能力
│       ├── habitat: str             # 栖息地
│       └── relation_to_humans: str  # 与人类关系
│
├── language_and_terms (语言术语)
│   ├── honorifics: List[Honorific]  # 称谓体系
│   │   ├── term: str                # 称谓
│   │   ├── usage: str               # 使用场景
│   │   └── social_level: str        # 对应社会等级
│   ├── special_terms: List[Term]    # 专有名词
│   │   ├── term: str                # 术语
│   │   └── meaning: str             # 含义
│   └── speech_style: str            # 整体语言风格
│
└── visual_guidelines (视觉指南)
    ├── overall_aesthetic: str       # 整体美学风格
    ├── architecture_style: str      # 建筑风格
    ├── clothing_style: str          # 服饰风格
    ├── weapon_style: str            # 武器风格
    ├── color_palette: List[str]     # 主色调
    ├── lighting_atmosphere: str     # 光影氛围
    ├── reference_inspirations: List[str]  # 参考灵感来源
    └── aesthetic_keywords: List[str] # 美学关键词
```

### 3.2 章节级线索提取模型 (ChapterWorldbuildingClues)

```python
@dataclass
class ChapterWorldbuildingClues:
    """章节世界观线索（第一层提取）"""
    chapter_id: int                              # 章节编号
    chapter_title: str                           # 章节标题
    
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
```

### 3.3 分组整合模型 (GroupWorldbuildingData)

```python
@dataclass
class GroupWorldbuildingData:
    """分组世界观数据（第二层整合）"""
    group_id: int                                # 组编号
    chapter_range: List[int]                     # [start, end]
    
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
    
    # 视觉风格关键词
    visual_keywords: List[str] = field(default_factory=list)
    
    # 矛盾/待确认项
    conflicts_or_uncertainties: List[str] = field(default_factory=list)
    # ["第3章说是三界，第8章说是九界"]
```

---

## 4. 处理流程

### 4.1 状态机流程图

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                    世界观构建Agent 状态机 (State Machine)                     │
└──────────────────────────────────────────────────────────────────────────────┘

                    ┌─────────────┐
                    │   START     │
                    └──────┬──────┘
                           │
                           ▼
                    ┌─────────────┐
                    │  初始化检查  │
                    │ (Validation)│
                    └──────┬──────┘
                           │
              ┌────────────┼────────────┐
              │ 缺少依赖    │ 依赖就绪   │
              ▼            │            │
        ┌──────────┐       │            │
        │ 等待依赖  │       │            │
        │ (等待章节 │◄──────┘            │
        │  /人物)  │                     │
        └──────────┘                     │
                                         ▼
                              ┌─────────────────┐
                              │  Layer 1:       │
                              │  章节级线索提取  │
                              │  (Parallel)     │
                              └────────┬────────┘
                                       │
                    ┌──────────────────┼──────────────────┐
                    ▼                  ▼                  ▼
              ┌──────────┐      ┌──────────┐      ┌──────────┐
              │ Chapter 1│      │ Chapter 2│ ...  │ Chapter N│
              │ 线索提取  │      │ 线索提取  │      │ 线索提取  │
              └────┬─────┘      └────┬─────┘      └────┬─────┘
                   │                 │                 │
                   └─────────────────┼─────────────────┘
                                     │
                                     ▼
                              ┌─────────────────┐
                              │  Layer 2:       │
                              │  分组归纳整合    │
                              │  (Batch)        │
                              └────────┬────────┘
                                       │
                    ┌──────────────────┼──────────────────┐
                    ▼                  ▼                  ▼
              ┌──────────┐      ┌──────────┐      ┌──────────┐
              │ Group 1  │      │ Group 2  │ ...  │ Group M  │
              │ 整合     │      │ 整合      │      │ 整合     │
              └────┬─────┘      └────┬─────┘      └────┬─────┘
                   │                 │                 │
                   └─────────────────┼─────────────────┘
                                     │
                                     ▼
                              ┌─────────────────┐
                              │  Layer 3:       │
                              │  全局合成       │
                              │  (Synthesis)    │
                              └────────┬────────┘
                                       │
                                       ▼
                              ┌─────────────────┐
                              │  一致性校验     │
                              │  (Validation)   │
                              └────────┬────────┘
                                       │
                           ┌───────────┴───────────┐
                           │ 存在矛盾?              │
                           ├───────────┬───────────┤
                           ▼           │           ▼
                    ┌──────────┐       │    ┌──────────┐
                    │ 矛盾消解  │       │    │  通过    │
                    │ (Resolve)│       │    └────┬─────┘
                    └────┬─────┘       │         │
                         │             │         │
                         └─────────────┘         │
                                                 ▼
                                          ┌─────────────┐
                                          │  保存输出   │
                                          │ worldbuilding│
                                          │   .json     │
                                          └──────┬──────┘
                                                 │
                                                 ▼
                                          ┌─────────────┐
                                          │    END      │
                                          └─────────────┘
```

### 4.2 并发处理架构

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                         并发处理架构 (Concurrent Processing)                  │
└──────────────────────────────────────────────────────────────────────────────┘

                              ┌─────────────────┐
                              │   Orchestrator   │
                              │   (主控节点)      │
                              └────────┬────────┘
                                       │
            ┌──────────────────────────┼──────────────────────────┐
            │                          │                          │
            │     Send API             │                          │
            │                          │                          │
            ▼                          ▼                          ▼
    ┌──────────────┐          ┌──────────────┐          ┌──────────────┐
    │   Worker 1   │          │   Worker 2   │          │   Worker N   │
    │ ──────────── │          │ ──────────── │          │ ──────────── │
    │              │          │              │          │              │
    │  Chapter 1   │          │  Chapter 2   │    ...   │  Chapter N   │
    │  线索提取    │          │  线索提取    │          │  线索提取    │
    │              │          │              │          │              │
    │  ┌────────┐  │          │  ┌────────┐  │          │  ┌────────┐  │
    │  │ LLM    │  │          │  │ LLM    │  │          │  │ LLM    │  │
    │  │ Call   │  │          │  │ Call   │  │          │  │ Call   │  │
    │  └────────┘  │          │  └────────┘  │          │  └────────┘  │
    └──────┬───────┘          └──────┬───────┘          └──────┬───────┘
           │                         │                         │
           │ ChapterClues           │ ChapterClues            │ ChapterClues
           │                         │                         │
           └─────────────────────────┼─────────────────────────┘
                                     │
                                     ▼
                              ┌─────────────────┐
                              │    Reducer      │
                              │  (结果汇总节点)  │
                              │                 │
                              │  收集所有章节    │
                              │  线索结果        │
                              └────────┬────────┘
                                       │
                                       ▼
                              ┌─────────────────┐
                              │  继续下一层     │
                              │  分组处理...    │
                              └─────────────────┘


并发策略:
══════════════════════════════════════════════════════════════════════════════

Layer 1 (章节级):
  - 最大并发: min(章节数, 10)
  - 每个Worker处理1个章节
  - 使用 asyncio.gather() 或 LangGraph Send API

Layer 2 (分组级):  
  - 最大并发: min(分组数, 5)
  - 每个Worker处理1个分组 (10章的整合结果)

Layer 3 (全局):
  - 串行处理
  - 单次LLM调用完成合成
```

---

## 5. Prompt 设计

### 5.1 第一层：章节线索提取 Prompt

```
SYSTEM:
你是一个世界观分析专家，负责从小说章节中提取世界观相关信息。

请从给定章节中提取以下类型的世界观线索：
1. 地点/场景：名称、描述、类型
2. 时间/时代：时间线索、历史事件
3. 力量体系：等级、能力、规则
4. 社会结构：阶层、文化、习俗
5. 物品/器物：名称、外观、能力
6. 势力组织：名称、关系、特征
7. 视觉元素：建筑、服饰、色彩

注意事项：
- 只提取本章明确描述的信息，不要推测
- 如果某类信息在本章没有出现，留空即可
- 注意记录视觉相关的描述（颜色、形状、材质等）
- 标注信息的置信度（明确描述=高，侧面提及=中，隐约暗示=低）

USER:
章节编号: {chapter_id}
章节标题: {chapter_title}
章节内容:
{chapter_content}

请以JSON格式输出提取的世界观线索。
```

### 5.2 第二层：分组整合 Prompt

```
SYSTEM:
你是一个世界观整合专家，负责将多个章节的世界观线索整合归纳。

任务：
1. 合并同一地点/人物/物品的多次描述
2. 整合力量体系的不同片段
3. 梳理势力关系
4. 标注矛盾或不一致的地方
5. 提炼视觉风格关键词

整合原则：
- 后出现的描述可能比前面更完整，但不一定更准确
- 遇到矛盾时，记录下来而不是随意选择
- 注意信息的递进关系（如：力量等级逐渐揭示）

USER:
分组: 第{group_id}组 (章节 {start_chapter} - {end_chapter})

章节线索汇总:
{chapter_clues_list}

人物数据参考:
{characters_summary}

请整合这些章节的世界观信息，输出 GroupWorldbuildingData。
```

### 5.3 第三层：全局合成 Prompt

```
SYSTEM:
你是一个世界观架构师，负责构建完整、一致的故事世界设定。

任务：
基于所有分组的世界观数据，构建完整的 WorldbuildingData。

构建要求：

1. 时代设定 (era):
   - 确定时代类型（古代/现代/未来/架空）
   - 提取历史背景和重大事件
   - 建立时间线

2. 地理设定 (geography):
   - 确定世界范围（单一世界/多界/星际）
   - 梳理区域关系
   - 标注重要地点

3. 社会体系 (society):
   - 确定政治结构
   - 梳理社会阶层
   - 提取文化习俗

4. 力量体系 (power_system):
   - 确定体系类型
   - 完善等级结构
   - 明确规则限制

5. 势力组织 (factions):
   - 整理势力列表
   - 明确关系网络
   - 标注标志性元素

6. 重要元素:
   - 地点详情
   - 物品详情
   - 生物/种族

7. 视觉指南 (visual_guidelines):
   - 提炼整体美学风格
   - 明确建筑/服饰风格
   - 确定色彩基调
   - 列出美学关键词

一致性检查：
- 力量等级是否连贯
- 势力关系是否自洽
- 时间线是否合理
- 视觉风格是否统一

USER:
小说类型: {novel_type}
总章节数: {total_chapters}

分组世界观数据:
{group_worldbuilding_list}

人物数据:
{characters_data}

叙事结构参考:
{narrative_summary}

请构建完整的 WorldbuildingData。
```

---

## 6. 工具定义

### 6.1 工具列表

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         世界观构建Agent 工具列表                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  📖 读取工具 (Read Tools)                                                   │
│  ─────────────────────────────────────────────────────────────────────────  │
│  • read_chapter_file          读取指定章节原文                              │
│  • read_characters_data       读取人物数据 (characters.json)                │
│  • read_narrative_data        读取叙事结构 (narrative.json)                 │
│  • read_chapters_index        读取章节索引 (index.json)                     │
│                                                                             │
│  🔍 分析工具 (Analysis Tools)                                               │
│  ─────────────────────────────────────────────────────────────────────────  │
│  • extract_chapter_clues      从单章提取世界观线索                          │
│  • consolidate_group_data     整合分组世界观数据                            │
│  • synthesize_worldbuilding   合成完整世界观                                 │
│  • validate_consistency       校验设定一致性                                 │
│                                                                             │
│  💾 写入工具 (Write Tools)                                                  │
│  ─────────────────────────────────────────────────────────────────────────  │
│  • save_worldbuilding_data    保存世界观数据到 worldbuilding.json           │
│  • save_intermediate_state    保存中间状态 (支持断点续传)                    │
│                                                                             │
│  🔧 辅助工具 (Utility Tools)                                                │
│  ─────────────────────────────────────────────────────────────────────────  │
│  • detect_novel_type          检测小说类型/题材                             │
│  • resolve_conflict           解决设定矛盾                                   │
│  • generate_visual_keywords   生成视觉关键词                                 │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 6.2 核心工具签名

```python
@tool
def extract_chapter_clues(
    chapter_id: int,
    chapter_content: str,
    characters_reference: Optional[List[str]] = None
) -> ChapterWorldbuildingClues:
    """
    从单个章节提取世界观线索
    
    Args:
        chapter_id: 章节编号
        chapter_content: 章节原文内容
        characters_reference: 人物名称列表（用于识别势力归属）
    
    Returns:
        ChapterWorldbuildingClues: 章节级世界观线索
    """


@tool
def consolidate_group_data(
    group_id: int,
    chapter_clues: List[ChapterWorldbuildingClues],
    characters_data: Optional[Dict] = None
) -> GroupWorldbuildingData:
    """
    整合分组的世界观数据
    
    Args:
        group_id: 分组编号
        chapter_clues: 该组所有章节的线索
        characters_data: 人物数据参考
    
    Returns:
        GroupWorldbuildingData: 整合后的分组数据
    """


@tool
def synthesize_worldbuilding(
    group_data_list: List[GroupWorldbuildingData],
    characters_data: Dict,
    narrative_data: Optional[Dict] = None,
    novel_type: Optional[str] = None
) -> WorldbuildingData:
    """
    合成完整的世界观设定
    
    Args:
        group_data_list: 所有分组的世界观数据
        characters_data: 完整人物数据
        narrative_data: 叙事结构数据（可选，用于时间线对齐）
        novel_type: 小说类型（可选，用于推断默认设定）
    
    Returns:
        WorldbuildingData: 完整世界观设定
    """


@tool
def validate_consistency(
    worldbuilding: WorldbuildingData,
    characters_data: Dict
) -> Dict[str, Any]:
    """
    校验世界观设定的一致性
    
    Args:
        worldbuilding: 世界观设定
        characters_data: 人物数据
    
    Returns:
        {
            "is_valid": bool,
            "conflicts": List[str],  # 矛盾列表
            "warnings": List[str],   # 警告列表
            "suggestions": List[str] # 改进建议
        }
    """
```

---

## 7. 输出示例

### 7.1 worldbuilding.json 完整示例

```json
{
  "meta": {
    "novel_type": "仙侠",
    "world_type": "fictional",
    "analysis_confidence": 0.85,
    "extraction_notes": [
      "力量体系在前20章逐渐揭示，后续补充完善",
      "部分势力关系需要结合人物数据推断"
    ]
  },
  
  "era": {
    "period_type": "fantasy",
    "period_name": "末法时代",
    "time_description": "距离上古神魔大战已过十万年，灵气逐渐复苏",
    "historical_events": [
      {
        "name": "神魔大战",
        "time": "十万年前",
        "description": "神族与魔族的终极大战，导致天地灵气枯竭",
        "impact": "仙道没落，修仙者稀少"
      },
      {
        "name": "灵气复苏",
        "time": "百年前",
        "description": "天地灵气开始缓慢恢复",
        "impact": "新一代修仙者开始崛起"
      }
    ]
  },
  
  "geography": {
    "world_scope": "九界",
    "main_regions": [
      {
        "name": "人界",
        "type": "realm",
        "description": "凡人与低阶修士居住的世界",
        "climate": "四季分明",
        "significance": "故事主要发生地"
      },
      {
        "name": "仙界",
        "type": "realm",
        "description": "高阶修士飞升后的居所，灵气充沛",
        "climate": "四季如春",
        "significance": "主角的最终目标"
      }
    ],
    "special_locations": []
  },
  
  "society": {
    "political_structure": "宗门林立，无统一政权。各大宗门划地而治，凡人王朝依附于宗门庇护。",
    "social_classes": [
      {
        "name": "仙人",
        "characteristics": "飞升仙界的强者，几乎不问人间事",
        "population_ratio": "极少"
      },
      {
        "name": "修士",
        "characteristics": "追求长生的修炼者，按境界分高低",
        "population_ratio": "万分之一"
      },
      {
        "name": "凡人",
        "characteristics": "普通人类，寿命百年",
        "population_ratio": "绝大多数"
      }
    ],
    "economy": {
      "currency": "灵石",
      "trade_goods": ["丹药", "法器", "灵草", "妖兽材料"],
      "occupations": ["炼丹师", "炼器师", "阵法师", "驯兽师"]
    },
    "cultural_practices": [
      {
        "name": "拜师礼",
        "type": "ritual",
        "description": "弟子正式拜入师门的仪式，需三跪九叩"
      },
      {
        "name": "宗门大比",
        "type": "festival",
        "description": "每十年举办一次的宗门弟子比武"
      }
    ]
  },
  
  "power_system": {
    "system_type": "cultivation",
    "system_name": "仙道修炼",
    "power_source": "天地灵气",
    "levels": [
      {
        "level_number": 1,
        "name": "炼气期",
        "description": "感知天地灵气，纳气入体",
        "abilities": ["强化体魄", "延年益寿"],
        "requirements": "灵根资质"
      },
      {
        "level_number": 2,
        "name": "筑基期",
        "description": "构建修仙根基",
        "abilities": ["简单法术", "轻身术"],
        "requirements": "筑基丹或悟性极高"
      },
      {
        "level_number": 3,
        "name": "金丹期",
        "description": "凝聚金丹，寿元三百",
        "abilities": ["御剑飞行", "神识外放"],
        "requirements": "金丹天劫"
      },
      {
        "level_number": 4,
        "name": "元婴期",
        "description": "修成元婴，寿元八百",
        "abilities": ["元婴出窍", "大范围法术"],
        "requirements": "元婴天劫"
      },
      {
        "level_number": 5,
        "name": "化神期",
        "description": "化虚为神，寿元两千",
        "abilities": ["虚空挪移", "领域展开"],
        "requirements": "化神天劫"
      }
    ],
    "special_abilities": [
      {
        "name": "御剑术",
        "type": "剑道",
        "effect": "驭剑飞行，剑气攻击",
        "user": "剑修"
      },
      {
        "name": "天眼通",
        "type": "神通",
        "effect": "看穿一切虚妄",
        "user": "主角专属"
      }
    ],
    "rules_and_limits": [
      "每个境界分初期、中期、后期、巅峰四个小境界",
      "突破大境界需要渡天劫",
      "高一大境界可碾压低境界修士",
      "资源（灵石、丹药）可加速修炼但无法替代悟性",
      "天道誓言不可违背，违者遭天谴"
    ]
  },
  
  "factions": [
    {
      "name": "青云宗",
      "type": "sect",
      "description": "正道第一大宗，以剑道闻名",
      "power_level": "顶级",
      "territory": "青云山脉方圆千里",
      "leader": "青云真人",
      "key_members": ["大师兄李长老", "主角"],
      "allies": ["天音寺", "焚香谷"],
      "enemies": ["鬼王宗", "合欢派"],
      "signature_elements": ["青色道袍", "飞剑", "云纹徽章"]
    },
    {
      "name": "鬼王宗",
      "type": "sect",
      "description": "魔道第一大宗，修炼诡异秘法",
      "power_level": "顶级",
      "territory": "幽冥山脉",
      "leader": "鬼王",
      "key_members": ["鬼厉", "碧瑶"],
      "allies": ["万毒门"],
      "enemies": ["正道诸派"],
      "signature_elements": ["黑色长袍", "骷髅图腾", "绿色鬼火"]
    }
  ],
  
  "locations": [
    {
      "name": "青云山",
      "type": "sect",
      "region": "人界东域",
      "description": "青云宗所在，灵气浓郁，常年云雾缭绕",
      "visual_description": "巍峨山峰直入云霄，山腰处有层层宫殿建筑，飞檐斗拱，白玉栏杆。山顶有巨大练功场，刻有阵法纹路。瀑布从悬崖飞流直下。",
      "atmosphere": "仙气缥缈，清幽宁静",
      "significance": "主角所在宗门，贯穿全书",
      "first_appearance": 1
    },
    {
      "name": "死灵渊",
      "type": "dungeon",
      "region": "人界北域",
      "description": "上古战场遗迹，充满死气与凶险",
      "visual_description": "漆黑深渊，雾气弥漫，偶有绿色鬼火闪烁。地面散落着古老骸骨和破碎法器。",
      "atmosphere": "阴森恐怖，充满死亡气息",
      "significance": "重要副本，主角获得机缘之地",
      "first_appearance": 15
    }
  ],
  
  "artifacts": [
    {
      "name": "诛仙剑",
      "type": "weapon",
      "rarity": "上古神器",
      "description": "青云宗镇派之宝，蕴含毁天灭地之力",
      "visual_description": "三尺青锋，剑身有古老符文流转，剑柄缠绕青色丝绦",
      "abilities": ["诛仙剑阵", "万剑归宗"],
      "owner": "青云宗历代掌门",
      "significance": "故事关键道具"
    }
  ],
  
  "creatures": [
    {
      "name": "妖兽",
      "type": "beast",
      "description": "吸收天地灵气修炼的野兽，可开启灵智",
      "visual_description": "外形多样，高阶者可化为人形",
      "abilities": ["天赋神通各异"],
      "habitat": "深山老林、秘境",
      "relation_to_humans": "多为敌对，少数可被驯服为灵宠"
    }
  ],
  
  "language_and_terms": {
    "honorifics": [
      {"term": "真人", "usage": "对化神期以上高人的尊称", "social_level": "顶级"},
      {"term": "前辈", "usage": "对境界高于自己者的尊称", "social_level": "通用"},
      {"term": "师兄/师姐", "usage": "对同门年长者的称呼", "social_level": "同门"},
      {"term": "道友", "usage": "对同境界修士的客气称呼", "social_level": "平辈"}
    ],
    "special_terms": [
      {"term": "天劫", "meaning": "突破境界时需要承受的天道考验"},
      {"term": "灵根", "meaning": "修仙资质，分金木水火土五行"},
      {"term": "神识", "meaning": "修士的精神力量，可探查周围"}
    ],
    "speech_style": "古风用语，正式场合文言，日常对话半文半白"
  },
  
  "visual_guidelines": {
    "overall_aesthetic": "东方仙侠，飘逸出尘",
    "architecture_style": "中式古典宫殿，飞檐斗拱，云雾缭绕，依山而建",
    "clothing_style": "宽袍大袖的道袍为主，各宗门有独特配色和纹饰",
    "weapon_style": "以剑为主，法器多为玉质或金属，有灵光流转",
    "color_palette": [
      "#1a237e (青云宗-深蓝)",
      "#4a148c (神秘紫)",
      "#fff8e1 (仙气-米白)",
      "#2e7d32 (灵气-翠绿)",
      "#b71c1c (魔道-暗红)"
    ],
    "lighting_atmosphere": "昼景多光芒四射、仙气缥缈；夜景多月光如水、星辰点点；战斗场景多灵光爆闪",
    "reference_inspirations": [
      "《诛仙》美术风格",
      "《仙剑奇侠传》场景设计",
      "敦煌壁画配色",
      "水墨山水画意境"
    ],
    "aesthetic_keywords": [
      "缥缈", "出尘", "古朴", "灵动", "恢宏", 
      "空灵", "飘逸", "神秘", "威严", "仙气"
    ]
  }
}
```

---

## 8. 与其他Agent的接口

### 8.1 输入依赖

| 来源Agent | 提供数据 | 用途 |
|-----------|---------|------|
| 章节切割Agent | `chapters/`, `index.json` | 章节原文读取 |
| 人物提取Agent | `characters.json` | 势力归属、能力等级验证 |
| 叙事结构Agent | `narrative.json` (可选) | 时间线对齐、历史事件参考 |

### 8.2 输出供给

| 使用方 | 使用数据 | 用途 |
|--------|---------|------|
| Phase 2 剧本Agent | 称谓体系、语言风格 | 对白符合世界观 |
| Phase 3 角色设计Agent | 服饰风格、势力标志 | 角色外观设计 |
| Phase 3 场景绘制Agent | 地点描述、视觉指南 | 场景美术设计 |
| Phase 3 分镜Agent | 力量体系、战斗规则 | 动作场景设计 |

---

## 9. 错误处理与容错

### 9.1 常见问题处理

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              错误处理策略                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  问题1: 世界观信息分散且不完整                                               │
│  ─────────────────────────────────────────────────────────────────────────  │
│  处理: 基于小说类型推断默认设定，标注置信度为"推断"                           │
│  示例: 仙侠小说默认有"灵石货币"、"宗门体系"等                                │
│                                                                             │
│  问题2: 设定前后矛盾                                                        │
│  ─────────────────────────────────────────────────────────────────────────  │
│  处理: 记录矛盾点，提交人工审核，不自动选择                                   │
│  示例: "第3章说三界，第8章说九界" → 标记待确认                               │
│                                                                             │
│  问题3: 某些章节没有世界观信息                                               │
│  ─────────────────────────────────────────────────────────────────────────  │
│  处理: 正常跳过，返回空的线索对象                                            │
│  示例: 纯对话章节可能无新设定                                                │
│                                                                             │
│  问题4: 视觉描述不足                                                        │
│  ─────────────────────────────────────────────────────────────────────────  │
│  处理: 基于类型和已有信息生成视觉关键词建议，标注为"AI补充"                  │
│  示例: 仙侠 + 宗门 → 建议"飞檐斗拱、云雾缭绕"                                │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 9.2 断点续传支持

```python
# 状态检查点
WorldbuildingState:
    current_layer: int           # 0=未开始, 1=章节提取, 2=分组整合, 3=全局合成
    processed_chapters: List[int]  # 已处理的章节ID
    processed_groups: List[int]    # 已处理的分组ID
    chapter_clues: List[...]       # 已提取的章节线索
    group_data: List[...]          # 已整合的分组数据
    
# 恢复逻辑
if state.current_layer == 1:
    # 继续处理未完成的章节
    remaining_chapters = all_chapters - processed_chapters
    
elif state.current_layer == 2:
    # 继续处理未完成的分组
    remaining_groups = all_groups - processed_groups
```

---

## 10. 性能优化

### 10.1 Token 预算管理

```
假设: 50章小说

第一层 (章节级):
  - 输入: 单章 ~5000字 ≈ 7500 tokens
  - 输出: 线索 ~500 tokens
  - 并发: 10章/批次
  
第二层 (分组级):
  - 输入: 10章线索 ≈ 5000 tokens
  - 输出: 整合数据 ≈ 1500 tokens
  - 分组数: 5组
  
第三层 (全局):
  - 输入: 5组数据 + 人物摘要 + 提示词 ≈ 15000 tokens
  - 输出: 完整世界观 ≈ 5000 tokens
  
总消耗估算:
  - Layer 1: 50 × (7500 + 500) = 400,000 tokens
  - Layer 2: 5 × (5000 + 1500) = 32,500 tokens
  - Layer 3: 15000 + 5000 = 20,000 tokens
  - Total: ~450,000 tokens
```

### 10.2 缓存策略

- 章节线索结果缓存（按章节ID）
- 分组整合结果缓存（按分组ID）
- 重复请求时直接返回缓存

---

## 11. 未来扩展

1. **多世界观支持**: 平行世界、穿越前后世界对比
2. **动态世界观**: 支持世界观随剧情变化的追踪
3. **图谱可视化**: 势力关系图、地理地图自动生成
4. **参考库集成**: 对接已有世界观设定库，辅助推断

---

*文档版本: v1.0*
*最后更新: 2025-12-25*

