# API 开发规则

## 📋 概述

本文档规定了 **FastAPI 接口与 db_tools 工具层** 的开发规范。所有 API 接口的数据库操作必须统一通过 `backend/db_tools/` 中的工具函数来执行，禁止在 API 层直接操作数据库。

---

## 🏗️ 架构原则

```
┌─────────────────────────────────────────────────────────────────┐
│                     Frontend (Electron/Web)                     │
└───────────────────────────────┬─────────────────────────────────┘
                                │ HTTP/REST
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   FastAPI 路由层 (backend/api/)                  │
│  - 接收请求、参数验证                                              │
│  - 调用 db_tools 工具                                            │
│  - 返回响应                                                       │
└───────────────────────────────┬─────────────────────────────────┘
                                │ tool.invoke({...})
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                工具层 (backend/db_tools/)                        │
│  - 封装所有数据库操作                                              │
│  - 基于 LangChain @tool 装饰器                                    │
│  - 供 API 和 AI Agent 共同调用                                    │
└───────────────────────────────┬─────────────────────────────────┘
                                │ SQLAlchemy ORM
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   数据库 (SQLite)                                │
└─────────────────────────────────────────────────────────────────┘
```

---

## ✅ 规范要求

### 1. API 层 **必须** 通过 db_tools 调用数据库

**✅ 正确写法：**

```python
# backend/api/projects.py
from backend.db_tools.project_tools import (
    create_project as db_create_project,
    get_project_info as db_get_project_info,
)

@router.post("", response_model=ProjectResponse)
async def create_project(request: CreateProjectRequest):
    # 通过工具调用
    result = db_create_project.invoke({
        "name": request.name,
        "description": request.description,
    })
    return parse_result(result)
```

**❌ 错误写法：**

```python
# backend/api/projects.py
from backend.models.project_db import Project, get_project_database

@router.post("", response_model=ProjectResponse)
async def create_project(request: CreateProjectRequest):
    # ❌ 禁止在 API 层直接操作数据库
    db = get_project_database()
    session = db.get_session()
    project = Project(name=request.name)
    session.add(project)
    session.commit()
```

### 2. 工具调用方式

使用 LangChain 工具的 `.invoke()` 方法：

```python
# 调用工具并传入参数字典
result = db_create_project.invoke({
    "name": "项目名称",
    "description": "项目描述",
})

# 解析 JSON 结果
result_data = json.loads(result)

if result_data.get("success"):
    # 处理成功
else:
    # 处理错误
```

### 3. 项目上下文管理

当操作需要当前项目上下文时，先设置上下文：

```python
from backend.db_tools.base_tools import set_project_context

@router.put("/{project_id}")
async def update_project(project_id: str, request: UpdateRequest):
    # 先设置项目上下文
    set_project_context(project_id)
    
    # 然后调用工具
    result = db_update_project.invoke({...})
```

---

## 📦 db_tools 工具分类

| 模块 | 说明 | 工具列表导出 |
|------|------|-------------|
| `project_tools.py` | 项目管理 | `PROJECT_TOOLS` |
| `character_tools.py` | 角色管理 | `CHARACTER_TOOLS` |
| `prop_tools.py` | 道具管理 | `PROP_TOOLS` |
| `scene_tools.py` | 场景管理 | `SCENE_TOOLS` |
| `shot_tools.py` | 分镜管理 | `SHOT_TOOLS` |
| `relation_tools.py` | 关联管理 | `RELATION_TOOLS` |
| `asset_tools.py` | 素材管理 | `ASSET_TOOLS` |
| `style_tools.py` | 风格管理 | `STYLE_TOOLS` |
| `public_library_tools.py` | 公共库管理 | `PUBLIC_LIBRARY_TOOLS` |

---

## 🔧 添加新工具的步骤

### 步骤 1：在对应的工具模块中添加函数

```python
# backend/db_tools/character_tools.py

from langchain_core.tools import tool
from .base_tools import (
    get_db_session, 
    get_current_db_id,
    Character,
)

@tool
def get_character_by_role(role: str) -> str:
    """
    根据角色类型查询角色
    
    Args:
        role: 角色类型 (protagonist/antagonist/supporting/minor)
        
    Returns:
        角色列表（JSON 格式）
    """
    db_id = get_current_db_id()
    if not db_id:
        return json.dumps({"success": False, "error": "未设置项目上下文"})
    
    session = get_db_session()
    try:
        characters = session.query(Character).filter(
            Character.project_id == db_id,
            Character.role == role
        ).all()
        
        result = [{"id": c.id, "name": c.name} for c in characters]
        return json.dumps({"success": True, "data": result}, ensure_ascii=False)
    finally:
        session.close()
```

### 步骤 2：将工具添加到导出列表

```python
# backend/db_tools/character_tools.py 文件末尾

CHARACTER_TOOLS = [
    create_character,
    get_character,
    update_character,
    delete_character,
    list_characters,
    get_character_by_role,  # 新增
]
```

