# CharacterAgent 流程图 (LLM 驱动版)

## 整体架构

```
┌─────────────────────────────────────────────────────────────────┐
│                   CharacterAgent (LLM 驱动)                      │
│              人物信息提取 DeepAgent                              │
└─────────────────────────────────────────────────────────────────┘
                              │
                    ┌─────────┴─────────┐
                    ▼                   ▼
         ┌──────────────────┐  ┌──────────────────┐
         │ CharacterExtractor│  │   DeepAgent      │
         │   (LLM 提取器)    │  │  (智能代理)       │
         └──────────────────┘  └──────────────────┘
                    │                   │
                    ▼                   ▼
         ┌──────────────────┐  ┌──────────────────┐
         │  CharacterState  │  │   Agent Tools    │
         │   (状态管理)      │  │   (21个工具)     │
         └──────────────────┘  └──────────────────┘
```

## 核心变化

| 旧版本 (正则) | 新版本 (LLM) |
|--------------|--------------|
| 正则表达式匹配 | LLM 语义理解 |
| 一次性批量处理 | 章节级增量处理 |
| 规则合并 | LLM 智能合并 |
| 简单堆砌描述 | **LLM 精炼描述** |
| 保留所有角色 | **过滤一次性角色** |

## 主要处理流程

### process_quick() - 快速处理模式

```
process_quick()
  │
  ▼
┌─────────────────────────────────────────────────────────────────┐
│ Phase 1: 加载章节                                                │
├─────────────────────────────────────────────────────────────────┤
│   load_chapters_from_project()                                  │
│     └──→ 读取 phase1_analysis/chapters/*.txt                    │
│     └──→ 返回章节数量                                            │
└─────────────────────────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────────────────────────┐
│ Phase 2: 逐章节 LLM 提取                                         │
├─────────────────────────────────────────────────────────────────┤
│   for each chapter:                                             │
│     │                                                           │
│     ▼                                                           │
│   ┌─────────────────────────────────────────────────────────┐  │
│   │ extract_chapter_characters(chapter_idx)                  │  │
│   │   │                                                       │  │
│   │   ├──→ 调用 LLM 分析章节内容                              │  │
│   │   │     Prompt: CHAPTER_EXTRACT_PROMPT                   │  │
│   │   │     提取: 姓名、别名、性别、种族、外貌、性格、对白    │  │
│   │   │                                                       │  │
│   │   └──→ 增量合并到全局角色库                               │  │
│   │         ├─ 名字匹配 → 合并描述片段                        │  │
│   │         ├─ 可能同一人 → 规则判断/LLM判断                  │  │
│   │         └─ 全新角色 → 添加到库                            │  │
│   └─────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────────────────────────┐
│ Phase 3: 过滤一次性角色 ⭐ 新增                                   │
├─────────────────────────────────────────────────────────────────┤
│   filter_one_time_characters()                                  │
│     │                                                           │
│     ├──→ 遍历所有角色                                           │
│     │                                                           │
│     ├──→ 保留条件 (满足任一):                                   │
│     │     • 出场章节数 ≥ 2                                      │
│     │     • 对白数量 ≥ 3                                        │
│     │                                                           │
│     └──→ 不满足条件的角色 → 移除并记录到 filtered_characters    │
└─────────────────────────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────────────────────────┐
│ Phase 4: LLM 精炼描述 ⭐ 核心变化                                 │
├─────────────────────────────────────────────────────────────────┤
│   refine_all_characters()                                       │
│     │                                                           │
│     ▼                                                           │
│   for each character (未精炼的):                                 │
│     │                                                           │
│     ├──→ 收集所有原始描述片段 (raw_snippets)                    │
│     │     • 外貌描述                                             │
│     │     • 性格描述                                             │
│     │     • 对白                                                 │
│     │     • 行为描述                                             │
│     │                                                           │
│     ├──→ 调用 LLM 精炼                                          │
│     │     Prompt: CHARACTER_REFINE_PROMPT                       │
│     │     ┌───────────────────────────────────────────────┐    │
│     │     │ 要求:                                          │    │
│     │     │   1. 不要堆砌，要整合提炼                      │    │
│     │     │   2. 外貌: 1-2句话                             │    │
│     │     │   3. 性格: 3-5个关键词                         │    │
│     │     │   4. 背景: 1句话                               │    │
│     │     │   5. 矛盾信息选择更可靠的                      │    │
│     │     └───────────────────────────────────────────────┘    │
│     │                                                           │
│     └──→ 更新角色的 appearance, personality, background         │
│          标记 is_refined = True                                 │
└─────────────────────────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────────────────────────┐
│ Phase 5: 最终去重检查                                            │
├─────────────────────────────────────────────────────────────────┤
│   final_dedup_check()                                           │
│     │                                                           │
│     ├──→ 构建角色列表 (名字+别名+简短描述)                      │
│     │                                                           │
│     ├──→ 调用 LLM 检查重复                                      │
│     │     Prompt: FINAL_DEDUP_PROMPT                            │
│     │     判断: "老李" vs "李大明" 是否同一人?                   │
│     │                                                           │
│     └──→ 执行合并，记录到 merge_logs                            │
└─────────────────────────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────────────────────────┐
│ Phase 6: 角色分类                                                │
├─────────────────────────────────────────────────────────────────┤
│   classify_characters()                                         │
│     │                                                           │
│     ├──→ 调用 LLM 分类                                          │
│     │     Prompt: CLASSIFY_PROMPT                               │
│     │     根据出场次数、对白数量、剧情重要性                    │
│     │                                                           │
│     └──→ 设置 character_type:                                   │
│           • protagonist (主角)                                   │
│           • deuteragonist (第二主角)                             │
│           • antagonist (反派)                                    │
│           • supporting (配角)                                    │
│           • minor (次要)                                         │
└─────────────────────────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────────────────────────┐
│ Phase 7: 关系分析                                                │
├─────────────────────────────────────────────────────────────────┤
│   analyze_relationships()                                       │
│     │                                                           │
│     ├──→ 收集角色对白和背景                                     │
│     │                                                           │
│     ├──→ 调用 LLM 分析关系                                      │
│     │     Prompt: RELATIONSHIP_ANALYSIS_PROMPT                  │
│     │                                                           │
│     └──→ 添加关系到 state.relationships                         │
└─────────────────────────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────────────────────────┐
│ Phase 8: 保存结果                                                │
├─────────────────────────────────────────────────────────────────┤
│   save_results()                                                │
│     │                                                           │
│     ├──→ 构建输出 JSON:                                         │
│     │     • summary                                              │
│     │     • main_characters                                      │
│     │     • supporting_characters                                │
│     │     • minor_characters                                     │
│     │     • relationships                                        │
│     │     • merge_logs                                           │
│     │     • filtered_characters                                  │
│     │                                                           │
│     └──→ 保存到 phase1_analysis/characters.json                 │
└─────────────────────────────────────────────────────────────────┘
```

