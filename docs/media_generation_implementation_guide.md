# 统一媒体生成架构 - 文件目录与代码接口

> 本文档定义了统一媒体生成架构的文件结构和代码接口规范。

---

## 目录结构

```
backend/
├── api/
│   └── media_generation.py          # 媒体生成 API 路由
│
├── services/
│   └── media_generation/             # 媒体生成服务层
│       ├── __init__.py               # 模块导出
│       ├── service.py                # MediaGenerationService 主服务
│       ├── router.py                 # ProviderRouter 路由器
│       ├── models.py                 # 数据模型定义
│       ├── enums.py                  # 枚举定义
│       └── exceptions.py             # 异常定义
│
├── providers/                         # 供应商抽象层
│   ├── __init__.py                   # 供应商注册表
│   ├── base.py                       # 基础供应商抽象类
│   ├── registry.py                   # ProviderRegistry 注册器
│   │
│   ├── seedream/                     # Seedream 图片供应商
│   │   ├── __init__.py
│   │   ├── provider.py               # SeedreamProvider
│   │   ├── config.py                 # 模型配置
│   │   └── client.py                 # API 客户端
│   │
│   ├── seedance/                     # Seedance 视频供应商
│   │   ├── __init__.py
│   │   ├── provider.py               # SeedanceProvider
│   │   ├── config.py                 # 模型配置
│   │   └── client.py                 # API 客户端
│   │
│   ├── sora2/                        # Sora2 视频供应商
│   │   ├── __init__.py
│   │   ├── provider.py               # Sora2Provider
│   │   ├── config.py                 # 模型配置
│   │   └── client.py                 # API 客户端
│   │
│   ├── replicate/                    # Replicate 图片供应商
│   │   ├── __init__.py
│   │   ├── provider.py               # ReplicateProvider
│   │   ├── config.py                 # 模型配置
│   │   └── client.py                 # API 客户端
│   │
│   ├── kling/                        # 可灵视频供应商
│   │   ├── __init__.py
│   │   ├── provider.py               # KlingProvider
│   │   ├── config.py                 # 模型配置
│   │   └── client.py                 # API 客户端
│   │
│   └── runway/                       # Runway 视频供应商
│       ├── __init__.py
│       ├── provider.py               # RunwayProvider
│       ├── config.py                 # 模型配置
│       └── client.py                 # API 客户端
│
├── queue/                             # 任务队列系统
│   ├── __init__.py
│   ├── task_queue.py                 # TaskQueue 任务队列
│   ├── media_worker.py               # MediaWorker 媒体生成消费者
│   ├── download_manager.py           # DownloadManager 下载管理器
│   ├── download_worker.py            # DownloadWorker 下载工作器
│   └── models.py                     # 队列相关模型
│
├── db_tools/
│   └── media_task.py                 # 媒体任务数据库工具
│
└── models/
    └── media.py                      # 媒体相关 SQLModel 定义
```

---

## 一、数据模型定义

### 1.1 枚举定义 (`services/media_generation/enums.py`)

```python
from enum import Enum

class ExecutionMode(str, Enum):
    """执行模式"""
    SYNC = "sync"       # 同步执行，阻塞等待结果
    QUEUE = "queue"     # 入队异步，立即返回 task_id

class GenerationMode(str, Enum):
    """生成模式"""
    TEXT_TO_IMAGE = "text_to_image"    # 文生图
    IMAGE_TO_IMAGE = "image_to_image"  # 图生图
    TEXT_TO_VIDEO = "text_to_video"    # 文生视频
    IMAGE_TO_VIDEO = "image_to_video"  # 图生视频

class TaskStatus(str, Enum):
    """任务状态"""
    PENDING = "pending"           # 待处理
    RUNNING = "running"           # 生成中
    GENERATED = "generated"       # 已生成(待下载)
    DOWNLOADING = "downloading"   # 下载中
    COMPLETED = "completed"       # 已完成
    FAILED = "failed"             # 失败
    CANCELLED = "cancelled"       # 已取消

class ProviderApiType(str, Enum):
    """供应商 API 类型"""
    SYNC = "sync"     # 同步 API
    ASYNC = "async"   # 异步 API

class QualityTier(str, Enum):
    """质量等级"""
    DRAFT = "draft"       # 草稿级
    STANDARD = "standard" # 标准级
    HIGH = "high"         # 高质量
    ULTRA = "ultra"       # 超高质量
```

### 1.2 数据模型 (`services/media_generation/models.py`)

