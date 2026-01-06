# 📊 Novel Split 数据库结构总览

> 最后更新: 2026-01-05

---

## 一、数据库概览

### 1.1 基本信息

| 项目 | 说明 |
|------|------|
| **数据库类型** | SQLite |
| **数据库文件** | `data/novel_analysis.db` |
| **ORM 框架** | SQLAlchemy |
| **表数量** | 18 张表 |

### 1.2 表清单

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              数据库表一览 (18 张表)                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  📌 核心主表                                                                  │
│  ├── novel_analyses         # 小说分析主表                                   │
│                                                                              │
│  📖 Phase 1: 分析结果层                                                       │
│  ├── synopses               # 概要信息表                                     │
│  ├── synopsis_main_characters # 概要主要角色                                 │
│  ├── art_styles             # 美术风格表                                     │
│  ├── style_keywords         # 风格关键词                                     │
│  ├── highlights             # 亮点表                                         │
│  └── highlight_key_elements # 亮点关键元素                                   │
│                                                                              │
│  👥 Phase 2: 实体提取层                                                       │
│  ├── characters             # 角色表（支持绘画）                              │
│  └── scenes                 # 场景表（支持绘画）                              │
│                                                                              │
│  🎬 Phase 4: 分镜层                                                           │
│  ├── storyboard_scenes      # 分镜场景表                                     │
│  ├── storyboard_shots       # 分镜镜头表（支持图片/视频生成）                 │
│  ├── shot_characters        # 镜头角色关联                                   │
│  ├── shot_dialogues         # 镜头对白                                       │
│  └── shot_image_history     # 镜头图片历史（版本管理）                        │
│                                                                              │
│  🎨 素材中心                                                                  │
│  ├── assets                 # 素材主表（图片/视频/音频）                      │
│  ├── asset_entity_links     # 素材-实体关联表                                │
│  └── prompt_templates       # 提示词模板表                                   │
│                                                                              │
│  📝 辅助追踪表                                                                │
│  ├── import_logs            # 导入日志                                       │
│  └── generation_tasks       # 生成任务表                                     │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 二、ER 关系图

```mermaid
erDiagram
    novel_analyses ||--o| synopses : has
    novel_analyses ||--o| art_styles : has
    novel_analyses ||--o{ highlights : contains
    novel_analyses ||--o{ characters : contains
    novel_analyses ||--o{ scenes : contains
    novel_analyses ||--o{ storyboard_scenes : contains
    novel_analyses ||--o{ import_logs : has
    novel_analyses ||--o{ generation_tasks : has
    
    synopses ||--o{ synopsis_main_characters : lists
    art_styles ||--o{ style_keywords : has
    highlights ||--o{ highlight_key_elements : has
    
    storyboard_scenes ||--o{ storyboard_shots : contains
    storyboard_shots ||--o{ shot_characters : references
    storyboard_shots ||--o{ shot_dialogues : contains
    storyboard_shots ||--o{ shot_image_history : has
    
    assets ||--o{ asset_entity_links : links
    
    shot_characters }o--o| characters : may_reference
```

---

## 三、核心表详细设计

### 3.1 novel_analyses - 小说分析主表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| analysis_id | VARCHAR(64) | UNIQUE, NOT NULL | UUID，防重复导入 |
| content_hash | VARCHAR(64) | UNIQUE | 内容哈希，防重复分析 |
| novel_title | VARCHAR(512) | | 小说标题 |
| author | VARCHAR(256) | | 作者 |
| source_file | VARCHAR(512) | | 源文件路径 |
| novel_content | TEXT | | 小说原文内容 |
| content_length | INTEGER | | 内容长度 |
| import_status | VARCHAR(32) | DEFAULT 'imported' | pending/importing/imported/failed |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

**关联关系:**
- 1:1 → synopses
- 1:1 → art_styles
- 1:N → highlights, characters, scenes, storyboard_scenes, import_logs

---

