# CharacterAgent 流程图

## 整体架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        CharacterAgent                            │
│  (人物信息提取 DeepAgent)                                         │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ 包含
                              ▼
        ┌──────────────────────────────────────────┐
        │                                          │
        ▼                                          ▼
┌──────────────────┐                    ┌──────────────────┐
│ CharacterExtractor│                    │   DeepAgent      │
│   (提取器)        │                    │  (智能代理)      │
└──────────────────┘                    └──────────────────┘
        │                                          │
        │                                          │
        ▼                                          ▼
┌──────────────────┐                    ┌──────────────────┐
│ CharacterState   │                    │  Agent Tools     │
│   (状态管理)     │                    │  (工具集)        │
└──────────────────┘                    └──────────────────┘
        │
        │ 包含
        ▼
┌──────────────────────────────────┐
│  Character (角色模型)             │
│  Relationship (关系模型)          │
└──────────────────────────────────┘
```

## 初始化流程

```
开始
  │
  ▼
创建 CharacterAgent
  │
  ├─→ 初始化 OutputManager (管理输出目录)
  │
  ├─→ 创建 LLM (语言模型)
  │
  ├─→ 创建 CharacterExtractor (提取器)
  │     │
  │     └─→ 初始化 CharacterState (状态)
  │
  └─→ 创建 DeepAgent
        │
        ├─→ 配置 FilesystemBackend
        ├─→ 加载 Agent Tools
        └─→ 设置 System Prompt
```

## 主要处理流程

### 1. process_quick() - 快速处理模式

```
process_quick()
  │
  ├─→ 检查项目是否初始化
  │
  ├─→ 重置状态
  │
  ├─→ 构建任务提示词
  │     │
  │     └─→ "请从当前项目的章节中提取角色信息"
  │
  ├─→ 调用 DeepAgent.invoke()
  │     │
  │     └─→ Agent 自动执行以下步骤:
  │           1. load_chapters (加载章节)
  │           2. extract_all_characters (批量提取)
  │           3. list_characters (查看角色列表)
  │           4. analyze_character_appearance (分析主要角色)
  │           5. analyze_relationships (分析关系)
  │           6. save_results (保存结果)
  │
  └─→ 返回处理结果
```

### 2. stream_process() - 流式处理模式

```
stream_process()
  │
  ├─→ 检查项目是否初始化
  │
  ├─→ 重置状态
  │
  ├─→ 构建任务提示词
  │
  └─→ 调用 DeepAgent.stream()
        │
        └─→ 逐步 yield 处理更新
              (实时返回处理进度)
```

## CharacterExtractor 提取流程

### 章节加载

```
load_chapters_from_project()
  │
  ├─→ 获取章节目录路径
  │     (root_dir/phase1_analysis/chapters)
  │
  ├─→ 检查目录是否存在
  │
  └─→ load_chapters_dir()
        │
        ├─→ 查找所有 chapter_*.txt 文件
        ├─→ 加载 metadata.json (如果存在)
        └─→ 更新 state.chapters_dir 和 chapter_count
```

### 角色提取

```
extract_from_chapter(chapter_index, content)
  │
  ├─→ 1. 从场景"人物:"行提取
  │     extract_characters_from_scene_line()
  │     │
  │     └─→ 正则匹配: 人物:\s*(.+)
  │
  ├─→ 2. 从小说简介提取
  │     extract_characters_from_novel_intro()
  │     │
  │     └─→ 正则匹配: 【(.+?)】(.+)
  │
  ├─→ 3. 从对话提取说话者
  │     extract_dialogue_speakers()
  │     │
  │     └─→ 正则匹配: ^(.+?)[:：]
  │
  ├─→ 4. 从动作描述提取提及的角色
  │     extract_mentioned_names()
  │     │
  │     └─→ 正则匹配多种模式
  │
  ├─→ 5. 处理每个角色名
  │     process_character_name()
  │     │
  │     ├─→ 提取别名和种族
  │     ├─→ 生成角色ID
  │     └─→ 创建/更新 Character 对象
  │
  └─→ 6. 记录出场和对白
        │
        ├─→ add_appearance(chapter_index)
        └─→ add_dialogue(dialogue, chapter_index)
