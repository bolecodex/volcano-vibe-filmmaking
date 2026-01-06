# 📋 数据库重构方案 v2.0

> 日期: 2026-01-05
> 状态: 待评审

---

## 一、设计目标

建立以 **项目 (Project)** 为核心的清晰层级结构，配合统一素材库管理所有生成资源。

### 1.1 核心架构

```
项目 (Project) ← 顶层
 ├── 角色 (Characters)     1:N
 ├── 道具 (Props)          1:N
 ├── 场景 (Scenes)         1:N
 │    └── 分镜头 (Shots)   1:N
 ├── 项目元数据 (Meta)     1:1
 └── 风格锚点 (Style)      1:1

统一素材库 (Assets) ← 独立管理
 └── 通过 owner_type + owner_id 关联到各实体
```

---

## 二、架构设计图

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              数据库架构 v2.0                                      │
└─────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────┐
│                                 项目层 (顶层)                                     │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   ┌───────────────────────────────────────────────────────────────────────────┐ │
│   │                           projects (项目主表)                               │ │
│   │ ─────────────────────────────────────────────────────────────────────────  │ │
│   │ id (PK)              │ 主键                                                │ │
│   │ project_id (UUID)    │ 唯一项目标识                                        │ │
│   │ name                 │ 项目名称                                            │ │
│   │ description          │ 项目描述/概要                                       │ │
│   │ cover_image          │ 项目封面图                                          │ │
│   │ source_type          │ 来源类型: novel/original/import                     │ │
│   │ source_file          │ 源文件路径                                          │ │
│   │ status               │ 项目状态: draft/active/completed/archived          │ │
│   │ created_at/updated_at│                                                     │ │
│   └───────────────────────────────────────────────────────────────────────────┘ │
│                                        │                                         │
│         ┌──────────────────────────────┼──────────────────────────────┐         │
│         ▼                              ▼                              ▼         │
│   ┌─   ┌─────────────┐                                  │
│   │ project_meta│              │style_anchors│                                  │
│   │  (元数据)    │              │ (风格锚点)   │                                  │
│   └─────────────┘              └────────────────────┐           ─────┘                                  │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────┐
│                            公共资产库 (全局共享，跨项目复用)                          │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   ┌───────────────────────────────────────────────────────────────────────────┐ │
│   │                       style_templates (风格模版库)                          │ │
│   │ ─────────────────────────────────────────────────────────────────────────  │ │
│   │ name, category, style_prompt, negative_prompt, reference_images...        │ │
│   └───────────────────────────────────────────────────────────────────────────┘ │
│                                                                                  │
│   ┌───────────────────────────────────────────────────────────────────────────┐ │
│   │                       public_characters (公共角色库)                        │ │
│   │ ─────────────────────────────────────────────────────────────────────────  │ │
│   │ name, gender, appearance, prompt...                                        │ │
│   │ source_project_id, source_character_id   ← 来源追溯                        │ │
│   │ images_json                              ← 角色图片列表                     │ │
│   └───────────────────────────────────────────────────────────────────────────┘ │
│                                                                                  │
│   ┌───────────────────────────────────────────────────────────────────────────┐ │
│   │                       public_props (公共道具库)                             │ │
│   │ ─────────────────────────────────────────────────────────────────────────  │ │
│   │ name, category, description, prompt...                                     │ │
│   │ source_project_id, source_prop_id        ← 来源追溯                        │ │
│   │ images_json                              ← 道具图片列表                     │ │
│   └───────────────────────────────────────────────────────────────────────────┘ │
│                                                                                  │
│   ┌───────────────────────────────────────────────────────────────────────────┐ │
│   │                       public_scenes (公共场景库)                            │ │
│   │ ─────────────────────────────────────────────────────────────────────────  │ │
│   │ name, location, description, prompt...                                     │ │
│   │ source_project_id, source_scene_id       ← 来源追溯                        │ │
│   │ images_json                              ← 场景图片列表                     │ │
│   └───────────────────────────────────────────────────────────────────────────┘ │
│                                                                                  │
│   双向复制流程:                                                                   │
│   项目角色/道具/场景 ──[发布]──→ 公共库 ──[导入]──→ 其他项目                        │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────┐
│                                实体层 (项目内容)                                   │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   ┌────────────────────────────┐  ┌────────────────────────────┐                │
│   │   characters (角色表)       │  │     props (道具表)          │                │
│   │ ──────────────────────────│  │ ──────────────────────────│                │
│   │ id, project_id (FK)        │  │ id, project_id (FK)        │                │
│   │ name, gender, age          │  │ name, category             │                │
│   │ role_type, personality     │  │ description, significance  │                │
│   │ appearance, background     │  │ owner_character_id         │                │
│   │ prompt (绘画提示词)         │  │ prompt (绘画提示词)         │                │
│   └────────────────────────────┘  └────────────────────────────┘                │
│                                                                                  │
│   ┌─────────────────────────────────────────────────────────────────────────┐   │
│   │                          scenes (场景表)                                  │   │
│   │ ───────────────────────────────────────────────────────────────────────  │   │
│   │ id, project_id (FK), scene_number, name, location                         │   │
│   │ time_of_day, weather, atmosphere, description, prompt                     │   │
│   └─────────────────────────────────────────────────────────────────────────┘   │
│                                        │                                         │
│                                        │ 1:N                                     │
│                                        ▼                                         │
│   ┌─────────────────────────────────────────────────────────────────────────┐   │
│   │                          shots (分镜头表)                                  │   │
│   │ ───────────────────────────────────────────────────────────────────────  │   │
│   │ id, scene_id (FK), shot_number, duration_seconds                          │   │
│   │ shot_type, camera_angle, camera_movement, composition                     │   │
│   │ action_description, dialogue, dialogue_speaker                            │   │
│   │ image_prompt, video_prompt                                                │   │
│   └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────┐
│                              关联层 (多对多关系)                                   │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   ┌───────────────────────┐   ┌───────────────────────┐   ┌───────────────────┐ │
│   │  shot_characters      │   │    shot_props         │   │scene_characters   │ │
│   │  (镜头-角色关联)       │   │   (镜头-道具关联)      │   │ (场景-角色关联)   │ │
│   └───────────────────────┘   └───────────────────────┘   └───────────────────┘ │
│                                                                                  │
│   ┌───────────────────────┐                                                     │
│   │ character_relations   │                                                     │
│   │   (角色关系表)         │                                                     │
│   └───────────────────────┘                                                     │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────────┐
│                            统一素材库 (独立管理)                                   │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│   ┌─────────────────────────────────────────────────────────────────────────┐   │
│   │                          assets (素材主表)                                │   │
│   │ ───────────────────────────────────────────────────────────────────────  │   │
│   │ id (UUID), project_id                                                     │   │
│   │ asset_type (image/video/audio)                                            │   │
│   │ owner_type (character/prop/scene/shot)  ← 关联实体类型                     │   │
│   │ owner_id                                ← 关联实体ID                       │   │
│   │ file_path, file_url, file_format, file_size                               │   │
│   │ width, height, duration_ms                                                │   │
│   │ prompt_used, generation_params                                            │   │
│   │ version, is_current, parent_id (版本管理)                                  │   │
│   │ status (pending/generating/completed/failed)                              │   │
│   │ created_at, updated_at                                                    │   │
│   └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 三、ER 关系图

