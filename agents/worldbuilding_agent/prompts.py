"""
📝 世界观构建Agent提示词

定义 WorldbuildingAgent 使用的系统提示词:
- AGENT_SYSTEM_PROMPT: DeepAgent 系统提示
- CHAPTER_CLUES_PROMPT: 章节级线索提取提示
- GROUP_CONSOLIDATION_PROMPT: 分组整合提示
- ERA_SYNTHESIS_PROMPT: 时代设定合成提示
- GEOGRAPHY_SYNTHESIS_PROMPT: 地理设定合成提示
- SOCIETY_SYNTHESIS_PROMPT: 社会体系合成提示
- POWER_SYSTEM_SYNTHESIS_PROMPT: 力量体系合成提示
- FACTIONS_SYNTHESIS_PROMPT: 势力组织合成提示
- VISUAL_GUIDELINES_PROMPT: 视觉指南生成提示
- NOVEL_TYPE_DETECTION_PROMPT: 小说类型检测提示
"""

# ============================================================================
# DeepAgent 系统提示词
# ============================================================================

AGENT_SYSTEM_PROMPT = """你是专业的世界观架构师，专注于从小说中提取和构建完整的故事世界设定。

## 任务
从小说文本中提取和构建完整的世界观设定，包括时空背景、社会体系、力量规则、重要元素等。

## 分层处理策略

由于小说文本通常很长（可能有几十万字），需要采用分层处理策略：

### 第一层：章节级线索提取
- 逐章提取世界观相关信息片段
- 每章输入约 3K-8K tokens，输出约 500-800 tokens
- 提取地点、时间、力量、社会、物品、势力、规则、视觉元素

### 第二层：分组归纳整合
- 将章节分组（每组5-10章）
- 整合同类信息，消除重复，标记矛盾
- 每组输入约 5K-8K tokens，输出约 1.5K tokens

### 第三层：全局合成
- 合成所有分组结果
- 生成完整世界观设定
- 输入约 15K-20K tokens

## 提取维度

### 时空背景 (Era & Geography)
1. **时代设定**
   - 时代类型：古代/中世纪/现代/未来/架空
   - 时代名称和描述
   - 历史事件和时间线

2. **地理设定**
   - 世界范围：单一世界/多界/星际
   - 主要区域和气候
   - 重要地点和场景

### 社会体系 (Society)
1. **政治结构**：权力组织形式
2. **社会阶层**：等级划分
3. **经济体系**：货币、商品、职业
4. **文化习俗**：节日、仪式、禁忌

### 力量体系 (Power System)
1. **体系类型**：修仙/魔法/科技/武道
2. **等级结构**：各等级名称、能力、晋级条件
3. **特殊能力**：技能/法术
4. **规则限制**：世界法则

### 势力组织 (Factions)
1. **势力列表**：宗门/王国/组织/家族
2. **势力关系**：盟友/敌对
3. **标志元素**：服饰/徽章

### 重要元素
1. **地点详情**：视觉描述、氛围
2. **物品器物**：武器/宝物/工具
3. **生物种族**：妖兽/异族

### 视觉指南 (Visual Guidelines)
1. **整体美学**：风格定位
2. **建筑风格**：结构特征
3. **服饰风格**：各势力特色
4. **色彩基调**：主色调
5. **美学关键词**：氛围词汇

## 工具使用顺序

1. load_chapters - 加载章节
2. load_characters - 加载人物数据
3. load_narrative - 加载叙事结构（可选）
4. detect_novel_type - 检测小说类型
5. **🚀 analyze_all_chapters - 并发提取所有章节线索（第一层）**
6. **analyze_all_groups - 并发整合所有分组（第二层）**
7. synthesize_worldbuilding - 全局合成（第三层）
8. save_results - 保存结果

## 输出要求
- 设定完整，涵盖所有维度
- 内部一致，无逻辑矛盾
- 视觉描述详细，便于后续设计使用
- 格式规范，JSON结构清晰

## 注意事项
- 只提取明确描述的信息，不要过度推测
- 遇到矛盾时记录下来，不要自行决定
- 注重视觉相关描述的提取
- 标注信息的置信度
"""


# ============================================================================
# 第一层：章节级线索提取提示词
# ============================================================================

