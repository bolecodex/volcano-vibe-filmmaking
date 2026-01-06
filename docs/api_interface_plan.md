# 📋 API 接口规划文档

> 基于后端 `project_db.py` 数据库设计和 `db_tools` 工具函数的完整 API 接口规划
> 
> 创建日期：2026-01-05
> 
> 规范参考：`docs/api_development_rules.md`

---

## 📐 设计原则

1. **统一调用规范**：所有 API 接口的数据库操作必须通过 `backend/db_tools/` 中的工具函数执行
2. **API 层职责**：仅做参数校验、上下文设置、调用工具、格式化响应
3. **项目上下文**：需要项目上下文的操作先调用 `set_project_context(project_id)`
4. **响应格式**：工具返回 JSON 字符串，API 层解析后返回标准响应

---

## ✅ 已实现的模块

| 模块 | 路由前缀 | 文件 | 状态 |
|------|---------|------|------|
| 项目管理 | `/projects` | `backend/api/projects.py` | ✅ 已实现 |
| LLM 设置 | `/llm/settings` | `backend/api/llm_settings.py` | ✅ 已实现 |
| 公共资源库 | `/public-library` | `backend/api/public_library.py` | ✅ 已实现 |

---

## 📦 待实现的模块

### 1. 任务管理 `/tasks`

> 用于小说分析等异步任务的状态查询和进度订阅
> 
> 文件：`backend/api/tasks.py`

| 路由 | 方法 | 前端调用 | 说明 |
|------|------|---------|------|
| `/tasks/{task_id}` | GET | `getTaskStatus()` | 获取任务状态 |
| `/tasks` | GET | `getTasksList()` | 获取任务列表 |
| `/tasks/running/{task_type}` | GET | `getRunningTask()` | 获取指定类型运行中的任务 |
| `/tasks/{task_id}/cancel` | POST | `cancelTask()` | 取消任务 |
| `/tasks/{task_id}/stream` | GET (SSE) | `subscribeTaskProgress()` | 订阅任务进度（Server-Sent Events）|

**实现说明：**
- 需要实现任务管理器（Task Manager）来管理后台任务
- SSE 接口需要使用 `StreamingResponse`
- 任务状态：`pending` / `running` / `completed` / `failed` / `cancelled`

---

### 2. 小说分析 `/novel-analyzer` ✅ 已实现

> 核心功能：小说文本分析、实体提取、分镜生成
> 
> 文件：`backend/api/novel_analyzer.py`
> 
> Agent：`agents/novel_analyzer/` (NovelAnalyzerOrchestrator)

| 路由 | 方法 | 前端调用 | 说明 | 状态 |
|------|------|---------|------|------|
| `/novel-analyzer/run/stream` | POST (SSE) | `runNovelAnalysisStream()` | 流式运行分析 | ✅ |

**SSE 事件类型：**

```typescript
// 阶段开始
{ type: "phase_start", data: { phase: string, message: string } }

// 进度更新
{ type: "progress", data: { phase: string, message: string, progress: number } }

// 日志消息
{ type: "log", data: { message: string } }

// 阶段完成（包含结果数据）
{ type: "phase_complete", data: { phase: string, result: object } }

// 前端刷新通知（数据库已更新）
{ type: "refresh", data: { scope: "project_meta" | "entities" | "scenes", message: string } }

// LLM 流式 token
{ type: "token", data: { token: string } }

// 分析完成
{ type: "complete", data: { ...完整结果 } }

// 错误
{ type: "error", data: { error: string } }
```

**前端使用示例：**

```typescript
const response = await fetch('/api/novel-analyzer/run/stream', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ project_id: 'xxx-xxx-xxx', save_to_db: true })
});

const reader = response.body.getReader();
const decoder = new TextDecoder();

while (true) {
  const { done, value } = await reader.read();
  if (done) break;
  
  const text = decoder.decode(value);
  const lines = text.split('\n\n');
  
  for (const line of lines) {
    if (line.startsWith('data: ')) {
      const data = JSON.parse(line.slice(6));
      
      switch (data.type) {
        case 'progress':
          updateProgressBar(data.data.progress);
          break;
        case 'refresh':
          // 刷新对应的数据
          if (data.data.scope === 'entities') {
            refetchCharacters();
            refetchItems();
          }
          break;
        case 'complete':
          handleComplete(data.data);
          break;
        case 'error':
          handleError(data.data.error);
          break;
      }
    }
  }
}
```