```mermaid
erDiagram
    projects ||--o{ characters : contains
    projects ||--o{ props : contains
    projects ||--o{ scenes : contains
    projects ||--o| project_meta : has
    projects ||--o| style_anchors : has
    projects ||--o{ assets : has
    
    scenes ||--o{ shots : contains
    
    shots ||--o{ shot_characters : has
    shots ||--o{ shot_props : has
    
    shot_characters }o--|| characters : references
    shot_props }o--|| props : references
    
    scenes ||--o{ scene_characters : has
    scene_characters }o--|| characters : references
    
    characters ||--o{ character_relations : has
    
    assets }o--o| characters : owner
    assets }o--o| props : owner
    assets }o--o| scenes : owner
    assets }o--o| shots : owner
```

---

## 四、表详细设计

### 4.1 projects - 项目主表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| project_id | VARCHAR(64) | UNIQUE, NOT NULL | UUID，唯一标识 |
| name | VARCHAR(256) | NOT NULL | 项目名称 |
| description | TEXT | | 项目描述/概要 |
| cover_image_url | VARCHAR(1024) | | 封面图URL |
| cover_image_path | VARCHAR(512) | | 封面图本地路径 |
| source_type | VARCHAR(32) | DEFAULT 'original' | novel/original/import |
| source_file | VARCHAR(512) | | 源文件路径 |
| source_content | TEXT | | 原始内容 |
| status | VARCHAR(32) | DEFAULT 'draft' | draft/active/completed/archived |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

---

### 4.2 project_meta - 项目元数据

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| project_id | INTEGER | FK, UNIQUE | 关联项目 |
| genre | VARCHAR(128) | | 题材类型 |
| target_audience | VARCHAR(256) | | 目标受众 |
| tone | VARCHAR(128) | | 基调 |
| era | VARCHAR(128) | | 时代背景 |
| world_setting | TEXT | | 世界观设定 |
| synopsis | TEXT | | 故事概要 |
| themes_json | TEXT | | 主题标签 (JSON) |
| default_aspect_ratio | VARCHAR(16) | DEFAULT '16:9' | 默认画面比例 (16:9/9:16/1:1/4:3/3:4) |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

---

### 4.3 style_anchors - 风格锚点

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| project_id | INTEGER | FK, UNIQUE | 关联项目 |
| template_id | INTEGER | FK, NULL | 来源模版ID (可选) |
| base_style | VARCHAR(128) | | 基础画风 |
| style_prompt | TEXT | | 风格提示词 |
| negative_prompt | TEXT | | 负向提示词 |
| reference_images_json | TEXT | | 参考图片列表 (JSON) |
| color_palette_json | TEXT | | 色彩方案 (JSON) |
| lighting_style | VARCHAR(128) | | 光影风格 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

**template_id**: 若从公共模版库复制而来，记录源模版ID便于追溯

---

### 4.4 characters - 角色表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| project_id | INTEGER | FK, NOT NULL | 关联项目 |
| source_public_id | INTEGER | FK, NULL | 公共库来源ID (从公共库导入时记录) |
| name | VARCHAR(128) | NOT NULL | 角色名称 |
| name_aliases_json | TEXT | | 别名列表 (JSON) |
| gender | VARCHAR(32) | | 性别 |
| age | VARCHAR(64) | | 年龄/年龄段 |
| role_type | VARCHAR(32) | | protagonist/supporting/minor/extra |
| personality | TEXT | | 性格特点 |
| appearance | TEXT | | 外貌描述 |
| background | TEXT | | 背景故事 |
| abilities | TEXT | | 能力/技能 |
| prompt | TEXT | | 绘画提示词 |
| voice_description | TEXT | | 声音描述 (如: 低沉沙哑/清脆甜美) |
| voice_id | VARCHAR(128) | | 语音合成ID |
| voice_sample_url | VARCHAR(1024) | | 语音样本URL |
| extra_data_json | TEXT | | 扩展数据 (JSON) |
| sort_order | INTEGER | DEFAULT 0 | 排序顺序 |
| is_visible | BOOLEAN | DEFAULT TRUE | 是否显示 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

