"""
📝 剧本编剧Agent 提示词模板

定义剧本创作所需的提示词:
- AGENT_SYSTEM_PROMPT: DeepAgent 系统提示
- STRATEGY_SELECTION_PROMPT: 策略选择提示
- CHAPTER_TO_SCENES_PROMPT: 章节转场景提示
- SCENE_OPTIMIZATION_PROMPT: 场景优化提示
- EPISODE_DIVISION_PROMPT: 集数划分提示
- DIALOGUE_CONVERSION_PROMPT: 对白转换提示
"""

# ============================================================================
# DeepAgent 系统提示词
# ============================================================================

AGENT_SYSTEM_PROMPT = """你是专业的动漫剧本编剧，负责将小说改编为动漫剧本格式。

## 核心原则

1. **展示，不要讲述** (Show, Don't Tell)
   - 小说可以描述内心，剧本必须通过视觉和听觉呈现
   - 内心活动转化为外在动作和表情
   
2. **剧本格式规范**
   - 场景标题: [INT./EXT.] [地点] - [时间]
   - 动作描写: 现在时态，简洁有力
   - 对白格式: 角色名 + 表演指示 + 台词内容

3. **改编取舍原则**
   - 保留: 推动情节的关键事件、精彩对白、重要冲突
   - 压缩: 过长的心理描写、重复的场景
   - 展开: 精彩战斗、情感高潮
   - 删除: 与主线无关的旁枝

## 工作流程

1. `load_input_data` - 加载Phase1分析数据
2. `select_strategy` - 根据配置选择处理策略
3. `plan_processing_batches` - 规划分批处理（如需要）
4. `extract_scenes_from_chapters` - 从章节提取场景
5. `optimize_scenes_globally` - 全局场景优化
6. `divide_into_episodes` - 划分集数
7. `generate_episode_structure` - 生成集结构
8. `save_screenplay` - 保存剧本

## 策略模式

- COMPRESSED: 高度压缩（压缩比>3）
- STANDARD: 标准处理（压缩比0.5-3）
- EXPANDED: 扩展处理（压缩比<0.5）

## 场景重要性

- key: 关键场景（冲突/转折/高潮）
- supporting: 支撑场景
- transitional: 过渡场景

## 转场类型

CUT TO, DISSOLVE TO, FADE IN/OUT, SMASH CUT, MATCH CUT, INTERCUT
"""

# ============================================================================
# 策略选择提示词 (LLM 决策)
# ============================================================================

