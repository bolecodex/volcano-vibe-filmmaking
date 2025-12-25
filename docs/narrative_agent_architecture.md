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

### 2.2 数据流向图（分层处理策略）

由于LLM的token限制（如Claude 200K、GPT-4 128K），不能直接输入全部章节原文。
采用**分层压缩 + 分批处理 + 渐进合成**的策略：

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                     数据流向 - 分层处理策略 (Hierarchical Processing)         │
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
│ (标题/摘要)  │     │              │     │                    │
└──────┬───────┘     └──────┬───────┘     └─────────┬──────────┘
       │                    │                       │
       │    ╔═══════════════╧═══════════════╗      │
       │    ║  Token限制处理策略             ║      │
       │    ╚═══════════════╤═══════════════╝      │
       │                    │                       │
       ▼                    ▼                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                    第一层：章节级分析 (Per-Chapter)              │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  并行处理每个章节（单章节 < 8K tokens 可直接分析）        │   │
│  │                                                          │   │
│  │   Ch.1 ──► 章节摘要 + 关键事件 + 情感曲线                │   │
│  │   Ch.2 ──► 章节摘要 + 关键事件 + 情感曲线                │   │
│  │   ...                                                    │   │
│  │   Ch.N ──► 章节摘要 + 关键事件 + 情感曲线                │   │
│  │                                                          │   │
│  │  输入: 单章原文 (约 3K-8K tokens)                        │   │
│  │  输出: ChapterAnalysis (约 500-1K tokens)                │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼ (压缩后的章节分析结果)
┌─────────────────────────────────────────────────────────────────┐
│                   第二层：分组分析 (Batch Analysis)              │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  将章节分组（每组5-10章），分析组内叙事结构              │   │
│  │                                                          │   │
│  │   组1 (Ch.1-5)  ──► 局部幕结构 + 故事线片段              │   │
│  │   组2 (Ch.6-10) ──► 局部幕结构 + 故事线片段              │   │
│  │   组3 (Ch.11-15)──► 局部幕结构 + 故事线片段              │   │
│  │                                                          │   │
│  │  输入: 5-10个章节的摘要+事件 (约 5K-10K tokens)          │   │
│  │  输出: BatchNarrativeAnalysis (约 2K tokens)             │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼ (分组分析结果)
┌─────────────────────────────────────────────────────────────────┐
│                   第三层：全局合成 (Global Synthesis)            │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  合成所有分组结果，生成完整叙事结构                       │   │
│  │                                                          │   │
│  │   输入:                                                  │   │
│  │   ├── 所有章节摘要列表 (压缩后)                         │   │
│  │   ├── 分组分析结果                                      │   │
│  │   ├── 人物列表 + 关系图                                 │   │
│  │   └── 全书字数/章节数等元数据                           │   │
│  │                                                          │   │
│  │   处理:                                                  │   │
│  │   ├── 1. 确定全局幕结构 (acts)                          │   │
│  │   ├── 2. 连接故事线片段 (storylines)                    │   │
│  │   ├── 3. 标记情节节点 (plot_points)                     │   │
│  │   ├── 4. 分析人物弧光 (character_arcs)                  │   │
│  │   └── 5. 构建时间线 (timeline)                          │   │
│  │                                                          │   │
│  │   输入: 约 15K-30K tokens (可控)                        │   │
│  │   输出: NarrativeStructure                              │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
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