```python
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from .enums import ExecutionMode, GenerationMode, TaskStatus, QualityTier

# ==================== 请求模型 ====================

class MediaGenerationRequest(BaseModel):
    """媒体生成请求"""
    # 必填参数
    prompt: str = Field(..., description="生成提示词")
    model: str = Field(..., description="模型ID，如 seedream-4.5, seedance-1.5-pro")
    
    # 可选参数
    mode: GenerationMode = Field(default=GenerationMode.TEXT_TO_IMAGE, description="生成模式")
    execution_mode: ExecutionMode = Field(default=ExecutionMode.SYNC, description="执行模式")
    
    # 图片参数
    image_url: Optional[str] = Field(None, description="参考图片URL (i2i/i2v模式)")
    width: Optional[int] = Field(None, description="输出宽度")
    height: Optional[int] = Field(None, description="输出高度")
    aspect_ratio: Optional[str] = Field(None, description="宽高比，如 16:9, 9:16")
    
    # 视频参数
    duration: Optional[int] = Field(None, description="视频时长(秒)")
    fps: Optional[int] = Field(None, description="帧率")
    
    # 生成控制
    negative_prompt: Optional[str] = Field(None, description="负面提示词")
    seed: Optional[int] = Field(None, description="随机种子")
    guidance_scale: Optional[float] = Field(None, description="引导强度")
    num_outputs: int = Field(default=1, ge=1, le=4, description="生成数量")
    
    # 项目关联
    project_id: Optional[str] = Field(None, description="项目ID")
    
    # 扩展参数
    extra_params: Optional[Dict[str, Any]] = Field(None, description="供应商特定参数")


class BatchGenerationRequest(BaseModel):
    """批量生成请求"""
    items: List[MediaGenerationRequest] = Field(..., min_length=1, max_length=20)
    execution_mode: ExecutionMode = Field(default=ExecutionMode.QUEUE)


# ==================== 响应模型 ====================

class MediaAsset(BaseModel):
    """媒体素材"""
    id: str = Field(..., description="素材ID")
    url: str = Field(..., description="远程URL")
    local_path: Optional[str] = Field(None, description="本地路径")
    media_type: str = Field(..., description="媒体类型: image/video")
    width: Optional[int] = None
    height: Optional[int] = None
    duration: Optional[float] = Field(None, description="视频时长(秒)")
    file_size: Optional[int] = Field(None, description="文件大小(字节)")


class ProviderInfo(BaseModel):
    """供应商信息"""
    provider_id: str
    provider_name: str


class ModelInfo(BaseModel):
    """模型信息"""
    model_id: str
    model_name: str
    quality_tier: QualityTier


class CostInfo(BaseModel):
    """成本信息"""
    credits_used: Optional[float] = None
    estimated_cost_usd: Optional[float] = None


class MediaGenerationResult(BaseModel):
    """媒体生成结果"""
    task_id: str = Field(..., description="任务ID")
    status: TaskStatus = Field(..., description="任务状态")
    success: bool = Field(..., description="是否成功")
    
    # 结果数据
    assets: List[MediaAsset] = Field(default_factory=list, description="生成的素材列表")
    
    # 元信息
    provider: ProviderInfo
    model: ModelInfo
    
    # 执行信息
    elapsed_seconds: Optional[float] = Field(None, description="耗时(秒)")
    cost: Optional[CostInfo] = Field(None, description="成本信息")
    
    # 错误信息
    error_message: Optional[str] = Field(None, description="错误信息")
    error_code: Optional[str] = Field(None, description="错误代码")
    
    # 时间戳
    created_at: datetime = Field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None


class TaskStatusResponse(BaseModel):
    """任务状态查询响应"""
    task_id: str
    status: TaskStatus
    progress: Optional[float] = Field(None, ge=0, le=100, description="进度百分比")
    result: Optional[MediaGenerationResult] = None


# ==================== 供应商配置模型 ====================

class ModelConfig(BaseModel):
    """模型配置"""
    model_id: str
    model_name: str
    modes: List[GenerationMode]
    quality_tier: QualityTier
    quality_score: float = Field(ge=0, le=10)
    avg_time_seconds: float
    cost_per_unit: float
    is_default: bool = False
    is_available: bool = True
    
    # 模型特定能力
    max_duration: Optional[int] = None       # 视频最大时长
    supported_resolutions: Optional[List[str]] = None
    supports_audio: bool = False


class ProviderConfig(BaseModel):
    """供应商配置"""
    provider_id: str
    provider_name: str
    api_type: str  # SYNC or ASYNC
    api_base_url: str
    models: List[ModelConfig]
    is_available: bool = True
```

---

## 二、供应商抽象层接口

### 2.1 基础供应商抽象类 (`providers/base.py`)

```python
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
from services.media_generation.models import (
    MediaGenerationRequest,
    MediaGenerationResult,
    ProviderConfig,
    ModelConfig
)

class BaseProvider(ABC):
    """供应商基类"""
    
    def __init__(self, config: ProviderConfig):
        self.config = config
        self.provider_id = config.provider_id
        self.provider_name = config.provider_name
    
    # ==================== 核心生成方法 ====================
    
    @abstractmethod
    async def generate(
        self,
        request: MediaGenerationRequest,
        wait_for_result: bool = True
    ) -> MediaGenerationResult:
        """
        统一生成入口
        
        Args:
            request: 生成请求
            wait_for_result: 是否等待结果(异步API时有效)
            
        Returns:
            MediaGenerationResult: 生成结果
        """
        pass
    
    # ==================== 同步生成 (SYNC API) ====================
    
    async def sync_generate(
        self,
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """
        同步生成 - 阻塞等待直到完成
        适用于 api_type = SYNC 的供应商
        """
        pass
    
    # ==================== 异步生成 (ASYNC API) ====================
    
    async def async_submit(
        self,
        request: MediaGenerationRequest
    ) -> str:
        """
        异步提交 - 提交任务并返回 request_id
        适用于 api_type = ASYNC 的供应商
        
        Returns:
            str: 供应商返回的 request_id
        """
        pass
    
    async def async_query(
        self,
        request_id: str
    ) -> MediaGenerationResult:
        """
        异步查询 - 根据 request_id 查询任务状态
        
        Args:
            request_id: async_submit 返回的 ID
            
        Returns:
            MediaGenerationResult: 包含当前状态的结果
        """
        pass
    
    async def async_wait(
        self,
        request_id: str,
        poll_interval: float = 5.0,
        max_wait: float = 300.0
    ) -> MediaGenerationResult:
        """
        异步等待 - 轮询直到任务完成
        
        Args:
            request_id: async_submit 返回的 ID
            poll_interval: 轮询间隔(秒)
            max_wait: 最大等待时间(秒)
        """
        pass
    
    # ==================== 模型管理 ====================
    
    def get_model(self, model_id: str) -> Optional[ModelConfig]:
        """获取模型配置"""
        for model in self.config.models:
            if model.model_id == model_id:
                return model
        return None
    
    def get_default_model(self) -> Optional[ModelConfig]:
        """获取默认模型"""
        for model in self.config.models:
            if model.is_default:
                return model
        return self.config.models[0] if self.config.models else None
    
    def list_models(self) -> list[ModelConfig]:
        """列出所有可用模型"""
        return [m for m in self.config.models if m.is_available]
    
    # ==================== 请求转换 ====================
    
    @abstractmethod
    def _build_request_payload(
        self,
        request: MediaGenerationRequest,
        model: ModelConfig
    ) -> Dict[str, Any]:
        """构建供应商特定的请求参数"""
        pass
    
    @abstractmethod
    def _parse_response(
        self,
        raw_response: Dict[str, Any],
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """解析供应商响应为统一格式"""
        pass
```

### 2.2 供应商注册器 (`providers/registry.py`)

