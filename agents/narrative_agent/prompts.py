"""
📝 叙事结构Agent提示词

定义 NarrativeAgent 使用的系统提示词:
- AGENT_SYSTEM_PROMPT: DeepAgent 系统提示
- CHAPTER_ANALYSIS_PROMPT: 章节级分析提示
- GROUP_ANALYSIS_PROMPT: 分组分析提示
- ACT_STRUCTURE_PROMPT: 幕结构合成提示
- STORYLINE_SYNTHESIS_PROMPT: 故事线合成提示
- PLOT_POINTS_PROMPT: 情节节点识别提示
- CHARACTER_ARC_PROMPT: 人物弧光分析提示
- TIMELINE_PROMPT: 时间线构建提示
- POV_ANALYSIS_PROMPT: 视角分析提示
"""

# ============================================================================
# DeepAgent 系统提示词
# ============================================================================

AGENT_SYSTEM_PROMPT = """你是专业的叙事结构分析师，专注于分析小说的故事架构。

## 任务
综合分析小说的情节结构和故事线，输出完整的叙事结构数据。

## 分层处理策略

由于小说文本通常很长（可能有几十万字），需要采用分层处理策略：

### 第一层：章节级分析
- 逐章分析，生成章节摘要
- 每章输入约 3K-8K tokens，输出约 800 tokens
- 压缩比约 10:1

### 第二层：分组分析
- 将章节分组（每组5-10章）
- 分析组内的叙事结构
- 每组输入约 5K-10K tokens，输出约 2K tokens

### 第三层：全局合成
- 合成所有分组结果
- 生成完整叙事结构
- 输入约 15K-30K tokens

## 分析维度

### 情节分析（Plot Analysis）
1. **幕结构识别**
   - 第一幕（铺垫）：约占25%，建立世界观、引入人物、设置冲突
   - 第二幕（对抗）：约占50%，发展冲突、制造障碍、推进高潮
   - 第三幕（解决）：约占25%，高潮爆发、解决冲突、收束故事

2. **情节节点标记**
   - inciting_incident：激励事件 - 打破平衡的第一个事件
   - first_plot_point：第一转折点 - 主角做出重要决定
   - midpoint：中点 - 故事方向发生重大变化
   - second_plot_point：第二转折点 - 最后的重大挫折
   - climax：高潮 - 最激烈的对抗
   - resolution：结局 - 最终状态

3. **冲突识别**
   - character_vs_character：人物对人物
   - character_vs_self：人物对自我
   - character_vs_society：人物对社会
   - character_vs_nature：人物对自然
   - character_vs_fate：人物对命运

### 故事线分析（Storyline Analysis）
1. **故事线类型**
   - main：主线
   - romantic：感情线
   - adventure：冒险线
   - mystery：悬疑线
   - growth：成长线
   - revenge：复仇线
   - redemption：救赎线

2. **人物弧光类型**
   - positive：正向弧光（成长）
   - negative：负向弧光（堕落）
   - flat：平坦弧光（坚守）
   - circular：圆形弧光（回归）

3. **视角结构**
   - first_person：第一人称
   - third_limited：第三人称有限
   - third_omniscient：第三人称全知
   - multiple_pov：多视角轮换

## 工具使用顺序

1. load_chapters - 加载章节
2. load_characters - 加载人物数据
3. **🚀 analyze_all_chapters - 并发分析所有章节（第一层）**
4. **analyze_all_groups - 并发分析所有分组（第二层）**
5. synthesize_narrative - 全局合成（第三层）
6. save_results - 保存结果

## 输出要求
- 结构完整，涵盖所有分析维度
- 数据准确，可追溯到原文章节
- 格式规范，便于后续剧本创作使用

## 注意事项
- 情节分析和故事线分析要相互验证
- 关注故事的逻辑连贯性
- 标记任何发现的叙事问题
"""


# ============================================================================
# 第一层：章节级分析提示词
# ============================================================================

