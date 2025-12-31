# 小说分析结果 SQLite 存储方案设计

## 1. 设计目标

- **持久化存储**：将小说推理分析结果完整保存到 SQLite 数据库
- **防重复导入**：一个推理任务只能导入一次，防止数据重复
- **支持绘画流程**：角色和场景需要支持后续绘画任务管理
- **分镜追踪**：分镜头数据需要支持逐帧作画进度追踪
- **灵活查询**：支持后续的增删改查操作

---

## 2. 数据库架构图

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              Novel Analysis SQLite Database                               │
└─────────────────────────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────────────────────────┐
│                                    核心主表层                                              │
├──────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│  ┌─────────────────────────────────────────────────────────────────┐                     │
│  │                       novel_analyses (主表)                       │                     │
│  │  ─────────────────────────────────────────────────────────────  │                     │
│  │  id (PK)           │ 自增主键                                    │                     │
│  │  analysis_id       │ 唯一标识符 (UUID) ← 防止重复导入             │                     │
│  │  content_hash      │ 小说内容哈希值 ← 防止同一内容重复分析          │                     │
│  │  source_file       │ 源文件路径                                  │                     │
│  │  novel_content     │ 小说原文内容 (TEXT)                          │                     │
│  │  content_length    │ 内容长度                                    │                     │
│  │  import_status     │ 导入状态 (imported/failed)                   │                     │
│  │  created_at        │ 创建时间                                    │                     │
│  │  updated_at        │ 更新时间                                    │                     │
│  └─────────────────────────────────────────────────────────────────┘                     │
│                                         │                                                 │
│                                         │ 1                                               │
│                                         ▼                                                 │
└──────────────────────────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────────────────────────┐
│                                   Phase 1 分析结果层                                       │
├──────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│  ┌──────────────────────────────────┐     ┌──────────────────────────────────┐          │
│  │         synopses (概要)           │     │        art_styles (美术风格)       │          │
│  │  ────────────────────────────── │     │  ────────────────────────────── │          │
│  │  id (PK)                         │     │  id (PK)                         │          │
│  │  analysis_id (FK, UNIQUE)        │     │  analysis_id (FK, UNIQUE)        │          │
│  │  title            (标题)          │     │  matched_style_id   (风格ID)     │          │
│  │  genre            (题材)          │     │  matched_style_name (风格名)     │          │
│  │  summary          (摘要)          │     │  matched_style_desc (风格描述)   │          │
│  │  core_conflict    (核心冲突)      │     │  matched_style_image(风格图片)   │          │
│  │  setting          (背景设定)      │     │  match_reason       (匹配原因)   │          │
│  │  tone             (基调)          │     │  match_confidence   (置信度)     │          │
│  │  target_audience  (目标受众)      │     │  base_style         (基础画风)   │          │
│  │  created_at                       │     │  genre              (题材)       │          │
│  └──────────────────────────────────┘     │  mood               (情绪)       │          │
│            │                               │  era                (时代)       │          │
│            │ 1:N                           │  visual_direction   (视觉方向)   │          │
│            ▼                               │  created_at                       │          │
│  ┌──────────────────────────────────┐     └──────────────────────────────────┘          │
│  │    synopsis_main_characters      │                 │                                  │
│  │  ────────────────────────────── │                 │ 1:N                              │
│  │  id (PK)                         │                 ▼                                  │
│  │  synopsis_id (FK)                │     ┌──────────────────────────────────┐          │
│  │  character_name                  │     │       style_keywords (风格关键词)   │          │
│  └──────────────────────────────────┘     │  ────────────────────────────── │          │
│                                            │  id (PK)                         │          │
│  ┌──────────────────────────────────┐     │  art_style_id (FK)               │          │
│  │        highlights (亮点)          │     │  keyword                         │          │
│  │  ────────────────────────────── │     └──────────────────────────────────┘          │
│  │  id (PK)                         │                                                    │
│  │  analysis_id (FK)                │                                                    │
│  │  index            (序号)          │                                                    │
│  │  title            (标题)          │                                                    │
│  │  description      (描述)          │                                                    │
│  │  highlight_type   (类型)          │                                                    │
│  │  scene_description(场景描述)      │                                                    │
│  │  emotional_impact (情感影响)      │                                                    │
│  │  created_at                       │                                                    │
│  └──────────────────────────────────┘                                                    │
│            │                                                                              │
│            │ 1:N                                                                          │
│            ▼                                                                              │
│  ┌──────────────────────────────────┐                                                    │
│  │   highlight_key_elements (元素)   │                                                    │
│  │  ────────────────────────────── │                                                    │
│  │  id (PK)                         │                                                    │
│  │  highlight_id (FK)               │                                                    │
│  │  element                         │                                                    │
│  └──────────────────────────────────┘                                                    │
│                                                                                          │
└──────────────────────────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────────────────────────┐
│                              Phase 2 实体提取层 (绘画核心)                                  │
├──────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│  ┌────────────────────────────────────────┐   ┌────────────────────────────────────────┐│
│  │           characters (角色)              │   │             scenes (场景)               ││
│  │  ────────────────────────────────────  │   │  ────────────────────────────────────  ││
│  │  id (PK)                                │   │  id (PK)                                ││
│  │  analysis_id (FK)                       │   │  analysis_id (FK)                       ││
│  │  element_id          (元素唯一ID)        │   │  element_id          (元素唯一ID)        ││
│  │  trans_id            (传输ID)           │   │  trans_id            (传输ID)           ││
│  │  name                (角色名)            │   │  name                (场景名)            ││
│  │  tone                (语调/性格)         │   │  style               (风格)              ││
│  │  style               (绘画风格)          │   │  prompt              (绘画提示词)        ││
│  │  gender              (性别)              │   │                                         ││
│  │  age_group           (年龄段)            │   │  ┌─── 绘画状态追踪 ───┐                  ││
│  │  character_type      (类型)              │   │  │ image_status       │ pending/        ││
│  │  prompt              (绘画提示词) ★       │   │  │                    │ generating/     ││
│  │                                         │   │  │                    │ completed/      ││
│  │  ┌─── 绘画状态追踪 ───┐                  │   │  │                    │ failed          ││
│  │  │ image_status       │ pending/        │   │  │ image_url          │ 生成图片URL     ││
│  │  │                    │ generating/     │   │  │ image_path         │ 本地图片路径    ││
│  │  │                    │ completed/      │   │  │ generation_params  │ 生成参数(JSON) ││
│  │  │                    │ failed          │   │  │ generated_at       │ 生成时间        ││
│  │  │ front_image_url    │ 正面图片URL     │   │  └────────────────────┘                  ││
│  │  │ front_image_path   │ 本地图片路径    │   │                                         ││
│  │  │ generation_params  │ 生成参数(JSON) │   │  created_at                              ││
│  │  │ generated_at       │ 生成时间        │   │  updated_at                              ││
│  │  └────────────────────┘                  │   └────────────────────────────────────────┘│
│  │                                         │                                             │
│  │  created_at                              │                                             │
│  │  updated_at                              │                                             │
│  └────────────────────────────────────────┘                                             │
│                                                                                          │
│  ★ prompt 字段是后续角色一致性绘画的关键                                                    │
│                                                                                          │
└──────────────────────────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────────────────────────┐
│                              Phase 4 分镜层 (视频绘画核心)                                  │
├──────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│  ┌────────────────────────────────────────────────────────────────────────────────────┐ │
│  │                        storyboard_scenes (分镜场景)                                  │ │
│  │  ──────────────────────────────────────────────────────────────────────────────── │ │
│  │  id (PK)                                                                            │ │
│  │  analysis_id (FK)                                                                   │ │
│  │  scene_id                (场景序号)                                                  │ │
│  │  scene_name              (场景名称)                                                  │ │
│  │  location                (地点描述)                                                  │ │
│  │  time_of_day             (时间)                                                      │ │
│  │  description             (场景描述)                                                  │ │
│  │  atmosphere              (氛围)                                                      │ │
│  │  created_at                                                                          │ │
│  └────────────────────────────────────────────────────────────────────────────────────┘ │
│                    │                                                                      │
│                    │ 1:N                                                                  │
│                    ▼                                                                      │
│  ┌────────────────────────────────────────────────────────────────────────────────────┐ │
│  │                         storyboard_shots (分镜镜头)                                   │ │
│  │  ──────────────────────────────────────────────────────────────────────────────── │ │
│  │  id (PK)                                                                            │ │
│  │  storyboard_scene_id (FK)                                                           │ │
│  │  shot_number             (镜头序号)                                                  │ │
│  │  shot_type               (镜头类型: 大远景/中景/近景...)                              │ │
│  │  camera_angle            (相机角度: 平视/俯拍/仰拍...)                                │ │
│  │  camera_movement         (相机运动: 静止/推镜/拉镜/跟拍...)                           │ │
│  │  composition             (构图描述)                                                  │ │
│  │  image_prompt            (图片绘制提示词) ★                                           │ │
│  │  video_prompt            (视频生成提示词)                                             │ │
│  │                                                                                      │ │
│  │  ┌─── 绘画状态追踪 ───┐                                                              │ │
│  │  │ image_status       │ pending / generating / completed / failed                   │ │
│  │  │ image_url          │ 生成的图片URL                                               │ │
│  │  │ image_path         │ 本地图片路径                                                │ │
│  │  │ video_status       │ pending / generating / completed / failed                   │ │
│  │  │ video_url          │ 生成的视频URL                                               │ │
│  │  │ video_path         │ 本地视频路径                                                │ │
│  │  │ generation_params  │ 生成参数 (JSON)                                              │ │
│  │  │ generated_at       │ 生成完成时间                                                │ │
│  │  └────────────────────┘                                                              │ │
│  │                                                                                      │ │
│  │  created_at                                                                          │ │
│  │  updated_at                                                                          │ │
│  └────────────────────────────────────────────────────────────────────────────────────┘ │
│                    │                                                                      │
│       ┌────────────┴────────────┐                                                        │
│       │ 1:N                1:N  │                                                        │
│       ▼                         ▼                                                        │
│  ┌─────────────────────┐   ┌─────────────────────┐                                      │
│  │  shot_characters    │   │   shot_dialogues    │                                      │
│  │ ─────────────────── │   │ ─────────────────── │                                      │
│  │  id (PK)            │   │  id (PK)            │                                      │
│  │  shot_id (FK)       │   │  shot_id (FK)       │                                      │
│  │  character_name     │   │  dialogue_type      │  (narration/inner/dialogue)         │
│  │  character_id (FK?) │   │  speaker            │                                      │
│  │                      │   │  text               │                                      │
│  └─────────────────────┘   └─────────────────────┘                                      │
│                                                                                          │
└──────────────────────────────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────────────────────────────┐
│                                   辅助追踪表                                               │
├──────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                          │
│  ┌──────────────────────────────────────┐   ┌──────────────────────────────────────┐   │
│  │      import_logs (导入日志)           │   │     generation_tasks (生成任务)       │   │
│  │  ──────────────────────────────────  │   │  ──────────────────────────────────  │   │
│  │  id (PK)                              │   │  id (PK)                              │   │
│  │  analysis_id (FK)                     │   │  analysis_id (FK)                     │   │
│  │  import_time       (导入时间)          │   │  task_type     (character/scene/shot) │   │
│  │  source_json_path  (源JSON路径)        │   │  target_id     (目标记录ID)           │   │
│  │  import_result     (success/failed)   │   │  status        (pending/running/...)  │   │
│  │  error_message     (错误信息)          │   │  started_at                           │   │
│  │  phase_data        (各阶段原始JSON)    │   │  completed_at                         │   │
│  └──────────────────────────────────────┘   │  error_message                         │   │
│                                              └──────────────────────────────────────┘   │
│                                                                                          │
└──────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. ER 关系图 (Mermaid)