### 步骤 3：在 API 层创建接口

```python
# backend/api/characters.py

from backend.db_tools.character_tools import get_character_by_role as db_get_character_by_role

@router.get("/by-role/{role}", response_model=CharacterListResponse)
async def get_characters_by_role(
    project_id: str = Query(..., description="项目 UUID"),
    role: str = Path(..., description="角色类型")
):
    """根据角色类型查询角色"""
    set_project_context(project_id)
    result = db_get_character_by_role.invoke({"role": role})
    return parse_result(result)
```

---

## 📝 工具函数编写规范

### 1. 使用 @tool 装饰器

```python
from langchain_core.tools import tool

@tool
def my_tool_function(arg1: str, arg2: int = 10) -> str:
    """
    工具描述（会被 AI Agent 读取）
    
    Args:
        arg1: 参数1说明
        arg2: 参数2说明（可选，默认10）
        
    Returns:
        返回结果说明
    """
    pass
```

### 2. 返回值格式

**推荐返回 JSON 字符串**（便于 API 解析）：

```python
@tool
def create_something(name: str) -> str:
    try:
        # ... 操作
        return json.dumps({
            "success": True,
            "message": f"创建成功",
            "id": new_id
        }, ensure_ascii=False)
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e)
        }, ensure_ascii=False)
```

**或返回 Markdown 格式**（便于 AI Agent 阅读）：

```python
@tool  
def get_something_info(id: str) -> str:
    # ... 查询
    output = f"📋 信息: {name}\n"
    output += f"  - 字段1: {value1}\n"
    output += f"  - 字段2: {value2}\n"
    return output
```

### 3. 数据库会话管理

始终使用 try-finally 确保会话关闭：

```python
@tool
def my_tool() -> str:
    session = get_db_session()
    try:
        # 数据库操作
        session.commit()
        return "✅ 成功"
    except Exception as e:
        session.rollback()
        return f"❌ 失败: {str(e)}"
    finally:
        session.close()  # 必须关闭
```

或使用上下文管理器：

```python
from .base_tools import db_session_scope

@tool
def my_tool() -> str:
    with db_session_scope() as session:
        # 数据库操作（自动 commit/rollback/close）
        pass
```

### 4. 命名规范

| 操作类型 | 前缀 | 示例 |
|---------|------|------|
| 创建 | `create_` | `create_character` |
| 查询单个 | `get_` | `get_character` |
| 查询列表 | `list_` | `list_characters` |
| 更新 | `update_` | `update_character` |
| 删除 | `delete_` | `delete_character` |
| 搜索 | `search_` | `search_characters` |
| 统计 | `count_` / `get_*_stats` | `count_characters` |
| 批量操作 | `batch_` | `batch_create_characters` |

---

## 🌐 API 层编写规范

### 1. 文件组织

```
backend/api/
├── __init__.py          # 路由汇总
├── projects.py          # 项目管理 API
├── characters.py        # 角色管理 API
├── scenes.py           # 场景管理 API
├── shots.py            # 分镜管理 API
└── assets.py           # 素材管理 API
```

### 2. 路由注册

```python
# backend/api/__init__.py
from fastapi import APIRouter
from .projects import router as projects_router
from .characters import router as characters_router

api_router = APIRouter()
api_router.include_router(projects_router, prefix="/projects", tags=["项目管理"])
api_router.include_router(characters_router, prefix="/characters", tags=["角色管理"])
```

### 3. 响应模型

定义明确的 Pydantic 响应模型：

```python
from pydantic import BaseModel, Field
from typing import Optional, List

class ApiResponse(BaseModel):
    """通用响应"""
    success: bool
    message: str
    data: Optional[str] = None

class CharacterItem(BaseModel):
    """角色项"""
    id: int
    name: str
    role: str
    
class CharacterListResponse(BaseModel):
    """角色列表响应"""
    success: bool
    total: int
    data: List[CharacterItem]
```

### 4. 错误处理

```python
from fastapi import HTTPException

@router.get("/{id}")
async def get_item(id: str):
    try:
        result = db_get_item.invoke({"id": id})
        
        if result.startswith("❌"):
            raise HTTPException(status_code=404, detail=result)
        
        return ApiResponse(success=True, message="获取成功", data=result)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

---

## 🔍 工具调试与测试

### 1. 独立测试工具

```python
# scripts/test_tool.py
from backend.db_tools import set_project_context
from backend.db_tools.character_tools import list_characters

# 设置测试项目
set_project_context("your-project-uuid")

# 调用工具
result = list_characters.invoke({})
print(result)
```

### 2. 查看所有可用工具

```python
from backend.db_tools.tool_factory import get_all_tool_names, get_tool_count

# 按类别查看工具名称
print(get_all_tool_names())

# 查看工具数量统计
print(get_tool_count())
```

---

## 🚫 禁止阻塞事件循环

### 关键原则

**FastAPI 使用 asyncio 事件循环处理请求。任何阻塞操作都会导致整个服务无法响应其他请求！**

### 1. 必须使用 `asyncio.to_thread()` 包装长时间运行的同步操作

**✅ 正确写法：**

```python
import asyncio