**实现说明：**
- 分析任务通过 SSE 流式返回进度和结果
- 集成 `agents/novel_analyzer/NovelAnalyzerOrchestrator`
- `refresh` 事件告知前端何时刷新界面数据

---

### 3. 角色管理 `/characters`

> 对应表：`project_characters`
> 
> db_tools：`CHARACTER_TOOLS`
> 
> 文件：`backend/api/characters.py`

| 路由 | 方法 | 对应 db_tools | 说明 |
|------|------|--------------|------|
| `/projects/{project_id}/characters` | POST | `create_character` | 创建角色 |
| `/projects/{project_id}/characters` | GET | `query_characters` | 查询角色列表 |
| `/projects/{project_id}/characters/count` | GET | `count_characters` | 统计角色数量 |
| `/characters/{character_id}` | GET | `get_character` | 获取角色详情 |
| `/characters/{character_id}` | PUT | `update_character` | 更新角色信息 |
| `/characters/{character_id}` | DELETE | `delete_character` | 删除角色 |
| `/characters/{character_id}/alias` | POST | `add_character_alias` | 添加别名 |
| `/characters/{character_id}/voice` | PUT | `set_character_voice` | 设置语音信息 |
| `/characters/import/{public_character_id}` | POST | `import_from_public_character` | 从公共库导入 |
| `/characters/{character_id}/publish` | POST | `publish_character_to_public` | 发布到公共库 |

**Pydantic 模型示例：**

```python
class CreateCharacterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    gender: str = Field("未知")
    age: str = Field("")
    role_type: str = Field("minor")  # protagonist/supporting/minor/extra
    personality: str = Field("")
    appearance: str = Field("")
    background: str = Field("")
    abilities: str = Field("")
    prompt: str = Field("")
```

---

### 4. 场景管理 `/scenes`

> 对应表：`project_scenes`
> 
> db_tools：`SCENE_TOOLS`
> 
> 文件：`backend/api/scenes.py`

| 路由 | 方法 | 对应 db_tools | 说明 |
|------|------|--------------|------|
| `/projects/{project_id}/scenes` | POST | `create_scene` | 创建场景 |
| `/projects/{project_id}/scenes` | GET | `query_scenes` | 查询场景列表 |
| `/projects/{project_id}/scenes/reorder` | POST | `reorder_scenes` | 重排场景顺序 |
| `/scenes/{scene_id}` | GET | `get_scene` | 获取场景详情（含分镜列表）|
| `/scenes/{scene_id}` | PUT | `update_scene` | 更新场景信息 |
| `/scenes/{scene_id}` | DELETE | `delete_scene` | 删除场景（级联删除分镜）|
| `/scenes/import/{public_scene_id}` | POST | `import_from_public_scene` | 从公共库导入 |
| `/scenes/{scene_id}/publish` | POST | `publish_scene_to_public` | 发布到公共库 |

**Pydantic 模型示例：**

```python
class CreateSceneRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=256)
    scene_number: int = Field(0)  # 0 表示自动分配
    location: str = Field("")
    time_period: str = Field("")
    time_of_day: str = Field("")  # dawn/morning/noon/afternoon/dusk/night
    weather: str = Field("")
    atmosphere: str = Field("")
    description: str = Field("")
    prompt: str = Field("")
```

---

### 5. 分镜管理 `/shots`

> 对应表：`project_shots`
> 
> db_tools：`SHOT_TOOLS`
> 
> 文件：`backend/api/shots.py`

| 路由 | 方法 | 对应 db_tools | 说明 |
|------|------|--------------|------|
| `/scenes/{scene_id}/shots` | POST | `create_shot` | 创建分镜 |
| `/scenes/{scene_id}/shots` | GET | `query_shots` | 查询分镜列表 |
| `/scenes/{scene_id}/shots/batch` | POST | `batch_create_shots` | 批量创建分镜 |
| `/scenes/{scene_id}/shots/reorder` | POST | `reorder_shots` | 重排分镜顺序 |
| `/scenes/{scene_id}/shots/insert` | POST | `insert_shot_after` | 在指定位置插入分镜 |
| `/shots/{shot_id}` | GET | `get_shot` | 获取分镜详情 |
| `/shots/{shot_id}` | PUT | `update_shot` | 更新分镜信息 |
| `/shots/{shot_id}` | DELETE | `delete_shot` | 删除分镜 |
| `/shots/{shot_id}/dialogue` | PUT | `set_shot_dialogue` | 设置分镜台词 |
| `/shots/{shot_id}/audio` | PUT | `set_shot_audio_hints` | 设置音效/BGM 提示 |

