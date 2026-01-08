# 统一媒体生成架构 - 整改指南

> 本文档描述了统一媒体生成架构中待完善的功能节点及其具体实现方案。

---

## 目录

1. [概述](#概述)
2. [当前架构状态](#当前架构状态)
3. [整改任务清单](#整改任务清单)
   - [任务1: QUEUE 执行模式完善](#任务1-queue-执行模式完善)
   - [任务2: POST /generate 统一入口](#任务2-post-generate-统一入口)
   - [任务3: GET /stream/{task_id} 单任务 SSE](#任务3-get-streamtask_id-单任务-sse)
   - [任务4: 统一 MediaWorker](#任务4-统一-mediaworker)
4. [优先级与排期](#优先级与排期)
5. [涉及文件清单](#涉及文件清单)

---

## 概述

根据 `docs/媒体生成架构图.md` 的设计，当前代码已实现约 80-85% 的功能。本指南列出了需要完善的 4 个关键节点，并提供详细的实现方案。

---

## 当前架构状态

### ✅ 已完整实现

| 节点 | 文件位置 | 说明 |
|------|----------|------|
| MediaGenerationService | `backend/services/media/service.py` | 统一服务层 |
| ProviderRegistry | `backend/services/media/registry.py` | 模型路由 |
| BaseProvider | `backend/services/media/base_provider.py` | 供应商抽象基类 |
| FalImageProvider | `backend/services/media/providers/fal_image/` | 图片生成 |
| SeedanceProvider | `backend/services/media/providers/seedance/` | Seedance 视频 |
| Sora2Provider | `backend/services/media/providers/sora2/` | Sora2 视频 |
| TaskQueue | `backend/models/project_db.py` | 任务队列表 |
| ImageWorker | `backend/services/image_worker.py` | 图片生成消费者 |
| DownloadWorker | `backend/services/download_worker.py` | 下载任务消费者 |
| SSE 通知 | `backend/api/assets.py`, `backend/api/notifications.py` | 进度推送 |

### ⚠️ 待完善

| 节点 | 当前状态 | 目标状态 |
|------|----------|----------|
| QUEUE 执行模式 | 直接调用 Provider | 创建 TaskQueue 入队 |
| POST /generate | 未暴露 API | 统一生成入口 |
| GET /stream/{task_id} | 按批次订阅 | 支持单任务订阅 |
| 统一 MediaWorker | ImageWorker + DownloadWorker 分离 | 统一消费者 |

---

## 整改任务清单

### 任务1: QUEUE 执行模式完善

#### 📍 当前代码

```python
# backend/services/media/service.py (第 65-71 行)

else:
    # 队列执行：TODO - 创建 TaskQueue 入队
    # 暂时直接调用 provider
    return provider.generate(
        request=request,
        wait_for_result=request.wait_for_result,
    )
```

#### 🎯 目标

QUEUE 模式下，将任务写入数据库 `TaskQueue` 表，由 Worker 后台消费，API 立即返回 `task_id`。

#### ✏️ 实现方案

**修改文件：** `backend/services/media/service.py`

```python
import json
from backend.db_tools.queue_tools import create_task


class MediaGenerationService:
    # ...
    
    def generate(self, request: MediaGenerationRequest) -> MediaGenerationResult:
        """统一生成入口"""
        # 1. 根据 model_id 查找 Provider
        provider, model_config = self.registry.find_model(request.model)
        
        if not provider:
            return MediaGenerationResult(
                task_id="",
                status=TaskStatus.FAILED,
                success=False,
                error_code="MODEL_NOT_FOUND",
                error_message=f"未找到模型: {request.model}",
            )
        
        # 2. 判断执行模式
        if request.execution_mode == ExecutionMode.SYNC:
            # 同步执行：阻塞等待结果
            return provider.generate(
                request=request,
                wait_for_result=True,
                timeout=600,
            )
        else:
            # ✅ 队列执行：创建 TaskQueue 入队
            task_id = self._create_queue_task(request, provider)
            return MediaGenerationResult(
                task_id=task_id,
                status=TaskStatus.PENDING,
                success=True,
            )
    
    def _create_queue_task(
        self, 
        request: MediaGenerationRequest, 
        provider: "BaseProvider"
    ) -> str:
        """
        创建队列任务
        
        Args:
            request: 生成请求
            provider: 目标供应商
        
        Returns:
            task_id: 任务 ID
        """
        # 确定任务类型
        if provider.media_type == MediaType.IMAGE:
            task_type = "image"
        elif provider.media_type == MediaType.VIDEO:
            task_type = "video"
        else:
            task_type = "media"
        
        # 构建输入参数
        input_params = {
            "prompt": request.prompt,
            "model": request.model,
            "mode": request.mode.value if hasattr(request.mode, 'value') else request.mode,
            "aspect_ratio": request.aspect_ratio,
            "size": request.size,
            "duration": request.duration,
            "resolution": request.resolution,
            "generate_audio": request.generate_audio,
            "input_image": request.input_image,
            "input_images": request.input_images,
            "asset_id": request.asset_id,
            "extra_params": request.extra_params,
        }
        
        # 调用 db_tools 创建任务
        result_str = create_task.invoke({
            "task_type": task_type,
            "task_subtype": request.mode.value if hasattr(request.mode, 'value') else str(request.mode),
            "priority": 5,
            "project_id": request.project_id or "",
            "entity_type": request.entity_type or "",
            "entity_id": request.entity_id or 0,
            "input_params": json.dumps(input_params, ensure_ascii=False),
        })
        
        result = json.loads(result_str)
        
        if not result.get("success"):
            raise RuntimeError(f"创建任务失败: {result.get('error')}")
        
        return result["task_id"]
```

#### ✅ 验收标准

1. `execution_mode=queue` 时，任务写入 `task_queue` 表
2. API 立即返回 `task_id`，状态为 `pending`
3. ImageWorker 能正确消费新创建的任务

---

### 任务2: POST /generate 统一入口

#### 📍 当前代码

API 层分散在 `/assets/images/*` 多个接口：
- `POST /assets/images/character`
- `POST /assets/images/scene`
- `POST /assets/images/shot`
- `POST /assets/images/prop`

服务层 `MediaGenerationService` 已实现，但未暴露统一 API。

#### 🎯 目标

提供 `POST /api/media/generate` 统一入口，支持图片和视频生成。

#### ✏️ 实现方案

**新建文件：** `backend/api/media.py`

```python
# -*- coding: utf-8 -*-
"""
🎬 统一媒体生成 API

提供图片、视频等媒体生成的统一入口。

接口列表:
- POST /media/generate         - 统一生成入口
- GET  /media/models           - 列出可用模型
- GET  /media/models/{id}      - 获取模型详情
- GET  /media/providers        - 列出供应商
- GET  /media/tasks/{task_id}  - 查询任务状态
- GET  /media/stream/{task_id} - SSE 订阅任务进度
"""

import json
import uuid
import asyncio
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.services.media import (
    get_media_service,
    MediaGenerationRequest,
    ExecutionMode,
    GenerationMode,
    MediaType,
)

router = APIRouter()


# ============================================================================
#                              请求/响应模型
# ============================================================================

class GenerateRequest(BaseModel):
    """统一生成请求"""
    
    # === 必填参数 ===
    prompt: str = Field(..., description="生成提示词")
    model: str = Field(..., description="模型 ID，如 'seedream-4.5', 'seedance-1.5-pro'")
    
    # === 生成模式 ===
    mode: str = Field(
        default="text_to_image", 
        description="生成模式: text_to_image / image_to_image / text_to_video / image_to_video"
    )
    
    # === 执行模式 ===
    execution_mode: str = Field(
        default="queue", 
        description="执行模式: sync (同步等待) / queue (入队异步)"
    )
    wait_for_result: bool = Field(
        default=False, 
        description="sync 模式下是否等待结果"
    )
    
    # === 输入素材 ===
    input_image: Optional[str] = Field(None, description="输入图片 URL (i2i/i2v 时使用)")
    input_images: List[str] = Field(default_factory=list, description="多输入图片")
    
    # === 输出参数 ===
    aspect_ratio: str = Field(default="1:1", description="宽高比: 1:1, 16:9, 9:16, 4:3, 3:4")
    size: str = Field(default="2K", description="尺寸规格: 2K, 1080p, 720p")
    
    # === 视频参数 ===
    duration: str = Field(default="5", description="视频时长(秒)")
    resolution: str = Field(default="720p", description="分辨率")
    generate_audio: bool = Field(default=True, description="是否生成音频")
    
    # === 关联信息 ===
    project_id: Optional[str] = Field(None, description="项目 ID")
    entity_type: Optional[str] = Field(None, description="实体类型: character/scene/shot/prop")
    entity_id: Optional[int] = Field(None, description="实体 ID")
    asset_id: Optional[str] = Field(None, description="素材 ID")
    
    # === 额外参数 ===
    extra_params: Dict[str, Any] = Field(default_factory=dict, description="供应商特定参数")


class GenerateResponse(BaseModel):
    """生成响应"""
    success: bool = Field(..., description="是否成功")
    task_id: str = Field("", description="任务 ID")
    status: str = Field("", description="任务状态: pending/running/completed/failed")
    request_id: Optional[str] = Field(None, description="供应商请求 ID (异步 API)")
    assets: List[Dict[str, Any]] = Field(default_factory=list, description="生成的素材列表")
    error_code: Optional[str] = Field(None, description="错误码")
    error_message: Optional[str] = Field(None, description="错误信息")


# ============================================================================
#                              API 端点
# ============================================================================

@router.post("/generate", response_model=GenerateResponse, summary="统一媒体生成入口")
async def generate(request: GenerateRequest):
    """
    统一媒体生成入口
    
    根据 `model` 参数自动路由到对应的供应商执行生成。
    
    ## 执行模式
    
    - **sync**: 同步执行，阻塞等待结果返回（适合快速任务）
    - **queue**: 入队异步执行，立即返回 task_id（适合耗时任务）
    
    ## 生成模式
    
    - **text_to_image**: 文生图
    - **image_to_image**: 图生图（需提供 input_image）
    - **text_to_video**: 文生视频
    - **image_to_video**: 图生视频（需提供 input_image）
    
    ## 示例
    
    ```json
    {
        "prompt": "一只可爱的橘猫，坐在窗台上",
        "model": "seedream-4.5",
        "mode": "text_to_image",
        "execution_mode": "queue",
        "aspect_ratio": "1:1",
        "size": "2K"
    }
    ```
    """
    service = get_media_service()
    
    try:
        # 构建统一请求
        media_request = MediaGenerationRequest(
            prompt=request.prompt,
            model=request.model,
            mode=GenerationMode(request.mode),
            execution_mode=ExecutionMode(request.execution_mode),
            wait_for_result=request.wait_for_result,
            input_image=request.input_image,
            input_images=request.input_images,
            aspect_ratio=request.aspect_ratio,
            size=request.size,
            duration=request.duration,
            resolution=request.resolution,
            generate_audio=request.generate_audio,
            project_id=request.project_id,
            entity_type=request.entity_type,
            entity_id=request.entity_id,
            asset_id=request.asset_id,
            extra_params=request.extra_params,
        )
        
        # 调用服务层
        result = service.generate(media_request)
        
        return GenerateResponse(
            success=result.success,
            task_id=result.task_id or "",
            status=result.status.value if result.status else "",
            request_id=result.request_id,
            assets=[a.dict() for a in result.assets] if result.assets else [],
            error_code=result.error_code,
            error_message=result.error_message,
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成失败: {str(e)}")


@router.get("/models", summary="列出可用模型")
async def list_models(
    media_type: Optional[str] = Query(None, description="媒体类型过滤: image/video")
):
    """
    列出所有可用的生成模型
    
    返回每个模型的详细信息，包括：
    - 供应商信息
    - 支持的生成模式
    - 质量评级
    - 预估耗时和成本
    """
    service = get_media_service()
    return service.list_models(media_type)


@router.get("/models/{model_id}", summary="获取模型详情")
async def get_model(model_id: str):
    """获取单个模型的详细信息"""
    service = get_media_service()
    result = service.get_model_info(model_id)
    
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result.get("error"))
    
    return result


@router.get("/providers", summary="列出供应商")
async def list_providers():
    """列出所有已注册的供应商"""
    service = get_media_service()
    return service.list_providers()


@router.get("/tasks/{task_id}", summary="查询任务状态")
async def get_task_status(
    task_id: str,
    model: str = Query(..., description="模型 ID（用于确定供应商）")
):
    """
    查询任务状态
    
    对于异步 API 的任务，会查询供应商获取最新状态。
    """
    service = get_media_service()
    result = service.query_task(task_id, model)
    
    return {
        "success": result.success,
        "task_id": result.task_id,
        "status": result.status.value if result.status else None,
        "assets": [a.dict() for a in result.assets] if result.assets else [],
        "error": result.error_message,
    }
```

**注册路由 - 修改文件：** `backend/server.py`

```python
# 添加导入
from backend.api.media import router as media_router

# 注册路由（在其他 router 注册处添加）
app.include_router(media_router, prefix="/api/media", tags=["媒体生成"])
```

#### ✅ 验收标准

1. `POST /api/media/generate` 能正常调用
2. 支持 sync 和 queue 两种执行模式
3. `GET /api/media/models` 返回所有可用模型
4. `GET /api/media/providers` 返回所有供应商

---

### 任务3: GET /stream/{task_id} 单任务 SSE

#### 📍 当前代码

```python
# backend/api/assets.py (第 1133-1136 行)

@router.get("/tasks/stream", summary="SSE 订阅任务进度")
async def stream_task_progress(
    batch_id: str = Query("", description="批次 ID（可选，为空则订阅所有任务）"),
):
```

只支持按批次/全量订阅，不支持单个 task_id。

#### 🎯 目标

支持 `GET /api/media/stream/{task_id}` 订阅单个任务的进度。

#### ✏️ 实现方案

**添加到文件：** `backend/api/media.py`

```python
@router.get("/stream/{task_id}", summary="SSE 订阅单个任务进度")
async def stream_single_task(task_id: str):
    """
    通过 SSE 订阅单个任务的进度
    
    ## 事件类型
    
    - `task_started`: 任务开始执行
    - `task_progress`: 任务进度更新
    - `task_completed`: 任务成功完成
    - `task_failed`: 任务执行失败
    
    ## 使用示例
    
    ```javascript
    const eventSource = new EventSource('/api/media/stream/task_123');
    
    eventSource.onmessage = (event) => {
        const data = JSON.parse(event.data);
        console.log('任务事件:', data);
        
        if (data.type === 'task_completed' || data.type === 'task_failed') {
            eventSource.close();
        }
    };
    ```
    
    ## 事件数据格式
    
    ```json
    {
        "type": "task_completed",
        "task_id": "xxx-xxx-xxx",
        "entity_type": "character",
        "entity_id": 1,
        "result": {
            "urls": ["https://..."],
            "files": ["/output/..."]
        },
        "timestamp": "2024-01-01T00:00:00Z"
    }
    ```
    """
    from backend.services.image_worker import get_image_worker
    
    subscriber_id = str(uuid.uuid4())
    worker = get_image_worker()
    
    async def event_generator():
        event_queue = worker.subscribe(subscriber_id)
        
        try:
            # 发送连接成功标识
            yield ": connected\n\n"
            
            # 心跳计数器
            heartbeat_count = 0
            max_heartbeats = 600  # 最多等待 5 分钟 (600 * 0.5s)
            
            while heartbeat_count < max_heartbeats:
                try:
                    event = event_queue.get_nowait()
                    
                    # 只推送指定 task_id 的事件
                    if event.get("task_id") == task_id:
                        yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                        
                        # 任务结束后关闭连接
                        event_type = event.get("type", "")
                        if event_type in ("task_completed", "task_failed"):
                            yield f"data: {json.dumps({'type': 'stream_end'}, ensure_ascii=False)}\n\n"
                            break
                            
                except Exception:
                    await asyncio.sleep(0.5)
                    heartbeat_count += 1
                    
                    # 每 30 秒发送一次心跳
                    if heartbeat_count % 60 == 0:
                        yield ": heartbeat\n\n"
                    
        except asyncio.CancelledError:
            pass
        finally:
            worker.unsubscribe(subscriber_id)
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )
```

#### ✅ 验收标准

1. `GET /api/media/stream/{task_id}` 能建立 SSE 连接
2. 只接收指定 task_id 的事件
3. 任务完成/失败后自动关闭连接
4. 支持心跳保活

---

### 任务4: 统一 MediaWorker

#### 📍 当前代码

- `ImageWorker` (`backend/services/image_worker.py`) - 处理 `task_type=image`
- `DownloadWorker` (`backend/services/download_worker.py`) - 处理 `task_type=download`

两者独立运行，无统一调度。

#### 🎯 目标

创建统一的 `MediaWorker`，根据 `task_type` 分发任务到对应的 Handler。

#### ✏️ 实现方案

**新建文件：** `backend/services/media_worker.py`

```python
# -*- coding: utf-8 -*-
"""
🎬 统一媒体生成 Worker

统一消费 TaskQueue 中的所有任务类型，根据 task_type 分发到对应的 Handler。

支持的任务类型：
- image: 图片生成
- video: 视频生成
- audio: 音频生成
- download: 素材下载
"""

import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Dict, Any, Optional, Callable

from backend.db_tools.queue_tools import fetch_next_task, update_task_status

logger = logging.getLogger(__name__)


class BaseTaskHandler:
    """任务处理器基类"""
    
    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """处理任务，返回结果"""
        raise NotImplementedError


class ImageTaskHandler(BaseTaskHandler):
    """图片生成任务处理器"""
    
    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        # 复用 ImageWorker 中的 _execute_generation 逻辑
        from backend.services.image_worker import ImageWorker
        
        worker = ImageWorker.__new__(ImageWorker)
        worker._init_minimal()  # 需要添加最小初始化方法
        
        input_params = task.get("input_params", {})
        if isinstance(input_params, str):
            input_params = json.loads(input_params)
        
        return worker._execute_generation(task, input_params)


class VideoTaskHandler(BaseTaskHandler):
    """视频生成任务处理器"""
    
    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        from backend.services.media import get_media_service, MediaGenerationRequest
        
        service = get_media_service()
        input_params = task.get("input_params", {})
        if isinstance(input_params, str):
            input_params = json.loads(input_params)
        
        request = MediaGenerationRequest(
            prompt=input_params.get("prompt", ""),
            model=input_params.get("model", ""),
            mode=input_params.get("mode", "text_to_video"),
            # ... 其他参数
        )
        
        provider, _ = service.registry.find_model(request.model)
        if not provider:
            return {"success": False, "error": f"未找到模型: {request.model}"}
        
        result = provider.generate(request, wait_for_result=True)
        
        return {
            "success": result.success,
            "urls": [a.url for a in result.assets] if result.assets else [],
            "error": result.error_message,
        }


class DownloadTaskHandler(BaseTaskHandler):
    """下载任务处理器"""
    
    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        from backend.services.download_worker import DownloadWorker, DownloadTask, MediaDownloadType
        
        input_params = task.get("input_params", {})
        if isinstance(input_params, str):
            input_params = json.loads(input_params)
        
        # 创建下载任务
        download_task = DownloadTask(
            id=task["id"],
            url=input_params.get("url", ""),
            media_type=MediaDownloadType(input_params.get("media_type", "image")),
            target_path=input_params.get("target_path", ""),
            filename=input_params.get("filename"),
        )
        
        worker = DownloadWorker()
        # 使用同步方式执行下载
        import asyncio
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(worker._process_task(download_task))
            return {
                "success": True,
                "local_path": download_task.local_path,
            }
        finally:
            loop.close()


class MediaWorker:
    """
    统一媒体生成 Worker
    
    负责消费 TaskQueue 中的所有任务类型。
    """
    
    def __init__(
        self,
        max_workers: int = 5,
        poll_interval: float = 2.0,
        batch_size: int = 5,
    ):
        self.max_workers = max_workers
        self.poll_interval = poll_interval
        self.batch_size = batch_size
        
        self._running = False
        self._executor: Optional[ThreadPoolExecutor] = None
        self._poll_thread: Optional[threading.Thread] = None
        
        # 任务处理器注册表
        self._handlers: Dict[str, BaseTaskHandler] = {
            "image": ImageTaskHandler(),
            "video": VideoTaskHandler(),
            "download": DownloadTaskHandler(),
        }
        
        # SSE 事件订阅者
        self._subscribers: Dict[str, Any] = {}
        self._subscriber_lock = threading.Lock()
    
    def register_handler(self, task_type: str, handler: BaseTaskHandler):
        """注册任务处理器"""
        self._handlers[task_type] = handler
    
    def start(self):
        """启动 Worker"""
        if self._running:
            logger.warning("MediaWorker 已在运行中")
            return
        
        self._running = True
        self._executor = ThreadPoolExecutor(max_workers=self.max_workers)
        self._poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._poll_thread.start()
        
        logger.info(f"🚀 MediaWorker 已启动 (并发数: {self.max_workers})")
    
    def stop(self):
        """停止 Worker"""
        self._running = False
        
        if self._executor:
            self._executor.shutdown(wait=True)
            self._executor = None
        
        if self._poll_thread:
            self._poll_thread.join(timeout=5)
            self._poll_thread = None
        
        logger.info("⏹️ MediaWorker 已停止")
    
    def _poll_loop(self):
        """轮询循环"""
        logger.info("📋 开始轮询任务队列...")
        
        while self._running:
            try:
                # 获取所有类型的任务
                for task_type in self._handlers.keys():
                    result_str = fetch_next_task.invoke({
                        "task_type": task_type,
                        "limit": self.batch_size,
                    })
                    result = json.loads(result_str)
                    
                    if result.get("success") and result.get("tasks"):
                        tasks = result["tasks"]
                        logger.info(f"📥 获取到 {len(tasks)} 个 {task_type} 任务")
                        
                        for task in tasks:
                            if self._running and self._executor:
                                self._executor.submit(self._process_task, task)
                
            except Exception as e:
                logger.error(f"❌ 轮询任务失败: {e}")
            
            time.sleep(self.poll_interval)
    
    def _process_task(self, task: Dict[str, Any]):
        """处理单个任务"""
        task_id = task["id"]
        task_type = task.get("task_type", "unknown")
        
        try:
            # 更新状态为运行中
            update_task_status.invoke({
                "task_id": task_id,
                "status": "running"
            })
            
            # 广播开始事件
            self._broadcast_event({
                "type": "task_started",
                "task_id": task_id,
                "task_type": task_type,
                "timestamp": datetime.utcnow().isoformat(),
            })
            
            # 获取对应的处理器
            handler = self._handlers.get(task_type)
            if not handler:
                raise ValueError(f"未知任务类型: {task_type}")
            
            # 执行任务
            result = handler.process(task)
            
            if result.get("success"):
                # 成功
                update_task_status.invoke({
                    "task_id": task_id,
                    "status": "completed",
                    "output_result": json.dumps(result, ensure_ascii=False),
                })
                
                self._broadcast_event({
                    "type": "task_completed",
                    "task_id": task_id,
                    "task_type": task_type,
                    "result": result,
                    "timestamp": datetime.utcnow().isoformat(),
                })
                
                logger.info(f"✅ 任务完成: {task_id[:8]}...")
            else:
                # 失败
                error_msg = result.get("error", "未知错误")
                update_task_status.invoke({
                    "task_id": task_id,
                    "status": "failed",
                    "error_message": error_msg,
                })
                
                self._broadcast_event({
                    "type": "task_failed",
                    "task_id": task_id,
                    "task_type": task_type,
                    "error": error_msg,
                    "timestamp": datetime.utcnow().isoformat(),
                })
                
                logger.error(f"❌ 任务失败: {task_id[:8]}... - {error_msg}")
                
        except Exception as e:
            logger.exception(f"❌ 处理任务异常: {task_id}")
            
            update_task_status.invoke({
                "task_id": task_id,
                "status": "failed",
                "error_message": str(e),
            })
            
            self._broadcast_event({
                "type": "task_failed",
                "task_id": task_id,
                "task_type": task_type,
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat(),
            })
    
    def _broadcast_event(self, event: Dict[str, Any]):
        """广播事件给所有订阅者"""
        # 实现与 ImageWorker 类似
        pass


# 全局单例
_worker_instance: Optional[MediaWorker] = None


def get_media_worker() -> MediaWorker:
    """获取 MediaWorker 单例"""
    global _worker_instance
    if _worker_instance is None:
        _worker_instance = MediaWorker()
    return _worker_instance
```

#### ⚠️ 注意事项

这个任务涉及较大的架构调整，建议：

1. **保持向后兼容**：不删除现有的 `ImageWorker` 和 `DownloadWorker`
2. **渐进式迁移**：先实现 `MediaWorker`，逐步将任务处理迁移过来
3. **独立测试**：在测试环境充分验证后再合并

#### ✅ 验收标准

1. MediaWorker 能消费 image/video/download 任务
2. 任务处理器可插拔扩展
3. SSE 事件广播正常工作
4. 现有功能不受影响

---

## 优先级与排期

| 优先级 | 任务 | 工作量 | 建议排期 |
|--------|------|--------|----------|
| 🔴 P0 | 任务2: POST /generate 统一入口 | 4h | 第 1 天 |
| 🔴 P0 | 任务1: QUEUE 执行模式完善 | 2h | 第 1 天 |
| 🟡 P1 | 任务3: GET /stream/{task_id} | 2h | 第 2 天 |
| 🟢 P2 | 任务4: 统一 MediaWorker | 8h | 第 3-4 天 |

**总计：约 16 小时工作量**

---

## 涉及文件清单

### 新建文件

| 文件 | 说明 |
|------|------|
| `backend/api/media.py` | 统一媒体生成 API |
| `backend/services/media_worker.py` | 统一消费者 (P2) |

### 修改文件

| 文件 | 说明 |
|------|------|
| `backend/services/media/service.py` | 完善 QUEUE 模式 |
| `backend/server.py` | 注册新路由 |

### 参考文件

| 文件 | 说明 |
|------|------|
| `backend/services/image_worker.py` | 现有图片 Worker 实现 |
| `backend/services/download_worker.py` | 现有下载 Worker 实现 |
| `backend/api/assets.py` | 现有素材 API 实现 |
| `docs/媒体生成架构图.md` | 架构设计图 |

---

## 相关文档

- [媒体生成架构图](./媒体生成架构图.md) - 可视化架构和数据流程
- [统一媒体生成架构设计](./unified_media_generation_architecture.md) - 完整架构设计
- [API 开发规范](./api_development_rules.md) - API 层开发规范
- [Agent 开发指南](./agent_development_guide.md) - Agent 开发规范