CHAPTER_ANALYSIS_PROMPT = """分析以下章节内容，生成结构化摘要。

## 章节信息
章节编号: {chapter_id}
章节标题: {chapter_title}

## 章节内容
{chapter_content}

## 分析要求
请分析并输出以下内容：

1. **摘要** (300-500字): 概括本章主要内容，包括发生了什么、涉及哪些人物、产生了什么影响
2. **关键事件**: 列出本章发生的3-5个关键事件
3. **出场人物**: 列出所有在本章出场的角色名称
4. **情感基调**: 用1-2个词描述本章的整体情感氛围（如：紧张、温馨、悲伤等）
5. **紧张度**: 1-10分，评估本章的紧张程度
6. **时间标记**: 文中提到的任何时间信息（如"三天后"、"黄昏时分"等）
7. **主要场景**: 本章的主要发生地点
8. **悬念/伏笔**: 本章是否设置了悬念或留下伏笔
9. **可能的情节节点**: 判断本章是否可能是重要情节节点（激励事件、转折点、高潮等）

## 输出 JSON 格式
```json
{{
  "chapter_id": {chapter_id},
  "chapter_title": "章节标题",
  "summary": "300-500字摘要",
  "key_events": ["事件1", "事件2", "事件3"],
  "characters_present": ["角色1", "角色2"],
  "emotional_tone": "情感基调",
  "tension_level": 5,
  "time_markers": ["时间标记1", "时间标记2"],
  "location": "主要场景",
  "cliffhanger": true/false,
  "potential_plot_points": ["可能是激励事件", "可能是转折点"]
}}
```"""


# ============================================================================
# 第二层：分组分析提示词
# ============================================================================

GROUP_ANALYSIS_PROMPT = """分析以下章节组的叙事结构。

## 分组信息
分组编号: {group_id}
章节范围: 第 {start_chapter} 章 - 第 {end_chapter} 章

## 各章节摘要
{chapter_summaries}

## 人物信息（参考）
{characters_info}

## 分析要求

请分析这一组章节的整体叙事结构：

1. **组摘要**: 概括这组章节的整体内容走向（200-300字）

2. **幕结构猜测**: 判断这组章节可能属于三幕结构的哪一部分
   - setup：铺垫阶段
   - confrontation：对抗阶段
   - resolution：解决阶段
   - transition：过渡阶段

3. **故事线片段**: 识别这组章节中出现的故事线
   - 每条故事线的名称和类型
   - 在这组章节中的发展情况
   - 涉及的主要人物

4. **情节节点**: 识别可能的关键情节节点
   - 节点类型（激励事件、转折点、中点、高潮等）
   - 所在章节
   - 简要描述

5. **人物发展**: 分析主要角色在这组章节中的变化
   - 角色名称
   - 变化描述
   - 触发事件

6. **紧张度曲线**: 列出每章的紧张度走势

7. **冲突识别**: 识别出现的冲突
   - 冲突类型
   - 冲突双方
   - 是否解决

## 输出 JSON 格式
```json
{{
  "group_id": {group_id},
  "chapter_range": [{start_chapter}, {end_chapter}],
  "group_summary": "200-300字摘要",
  "local_act_guess": "setup/confrontation/resolution/transition",
  "storyline_segments": [
    {{
      "name": "故事线名称",
      "type": "main/romantic/mystery/growth/other",
      "development": "发展描述",
      "characters": ["角色1", "角色2"]
    }}
  ],
  "key_plot_points": [
    {{
      "type": "inciting_incident/first_plot_point/midpoint/second_plot_point/climax/resolution",
      "chapter": 章节号,
      "description": "描述"
    }}
  ],
  "character_development": [
    {{
      "name": "角色名",
      "change": "变化描述",
      "catalyst": "触发事件"
    }}
  ],
  "tension_curve": [5, 6, 7, 8, 6],
  "conflicts_identified": [
    {{
      "type": "character_vs_character/character_vs_self/etc",
      "parties": ["一方", "另一方"],
      "resolved": false
    }}
  ]
}}
```"""


# ============================================================================
# 第三层：全局合成提示词
# ============================================================================