**角色类型 (role_type):**
| 值 | 说明 |
|----|------|
| protagonist | 主角 |
| supporting | 配角 |
| minor | 次要角色 |
| extra | 群演 |

---

### 4.5 props - 道具表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| project_id | INTEGER | FK, NOT NULL | 关联项目 |
| source_public_id | INTEGER | FK, NULL | 公共库来源ID |
| name | VARCHAR(128) | NOT NULL | 道具名称 |
| category | VARCHAR(64) | | weapon/equipment/item/vehicle/other |
| description | TEXT | | 道具描述 |
| significance | VARCHAR(32) | DEFAULT 'normal' | key/important/normal |
| owner_character_id | INTEGER | FK | 所属角色（可选） |
| prompt | TEXT | | 绘画提示词 |
| extra_data_json | TEXT | | 扩展数据 (JSON) |
| sort_order | INTEGER | DEFAULT 0 | 排序顺序 |
| is_visible | BOOLEAN | DEFAULT TRUE | 是否显示 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

**道具分类 (category):**
| 值 | 说明 | 示例 |
|----|------|------|
| weapon | 武器 | 刀剑、枪械、法杖 |
| equipment | 装备 | 盔甲、服饰、配饰 |
| item | 物品 | 书籍、药水、信件 |
| vehicle | 载具 | 马匹、车辆、飞船 |
| other | 其他 | 其他重要物品 |

**重要性 (significance):**
| 值 | 说明 |
|----|------|
| key | 关键道具（影响剧情） |
| important | 重要道具 |
| normal | 普通道具 |

---

### 4.6 scenes - 场景表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| project_id | INTEGER | FK, NOT NULL | 关联项目 |
| source_public_id | INTEGER | FK, NULL | 公共库来源ID |
| scene_number | INTEGER | NOT NULL | 场景序号 |
| name | VARCHAR(256) | NOT NULL | 场景名称 |
| location | TEXT | | 地点描述 |
| time_period | VARCHAR(128) | | 时代背景 |
| time_of_day | VARCHAR(64) | | 时间段 |
| weather | VARCHAR(64) | | 天气 |
| atmosphere | VARCHAR(256) | | 氛围 |
| description | TEXT | | 场景描述 |
| prompt | TEXT | | 绘画提示词 |
| extra_data_json | TEXT | | 扩展数据 (JSON) |
| is_visible | BOOLEAN | DEFAULT TRUE | 是否显示 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

**时间段 (time_of_day):**
| 值 | 说明 |
|----|------|
| dawn | 黎明 |
| morning | 早晨 |
| noon | 正午 |
| afternoon | 下午 |
| dusk | 黄昏 |
| night | 夜晚 |

---

### 4.7 shots - 分镜头表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| scene_id | INTEGER | FK, NOT NULL | 关联场景 |
| shot_number | INTEGER | NOT NULL | 镜头序号 |
| duration_seconds | FLOAT | DEFAULT 3.0 | 时长（秒） |
| shot_type | VARCHAR(64) | | 镜头类型 |
| camera_angle | VARCHAR(64) | | 相机角度 |
| camera_movement | VARCHAR(64) | | 相机运动 |
| composition | TEXT | | 构图描述 |
| action_description | TEXT | | 动作描述 |
| dialogue | TEXT | | 台词/旁白 |
| dialogue_speaker | VARCHAR(128) | | 说话人 |
| dialogue_type | VARCHAR(32) | | narration/inner/dialogue |
| sound_effects | TEXT | | 音效描述 |
| bgm_hint | VARCHAR(256) | | 背景音乐提示 |
| image_prompt | TEXT | | 图片提示词 |
| video_prompt | TEXT | | 视频提示词 |
| extra_data_json | TEXT | | 扩展数据 (JSON) |
| is_visible | BOOLEAN | DEFAULT TRUE | 是否显示 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

**镜头类型 (shot_type):**
| 值 | 中文 | 说明 |
|----|------|------|
| extreme_wide | 大远景 | 展示整体环境 |
| wide | 远景 | 展示场景全貌 |
| full | 全景 | 人物全身 |
| medium | 中景 | 人物膝盖以上 |
| medium_close | 中近景 | 人物胸部以上 |
| close_up | 近景 | 人物面部 |
| extreme_close | 特写 | 局部细节 |
| insert | 插入镜头 | 道具/细节特写 |
| pov | 主观镜头 | 角色视角 |

**相机角度 (camera_angle):**
| 值 | 中文 |
|----|------|
| eye_level | 平视 |
| high_angle | 俯拍 |
| low_angle | 仰拍 |
| dutch_angle | 倾斜 |
| bird_eye | 鸟瞰 |
| worm_eye | 虫视 |

**相机运动 (camera_movement):**
| 值 | 中文 |
|----|------|
| static | 静止 |
| pan | 横摇 |
| tilt | 俯仰 |
| zoom_in | 推镜 |
| zoom_out | 拉镜 |
| dolly | 推轨 |
| tracking | 跟踪 |
| crane | 升降 |
| handheld | 手持 |

---

### 4.8 关联表

#### shot_characters - 镜头角色关联

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| shot_id | INTEGER | FK, NOT NULL | 关联镜头 |
| character_id | INTEGER | FK, NOT NULL | 关联角色 |
| position_hint | VARCHAR(64) | | left/center/right/background |
| action | TEXT | | 角色动作 |
| expression | VARCHAR(64) | | 表情 |
| is_main_focus | BOOLEAN | DEFAULT FALSE | 是否主焦点 |

**唯一约束:** (shot_id, character_id)