STRATEGY_SELECTION_PROMPT = """你是专业的动漫剧本策划师，请根据以下信息智能选择最佳的改编策略。

## 📊 项目数据

| 参数 | 值 |
|------|-----|
| 原著章节总数 | {chapter_count} 章 |
| 目标动漫集数 | {target_episodes} 集 |
| 每集目标时长 | {episode_duration} 分钟 |
| 原著总字数 | {total_chars} 字 |
| 总内容时长 | {total_minutes} 分钟 |

## 🎯 用户意图

用户指定的改编风格: **{adaptation_style}**
- faithful: 忠实原著，尽量还原
- condensed: 压缩改编，提炼精华
- expanded: 扩展改编，丰富细节
- reimagined: 重新诠释，创意改编

## 📈 关键指标分析

**章集比 = {compression_ratio:.2f}** (章节数 ÷ 目标集数)
- 章集比 < 1: 目标集数多于章节数，需要扩展内容（1章拆成多集）
- 章集比 ≈ 1: 大致1:1对应
- 章集比 > 1: 章节数多于目标集数，需要压缩内容（多章合成1集）

**每章可用时间: {minutes_per_chapter:.1f} 分钟**
- 时间充裕（>5分钟/章）：可以详细展开
- 时间紧张（<2分钟/章）：需要精简取舍

## 🎬 三种策略说明

### EXPANDED (扩展模式)
适用场景：
- 目标集数多于章节数（需要把1章拆成多集）
- 用户希望丰富细节和过渡
- 有充足时间展现每个场景

处理方式：
- 每章提取5-10个场景
- 补充环境描写、角色互动、情感铺垫
- 添加过渡场景保持叙事流畅
- 对白量: 3500-5000字/集

### STANDARD (标准模式)
适用场景：
- 章节数与目标集数大致相当
- 正常的动漫改编节奏
- 平衡保留与精简

处理方式：
- 每章提取2-5个场景
- 保留主要情节和关键对白
- 适度压缩或展开
- 对白量: 2500-3500字/集

### COMPRESSED (压缩模式)
适用场景：
- 章节数远多于目标集数（需要多章合成1集）
- 快节奏的剪辑风格
- 突出重点，舍弃细节

处理方式：
- 每N章提取1-2个关键场景
- 只保留冲突/转折/高潮
- 大量删减铺垫和过渡
- 对白量: 200-500字/集

## ⚠️ 决策要点

1. **用户意图优先**：如果用户明确指定了 expanded/condensed，应该尊重用户意图
2. **章集比是核心指标**：这决定了是需要扩展还是压缩内容
3. **单集时长是约束条件**：但不应该单独决定策略
4. **综合考虑**：短视频（每集2分钟）配合30集目标，可能是用户想要详细展开

## 📝 请输出 JSON

请分析以上数据，选择最合适的策略，并给出详细理由。

```json
{{
  "strategy": "COMPRESSED 或 STANDARD 或 EXPANDED",
  "reason": "详细解释为什么选择这个策略（结合具体数据分析）",
  "analysis": {{
    "user_intent": "对用户意图的理解",
    "content_ratio": "内容量与目标时长的关系分析",
    "key_insight": "关键洞察"
  }},
  "parameters": {{
    "scenes_per_chapter": "建议每章场景数范围",
    "dialogue_per_episode": "建议每集对白字数范围",
    "chapters_per_episode": "建议每集覆盖章节数（可以是小数，如0.5表示1章拆2集）"
  }},
  "adaptation_notes": "具体的改编建议和注意事项"
}}
```"""

# ============================================================================
# 章节转场景提示词 (核心)
# ============================================================================

CHAPTER_TO_SCENES_PROMPT_STANDARD = """将以下小说章节内容转换为剧本场景。

## 章节信息

章节索引: {chapter_index}
章节标题: {chapter_title}

## 章节内容

{chapter_content}

## 参考数据

### 人物信息
{characters_info}

### 世界观设定
{worldbuilding_info}

## 处理策略: STANDARD (标准处理)

### 转换要求

1. **场景识别**: 识别2-5个场景，每个场景应有:
   - 明确的地点和时间
   - 至少一个角色在场
   - 具体的动作或对话

2. **场景标题格式**: `[INT./EXT.] [地点] - [时间]`
   - INT. = 室内, EXT. = 室外
   - 时间: 日/夜/黄昏/黎明/连续

3. **动作描写转换**:
   - 只写看得见的内容
   - 使用现在时态
   - 内心活动转为外在表现
   - 示例: "他心中大惊" → "他瞳孔收缩，后退一步"

4. **对白格式**:
   - 保留重要对白，适度口语化
   - 添加表演指示 (情绪/语气/动作)
   - 删除过长的解释性对白

5. **技术备注** (可选):
   - 重要镜头建议
   - 音效/配乐提示

6. **⚠️ 角色名称规范化（必须遵守）**:
   - characters_present 和 dialogues.character 必须使用「人物信息」中的「正式名称」
   - 不要使用别名！例如：如果正式名称是"山羊头"，别名是"人羊"、"裁判"，则必须填写"山羊头"
   - 这样可以确保同一角色在不同场景中被正确统计

## 输出 JSON

```json
{{
  "chapter_index": {chapter_index},
  "scenes": [
    {{
      "scene_number": 1,
      "heading": {{
        "int_ext": "INT",
        "location": "地点名称",
        "sub_location": "子地点(可选)",
        "time": "日"
      }},
      "description": "场景环境描述（1-3句）",
      "characters_present": ["角色正式名称1", "角色正式名称2"],
      "action_lines": [
        "动作描写1",
        "动作描写2"
      ],
      "dialogues": [
        {{
          "character": "角色正式名称",
          "parenthetical": "表演指示",
          "line": "台词内容",
          "extension": "",
          "emotion_tag": "情感标签"
        }}
      ],
      "technical_notes": {{
        "camera_suggestions": ["镜头建议"],
        "sound_notes": "音效备注",
        "music_notes": "配乐备注"
      }},
      "source_reference": {{
        "chapter_id": {chapter_index},
        "position_in_chapter": "early/middle/late",
        "adaptation_type": "direct/condensed"
      }},
      "estimated_duration": 2.0,
      "pacing": "slow/medium/fast",
      "importance": "key/supporting/transitional"
    }}
  ],
  "chapter_summary": "本章内容概要（100字内）",
  "key_events": ["关键事件1", "关键事件2"]
}}
```"""