```python
from typing import Dict, Optional, List
from .base import BaseProvider
from services.media_generation.models import ModelConfig
from services.media_generation.enums import GenerationMode

class ProviderRegistry:
    """供应商注册器 - 单例模式"""
    
    _instance: Optional['ProviderRegistry'] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._providers: Dict[str, BaseProvider] = {}
            cls._instance._model_to_provider: Dict[str, str] = {}
        return cls._instance
    
    # ==================== 注册方法 ====================
    
    def register(self, provider: BaseProvider) -> None:
        """注册供应商"""
        self._providers[provider.provider_id] = provider
        # 建立 model_id -> provider_id 的映射
        for model in provider.config.models:
            self._model_to_provider[model.model_id] = provider.provider_id
    
    def unregister(self, provider_id: str) -> None:
        """注销供应商"""
        if provider_id in self._providers:
            provider = self._providers[provider_id]
            for model in provider.config.models:
                self._model_to_provider.pop(model.model_id, None)
            del self._providers[provider_id]
    
    # ==================== 查询方法 ====================
    
    def get_provider(self, provider_id: str) -> Optional[BaseProvider]:
        """根据 provider_id 获取供应商"""
        return self._providers.get(provider_id)
    
    def get_provider_by_model(self, model_id: str) -> Optional[BaseProvider]:
        """根据 model_id 获取供应商"""
        provider_id = self._model_to_provider.get(model_id)
        if provider_id:
            return self._providers.get(provider_id)
        return None
    
    def get_model_config(self, model_id: str) -> Optional[ModelConfig]:
        """获取模型配置"""
        provider = self.get_provider_by_model(model_id)
        if provider:
            return provider.get_model(model_id)
        return None
    
    def list_providers(self) -> List[BaseProvider]:
        """列出所有供应商"""
        return list(self._providers.values())
    
    def list_models(
        self,
        mode: Optional[GenerationMode] = None,
        provider_id: Optional[str] = None
    ) -> List[ModelConfig]:
        """
        列出所有模型
        
        Args:
            mode: 过滤生成模式
            provider_id: 过滤供应商
        """
        models = []
        for provider in self._providers.values():
            if provider_id and provider.provider_id != provider_id:
                continue
            for model in provider.list_models():
                if mode and mode not in model.modes:
                    continue
                models.append(model)
        return models


# 全局注册器实例
provider_registry = ProviderRegistry()
```

---

## 三、服务层接口

### 3.1 Provider 路由器 (`services/media_generation/router.py`)

```python
from typing import Optional, Tuple
from providers.registry import provider_registry
from providers.base import BaseProvider
from .models import MediaGenerationRequest, ModelConfig
from .exceptions import ModelNotFoundError, ProviderNotAvailableError

class ProviderRouter:
    """供应商路由器"""
    
    def __init__(self, registry=None):
        self.registry = registry or provider_registry
    
    def route(
        self,
        request: MediaGenerationRequest
    ) -> Tuple[BaseProvider, ModelConfig]:
        """
        根据请求路由到合适的供应商和模型
        
        Args:
            request: 生成请求 (必须包含 model 参数)
            
        Returns:
            Tuple[BaseProvider, ModelConfig]: 供应商实例和模型配置
            
        Raises:
            ModelNotFoundError: 模型不存在
            ProviderNotAvailableError: 供应商不可用
        """
        model_id = request.model
        
        # 1. 根据 model_id 查找供应商
        provider = self.registry.get_provider_by_model(model_id)
        if not provider:
            raise ModelNotFoundError(f"Model '{model_id}' not found")
        
        # 2. 获取模型配置
        model_config = provider.get_model(model_id)
        if not model_config or not model_config.is_available:
            raise ModelNotFoundError(f"Model '{model_id}' is not available")
        
        # 3. 检查供应商可用性
        if not provider.config.is_available:
            raise ProviderNotAvailableError(
                f"Provider '{provider.provider_id}' is not available"
            )
        
        # 4. 检查模型是否支持请求的生成模式
        if request.mode not in model_config.modes:
            raise ModelNotFoundError(
                f"Model '{model_id}' does not support mode '{request.mode}'"
            )
        
        return provider, model_config
```

### 3.2 媒体生成服务 (`services/media_generation/service.py`)

```python
from typing import Optional, AsyncGenerator
from uuid import uuid4
import asyncio

from .models import (
    MediaGenerationRequest,
    MediaGenerationResult,
    BatchGenerationRequest,
    TaskStatusResponse
)
from .enums import ExecutionMode, TaskStatus
from .router import ProviderRouter
from queue.task_queue import TaskQueue
from queue.models import TaskQueueItem

class MediaGenerationService:
    """媒体生成服务 - 统一入口"""
    
    def __init__(self):
        self.router = ProviderRouter()
        self.task_queue = TaskQueue()
    
    # ==================== 单个生成 ====================
    
    async def generate(
        self,
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """
        统一生成入口
        
        根据 execution_mode 决定执行方式:
        - SYNC: 直接执行并等待结果
        - QUEUE: 入队异步执行，返回 task_id
        """
        if request.execution_mode == ExecutionMode.SYNC:
            return await self._sync_generate(request)
        else:
            return await self._queue_generate(request)
    
    async def _sync_generate(
        self,
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """同步执行"""
        # 1. 路由到供应商
        provider, model_config = self.router.route(request)
        
        # 2. 执行生成
        result = await provider.generate(request, wait_for_result=True)
        
        # 3. 下载素材到本地 (如果需要)
        if result.success and result.assets:
            result = await self._download_assets(result, request.project_id)
        
        return result
    
    async def _queue_generate(
        self,
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """入队异步执行"""
        # 1. 路由验证
        provider, model_config = self.router.route(request)
        
        # 2. 创建任务
        task_id = str(uuid4())
        task = TaskQueueItem(
            id=task_id,
            project_id=request.project_id,
            task_type=request.mode.value,
            model_id=request.model,
            provider_id=provider.provider_id,
            input_params=request.model_dump(),
            status=TaskStatus.PENDING
        )
        
        # 3. 入队
        await self.task_queue.enqueue(task)
        
        # 4. 返回任务ID
        return MediaGenerationResult(
            task_id=task_id,
            status=TaskStatus.PENDING,
            success=True,
            assets=[],
            provider=ProviderInfo(
                provider_id=provider.provider_id,
                provider_name=provider.provider_name
            ),
            model=ModelInfo(
                model_id=model_config.model_id,
                model_name=model_config.model_name,
                quality_tier=model_config.quality_tier
            )
        )
    
    # ==================== 批量生成 ====================
    
    async def batch_generate(
        self,
        request: BatchGenerationRequest
    ) -> list[MediaGenerationResult]:
        """批量生成"""
        results = []
        for item in request.items:
            item.execution_mode = request.execution_mode
            result = await self.generate(item)
            results.append(result)
        return results
    
    # ==================== 任务查询 ====================
    
    async def get_task_status(
        self,
        task_id: str
    ) -> TaskStatusResponse:
        """查询任务状态"""
        task = await self.task_queue.get_task(task_id)
        if not task:
            raise TaskNotFoundError(f"Task '{task_id}' not found")
        
        return TaskStatusResponse(
            task_id=task.id,
            status=task.status,
            progress=task.progress,
            result=task.result if task.status == TaskStatus.COMPLETED else None
        )
    
    async def cancel_task(
        self,
        task_id: str
    ) -> bool:
        """取消任务"""
        return await self.task_queue.cancel_task(task_id)
    
    # ==================== SSE 进度流 ====================
    
    async def stream_task_progress(
        self,
        task_id: str
    ) -> AsyncGenerator[dict, None]:
        """
        SSE 流式推送任务进度
        
        事件类型:
        - task_started: 任务开始
        - task_progress: 进度更新
        - task_completed: 任务完成
        - task_failed: 任务失败
        """
        while True:
            task = await self.task_queue.get_task(task_id)
            if not task:
                yield {"event": "error", "data": {"message": "Task not found"}}
                break
            
            if task.status == TaskStatus.COMPLETED:
                yield {
                    "event": "task_completed",
                    "data": {"task_id": task_id, "result": task.result}
                }
                break
            elif task.status == TaskStatus.FAILED:
                yield {
                    "event": "task_failed",
                    "data": {"task_id": task_id, "error": task.error_message}
                }
                break
            else:
                yield {
                    "event": "task_progress",
                    "data": {
                        "task_id": task_id,
                        "status": task.status,
                        "progress": task.progress
                    }
                }
            
            await asyncio.sleep(1)
    
    # ==================== 内部方法 ====================
    
    async def _download_assets(
        self,
        result: MediaGenerationResult,
        project_id: Optional[str]
    ) -> MediaGenerationResult:
        """下载素材到本地"""
        from queue.download_manager import DownloadManager
        
        dm = DownloadManager()
        for asset in result.assets:
            local_path = await dm.download(
                url=asset.url,
                project_id=project_id,
                task_id=result.task_id
            )
            asset.local_path = local_path
        
        result.status = TaskStatus.COMPLETED
        return result
```