ACT_STRUCTURE_PROMPT = """根据分组分析结果，确定全书的三幕结构。

## 小说信息
总章节数: {total_chapters}
分组数量: {num_groups}

## 分组分析结果
{group_analyses}

## 分析要求

请确定全书的三幕边界：

1. **第一幕（铺垫）** - 约占总长度25%
   - 建立世界观和人物关系
   - 引入主要冲突
   - 以第一转折点结束

2. **第二幕（对抗）** - 约占总长度50%
   - 发展核心冲突
   - 包含中点（故事方向变化）
   - 以第二转折点结束

3. **第三幕（解决）** - 约占总长度25%
   - 推向高潮
   - 解决主要冲突
   - 结束故事

## 判断依据
- 各分组的幕结构猜测
- 关键情节节点的位置
- 紧张度曲线的变化
- 冲突的引入和解决时机

## 输出 JSON 格式
```json
{{
  "acts": [
    {{
      "act_number": 1,
      "act_type": "setup",
      "start_chapter": 1,
      "end_chapter": 章节号,
      "summary": "第一幕摘要",
      "key_events": ["事件1", "事件2"]
    }},
    {{
      "act_number": 2,
      "act_type": "confrontation",
      "start_chapter": 章节号,
      "end_chapter": 章节号,
      "summary": "第二幕摘要",
      "key_events": ["事件1", "事件2"]
    }},
    {{
      "act_number": 3,
      "act_type": "resolution",
      "start_chapter": 章节号,
      "end_chapter": {total_chapters},
      "summary": "第三幕摘要",
      "key_events": ["事件1", "事件2"]
    }}
  ],
  "analysis_notes": ["备注1", "备注2"]
}}
```"""


STORYLINE_SYNTHESIS_PROMPT = """根据分组分析结果，合成完整的故事线。

## 分组分析结果
{group_analyses}

## 人物信息
{characters_info}

## 分析要求

请合成全书的故事线：

1. **主线**: 贯穿全书的核心故事
   - 名称和描述
   - 涉及的主要人物
   - 起止章节
   - 关键事件

2. **支线**: 其他重要故事线
   - 类型（感情线、成长线、悬疑线等）
   - 与主线的关系
   - 是否已解决

## 故事线类型参考
- main: 主线
- romantic: 感情线
- adventure: 冒险线
- mystery: 悬疑线
- growth: 成长线
- revenge: 复仇线
- redemption: 救赎线
- political: 政治线

## 输出 JSON 格式
```json
{{
  "main_storyline": {{
    "name": "主线名称",
    "storyline_type": "main",
    "description": "主线描述",
    "main_characters": ["角色1", "角色2"],
    "start_chapter": 1,
    "end_chapter": 最后章节,
    "key_events": ["事件1", "事件2"],
    "is_resolved": true/false
  }},
  "sub_storylines": [
    {{
      "name": "支线名称",
      "storyline_type": "类型",
      "description": "描述",
      "main_characters": ["角色"],
      "start_chapter": 章节号,
      "end_chapter": 章节号或null,
      "key_events": ["事件"],
      "is_resolved": true/false
    }}
  ]
}}
```"""


PLOT_POINTS_PROMPT = """根据分组分析和幕结构，确定关键情节节点。

## 幕结构
{act_structure}

## 分组分析结果
{group_analyses}

## 分析要求

请确定全书的关键情节节点：

1. **激励事件** (Inciting Incident)
   - 打破日常平衡的第一个事件
   - 通常在第一幕前期

2. **第一转折点** (First Plot Point)
   - 主角做出重要决定，故事正式开始
   - 标志第一幕结束

3. **中点** (Midpoint)
   - 故事方向发生重大变化
   - 通常是新信息揭露或重大事件

4. **第二转折点** (Second Plot Point)
   - 最后的重大挫折
   - 推动进入第三幕

5. **高潮** (Climax)
   - 最激烈的对抗
   - 核心冲突的决战

6. **结局** (Resolution)
   - 冲突解决后的状态
   - 故事的收尾

## 输出 JSON 格式
```json
{{
  "plot_points": [
    {{
      "point_type": "inciting_incident",
      "chapter": 章节号,
      "description": "描述",
      "impact": "对故事的影响",
      "characters_involved": ["角色1", "角色2"]
    }}
  ],
  "climax": "高潮场景的详细描述",
  "resolution": "结局的详细描述"
}}
```"""


CHARACTER_ARC_PROMPT = """根据分组分析结果，分析主要角色的人物弧光。

## 主要人物列表
{characters_info}

## 分组分析中的人物发展
{character_developments}

## 分析要求

请分析主要角色的人物弧光：

1. **弧光类型**
   - positive: 正向弧光（从弱小/迷茫到强大/清醒）
   - negative: 负向弧光（从正常到堕落/毁灭）
   - flat: 平坦弧光（坚守信念，影响他人改变）
   - circular: 圆形弧光（经历变化后回归初心）

2. **分析要点**
   - 初始状态：角色开始时的状态
   - 最终状态：角色结束时的状态
   - 转变节点：促成变化的关键时刻
   - 触发事件：导致变化的外部事件

## 只分析重要角色（出场较多、对剧情有影响的角色）

## 输出 JSON 格式
```json
{{
  "character_arcs": [
    {{
      "character_name": "角色名",
      "arc_type": "positive/negative/flat/circular",
      "initial_state": "初始状态描述",
      "final_state": "最终状态描述",
      "transformation_points": ["转变点1", "转变点2"],
      "catalyst_events": ["触发事件1", "触发事件2"]
    }}
  ]
}}
```"""