```mermaid
erDiagram
    novel_analyses ||--o| synopses : has
    novel_analyses ||--o| art_styles : has
    novel_analyses ||--o{ highlights : contains
    novel_analyses ||--o{ characters : contains
    novel_analyses ||--o{ scenes : contains
    novel_analyses ||--o{ storyboard_scenes : contains
    novel_analyses ||--o{ import_logs : has
    
    synopses ||--o{ synopsis_main_characters : lists
    art_styles ||--o{ style_keywords : has
    highlights ||--o{ highlight_key_elements : has
    
    storyboard_scenes ||--o{ storyboard_shots : contains
    storyboard_shots ||--o{ shot_characters : references
    storyboard_shots ||--o{ shot_dialogues : contains
    
    novel_analyses {
        int id PK
        string analysis_id UK "唯一标识-防重复导入"
        string content_hash UK "内容哈希-防重复分析"
        string source_file
        text novel_content
        int content_length
        string import_status
        datetime created_at
        datetime updated_at
    }
    
    synopses {
        int id PK
        int analysis_id FK
        string title
        string genre
        text summary
        text core_conflict
        string setting
        string tone
        string target_audience
    }
    
    art_styles {
        int id PK
        int analysis_id FK
        int matched_style_id
        string matched_style_name
        text matched_style_desc
        string matched_style_image
        text match_reason
        float match_confidence
        string base_style
        string genre
        string mood
        string era
        string visual_direction
    }
    
    highlights {
        int id PK
        int analysis_id FK
        int index
        string title
        text description
        string highlight_type
        text scene_description
        text emotional_impact
    }
    
    characters {
        int id PK
        int analysis_id FK
        string element_id
        string trans_id
        string name
        string tone
        string style
        string gender
        string age_group
        string character_type
        text prompt
        string image_status
        string front_image_url
        string front_image_path
        json generation_params
        datetime generated_at
    }
    
    scenes {
        int id PK
        int analysis_id FK
        string element_id
        string trans_id
        string name
        string style
        text prompt
        string image_status
        string image_url
        string image_path
        json generation_params
        datetime generated_at
    }
    
    storyboard_scenes {
        int id PK
        int analysis_id FK
        int scene_id
        string scene_name
        text location
        string time_of_day
        text description
        string atmosphere
    }
    
    storyboard_shots {
        int id PK
        int storyboard_scene_id FK
        int shot_number
        string shot_type
        string camera_angle
        string camera_movement
        text composition
        text image_prompt
        text video_prompt
        string image_status
        string image_url
        string image_path
        string video_status
        string video_url
        string video_path
        json generation_params
        datetime generated_at
    }
    
    shot_characters {
        int id PK
        int shot_id FK
        string character_name
        int character_id FK
    }
    
    shot_dialogues {
        int id PK
        int shot_id FK
        string dialogue_type
        string speaker
        text text
    }
```