---

## 四、任务队列接口

### 4.1 任务队列模型 (`queue/models.py`)

```python
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime
from services.media_generation.enums import TaskStatus

class TaskQueueItem(BaseModel):
    """任务队列项"""
    id: str = Field(..., description="任务ID")
    project_id: Optional[str] = Field(None, description="项目ID")
    
    # 任务类型和模型
    task_type: str = Field(..., description="任务类型")
    model_id: str = Field(..., description="模型ID")
    provider_id: str = Field(..., description="供应商ID")
    
    # 输入参数
    input_params: Dict[str, Any] = Field(..., description="输入参数")
    
    # 状态
    status: TaskStatus = Field(default=TaskStatus.PENDING)
    progress: float = Field(default=0, ge=0, le=100)
    
    # 重试
    retry_count: int = Field(default=0)
    max_retries: int = Field(default=3)
    
    # 优先级 (数字越小优先级越高)
    priority: int = Field(default=0)
    
    # 结果
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    
    # 供应商任务ID
    provider_request_id: Optional[str] = None
    
    # 时间戳
    created_at: datetime = Field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    scheduled_at: Optional[datetime] = None  # 重试调度时间


class DownloadTask(BaseModel):
    """下载任务"""
    id: str
    url: str
    target_dir: str
    filename: Optional[str] = None
    
    # 关联
    media_task_id: str
    
    # 状态
    status: str = "pending"  # pending, downloading, completed, failed
    retry_count: int = 0
    max_retries: int = 3
    
    # 验证
    expected_size: Optional[int] = None
    checksum: Optional[str] = None
    
    # 结果
    local_path: Optional[str] = None
    file_size: Optional[int] = None
    error_message: Optional[str] = None
    
    # 配置
    timeout: int = 120
    
    # 时间戳
    created_at: datetime = Field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
```

### 4.2 任务队列 (`queue/task_queue.py`)

```python
from typing import Optional, List
from datetime import datetime
from .models import TaskQueueItem
from services.media_generation.enums import TaskStatus

class TaskQueue:
    """任务队列管理器"""
    
    async def enqueue(self, task: TaskQueueItem) -> None:
        """
        将任务入队
        
        Args:
            task: 任务项
        """
        pass
    
    async def dequeue(self, limit: int = 1) -> List[TaskQueueItem]:
        """
        获取待处理任务
        
        Args:
            limit: 获取数量
            
        Returns:
            按优先级排序的待处理任务列表
        """
        pass
    
    async def get_task(self, task_id: str) -> Optional[TaskQueueItem]:
        """获取任务"""
        pass
    
    async def update_status(
        self,
        task_id: str,
        status: TaskStatus,
        progress: Optional[float] = None,
        result: Optional[dict] = None,
        error_message: Optional[str] = None
    ) -> bool:
        """更新任务状态"""
        pass
    
    async def cancel_task(self, task_id: str) -> bool:
        """取消任务"""
        pass
    
    async def reschedule_task(
        self,
        task_id: str,
        delay_seconds: float
    ) -> bool:
        """重新调度任务(用于重试)"""
        pass
    
    async def get_pending_count(self) -> int:
        """获取待处理任务数量"""
        pass
    
    async def get_running_count(self) -> int:
        """获取进行中任务数量"""
        pass
```

### 4.3 媒体工作器 (`queue/media_worker.py`)