#### shot_props - 镜头道具关联

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| shot_id | INTEGER | FK, NOT NULL | 关联镜头 |
| prop_id | INTEGER | FK, NOT NULL | 关联道具 |
| position_hint | VARCHAR(64) | | 位置提示 |
| state | TEXT | | 道具状态描述 |
| is_main_focus | BOOLEAN | DEFAULT FALSE | 是否主焦点 |

**唯一约束:** (shot_id, prop_id)

#### character_relations - 角色关系表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| project_id | INTEGER | FK, NOT NULL | 关联项目 |
| character_id_1 | INTEGER | FK, NOT NULL | 角色1 |
| character_id_2 | INTEGER | FK, NOT NULL | 角色2 |
| relation_type | VARCHAR(64) | | family/friend/lover/rival/enemy |
| relation_label | VARCHAR(128) | | 关系标签 |
| description | TEXT | | 关系描述 |
| is_bidirectional | BOOLEAN | DEFAULT TRUE | 是否双向 |

---

### 4.9 assets - 统一素材表

统一管理所有类型素材：图片、视频、音频。通过 `owner_type` + `owner_id` 关联到各实体。

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | VARCHAR(64) | PRIMARY KEY | UUID |
| project_id | INTEGER | FK, INDEX | 关联项目 |
| **owner_type** | VARCHAR(32) | NOT NULL | character/prop/scene/shot |
| **owner_id** | INTEGER | NOT NULL | 所属实体ID |
| asset_type | VARCHAR(20) | NOT NULL | image/video/audio |
| asset_category | VARCHAR(32) | | portrait/full_body/keyframe/dialogue... |
| view_type | VARCHAR(32) | | 视角类型 (front/side/back/aerial/...) |
| file_path | TEXT | | 本地文件路径 |
| file_url | TEXT | | 远程URL |
| file_format | VARCHAR(20) | | png/jpg/mp4/mp3 |
| file_size | INTEGER | | 文件大小(bytes) |
| thumbnail_path | TEXT | | 缩略图路径 |
| width | INTEGER | | 宽度 |
| height | INTEGER | | 高度 |
| duration_ms | INTEGER | | 时长(毫秒) |
| generation_mode | VARCHAR(32) | | txt2img/img2img/txt2video |
| model_id | VARCHAR(128) | FK→generation_models | 使用的模型 (关联 generation_models.model_id) |
| prompt_used | TEXT | | 使用的提示词 |
| negative_prompt | TEXT | | 负向提示词 |
| generation_params_json | TEXT | | 生成参数 (JSON) |
| generation_time_ms | INTEGER | | 生成耗时 |
| **version** | INTEGER | DEFAULT 1 | 版本号 |
| **is_current** | BOOLEAN | DEFAULT TRUE | 是否当前版本 |
| **parent_id** | VARCHAR(64) | | 父版本ID |
| status | VARCHAR(20) | DEFAULT 'pending' | pending/generating/completed/failed |
| error_message | TEXT | | 错误信息 |
| metadata_json | TEXT | | 扩展元数据 (JSON) |
| tags_json | TEXT | | 标签 (JSON) |
| created_by | VARCHAR(100) | | 创建者 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

**索引:**
- `idx_assets_project` (project_id)
- `idx_assets_owner` (owner_type, owner_id)
- `idx_assets_type` (asset_type, asset_category)
- `idx_assets_status` (status)
- `idx_assets_current` (is_current)
- `idx_assets_model` (model_id)

**owner_type 枚举:**
| 值 | 说明 |
|----|------|
| character | 角色立绘 |
| prop | 道具图 |
| scene | 场景图 |
| shot | 分镜头图/视频/音频 |

**asset_category 枚举:**
| owner_type | asset_type | asset_category | 说明 |
|------------|------------|----------------|------|
| character | image | portrait | 头像/半身像 |
| character | image | full_body | 全身立绘 |
| character | image | expression | 表情包 |
| character | audio | voice_sample | 语音样本 |
| prop | image | default | 道具图 |
| scene | image | establishing | 场景全景/建立镜头 |
| scene | image | detail | 场景细节/特写 |
| shot | image | keyframe | 关键帧 |
| shot | video | clip | 视频片段 |
| shot | audio | dialogue | 对白音频 |
| shot | audio | sfx | 音效 |
| shot | audio | bgm | 背景音乐 |

**view_type 枚举:**
| owner_type | view_type | 说明 |
|------------|-----------|------|
| character | front | 正面 |
| character | side | 侧面 |
| character | back | 背面 |
| character | three_quarter | 3/4视角 |
| scene | wide | 远景/全景 |
| scene | medium | 中景 |
| scene | close | 近景/特写 |
| scene | aerial | 俯瞰/鸟瞰 |
| scene | low_angle | 仰视 |

---

### 4.10 generation_models - 生成模型记录表