### 3.2 characters - 角色表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| analysis_id | INTEGER | FK, NOT NULL | 关联分析主表 |
| element_id | VARCHAR(64) | | 元素唯一ID |
| trans_id | VARCHAR(64) | | 传输ID |
| name | VARCHAR(128) | NOT NULL | 角色名 |
| tone | VARCHAR(256) | | 语调/性格 |
| style | VARCHAR(128) | | 绘画风格 |
| gender | VARCHAR(32) | | 性别 |
| age_group | VARCHAR(64) | | 年龄段 |
| character_type | VARCHAR(64) | | 类型: human/non-human |
| **prompt** | TEXT | | 绘画提示词 ★ |
| image_status | VARCHAR(32) | DEFAULT 'pending' | pending/generating/completed/failed |
| front_image_url | VARCHAR(1024) | | 正面图片URL |
| front_image_path | VARCHAR(512) | | 本地图片路径 |
| generation_params | TEXT | | 生成参数(JSON) |
| generated_at | DATETIME | | 生成时间 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

**索引:**
- `idx_characters_analysis` (analysis_id)
- `idx_characters_status` (image_status)

---

### 3.3 scenes - 场景表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| analysis_id | INTEGER | FK, NOT NULL | 关联分析主表 |
| element_id | VARCHAR(64) | | 元素唯一ID |
| trans_id | VARCHAR(64) | | 传输ID |
| name | VARCHAR(256) | NOT NULL | 场景名 |
| style | VARCHAR(128) | | 风格 |
| **prompt** | TEXT | | 绘画提示词 ★ |
| image_status | VARCHAR(32) | DEFAULT 'pending' | pending/generating/completed/failed |
| image_url | VARCHAR(1024) | | 图片URL |
| image_path | VARCHAR(512) | | 本地图片路径 |
| generation_params | TEXT | | 生成参数(JSON) |
| generated_at | DATETIME | | 生成时间 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

**索引:**
- `idx_scenes_analysis` (analysis_id)
- `idx_scenes_status` (image_status)

---

### 3.4 storyboard_scenes - 分镜场景表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| analysis_id | INTEGER | FK, NOT NULL | 关联分析主表 |
| scene_id | INTEGER | NOT NULL | 场景序号 |
| scene_name | VARCHAR(256) | | 场景名称 |
| location | TEXT | | 地点描述 |
| time_of_day | VARCHAR(64) | | 时间 |
| description | TEXT | | 场景描述 |
| atmosphere | VARCHAR(256) | | 氛围 |
| created_at | DATETIME | | 创建时间 |

---

### 3.5 storyboard_shots - 分镜镜头表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| storyboard_scene_id | INTEGER | FK, NOT NULL | 关联分镜场景 |
| shot_number | INTEGER | NOT NULL | 镜头序号 |
| shot_type | VARCHAR(64) | | 镜头类型: 大远景/中景/近景... |
| camera_angle | VARCHAR(64) | | 相机角度: 平视/俯拍/仰拍... |
| camera_movement | VARCHAR(64) | | 相机运动: 静止/推镜/拉镜/跟拍... |
| composition | TEXT | | 构图描述 |
| **image_prompt** | TEXT | | 图片绘制提示词 ★ |
| **video_prompt** | TEXT | | 视频生成提示词 |
| image_status | VARCHAR(32) | DEFAULT 'pending' | pending/generating/completed/failed |
| image_url | VARCHAR(1024) | | 图片URL |
| image_path | VARCHAR(512) | | 本地图片路径 |
| video_status | VARCHAR(32) | DEFAULT 'pending' | pending/generating/completed/failed |
| video_url | VARCHAR(1024) | | 视频URL |
| video_path | VARCHAR(512) | | 本地视频路径 |
| generation_params | TEXT | | 生成参数(JSON) |
| generated_at | DATETIME | | 生成完成时间 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

**索引:**
- `idx_shots_status` (image_status)
- `idx_shots_video_status` (video_status)

---

### 3.6 shot_image_history - 镜头图片历史