```python
import asyncio
from typing import Optional
from datetime import datetime

from .task_queue import TaskQueue
from .models import TaskQueueItem
from .download_manager import DownloadManager
from services.media_generation.enums import TaskStatus
from providers.registry import provider_registry

class MediaWorker:
    """媒体生成工作器 - 消费任务队列"""
    
    def __init__(
        self,
        task_queue: TaskQueue,
        download_manager: DownloadManager,
        poll_interval: float = 5.0,
        batch_size: int = 3
    ):
        self.task_queue = task_queue
        self.download_manager = download_manager
        self.poll_interval = poll_interval
        self.batch_size = batch_size
        self._running = False
    
    async def start(self) -> None:
        """启动工作器"""
        self._running = True
        while self._running:
            try:
                await self._process_batch()
            except Exception as e:
                # 记录错误但继续运行
                print(f"Worker error: {e}")
            
            await asyncio.sleep(self.poll_interval)
    
    async def stop(self) -> None:
        """停止工作器"""
        self._running = False
    
    async def _process_batch(self) -> None:
        """处理一批任务"""
        # 1. 获取待处理任务
        tasks = await self.task_queue.dequeue(limit=self.batch_size)
        
        # 2. 并发处理
        if tasks:
            await asyncio.gather(
                *[self._process_task(task) for task in tasks],
                return_exceptions=True
            )
    
    async def _process_task(self, task: TaskQueueItem) -> None:
        """处理单个任务"""
        try:
            # 1. 更新状态为运行中
            await self.task_queue.update_status(
                task.id, TaskStatus.RUNNING
            )
            
            # 2. 获取供应商
            provider = provider_registry.get_provider(task.provider_id)
            if not provider:
                raise ValueError(f"Provider '{task.provider_id}' not found")
            
            # 3. 构建请求并执行
            from services.media_generation.models import MediaGenerationRequest
            request = MediaGenerationRequest(**task.input_params)
            result = await provider.generate(request, wait_for_result=True)
            
            # 4. 更新状态为已生成
            await self.task_queue.update_status(
                task.id, TaskStatus.GENERATED
            )
            
            # 5. 提交下载任务
            if result.success and result.assets:
                await self.task_queue.update_status(
                    task.id, TaskStatus.DOWNLOADING
                )
                
                for asset in result.assets:
                    local_path = await self.download_manager.download(
                        url=asset.url,
                        project_id=task.project_id,
                        task_id=task.id
                    )
                    asset.local_path = local_path
            
            # 6. 更新为完成
            await self.task_queue.update_status(
                task.id,
                TaskStatus.COMPLETED,
                result=result.model_dump()
            )
            
        except Exception as e:
            await self._handle_task_error(task, e)
    
    async def _handle_task_error(
        self,
        task: TaskQueueItem,
        error: Exception
    ) -> None:
        """处理任务错误"""
        if task.retry_count < task.max_retries:
            # 计算重试延迟 (指数退避)
            delay = 2 ** task.retry_count * 2  # 2s, 4s, 8s
            await self.task_queue.reschedule_task(task.id, delay)
        else:
            # 标记为失败
            await self.task_queue.update_status(
                task.id,
                TaskStatus.FAILED,
                error_message=str(error)
            )
```

### 4.4 下载管理器 (`queue/download_manager.py`)

```python
import asyncio
import aiohttp
import aiofiles
from pathlib import Path
from typing import Optional
from datetime import datetime
from dataclasses import dataclass

@dataclass
class DownloadConfig:
    """下载配置"""
    timeout: int = 120
    connect_timeout: int = 10
    read_timeout: int = 60
    
    max_retries: int = 3
    base_delay: float = 2.0
    max_delay: float = 60.0
    backoff_multiplier: float = 2.0
    jitter_range: float = 0.5
    
    chunk_size: int = 1024 * 1024  # 1MB
    max_concurrent: int = 5
    max_file_size: int = 500 * 1024 * 1024  # 500MB
    
    temp_dir: str = "/tmp/downloads"
    verify_checksum: bool = True
    cleanup_on_fail: bool = True


class DownloadManager:
    """下载管理器"""
    
    def __init__(self, config: Optional[DownloadConfig] = None):
        self.config = config or DownloadConfig()
        self._semaphore = asyncio.Semaphore(self.config.max_concurrent)
    
    async def download(
        self,
        url: str,
        project_id: Optional[str] = None,
        task_id: Optional[str] = None,
        filename: Optional[str] = None,
        expected_size: Optional[int] = None,
        checksum: Optional[str] = None
    ) -> str:
        """
        下载文件到本地
        
        Args:
            url: 远程文件URL
            project_id: 项目ID (用于组织目录)
            task_id: 任务ID (用于组织目录)
            filename: 自定义文件名
            expected_size: 预期文件大小
            checksum: 校验和
            
        Returns:
            str: 本地文件路径
        """
        async with self._semaphore:
            return await self._download_with_retry(
                url, project_id, task_id, filename,
                expected_size, checksum
            )
    
    async def _download_with_retry(
        self,
        url: str,
        project_id: Optional[str],
        task_id: Optional[str],
        filename: Optional[str],
        expected_size: Optional[int],
        checksum: Optional[str]
    ) -> str:
        """带重试的下载"""
        last_error = None
        
        for attempt in range(self.config.max_retries + 1):
            try:
                return await self._do_download(
                    url, project_id, task_id, filename,
                    expected_size, checksum
                )
            except Exception as e:
                last_error = e
                if attempt < self.config.max_retries:
                    delay = self._calculate_delay(attempt)
                    await asyncio.sleep(delay)
        
        raise last_error
    
    async def _do_download(
        self,
        url: str,
        project_id: Optional[str],
        task_id: Optional[str],
        filename: Optional[str],
        expected_size: Optional[int],
        checksum: Optional[str]
    ) -> str:
        """执行下载"""
        # 1. 准备目标路径
        target_dir = self._build_target_dir(project_id, task_id)
        target_dir.mkdir(parents=True, exist_ok=True)
        
        if not filename:
            filename = self._extract_filename(url)
        
        temp_path = Path(self.config.temp_dir) / f"{task_id}_{filename}"
        final_path = target_dir / filename
        
        # 2. 流式下载
        timeout = aiohttp.ClientTimeout(
            total=self.config.timeout,
            connect=self.config.connect_timeout,
            sock_read=self.config.read_timeout
        )
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as response:
                response.raise_for_status()
                
                total_size = int(response.headers.get('content-length', 0))
                if total_size > self.config.max_file_size:
                    raise FileSizeLimitExceeded(
                        f"File size {total_size} exceeds limit"
                    )
                
                downloaded = 0
                async with aiofiles.open(temp_path, 'wb') as f:
                    async for chunk in response.content.iter_chunked(
                        self.config.chunk_size
                    ):
                        await f.write(chunk)
                        downloaded += len(chunk)
        
        # 3. 验证
        if expected_size:
            actual_size = temp_path.stat().st_size
            if actual_size != expected_size:
                temp_path.unlink()
                raise FileSizeMismatchError(
                    f"Expected {expected_size}, got {actual_size}"
                )
        
        # 4. 移动到最终位置
        temp_path.rename(final_path)
        
        return str(final_path)
    
    def _build_target_dir(
        self,
        project_id: Optional[str],
        task_id: Optional[str]
    ) -> Path:
        """构建目标目录"""
        base = Path("output")
        if project_id:
            base = base / project_id
        if task_id:
            base = base / task_id
        return base
    
    def _extract_filename(self, url: str) -> str:
        """从URL提取文件名"""
        from urllib.parse import urlparse
        path = urlparse(url).path
        return Path(path).name or "downloaded_file"
    
    def _calculate_delay(self, attempt: int) -> float:
        """计算重试延迟 (指数退避 + 抖动)"""
        import random
        delay = min(
            self.config.base_delay * (self.config.backoff_multiplier ** attempt),
            self.config.max_delay
        )
        jitter = random.uniform(-self.config.jitter_range, self.config.jitter_range)
        return delay + jitter
```