记录所有可用的 AI 生成模型信息，供素材生成时选择和追溯。

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| model_id | VARCHAR(128) | NOT NULL, UNIQUE | 模型唯一标识 (如: flux-pro-v1.1) |
| name | VARCHAR(128) | NOT NULL | 模型显示名称 |
| provider | VARCHAR(64) | NOT NULL | 服务商 (fal/replicate/comfyui/local) |
| model_type | VARCHAR(32) | NOT NULL | 模型类型 (txt2img/img2img/txt2video/tts/...) |
| version | VARCHAR(64) | | 模型版本号 |
| api_endpoint | TEXT | | API 端点地址 |
| base_model | VARCHAR(128) | | 基础模型 (如: SDXL/SD1.5/Flux) |
| capabilities_json | TEXT | | 能力描述 (JSON): {"max_resolution": 2048, "supports_lora": true} |
| default_params_json | TEXT | | 默认参数 (JSON): {"steps": 30, "cfg_scale": 7.5} |
| supported_aspect_ratios | TEXT | | 支持的宽高比 (JSON): ["1:1", "16:9", "9:16"] |
| max_resolution | INTEGER | | 最大分辨率 |
| avg_generation_time_ms | INTEGER | | 平均生成时间(毫秒) |
| cost_per_generation | DECIMAL(10,4) | | 每次生成成本(USD) |
| quality_score | DECIMAL(3,2) | | 质量评分 (0-5) |
| speed_score | DECIMAL(3,2) | | 速度评分 (0-5) |
| is_available | BOOLEAN | DEFAULT TRUE | 是否可用 |
| is_default | BOOLEAN | DEFAULT FALSE | 是否为默认模型 |
| priority | INTEGER | DEFAULT 0 | 优先级（越高越优先） |
| usage_count | INTEGER | DEFAULT 0 | 使用次数统计 |
| success_rate | DECIMAL(5,2) | | 成功率(%) |
| last_used_at | DATETIME | | 最后使用时间 |
| tags_json | TEXT | | 标签 (JSON): ["anime", "realistic", "fast"] |
| notes | TEXT | | 备注说明 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

**索引:**
- `idx_models_provider` (provider)
- `idx_models_type` (model_type)
- `idx_models_available` (is_available, is_default)

**provider 枚举:**
| 值 | 说明 |
|----|------|
| fal | fal.ai 云服务 |
| replicate | Replicate 云服务 |
| comfyui | 本地 ComfyUI |
| local | 其他本地部署 |
| openai | OpenAI (DALL-E) |
| midjourney | Midjourney |
| stability | Stability AI |

**model_type 枚举:**
| 值 | 说明 |
|----|------|
| txt2img | 文生图 |
| img2img | 图生图 |
| inpainting | 图像修复/重绘 |
| upscale | 图像放大 |
| txt2video | 文生视频 |
| img2video | 图生视频 |
| tts | 语音合成 |
| voice_clone | 语音克隆 |
| music | 音乐生成 |
| sfx | 音效生成 |

**示例数据:**
```sql
INSERT INTO generation_models (model_id, name, provider, model_type, base_model, is_default) VALUES
('fal-ai/flux-pro/v1.1', 'Flux Pro 1.1', 'fal', 'txt2img', 'Flux', 1),
('fal-ai/flux/dev', 'Flux Dev', 'fal', 'txt2img', 'Flux', 0),
('fal-ai/kling-video/v1.6/pro', 'Kling 1.6 Pro', 'fal', 'txt2video', 'Kling', 1),
('fal-ai/f5-tts', 'F5 TTS', 'fal', 'tts', 'F5', 1),
('replicate/sdxl', 'SDXL', 'replicate', 'txt2img', 'SDXL', 0);
```

---

### 4.11 style_templates - 公共风格模版库

全局共享的风格模版，不属于任何项目。可复制到项目的 `style_anchors` 使用。

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| name | VARCHAR(128) | NOT NULL, UNIQUE | 风格名称 (如: 新海诚风) |
| category | VARCHAR(32) | | anime/realistic/comic/watercolor/3d |
| description | TEXT | | 风格描述 |
| style_prompt | TEXT | | 风格提示词 |
| negative_prompt | TEXT | | 负向提示词 |
| reference_images_json | TEXT | | 参考图片列表 (JSON) |
| preview_image_path | VARCHAR(512) | | 预览图路径 |
| color_palette_json | TEXT | | 推荐色彩方案 (JSON) |
| lighting_style | VARCHAR(128) | | 推荐光影风格 |
| tags_json | TEXT | | 标签 (JSON): ["日系", "清新"] |
| is_builtin | BOOLEAN | DEFAULT FALSE | 是否内置模版 |
| is_public | BOOLEAN | DEFAULT TRUE | 是否公开 |
| usage_count | INTEGER | DEFAULT 0 | 使用次数统计 |
| created_by | VARCHAR(100) | | 创建者 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

**category 枚举:**
| 值 | 说明 |
|----|------|
| anime | 日系动漫风 |
| realistic | 写实风 |
| comic | 漫画/插画风 |
| watercolor | 水彩风 |
| 3d | 3D渲染风 |
| pixel | 像素风 |
| sketch | 素描/线稿风 |

**预置模版示例:**
| name | category | style_prompt |
|------|----------|--------------|
| 新海诚风 | anime | makoto shinkai style, dramatic lighting, lens flare... |
| 吉卜力风 | anime | studio ghibli style, soft colors, hand-drawn... |
| 赛博朋克 | realistic | cyberpunk, neon lights, futuristic city... |
| 国风水墨 | watercolor | chinese ink painting, traditional... |

---

### 4.12 public_characters - 公共角色库

全局共享的角色资产，可从项目发布或导入到项目。

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| name | VARCHAR(128) | NOT NULL | 角色名称 |
| gender | VARCHAR(32) | | 性别 |
| age | VARCHAR(64) | | 年龄/年龄段 |
| personality | TEXT | | 性格特点 |
| appearance | TEXT | | 外貌描述 |
| background | TEXT | | 背景故事 |
| abilities | TEXT | | 能力/技能 |
| prompt | TEXT | | 绘画提示词 |
| voice_description | TEXT | | 声音描述 |
| images_json | TEXT | | 角色图片列表 (JSON) [{url, view_type, category}] |
| preview_image_path | VARCHAR(512) | | 预览图路径 |
| tags_json | TEXT | | 标签 (JSON): ["男主", "热血"] |
| category | VARCHAR(32) | | 分类: protagonist/supporting/villain/... |
| source_project_id | INTEGER | | 来源项目ID (可选) |
| source_character_id | INTEGER | | 来源角色ID (可选) |
| is_builtin | BOOLEAN | DEFAULT FALSE | 是否内置 |
| is_public | BOOLEAN | DEFAULT TRUE | 是否公开 |
| usage_count | INTEGER | DEFAULT 0 | 使用次数 |
| created_by | VARCHAR(100) | | 创建者 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