支持版本管理和回退功能。

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| shot_id | INTEGER | FK, NOT NULL | 关联镜头 |
| version | INTEGER | NOT NULL | 版本号，从1开始递增 |
| is_current | BOOLEAN | DEFAULT FALSE | 是否为当前使用的版本 |
| image_url | VARCHAR(1024) | | 生成的图片URL |
| image_path | VARCHAR(512) | | 本地图片路径 |
| image_thumbnail | VARCHAR(512) | | 缩略图路径 |
| generation_type | VARCHAR(32) | | 生成类型: txt2img/img2img |
| generation_params | TEXT | | 生成参数(JSON) |
| reference_characters | TEXT | | 参考角色列表(JSON) |
| prompt_used | TEXT | | 实际使用的提示词 |
| status | VARCHAR(32) | DEFAULT 'completed' | completed/failed/deleted |
| error_message | TEXT | | 失败时的错误信息 |
| file_size | INTEGER | | 文件大小(bytes) |
| image_width | INTEGER | | 图片宽度 |
| image_height | INTEGER | | 图片高度 |
| created_by | VARCHAR(32) | DEFAULT 'api' | 创建来源: api/batch/manual |
| created_at | DATETIME | | 创建时间 |
| note | TEXT | | 用户备注 |

**索引:**
- `idx_shot_history_shot_id` (shot_id)
- `idx_shot_history_current` (shot_id, is_current)
- `idx_shot_history_created` (created_at)

**唯一约束:**
- `uq_shot_version` (shot_id, version)

---

### 3.7 assets - 素材主表

统一管理所有类型素材：图片、视频、音频。

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | VARCHAR(64) | PRIMARY KEY | UUID |
| asset_type | VARCHAR(20) | NOT NULL | image/video/audio |
| asset_subtype | VARCHAR(30) | NOT NULL | character/scene/shot |
| asset_category | VARCHAR(30) | NOT NULL | portrait/full_body/keyframe/dialogue |
| owner_type | VARCHAR(30) | NOT NULL | character/scene/shot/dialogue |
| owner_id | INTEGER | NOT NULL | 所有者ID |
| project_id | VARCHAR(100) | | 项目ID |
| analysis_id | VARCHAR(64) | INDEX | 分析ID |
| file_path | TEXT | | 本地文件路径 |
| file_url | TEXT | | 远程URL |
| file_format | VARCHAR(20) | | png/jpg/mp4/mp3 |
| file_size | INTEGER | | 文件大小(bytes) |
| thumbnail_path | TEXT | | 缩略图路径 |
| duration_ms | INTEGER | | 时长(毫秒) |
| width | INTEGER | | 宽度 |
| height | INTEGER | | 高度 |
| aspect_ratio | VARCHAR(10) | | 16:9/1:1/9:16 |
| generation_mode | VARCHAR(30) | | txt2img/img2img/txt2video等 |
| model_id | VARCHAR(100) | | 使用的模型ID |
| model_version | VARCHAR(100) | | 模型版本 |
| prompt_cn | TEXT | | 中文提示词 |
| prompt_en | TEXT | | 英文提示词 |
| negative_prompt | TEXT | | 负向提示词 |
| style_anchor | TEXT | | 风格锚点 |
| generation_params | TEXT | | 其他生成参数(JSON) |
| generation_time_ms | INTEGER | | 生成耗时 |
| version | INTEGER | DEFAULT 1 | 版本号 |
| is_current | BOOLEAN | DEFAULT TRUE, INDEX | 是否当前版本 |
| parent_id | VARCHAR(64) | | 父版本ID |
| status | VARCHAR(20) | DEFAULT 'pending' | pending/generating/completed/failed |
| error_message | TEXT | | 错误信息 |
| metadata_json | TEXT | | 扩展元数据(JSON) |
| tags_json | TEXT | | 标签数组(JSON) |
| created_by | VARCHAR(100) | | 创建者 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

**索引:**
- `idx_assets_owner` (owner_type, owner_id)
- `idx_assets_type` (asset_type, asset_subtype, asset_category)
- `idx_assets_status` (status)

---

### 3.8 asset_entity_links - 素材实体关联表