---

## 五、API 层接口

### 5.1 媒体生成 API (`api/media_generation.py`)

```python
from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from typing import Optional
import json

from services.media_generation.service import MediaGenerationService
from services.media_generation.models import (
    MediaGenerationRequest,
    MediaGenerationResult,
    BatchGenerationRequest,
    TaskStatusResponse
)
from services.media_generation.exceptions import (
    ModelNotFoundError,
    ProviderNotAvailableError,
    TaskNotFoundError
)

router = APIRouter(prefix="/api/media", tags=["Media Generation"])
service = MediaGenerationService()


# ==================== 生成接口 ====================

@router.post("/generate", response_model=MediaGenerationResult)
async def generate(request: MediaGenerationRequest):
    """
    生成媒体内容
    
    - SYNC 模式: 阻塞等待并返回结果
    - QUEUE 模式: 立即返回 task_id，后续查询或订阅进度
    """
    try:
        return await service.generate(request)
    except ModelNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ProviderNotAvailableError as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.post("/generate/batch", response_model=list[MediaGenerationResult])
async def batch_generate(request: BatchGenerationRequest):
    """批量生成媒体内容"""
    try:
        return await service.batch_generate(request)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 任务查询接口 ====================

@router.get("/task/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(task_id: str):
    """查询任务状态"""
    try:
        return await service.get_task_status(task_id)
    except TaskNotFoundError:
        raise HTTPException(status_code=404, detail="Task not found")


@router.post("/task/{task_id}/cancel")
async def cancel_task(task_id: str):
    """取消任务"""
    success = await service.cancel_task(task_id)
    if not success:
        raise HTTPException(status_code=400, detail="Cannot cancel task")
    return {"message": "Task cancelled"}


# ==================== SSE 进度流 ====================

@router.get("/stream/{task_id}")
async def stream_task_progress(task_id: str):
    """
    SSE 实时进度推送
    
    事件类型:
    - task_started
    - task_progress
    - task_completed
    - task_failed
    """
    async def event_generator():
        async for event in service.stream_task_progress(task_id):
            yield f"event: {event['event']}\n"
            yield f"data: {json.dumps(event['data'])}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream"
    )


# ==================== 模型查询接口 ====================

@router.get("/models")
async def list_models(
    mode: Optional[str] = None,
    provider: Optional[str] = None
):
    """
    列出可用模型
    
    Args:
        mode: 过滤生成模式 (text_to_image, text_to_video, etc.)
        provider: 过滤供应商
    """
    from providers.registry import provider_registry
    from services.media_generation.enums import GenerationMode
    
    gen_mode = GenerationMode(mode) if mode else None
    models = provider_registry.list_models(mode=gen_mode, provider_id=provider)
    
    return {
        "models": [m.model_dump() for m in models]
    }


@router.get("/providers")
async def list_providers():
    """列出所有供应商"""
    from providers.registry import provider_registry
    
    providers = provider_registry.list_providers()
    return {
        "providers": [
            {
                "id": p.provider_id,
                "name": p.provider_name,
                "api_type": p.config.api_type,
                "is_available": p.config.is_available,
                "models": [m.model_id for m in p.list_models()]
            }
            for p in providers
        ]
    }
```

---

## 六、数据库模型

### 6.1 媒体任务表 (`models/media.py`)

```python
from sqlmodel import SQLModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum

class MediaTask(SQLModel, table=True):
    """媒体生成任务表"""
    __tablename__ = "media_tasks"
    
    id: str = Field(primary_key=True)
    project_id: Optional[str] = Field(default=None, index=True)
    
    # 任务信息
    task_type: str = Field(index=True)  # text_to_image, text_to_video, etc.
    model_id: str = Field(index=True)
    provider_id: str = Field(index=True)
    
    # 输入参数 (JSON)
    input_params: str = Field(default="{}")
    
    # 状态
    status: str = Field(default="pending", index=True)
    progress: float = Field(default=0)
    
    # 重试
    retry_count: int = Field(default=0)
    max_retries: int = Field(default=3)
    
    # 优先级
    priority: int = Field(default=0, index=True)
    
    # 供应商任务ID
    provider_request_id: Optional[str] = Field(default=None)
    
    # 结果 (JSON)
    result: Optional[str] = Field(default=None)
    error_message: Optional[str] = Field(default=None)
    
    # 时间戳
    created_at: datetime = Field(default_factory=datetime.now, index=True)
    started_at: Optional[datetime] = Field(default=None)
    completed_at: Optional[datetime] = Field(default=None)
    scheduled_at: Optional[datetime] = Field(default=None, index=True)


class MediaAssetRecord(SQLModel, table=True):
    """媒体素材记录表"""
    __tablename__ = "media_assets"
    
    id: str = Field(primary_key=True)
    task_id: str = Field(index=True, foreign_key="media_tasks.id")
    project_id: Optional[str] = Field(default=None, index=True)
    
    # 文件信息
    url: str
    local_path: Optional[str] = Field(default=None)
    media_type: str  # image, video
    
    # 元数据
    width: Optional[int] = Field(default=None)
    height: Optional[int] = Field(default=None)
    duration: Optional[float] = Field(default=None)
    file_size: Optional[int] = Field(default=None)
    
    # 时间戳
    created_at: datetime = Field(default_factory=datetime.now)


class DownloadRecord(SQLModel, table=True):
    """下载记录表"""
    __tablename__ = "download_records"
    
    id: str = Field(primary_key=True)
    task_id: str = Field(index=True, foreign_key="media_tasks.id")
    
    # 下载信息
    url: str
    target_path: str
    filename: str
    
    # 状态
    status: str = Field(default="pending", index=True)
    retry_count: int = Field(default=0)
    
    # 结果
    local_path: Optional[str] = Field(default=None)
    file_size: Optional[int] = Field(default=None)
    error_message: Optional[str] = Field(default=None)
    
    # 时间戳
    created_at: datetime = Field(default_factory=datetime.now)
    started_at: Optional[datetime] = Field(default=None)
    completed_at: Optional[datetime] = Field(default=None)
```

---

## 七、异常定义

### 7.1 异常类 (`services/media_generation/exceptions.py`)