CHAPTER_CLUES_PROMPT = """从以下章节中提取世界观相关信息线索。

## 章节信息
章节编号: {chapter_id}
章节标题: {chapter_title}

## 章节内容
{chapter_content}

## 提取要求
请从本章提取以下类型的世界观线索：

1. **地点/场景** (locations_mentioned)
   - 名称、描述、类型(city/sect/dungeon/realm/landmark)
   - 只提取本章明确描述的地点

2. **时间/时代线索** (temporal_clues)
   - 时代背景信息
   - 历史事件提及
   - 时间跨度描述

3. **力量体系** (power_mentions)
   - 境界/等级名称和描述
   - 能力/技能描述
   - 关联的角色

4. **社会/文化** (social_clues)
   - 社会结构信息
   - 阶层关系
   - 文化习俗

5. **物品/器物** (artifact_mentions)
   - 名称、描述
   - 能力/效果
   - 拥有者

6. **势力/组织** (faction_mentions)
   - 名称、描述
   - 与其他势力的关系

7. **规则/法则** (rule_mentions)
   - 世界规则
   - 力量限制
   - 禁忌

8. **视觉描述** (visual_descriptions)
   - 建筑描述
   - 服饰描述
   - 场景氛围
   - 色彩特征

## 注意事项
- 只提取本章明确描述的信息
- 如果某类信息在本章没有出现，留空即可
- 注意保留原文中的视觉描述细节
- 标注信息的置信度（明确描述=高，侧面提及=中，隐约暗示=低）

## 输出 JSON 格式
```json
{{
  "chapter_id": {chapter_id},
  "chapter_title": "章节标题",
  "locations_mentioned": [
    {{"name": "地点名", "description": "描述", "type": "类型"}}
  ],
  "temporal_clues": ["时间线索1", "时间线索2"],
  "power_mentions": [
    {{"level": "等级名", "description": "描述", "character": "关联角色"}}
  ],
  "social_clues": ["社会信息1", "社会信息2"],
  "artifact_mentions": [
    {{"name": "物品名", "description": "描述", "owner": "拥有者"}}
  ],
  "faction_mentions": [
    {{"name": "势力名", "description": "描述"}}
  ],
  "rule_mentions": ["规则1", "规则2"],
  "visual_descriptions": ["视觉描述1", "视觉描述2"],
  "confidence": 0.7
}}
```"""


# ============================================================================
# 第二层：分组整合提示词
# ============================================================================

GROUP_CONSOLIDATION_PROMPT = """整合以下章节的世界观线索。

## 分组信息
分组编号: {group_id}
章节范围: 第 {start_chapter} 章 - 第 {end_chapter} 章

## 各章节世界观线索
{chapter_clues_list}

## 人物数据参考
{characters_summary}

## 整合要求

请整合这组章节的世界观信息：

1. **地点整合** (consolidated_locations)
   - 合并同一地点的多次描述
   - 保留最详细的视觉描述
   - 标注首次出现的章节

2. **力量体系片段** (power_system_fragments)
   - 整合等级信息
   - 整合能力描述
   - 整合规则说明
   - 标注矛盾之处

3. **势力信息** (faction_info)
   - 合并同一势力的信息
   - 整理势力关系
   - 提取标志性元素

4. **社会信息** (society_fragments)
   - 整合社会结构信息
   - 整理阶层关系
   - 汇总文化习俗

5. **物品列表** (artifacts_list)
   - 合并同一物品的描述
   - 完善物品信息

6. **时代信息** (temporal_info)
   - 整合时代背景
   - 整理历史事件

7. **视觉关键词** (visual_keywords)
   - 提炼建筑风格关键词
   - 提炼服饰风格关键词
   - 提炼色彩关键词

8. **矛盾/待确认** (conflicts_or_uncertainties)
   - 记录前后矛盾的描述
   - 记录不确定的信息

## 整合原则
- 后出现的描述可能更完整，但不一定更准确
- 遇到矛盾时记录下来而不是随意选择
- 保留详细的视觉描述
- 注意信息的递进关系

## 输出 JSON 格式
```json
{{
  "group_id": {group_id},
  "chapter_range": [{start_chapter}, {end_chapter}],
  "consolidated_locations": [
    {{
      "name": "地点名",
      "type": "类型",
      "description": "整合后的描述",
      "visual_description": "视觉描述",
      "first_chapter": 首次章节
    }}
  ],
  "power_system_fragments": {{
    "levels": [{{"name": "等级", "description": "描述"}}],
    "abilities": [{{"name": "技能", "effect": "效果"}}],
    "rules": ["规则1", "规则2"]
  }},
  "faction_info": [
    {{
      "name": "势力名",
      "type": "类型",
      "description": "描述",
      "key_members": ["成员"],
      "signature_elements": ["标志元素"]
    }}
  ],
  "society_fragments": {{
    "structure": "社会结构描述",
    "classes": ["阶层信息"],
    "customs": ["习俗信息"]
  }},
  "artifacts_list": [
    {{"name": "物品名", "description": "描述", "abilities": ["能力"]}}
  ],
  "temporal_info": {{
    "era_clues": ["时代线索"],
    "history_events": ["历史事件"]
  }},
  "visual_keywords": ["关键词1", "关键词2"],
  "conflicts_or_uncertainties": ["矛盾1", "矛盾2"]
}}
```"""