## 数据模型

### Character (角色)

```
Character
├─ id: str                    角色ID
├─ name: str                  主名称
├─ aliases: List[str]         别名列表
├─ character_type: CharacterType  角色类型
│
├─ 基本属性:
│   ├─ gender: str            性别
│   ├─ species: str           种族
│   ├─ affiliation: str       所属势力
│   └─ title: str             称号/职位
│
├─ 原始描述片段 (用于精炼):
│   └─ raw_snippets: List[RawSnippet]
│         ├─ chapter: int      章节索引
│         ├─ snippet_type: SnippetType  片段类型
│         └─ text: str         片段内容
│
├─ 精炼后的描述:
│   ├─ appearance: str        外貌描述 (1-2句)
│   ├─ personality: List[str] 性格特点 (3-5词)
│   ├─ abilities: List[str]   能力/技能
│   ├─ background: str        背景故事 (1句)
│   └─ is_refined: bool       是否已精炼
│
├─ 出场信息:
│   ├─ first_appearance: int  首次出场
│   ├─ last_appearance: int   最后出场
│   ├─ appearance_count: int  出场章节数
│   └─ appearance_chapters: List[int]
│
└─ 对白信息:
    ├─ dialogue_count: int    对白数量
    └─ key_dialogues: List[Dict]
```

### CharacterState (状态)