支持一个素材关联多个实体。

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | INTEGER | PRIMARY KEY | 自增主键 |
| asset_id | VARCHAR(64) | FK, NOT NULL | 关联素材 |
| entity_type | VARCHAR(30) | NOT NULL | character/scene/shot/dialogue |
| entity_id | INTEGER | NOT NULL | 实体ID |
| relation_type | VARCHAR(30) | NOT NULL | owner/appears_in/reference/derived_from |
| metadata_json | TEXT | | 扩展元数据 |
| confidence | FLOAT | | 置信度 |
| position_hint | VARCHAR(50) | | 位置提示：left/center/right |
| created_at | DATETIME | | 创建时间 |

**索引:**
- `idx_link_entity` (entity_type, entity_id)
- `idx_link_relation` (relation_type)

**唯一约束:**
- `uq_asset_entity_relation` (asset_id, entity_type, entity_id, relation_type)

---

### 3.9 prompt_templates - 提示词模板表

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| id | VARCHAR(64) | PRIMARY KEY | UUID |
| name | VARCHAR(100) | NOT NULL | 模板名称 |
| asset_type | VARCHAR(20) | NOT NULL | image/video/audio |
| asset_subtype | VARCHAR(30) | | character/scene/shot |
| asset_category | VARCHAR(30) | | portrait/keyframe |
| template_cn | TEXT | NOT NULL | 中文模板（支持变量占位符） |
| template_en | TEXT | | 英文模板 |
| negative_template | TEXT | | 负向提示词模板 |
| variables_json | TEXT | | 变量定义(JSON) |
| recommended_model | VARCHAR(100) | | 推荐模型 |
| recommended_params_json | TEXT | | 推荐参数(JSON) |
| is_default | BOOLEAN | DEFAULT FALSE | 是否默认 |
| is_active | BOOLEAN | DEFAULT TRUE | 是否启用 |
| created_at | DATETIME | | 创建时间 |
| updated_at | DATETIME | | 更新时间 |

---

## 四、辅助表

### 4.1 synopses - 概要信息表

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER | 主键 |
| analysis_id | INTEGER | FK → novel_analyses (UNIQUE) |
| title | VARCHAR(256) | 标题 |
| genre | VARCHAR(128) | 题材 |
| summary | TEXT | 摘要 |
| core_conflict | TEXT | 核心冲突 |
| setting | TEXT | 背景设定 |
| tone | VARCHAR(128) | 基调 |
| target_audience | VARCHAR(256) | 目标受众 |

### 4.2 art_styles - 美术风格表

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER | 主键 |
| analysis_id | INTEGER | FK → novel_analyses (UNIQUE) |
| matched_style_id | INTEGER | 匹配的风格ID |
| matched_style_name | VARCHAR(128) | 风格名称 |
| matched_style_desc | TEXT | 风格描述 |
| matched_style_image | VARCHAR(512) | 风格示例图片 |
| match_reason | TEXT | 匹配原因 |
| match_confidence | FLOAT | 匹配置信度 |
| base_style | VARCHAR(128) | 基础画风 |
| genre | VARCHAR(128) | 题材 |
| mood | VARCHAR(128) | 情绪 |
| era | VARCHAR(128) | 时代 |
| visual_direction | VARCHAR(128) | 视觉方向 |

### 4.3 highlights - 亮点表

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER | 主键 |
| analysis_id | INTEGER | FK → novel_analyses |
| index | INTEGER | 序号 |
| title | VARCHAR(256) | 标题 |
| description | TEXT | 描述 |
| highlight_type | VARCHAR(64) | 类型 |
| scene_description | TEXT | 场景描述 |
| emotional_impact | TEXT | 情感影响 |

### 4.4 import_logs - 导入日志表

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER | 主键 |
| analysis_id | INTEGER | FK → novel_analyses |
| import_time | DATETIME | 导入时间 |
| source_json_path | VARCHAR(512) | 源JSON路径 |
| import_result | VARCHAR(32) | success/failed |
| error_message | TEXT | 错误信息 |
| phase_data | TEXT | 各阶段原始JSON |

### 4.5 generation_tasks - 生成任务表

| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER | 主键 |
| analysis_id | INTEGER | FK → novel_analyses |
| task_type | VARCHAR(32) | character/scene/shot |
| target_id | INTEGER | 目标记录ID |
| status | VARCHAR(32) | pending/running/completed/failed |
| started_at | DATETIME | 开始时间 |
| completed_at | DATETIME | 完成时间 |
| error_message | TEXT | 错误信息 |

---

## 五、状态流转

### 5.1 图片生成状态 (image_status)

```
┌────────────┐      ┌─────────────┐      ┌─────────────┐
│  pending   │ ───▶ │ generating  │ ───▶ │  completed  │
│  (待处理)   │      │  (生成中)    │      │  (已完成)    │
└────────────┘      └─────────────┘      └─────────────┘
                           │
                           ▼
                    ┌─────────────┐
                    │   failed    │ ──▶ retry ──▶ pending
                    │   (失败)    │
                    └─────────────┘
```

### 5.2 导入状态 (import_status)

```
pending → importing → imported (成功) / failed (失败)
```

---

## 六、防重复导入机制

### 三重保障

1. **analysis_id (UNIQUE)**
   - 来源: 推理过程中生成的执行ID (UUID)
   - 作用: 确保同一次推理只能导入一次

2. **content_hash (UNIQUE)**
   - 来源: 小说内容的 SHA256 哈希值
   - 作用: 防止完全相同的小说内容多次分析后重复导入

3. **import_status 状态检查**
   - 导入前检查记录是否存在
   - 状态流转: pending → importing → imported/failed

---

## 七、代码文件位置

| 文件 | 说明 |
|------|------|
| `backend/models/analysis_db.py` | 核心分析表 ORM 模型 |
| `backend/models/asset_db.py` | 素材相关表 ORM 模型 |
| `backend/models/schemas.py` | Pydantic 数据模型（请求/响应） |
| `backend/models/types.py` | 枚举类型定义 |
| `backend/models/requests.py` | 请求模型 |
| `backend/models/responses.py` | 响应模型 |
| `agents/db_agent.py` | 数据库 Agent 工具 |
| `docs/novel_analysis_sqlite_design.md` | 原始设计文档 |
| `docs/deepagent_database_manager_design.md` | Agent 管理器设计 |

---

## 八、常用查询示例

### 8.1 查询待绘画角色

```sql
SELECT * FROM characters 
WHERE analysis_id = ? AND image_status = 'pending';
```

### 8.2 查询分镜及其镜头

```sql
SELECT shots.*, scenes.scene_name
FROM storyboard_shots shots
JOIN storyboard_scenes scenes ON shots.storyboard_scene_id = scenes.id
WHERE scenes.analysis_id = ?
ORDER BY scenes.scene_id, shots.shot_number;
```

### 8.3 查询角色出场分布

```sql
SELECT 
    c.name,
    c.character_type,
    COUNT(sc.id) as appearance_count
FROM characters c
LEFT JOIN shot_characters sc ON c.name = sc.character_name
WHERE c.analysis_id = ?
GROUP BY c.id
ORDER BY appearance_count DESC;
```

### 8.4 查询素材统计

```sql
SELECT 
    asset_type,
    asset_subtype,
    status,
    COUNT(*) as count
FROM assets
WHERE analysis_id = ?
GROUP BY asset_type, asset_subtype, status;
```

---

## 九、数据库管理

### 9.1 使用 DB Agent

```bash
# 交互模式
python -m agents.db_agent -i

# 单次查询
python -m agents.db_agent -q "数据库有哪些表"

# 测试工具
python -m agents.db_agent --test
```

### 9.2 获取数据库会话

```python
from backend.models.analysis_db import get_database, get_db_session

# 获取数据库实例
db = get_database()
session = db.get_session()

# 或使用依赖注入（FastAPI）
from fastapi import Depends
def my_endpoint(session: Session = Depends(get_db_session)):
    ...
```

---

## 十、扩展计划

- [ ] 添加查询结果缓存
- [ ] 支持导出数据为 CSV/Excel
- [ ] 添加操作审计日志
- [ ] 支持多数据库（PostgreSQL、MySQL）
- [ ] 添加向量搜索能力（语义查询小说内容）