```

### 批量提取

```
extract_all()
  │
  ├─→ read_all_chapters()
  │     │
  │     └─→ 读取所有 chapter_*.txt 文件
  │
  ├─→ 遍历每个章节
  │     │
  │     └─→ extract_from_chapter()
  │
  ├─→ 分类角色
  │     _classify_characters()
  │     │
  │     └─→ 根据出场次数和对白数量分类:
  │           - 前2个 → PROTAGONIST (主角)
  │           - 3-5个 → SUPPORTING (配角)
  │           - 出场≥5次 → SUPPORTING
  │           - 有对白 → MINOR (次要角色)
  │           - 仅提及 → MENTIONED
  │
  └─→ 返回提取摘要
```

### 关系分析

```
analyze_relationships_from_content(content, chapter_index)
  │
  ├─→ 查找关系关键词模式
  │     (师父、徒弟、朋友、敌人等)
  │
  ├─→ 提取角色名对
  │
  ├─→ 确定关系类型
  │     │
  │     └─→ RelationType:
  │           - MASTER/DISCIPLE (师徒)
  │           - FRIEND (朋友)
  │           - ENEMY (仇敌)
  │           - FAMILY (家人)
  │           - LOVER (恋人)
  │           等...
  │
  └─→ 创建 Relationship 对象
```

### 外貌分析

```
analyze_character_appearance(character_name)
  │
  ├─→ collect_all_appearance_snippets()
  │     │
  │     ├─→ 遍历所有章节
  │     │
  │     └─→ extract_appearance_snippets()
  │           │
  │           ├─→ 查找包含角色名的行
  │           ├─→ 检查外貌关键词
  │           │     (身高、体型、头发、眼睛、
  │           │      穿着、毛色、耳朵等)
  │           └─→ 收集描述片段
  │
  └─→ 返回所有片段供 LLM 综合分析
```

## Agent Tools 工具集

```
┌─────────────────────────────────────────────────────────┐
│                    Agent Tools                          │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  章节管理:                                               │
│  ├─ load_chapters()          加载章节目录               │
│  └─ read_chapter_content()   读取章节内容               │
│                                                         │
│  角色提取:                                               │
│  ├─ extract_characters_from_chapter()  单章节提取       │
│  └─ extract_all_characters()           批量提取         │
│                                                         │
│  角色查询:                                               │
│  ├─ list_characters()        列出所有角色               │
│  ├─ get_character_detail()   获取角色详情               │
│  └─ get_context_for_analysis() 获取分析上下文           │
│                                                         │
│  角色管理:                                               │
│  ├─ update_character()       更新角色信息               │
│  ├─ merge_characters()       合并角色                   │
│  ├─ add_character_alias()    添加别名                   │
│  └─ set_character_type()     设置角色类型               │
│                                                         │
│  外貌分析:                                               │
│  ├─ collect_appearance_snippets()  收集外貌片段         │
│  └─ analyze_character_appearance() 深度分析外貌         │
│                                                         │
│  关系分析:                                               │
│  ├─ analyze_relationships()  分析角色关系               │
│  └─ add_relationship()       添加关系                   │
│                                                         │
│  结果管理:                                               │
│  ├─ get_extraction_summary() 获取摘要                   │
│  └─ save_results()           保存结果                   │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

## 数据模型

### Character (角色)

```
Character
├─ id: str                    角色ID
├─ name: str                  角色名
├─ aliases: List[str]         别名列表
├─ character_type: CharacterType  角色类型
│   ├─ PROTAGONIST            主角
│   ├─ DEUTERAGONIST          第二主角
│   ├─ ANTAGONIST             反派
│   ├─ SUPPORTING             配角
│   ├─ MINOR                  次要角色
│   └─ MENTIONED              仅被提及
│
├─ 基本属性:
│   ├─ gender: str            性别
│   ├─ species: str           种族
│   ├─ affiliation: str       所属势力
│   └─ title: str             称号/职位
│
├─ 描述信息:
│   ├─ appearance: str        外貌描述
│   ├─ personality: List[str] 性格特点
│   ├─ abilities: List[str]   能力/技能
│   └─ background: str        背景故事
│
├─ 出场信息:
│   ├─ first_appearance: int  首次出场章节
│   ├─ last_appearance: int   最后出场章节
│   ├─ appearance_count: int  出场次数
│   └─ appearance_chapters: List[int]  出场章节列表
│
├─ 对白信息:
│   ├─ dialogue_count: int    对白总数
│   └─ key_dialogues: List[Dict]  关键对白
│
└─ 发展信息:
    ├─ character_arc: str     角色弧光
    ├─ design_prompt: str     设计提示词
    └─ design_notes: str      设计备注
```

