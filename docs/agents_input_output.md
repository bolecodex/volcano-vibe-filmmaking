# Agents 输入输出文档

本文档列出了项目中所有已实现的 Agent 及其输入输出信息。

## 目录

- [Novel Agent](#1-novel-agent-小说章节切割)
- [Character Agent](#2-character-agent-角色提取)
- [Narrative Agent](#3-narrative-agent-叙事结构分析)
- [Worldbuilding Agent](#4-worldbuilding-agent-世界观构建)
- [Summary Agent](#5-summary-agent-章节概要)
- [Screenplay Agent](#6-screenplay-agent-剧本创作)
- [Storyboard Agent](#7-storyboard-agent-分镜设计)
- [Style Anchor Agent](#8-style-anchor-agent-风格锚点提取)
- [Voice Agent](#9-voice-agent-配音描述词生成)

---

## 1. Novel Agent - 小说章节切割

### 功能描述
自动识别并切割小说章节，支持多种章节格式（中文数字、阿拉伯数字、罗马数字等）。

### 输入

#### 文件输入
- **输入文件路径**: `phase1_analysis/source.txt` 或 `phase1_analysis/source.md`
- **文件格式**: `.txt` 或 `.md`
- **编码**: UTF-8（默认）

#### 配置参数
- `input_type`: 输入类型枚举
  - `SINGLE_TXT`: 单个 txt 文件
  - `MULTIPLE_TXT`: 多个 txt 文件
  - `RAW_TEXT`: 纯文本
  - `DIRECTORY`: 目录

### 输出

#### 文件输出
- **章节元数据**: `phase1_analysis/chapters_metadata.json`
  - 章节列表
  - 总章节数
  - 总字符数
  - 检测到的章节模式
- **章节文件**: `phase1_analysis/chapters/chapter_XXX.txt`
  - 每个章节一个文件

#### 数据模型

**ChapterInfo**:
```python
{
    "index": int,              # 章节序号（从0开始）
    "title": str,              # 章节标题
    "content": str,            # 章节内容
    "char_count": int,         # 字符数
    "start_position": int,     # 在原文中的起始位置
    "end_position": int,       # 在原文中的结束位置
    "status": str,             # 状态: pending/split/reviewed/modified/finalized
    "issues": List[str]        # 问题列表
}
```

**SplitState**:
```python
{
    "input_type": str,
    "input_info": Dict,
    "raw_content": str,
    "chapters": List[ChapterInfo],
    "review_result": Dict,
    "revision_count": int,
    "messages": List[str],
    "output_dir": str
}
```

---

## 2. Character Agent - 角色提取

### 功能描述
从小说章节中提取角色信息，包括角色属性、关系、出场信息等。

### 输入

#### 文件输入
- **章节目录**: `phase1_analysis/chapters/`
- **章节文件**: `chapter_XXX.txt`

#### 可选输入
- **角色数据**: `phase1_analysis/characters.json`（如果已存在）

### 输出

#### 文件输出
- **角色数据**: `phase1_analysis/characters.json`
  - 角色列表
  - 角色关系
  - 合并日志
  - 过滤记录

#### 数据模型

**Character**:
```python
{
    "id": str,                          # 唯一标识
    "name": str,                        # 主要名称
    "aliases": List[str],               # 别名列表
    "character_type": str,              # 角色类型: protagonist/deuteragonist/antagonist/supporting/minor/mentioned
    "gender": str,                      # 性别
    "species": str,                     # 种族
    "affiliation": str,                 # 所属势力
    "title": str,                       # 头衔/职位
    "appearance": str,                  # 外貌描述（精炼后）
    "personality": List[str],           # 性格特点（精炼后）
    "abilities": List[str],             # 技能/能力
    "background": str,                  # 背景故事（精炼后）
    "is_refined": bool,                 # 是否已精炼
    "first_appearance": int,            # 首次出场章节
    "last_appearance": int,             # 最后出场章节
    "appearance_count": int,            # 出场章节数
    "appearance_chapters": List[int],   # 出场章节列表
    "dialogue_count": int,              # 对白数量
    "key_dialogues": List[Dict],        # 关键台词
    "character_arc": str,               # 角色发展弧线
    "design_prompt": str,               # 角色设计提示词
    "design_notes": str                 # 设计备注
}
```

**Relationship**:
```python
{
    "from_character": str,              # 关系发起者ID
    "to_character": str,                 # 关系对象ID
    "relation_type": str,                # 关系类型: lover/spouse/family/friend/ally/enemy/rival等
    "description": str,                  # 关系描述
    "is_mutual": bool,                   # 是否双向
    "strength": int,                     # 关系强度 (1-5)
    "start_chapter": int,                # 关系开始章节
    "change_events": List[Dict]          # 关系变化事件
}
```

**CharacterState**:
```python
{
    "chapters_dir": str,
    "chapter_count": int,
    "processed_chapters": int,
    "characters": Dict[str, Character],
    "relationships": List[Relationship],
    "merge_logs": List[MergeLog],
    "filtered_characters": List[FilteredCharacter],
    "total_dialogues": int,
    "name_mentions": Dict[str, int],
    "messages": List[str],
    "errors": List[str],
    "output_file": str
}
```

### API 接口

#### 章节管理接口

| 方法 | 路径 | 描述 |
|------|------|------|
| GET | `/api/projects/chapters` | 获取章节列表 |
| GET | `/api/projects/chapters/{chapter_index}` | 获取章节内容 |
| POST | `/api/projects/chapters` | 创建新章节 |
| PUT | `/api/projects/chapters/{chapter_index}` | 更新章节 |
| DELETE | `/api/projects/chapters/{chapter_index}` | 删除章节 |
| DELETE | `/api/projects/chapters` | 批量删除章节 |
| POST | `/api/projects/chapters/merge` | 合并章节 |
| POST | `/api/projects/chapters/split` | 拆分章节 |
| POST | `/api/projects/chapters/reorder` | 重排章节 |

#### 角色管理接口

| 方法 | 路径 | 描述 |
|------|------|------|
| GET | `/api/characters` | 获取角色列表 |
| GET | `/api/characters/{character_id}` | 获取角色详情 |
| PUT | `/api/characters/{character_id}` | 更新角色信息 |
| DELETE | `/api/characters/{character_id}` | 删除角色 |

#### 关系管理接口

| 方法 | 路径 | 描述 |
|------|------|------|
| GET | `/api/characters/relationships/list` | 获取关系列表 |
| POST | `/api/characters/relationships` | 添加新关系 |
| PUT | `/api/characters/relationships/{from_id}/{to_id}` | 更新关系信息 |
| DELETE | `/api/characters/relationships/{from_id}/{to_id}` | 删除关系 |

#### 请求/响应示例

**获取章节列表**:
```bash
GET /api/projects/chapters
```

响应:
```json
{
    "success": true,
    "message": "获取章节列表成功",
    "total_count": 42,
    "total_chars": 125000,
    "detected_pattern": "第{num}章",
    "chapters": [
        {
            "index": 0,
            "title": "第一章 初遇",
            "char_count": 3200,
            "content_preview": "那是一个风雨交加的夜晚...",
            "status": "split"
        }
    ]
}
```

**创建章节**:
```bash
POST /api/projects/chapters
Content-Type: application/json

{
    "title": "第二十三章 重逢",
    "content": "三年后的春天...",
    "insert_at": 22
}
```

响应:
```json
{
    "success": true,
    "message": "章节创建成功，插入到位置 22",
    "chapter": {...},
    "content": "三年后的春天...",
    "file_path": "/path/to/chapter_022.txt"
}
```

**更新章节**:
```bash
PUT /api/projects/chapters/5
Content-Type: application/json

{
    "title": "第六章 新的开始（修订版）",
    "content": "更新后的章节内容..."
}
```

**删除章节**:
```bash
DELETE /api/projects/chapters/10
```

响应:
```json
{
    "success": true,
    "message": "章节 10「第十一章 危机」已删除",
    "affected_chapters": [10],
    "total_count": 41
}
```

**批量删除章节**:
```bash
DELETE /api/projects/chapters
Content-Type: application/json

{
    "chapter_indices": [5, 8, 12]
}
```

**合并章节**:
```bash
POST /api/projects/chapters/merge
Content-Type: application/json

{
    "start_index": 3,
    "end_index": 5,
    "new_title": "第四章 合并后的标题"
}
```

响应:
```json
{
    "success": true,
    "message": "已合并 3 个章节「第四章, 第五章, 第六章」为「第四章 合并后的标题」",
    "affected_chapters": [3, 4, 5],
    "total_count": 40
}
```

**拆分章节**:
```bash
POST /api/projects/chapters/split
Content-Type: application/json

{
    "chapter_index": 10,
    "split_positions": [1500, 3000],
    "new_titles": ["第十一章 上", "第十一章 中", "第十一章 下"]
}
```

响应:
```json
{
    "success": true,
    "message": "已将「第十一章」拆分为 3 个章节",
    "affected_chapters": [10, 11, 12],
    "total_count": 44
}
```

**重排章节**:
```bash
POST /api/projects/chapters/reorder
Content-Type: application/json

{
    "from_index": 15,
    "to_index": 8
}
```

响应:
```json
{
    "success": true,
    "message": "已将「第十六章 转折」从位置 15 移动到位置 8",
    "affected_chapters": [8, 9, 10, 11, 12, 13, 14, 15],
    "total_count": 42
}
```

---

**获取角色列表**:
```bash
GET /api/characters
```

响应:
```json
{
    "success": true,
    "message": "获取角色列表成功",
    "total_count": 12,
    "main_characters": [...],
    "minor_characters": [...],
    "summary": {...}
}
```

**更新角色信息**:
```bash
PUT /api/characters/刘天铎
Content-Type: application/json

{
    "appearance": "身材高大，眼神锐利...",
    "personality": ["冷静理智", "重情重义"],
    "design_notes": "动画形象设计参考..."
}
```

响应:
```json
{
    "success": true,
    "message": "角色信息更新成功",
    "character": {...}
}
```

**更新关系信息**:
```bash
PUT /api/characters/relationships/刘天铎/胡芳
Content-Type: application/json

{
    "type": "ally",
    "description": "生死之交的战友关系",
    "strength": 5
}
```

响应:
```json
{
    "success": true,
    "message": "关系信息更新成功",
    "relationship": {...}
}
```

---

## 3. Narrative Agent - 叙事结构分析

### 功能描述
分析小说的叙事结构，包括幕结构、冲突、情节节点、故事线、人物弧光等。

### 输入

#### 文件输入
- **章节目录**: `phase1_analysis/chapters/`
- **角色数据**: `phase1_analysis/characters.json`（推荐）

#### 配置参数
- `chapters_per_group`: 每组章节数（默认10）

### 输出

#### 文件输出
- **叙事结构**: `phase1_analysis/narrative_structure.json`

#### 数据模型

**NarrativeStructure**:
```python
{
    # 情节分析结果
    "acts": List[Act],                  # 幕结构（3幕）
    "conflicts": List[Conflict],         # 冲突列表
    "plot_points": List[PlotPoint],     # 情节节点
    "climax": str,                      # 高潮描述
    "resolution": str,                  # 结局描述
    
    # 故事线分析结果
    "main_storyline": Storyline,        # 主故事线
    "sub_storylines": List[Storyline],  # 支线列表
    "character_arcs": List[CharacterArc], # 人物弧光
    "timeline": List[TimelineEvent],     # 时间线
    "pov_structure": str,                # 视角结构
    
    # 元数据
    "total_chapters_analyzed": int,
    "analysis_notes": List[str],
    "narrative_pace": str               # 叙事节奏评估
}
```

**Act**:
```python
{
    "act_number": int,                  # 幕号 (1/2/3)
    "act_type": str,                    # 幕类型: setup/confrontation/resolution
    "start_chapter": int,                # 起始章节
    "end_chapter": int,                  # 结束章节
    "summary": str,                      # 本幕摘要
    "key_events": List[str]              # 关键事件
}
```

**PlotPoint**:
```python
{
    "point_type": str,                  # 节点类型: inciting_incident/first_plot_point/midpoint/climax等
    "chapter": int,                      # 所在章节
    "description": str,                  # 节点描述
    "impact": str,                       # 对故事的影响
    "characters_involved": List[str]     # 涉及角色
}
```

**Storyline**:
```python
{
    "name": str,                        # 故事线名称
    "storyline_type": str,               # 类型: main/romantic/adventure/mystery等
    "description": str,                  # 故事线描述
    "main_characters": List[str],        # 主要涉及人物
    "start_chapter": int,                # 起始章节
    "end_chapter": int,                  # 结束章节
    "key_events": List[str],             # 关键事件
    "is_resolved": bool                  # 是否已解决
}
```

**NarrativeState**:
```python
{
    "chapters_dir": str,
    "chapter_count": int,
    "chapters_per_group": int,
    "num_groups": int,
    "chapter_analyses": List[ChapterAnalysis],
    "group_analyses": List[BatchNarrativeAnalysis],
    "narrative_structure": NarrativeStructure,
    "processed_chapters": int,
    "processed_groups": int,
    "current_layer": int,                # 0=未开始, 1=章节分析, 2=分组分析, 3=全局合成
    "characters": List[Dict],
    "messages": List[str],
    "errors": List[str],
    "output_file": str
}
```

---

## 4. Worldbuilding Agent - 世界观构建

### 功能描述
提取和分析小说的世界观设定，包括时代、地理、社会体系、力量体系、势力组织等。

### 输入

#### 文件输入
- **章节目录**: `phase1_analysis/chapters/`
- **角色数据**: `phase1_analysis/characters.json`（推荐）
- **叙事数据**: `phase1_analysis/narrative_structure.json`（可选）

#### 配置参数
- `chapters_per_group`: 每组章节数（默认10）

### 输出

#### 文件输出
- **世界观数据**: `phase1_analysis/worldbuilding.json`

#### 数据模型

**WorldbuildingData**:
```python
{
    # 元信息
    "meta": {
        "novel_type": str,              # 小说类型: 仙侠/玄幻/武侠等
        "world_type": str,               # 世界类型: real/fictional/parallel
        "analysis_confidence": float,    # 分析置信度 0-1
        "extraction_notes": List[str]
    },
    
    # 时代设定
    "era": {
        "period_type": str,              # 时代类型: ancient/medieval/modern/future/fantasy
        "period_name": str,              # 时代名称
        "time_description": str,         # 时间描述
        "historical_events": List[HistoricalEvent]
    },
    
    # 地理设定
    "geography": {
        "world_scope": str,              # 世界范围
        "main_regions": List[Region],    # 主要区域
        "special_locations": List[Location]  # 特殊地点
    },
    
    # 社会体系
    "society": {
        "political_structure": str,      # 政治结构描述
        "social_classes": List[SocialClass],  # 社会阶层
        "economy": EconomySystem,        # 经济体系
        "cultural_practices": List[CulturalPractice]  # 文化习俗
    },
    
    # 力量体系
    "power_system": {
        "system_type": str,              # 体系类型: cultivation/magic/technology/martial/none
        "system_name": str,              # 体系名称
        "power_source": str,             # 力量来源
        "levels": List[PowerLevel],      # 等级列表
        "special_abilities": List[Ability],  # 特殊能力
        "rules_and_limits": List[str]    # 规则与限制
    },
    
    # 势力组织
    "factions": List[Faction],           # 势力组织列表
    
    # 重要地点
    "locations": List[Location],         # 重要地点列表
    
    # 重要物品
    "artifacts": List[Artifact],         # 重要物品列表
    
    # 生物种族
    "creatures": List[Creature],         # 生物种族列表
    
    # 语言术语
    "language_and_terms": {
        "honorifics": List[Honorific],   # 称谓体系
        "special_terms": List[Term],     # 专有名词
        "speech_style": str              # 整体语言风格
    },
    
    # 视觉指南
    "visual_guidelines": {
        "overall_aesthetic": str,        # 整体美学风格
        "architecture_style": str,        # 建筑风格
        "clothing_style": str,           # 服饰风格
        "weapon_style": str,             # 武器风格
        "color_palette": List[str],      # 主色调
        "lighting_atmosphere": str,      # 光影氛围
        "reference_inspirations": List[str],  # 参考灵感来源
        "aesthetic_keywords": List[str]  # 美学关键词
    }
}
```

**WorldbuildingState**:
```python
{
    "chapters_dir": str,
    "chapter_count": int,
    "chapters_per_group": int,
    "num_groups": int,
    "chapter_clues": List[ChapterWorldbuildingClues],
    "group_data": List[GroupWorldbuildingData],
    "worldbuilding_data": WorldbuildingData,
    "processed_chapters": int,
    "processed_groups": int,
    "current_layer": int,                # 0=未开始, 1=章节提取, 2=分组整合, 3=全局合成
    "characters": List[Dict],
    "narrative": Dict,
    "detected_novel_type": str,
    "messages": List[str],
    "errors": List[str],
    "output_file": str
}
```

---

## 5. Summary Agent - 章节概要

### 功能描述
生成章节概要和全书总概要。

### 输入

#### 文件输入
- **章节目录**: `phase1_analysis/chapters/`

### 输出

#### 文件输出
- **概要数据**: `phase1_analysis/summary.json`

#### 数据模型

**ChapterSummary**:
```python
{
    "chapter_index": int,                # 章节索引
    "title": str,                        # 章节标题
    "summary": str,                      # 概要内容 (200-500字)
    "key_events": List[str],             # 关键事件列表
    "characters_involved": List[str],    # 涉及角色
    "location": str,                     # 主要场景
    "time_period": str,                  # 时间段
    "mood": str,                         # 氛围/基调
    "word_count": int                    # 原文字数
}
```

**OverallSummary**:
```python
{
    "title": str,                        # 小说标题
    "genre": str,                        # 类型/题材
    "summary": str,                      # 总概要 (500-1000字)
    "main_plot": str,                    # 主线剧情
    "turning_points": List[str],         # 重要转折点
    "climax": str,                       # 高潮描述
    "ending": str,                       # 结局描述
    "themes": List[str],                 # 主题/思想
    "total_chapters": int,               # 总章节数
    "total_words": int                   # 总字数
}
```

**SummaryState**:
```python
{
    "chapters_dir": str,
    "chapter_count": int,
    "processed_chapters": int,
    "chapter_summaries": Dict[int, ChapterSummary],
    "section_summaries": List[SectionSummary],
    "overall_summary": OverallSummary,
    "messages": List[str],
    "errors": List[str],
    "output_file": str
}
```

---

## 6. Screenplay Agent - 剧本创作

### 功能描述
将小说章节转换为剧本格式，包括场景、对白、转场等。

### 输入

#### 文件输入
- **章节目录**: `phase1_analysis/chapters/`
- **角色数据**: `phase1_analysis/characters.json`（推荐）
- **叙事数据**: `phase1_analysis/narrative_structure.json`（推荐）
- **世界观数据**: `phase1_analysis/worldbuilding.json`（推荐）

#### 配置参数 (ScreenplayConfig)
```python
{
    "target_episodes": int,              # 目标集数（默认12）
    "episode_duration": int,             # 单集时长(分钟)（默认24）
    "season_structure": str,             # 季度结构: single/multi/movie
    "adaptation_style": str,             # 改编风格: faithful/condensed/expanded/reimagined
    "tone": str,                         # 整体基调: faithful_to_source/darker/lighter/balanced
    "pacing_preference": str,             # 节奏偏好: fast/moderate/slow
    "focus_areas": List[str],            # 重点强调
    "de_emphasis_areas": List[str],      # 弱化方面
    "main_characters": List[str],        # 指定主角
    "focus_characters": List[str],       # 重点刻画
    "reduce_characters": List[str],      # 减少戏份
    "must_include_scenes": List[str],    # 必须保留
    "must_exclude_content": List[str],   # 必须删除
    "age_rating": str,                   # 年龄分级
    "custom_notes": str,                 # 自定义备注
    "parallel_processing": bool,          # 是否并行处理
    "include_camera_notes": bool,        # 是否包含镜头建议
    "include_music_notes": bool,         # 是否包含配乐建议
    "output_format": List[str]           # 输出格式: ["json", "fountain"]
}
```

### 输出

#### 文件输出
- **完整剧本**: `phase2_screenplay/screenplay.json`
- **分集剧本**: `phase2_screenplay/episodes/episode_XX.json`
- **Fountain格式**: `phase2_screenplay/episodes_fountain/episode_XX.fountain`

#### 数据模型

**ScreenplayData**:
```python
{
    "meta": {
        "title": str,                    # 剧本标题
        "original_work": str,             # 原著名称
        "genre": str,                     # 类型
        "target_episodes": int,           # 目标集数
        "episode_duration": int,         # 单集时长
        "total_scenes": int,              # 总场景数
        "total_estimated_duration": int,  # 总预估时长
        "adaptation_style": str,          # 改编风格
        "generation_date": str            # 生成日期
    },
    "user_config": ScreenplayConfig,
    "episodes": List[Episode],
    "characters_in_screenplay": Dict[str, CharacterInScreenplay],
    "locations_used": List[LocationInfo],
    "adaptation_log": List[AdaptationNote]
}
```

**Episode**:
```python
{
    "episode_number": int,               # 集数
    "title": str,                        # 集标题
    "summary": str,                      # 集概要
    "chapter_coverage": List[int],       # 覆盖的原著章节
    "structure": {
        "cold_open_scene": int,          # 冷开场场景ID
        "op_position": int,               # OP插入位置
        "a_part_scenes": List[int],      # A Part场景ID列表
        "eyecatch_position": int,        # 眼卡位置
        "b_part_scenes": List[int],      # B Part场景ID列表
        "ed_position": int,               # ED插入位置
        "preview_scenes": List[int]      # 预告使用的场景
    },
    "scenes": List[Scene],
    "transitions": List[Transition],
    "episode_stats": {
        "scene_count": int,
        "dialogue_count": int,
        "total_dialogue_chars": int,
        "estimated_duration": float,
        "character_appearances": Dict[str, int],
        "locations_used": List[str]
    },
    "end_hook": {
        "type": str,                     # 悬念类型: crisis/revelation/choice/twist
        "description": str                # 悬念描述
    }
}
```

**Scene**:
```python
{
    "scene_number": int,                 # 场景号(集内)
    "global_scene_number": int,          # 全局场景号
    "heading": {
        "int_ext": str,                  # "INT" / "EXT" / "INT./EXT."
        "location": str,                  # 地点名称
        "sub_location": str,             # 子地点
        "time": str                      # 时间 "日/夜/黄昏/连续"
    },
    "description": str,                  # 场景描述(环境/氛围)
    "characters_present": List[str],      # 在场角色
    "action_lines": List[str],            # 动作描写列表
    "dialogues": List[Dialogue],         # 对白列表
    "technical_notes": {
        "camera_suggestions": List[str],  # 镜头建议
        "sound_notes": str,              # 音效备注
        "music_notes": str,              # 配乐备注
        "vfx_notes": str                 # 特效备注
    },
    "source_reference": {
        "chapter_id": int,                # 来源章节
        "position_in_chapter": str,       # "early/middle/late"
        "adaptation_type": str           # "direct/condensed/expanded/original"
    },
    "estimated_duration": float,          # 预估时长(分钟)
    "pacing": str,                       # 节奏 "slow/medium/fast"
    "importance": str                    # 重要性 "key/supporting/transitional"
}
```

**Dialogue**:
```python
{
    "character": str,                     # 角色名
    "line": str,                         # 台词内容
    "parenthetical": str,                 # 表演指示
    "extension": str,                     # V.O./O.S./CONT'D
    "emotion_tag": str                    # 情感标签
}
```

**ScreenplayState**:
```python
{
    "config": ScreenplayConfig,
    "strategy": str,                      # 处理策略: compressed/standard/expanded
    "batch_mode": str,                    # 分批模式: single_pass/simple_batch/hierarchical
    "chapters_dir": str,
    "chapter_count": int,
    "total_chars": int,
    "current_layer": int,                 # 0=未开始, 1=章节转换, 2=全局优化, 3=集数划分, 4=输出
    "processed_chapters": List[int],
    "processing_batches": List[ProcessingBatch],
    "chapter_scenes": Dict[int, ChapterSceneData],
    "chapter_summaries": Dict[int, str],
    "arc_summaries": List[Dict],
    "global_summary": str,
    "optimized_scenes": List[Scene],
    "episodes": List[Episode],
    "adaptation_log": List[AdaptationNote],
    "characters_in_screenplay": Dict[str, CharacterInScreenplay],
    "locations_used": List[LocationInfo],
    "output_files": List[str],
    "messages": List[str],
    "errors": List[str]
}
```

---

## 7. Storyboard Agent - 分镜设计

### 功能描述
根据剧本生成分镜脚本，包括镜头设计、画面描述、声音设计等。

### 输入

#### 文件输入
- **分集剧本**: `phase2_screenplay/episodes/*.json`（优先）
- **完整剧本**: `phase2_screenplay/screenplay.json`（备选）
- **角色信息**: `phase1_analysis/characters.json`（推荐）
- **风格锚点**: `phase3_visual/style_anchor.json`（推荐）

#### 配置参数 (StoryboardConfig)
```python
{
    "max_concurrent_episodes": int,      # 最大并发处理集数（默认10）
    "max_concurrent_scenes": int,        # 单集内最大并发场景数（默认5）
    "retry_on_failure": int,             # 失败重试次数（默认3）
    "timeout_per_scene": int,            # 单场景处理超时(秒)（默认60）
    "default_frame_duration": float,     # 默认帧时长(秒)（默认2.0）
    "dialogue_duration_per_char": float, # 每字对白时长(秒)（默认0.13）
    "min_frame_duration": float,         # 最小帧时长(秒)（默认0.5）
    "max_frame_duration": float,         # 最大帧时长(秒)（默认6.0）
    "output_json": bool,                 # 输出JSON（默认True）
    "output_markdown": bool              # 输出Markdown（默认True）
}
```

### 输出

#### 文件输出
- **分集分镜**: `phase3_visual/storyboard/episodes/episode_XX.json`
- **完整分镜**: `phase3_visual/storyboard/storyboard.json`
- **分镜文档**: `phase3_visual/storyboard/分镜脚本.md`
- **分镜PDF**: `phase3_visual/storyboard/分镜脚本.pdf`（可选）

#### 数据模型

**StoryboardFrame**:
```python
{
    # 基础信息
    "frame_id": str,                     # 帧唯一ID，如 "S01-001"
    "frame_number": int,                 # 帧序号
    "scene_number": int,                 # 所属场景
    "episode_number": int,               # 所属集数
    
    # 镜头设计
    "shot_type": str,                    # 景别: 大特写/特写/中近景/中景/中远景/远景/大远景
    "camera_movement": str,              # 镜头运动: 静止/摇/俯仰/推拉/跟/升降/变焦/手持/弧线
    "movement_direction": str,           # 运动方向（如 "左→右"）
    "camera_angle": str,                 # 机位角度: 平视/俯拍/仰拍/鸟瞰/蚁视/荷兰角/主观视角/越肩
    "composition_notes": str,            # 构图说明
    
    # 画面内容
    "visual_description": str,           # 画面描述
    "characters_in_frame": List[str],    # 出镜角色
    "character_positions": Dict[str, str], # 角色位置
    "action_description": str,           # 动作描述
    "background_description": str,       # 背景描述
    "lighting": str,                     # 光影效果
    "mood": str,                         # 情绪氛围
    
    # 声音设计
    "dialogue": str,                     # 对白
    "dialogue_character": str,           # 说话角色
    "sound_effects": List[str],          # 音效
    "music_note": str,                   # 配乐提示
    
    # 时间控制
    "duration": float,                   # 时长(秒)
    "timing_note": str,                  # 节奏备注
    
    # 元数据
    "frame_type": str,                   # 帧类型: 建立镜头/对话/动作/反应/细节/过渡/情绪/高潮
    "source_action": str,                 # 来源动作
    "source_dialogue_id": str,            # 来源对白ID
    "notes": str                         # 导演备注
}
```

**SceneStoryboard**:
```python
{
    "scene_id": str,                     # 场景ID，如 "S01"
    "scene_number": int,                 # 场景编号
    "episode_number": int,               # 集数
    "scene_heading": str,                 # 场景标题，如 "INT. 咖啡馆 - 日"
    "scene_description": str,            # 场景描述
    "frames": List[StoryboardFrame],     # 分镜帧
    "total_frames": int,                 # 帧总数
    "total_duration": float,             # 总时长(秒)
    "characters": List[str],              # 出场角色
    "key_emotions": List[str],           # 关键情绪
    "transition_in": str,                # 入场转场
    "transition_out": str                # 出场转场
}
```

**EpisodeStoryboard**:
```python
{
    "episode_number": int,               # 集数
    "title": str,                        # 集标题
    "scenes": List[SceneStoryboard],     # 场景分镜列表
    "total_frames": int,                 # 帧总数
    "total_duration": float              # 总时长(秒)
}
```

**StoryboardState**:
```python
{
    "config": StoryboardConfig,
    "screenplay_path": str,
    "characters_path": str,
    "style_anchor_path": str,
    "screenplay_data": Dict,
    "characters_data": Dict,
    "style_anchor_data": Dict,
    "episodes_data": List[Dict],
    "episode_storyboards": List[EpisodeStoryboard],
    "total_episodes": int,
    "processed_episodes": int,
    "current_episode": int,
    "total_scenes": int,
    "processed_scenes": int,
    "total_frames": int,
    "output_files": List[str],
    "messages": List[str],
    "errors": List[str],
    "warnings": List[str]
}
```

---

## 8. Style Anchor Agent - 风格锚点提取

### 功能描述
从小说中提取风格锚点，用于后续视觉设计的风格一致性。

### 输入

#### 文件输入
- **章节目录**: `phase1_analysis/chapters/`

### 输出

#### 文件输出
- **风格锚点**: `phase3_visual/style_anchor.json`
- **风格文档**: `phase3_visual/style_anchor.md`

#### 数据模型

**StyleAnchor**:
```python
{
    "anchor_line": str,                  # 锚点文本
    "dimensions": Dict[str, str],         # 维度信息
    "confidence": float,                  # 置信度
    "source_scope": str,                  # 来源范围
    "violations": List[str],              # 违规项
    "fix_suggestions": List[str]          # 修复建议
}
```

**StyleAnchorState**:
```python
{
    "chapters_dir": str,
    "chapter_count": int,
    "processed_chapters": int,
    "samples": List[Dict],
    "style_anchor": StyleAnchor,
    "output_file": str,
    "output_md_file": str,
    "messages": List[str],
    "errors": List[str]
}
```

---

## 9. Voice Agent - 配音描述词生成

### 功能描述
生成配音描述词，包括角色声线档案和台词表演参数。

### 输入

#### 文件输入
- **剧本文件**: `phase2_screenplay/screenplay.json` 或 `phase2_screenplay/episodes/*.json`
- **角色信息**: `phase1_analysis/characters.json`
- **风格锚点**: `phase3_visual/style_anchor.json`（场景B需要）

#### 任务类型
- **场景A**: 生成配音角色（生成角色声线档案）
- **场景B**: 生成配音台词描述词（为每条台词生成完整描述词）

### 输出

#### 文件输出
- **配音角色**: `phase3_visual/voice/配音角色.md`（场景A）
- **配音台词描述词**: `phase3_visual/voice/配音角色台词描述词.md`（场景B）

#### 数据模型

**VoiceProfile** (角色声线档案):
```python
{
    "character_name": str,               # 角色名
    "gender": str,                       # 性别
    "age": str,                          # 年龄
    "pitch_range": str,                  # 音域: 高音区/中高音区/中音区/中低音区/低音区
    "resonance": str,                    # 共鸣位置: 头腔共鸣为主/口腔共鸣为主/胸腔共鸣为主等
    "timbre": str,                       # 音色质感
    "vocal_state": str,                  # 声带状态
    "breathiness": str,                  # 气声比例
    "articulation": str,                 # 咬字风格
    "character_aura": str,               # 角色气质
    "speech_style": str,                 # 口吻类型
    "forbidden": List[str]               # 禁忌项
}
```

**PerformanceParams** (表演参数):
```python
{
    "emotion": str,                      # 情绪
    "speed": str,                        # 语速
    "intonation": str,                   # 语调
    "breath": str,                      # 气息
    "volume": str,                      # 音量
    "emphasis": str                     # 重音
}
```

**DialogueClip** (台词片段):
```python
{
    "clip_index": int,                   # Clip序号
    "scene_desc": str,                   # 场景简述
    "character_name": str,                # 角色名
    "dialogue_text": str,                # 台词内容
    "dialogue_type": str,                # 台词类型: 对白/OS/VO/旁白
    "context": str,                      # 上下文
    "bracket_hint": str                  # 括号提示（情绪/动作）
}
```

**VoiceScript** (完整配音描述词):
```python
{
    "clip": DialogueClip,                # 台词片段
    "style": str,                        # 风格（从整体风格.md提取）
    "notice": str,                       # 注意事项
    "voice_profile_str": str,            # 角色声线（全量展开的字符串）
    "performance": PerformanceParams     # 表演参数
}
```

**VoiceState**:
```python
{
    "screenplay_path": str,
    "screenplay_content": str,
    "screenplay_json": Dict,
    "style_anchor": str,                 # 整体风格
    "voice_profiles": Dict[str, VoiceProfile],
    "dialogues": List[DialogueClip],
    "voice_scripts": List[VoiceScript],
    "processed_clips": int,
    "total_clips": int,
    "messages": List[str],
    "errors": List[str],
    "output_file": str
}
```

---

## Agent 执行流程

### Phase 1: 分析阶段
1. **Novel Agent** → 章节切割
2. **Character Agent** → 角色提取（可选）
3. **Narrative Agent** → 叙事结构分析（可选）
4. **Worldbuilding Agent** → 世界观构建（可选）
5. **Summary Agent** → 章节概要（可选）
6. **Style Anchor Agent** → 风格锚点提取（可选）

### Phase 2: 剧本阶段
7. **Screenplay Agent** → 剧本创作
   - 依赖: 章节、角色、叙事、世界观

### Phase 3: 视觉阶段
8. **Storyboard Agent** → 分镜设计
   - 依赖: 剧本、角色、风格锚点
9. **Voice Agent** → 配音描述词生成
   - 依赖: 剧本、角色、风格锚点

---

## 数据流向图

```
小说文本
    ↓
[Novel Agent] → 章节文件
    ↓
[Character Agent] → 角色数据
[Narrative Agent] → 叙事结构
[Worldbuilding Agent] → 世界观数据
[Summary Agent] → 概要数据
[Style Anchor Agent] → 风格锚点
    ↓
[Screenplay Agent] → 剧本文件
    ↓
[Storyboard Agent] → 分镜脚本
[Voice Agent] → 配音描述词
```

---

## 注意事项

1. **依赖关系**: 某些 Agent 依赖其他 Agent 的输出，请按顺序执行
2. **文件路径**: 所有文件路径相对于项目根目录
3. **数据格式**: 所有 JSON 文件使用 UTF-8 编码
4. **并发处理**: 部分 Agent 支持并发处理以提高效率
5. **错误处理**: 每个 Agent 都有错误日志，请检查 `errors` 字段

---

## 更新日志

- 2024-12-25: 初始版本，包含所有9个Agent的输入输出文档