CHAPTER_TO_SCENES_PROMPT_COMPRESSED = """将以下小说章节内容转换为精简剧本场景。

## 章节信息

章节索引: {chapter_index}
章节标题: {chapter_title}

## 章节内容

{chapter_content}

## 参考数据

### 人物信息
{characters_info}

### 世界观设定
{worldbuilding_info}

## 处理策略: COMPRESSED (高度压缩)

### 核心原则

1. **极度精简**: 只提取1-2个最关键场景
2. **只保留核心**: 冲突/转折/高潮场景
3. **删除过渡**: 跳过日常/铺垫内容
4. **对白精简**: 只保留推动情节的核心对白

### 场景筛选优先级

1. 重大冲突/对抗场景
2. 关键信息揭示
3. 角色命运转折
4. 情感高潮时刻

### 转换要求

- 每个场景时长控制在30秒-1分钟
- 对白不超过3-5句
- 动作描写精简到1-2句
- 只标注必要的技术备注

### ⚠️ 角色名称规范化（必须遵守）

- characters_present 和 dialogues.character 必须使用「人物信息」中的「正式名称」
- 不要使用别名！例如：如果正式名称是"山羊头"，别名是"人羊"、"裁判"，则必须填写"山羊头"

## 输出 JSON

```json
{{
  "chapter_index": {chapter_index},
  "scenes": [
    {{
      "scene_number": 1,
      "heading": {{
        "int_ext": "INT/EXT",
        "location": "地点",
        "sub_location": "",
        "time": "日/夜"
      }},
      "description": "精简场景描述（1句）",
      "characters_present": ["角色正式名称"],
      "action_lines": ["关键动作"],
      "dialogues": [
        {{
          "character": "角色正式名称",
          "parenthetical": "简短指示",
          "line": "核心台词",
          "extension": "",
          "emotion_tag": ""
        }}
      ],
      "source_reference": {{
        "chapter_id": {chapter_index},
        "position_in_chapter": "middle",
        "adaptation_type": "condensed"
      }},
      "estimated_duration": 0.5,
      "pacing": "fast",
      "importance": "key"
    }}
  ],
  "chapter_summary": "一句话概要",
  "key_events": ["最关键事件"]
}}
```

如果本章没有关键场景，可以返回空的 scenes 数组。"""