**Pydantic 模型示例：**

```python
class CreateShotRequest(BaseModel):
    shot_type: str = Field("medium")  # extreme_wide/wide/full/medium/close_up/...
    camera_angle: str = Field("eye_level")  # eye_level/high_angle/low_angle/...
    camera_movement: str = Field("static")  # static/pan/tilt/zoom_in/zoom_out/...
    composition: str = Field("")
    action_description: str = Field("")
    dialogue: str = Field("")
    dialogue_speaker: str = Field("")
    dialogue_type: str = Field("dialogue")  # narration/inner/dialogue
    image_prompt: str = Field("")
    video_prompt: str = Field("")
    duration_seconds: float = Field(3.0)
    position: Optional[int] = None  # 插入位置，None 表示追加到末尾
```

---

### 6. 关联管理 `/relations`

> 对应表：`project_shot_characters`, `project_shot_props`, `project_scene_characters`, `project_character_relations`
> 
> db_tools：`RELATION_TOOLS`
> 
> 文件：`backend/api/relations.py`

#### 分镜-角色关联

| 路由 | 方法 | 对应 db_tools | 说明 |
|------|------|--------------|------|
| `/shots/{shot_id}/characters` | POST | `add_shot_character` | 添加分镜角色 |
| `/shots/{shot_id}/characters/{character_id}` | DELETE | `remove_shot_character` | 移除分镜角色 |

#### 分镜-道具关联

| 路由 | 方法 | 对应 db_tools | 说明 |
|------|------|--------------|------|
| `/shots/{shot_id}/props` | POST | `add_shot_prop` | 添加分镜道具 |
| `/shots/{shot_id}/props/{prop_id}` | DELETE | `remove_shot_prop` | 移除分镜道具 |

#### 场景-角色关联

| 路由 | 方法 | 对应 db_tools | 说明 |
|------|------|--------------|------|
| `/scenes/{scene_id}/characters` | POST | `add_scene_character` | 添加场景角色 |
| `/scenes/{scene_id}/characters/{character_id}` | DELETE | `remove_scene_character` | 移除场景角色 |

#### 角色关系

| 路由 | 方法 | 对应 db_tools | 说明 |
|------|------|--------------|------|
| `/projects/{project_id}/character-relations` | POST | `add_character_relation` | 添加角色关系 |
| `/projects/{project_id}/character-relations` | GET | `query_character_relations` | 查询角色关系 |
| `/character-relations/{id}` | DELETE | `delete_character_relation` | 删除角色关系 |

---

### 7. 素材管理 `/assets`

> 对应表：`project_assets`
> 
> db_tools：`ASSET_TOOLS`
> 
> 文件：`backend/api/assets.py`

#### 基础 CRUD

| 路由 | 方法 | 对应 db_tools | 说明 |
|------|------|--------------|------|
| `/assets` | POST | `create_asset` | 创建素材记录 |
| `/assets` | GET | `query_assets` | 查询素材列表 |
| `/assets/pending` | GET | `get_pending_assets` | 获取待生成素材 |
| `/assets/stats` | GET | `get_asset_stats` | 获取素材统计 |
| `/assets/{asset_id}` | GET | `get_asset` | 获取素材详情 |
| `/assets/{asset_id}` | PUT | `update_asset` | 更新素材信息 |
| `/assets/{asset_id}` | DELETE | `delete_asset` | 删除素材 |
| `/assets/{asset_id}/status` | PUT | `set_asset_status` | 更新素材状态（生成完成后）|

#### 版本管理

| 路由 | 方法 | 对应 db_tools | 说明 |
|------|------|--------------|------|
| `/assets/{asset_id}/version` | POST | `create_asset_version` | 创建新版本 |
| `/assets/{asset_id}/rollback` | POST | `rollback_asset_version` | 回滚到历史版本 |
| `/assets/versions` | GET | `get_asset_versions` | 获取版本历史 |