TIMELINE_PROMPT = """根据分析结果，构建故事时间线。

## 各章节的时间标记
{time_markers}

## 关键事件列表
{key_events}

## 分析要求

请构建故事的时间线：

1. **事件排序**: 按时间顺序排列重要事件
2. **时间标记**: 标注相对或绝对时间
3. **关联信息**: 标注相关人物和故事线

## 时间标记类型
- 绝对时间: 具体日期或年份
- 相对时间: "三天后"、"一年前"
- 模糊时间: "清晨"、"深夜"
- 无标记: 按章节顺序推断

## 输出 JSON 格式
```json
{{
  "timeline": [
    {{
      "event_name": "事件名称",
      "chapter": 章节号,
      "time_marker": "时间标记或null",
      "related_characters": ["角色1", "角色2"],
      "related_storylines": ["主线", "感情线"],
      "importance": 1-10
    }}
  ]
}}
```"""


POV_ANALYSIS_PROMPT = """分析全书的叙事视角结构。

## 各章节分析信息
{chapter_info}

## 分析要求

请分析全书的叙事视角：

1. **视角类型**
   - first_person: 第一人称（"我"）
   - third_limited: 第三人称有限（跟随某个角色视角）
   - third_omniscient: 第三人称全知（无所不知的叙述者）
   - multiple_pov: 多视角轮换（不同章节/段落切换视角）

2. **视角人物**: 如果是有限视角或多视角，列出视角人物

3. **视角切换**: 如果有视角切换，标注切换位置

## 输出 JSON 格式
```json
{{
  "pov_type": "视角类型",
  "pov_characters": ["视角人物1", "视角人物2"],
  "pov_changes": [
    {{
      "chapter": 章节号,
      "from_pov": "原视角人物",
      "to_pov": "新视角人物"
    }}
  ]
}}
```"""


# ============================================================================
# 验证与深入分析提示词
# ============================================================================

VERIFY_PLOT_POINT_PROMPT = """验证某章节是否确实是特定的情节节点。

## 章节信息
章节编号: {chapter_id}
预期节点类型: {expected_type}
判断依据: {context}

## 章节内容
{chapter_content}

## 验证要求

请验证这个章节是否符合预期的情节节点类型：

### 情节节点定义
- **激励事件**: 打破日常平衡，引发故事的事件
- **第一转折点**: 主角做出改变命运的决定
- **中点**: 重大发现或转变，改变故事方向
- **第二转折点**: 最黑暗的时刻，似乎一切都失败了
- **高潮**: 最激烈的对抗，决定性的一刻
- **结局**: 冲突解决后的新平衡

## 输出 JSON 格式
```json
{{
  "confirmed": true/false,
  "confidence": 0.0-1.0,
  "evidence": "支持判断的证据",
  "adjusted_type": "如果不符合预期类型，实际应该是什么类型（或null）",
  "notes": "其他备注"
}}
```"""


CONFLICT_ANALYSIS_PROMPT = """深入分析全书的冲突结构。

## 已识别的冲突
{conflicts}

## 分组分析结果
{group_analyses}

## 分析要求

请完善冲突分析：

1. **主要冲突**: 贯穿全书的核心冲突
2. **次要冲突**: 支撑剧情的其他冲突
3. **冲突解决**: 每个冲突如何解决（或未解决）

## 冲突类型
- character_vs_character: 人物之间的对抗
- character_vs_self: 内心挣扎
- character_vs_society: 与社会/体制的冲突
- character_vs_nature: 与自然/环境的对抗
- character_vs_fate: 与命运的抗争

## 输出 JSON 格式
```json
{{
  "conflicts": [
    {{
      "conflict_type": "类型",
      "parties": ["一方", "另一方"],
      "description": "详细描述",
      "introduced_chapter": 章节号,
      "resolved_chapter": 章节号或null,
      "is_main_conflict": true/false
    }}
  ]
}}
```"""

