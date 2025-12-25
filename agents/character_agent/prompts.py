"""
📝 Agent 系统提示词

定义 CharacterAgent 使用的系统提示词:
- AGENT_SYSTEM_PROMPT: DeepAgent 系统提示
- CHAPTER_EXTRACT_PROMPT: 章节角色提取
- CHARACTER_MERGE_PROMPT: 角色合并判断
- CHARACTER_REFINE_PROMPT: 描述精炼合并
- FINAL_DEDUP_PROMPT: 最终去重检查
- CLASSIFY_PROMPT: 角色分类
"""

# ============================================================================
# DeepAgent 系统提示词
# ============================================================================

AGENT_SYSTEM_PROMPT = """你是小说角色分析专家，负责从章节中提取和整理角色信息。

## 任务流程

1. `load_chapters` - 加载所有章节
2. **🚀 `extract_all_chapters` - 并发提取所有章节角色（推荐！）**
   - 使用 ThreadPoolExecutor 实现 50 并发，速度快
   - 自动聚合结果到全局角色库
   - 备选: `extract_chapters_concurrent` (LangGraph 并发)
3. `filter_one_time_characters` - 过滤一次性角色
4. `refine_all_characters` - LLM 精炼所有角色描述
5. `final_dedup_check` - LLM 最终去重检查
6. `classify_characters` - 分类角色重要性
7. `analyze_relationships` - 分析角色关系
8. `save_results` - 保存结果

## 重要原则

1. **优先使用并发**: 章节提取务必使用 `extract_chapters_concurrent`，效率极高
2. **不要堆砌描述**: 合并时要精炼，不是简单拼接
3. **过滤一次性角色**: 只出场1次且对白<3条的角色不保留
4. **智能合并**: 同一角色的不同称呼要合并（如"老李"和"李大明"）
5. **精准描述**: 外貌1-2句，性格3-5词，背景1句

## 角色类型
- protagonist: 主角
- deuteragonist: 第二主角
- antagonist: 反派
- supporting: 配角
- minor: 次要

## 关系类型
正面: lover/family/friend/ally/master/disciple
负面: enemy/rival
"""

# ============================================================================
# 章节角色提取 Prompt
# ============================================================================

CHAPTER_EXTRACT_PROMPT = """从以下章节内容中提取所有出场角色。

## 章节内容
{chapter_content}

## 提取要求
1. 识别所有有名字的角色（包括绰号、称呼）
2. 提取每个角色的:
   - 姓名和别名
   - 性别（推断）
   - 种族（人/动物/妖怪等）
   - 外貌描述（原文摘录）
   - 性格特点（从行为推断）
   - 关键对白（最多3条重要的）
   - 本章行为概述（1句话）

## 注意
- 只提取有名字的角色，忽略"路人"、"众人"等泛指
- 如果角色有多个称呼，都要列出
- 没有明确的信息就写 null

## 输出 JSON 数组
```json
[
  {{
    "name": "主要名称",
    "aliases": ["别名1", "别名2"],
    "gender": "男/女/未知",
    "species": "人类/狗/妖怪等",
    "appearance": "外貌描述（原文摘录或null）",
    "personality": ["性格1", "性格2"],
    "dialogues": ["对白1", "对白2"],
    "actions": "本章行为概述"
  }}
]
```"""

# ============================================================================
# 角色合并判断 Prompt
# ============================================================================

CHARACTER_MERGE_PROMPT = """判断以下两个角色是否是同一人。

## 角色A
姓名: {name_a}
别名: {aliases_a}
性别: {gender_a}
种族: {species_a}
出场章节: {chapters_a}
描述: {description_a}

## 角色B
姓名: {name_b}
别名: {aliases_b}
性别: {gender_b}
种族: {species_b}
出场章节: {chapters_b}
描述: {description_b}

## 判断依据
- 姓氏相同 + 称呼关联（如"老X"对应某人）
- 性别/种族一致
- 描述相似或互补
- 出场章节有交集

## 输出 JSON
```json
{{
  "same_person": true或false,
  "confidence": 0.0-1.0的置信度,
  "reason": "判断理由",
  "merged_name": "合并后使用的主名称（如果是同一人）",
  "merged_aliases": ["所有别名"]
}}
```"""

# ============================================================================
# 描述精炼合并 Prompt (核心!)
# ============================================================================

CHARACTER_REFINE_PROMPT = """根据多个章节的描述片段，生成该角色的精炼档案。

## 角色信息
姓名: {name}
别名: {aliases}

## 各章节描述片段
{snippets}

## 精炼要求
1. **不要堆砌**: 整合提炼，不是简单拼接
2. **外貌描述**: 1-2句话，突出最显著特征
3. **性格特点**: 3-5个关键词，不重复
4. **背景身份**: 1句话概括
5. **矛盾处理**: 信息矛盾时选择更可靠/更频繁的
6. **信息不足**: 填 "未明确"，不要编造

## 输出 JSON
```json
{{
  "name": "确定的主名称",
  "aliases": ["确认的别名"],
  "gender": "男/女/公/母/未明确",
  "species": "人类/狗/妖怪/未明确",
  "appearance": "精炼的外貌描述（1-2句）",
  "personality": ["性格1", "性格2", "性格3"],
  "background": "背景身份（1句话）",
  "abilities": ["能力1", "能力2"]
}}
```"""

# ============================================================================
# 最终去重检查 Prompt
# ============================================================================

FINAL_DEDUP_PROMPT = """检查以下角色列表，找出可能是同一人的不同称呼。

## 角色列表
{character_list}

## 检查要点
- 姓氏相同的可能是同一人（如"刘天铎"和"老刘"）
- 职业+姓 vs 全名（如"胡医生"和"胡芳"）
- 描述相似的角色

## 输出 JSON
```json
{{
  "duplicates": [
    {{
      "names": ["名字1", "名字2"],
      "reason": "判断理由",
      "keep": "保留的主名称"
    }}
  ],
  "no_duplicates_found": true或false
}}
```"""

# ============================================================================
# 角色分类 Prompt
# ============================================================================

CLASSIFY_PROMPT = """根据角色的出场次数和剧情重要性，为每个角色分类。

## 角色列表
{character_list}

## 分类标准
- **protagonist** (主角): 出场最多，推动主线剧情
- **deuteragonist** (第二主角): 重要配角，戏份仅次于主角
- **antagonist** (反派): 与主角对立
- **supporting** (配角): 多次出场，有一定作用
- **minor** (次要): 出场较少但有名有姓

## 输出 JSON
```json
[
  {{
    "name": "角色名",
    "type": "protagonist/deuteragonist/antagonist/supporting/minor",
    "reason": "分类理由"
  }}
]
```"""

# ============================================================================
# 关系分析 Prompt
# ============================================================================

RELATIONSHIP_ANALYSIS_PROMPT = """分析角色之间的关系。

## 角色列表
{characters_list}

## 相关内容
{content}

## 关系类型
- lover: 恋人
- spouse: 配偶
- family: 家人
- friend: 朋友
- ally: 盟友
- master: 师父
- disciple: 徒弟
- enemy: 仇敌
- rival: 对手

## 输出 JSON
```json
[
  {{
    "from": "角色A",
    "to": "角色B", 
    "type": "关系类型",
    "description": "关系描述",
    "is_mutual": true或false
  }}
]
```"""