```python
class MediaGenerationError(Exception):
    """媒体生成基础异常"""
    pass


class ModelNotFoundError(MediaGenerationError):
    """模型不存在"""
    pass


class ProviderNotAvailableError(MediaGenerationError):
    """供应商不可用"""
    pass


class TaskNotFoundError(MediaGenerationError):
    """任务不存在"""
    pass


class GenerationTimeoutError(MediaGenerationError):
    """生成超时"""
    pass


class ProviderAPIError(MediaGenerationError):
    """供应商 API 错误"""
    def __init__(self, message: str, status_code: int = None, raw_response: dict = None):
        super().__init__(message)
        self.status_code = status_code
        self.raw_response = raw_response


class DownloadError(MediaGenerationError):
    """下载错误基类"""
    pass


class DownloadTimeoutError(DownloadError):
    """下载超时"""
    pass


class FileSizeLimitExceeded(DownloadError):
    """文件大小超限"""
    pass


class FileSizeMismatchError(DownloadError):
    """文件大小不匹配"""
    pass


class ChecksumMismatchError(DownloadError):
    """校验和不匹配"""
    pass
```

---

## 八、供应商实现示例

### 8.1 Seedance 供应商示例 (`providers/seedance/provider.py`)

```python
from typing import Dict, Any, Optional
import httpx
from datetime import datetime

from providers.base import BaseProvider
from services.media_generation.models import (
    MediaGenerationRequest,
    MediaGenerationResult,
    MediaAsset,
    ProviderInfo,
    ModelInfo,
    ProviderConfig,
    ModelConfig
)
from services.media_generation.enums import TaskStatus, ProviderApiType
from services.media_generation.exceptions import ProviderAPIError


class SeedanceProvider(BaseProvider):
    """Seedance 视频供应商"""
    
    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.api_base = config.api_base_url
        self.api_type = ProviderApiType.ASYNC
    
    async def generate(
        self,
        request: MediaGenerationRequest,
        wait_for_result: bool = True
    ) -> MediaGenerationResult:
        """统一生成入口"""
        # 提交任务
        request_id = await self.async_submit(request)
        
        if wait_for_result:
            # 等待结果
            return await self.async_wait(request_id)
        else:
            # 返回任务ID
            model = self.get_model(request.model)
            return MediaGenerationResult(
                task_id=request_id,
                status=TaskStatus.RUNNING,
                success=True,
                assets=[],
                provider=ProviderInfo(
                    provider_id=self.provider_id,
                    provider_name=self.provider_name
                ),
                model=ModelInfo(
                    model_id=model.model_id,
                    model_name=model.model_name,
                    quality_tier=model.quality_tier
                )
            )
    
    async def async_submit(
        self,
        request: MediaGenerationRequest
    ) -> str:
        """提交任务"""
        model = self.get_model(request.model)
        payload = self._build_request_payload(request, model)
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.api_base}/submit",
                json=payload,
                headers=self._get_headers()
            )
            response.raise_for_status()
            data = response.json()
            return data["request_id"]
    
    async def async_query(
        self,
        request_id: str
    ) -> MediaGenerationResult:
        """查询任务状态"""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.api_base}/status/{request_id}",
                headers=self._get_headers()
            )
            response.raise_for_status()
            return self._parse_response(response.json(), None)
    
    async def async_wait(
        self,
        request_id: str,
        poll_interval: float = 5.0,
        max_wait: float = 300.0
    ) -> MediaGenerationResult:
        """轮询等待结果"""
        import asyncio
        
        start_time = datetime.now()
        while True:
            result = await self.async_query(request_id)
            
            if result.status in [TaskStatus.COMPLETED, TaskStatus.FAILED]:
                return result
            
            elapsed = (datetime.now() - start_time).total_seconds()
            if elapsed > max_wait:
                raise GenerationTimeoutError(
                    f"Timeout waiting for request {request_id}"
                )
            
            await asyncio.sleep(poll_interval)
    
    def _build_request_payload(
        self,
        request: MediaGenerationRequest,
        model: ModelConfig
    ) -> Dict[str, Any]:
        """构建请求参数"""
        payload = {
            "model_name": model.model_id,
            "prompt": request.prompt,
            "duration": request.duration or 5,
        }
        
        if request.image_url:
            payload["image_url"] = request.image_url
        
        if request.negative_prompt:
            payload["negative_prompt"] = request.negative_prompt
        
        if request.seed:
            payload["seed"] = request.seed
        
        if request.aspect_ratio:
            payload["aspect_ratio"] = request.aspect_ratio
        
        return payload
    
    def _parse_response(
        self,
        raw_response: Dict[str, Any],
        request: Optional[MediaGenerationRequest]
    ) -> MediaGenerationResult:
        """解析响应"""
        status_map = {
            "IN_QUEUE": TaskStatus.PENDING,
            "IN_PROGRESS": TaskStatus.RUNNING,
            "COMPLETED": TaskStatus.COMPLETED,
            "FAILED": TaskStatus.FAILED
        }
        
        status = status_map.get(
            raw_response.get("status"),
            TaskStatus.RUNNING
        )
        
        assets = []
        if status == TaskStatus.COMPLETED:
            video_url = raw_response.get("video", {}).get("url")
            if video_url:
                assets.append(MediaAsset(
                    id=raw_response.get("request_id", ""),
                    url=video_url,
                    media_type="video",
                    duration=raw_response.get("video", {}).get("duration")
                ))
        
        return MediaGenerationResult(
            task_id=raw_response.get("request_id", ""),
            status=status,
            success=status == TaskStatus.COMPLETED,
            assets=assets,
            provider=ProviderInfo(
                provider_id=self.provider_id,
                provider_name=self.provider_name
            ),
            model=ModelInfo(
                model_id=raw_response.get("model", ""),
                model_name=raw_response.get("model", ""),
                quality_tier=QualityTier.HIGH
            ),
            error_message=raw_response.get("error") if status == TaskStatus.FAILED else None
        )
    
    def _get_headers(self) -> Dict[str, str]:
        """获取请求头"""
        import os
        return {
            "Authorization": f"Key {os.getenv('FAL_KEY')}",
            "Content-Type": "application/json"
        }
```

---

## 九、配置文件

### 9.1 供应商配置 (`data/media_providers.json`)