---

## 4. 防重复导入机制

### 4.1 唯一性约束

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           防重复导入三重保障                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ 1. analysis_id (UNIQUE)                                              │   │
│  │    ─────────────────────────────────────────────────────────────── │   │
│  │    来源: 推理过程中生成的执行ID (UUID)                                │   │
│  │    作用: 确保同一次推理只能导入一次                                    │   │
│  │    示例: "45b10c50-ef7f-4316-94d0-e1b8b9e8d9ec"                      │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                      │                                       │
│                                      ▼                                       │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ 2. content_hash (UNIQUE)                                             │   │
│  │    ─────────────────────────────────────────────────────────────── │   │
│  │    来源: 小说内容的 SHA256 哈希值                                     │   │
│  │    作用: 防止完全相同的小说内容多次分析后重复导入                       │   │
│  │    示例: "a7f3b2c1d4e5f6..."                                         │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                      │                                       │
│                                      ▼                                       │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ 3. import_status 状态检查                                            │   │
│  │    ─────────────────────────────────────────────────────────────── │   │
│  │    导入前检查: SELECT * WHERE analysis_id = ? AND import_status = ?  │   │
│  │    状态流转:                                                          │   │
│  │      pending → importing → imported (成功) / failed (失败)           │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 4.2 导入流程

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           API 导入流程                                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   ┌─────────────┐                                                            │
│   │ API Request │                                                            │
│   │ POST /import│                                                            │
│   └──────┬──────┘                                                            │
│          │                                                                   │
│          ▼                                                                   │
│   ┌─────────────────────────────────────────────────────────────────┐       │
│   │  1. 解析请求参数                                                  │       │
│   │     - analysis_id (必填，从推理结果中获取)                         │       │
│   │     - result_json (full_result.json 内容)                         │       │
│   │     - novel_content (可选，小说原文)                               │       │
│   └─────────────────────────────┬───────────────────────────────────┘       │
│                                  │                                           │
│                                  ▼                                           │
│   ┌─────────────────────────────────────────────────────────────────┐       │
│   │  2. 检查重复                                                      │       │
│   │     SELECT * FROM novel_analyses WHERE analysis_id = ?           │       │
│   │                                                                   │       │
│   │     ┌──────────┐     ┌──────────────────────────────────────┐   │       │
│   │     │ 存在记录 │ ──▶ │ 返回错误: "该推理已导入，禁止重复导入" │   │       │
│   │     └──────────┘     └──────────────────────────────────────┘   │       │
│   │     ┌──────────┐                                                 │       │
│   │     │ 不存在   │ ──▶ 继续下一步                                  │       │
│   │     └──────────┘                                                 │       │
│   └─────────────────────────────┬───────────────────────────────────┘       │
│                                  │                                           │
│                                  ▼                                           │
│   ┌─────────────────────────────────────────────────────────────────┐       │
│   │  3. 开启事务 (BEGIN TRANSACTION)                                  │       │
│   └─────────────────────────────┬───────────────────────────────────┘       │
│                                  │                                           │
│          ┌───────────────────────┼───────────────────────┐                  │
│          ▼                       ▼                       ▼                  │
│   ┌──────────────┐       ┌──────────────┐       ┌──────────────┐            │
│   │ 插入主表      │       │ 插入概要     │       │ 插入风格     │            │
│   │novel_analyses│       │  synopses    │       │  art_styles  │            │
│   └──────────────┘       └──────────────┘       └──────────────┘            │
│          │                       │                       │                  │
│          ▼                       ▼                       ▼                  │
│   ┌──────────────┐       ┌──────────────┐       ┌──────────────┐            │
│   │ 插入亮点     │       │ 插入角色     │       │ 插入场景     │            │
│   │  highlights  │       │  characters  │       │   scenes     │            │
│   └──────────────┘       └──────────────┘       └──────────────┘            │
│          │                       │                       │                  │
│          └───────────────────────┼───────────────────────┘                  │
│                                  ▼                                           │
│   ┌─────────────────────────────────────────────────────────────────┐       │
│   │ 插入分镜数据                                                      │       │
│   │  storyboard_scenes → storyboard_shots → shot_characters/dialogues│       │
│   └─────────────────────────────┬───────────────────────────────────┘       │
│                                  │                                           │
│                                  ▼                                           │
│   ┌─────────────────────────────────────────────────────────────────┐       │
│   │  4. 记录导入日志 (import_logs)                                    │       │
│   └─────────────────────────────┬───────────────────────────────────┘       │
│                                  │                                           │
│                                  ▼                                           │
│   ┌─────────────────────────────────────────────────────────────────┐       │
│   │  5. 提交事务 (COMMIT)                                             │       │
│   │     或 回滚 (ROLLBACK) 如果任何步骤失败                           │       │
│   └─────────────────────────────┬───────────────────────────────────┘       │
│                                  │                                           │
│                                  ▼                                           │
│   ┌─────────────────────────────────────────────────────────────────┐       │
│   │  6. 返回结果                                                      │       │
│   │     {                                                             │       │
│   │       "code": 200,                                                │       │
│   │       "msg": "导入成功",                                          │       │
│   │       "data": {                                                   │       │
│   │         "analysis_db_id": 1,                                      │       │
│   │         "character_count": 3,                                     │       │
│   │         "scene_count": 2,                                         │       │
│   │         "shot_count": 15                                          │       │
│   │       }                                                           │       │
│   │     }                                                             │       │
│   └─────────────────────────────────────────────────────────────────┘       │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 5. 绘画任务管理流程