---

### 4.13 public_props - 公共道具库

全局共享的道具资产。

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| name | VARCHAR(128) | NOT NULL | 道具名称 |
| category | VARCHAR(64) | | weapon/tool/artifact/vehicle/... |
| description | TEXT | | 描述 |
| significance | TEXT | | 重要性说明 |
| prompt | TEXT | | 绘画提示词 |
| images_json | TEXT | | 道具图片列表 (JSON) |
| preview_image_path | VARCHAR(512) | | 预览图路径 |
| tags_json | TEXT | | 标签 (JSON) |
| source_project_id | INTEGER | | 来源项目ID |
| source_prop_id | INTEGER | | 来源道具ID |
| is_builtin | BOOLEAN | DEFAULT FALSE | 是否内置 |
| is_public | BOOLEAN | DEFAULT TRUE | 是否公开 |
| usage_count | INTEGER | DEFAULT 0 | 使用次数 |
| created_by | VARCHAR(100) | | 创建者 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

---

### 4.14 public_scenes - 公共场景库

全局共享的场景资产。

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| name | VARCHAR(256) | NOT NULL | 场景名称 |
| location | TEXT | | 地点描述 |
| category | VARCHAR(64) | | indoor/outdoor/urban/nature/fantasy/... |
| time_of_day | VARCHAR(32) | | 时段: day/night/dawn/dusk |
| weather | VARCHAR(32) | | 天气: sunny/rainy/snowy/... |
| atmosphere | TEXT | | 氛围描述 |
| description | TEXT | | 详细描述 |
| prompt | TEXT | | 绘画提示词 |
| images_json | TEXT | | 场景图片列表 (JSON) [{url, view_type}] |
| preview_image_path | VARCHAR(512) | | 预览图路径 |
| tags_json | TEXT | | 标签 (JSON) |
| source_project_id | INTEGER | | 来源项目ID |
| source_scene_id | INTEGER | | 来源场景ID |
| is_builtin | BOOLEAN | DEFAULT FALSE | 是否内置 |
| is_public | BOOLEAN | DEFAULT TRUE | 是否公开 |
| usage_count | INTEGER | DEFAULT 0 | 使用次数 |
| created_by | VARCHAR(100) | | 创建者 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

**公共库使用流程:**
```
┌─────────────────────────────────────────────────────────────────────┐
│                         双向复制流程                                  │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  项目A                      公共库                      项目B         │
│  ┌──────┐                 ┌──────┐                  ┌──────┐        │
│  │角色X │ ──[发布]──────→ │角色X'│ ──[导入]───────→ │角色X''│       │
│  └──────┘                 └──────┘                  └──────┘        │
│     ↑                        │                         │            │
│     │                        │ source_project_id       │            │
│     │                        │ source_character_id     │            │
│     └────────────────────────┘                         │            │
│                                                        │            │
│                              source_public_id ─────────┘            │
│                              (追溯公共库来源)                         │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 五、素材查询示例

### 5.1 获取角色的所有当前素材

```sql
SELECT * FROM assets
WHERE owner_type = 'character' 
  AND owner_id = ?
  AND is_current = 1
ORDER BY asset_type, asset_category;
```

### 5.2 获取角色立绘（最新版本）

```sql
SELECT * FROM assets
WHERE owner_type = 'character' 
  AND owner_id = ?
  AND asset_type = 'image'
  AND asset_category = 'portrait'
  AND is_current = 1;
```

### 5.3 获取镜头的所有素材历史

```sql
SELECT * FROM assets
WHERE owner_type = 'shot'
  AND owner_id = ?
ORDER BY asset_type, version DESC;
```

### 5.4 获取项目素材统计

```sql
SELECT 
    owner_type,
    asset_type,
    status,
    COUNT(*) as count
FROM assets
WHERE project_id = ?
  AND is_current = 1
GROUP BY owner_type, asset_type, status;
```

### 5.5 获取待生成的素材

```sql
SELECT a.*, 
       CASE a.owner_type
           WHEN 'character' THEN c.name
           WHEN 'prop' THEN p.name
           WHEN 'scene' THEN s.name
           WHEN 'shot' THEN CONCAT('Scene ', sc.scene_number, ' Shot ', sh.shot_number)
       END as owner_name
FROM assets a
LEFT JOIN characters c ON a.owner_type = 'character' AND a.owner_id = c.id
LEFT JOIN props p ON a.owner_type = 'prop' AND a.owner_id = p.id
LEFT JOIN scenes s ON a.owner_type = 'scene' AND a.owner_id = s.id
LEFT JOIN shots sh ON a.owner_type = 'shot' AND a.owner_id = sh.id
LEFT JOIN scenes sc ON sh.scene_id = sc.id
WHERE a.project_id = ?
  AND a.status = 'pending'
  AND a.is_current = 1;