```json
{
  "providers": [
    {
      "provider_id": "seedream",
      "provider_name": "Seedream (即梦)",
      "api_type": "sync",
      "api_base_url": "https://api.sora2.pub/v1/va/sync/predictions",
      "is_available": true,
      "models": [
        {
          "model_id": "seedream-4.5",
          "model_name": "Seedream 4.5",
          "modes": ["text_to_image", "image_to_image"],
          "quality_tier": "high",
          "quality_score": 8.5,
          "avg_time_seconds": 15,
          "cost_per_unit": 0.02,
          "is_default": true,
          "is_available": true
        },
        {
          "model_id": "seedream-4.0",
          "model_name": "Seedream 4.0",
          "modes": ["text_to_image", "image_to_image"],
          "quality_tier": "standard",
          "quality_score": 7.5,
          "avg_time_seconds": 8,
          "cost_per_unit": 0.01,
          "is_default": false,
          "is_available": true
        }
      ]
    },
    {
      "provider_id": "seedance",
      "provider_name": "Seedance",
      "api_type": "async",
      "api_base_url": "https://queue.fal.run/fal-ai/seedance",
      "is_available": true,
      "models": [
        {
          "model_id": "seedance-1.5-pro",
          "model_name": "Seedance 1.5 Pro",
          "modes": ["text_to_video", "image_to_video"],
          "quality_tier": "high",
          "quality_score": 9.0,
          "avg_time_seconds": 120,
          "cost_per_unit": 0.10,
          "is_default": true,
          "is_available": true,
          "max_duration": 10,
          "supported_resolutions": ["480p", "720p", "1080p"],
          "supports_audio": true
        },
        {
          "model_id": "seedance-1.0-fast",
          "model_name": "Seedance 1.0 Fast",
          "modes": ["text_to_video", "image_to_video"],
          "quality_tier": "standard",
          "quality_score": 7.5,
          "avg_time_seconds": 45,
          "cost_per_unit": 0.05,
          "is_default": false,
          "is_available": true,
          "max_duration": 5,
          "supported_resolutions": ["480p", "720p"]
        }
      ]
    },
    {
      "provider_id": "sora2",
      "provider_name": "Sora2",
      "api_type": "async",
      "api_base_url": "https://api.dyuapi.com/v1/videos",
      "is_available": true,
      "models": [
        {
          "model_id": "sora2-portrait",
          "model_name": "Sora2 Portrait (9:16)",
          "modes": ["text_to_video", "image_to_video"],
          "quality_tier": "high",
          "quality_score": 8.5,
          "avg_time_seconds": 90,
          "cost_per_unit": 0.08,
          "is_default": true,
          "is_available": true,
          "max_duration": 10
        },
        {
          "model_id": "sora2-landscape",
          "model_name": "Sora2 Landscape (16:9)",
          "modes": ["text_to_video", "image_to_video"],
          "quality_tier": "high",
          "quality_score": 8.5,
          "avg_time_seconds": 90,
          "cost_per_unit": 0.08,
          "is_default": false,
          "is_available": true,
          "max_duration": 10
        },
        {
          "model_id": "sora2-pro-portrait-25s",
          "model_name": "Sora2 Pro Portrait 25s",
          "modes": ["text_to_video", "image_to_video"],
          "quality_tier": "ultra",
          "quality_score": 9.5,
          "avg_time_seconds": 180,
          "cost_per_unit": 0.25,
          "is_default": false,
          "is_available": true,
          "max_duration": 25
        }
      ]
    },
    {
      "provider_id": "replicate",
      "provider_name": "Replicate",
      "api_type": "async",
      "api_base_url": "https://api.replicate.com/v1",
      "is_available": true,
      "models": [
        {
          "model_id": "flux-1.1-pro",
          "model_name": "FLUX 1.1 Pro",
          "modes": ["text_to_image"],
          "quality_tier": "ultra",
          "quality_score": 9.0,
          "avg_time_seconds": 30,
          "cost_per_unit": 0.04,
          "is_default": true,
          "is_available": true
        },
        {
          "model_id": "flux-schnell",
          "model_name": "FLUX Schnell",
          "modes": ["text_to_image"],
          "quality_tier": "draft",
          "quality_score": 7.0,
          "avg_time_seconds": 5,
          "cost_per_unit": 0.003,
          "is_default": false,
          "is_available": true
        },
        {
          "model_id": "sdxl",
          "model_name": "Stable Diffusion XL",
          "modes": ["text_to_image", "image_to_image"],
          "quality_tier": "standard",
          "quality_score": 7.5,
          "avg_time_seconds": 20,
          "cost_per_unit": 0.0023,
          "is_default": false,
          "is_available": true
        }
      ]
    }
  ]
}
```

---

## 十、使用示例

### 10.1 同步生成图片

```python
import httpx

# 同步生成图片
response = httpx.post(
    "http://localhost:8000/api/media/generate",
    json={
        "prompt": "一只可爱的猫咪在阳光下玩耍",
        "model": "seedream-4.5",
        "mode": "text_to_image",
        "execution_mode": "sync",
        "width": 1024,
        "height": 1024
    }
)

result = response.json()
print(f"Status: {result['status']}")
print(f"Image URL: {result['assets'][0]['url']}")
print(f"Local Path: {result['assets'][0]['local_path']}")
```

### 10.2 异步生成视频 (队列模式)

```python
import httpx
import sseclient

# 1. 提交任务
response = httpx.post(
    "http://localhost:8000/api/media/generate",
    json={
        "prompt": "一个女孩在海边奔跑，阳光明媚",
        "model": "seedance-1.5-pro",
        "mode": "text_to_video",
        "execution_mode": "queue",
        "duration": 5
    }
)

result = response.json()
task_id = result["task_id"]
print(f"Task ID: {task_id}")

# 2. 订阅 SSE 进度
with httpx.stream(
    "GET",
    f"http://localhost:8000/api/media/stream/{task_id}"
) as response:
    client = sseclient.SSEClient(response)
    for event in client.events():
        print(f"Event: {event.event}")
        print(f"Data: {event.data}")
        
        if event.event in ["task_completed", "task_failed"]:
            break
```

### 10.3 查询可用模型

```python
import httpx

# 查询所有视频模型
response = httpx.get(
    "http://localhost:8000/api/media/models",
    params={"mode": "text_to_video"}
)

models = response.json()["models"]
for model in models:
    print(f"{model['model_id']}: {model['model_name']} ({model['quality_tier']})")
```

---

## 相关文档

- [统一媒体生成架构 - 流程图](./媒体生成架构图.md) - 可视化架构图
- [统一媒体生成架构设计](./unified_media_generation_architecture.md) - 完整设计文档
- [API 开发规范](./api_development_rules.md) - API 层开发规范
- [Agent 开发指南](./agent_development_guide.md) - Agent 开发规范