### 5.1 角色绘画

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          角色绘画任务流程                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   characters 表                                                              │
│   ┌────────────────────────────────────────────────────────────────────┐   │
│   │  image_status 状态流转:                                             │   │
│   │                                                                     │   │
│   │   pending ──▶ generating ──▶ completed                             │   │
│   │      │              │              │                                │   │
│   │      │              ▼              ▼                                │   │
│   │      │          failed ◀───── retry                                │   │
│   │      │              │                                               │   │
│   │      ▼              ▼                                               │   │
│   │   [等待绘画]   [生成中/失败]                                         │   │
│   └────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│   查询待绘画角色:                                                            │
│   SELECT * FROM characters                                                   │
│   WHERE analysis_id = ? AND image_status = 'pending'                        │
│                                                                              │
│   绘画完成后更新:                                                            │
│   UPDATE characters SET                                                      │
│     image_status = 'completed',                                             │
│     front_image_url = '...',                                                │
│     front_image_path = '...',                                               │
│     generation_params = '{...}',                                            │
│     generated_at = NOW()                                                    │
│   WHERE id = ?                                                              │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 5.2 分镜绘画

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          分镜绘画任务流程                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│   storyboard_shots 表                                                        │
│   ┌────────────────────────────────────────────────────────────────────┐   │
│   │                                                                     │   │
│   │   image_status: pending → generating → completed/failed            │   │
│   │   video_status: pending → generating → completed/failed            │   │
│   │                                                                     │   │
│   │   流程:                                                             │   │
│   │   1. 先绘制静态图片 (image_prompt → image_url)                      │   │
│   │   2. 基于图片生成视频 (video_prompt → video_url)                    │   │
│   │                                                                     │   │
│   └────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│   批量查询待绘画镜头:                                                        │
│   SELECT shots.*, scenes.scene_name                                          │
│   FROM storyboard_shots shots                                                │
│   JOIN storyboard_scenes scenes ON shots.storyboard_scene_id = scenes.id    │
│   WHERE scenes.analysis_id = ?                                               │
│   AND shots.image_status = 'pending'                                        │
│   ORDER BY scenes.scene_id, shots.shot_number                               │
│                                                                              │
│   关联角色一致性:                                                            │
│   SELECT c.* FROM characters c                                               │
│   JOIN shot_characters sc ON c.name = sc.character_name                     │
│   WHERE sc.shot_id = ?                                                      │
│   -- 获取镜头中出现的角色形象，用于保持一致性                                    │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 6. API 接口设计