@router.post("/generate")
async def generate_image(request: GenerateRequest):
    service = get_media_service()
    
    # ✅ 使用 asyncio.to_thread 将同步操作放到线程池
    result = await asyncio.to_thread(service.generate, media_request)
    
    return result
```

**❌ 错误写法：**

```python
@router.post("/generate")
async def generate_image(request: GenerateRequest):
    service = get_media_service()
    
    # ❌ 直接调用同步方法会阻塞事件循环
    result = service.generate(media_request)
    
    return result
```

### 2. 禁止在 async 函数中使用 `time.sleep()`

**✅ 正确写法：**

```python
@router.get("/poll")
async def poll_status():
    while not completed:
        # ✅ 使用 asyncio.sleep
        await asyncio.sleep(1)
        check_status()
```

**❌ 错误写法：**

```python
@router.get("/poll")
async def poll_status():
    while not completed:
        # ❌ time.sleep 会阻塞整个事件循环
        time.sleep(1)
        check_status()
```

### 3. 外部 API 调用必须使用异步或线程池

**✅ 正确写法：**

```python
@router.post("/test-llm")
async def test_llm_model():
    llm = create_llm()
    
    # ✅ LLM 调用可能需要数秒，必须放入线程池
    response = await asyncio.to_thread(llm.invoke, "测试消息")
    
    return {"response": response.content}
```

**❌ 错误写法：**

```python
@router.post("/test-llm")
async def test_llm_model():
    llm = create_llm()
    
    # ❌ 直接调用会阻塞 3-30 秒
    response = llm.invoke("测试消息")
    
    return {"response": response.content}
```

### 4. 需要包装的常见操作

| 操作类型 | 阻塞风险 | 处理方式 |
|---------|---------|---------|
| AI/LLM 调用 | 🔴 高 (3-60秒) | `await asyncio.to_thread()` |
| 图片/视频生成 API | 🔴 高 (5-300秒) | `await asyncio.to_thread()` |
| 大文件下载 | 🔴 高 | 使用异步 HTTP 库或线程池 |
| 数据库批量操作 | 🟡 中 | 考虑使用线程池 |
| 快速数据库查询 | 🟢 低 | 可直接调用 |
| 文件系统操作 | 🟢 低 | 通常可直接调用 |

### 5. 长时间运行任务的推荐模式

对于需要较长时间（>5秒）的任务，推荐使用 **任务队列模式**：

```python
@router.post("/generate")
async def generate_async(request: GenerateRequest):
    # 1. 创建任务记录，立即返回 task_id
    task_id = create_task(request)
    
    return {"task_id": task_id, "status": "pending"}


@router.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    # 2. 前端轮询任务状态
    task = get_task(task_id)
    return task


# 3. 后台 Worker 处理任务（独立进程）
def worker_process():
    while True:
        task = fetch_pending_task()
        if task:
            execute_task(task)
```

### 6. 使用 `run_in_executor` 处理复杂场景

对于需要线程池的复杂场景：

```python
import asyncio
from concurrent.futures import ThreadPoolExecutor

# 创建专用线程池
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="api-worker")

@router.post("/complex-operation")
async def complex_operation():
    loop = asyncio.get_running_loop()
    
    # 在线程池中执行
    result = await loop.run_in_executor(
        _executor,
        sync_heavy_function,
        arg1, arg2
    )
    
    return result
```

---

## ⚠️ 常见错误

### 1. 忘记设置项目上下文

```python
# ❌ 错误：直接调用需要项目上下文的工具
result = db_get_project_stats.invoke({})  # 返回 "❌ 未设置项目上下文"

# ✅ 正确：先设置上下文
set_project_context(project_id)
result = db_get_project_stats.invoke({})
```

### 2. 直接传入参数而非字典

```python
# ❌ 错误
result = db_create_project.invoke("项目名称", "描述")

# ✅ 正确
result = db_create_project.invoke({
    "name": "项目名称",
    "description": "描述"
})
```

### 3. 在 API 层直接使用 ORM

```python
# ❌ 错误：API 层直接查询数据库
@router.get("/{id}")
async def get_character(id: int):
    session = get_db_session()
    char = session.query(Character).filter(Character.id == id).first()
    return char

# ✅ 正确：通过工具调用
@router.get("/{id}")
async def get_character(id: int):
    result = db_get_character.invoke({"character_id": id})
    return parse_result(result)
```

---

## 📚 参考示例

完整的实现示例请参考：

- API 层：`backend/api/projects.py`
- 工具层：`backend/db_tools/project_tools.py`
- 基础设施：`backend/db_tools/base_tools.py`

---

## 🔄 更新日志

| 日期 | 版本 | 说明 |
|------|------|------|
| 2026-01-08 | 1.1 | 添加 "禁止阻塞事件循环" 规范 |
| 2026-01-05 | 1.0 | 初始版本 |