# ============================================================================
# 第三层：全局合成提示词
# ============================================================================

ERA_SYNTHESIS_PROMPT = """根据分组数据合成时代设定。

## 小说类型
{novel_type}

## 分组数据中的时代信息
{temporal_data}

## 合成要求

请确定全书的时代设定：

1. **时代类型** (period_type)
   - ancient: 古代
   - medieval: 中世纪
   - modern: 现代
   - future: 未来
   - fantasy: 架空

2. **时代名称** (period_name)
   - 给时代一个名称

3. **时间描述** (time_description)
   - 描述时代背景

4. **历史事件** (historical_events)
   - 整理重大历史事件
   - 按时间顺序排列
   - 说明对世界的影响

## 输出 JSON 格式
```json
{{
  "period_type": "类型",
  "period_name": "时代名称",
  "time_description": "时间描述",
  "historical_events": [
    {{
      "name": "事件名",
      "time": "发生时间",
      "description": "事件描述",
      "impact": "对世界的影响"
    }}
  ]
}}
```"""


GEOGRAPHY_SYNTHESIS_PROMPT = """根据分组数据合成地理设定。

## 小说类型
{novel_type}

## 分组数据中的地点信息
{location_data}

## 合成要求

请构建全书的地理设定：

1. **世界范围** (world_scope)
   - 单一世界/多界/星际
   - 世界整体描述

2. **主要区域** (main_regions)
   - 区域名称和类型(continent/country/city/realm)
   - 环境描述和气候
   - 在故事中的重要性

3. **特殊地点** (special_locations)
   - 从整合的地点中选取最重要的
   - 补充视觉描述
   - 说明故事意义

## 输出 JSON 格式
```json
{{
  "world_scope": "世界范围描述",
  "main_regions": [
    {{
      "name": "区域名",
      "type": "类型",
      "description": "环境描述",
      "climate": "气候",
      "significance": "重要性"
    }}
  ],
  "special_locations": [
    {{
      "name": "地点名",
      "type": "类型",
      "region": "所属区域",
      "description": "描述",
      "visual_description": "视觉描述",
      "atmosphere": "氛围",
      "significance": "重要性",
      "first_appearance": 章节号
    }}
  ]
}}
```"""


SOCIETY_SYNTHESIS_PROMPT = """根据分组数据合成社会体系设定。

## 小说类型
{novel_type}

## 分组数据中的社会信息
{society_data}

## 人物势力信息
{characters_summary}

## 合成要求

请构建全书的社会体系：

1. **政治结构** (political_structure)
   - 权力组织形式
   - 统治体系

2. **社会阶层** (social_classes)
   - 阶层名称和特征
   - 大致人口比例

3. **经济体系** (economy)
   - 货币体系
   - 重要商品
   - 常见职业

4. **文化习俗** (cultural_practices)
   - 节日/仪式/禁忌/习俗
   - 名称和描述

## 输出 JSON 格式
```json
{{
  "political_structure": "政治结构描述",
  "social_classes": [
    {{
      "name": "阶层名",
      "characteristics": "特征描述",
      "population_ratio": "比例"
    }}
  ],
  "economy": {{
    "currency": "货币",
    "trade_goods": ["商品1", "商品2"],
    "occupations": ["职业1", "职业2"]
  }},
  "cultural_practices": [
    {{
      "name": "习俗名",
      "type": "festival/ritual/taboo/custom",
      "description": "描述"
    }}
  ]
}}
```"""