| 接口路径 | 方法 | 描述 |
|---------|------|------|
| `/api/analysis/import` | POST | 导入推理结果到数据库 |
| `/api/analysis/list` | GET | 获取所有分析记录列表 |
| `/api/analysis/{id}` | GET | 获取单个分析详情 |
| `/api/analysis/{id}` | DELETE | 删除分析记录 |
| `/api/analysis/{id}/characters` | GET | 获取分析的所有角色 |
| `/api/analysis/{id}/scenes` | GET | 获取分析的所有场景 |
| `/api/analysis/{id}/storyboard` | GET | 获取分析的分镜数据 |
| `/api/analysis/{id}/characters/{char_id}/image` | PUT | 更新角色图片 |
| `/api/analysis/{id}/shots/{shot_id}/image` | PUT | 更新镜头图片 |
| `/api/analysis/{id}/export` | GET | 导出完整分析数据 |

---

## 7. 数据库文件结构

```
novel_split/
├── data/
│   └── novel_analysis.db          # SQLite 数据库文件
├── backend/
│   ├── models/
│   │   └── analysis_db.py         # SQLAlchemy ORM 模型定义
│   ├── services/
│   │   └── analysis_import.py     # 导入服务逻辑
│   └── api/
│       └── analysis_import.py     # 导入 API 路由
```