#### 实体素材查询

| 路由 | 方法 | 对应 db_tools | 说明 |
|------|------|--------------|------|
| `/assets/characters/{character_id}` | GET | `get_entity_assets` | 获取角色素材 |
| `/assets/scenes/{scene_id}` | GET | `get_entity_assets` | 获取场景素材 |
| `/assets/shots/{shot_id}` | GET | `get_entity_assets` | 获取分镜素材 |

#### 图片生成

| 路由 | 方法 | 前端调用 | 说明 |
|------|------|---------|------|
| `/assets/images/character` | POST | `generateCharacterImage()` | 生成角色图片 |
| `/assets/images/scene` | POST | `generateSceneImage()` | 生成场景图片 |
| `/assets/images/shot` | POST | `generateShotImage()` | 生成分镜图片 |
| `/assets/images/characters/batch` | POST | `batchGenerateCharacterImages()` | 批量生成角色图片（异步任务）|
| `/assets/images/scenes/batch` | POST | `batchGenerateSceneImages()` | 批量生成场景图片（异步任务）|
| `/assets/images/shots/batch` | POST | `batchGenerateShotImages()` | 批量生成分镜图片（异步任务）|

**实现说明：**
- 单张图片生成为同步接口，超时时间 3 分钟
- 批量生成为异步任务接口，返回 task_id，通过 SSE 订阅进度
- 需要集成 `agents/image_tools.py` 中的图片生成工具

---

### 8. 风格管理 `/styles`

> 对应表：`style_anchors`, `style_templates`
> 
> db_tools：`STYLE_TOOLS`
> 
> 文件：`backend/api/styles.py`

#### 项目风格锚点

| 路由 | 方法 | 对应 db_tools | 说明 |
|------|------|--------------|------|
| `/projects/{project_id}/style` | GET | `get_style_anchor` | 获取项目风格锚点 |
| `/projects/{project_id}/style` | PUT | `update_style_anchor` | 更新风格锚点 |
| `/projects/{project_id}/style/apply` | POST | `apply_style_template` | 应用风格模版 |

#### 风格模版

| 路由 | 方法 | 对应 db_tools | 说明 |
|------|------|--------------|------|
| `/style-templates` | GET | `list_style_templates` | 列出风格模版 |
| `/style-templates` | POST | `create_style_template` | 创建风格模版 |
| `/style-templates/{template_id}` | GET | `get_style_template` | 获取模版详情 |

---

### 9. 小说项目助手 `/novel-project`

> 用于 AI 对话助手功能
> 
> 文件：`backend/api/novel_project.py`

| 路由 | 方法 | 前端调用 | 说明 |
|------|------|---------|------|
| `/novel-project/sessions` | POST | `createNovelProjectSession()` | 创建会话 |
| `/novel-project/chat` | POST | `chatWithNovelProject()` | 对话（非流式）|
| `/novel-project/chat/stream` | POST | `streamChatWithNovelProject()` | 对话（流式 SSE）|
| `/novel-project/sessions/{session_id}` | DELETE | `deleteNovelProjectSession()` | 删除会话 |
| `/novel-project/sessions/{session_id}/new` | POST | `newNovelProjectConversation()` | 开始新对话（清空历史）|

**实现说明：**
- 需要集成 `agents/novel_project_agent/` 下的 Agent
- 流式接口使用 SSE (Server-Sent Events)
- 会话管理需要在内存或 Redis 中维护

---

## 📊 实现优先级

按照业务流程和前端依赖，建议按以下优先级实现：

| 优先级 | 模块 | 原因 | 工作量评估 |
|-------|------|------|-----------|
| **P0** | 任务管理 | 小说分析等异步操作依赖 | 中 |
| **P0** | 小说分析 | 核心功能入口 | 大 |
| **P1** | 角色管理 | 实体管理基础，已有 db_tools | 小 |
| **P1** | 场景管理 | 实体管理基础，已有 db_tools | 小 |
| **P1** | 分镜管理 | 分镜编辑依赖，已有 db_tools | 小 |
| **P2** | 素材管理 | 图片生成依赖 | 大 |
| **P2** | 关联管理 | 分镜内容编辑依赖，已有 db_tools | 小 |
| **P3** | 风格管理 | 画风设置，已有 db_tools | 小 |
| **P3** | 小说项目助手 | AI 对话增强 | 中 |