### 2.3 Token预算分配

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          Token 预算管理                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  假设: 50章小说，每章平均5000字 (约7500 tokens)                             │
│  总原文: 250,000字 ≈ 375,000 tokens (远超任何模型限制)                      │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  第一层压缩: 章节摘要化                                              │   │
│  │                                                                      │   │
│  │  原文 7500 tokens/章 ──► 摘要 800 tokens/章 (压缩比 ~10:1)          │   │
│  │  50章 × 800 = 40,000 tokens (仍然较大)                              │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  第二层压缩: 分组分析                                                │   │
│  │                                                                      │   │
│  │  每组10章: 10 × 800 = 8,000 tokens 输入 ──► 2,000 tokens 输出       │   │
│  │  5组 × 2,000 = 10,000 tokens                                        │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  第三层合成: 全局分析                                                │   │
│  │                                                                      │   │
│  │  输入:                                                               │   │
│  │  ├── 章节标题列表: ~1,000 tokens                                    │   │
│  │  ├── 分组分析结果: ~10,000 tokens                                   │   │
│  │  ├── 人物列表摘要: ~3,000 tokens                                    │   │
│  │  ├── 系统提示词:   ~2,000 tokens                                    │   │
│  │  └── 预留输出:     ~4,000 tokens                                    │   │
│  │  ────────────────────────────────                                   │   │
│  │  总计: ~20,000 tokens (完全可控)                                    │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.4 按需读取原文策略

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        按需读取原文 (On-Demand Reading)                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  场景: 分析过程中需要验证/深入分析某个具体片段                               │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                                                                      │   │
│  │  Agent 判断                 工具调用                   返回结果      │   │
│  │      │                         │                         │          │   │
│  │      ▼                         ▼                         ▼          │   │
│  │  "第5章可能是                read_chapter_               "完整的    │   │
│  │   第一转折点,               content(                    第5章内容   │   │
│  │   需要验证"                 chapter_id=5)               ..."        │   │
│  │                                                                      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  工具定义:                                                                  │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  @tool                                                               │   │
│  │  def read_chapter_content(chapter_id: int) -> str:                  │   │
│  │      """按需读取指定章节的完整内容"""                                 │   │
│  │      filepath = f"chapters/chapter_{chapter_id:03d}.txt"            │   │
│  │      return read_file(filepath)                                      │   │
│  │                                                                      │   │
│  │  @tool                                                               │   │
│  │  def read_chapter_segment(                                          │   │
│  │      chapter_id: int,                                               │   │
│  │      start_percent: int,                                            │   │
│  │      end_percent: int                                               │   │
│  │  ) -> str:                                                          │   │
│  │      """读取章节的指定片段（按百分比）"""                             │   │
│  │      ...                                                             │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  使用场景:                                                                  │
│  ├── 验证情节节点: 确认某章是否为转折点                                    │
│  ├── 提取关键对话: 获取角色的重要台词                                      │
│  ├── 分析情感高潮: 深入分析高潮场景                                        │
│  └── 解决歧义: 当摘要信息不足时读取原文                                    │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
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

### 5.1 第一层：章节级分析工具

```python
from langchain.tools import tool
from typing import List, Optional
import os


@tool
def read_chapter_content(chapter_id: int, output_dir: str = "./output/chapters") -> str:
    """
    按需读取指定章节的完整内容
    
    Args:
        chapter_id: 章节编号
        output_dir: 章节文件目录
        
    Returns:
        章节完整内容
        
    Token消耗: 约 3K-8K tokens (根据章节长度)
    """
    filepath = os.path.join(output_dir, f"chapter_{chapter_id:03d}.txt")
    with open(filepath, 'r', encoding='utf-8') as f:
        return f.read()


@tool
def read_chapter_segment(
    chapter_id: int,
    start_percent: int = 0,
    end_percent: int = 100,
    output_dir: str = "./output/chapters"
) -> str:
    """
    读取章节的指定片段（按百分比范围）
    用于只需要部分内容时节省token
    
    Args:
        chapter_id: 章节编号
        start_percent: 起始位置百分比 (0-100)
        end_percent: 结束位置百分比 (0-100)
        output_dir: 章节文件目录
        
    Returns:
        章节指定范围的内容
        
    Token消耗: 可控，根据选择的范围
    """
    content = read_chapter_content(chapter_id, output_dir)
    total_len = len(content)
    start_pos = int(total_len * start_percent / 100)
    end_pos = int(total_len * end_percent / 100)
    return content[start_pos:end_pos]


@tool
def analyze_single_chapter(chapter_content: str, chapter_id: int) -> dict:
    """
    分析单个章节，生成压缩后的章节摘要
    这是第一层分析的核心工具
    
    Args:
        chapter_content: 章节完整内容
        chapter_id: 章节编号
        
    Returns:
        {
            "chapter_id": int,
            "summary": str,           # 300-500字摘要
            "key_events": List[str],  # 关键事件列表
            "characters_present": List[str],  # 出场人物
            "emotional_tone": str,    # 情感基调
            "tension_level": int,     # 紧张度 1-10
            "time_markers": List[str], # 时间标记
            "location": str,          # 主要场景
            "cliffhanger": bool       # 是否有悬念
        }
        
    Token消耗: 
        输入: ~7K tokens (单章原文)
        输出: ~800 tokens (压缩后)
        压缩比: ~10:1
    """
    pass  # 由LLM执行分析


@tool
def batch_analyze_chapters(chapter_ids: List[int], output_dir: str = "./output/chapters") -> List[dict]:
    """
    批量分析多个章节（并行处理）
    
    Args:
        chapter_ids: 要分析的章节ID列表
        output_dir: 章节文件目录
        
    Returns:
        各章节的分析结果列表
        
    实现: 使用 LangGraph 的 Send API 并行处理
    """
    pass


# ============ 第二层：分组分析工具 ============


@tool
def analyze_chapter_group(
    chapter_analyses: List[dict],
    group_id: int,
    characters: List[dict]
) -> dict:
    """
    分析一组章节的叙事结构（第二层分析）
    
    Args:
        chapter_analyses: 该组内各章节的分析结果（来自第一层）
        group_id: 组编号
        characters: 人物列表
        
    Returns:
        {
            "group_id": int,
            "chapter_range": [start, end],
            "group_summary": str,
            "local_act_guess": str,      # 猜测属于哪一幕
            "storyline_segments": [...], # 故事线片段
            "key_plot_points": [...],    # 可能的情节节点
            "character_development": [...], # 人物发展
            "tension_curve": [...]       # 紧张度曲线
        }
        
    Token消耗:
        输入: ~8K tokens (10章摘要)
        输出: ~2K tokens
    """
    pass


# ============ 第三层：全局合成工具 ============


@tool
def synthesize_act_structure(
    group_analyses: List[dict],
    total_chapters: int
) -> dict:
    """
    合成全局幕结构
    基于分组分析结果确定三幕边界
    
    Args:
        group_analyses: 所有分组的分析结果
        total_chapters: 总章节数
        
    Returns:
        幕结构分析结果，包含每幕的范围和特征
        
    Token消耗: ~5K tokens 输入
    """
    pass


@tool
def synthesize_storylines(
    group_analyses: List[dict],
    characters: List[dict]
) -> dict:
    """
    合成完整故事线
    连接各组的故事线片段
    
    Args:
        group_analyses: 所有分组的分析结果
        characters: 人物列表
        
    Returns:
        {
            "main_storyline": {...},
            "sub_storylines": [...]
        }
    """
    pass


@tool
def synthesize_plot_points(
    group_analyses: List[dict],
    act_structure: dict
) -> List[dict]:
    """
    合成关键情节节点
    基于幕结构和分组分析确定节点位置
    
    Args:
        group_analyses: 分组分析结果
        act_structure: 幕结构
        
    Returns:
        情节节点列表
    """
    pass


@tool
def analyze_character_arcs(
    group_analyses: List[dict],
    characters: List[dict]
) -> List[dict]:
    """
    分析人物弧光
    追踪主要角色在全书中的变化
    
    Args:
        group_analyses: 分组分析结果（包含character_development）
        characters: 主要人物列表
        
    Returns:
        每个重要角色的弧光分析
    """
    pass


@tool
def build_timeline(group_analyses: List[dict]) -> List[dict]:
    """
    构建故事时间线
    整合各组的时间标记
    
    Args:
        group_analyses: 分组分析结果
        
    Returns:
        按时间顺序排列的事件列表
    """
    pass


@tool 
def detect_pov_structure(chapter_analyses: List[dict]) -> dict:
    """
    检测叙事视角结构
    分析全书的视角使用模式
    
    Args:
        chapter_analyses: 章节分析结果
        
    Returns:
        {
            "pov_type": str,  # first_person/third_limited/third_omniscient/multiple
            "pov_characters": List[str],  # 视角人物
            "pov_changes": List[dict]  # 视角切换点
        }
    """
    pass


# ============ 验证与深入分析工具 ============


@tool
def verify_plot_point(
    chapter_id: int,
    expected_point_type: str,
    context: str
) -> dict:
    """
    验证某章节是否确实是特定情节节点
    需要时读取原文进行深入分析
    
    Args:
        chapter_id: 待验证的章节
        expected_point_type: 预期的节点类型
        context: 为什么认为这是该节点
        
    Returns:
        {
            "confirmed": bool,
            "confidence": float,
            "evidence": str,
            "adjusted_type": Optional[str]
        }
        
    Token消耗: 按需读取单章原文 (~7K tokens)
    """
    pass


@tool
def merge_narrative_analysis(
    act_structure: dict,
    storylines: dict,
    plot_points: List[dict],
    character_arcs: List[dict],
    timeline: List[dict],
    pov_structure: dict
) -> dict:
    """
    合并所有分析结果，生成最终的叙事结构
    
    Args:
        act_structure: 幕结构
        storylines: 故事线
        plot_points: 情节节点
        character_arcs: 人物弧光
        timeline: 时间线
        pov_structure: 视角结构
        
    Returns:
        完整的 NarrativeStructure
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

### 7.2 节点实现（分层处理版本）

```python
from langgraph.constants import Send
from typing import List
import math


def analyze_narrative_node(state: NovelToAnimeState) -> dict:
    """
    叙事结构分析节点 - 入口
    启动分层分析流程
    """
    chapters = state.get("chapters", [])
    
    # 确定分组策略
    total_chapters = len(chapters)
    chapters_per_group = 10  # 每组10章
    num_groups = math.ceil(total_chapters / chapters_per_group)
    
    return {
        "narrative_analysis_config": {
            "total_chapters": total_chapters,
            "chapters_per_group": chapters_per_group,
            "num_groups": num_groups
        },
        "messages": [{
            "role": "system",
            "content": f"开始叙事分析：{total_chapters}章将分{num_groups}组处理"
        }]
    }


# ============ 第一层：并行分析各章节 ============

def dispatch_chapter_analysis(state: NovelToAnimeState):
    """
    使用 Send API 并行分发章节分析任务
    """
    chapters = state.get("chapters", [])
    
    # 为每个章节创建一个子任务
    return [
        Send("analyze_single_chapter_node", {
            "chapter_id": ch["index"],
            "chapter_title": ch["title"],
            "chapter_file": ch.get("filepath")
        })
        for ch in chapters
    ]


def analyze_single_chapter_node(state: dict) -> dict:
    """
    分析单个章节（并行执行）
    
    输入: 单章原文 (~7K tokens)
    输出: 章节摘要 (~800 tokens)
    """
    from tools.narrative_tools import read_chapter_content, analyze_single_chapter
    
    chapter_id = state["chapter_id"]
    
    # 读取章节内容
    content = read_chapter_content(chapter_id)
    
    # LLM分析，生成压缩摘要
    analysis = analyze_single_chapter(content, chapter_id)
    
    return {"chapter_analysis": analysis}


def collect_chapter_analyses(state: NovelToAnimeState) -> dict:
    """
    收集所有章节的分析结果
    """
    # LangGraph 会自动聚合并行任务的结果
    chapter_analyses = state.get("chapter_analyses", [])
    
    return {
        "chapter_analyses": sorted(chapter_analyses, key=lambda x: x["chapter_id"]),
        "messages": [{
            "role": "system", 
            "content": f"第一层完成：已分析 {len(chapter_analyses)} 个章节"
        }]
    }


# ============ 第二层：分组分析 ============

def dispatch_group_analysis(state: NovelToAnimeState):
    """
    分发分组分析任务
    """
    chapter_analyses = state.get("chapter_analyses", [])
    config = state.get("narrative_analysis_config", {})
    characters = state.get("characters", [])
    
    chapters_per_group = config.get("chapters_per_group", 10)
    
    # 分组
    groups = []
    for i in range(0, len(chapter_analyses), chapters_per_group):
        group = chapter_analyses[i:i + chapters_per_group]
        groups.append({
            "group_id": len(groups),
            "chapter_analyses": group,
            "characters": characters
        })
    
    return [
        Send("analyze_group_node", group_data)
        for group_data in groups
    ]


def analyze_group_node(state: dict) -> dict:
    """
    分析一组章节（并行执行）
    
    输入: ~8K tokens (10章摘要)
    输出: ~2K tokens (组分析)
    """
    from tools.narrative_tools import analyze_chapter_group
    
    result = analyze_chapter_group(
        chapter_analyses=state["chapter_analyses"],
        group_id=state["group_id"],
        characters=state["characters"]
    )
    
    return {"group_analysis": result}


def collect_group_analyses(state: NovelToAnimeState) -> dict:
    """
    收集所有分组的分析结果
    """
    group_analyses = state.get("group_analyses", [])
    
    return {
        "group_analyses": sorted(group_analyses, key=lambda x: x["group_id"]),
        "messages": [{
            "role": "system",
            "content": f"第二层完成：已分析 {len(group_analyses)} 个分组"
        }]
    }


# ============ 第三层：全局合成 ============

def synthesize_narrative_node(state: NovelToAnimeState) -> dict:
    """
    全局合成节点
    整合所有分组结果，生成最终叙事结构
    
    输入: ~15K-20K tokens (可控)
    输出: NarrativeStructure
    """
    from tools.narrative_tools import (
        synthesize_act_structure,
        synthesize_storylines,
        synthesize_plot_points,
        analyze_character_arcs,
        build_timeline,
        detect_pov_structure,
        merge_narrative_analysis
    )
    
    group_analyses = state.get("group_analyses", [])
    chapter_analyses = state.get("chapter_analyses", [])
    characters = state.get("characters", [])
    config = state.get("narrative_analysis_config", {})
    
    # 1. 合成幕结构
    act_structure = synthesize_act_structure(
        group_analyses=group_analyses,
        total_chapters=config["total_chapters"]
    )
    
    # 2. 合成故事线
    storylines = synthesize_storylines(
        group_analyses=group_analyses,
        characters=characters
    )
    
    # 3. 合成情节节点
    plot_points = synthesize_plot_points(
        group_analyses=group_analyses,
        act_structure=act_structure
    )
    
    # 4. 分析人物弧光
    character_arcs = analyze_character_arcs(
        group_analyses=group_analyses,
        characters=characters
    )
    
    # 5. 构建时间线
    timeline = build_timeline(group_analyses)
    
    # 6. 检测视角结构
    pov_structure = detect_pov_structure(chapter_analyses)
    
    # 7. 合并最终结果
    narrative_structure = merge_narrative_analysis(
        act_structure=act_structure,
        storylines=storylines,
        plot_points=plot_points,
        character_arcs=character_arcs,
        timeline=timeline,
        pov_structure=pov_structure
    )
    
    return {
        "narrative_structure": narrative_structure,
        "messages": [{
            "role": "system",
            "content": f"叙事结构分析完成：识别 {len(act_structure['acts'])} 幕结构，"
                      f"{len(plot_points)} 个情节节点，"
                      f"{len(storylines.get('sub_storylines', [])) + 1} 条故事线，"
                      f"{len(character_arcs)} 个人物弧光"
        }]
    }
```

### 7.3 完整子图定义

```python
from langgraph.graph import StateGraph

def create_narrative_subgraph():
    """
    创建叙事分析子图
    实现三层分析流程
    """
    graph = StateGraph(NarrativeAnalysisState)
    
    # 第一层：章节级分析（并行）
    graph.add_node("start_analysis", analyze_narrative_node)
    graph.add_node("analyze_chapter", analyze_single_chapter_node)
    graph.add_node("collect_chapters", collect_chapter_analyses)
    
    # 第二层：分组分析（并行）
    graph.add_node("analyze_group", analyze_group_node)
    graph.add_node("collect_groups", collect_group_analyses)
    
    # 第三层：全局合成
    graph.add_node("synthesize", synthesize_narrative_node)
    
    # 边定义
    graph.add_edge(START, "start_analysis")
    graph.add_conditional_edges("start_analysis", dispatch_chapter_analysis)
    graph.add_edge("analyze_chapter", "collect_chapters")
    graph.add_conditional_edges("collect_chapters", dispatch_group_analysis)
    graph.add_edge("analyze_group", "collect_groups")
    graph.add_edge("collect_groups", "synthesize")
    graph.add_edge("synthesize", END)
    
    return graph.compile()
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

