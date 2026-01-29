# 📊 数据模型与接口规范

> MCP 服务所使用的数据模型定义和接口规范

## 目录

- [1. 核心数据模型](#1-核心数据模型)
- [2. 枚举类型](#2-枚举类型)
- [3. 接口响应规范](#3-接口响应规范)
- [4. 错误处理规范](#4-错误处理规范)
- [5. 数据库表结构](#5-数据库表结构)

---

## 1. 核心数据模型

### 1.1 Project (项目)

```typescript
interface Project {
  id: number;                    // 数据库主键
  project_id: string;            // UUID，对外唯一标识
  name: string;                  // 项目名称
  description?: string;          // 项目描述
  source_content?: string;       // 小说原文
  screenplay?: string;           // 改编剧本 (Markdown)
  style_anchor?: string;         // 风格锚点
  created_at: string;            // 创建时间 (ISO 8601)
  updated_at: string;            // 更新时间 (ISO 8601)
}
```

### 1.2 Character (角色)

```typescript
interface Character {
  id: number;                    // 数据库主键
  project_id: string;            // 所属项目 UUID
  name: string;                  // 角色名称
  gender?: 'male' | 'female' | 'unknown';
  age?: string;                  // 年龄描述
  role_type?: 'protagonist' | 'supporting' | 'minor' | 'extra';
  personality?: string;          // 性格特点
  appearance?: string;           // 外貌描述
  background?: string;           // 背景故事
  abilities?: string;            // 能力/技能
  prompt?: string;               // 绘画提示词
  voice_id?: string;             // 语音 ID
  
  // 关联数据
  aliases?: string[];            // 别名列表
  image_url?: string;            // 角色图片 URL
  
  created_at: string;
  updated_at: string;
}
```

### 1.3 Scene (场景)

```typescript
interface Scene {
  id: number;                    // 数据库主键
  project_id: string;            // 所属项目 UUID
  scene_number: number;          // 场景序号
  name: string;                  // 场景名称
  location?: string;             // 地点
  time_period?: string;          // 时代背景
  time_of_day?: 'dawn' | 'morning' | 'noon' | 'afternoon' | 'dusk' | 'night';
  weather?: string;              // 天气
  atmosphere?: string;           // 氛围描述
  description?: string;          // 详细描述
  source_text?: string;          // 对应的剧本片段
  prompt?: string;               // 绘画提示词
  
  // 关联数据
  shots_count?: number;          // 分镜数量
  characters?: CharacterBrief[]; // 出场角色
  camera_angles?: SceneCameraAngle[]; // 镜头角度
  image_url?: string;            // 场景图片 URL
  
  created_at: string;
  updated_at: string;
}
```

### 1.4 Shot (分镜)

```typescript
interface Shot {
  id: number;                    // 数据库主键
  scene_id: number;              // 所属场景 ID
  shot_number: number;           // 分镜序号
  
  // 镜头设计
  shot_type?: ShotType;          // 景别
  camera_angle?: CameraAngle;    // 相机角度
  camera_movement?: CameraMovement; // 相机运动
  
  // 内容
  action_description?: string;   // 动作描述
  dialogue?: string;             // 台词内容
  dialogue_speaker?: string;     // 说话角色
  dialogue_type?: 'dialogue' | 'os' | 'vo' | 'narration';
  
  // 时间
  duration_seconds?: number;     // 时长(秒)
  
  // 提示词
  image_prompt?: string;         // 图片提示词 (必填)
  video_prompt?: string;         // 视频提示词 (必填)
  
  // 关联数据
  characters?: ShotCharacter[];  // 出镜角色
  props?: ShotProp[];            // 出镜道具
  image_url?: string;            // 分镜图片 URL
  
  created_at: string;
  updated_at: string;
}
```

### 1.5 ShotCharacter (分镜角色关联)

```typescript
interface ShotCharacter {
  shot_id: number;
  character_id: number;
  character_name: string;
  position_hint?: 'left' | 'center' | 'right' | 'background';
  action?: string;               // 动作描述
  expression?: string;           // 表情描述
  is_main_focus?: boolean;       // 是否为主焦点
}
```

### 1.6 Prop (道具)

```typescript
interface Prop {
  id: number;
  project_id: string;
  name: string;
  prop_type?: 'weapon' | 'tool' | 'accessory' | 'vehicle' | 'furniture' | 'other';
  description?: string;
  appearance?: string;
  prompt?: string;
  owner_id?: number;             // 持有角色 ID
  image_url?: string;
  created_at: string;
  updated_at: string;
}
```

### 1.7 SceneCameraAngle (场景镜头角度)

```typescript
interface SceneCameraAngle {
  id: number;
  scene_id: number;
  angle_index: number;           // 角度序号 (0 为主视角)
  angle_name: string;            // 角度名称
  shot_type?: ShotType;          // 景别
  camera_position?: string;      // 机位方位
  camera_height?: string;        // 机位高度
  focal_length?: string;         // 焦段
  shooting_distance?: string;    // 拍摄距离
  depth_of_field?: string;       // 景深描述
  focus_point?: string;          // 对焦点
  camera_angle_sentence?: string; // 镜头角度句
  composition_description?: string; // 构图描述
  prompt?: string;               // 绘图提示词
  image_url?: string;
}
```

### 1.8 CharacterRelation (角色关系)

```typescript
interface CharacterRelation {
  from_character_id: number;
  to_character_id: number;
  relation_type: RelationType;
  description?: string;
  strength?: number;             // 关系强度 1-5
}
```

---

## 2. 枚举类型

### 2.1 ShotType (景别)

```typescript
type ShotType = 
  | 'extreme_wide'   // 远景
  | 'wide'           // 全景
  | 'full'           // 全身
  | 'medium'         // 中景
  | 'close_up'       // 特写
  | 'extreme_close'  // 极特写
  | 'insert'         // 插入镜头
  | 'pov';           // 主观镜头
```

### 2.2 CameraAngle (相机角度)

```typescript
type CameraAngle = 
  | 'eye_level'      // 平视
  | 'high_angle'     // 俯拍
  | 'low_angle'      // 仰拍
  | 'dutch_angle'    // 倾斜
  | 'bird_eye'       // 鸟瞰
  | 'worm_eye';      // 虫视
```

### 2.3 CameraMovement (相机运动)

```typescript
type CameraMovement = 
  | 'static'         // 静止
  | 'pan'            // 水平摇
  | 'tilt'           // 垂直摇
  | 'zoom_in'        // 推
  | 'zoom_out'       // 拉
  | 'dolly'          // 推轨
  | 'tracking'       // 跟拍
  | 'crane'          // 升降
  | 'handheld';      // 手持
```

### 2.4 RoleType (角色类型)

```typescript
type RoleType = 
  | 'protagonist'    // 主角
  | 'supporting'     // 配角
  | 'minor'          // 次要角色
  | 'extra';         // 龙套
```

### 2.5 RelationType (关系类型)

```typescript
type RelationType = 
  | 'family'         // 家人
  | 'friend'         // 朋友
  | 'lover'          // 恋人
  | 'rival'          // 对手
  | 'enemy'          // 敌人
  | 'mentor'         // 师父
  | 'student'        // 徒弟
  | 'colleague'      // 同事
  | 'other';         // 其他
```

### 2.6 TimeOfDay (时间段)

```typescript
type TimeOfDay = 
  | 'dawn'           // 黎明
  | 'morning'        // 上午
  | 'noon'           // 中午
  | 'afternoon'      // 下午
  | 'dusk'           // 黄昏
  | 'night';         // 夜晚
```

### 2.7 PropType (道具类型)

```typescript
type PropType = 
  | 'weapon'         // 武器
  | 'tool'           // 工具
  | 'accessory'      // 配饰
  | 'vehicle'        // 载具
  | 'furniture'      // 家具
  | 'other';         // 其他
```

---

## 3. 接口响应规范

### 3.1 成功响应

**单个实体:**

```json
{
  "success": true,
  "data": {
    "id": 48,
    "name": "张大爷",
    "...": "..."
  }
}
```

**列表:**

```json
{
  "success": true,
  "total": 12,
  "data": [
    { "id": 48, "name": "张大爷" },
    { "id": 49, "name": "小明" }
  ]
}
```

**创建操作:**

```json
{
  "success": true,
  "message": "角色创建成功",
  "data": {
    "id": 50,
    "name": "新角色"
  }
}
```

**更新操作:**

```json
{
  "success": true,
  "message": "角色更新成功",
  "data": {
    "id": 48,
    "name": "张大爷",
    "updated_fields": ["appearance", "prompt"]
  }
}
```

**删除操作:**

```json
{
  "success": true,
  "message": "角色已删除",
  "deleted_id": 48
}
```

### 3.2 错误响应

```json
{
  "success": false,
  "error": {
    "code": "NOT_FOUND",
    "message": "角色不存在: ID=999"
  }
}
```

### 3.3 异步任务响应

```json
{
  "success": true,
  "task_id": "task_abc123",
  "status": "pending",
  "message": "图片生成任务已提交",
  "estimated_time": 30
}
```

---

## 4. 错误处理规范

### 4.1 错误代码

| 代码 | HTTP 状态 | 说明 |
|------|-----------|------|
| `INVALID_PARAMS` | 400 | 参数无效 |
| `MISSING_REQUIRED` | 400 | 缺少必填参数 |
| `NOT_FOUND` | 404 | 资源不存在 |
| `CONFLICT` | 409 | 资源冲突 |
| `DELETE_FAILED` | 409 | 删除失败（有关联数据） |
| `UNAUTHORIZED` | 401 | 未授权 |
| `FORBIDDEN` | 403 | 禁止访问 |
| `INTERNAL_ERROR` | 500 | 服务器内部错误 |
| `EXTERNAL_API_ERROR` | 502 | 外部 API 调用失败 |

### 4.2 错误响应格式

```typescript
interface ErrorResponse {
  success: false;
  error: {
    code: string;           // 错误代码
    message: string;        // 人类可读的错误信息
    details?: string;       // 详细信息（可选）
    field?: string;         // 相关字段（参数验证错误）
  };
}
```

### 4.3 常见错误示例

**参数无效:**

```json
{
  "success": false,
  "error": {
    "code": "INVALID_PARAMS",
    "message": "无效的角色类型",
    "field": "role_type",
    "details": "允许的值: protagonist, supporting, minor, extra"
  }
}
```

**资源不存在:**

```json
{
  "success": false,
  "error": {
    "code": "NOT_FOUND",
    "message": "角色不存在",
    "details": "character_id=999"
  }
}
```

**删除冲突:**

```json
{
  "success": false,
  "error": {
    "code": "DELETE_FAILED",
    "message": "无法删除场景",
    "details": "场景下有 8 个分镜，请先删除或移动分镜"
  }
}
```

---

## 5. 数据库表结构

### 5.1 ER 图

```
┌─────────────┐       ┌─────────────┐       ┌─────────────┐
│   Project   │───────│  Character  │───────│ CharRelation│
│             │  1:N  │             │  N:M  │             │
└─────────────┘       └─────────────┘       └─────────────┘
      │                     │
      │ 1:N                 │ N:M
      ▼                     ▼
┌─────────────┐       ┌─────────────┐
│    Scene    │───────│ShotCharacter│
│             │       │             │
└─────────────┘       └─────────────┘
      │                     │
      │ 1:N                 │
      ▼                     │
┌─────────────┐             │
│    Shot     │─────────────┘
│             │
└─────────────┘
      │
      │ N:M
      ▼
┌─────────────┐
│  ShotProp   │
│             │
└─────────────┘
      │
      │ N:1
      ▼
┌─────────────┐
│    Prop     │
│             │
└─────────────┘
```

### 5.2 主要表

**projects:**

```sql
CREATE TABLE projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT UNIQUE NOT NULL,      -- UUID
    name TEXT NOT NULL,
    description TEXT,
    source_content TEXT,                   -- 小说原文
    screenplay TEXT,                       -- 剧本
    style_anchor TEXT,                     -- 风格锚点
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**characters:**

```sql
CREATE TABLE characters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    name TEXT NOT NULL,
    gender TEXT,
    age TEXT,
    role_type TEXT,
    personality TEXT,
    appearance TEXT,
    background TEXT,
    abilities TEXT,
    prompt TEXT,
    voice_id TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(project_id)
);
```

**scenes:**

```sql
CREATE TABLE scenes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    scene_number INTEGER NOT NULL,
    name TEXT NOT NULL,
    location TEXT,
    time_period TEXT,
    time_of_day TEXT,
    weather TEXT,
    atmosphere TEXT,
    description TEXT,
    source_text TEXT,
    prompt TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(project_id)
);
```

**shots:**

```sql
CREATE TABLE shots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scene_id INTEGER NOT NULL,
    shot_number INTEGER NOT NULL,
    shot_type TEXT,
    camera_angle TEXT,
    camera_movement TEXT,
    action_description TEXT,
    dialogue TEXT,
    dialogue_speaker TEXT,
    dialogue_type TEXT,
    duration_seconds REAL,
    image_prompt TEXT,
    video_prompt TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (scene_id) REFERENCES scenes(id)
);
```

**shot_characters:**

```sql
CREATE TABLE shot_characters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    shot_id INTEGER NOT NULL,
    character_id INTEGER NOT NULL,
    position_hint TEXT,
    action TEXT,
    expression TEXT,
    is_main_focus BOOLEAN DEFAULT FALSE,
    FOREIGN KEY (shot_id) REFERENCES shots(id),
    FOREIGN KEY (character_id) REFERENCES characters(id),
    UNIQUE(shot_id, character_id)
);
```

**props:**

```sql
CREATE TABLE props (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    name TEXT NOT NULL,
    prop_type TEXT,
    description TEXT,
    appearance TEXT,
    prompt TEXT,
    owner_id INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(project_id),
    FOREIGN KEY (owner_id) REFERENCES characters(id)
);
```

**character_relations:**

```sql
CREATE TABLE character_relations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    from_character_id INTEGER NOT NULL,
    to_character_id INTEGER NOT NULL,
    relation_type TEXT NOT NULL,
    description TEXT,
    strength INTEGER DEFAULT 3,
    FOREIGN KEY (from_character_id) REFERENCES characters(id),
    FOREIGN KEY (to_character_id) REFERENCES characters(id),
    UNIQUE(from_character_id, to_character_id)
);
```

**scene_camera_angles:**

```sql
CREATE TABLE scene_camera_angles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scene_id INTEGER NOT NULL,
    angle_index INTEGER NOT NULL,
    angle_name TEXT NOT NULL,
    shot_type TEXT,
    camera_position TEXT,
    camera_height TEXT,
    focal_length TEXT,
    shooting_distance TEXT,
    depth_of_field TEXT,
    focus_point TEXT,
    camera_angle_sentence TEXT,
    composition_description TEXT,
    prompt TEXT,
    FOREIGN KEY (scene_id) REFERENCES scenes(id)
);
```

### 5.3 索引

```sql
-- 常用查询索引
CREATE INDEX idx_characters_project ON characters(project_id);
CREATE INDEX idx_scenes_project ON scenes(project_id);
CREATE INDEX idx_scenes_number ON scenes(project_id, scene_number);
CREATE INDEX idx_shots_scene ON shots(scene_id);
CREATE INDEX idx_shots_number ON shots(scene_id, shot_number);
CREATE INDEX idx_shot_characters_shot ON shot_characters(shot_id);
CREATE INDEX idx_shot_characters_char ON shot_characters(character_id);
CREATE INDEX idx_props_project ON props(project_id);
CREATE INDEX idx_props_owner ON props(owner_id);
```

---

## 附录

### A. 完整 TypeScript 类型定义

完整类型定义文件位于：`mcp-server/src/backend/types.ts`

### B. JSON Schema

用于验证 API 请求的 JSON Schema 位于：`mcp-server/schemas/`

### C. 数据迁移脚本

数据库迁移脚本位于：`migrations/`

---

*文档版本: 1.0.0*
*最后更新: 2026-01-27*