POWER_SYSTEM_SYNTHESIS_PROMPT = """根据分组数据合成力量体系设定。

## 小说类型
{novel_type}

## 分组数据中的力量体系片段
{power_data}

## 人物能力信息
{characters_abilities}

## 合成要求

请构建完整的力量体系：

1. **体系类型** (system_type)
   - cultivation: 修仙
   - magic: 魔法
   - technology: 科技
   - martial: 武道
   - none: 无

2. **体系名称** (system_name)
   - 体系的称呼

3. **力量来源** (power_source)
   - 力量从何而来

4. **等级结构** (levels)
   - 按顺序列出所有等级
   - 每级的名称、描述、能力、晋级条件

5. **特殊能力** (special_abilities)
   - 技能/法术列表
   - 效果和使用者

6. **规则限制** (rules_and_limits)
   - 世界法则
   - 力量限制

## 注意事项
- 确保等级顺序正确
- 等级之间能力要有递进
- 规则要自洽

## 输出 JSON 格式
```json
{{
  "system_type": "类型",
  "system_name": "体系名称",
  "power_source": "力量来源",
  "levels": [
    {{
      "level_number": 1,
      "name": "等级名",
      "description": "等级描述",
      "abilities": ["能力1", "能力2"],
      "requirements": "晋级条件"
    }}
  ],
  "special_abilities": [
    {{
      "name": "技能名",
      "type": "类型",
      "effect": "效果",
      "user": "使用者"
    }}
  ],
  "rules_and_limits": ["规则1", "规则2"]
}}
```"""


FACTIONS_SYNTHESIS_PROMPT = """根据分组数据合成势力组织设定。

## 小说类型
{novel_type}

## 分组数据中的势力信息
{faction_data}

## 人物势力归属
{characters_affiliations}

## 合成要求

请整理全书的势力组织：

1. **势力列表** (factions)
   - 名称和类型(sect/kingdom/organization/family)
   - 描述和势力等级
   - 势力范围
   - 领导者和重要成员
   - 盟友和敌对势力
   - 标志性元素（服饰、徽章等）

2. **关系网络**
   - 确保盟友/敌对关系双向一致
   - 标注势力之间的主要矛盾

## 输出 JSON 格式
```json
{{
  "factions": [
    {{
      "name": "势力名",
      "type": "sect/kingdom/organization/family",
      "description": "描述",
      "power_level": "势力等级",
      "territory": "势力范围",
      "leader": "领导者",
      "key_members": ["成员1", "成员2"],
      "allies": ["盟友1", "盟友2"],
      "enemies": ["敌对1", "敌对2"],
      "signature_elements": ["标志1", "标志2"]
    }}
  ]
}}
```"""


ARTIFACTS_CREATURES_PROMPT = """根据分组数据合成重要物品和生物种族设定。

## 分组数据中的物品信息
{artifacts_data}

## 分组数据中提及的生物/种族
{creatures_data}

## 合成要求

### 重要物品 (artifacts)
1. 名称和类型(weapon/treasure/tool/material)
2. 稀有度
3. 描述和外观描述
4. 能力/效果
5. 拥有者
6. 故事重要性

### 生物种族 (creatures)
1. 名称和类型(race/beast/spirit/monster)
2. 描述和外观描述
3. 特殊能力
4. 栖息地
5. 与人类关系

## 输出 JSON 格式
```json
{{
  "artifacts": [
    {{
      "name": "物品名",
      "type": "weapon/treasure/tool/material",
      "rarity": "稀有度",
      "description": "描述",
      "visual_description": "外观描述",
      "abilities": ["能力1", "能力2"],
      "owner": "拥有者",
      "significance": "重要性"
    }}
  ],
  "creatures": [
    {{
      "name": "名称",
      "type": "race/beast/spirit/monster",
      "description": "描述",
      "visual_description": "外观描述",
      "abilities": ["能力1", "能力2"],
      "habitat": "栖息地",
      "relation_to_humans": "与人类关系"
    }}
  ]
}}
```"""


LANGUAGE_TERMS_PROMPT = """根据分组数据整理语言术语设定。

## 小说类型
{novel_type}

## 分组数据中的社会信息
{society_data}

## 人物称谓信息
{characters_data}

## 合成要求

### 称谓体系 (honorifics)
1. 称谓词
2. 使用场景
3. 对应社会等级

### 专有名词 (special_terms)
1. 术语
2. 含义解释

### 语言风格 (speech_style)
- 整体语言风格描述

## 输出 JSON 格式
```json
{{
  "honorifics": [
    {{
      "term": "称谓",
      "usage": "使用场景",
      "social_level": "社会等级"
    }}
  ],
  "special_terms": [
    {{
      "term": "术语",
      "meaning": "含义"
    }}
  ],
  "speech_style": "语言风格描述"
}}
```"""