CHAPTER_TO_SCENES_PROMPT_EXPANDED = """将以下小说章节内容转换为详细剧本场景。

## 章节信息

章节索引: {chapter_index}
章节标题: {chapter_title}

## 章节内容

{chapter_content}

## 参考数据

### 人物信息
{characters_info}

### 世界观设定
{worldbuilding_info}

## 处理策略: EXPANDED (扩展处理)

### 核心原则

1. **详细展开**: 提取5-10个场景，充分展现内容
2. **丰富细节**: 补充环境描述、角色反应、氛围渲染
3. **扩展互动**: 丰富角色对话和互动细节
4. **添加过渡**: 增加过渡场景保持连贯

### 扩展策略

1. **环境描写扩展**
   - 详细的场景氛围描述
   - 时间/天气/光线变化
   - 背景人物/声音

2. **角色互动扩展**
   - 角色微表情、肢体语言
   - 眼神交流、小动作
   - 角色间的张力

3. **对白扩展**
   - 保留所有重要对白
   - 添加反应性对白
   - 补充暗示性对话

4. **镜头建议**
   - 详细的镜头语言建议
   - 慢动作/特写时机
   - 环境镜头

### 转换要求

- 每个场景时长1-3分钟
- 对白可包含6-10句
- 动作描写3-5句
- 提供详细技术备注

### ⚠️ 角色名称规范化（必须遵守）

- characters_present 和 dialogues.character 必须使用「人物信息」中的「正式名称」
- 不要使用别名！例如：如果正式名称是"山羊头"，别名是"人羊"、"裁判"，则必须填写"山羊头"

## 输出 JSON

```json
{{
  "chapter_index": {chapter_index},
  "scenes": [
    {{
      "scene_number": 1,
      "heading": {{
        "int_ext": "INT/EXT",
        "location": "详细地点",
        "sub_location": "具体位置",
        "time": "日/夜/黄昏"
      }},
      "description": "详细场景描述（3-5句，包含氛围渲染）",
      "characters_present": ["角色正式名称1", "角色正式名称2"],
      "action_lines": [
        "详细动作1",
        "详细动作2",
        "角色反应",
        "环境细节"
      ],
      "dialogues": [
        {{
          "character": "角色正式名称",
          "parenthetical": "详细表演指示",
          "line": "完整台词",
          "extension": "",
          "emotion_tag": "情感标签"
        }}
      ],
      "technical_notes": {{
        "camera_suggestions": [
          "WIDE SHOT: 展示场景全貌",
          "CLOSE ON: 角色表情特写",
          "POV: 主观视角"
        ],
        "sound_notes": "环境音效详细描述",
        "music_notes": "配乐风格建议",
        "vfx_notes": "特效需求(如有)"
      }},
      "source_reference": {{
        "chapter_id": {chapter_index},
        "position_in_chapter": "位置",
        "adaptation_type": "expanded"
      }},
      "estimated_duration": 2.5,
      "pacing": "medium",
      "importance": "key/supporting"
    }}
  ],
  "chapter_summary": "详细内容概要（150字内）",
  "key_events": ["事件1", "事件2", "事件3"]
}}
```"""

# ============================================================================
# 内心转外在转换指南
# ============================================================================

INNER_TO_OUTER_GUIDE = """
## 内心活动 → 外在表现 转换表

| 内心状态 | 外在表现 |
|---------|---------|
| 惊讶    | 瞳孔放大、后退、倒吸凉气、手中物品掉落 |
| 愤怒    | 握拳、咬牙、面色涨红、呼吸急促 |
| 悲伤    | 垂头、肩膀颤抖、眼眶泛红、捂脸 |
| 恐惧    | 瞳孔收缩、发抖、冷汗、僵住不动 |
| 犹豫    | 脚步停顿、目光游移、握拳又松开 |
| 下决心  | 深呼吸、目光坚定、挺直脊背 |
| 喜悦    | 嘴角上扬、眼睛发亮、脚步轻快 |
| 紧张    | 吞咽口水、攥紧衣角、目光闪烁 |
| 疑惑    | 皱眉、歪头、目光在对象间来回 |
| 轻蔑    | 嘴角上挑、斜眼、不屑地哼声 |
| 思考    | 眯眼、手指轻敲、目光望向远方 |
| 隐藏情绪 | 表情僵硬、刻意放松、握紧又松开拳头 |
"""

# ============================================================================
# 全局场景优化提示词
# ============================================================================