---

## 8. 核心表 SQL 定义（参考）

```sql
-- 主表
CREATE TABLE novel_analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id TEXT UNIQUE NOT NULL,        -- UUID，防重复导入
    content_hash TEXT UNIQUE,                -- 内容哈希
    source_file TEXT,
    novel_content TEXT,                      -- 小说原文
    content_length INTEGER DEFAULT 0,
    import_status TEXT DEFAULT 'imported',   -- pending/importing/imported/failed
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 角色表（支持绘画）
CREATE TABLE characters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id INTEGER NOT NULL,
    element_id TEXT,
    trans_id TEXT,
    name TEXT NOT NULL,
    tone TEXT,
    style TEXT,
    gender TEXT,
    age_group TEXT,
    character_type TEXT,
    prompt TEXT,                             -- 绘画提示词 ★
    image_status TEXT DEFAULT 'pending',     -- pending/generating/completed/failed
    front_image_url TEXT,
    front_image_path TEXT,
    generation_params TEXT,                  -- JSON
    generated_at DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (analysis_id) REFERENCES novel_analyses(id) ON DELETE CASCADE
);

-- 分镜镜头表（支持绘画）
CREATE TABLE storyboard_shots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    storyboard_scene_id INTEGER NOT NULL,
    shot_number INTEGER,
    shot_type TEXT,
    camera_angle TEXT,
    camera_movement TEXT,
    composition TEXT,
    image_prompt TEXT,                       -- 图片提示词 ★
    video_prompt TEXT,                       -- 视频提示词
    image_status TEXT DEFAULT 'pending',
    image_url TEXT,
    image_path TEXT,
    video_status TEXT DEFAULT 'pending',
    video_url TEXT,
    video_path TEXT,
    generation_params TEXT,
    generated_at DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (storyboard_scene_id) REFERENCES storyboard_scenes(id) ON DELETE CASCADE
);

-- 创建索引
CREATE INDEX idx_characters_analysis ON characters(analysis_id);
CREATE INDEX idx_characters_status ON characters(image_status);
CREATE INDEX idx_shots_status ON storyboard_shots(image_status);
```

---

## 9. 设计要点总结

| 要点 | 说明 |
|------|------|
| **唯一性保障** | `analysis_id` + `content_hash` 双重唯一约束防止重复导入 |
| **事务保护** | 所有导入操作在单个事务中完成，失败自动回滚 |
| **绘画追踪** | `image_status` 字段追踪每个角色/场景/镜头的绘画进度 |
| **灵活查询** | 合理的外键关系和索引支持高效的增删改查 |
| **扩展性** | `generation_params` (JSON) 存储任意绘画参数 |
| **完整性** | 保存原始小说内容和所有推理阶段结果 |
| **级联删除** | 删除主记录时自动清理所有关联数据 |

---

## 10. 下一步工作

1. ✅ 完成数据库设计
2. ✅ 实现 SQLAlchemy ORM 模型 (`backend/models/analysis_db.py`)
3. ✅ 实现导入 API 接口 (`backend/services/analysis_import.py`)
4. ✅ 实现查询 API 接口 (`backend/api/analysis_storage.py`)
5. ✅ 实现绘画任务管理接口 (包含在 analysis_storage.py 中)
6. ⬜ 前端对接导入功能