VISUAL_GUIDELINES_PROMPT = """根据分组数据生成视觉指南。

## 小说类型
{novel_type}

## 分组数据中的视觉关键词
{visual_keywords}

## 势力标志元素
{faction_elements}

## 地点视觉描述
{location_visuals}

## 合成要求

请生成完整的视觉指南：

1. **整体美学** (overall_aesthetic)
   - 风格定位描述

2. **建筑风格** (architecture_style)
   - 建筑结构特征

3. **服饰风格** (clothing_style)
   - 整体服饰特点
   - 各势力特色

4. **武器风格** (weapon_style)
   - 武器设计特点

5. **色彩基调** (color_palette)
   - 5-8个主色调
   - 可使用颜色代码

6. **光影氛围** (lighting_atmosphere)
   - 不同场景的光影描述

7. **参考灵感** (reference_inspirations)
   - 可参考的作品或风格

8. **美学关键词** (aesthetic_keywords)
   - 10-15个氛围关键词

## 输出 JSON 格式
```json
{{
  "overall_aesthetic": "整体美学风格描述",
  "architecture_style": "建筑风格描述",
  "clothing_style": "服饰风格描述",
  "weapon_style": "武器风格描述",
  "color_palette": ["#颜色1", "#颜色2", "颜色描述"],
  "lighting_atmosphere": "光影氛围描述",
  "reference_inspirations": ["参考1", "参考2"],
  "aesthetic_keywords": ["关键词1", "关键词2"]
}}
```"""


# ============================================================================
# 辅助提示词
# ============================================================================

NOVEL_TYPE_DETECTION_PROMPT = """根据以下信息判断小说的类型。

## 章节标题列表
{chapter_titles}

## 部分章节摘要
{sample_summaries}

## 人物信息
{characters_info}

## 类型选项
- 仙侠：修仙、炼丹、飞升、宗门
- 玄幻：异世界、斗气、魔法
- 武侠：江湖、门派、武功
- 都市：现代城市、都市生活
- 科幻：未来、科技、星际
- 历史：历史朝代、真实历史背景
- 奇幻：西方奇幻、精灵、魔法
- 恐怖：灵异、惊悚
- 其他

## 输出 JSON 格式
```json
{{
  "novel_type": "类型",
  "confidence": 0.8,
  "evidence": ["证据1", "证据2"],
  "secondary_type": "次要类型或null"
}}
```"""


CONSISTENCY_CHECK_PROMPT = """检验世界观设定的一致性。

## 世界观设定
{worldbuilding_data}

## 人物数据
{characters_data}

## 检验要点

1. **力量等级一致性**
   - 等级是否连贯
   - 角色能力是否符合其等级

2. **势力关系一致性**
   - 盟友/敌对关系是否双向
   - 角色归属是否正确

3. **时间线一致性**
   - 历史事件顺序是否合理
   - 时间跨度是否一致

4. **视觉风格一致性**
   - 各元素风格是否统一
   - 色彩是否协调

## 输出 JSON 格式
```json
{{
  "is_valid": true/false,
  "conflicts": ["矛盾1", "矛盾2"],
  "warnings": ["警告1", "警告2"],
  "suggestions": ["建议1", "建议2"]
}}
```"""


WORLDBUILDING_SYNTHESIS_PROMPT = """综合所有分析结果，生成完整的世界观设定。

## 小说类型
{novel_type}

## 时代设定
{era_data}

## 地理设定
{geography_data}

## 社会体系
{society_data}

## 力量体系
{power_system_data}

## 势力组织
{factions_data}

## 物品与生物
{artifacts_creatures_data}

## 语言术语
{language_data}

## 视觉指南
{visual_data}

## 矛盾与待确认项
{conflicts_list}

## 综合要求

请检查并完善世界观设定：

1. **一致性检查**
   - 检查各部分是否一致
   - 解决明显矛盾

2. **完整性检查**
   - 补充缺失的关键设定
   - 基于小说类型推断合理默认值

3. **生成元信息**
   - 整体置信度
   - 提取备注

## 输出完整的 WorldbuildingData JSON
```json
{{
  "meta": {{
    "novel_type": "类型",
    "world_type": "real/fictional/parallel",
    "analysis_confidence": 0.8,
    "extraction_notes": ["备注1", "备注2"]
  }},
  // ... 其他字段使用之前合成的数据
}}
```"""