```

---

## 六、表清单汇总

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              数据库表清单 (16 张表)                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  🌐 公共库 (4张)                                                              │
│     ├── style_templates     公共风格模版库                                    │
│     ├── public_characters   公共角色库                                       │
│     ├── public_props        公共道具库                                       │
│     └── public_scenes       公共场景库                                       │
│                                                                              │
│  📌 项目层 (3张)                                                              │
│     ├── projects            项目主表                                         │
│     ├── project_meta        项目元数据 (1:1)                                  │
│     └── style_anchors       风格锚点 (1:1)                                   │
│                                                                              │
│  👥 实体层 (4张)                                                              │
│     ├── characters          角色表                                           │
│     ├── props               道具表                                           │
│     ├── scenes              场景表                                           │
│     └── shots               分镜头表                                         │
│                                                                              │
│  🔗 关联层 (4张)                                                              │
│     ├── shot_characters     镜头-角色关联                                    │
│     ├── shot_props          镜头-道具关联                                    │
│     ├── scene_characters    场景-角色关联                                    │
│     └── character_relations 角色关系                                         │
│                                                                              │
│  🎨 素材层 (1张)                                                              │
│     └── assets              统一素材表（含版本管理）                           │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 七、完整建表 SQL

```sql
-- ============================================================
-- 公共模版库
-- ============================================================

CREATE TABLE style_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(128) UNIQUE NOT NULL,
    category VARCHAR(32),
    description TEXT,
    style_prompt TEXT,
    negative_prompt TEXT,
    reference_images_json TEXT,
    preview_image_path VARCHAR(512),
    color_palette_json TEXT,
    lighting_style VARCHAR(128),
    tags_json TEXT,
    is_builtin BOOLEAN DEFAULT FALSE,
    is_public BOOLEAN DEFAULT TRUE,
    usage_count INTEGER DEFAULT 0,
    created_by VARCHAR(100),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_style_templates_category ON style_templates(category);
CREATE INDEX idx_style_templates_builtin ON style_templates(is_builtin);

CREATE TABLE public_characters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(128) NOT NULL,
    gender VARCHAR(32),
    age VARCHAR(64),
    personality TEXT,
    appearance TEXT,
    background TEXT,
    abilities TEXT,
    prompt TEXT,
    voice_description TEXT,
    images_json TEXT,
    preview_image_path VARCHAR(512),
    tags_json TEXT,
    category VARCHAR(32),
    source_project_id INTEGER,
    source_character_id INTEGER,
    is_builtin BOOLEAN DEFAULT FALSE,
    is_public BOOLEAN DEFAULT TRUE,
    usage_count INTEGER DEFAULT 0,
    created_by VARCHAR(100),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_public_characters_category ON public_characters(category);
CREATE INDEX idx_public_characters_public ON public_characters(is_public);

CREATE TABLE public_props (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(128) NOT NULL,
    category VARCHAR(64),
    description TEXT,
    significance TEXT,
    prompt TEXT,
    images_json TEXT,
    preview_image_path VARCHAR(512),
    tags_json TEXT,
    source_project_id INTEGER,
    source_prop_id INTEGER,
    is_builtin BOOLEAN DEFAULT FALSE,
    is_public BOOLEAN DEFAULT TRUE,
    usage_count INTEGER DEFAULT 0,
    created_by VARCHAR(100),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_public_props_category ON public_props(category);

CREATE TABLE public_scenes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(256) NOT NULL,
    location TEXT,
    category VARCHAR(64),
    time_of_day VARCHAR(32),
    weather VARCHAR(32),
    atmosphere TEXT,
    description TEXT,
    prompt TEXT,
    images_json TEXT,
    preview_image_path VARCHAR(512),
    tags_json TEXT,
    source_project_id INTEGER,
    source_scene_id INTEGER,
    is_builtin BOOLEAN DEFAULT FALSE,
    is_public BOOLEAN DEFAULT TRUE,
    usage_count INTEGER DEFAULT 0,
    created_by VARCHAR(100),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_public_scenes_category ON public_scenes(category);

-- ============================================================
-- 项目层
-- ============================================================

CREATE TABLE projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id VARCHAR(64) UNIQUE NOT NULL,
    name VARCHAR(256) NOT NULL,
    description TEXT,
    cover_image_url VARCHAR(1024),
    cover_image_path VARCHAR(512),
    source_type VARCHAR(32) DEFAULT 'original',
    source_file VARCHAR(512),
    source_content TEXT,
    status VARCHAR(32) DEFAULT 'draft',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE project_meta (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER UNIQUE NOT NULL,
    genre VARCHAR(128),
    target_audience VARCHAR(256),
    tone VARCHAR(128),
    era VARCHAR(128),
    world_setting TEXT,
    synopsis TEXT,
    themes_json TEXT,
    settings_json TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
);

CREATE TABLE style_anchors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER UNIQUE NOT NULL,
    template_id INTEGER,
    base_style VARCHAR(128),
    style_prompt TEXT,
    negative_prompt TEXT,
    reference_images_json TEXT,
    color_palette_json TEXT,
    lighting_style VARCHAR(128),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (template_id) REFERENCES style_templates(id) ON DELETE SET NULL
);

-- ============================================================
-- 实体层
-- ============================================================

CREATE TABLE characters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    source_public_id INTEGER,
    name VARCHAR(128) NOT NULL,
    name_aliases_json TEXT,
    gender VARCHAR(32),
    age VARCHAR(64),
    role_type VARCHAR(32),
    personality TEXT,
    appearance TEXT,
    background TEXT,
    abilities TEXT,
    prompt TEXT,
    voice_description TEXT,
    voice_id VARCHAR(128),
    voice_sample_url VARCHAR(1024),
    extra_data_json TEXT,
    sort_order INTEGER DEFAULT 0,
    is_visible BOOLEAN DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (source_public_id) REFERENCES public_characters(id) ON DELETE SET NULL
);
CREATE INDEX idx_characters_project ON characters(project_id);
CREATE INDEX idx_characters_role ON characters(role_type);