### Relationship (关系)

```
Relationship
├─ from_character: str        关系发起者ID
├─ to_character: str          关系对象ID
├─ relation_type: RelationType  关系类型
│   ├─ LOVER                  恋人
│   ├─ SPOUSE                 配偶
│   ├─ FAMILY                 家人
│   ├─ FRIEND                 朋友
│   ├─ ALLY                   盟友
│   ├─ MASTER                 师父
│   ├─ DISCIPLE               徒弟
│   ├─ ENEMY                  仇敌
│   └─ RIVAL                  对手
│
├─ description: str           关系描述
├─ is_mutual: bool            是否双向
├─ strength: int              关系强度 (1-5)
├─ start_chapter: int         关系开始章节
└─ change_events: List[Dict]  关系变化事件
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
├─ 统计信息:
│   ├─ total_dialogues: int   对白总数
│   └─ name_mentions: Dict    名字出现次数
│
└─ 处理日志:
    ├─ messages: List[str]    消息日志
    ├─ errors: List[str]      错误日志
    └─ output_file: str       输出文件路径
```

## 完整工作流程示例

```
用户调用 process_quick()
  │
  ▼
┌─────────────────────────────────────────────────────────┐
│ 1. 初始化检查                                            │
│    - 检查项目是否已初始化                                │
│    - 重置 CharacterState                                │
└─────────────────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────────────────┐
│ 2. DeepAgent 自动执行                                    │
│    ┌─────────────────────────────────────────────────┐  │
│    │ Tool: load_chapters()                          │  │
│    │ → 加载章节目录                                  │  │
│    │ → 发现 N 个章节文件                            │  │
│    └─────────────────────────────────────────────────┘  │
│    ┌─────────────────────────────────────────────────┐  │
│    │ Tool: extract_all_characters()                 │  │
│    │ → 遍历所有章节                                  │  │
│    │ → 提取角色名、对白、出场信息                    │  │
│    │ → 自动分类角色类型                              │  │
│    └─────────────────────────────────────────────────┘  │
│    ┌─────────────────────────────────────────────────┐  │
│    │ Tool: list_characters()                        │  │
│    │ → 查看识别出的所有角色                          │  │
│    └─────────────────────────────────────────────────┘  │
│    ┌─────────────────────────────────────────────────┐  │
│    │ Tool: analyze_character_appearance()           │  │
│    │ → 对主要角色进行外貌分析                        │  │
│    │ → 收集外貌描述片段                              │  │
│    │ → LLM 综合生成完整描述                         │  │
│    └─────────────────────────────────────────────────┘  │
│    ┌─────────────────────────────────────────────────┐  │
│    │ Tool: analyze_relationships()                  │  │
│    │ → 分析角色之间的关系                            │  │
│    │ → 识别师徒、朋友、敌对等关系                    │  │
│    └─────────────────────────────────────────────────┘  │
│    ┌─────────────────────────────────────────────────┐  │
│    │ Tool: save_results()                           │  │
│    │ → 保存到 phase2_characters/characters.json    │  │
│    └─────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
  │
  ▼
┌─────────────────────────────────────────────────────────┐
│ 3. 返回结果                                              │
│    - 角色列表                                            │
│    - 关系图谱                                            │
│    - 统计信息                                            │
└─────────────────────────────────────────────────────────┘
```

## 输出结构

```
project_root/
└─ phase2_characters/
   ├─ characters.json        # 完整角色数据
   │   ├─ characters: {}     # 角色字典
   │   ├─ relationships: []  # 关系列表
   │   └─ summary: {}        # 摘要信息
   │
   └─ metadata.json          # 元数据
       ├─ total_characters
       ├─ processed_chapters
       └─ timestamp
```

## 关键特性

1. **智能提取**: 多种模式识别角色（场景标记、对话、动作描述）
2. **自动分类**: 根据出场次数和对白数量自动分类角色重要性
3. **别名处理**: 支持角色别名和名称合并
4. **关系分析**: 自动识别角色之间的关系
5. **外貌分析**: 从多个章节收集并综合外貌描述
6. **DeepAgent**: 使用智能代理自动编排处理流程
7. **流式处理**: 支持实时返回处理进度
8. **状态管理**: 完整的状态跟踪和错误处理