```
CharacterState
├─ 输入信息:
│   ├─ chapters_dir: str      章节目录
│   ├─ chapter_count: int     章节总数
│   └─ processed_chapters: int 已处理章节数
│
├─ 提取结果:
│   ├─ characters: Dict[str, Character]  角色字典
│   └─ relationships: List[Relationship] 关系列表
│
├─ 日志记录 ⭐ 新增:
│   ├─ merge_logs: List[MergeLog]        合并日志
│   └─ filtered_characters: List[FilteredCharacter]  被过滤角色
│
└─ 统计信息:
    ├─ total_dialogues: int   对白总数
    └─ name_mentions: Dict    名字出现次数
```

## Agent Tools (21个工具)

### Phase 1: 加载
| 工具名 | 功能 |
|--------|------|
| `load_chapters` | 加载章节目录 |
| `get_chapter_count` | 获取章节数量 |

### Phase 2: 提取
| 工具名 | 功能 |
|--------|------|
| `extract_chapter_characters` | LLM 提取单章节角色 |
| `extract_all_chapters` | 批量提取所有章节 |

### Phase 3: 过滤
| 工具名 | 功能 |
|--------|------|
| `filter_one_time_characters` | 过滤一次性角色 |

### Phase 4: 精炼
| 工具名 | 功能 |
|--------|------|
| `refine_character` | LLM 精炼单个角色 |
| `refine_all_characters` | 批量精炼所有角色 |

### Phase 5: 去重合并
| 工具名 | 功能 |
|--------|------|
| `check_same_character` | LLM 判断是否同一人 |
| `merge_characters` | 手动合并两个角色 |
| `final_dedup_check` | LLM 最终去重检查 |

### Phase 6: 分类关系
| 工具名 | 功能 |
|--------|------|
| `classify_characters` | LLM 角色分类 |
| `analyze_relationships` | LLM 关系分析 |

### 查询工具
| 工具名 | 功能 |
|--------|------|
| `list_characters` | 列出所有角色 |
| `get_character_detail` | 获取角色详情 |
| `get_extraction_summary` | 获取摘要 |

### 手动更新
| 工具名 | 功能 |
|--------|------|
| `update_character` | 更新角色信息 |
| `add_character_alias` | 添加别名 |

### 保存
| 工具名 | 功能 |
|--------|------|
| `save_results` | 保存结果 |

### 完整流程
| 工具名 | 功能 |
|--------|------|
| `run_full_extraction` | 执行完整流程 |

## LLM Prompts

### CHAPTER_EXTRACT_PROMPT
从章节内容提取角色，输出 JSON:
```json
[{
  "name": "主要名称",
  "aliases": ["别名"],
  "gender": "男/女",
  "species": "人类/狗",
  "appearance": "外貌描述",
  "personality": ["性格1", "性格2"],
  "dialogues": ["对白1", "对白2"],
  "actions": "本章行为概述"
}]
```

### CHARACTER_REFINE_PROMPT
精炼角色描述（核心!）:
- 不要堆砌，要整合提炼
- 外貌: 1-2句话
- 性格: 3-5个关键词
- 背景: 1句话

### FINAL_DEDUP_PROMPT
检查重复角色，输出:
```json
{
  "duplicates": [
    {"names": ["老李", "李大明"], "reason": "...", "keep": "李大明"}
  ]
}
```

## 输出结构

```
project_root/
└─ phase1_analysis/
   └─ characters.json
      ├─ created_at
      ├─ source
      ├─ summary
      │   ├─ total_characters
      │   ├─ filtered_one_time    # 被过滤的一次性角色数
      │   └─ merge_count          # 合并次数
      ├─ main_characters[]        # 主角
      ├─ supporting_characters[]  # 配角
      ├─ minor_characters[]       # 次要角色
      ├─ relationships[]          # 关系
      ├─ merge_logs[]             # 合并日志 ⭐
      └─ filtered_characters[]    # 被过滤角色 ⭐
```

## 关键特性

1. **LLM 驱动**: 使用大模型理解语义，而非正则匹配
2. **增量合并**: 每章处理后即时合并，支持断点续传
3. **过滤一次性角色**: 只保留出场≥2次或对白≥3条的角色
4. **精炼描述**: LLM 整合提炼，不是简单堆砌
5. **智能去重**: LLM 判断"老李"和"李大明"是否同一人
6. **完整日志**: 记录合并和过滤历史