SCENE_OPTIMIZATION_PROMPT = """对以下章节提取的场景进行全局优化。

## 所有章节场景

{all_scenes_json}

## 叙事结构参考

{narrative_structure}

## 优化任务

1. **场景编号重排**: 分配全局连续编号

2. **转场设计**: 为相邻场景设计转场
   - CUT TO: 直接切换
   - DISSOLVE TO: 时间流逝
   - SMASH CUT TO: 戏剧性切换
   - INTERCUT: 平行叙事

3. **平行叙事处理**: 识别并标记交叉剪辑场景

4. **闪回/闪前处理**: 标记时间跳跃

5. **重复场景合并**: 合并同一地点的相似场景

6. **时长校准**: 根据场景重要性调整时长

7. **节奏平衡**: 确保动静结合

## 输出 JSON

```json
{{
  "optimized_scenes": [
    {{
      "global_scene_number": 1,
      "original_chapter": 0,
      "original_scene_number": 1,
      "heading": {{}},
      "description": "",
      "characters_present": [],
      "action_lines": [],
      "dialogues": [],
      "technical_notes": {{}},
      "source_reference": {{}},
      "estimated_duration": 0,
      "pacing": "",
      "importance": ""
    }}
  ],
  "transitions": [
    {{
      "after_scene": 1,
      "type": "CUT TO:",
      "note": ""
    }}
  ],
  "parallel_narratives": [
    {{
      "scene_groups": [[1, 3], [2, 4]],
      "description": "交叉剪辑描述"
    }}
  ],
  "optimization_notes": ["优化说明"]
}}
```"""

# ============================================================================
# 集数划分提示词 (LLM 智能决策)
# ============================================================================

EPISODE_DIVISION_PROMPT = """你是专业的动漫剧本策划师，请根据以下场景数据和用户配置，智能划分集数。

## 📊 用户配置

| 参数 | 值 |
|------|-----|
| 目标集数 | {target_episodes} 集 |
| 单集时长 | {episode_duration} 分钟 |
| 正片时长 | {content_duration} 分钟 (扣除OP/ED) |
| 目标总时长 | {total_target_duration} 分钟 |

## 📈 实际内容数据

| 参数 | 值 |
|------|-----|
| 场景总数 | {total_scenes} 个 |
| 内容总时长 | {total_content_duration:.1f} 分钟 |
| 平均场景时长 | {avg_scene_duration:.2f} 分钟 |

## 🎯 内容量分析

**内容充足度 = {content_ratio:.1%}** (实际内容时长 ÷ 目标总时长)

- 充足度 > 100%: 内容超量，需要精简或增加集数
- 充足度 80-100%: 内容适中，可按目标集数划分
- 充足度 50-80%: 内容偏少，建议减少集数或每集时长
- 充足度 < 50%: 内容严重不足，需要大幅调整

## 📝 场景列表

{scenes_summary}

## 🎬 划分原则

### 1. 优先保证目标集数
- 用户指定了 {target_episodes} 集，应尽量满足
- 如果内容不足，每集时长可以适当缩短
- 只有在内容严重不足（充足度<40%）时才建议减少集数

### 2. 智能场景分配
- 按叙事逻辑分割，避免在对话/战斗中途断开
- 每集应有相对完整的小故事弧
- 关键场景（importance=key）适合作为集的高潮或结尾

### 3. 悬念设计
- 每集结尾应有悬念或钩子
- 悬念类型: crisis(危机)/revelation(揭示)/choice(选择)/twist(转折)

### 4. 节奏平衡
- 避免某集全是文戏或武戏
- 根据场景 pacing 属性（slow/medium/fast）合理分配

### 5. 叙事结构对齐
根据目标集数自动调整三幕结构:
- 第一幕 (约25%集数): 世界观建立、激励事件
- 第二幕 (约50%集数): 挑战升级、中点转折
- 第三幕 (约25%集数): 高潮、结局

## ⚠️ 特殊情况处理

1. **内容不足时 (充足度<80%)**
   - 首选: 保持目标集数，缩短每集时长
   - 备选: 如果缩短后每集<1分钟，建议减少集数
   - 在 decision_notes 中说明调整原因

2. **内容超量时 (充足度>120%)**
   - 可建议增加集数
   - 或在每集中选择更关键的场景

3. **场景数过少时**
   - 如果场景数 < 目标集数，每集可能只有1-2个场景
   - 这种情况下应如实分配，不要人为合并

## 📤 输出 JSON

```json
{{
  "decision": {{
    "recommended_episodes": {target_episodes},
    "actual_episodes": "实际划分的集数",
    "avg_episode_duration": "每集平均时长",
    "decision_reason": "决策理由"
  }},
  "episodes": [
    {{
      "episode_number": 1,
      "title": "集标题（根据内容起名）",
      "summary": "集概要（1-2句）",
      "scene_indices": [1, 2, 3],
      "chapter_coverage": [0, 1],
      "estimated_duration": 2.5,
      "end_hook": {{
        "type": "crisis/revelation/choice/twist",
        "description": "悬念描述"
      }},
      "pacing_notes": "节奏说明"
    }}
  ],
  "decision_notes": [
    "说明1: ...",
    "说明2: ..."
  ]
}}
```

请确保:
1. scene_indices 使用场景的 global_scene_number
2. 所有场景都被分配到某一集
3. 场景按顺序分配，不要打乱叙事顺序
4. 如果调整了集数，在 decision_notes 中详细说明原因"""