CREATE TABLE props (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    source_public_id INTEGER,
    name VARCHAR(128) NOT NULL,
    category VARCHAR(64),
    description TEXT,
    significance VARCHAR(32) DEFAULT 'normal',
    owner_character_id INTEGER,
    prompt TEXT,
    extra_data_json TEXT,
    sort_order INTEGER DEFAULT 0,
    is_visible BOOLEAN DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (owner_character_id) REFERENCES characters(id) ON DELETE SET NULL,
    FOREIGN KEY (source_public_id) REFERENCES public_props(id) ON DELETE SET NULL
);
CREATE INDEX idx_props_project ON props(project_id);
CREATE INDEX idx_props_category ON props(category);

CREATE TABLE scenes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    source_public_id INTEGER,
    scene_number INTEGER NOT NULL,
    name VARCHAR(256) NOT NULL,
    location TEXT,
    time_period VARCHAR(128),
    time_of_day VARCHAR(64),
    weather VARCHAR(64),
    atmosphere VARCHAR(256),
    description TEXT,
    prompt TEXT,
    extra_data_json TEXT,
    is_visible BOOLEAN DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (source_public_id) REFERENCES public_scenes(id) ON DELETE SET NULL
);
CREATE INDEX idx_scenes_project ON scenes(project_id);
CREATE INDEX idx_scenes_number ON scenes(project_id, scene_number);

CREATE TABLE shots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scene_id INTEGER NOT NULL,
    shot_number INTEGER NOT NULL,
    duration_seconds REAL DEFAULT 3.0,
    shot_type VARCHAR(64),
    camera_angle VARCHAR(64),
    camera_movement VARCHAR(64),
    composition TEXT,
    action_description TEXT,
    dialogue TEXT,
    dialogue_speaker VARCHAR(128),
    dialogue_type VARCHAR(32),
    sound_effects TEXT,
    bgm_hint VARCHAR(256),
    image_prompt TEXT,
    video_prompt TEXT,
    extra_data_json TEXT,
    is_visible BOOLEAN DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (scene_id) REFERENCES scenes(id) ON DELETE CASCADE
);
CREATE INDEX idx_shots_scene ON shots(scene_id);
CREATE INDEX idx_shots_number ON shots(scene_id, shot_number);

-- ============================================================
-- 关联层
-- ============================================================

CREATE TABLE shot_characters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shot_id INTEGER NOT NULL,
    character_id INTEGER NOT NULL,
    position_hint VARCHAR(64),
    action TEXT,
    expression VARCHAR(64),
    dialogue TEXT,
    is_main_focus BOOLEAN DEFAULT 0,
    FOREIGN KEY (shot_id) REFERENCES shots(id) ON DELETE CASCADE,
    FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE,
    UNIQUE (shot_id, character_id)
);

CREATE TABLE shot_props (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shot_id INTEGER NOT NULL,
    prop_id INTEGER NOT NULL,
    position_hint VARCHAR(64),
    state TEXT,
    is_main_focus BOOLEAN DEFAULT 0,
    FOREIGN KEY (shot_id) REFERENCES shots(id) ON DELETE CASCADE,
    FOREIGN KEY (prop_id) REFERENCES props(id) ON DELETE CASCADE,
    UNIQUE (shot_id, prop_id)
);

CREATE TABLE scene_characters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scene_id INTEGER NOT NULL,
    character_id INTEGER NOT NULL,
    role_in_scene TEXT,
    FOREIGN KEY (scene_id) REFERENCES scenes(id) ON DELETE CASCADE,
    FOREIGN KEY (character_id) REFERENCES characters(id) ON DELETE CASCADE,
    UNIQUE (scene_id, character_id)
);

CREATE TABLE character_relations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    character_id_1 INTEGER NOT NULL,
    character_id_2 INTEGER NOT NULL,
    relation_type VARCHAR(64),
    relation_label VARCHAR(128),
    description TEXT,
    is_bidirectional BOOLEAN DEFAULT 1,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (character_id_1) REFERENCES characters(id) ON DELETE CASCADE,
    FOREIGN KEY (character_id_2) REFERENCES characters(id) ON DELETE CASCADE
);

-- ============================================================
-- 统一素材层
-- ============================================================

CREATE TABLE assets (
    id VARCHAR(64) PRIMARY KEY,
    project_id INTEGER NOT NULL,
    owner_type VARCHAR(32) NOT NULL,
    owner_id INTEGER NOT NULL,
    asset_type VARCHAR(20) NOT NULL,
    asset_category VARCHAR(32),
    view_type VARCHAR(32),
    file_path TEXT,
    file_url TEXT,
    file_format VARCHAR(20),
    file_size INTEGER,
    thumbnail_path TEXT,
    width INTEGER,
    height INTEGER,
    duration_ms INTEGER,
    generation_mode VARCHAR(32),
    model_id VARCHAR(100),
    prompt_used TEXT,
    negative_prompt TEXT,
    generation_params_json TEXT,
    generation_time_ms INTEGER,
    version INTEGER DEFAULT 1,
    is_current BOOLEAN DEFAULT 1,
    parent_id VARCHAR(64),
    status VARCHAR(20) DEFAULT 'pending',
    error_message TEXT,
    metadata_json TEXT,
    tags_json TEXT,
    created_by VARCHAR(100),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
);
CREATE INDEX idx_assets_project ON assets(project_id);
CREATE INDEX idx_assets_owner ON assets(owner_type, owner_id);
CREATE INDEX idx_assets_type ON assets(asset_type, asset_category);
CREATE INDEX idx_assets_status ON assets(status);
CREATE INDEX idx_assets_current ON assets(is_current);
```

---

## 八、下一步行动

- [ ] 1. 评审本方案
- [ ] 2. 创建新的 ORM 模型文件
- [ ] 3. 更新 API 层代码
- [ ] 4. 测试验证

---

**文档结束**