---

## 📁 后端文件结构

```
backend/
├── api/
│   ├── __init__.py              # 路由注册
│   ├── projects.py              # ✅ 已实现
│   ├── llm_settings.py          # ✅ 已实现
│   ├── public_library.py        # ✅ 已实现
│   ├── tasks.py                 # 待实现：任务管理
│   ├── novel_analyzer.py        # 待实现：小说分析
│   ├── characters.py            # 待实现：角色管理
│   ├── scenes.py                # 待实现：场景管理
│   ├── shots.py                 # 待实现：分镜管理
│   ├── relations.py             # 待实现：关联管理
│   ├── assets.py                # 待实现：素材管理
│   ├── styles.py                # 待实现：风格管理
│   └── novel_project.py         # 待实现：小说项目助手
├── db_tools/
│   ├── __init__.py              # 工具导出
│   ├── base_tools.py            # 基础工具和上下文
│   ├── project_tools.py         # ✅ 项目管理工具
│   ├── character_tools.py       # ✅ 角色管理工具
│   ├── scene_tools.py           # ✅ 场景管理工具
│   ├── shot_tools.py            # ✅ 分镜管理工具
│   ├── relation_tools.py        # ✅ 关联管理工具
│   ├── asset_tools.py           # ✅ 素材管理工具
│   ├── style_tools.py           # ✅ 风格管理工具
│   ├── prop_tools.py            # ✅ 道具管理工具
│   └── public_library_tools.py  # ✅ 公共库工具
├── models/
│   └── project_db.py            # ✅ 数据库模型
└── services/
    └── task_manager.py          # 待实现：任务管理器
```

---

## 🔄 前端 API 调整说明

前端 `frontend/src/services/api.ts` 中部分路由需要与后端统一，主要变化：

### 1. 基于 analysis_id 的路由 → 基于 project_id

旧的设计基于 `analysis_id`（分析任务 ID），新设计统一使用 `project_id`（项目 UUID）：

```typescript
// 旧
/analysis/{analysisId}/characters
/analysis/{analysisId}/storyboard

// 新
/projects/{projectId}/characters
/projects/{projectId}/scenes
/scenes/{sceneId}/shots
```

### 2. 素材路由统一到 /assets

```typescript
// 旧
/analysis/{id}/characters/{id}/image-history

// 新
/assets/characters/{id}
/assets/{assetId}/versions
```

### 3. 分镜路由规范化

```typescript
// 旧
/analysis/{id}/storyboard
/analysis/{id}/shots/{shotId}

// 新
/projects/{id}/scenes           // 获取场景列表
/scenes/{sceneId}/shots         // 获取分镜列表
/shots/{shotId}                 // 分镜操作
```

---

## 📝 实现示例

以角色管理为例，展示标准的实现模式：

```python
# backend/api/characters.py

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional

from backend.db_tools.character_tools import (
    create_character as db_create_character,
    get_character as db_get_character,
    update_character as db_update_character,
    query_characters as db_query_characters,
)
from backend.db_tools.base_tools import set_project_context

router = APIRouter()


class CreateCharacterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    gender: str = Field("未知")
    role_type: str = Field("minor")
    # ... 其他字段


class CharacterResponse(BaseModel):
    success: bool
    message: str
    character_id: Optional[int] = None


@router.post("", response_model=CharacterResponse)
async def create_character(project_id: str, request: CreateCharacterRequest):
    """创建角色"""
    try:
        # 1. 设置项目上下文
        set_project_context(project_id)
        
        # 2. 调用 db_tools
        result = db_create_character.invoke({
            "name": request.name,
            "gender": request.gender,
            "role_type": request.role_type,
            # ...
        })
        
        # 3. 解析结果并返回
        if result.startswith("✅"):
            return CharacterResponse(success=True, message=result)
        else:
            return CharacterResponse(success=False, message=result)
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

---

## 📚 相关文档

- [API 开发规范](./api_development_rules.md) - 详细的开发规范和示例
- [数据库结构概览](./database_structure_overview.md) - 数据库表设计说明
- [数据库重构提案](./database_refactor_proposal.md) - 数据库设计文档