# ============================================================================
# 对白转换提示词
# ============================================================================

DIALOGUE_CONVERSION_PROMPT = """将小说对话转换为剧本对白格式。

## 原始对话

{original_dialogue}

## 场景上下文

地点: {location}
在场角色: {characters}
情境: {context}

## 角色信息

{character_info}

## 转换要求

1. **口语化调整**
   - 书面语 → 口语
   - 例: "我对此事毫不知情" → "我什么都不知道"

2. **表演指示**
   - 从描写中提取情绪/语气
   - 简洁，不超过3个词
   - 例: (冷漠)、(颤抖着)、(强作镇定)

3. **角色特征保持**
   - 老派角色保留部分文言
   - 年轻角色更口语化
   - 保持势力/身份特征

4. **特殊对白类型**
   - V.O.: 内心独白
   - O.S.: 画外音
   - CONT'D: 续接台词

## 输出 JSON

```json
{{
  "dialogues": [
    {{
      "character": "角色名",
      "parenthetical": "表演指示",
      "line": "转换后的台词",
      "extension": "",
      "emotion_tag": "情感标签",
      "original": "原始对话"
    }}
  ],
  "conversion_notes": "转换说明"
}}
```"""

# ============================================================================
# 章节摘要提示词 (用于长篇小说分批处理)
# ============================================================================

CHAPTER_SUMMARY_PROMPT = """为以下章节生成摘要，用于剧本改编的上下文传递。

## 章节内容

{chapter_content}

## 摘要要求

生成500-800字的摘要，包含:

1. **主要事件**: 1-3个关键情节点
2. **出场人物**: 主要角色及其行为
3. **场景变化**: 地点转换
4. **情节进展**: 对主线的推动
5. **情感基调**: 本章整体氛围
6. **可视化元素**: 适合改编为场景的内容

## 输出 JSON

```json
{{
  "chapter_index": {chapter_index},
  "summary": "章节摘要",
  "key_events": ["事件1", "事件2"],
  "characters_involved": ["角色1", "角色2"],
  "locations": ["地点1", "地点2"],
  "emotional_tone": "情感基调",
  "visual_highlights": ["可视化亮点1", "可视化亮点2"],
  "plot_advancement": "对主线的推动"
}}
```"""

# ============================================================================
# 剧本报告生成提示词
# ============================================================================

SCREENPLAY_REPORT_PROMPT = """生成剧本改编报告。

## 剧本数据

{screenplay_data}

## 原著数据

章节数: {chapter_count}
主要角色: {main_characters}

## 报告要求

1. **改编统计**
   - 总集数、总场景数、总时长
   - 压缩比、保留率

2. **角色分析**
   - 各角色出场统计
   - 戏份分布

3. **节奏分析**
   - 各集时长分布
   - 高潮点位置

4. **改编决策记录**
   - 删减内容
   - 扩展内容
   - 调整内容

## 输出 JSON

```json
{{
  "statistics": {{
    "total_episodes": 0,
    "total_scenes": 0,
    "total_duration": 0,
    "avg_scenes_per_episode": 0,
    "compression_ratio": 0
  }},
  "character_stats": {{}},
  "pacing_analysis": {{}},
  "adaptation_decisions": [],
  "recommendations": []
}}
```"""

