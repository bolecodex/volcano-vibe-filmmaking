# 媒体生成供应商实现方案

> 本文档定义了统一媒体生成架构中供应商层（Provider Layer）的实现方案和工具调用抽象。

---

## 1. 执行概览

### 1.1 目标

根据 `媒体生成架构图.md` 中的设计，实现：

1. **统一的供应商抽象基类** - 所有供应商实现相同的接口
2. **标准化的工具调用模式** - 每个供应商提供 `sync_generate` / `async_submit` / `async_query` 三种方法
3. **供应商注册表** - 管理所有供应商和模型的元数据
4. **Provider Router** - 根据 `model_id` 自动路由到对应供应商

### 1.2 实现阶段

| 阶段 | 内容 | 文件位置 |
|------|------|----------|
| Phase 1 | 数据模型定义 | `backend/services/media/models.py` |
| Phase 2 | Provider 基类抽象 | `backend/services/media/base_provider.py` |
| Phase 3 | 具体供应商实现 | `backend/services/media/providers/{provider}/` |
| Phase 4 | Provider Registry | `backend/services/media/registry.py` |
| Phase 5 | MediaGenerationService | `backend/services/media/service.py` |
| Phase 6 | API 接口集成 | `backend/api/media_api.py` |

---

## 2. 目录结构

```
backend/services/media/
├── __init__.py                     # 模块导出
├── models.py                       # 数据模型定义
├── base_provider.py                # Provider 抽象基类
├── registry.py                     # 供应商注册表
├── service.py                      # MediaGenerationService 统一服务
├── download_manager.py             # 下载管理器
├── providers/                      # 具体供应商实现
│   ├── __init__.py                 # 导出所有 Provider
│   │
│   ├── seedream/                   # 即梦图片 (同步)
│   │   ├── __init__.py
│   │   ├── provider.py             # SeedreamProvider 实现
│   │   ├── models.py               # 供应商特定数据模型
│   │   └── config.py               # API 配置常量
│   │
│   ├── seedance/                   # Seedance 视频 (异步)
│   │   ├── __init__.py
│   │   ├── provider.py             # SeedanceProvider 实现
│   │   ├── models.py               # 供应商特定数据模型
│   │   └── config.py               # API 端点配置
│   │
│   ├── sora2/                      # Sora2 视频 (异步)
│   │   ├── __init__.py
│   │   ├── provider.py             # Sora2Provider 实现
│   │   ├── models.py               # 供应商特定数据模型
│   │   └── config.py               # API 配置
│   │
│   └── replicate/                  # Replicate 图片 (异步)
│       ├── __init__.py
│       ├── provider.py             # ReplicateProvider 实现
│       ├── models.py               # 供应商特定数据模型
│       └── config.py               # 模型端点映射
│
└── config/
    └── providers.yaml              # 全局供应商配置文件
```

---

## 3. 数据模型设计

### 3.1 核心枚举

```python
# backend/services/media/models.py

from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime


class MediaType(str, Enum):
    """媒体类型"""
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"


class GenerationMode(str, Enum):
    """生成模式"""
    # 图片生成
    TEXT_TO_IMAGE = "t2i"
    IMAGE_TO_IMAGE = "i2i"
    # 视频生成
    TEXT_TO_VIDEO = "t2v"
    IMAGE_TO_VIDEO = "i2v"
    # 音频/语音生成
    TEXT_TO_SPEECH = "tts"      # 文字转语音
    TEXT_TO_AUDIO = "t2a"       # 文字生成音效/音乐
    VOICE_CLONE = "vc"          # 声音克隆


class ApiType(str, Enum):
    """API 调用类型 - 关键区分"""
    SYNC = "sync"           # 同步：调用后直接返回结果
    ASYNC = "async"         # 异步：提交后返回 request_id，需要轮询


class TaskStatus(str, Enum):
    """任务状态"""
    PENDING = "pending"           # 待处理
    RUNNING = "running"           # 生成中
    GENERATED = "generated"       # 已生成（远程 URL）
    DOWNLOADING = "downloading"   # 下载中
    COMPLETED = "completed"       # 已完成（本地路径）
    FAILED = "failed"             # 失败
    CANCELLED = "cancelled"       # 已取消


class ExecutionMode(str, Enum):
    """执行模式"""
    SYNC = "sync"       # 同步执行：阻塞等待结果
    QUEUE = "queue"     # 队列执行：入队后立即返回 task_id
```

### 3.2 请求与响应模型

```python
class MediaGenerationRequest(BaseModel):
    """统一媒体生成请求"""
    
    # === 必填参数 ===
    prompt: str = Field(..., description="生成提示词")
    model: str = Field(..., description="模型 ID，如 'seedream-4.5'")
    
    # === 生成模式 ===
    mode: GenerationMode = Field(
        default=GenerationMode.TEXT_TO_IMAGE,
        description="生成模式"
    )
    
    # === 输入素材（i2i/i2v 时使用）===
    input_image: Optional[str] = Field(None, description="输入图片 URL")
    input_images: List[str] = Field(default_factory=list, description="多输入图片")
    
    # === 输出参数 ===
    aspect_ratio: str = Field(default="1:1", description="宽高比")
    size: str = Field(default="2K", description="尺寸规格")
    
    # === 视频特定参数 ===
    duration: str = Field(default="5", description="视频时长(秒)")
    resolution: str = Field(default="720p", description="分辨率")
    generate_audio: bool = Field(default=True, description="是否生成音频")
    
    # === 执行模式 ===
    execution_mode: ExecutionMode = Field(
        default=ExecutionMode.QUEUE,
        description="执行模式：sync(同步等待) / queue(入队异步)"
    )
    wait_for_result: bool = Field(
        default=False, 
        description="异步 API 时是否轮询等待结果"
    )
    
    # === 关联信息 ===
    project_id: Optional[str] = Field(None, description="项目 ID")
    entity_type: Optional[str] = Field(None, description="实体类型")
    entity_id: Optional[int] = Field(None, description="实体 ID")
    asset_id: Optional[str] = Field(None, description="素材 ID")
    
    # === 额外参数（供应商特定）===
    extra_params: Dict[str, Any] = Field(default_factory=dict)


class GeneratedAsset(BaseModel):
    """生成的素材"""
    id: str = Field(..., description="素材 ID")
    url: str = Field(..., description="远程 URL")
    local_path: Optional[str] = Field(None, description="本地路径")
    
    media_type: MediaType = Field(..., description="媒体类型")
    width: Optional[int] = None
    height: Optional[int] = None
    duration: Optional[float] = None
    file_format: Optional[str] = None
    file_size: Optional[int] = None


class ProviderInfo(BaseModel):
    """供应商信息"""
    provider_id: str
    provider_name: str


class ModelInfo(BaseModel):
    """模型信息"""
    model_id: str
    model_name: str
    quality_tier: str = "standard"


class CostInfo(BaseModel):
    """成本信息"""
    credits_used: Optional[float] = None
    estimated_cost_usd: Optional[float] = None


class MediaGenerationResult(BaseModel):
    """媒体生成结果"""
    
    # === 任务标识 ===
    task_id: str = Field(..., description="内部任务 ID")
    request_id: Optional[str] = Field(None, description="供应商返回的原始 ID")
    
    # === 状态 ===
    status: TaskStatus = Field(..., description="任务状态")
    success: bool = Field(..., description="是否成功")
    progress: Optional[float] = Field(None, description="进度百分比")
    
    # === 结果 ===
    assets: List[GeneratedAsset] = Field(default_factory=list)
    
    # === 供应商和模型 ===
    provider: Optional[ProviderInfo] = None
    model: Optional[ModelInfo] = None
    
    # === 时间 ===
    created_at: datetime = Field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    elapsed_seconds: Optional[float] = None
    
    # === 成本 ===
    cost: Optional[CostInfo] = None
    
    # === 错误 ===
    error_code: Optional[str] = None
    error_message: Optional[str] = None
```

---

## 4. Provider 基类抽象

### 4.1 BaseProvider 设计

```python
# backend/services/media/base_provider.py

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List
from .models import (
    MediaGenerationRequest, MediaGenerationResult,
    GeneratedAsset, TaskStatus, ApiType, MediaType
)


class BaseProvider(ABC):
    """
    媒体生成供应商抽象基类
    
    所有供应商必须实现以下核心方法：
    - get_provider_info(): 返回供应商元信息
    - get_supported_models(): 返回支持的模型列表
    - generate(): 统一生成入口
    
    根据 api_type 类型，供应商需要实现不同的内部方法：
    - SYNC 类型：实现 _do_sync_generate()
    - ASYNC 类型：实现 _do_async_submit() + _do_async_query()
    """
    
    # ========================================================================
    #                              供应商元信息
    # ========================================================================
    
    @property
    @abstractmethod
    def provider_id(self) -> str:
        """供应商唯一标识"""
        pass
    
    @property
    @abstractmethod
    def provider_name(self) -> str:
        """供应商显示名称"""
        pass
    
    @property
    @abstractmethod
    def api_type(self) -> ApiType:
        """API 类型：SYNC 或 ASYNC"""
        pass
    
    @property
    @abstractmethod
    def media_type(self) -> MediaType:
        """媒体类型：IMAGE / VIDEO / AUDIO"""
        pass
    
    @abstractmethod
    def get_supported_models(self) -> List[Dict[str, Any]]:
        """
        返回支持的模型列表
        
        Returns:
            List[Dict]: 每个模型的配置信息
            [
                {
                    "model_id": "seedream-4.5",
                    "model_name": "即梦 4.5",
                    "is_default": True,
                    "api_type": "sync",
                    "supported_modes": ["t2i", "i2i"],
                    "quality_tier": "high",
                    "avg_time": 15,
                    "cost_per_unit": 0.02
                }
            ]
        """
        pass
    
    def get_model_config(self, model_id: str) -> Optional[Dict[str, Any]]:
        """获取指定模型的配置"""
        for model in self.get_supported_models():
            if model["model_id"] == model_id:
                return model
        return None
    
    def is_model_supported(self, model_id: str) -> bool:
        """检查是否支持指定模型"""
        return self.get_model_config(model_id) is not None
    
    # ========================================================================
    #                              统一生成入口
    # ========================================================================
    
    def generate(
        self,
        request: MediaGenerationRequest,
        wait_for_result: bool = True,
        timeout: int = 600,
        poll_interval: int = 5,
    ) -> MediaGenerationResult:
        """
        统一生成入口
        
        根据 api_type 自动选择同步或异步调用方式。
        
        Args:
            request: 生成请求
            wait_for_result: 异步 API 时是否等待结果
            timeout: 等待超时时间（秒）
            poll_interval: 轮询间隔（秒）
        
        Returns:
            MediaGenerationResult: 生成结果
        """
        # 验证模型
        if not self.is_model_supported(request.model):
            return self._error_result(
                f"模型 {request.model} 不被 {self.provider_name} 支持"
            )
        
        # 根据 API 类型调用不同方法
        if self.api_type == ApiType.SYNC:
            # 同步 API：直接调用并返回结果
            return self._do_sync_generate(request)
        else:
            # 异步 API：提交任务
            submit_result = self._do_async_submit(request)
            
            if not submit_result.success:
                return submit_result
            
            if not wait_for_result:
                # 不等待，直接返回 task_id
                return submit_result
            
            # 轮询等待结果
            return self._wait_for_completion(
                request_id=submit_result.request_id,
                timeout=timeout,
                poll_interval=poll_interval,
                initial_result=submit_result,
            )
    
    # ========================================================================
    #                              同步生成（SYNC API）
    # ========================================================================
    
    def _do_sync_generate(
        self, 
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """
        同步生成 - 子类实现
        
        调用同步 API，阻塞等待直到返回结果。
        适用于：Seedream 图片等快速响应的 API。
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} 是 SYNC 类型但未实现 _do_sync_generate"
        )
    
    # ========================================================================
    #                              异步生成（ASYNC API）
    # ========================================================================
    
    def _do_async_submit(
        self, 
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """
        异步提交 - 子类实现
        
        提交生成任务，立即返回 request_id。
        适用于：Seedance/Sora2 视频等耗时任务。
        
        Returns:
            MediaGenerationResult: 包含 request_id，status=RUNNING
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} 是 ASYNC 类型但未实现 _do_async_submit"
        )
    
    def _do_async_query(
        self, 
        request_id: str
    ) -> MediaGenerationResult:
        """
        异步查询 - 子类实现
        
        查询任务状态和结果。
        
        Args:
            request_id: 供应商返回的任务 ID
        
        Returns:
            MediaGenerationResult: 当前状态
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} 是 ASYNC 类型但未实现 _do_async_query"
        )
    
    def _wait_for_completion(
        self,
        request_id: str,
        timeout: int = 600,
        poll_interval: int = 5,
        initial_result: Optional[MediaGenerationResult] = None,
    ) -> MediaGenerationResult:
        """
        轮询等待异步任务完成
        
        Args:
            request_id: 任务 ID
            timeout: 超时时间（秒）
            poll_interval: 轮询间隔（秒）
            initial_result: 初始结果（用于保留 task_id 等信息）
        
        Returns:
            MediaGenerationResult: 最终结果
        """
        import time
        from datetime import datetime
        
        start_time = time.time()
        task_id = initial_result.task_id if initial_result else request_id
        
        while time.time() - start_time < timeout:
            result = self._do_async_query(request_id)
            result.task_id = task_id
            
            if result.status in (TaskStatus.COMPLETED, TaskStatus.GENERATED):
                result.elapsed_seconds = round(time.time() - start_time, 1)
                return result
            
            if result.status == TaskStatus.FAILED:
                return result
            
            time.sleep(poll_interval)
        
        # 超时
        return MediaGenerationResult(
            task_id=task_id,
            request_id=request_id,
            status=TaskStatus.FAILED,
            success=False,
            error_code="TIMEOUT",
            error_message=f"任务超时 ({timeout}秒)",
        )
    
    # ========================================================================
    #                              辅助方法
    # ========================================================================
    
    def _error_result(
        self, 
        message: str, 
        code: str = "PROVIDER_ERROR"
    ) -> MediaGenerationResult:
        """创建错误结果"""
        import uuid
        return MediaGenerationResult(
            task_id=str(uuid.uuid4()),
            status=TaskStatus.FAILED,
            success=False,
            error_code=code,
            error_message=message,
        )
    
    def _build_provider_info(self) -> Dict[str, str]:
        """构建供应商信息"""
        return {
            "provider_id": self.provider_id,
            "provider_name": self.provider_name,
        }
    
    def _build_model_info(self, model_id: str) -> Dict[str, Any]:
        """构建模型信息"""
        config = self.get_model_config(model_id)
        return {
            "model_id": model_id,
            "model_name": config.get("model_name", model_id) if config else model_id,
            "quality_tier": config.get("quality_tier", "standard") if config else "standard",
        }
```

---

## 5. 具体供应商实现

### 5.1 Seedream Provider（同步图片）

```python
# backend/services/media/providers/seedream/provider.py

import os
import json
import requests
from typing import List, Dict, Any
from ..base_provider import BaseProvider
from ..models import (
    MediaGenerationRequest, MediaGenerationResult,
    GeneratedAsset, TaskStatus, ApiType, MediaType
)


class SeedreamProvider(BaseProvider):
    """
    即梦 (Seedream) 图片生成供应商
    
    特点：
    - 同步 API：调用后直接返回结果
    - 支持 text_to_image 和 image_to_image
    """
    
    # API 配置
    API_URL = "https://api.sora2.pub/v1/va/sync/predictions"
    API_KEY_ENV = "SEEDREAM_API_KEY"
    
    @property
    def provider_id(self) -> str:
        return "seedream"
    
    @property
    def provider_name(self) -> str:
        return "即梦"
    
    @property
    def api_type(self) -> ApiType:
        return ApiType.SYNC
    
    @property
    def media_type(self) -> MediaType:
        return MediaType.IMAGE
    
    def get_supported_models(self) -> List[Dict[str, Any]]:
        return [
            {
                "model_id": "seedream-4.5",
                "model_name": "即梦 4.5",
                "is_default": True,
                "api_type": "sync",
                "supported_modes": ["t2i", "i2i"],
                "supported_aspect_ratios": ["1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3"],
                "quality_tier": "high",
                "quality_score": 8.5,
                "avg_time": 15,
                "cost_per_unit": 0.02,
            },
            {
                "model_id": "seedream-4.0",
                "model_name": "即梦 4.0",
                "is_default": False,
                "api_type": "sync",
                "supported_modes": ["t2i", "i2i"],
                "quality_tier": "standard",
                "quality_score": 7.5,
                "avg_time": 8,
                "cost_per_unit": 0.01,
                "is_fast": True,
            },
        ]
    
    def _do_sync_generate(
        self, 
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """同步生成图片"""
        import uuid
        import time
        
        task_id = str(uuid.uuid4())
        start_time = time.time()
        
        api_key = os.environ.get(self.API_KEY_ENV, "")
        if not api_key:
            return self._error_result(f"未设置 {self.API_KEY_ENV} 环境变量")
        
        # 构建请求
        model_mapping = {
            "seedream-4.5": "jimeng4.5",
            "seedream-4.0": "jimeng4.0",
        }
        
        payload = {
            "model": model_mapping.get(request.model, "jimeng4.5"),
            "prompt": request.prompt,
            "aspect_ratio": request.aspect_ratio,
            "image_size": request.extra_params.get("image_size", "1024"),
        }
        
        # 图生图模式
        if request.input_image:
            payload["image_urls"] = [request.input_image]
        
        try:
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }
            
            response = requests.post(
                self.API_URL,
                headers=headers,
                json=payload,
                timeout=120,
            )
            response.raise_for_status()
            data = response.json()
            
            # 解析响应
            images = data.get("data", {}).get("images", [])
            if not images:
                return self._error_result("未返回图片")
            
            assets = []
            for idx, img in enumerate(images):
                url = img.get("url", "") if isinstance(img, dict) else str(img)
                assets.append(GeneratedAsset(
                    id=f"{task_id}_{idx}",
                    url=url,
                    media_type=MediaType.IMAGE,
                    file_format="png",
                ))
            
            elapsed = round(time.time() - start_time, 1)
            
            return MediaGenerationResult(
                task_id=task_id,
                status=TaskStatus.GENERATED,
                success=True,
                assets=assets,
                provider=self._build_provider_info(),
                model=self._build_model_info(request.model),
                elapsed_seconds=elapsed,
            )
            
        except requests.exceptions.Timeout:
            return self._error_result("请求超时", "TIMEOUT")
        except requests.exceptions.HTTPError as e:
            return self._error_result(f"HTTP 错误: {e.response.status_code}", "HTTP_ERROR")
        except Exception as e:
            return self._error_result(str(e))
```

**Seedream 目录 `__init__.py`**:

```python
# backend/services/media/providers/seedream/__init__.py

from .provider import SeedreamProvider
from .config import SEEDREAM_CONFIG

__all__ = ["SeedreamProvider", "SEEDREAM_CONFIG"]
```

**Seedream 配置 `config.py`**:

```python
# backend/services/media/providers/seedream/config.py

SEEDREAM_CONFIG = {
    "provider_id": "seedream",
    "provider_name": "即梦",
    "api_url": "https://api.sora2.pub/v1/va/sync/predictions",
    "api_key_env": "SEEDREAM_API_KEY",
    "api_type": "sync",
    "media_type": "image",
    
    "model_mapping": {
        "seedream-4.5": "jimeng4.5",
        "seedream-4.0": "jimeng4.0",
    },
    
    "models": [
        {
            "model_id": "seedream-4.5",
            "model_name": "即梦 4.5",
            "is_default": True,
            "quality_tier": "high",
            "avg_time": 15,
            "cost_per_unit": 0.02,
        },
        {
            "model_id": "seedream-4.0",
            "model_name": "即梦 4.0",
            "quality_tier": "standard",
            "avg_time": 8,
            "cost_per_unit": 0.01,
            "is_fast": True,
        },
    ]
}
```

### 5.2 Seedance Provider（异步视频）

```python
# backend/services/media/providers/seedance/provider.py

import os
import json
import time
import requests
from typing import List, Dict, Any, Optional
from ..base_provider import BaseProvider
from ..models import (
    MediaGenerationRequest, MediaGenerationResult,
    GeneratedAsset, TaskStatus, ApiType, MediaType
)


class SeedanceProvider(BaseProvider):
    """
    Seedance 视频生成供应商 (via FAL.ai)
    
    特点：
    - 异步队列 API：提交后返回 request_id，需要轮询
    - 支持 text_to_video 和 image_to_video
    """
    
    # API 配置
    FAL_QUEUE_URL = "https://queue.fal.run"
    API_KEY_ENV = "FAL_KEY"
    
    # 端点映射
    ENDPOINTS = {
        "seedance-1.5-pro": {
            "t2v": "fal-ai/bytedance/seedance/v1.5/pro/text-to-video",
            "i2v": "fal-ai/bytedance/seedance/v1.5/pro/image-to-video",
        },
        "seedance-1.0-fast": {
            "t2v": "fal-ai/bytedance/seedance/v1/pro/fast/text-to-video",
            "i2v": "fal-ai/bytedance/seedance/v1/pro/fast/image-to-video",
        },
    }
    
    @property
    def provider_id(self) -> str:
        return "seedance"
    
    @property
    def provider_name(self) -> str:
        return "Seedance"
    
    @property
    def api_type(self) -> ApiType:
        return ApiType.ASYNC
    
    @property
    def media_type(self) -> MediaType:
        return MediaType.VIDEO
    
    def get_supported_models(self) -> List[Dict[str, Any]]:
        return [
            {
                "model_id": "seedance-1.5-pro",
                "model_name": "Seedance 1.5 Pro",
                "is_default": True,
                "api_type": "async",
                "supported_modes": ["t2v", "i2v"],
                "supported_durations": ["5", "10"],
                "supported_resolutions": ["480p", "720p", "1080p"],
                "supported_aspect_ratios": ["16:9", "9:16", "1:1"],
                "supports_audio": True,
                "quality_tier": "high",
                "quality_score": 9.0,
                "avg_time": 120,
                "cost_per_unit": 0.10,
            },
            {
                "model_id": "seedance-1.0-fast",
                "model_name": "Seedance 1.0 Fast",
                "is_default": False,
                "api_type": "async",
                "supported_modes": ["t2v", "i2v"],
                "supported_durations": ["5"],
                "supported_resolutions": ["480p", "720p"],
                "quality_tier": "standard",
                "quality_score": 7.5,
                "avg_time": 45,
                "cost_per_unit": 0.05,
                "is_fast": True,
            },
        ]
    
    def _get_headers(self) -> Dict[str, str]:
        api_key = os.environ.get(self.API_KEY_ENV, "")
        return {
            "Authorization": f"Key {api_key}",
            "Content-Type": "application/json",
        }
    
    def _do_async_submit(
        self, 
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """异步提交视频生成任务"""
        import uuid
        
        task_id = str(uuid.uuid4())
        
        api_key = os.environ.get(self.API_KEY_ENV, "")
        if not api_key:
            return self._error_result(f"未设置 {self.API_KEY_ENV} 环境变量")
        
        # 确定端点
        model_id = request.model
        mode_key = "i2v" if request.input_image else "t2v"
        
        endpoints = self.ENDPOINTS.get(model_id, self.ENDPOINTS["seedance-1.5-pro"])
        endpoint = endpoints.get(mode_key)
        
        if not endpoint:
            return self._error_result(f"不支持的模式: {mode_key}")
        
        # 构建请求
        payload = {
            "prompt": request.prompt,
            "aspect_ratio": request.aspect_ratio,
            "resolution": request.resolution,
            "duration": request.duration,
            "generate_audio": request.generate_audio,
        }
        
        if request.input_image:
            payload["image_url"] = request.input_image
        
        try:
            response = requests.post(
                f"{self.FAL_QUEUE_URL}/{endpoint}",
                headers=self._get_headers(),
                json=payload,
                timeout=60,
            )
            response.raise_for_status()
            data = response.json()
            
            request_id = data.get("request_id", "")
            if not request_id:
                return self._error_result("未获取到 request_id")
            
            return MediaGenerationResult(
                task_id=task_id,
                request_id=request_id,
                status=TaskStatus.RUNNING,
                success=True,
                provider=self._build_provider_info(),
                model=self._build_model_info(model_id),
            )
            
        except requests.exceptions.Timeout:
            return self._error_result("请求超时", "TIMEOUT")
        except requests.exceptions.HTTPError as e:
            return self._error_result(f"HTTP 错误: {e.response.status_code}", "HTTP_ERROR")
        except Exception as e:
            return self._error_result(str(e))
    
    def _do_async_query(self, request_id: str) -> MediaGenerationResult:
        """查询任务状态"""
        import uuid
        
        status_url = f"{self.FAL_QUEUE_URL}/fal-ai/bytedance/requests/{request_id}/status"
        result_url = f"{self.FAL_QUEUE_URL}/fal-ai/bytedance/requests/{request_id}"
        
        try:
            # 查询状态
            response = requests.get(status_url, headers=self._get_headers(), timeout=30)
            response.raise_for_status()
            data = response.json()
            
            status = data.get("status", "")
            
            if status == "COMPLETED":
                # 获取结果
                result_response = requests.get(
                    result_url, 
                    headers=self._get_headers(), 
                    timeout=60
                )
                result_response.raise_for_status()
                result_data = result_response.json()
                
                # 提取视频 URL
                video = result_data.get("video", {})
                if not video:
                    video = result_data.get("output", {}).get("video", {})
                
                video_url = video.get("url", "") if isinstance(video, dict) else str(video)
                
                assets = [GeneratedAsset(
                    id=str(uuid.uuid4()),
                    url=video_url,
                    media_type=MediaType.VIDEO,
                    file_format="mp4",
                )]
                
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.GENERATED,
                    success=True,
                    assets=assets,
                    provider=self._build_provider_info(),
                )
            
            elif status == "FAILED":
                logs = data.get("logs", [])
                error_msg = logs[-1] if logs else "视频生成失败"
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.FAILED,
                    success=False,
                    error_message=error_msg,
                )
            
            else:
                # 仍在处理中
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.RUNNING,
                    success=True,
                )
                
        except Exception as e:
            return self._error_result(str(e))
```

### 5.3 Sora2 Provider（异步视频）

```python
# backend/services/media/providers/sora2/provider.py

import os
import json
import time
import requests
from typing import List, Dict, Any
from pathlib import Path
from ..base_provider import BaseProvider
from ..models import (
    MediaGenerationRequest, MediaGenerationResult,
    GeneratedAsset, TaskStatus, ApiType, MediaType
)


class Sora2Provider(BaseProvider):
    """
    Sora2 视频生成供应商
    
    特点：
    - 异步 API：提交后返回 task_id，需要轮询
    - 支持 text_to_video 和 image_to_video
    - 支持多种画面比例（竖屏/横屏）
    """
    
    API_URL = "https://api.dyuapi.com/v1/videos"
    API_KEY_ENV = "SORA2_API_KEY"
    
    @property
    def provider_id(self) -> str:
        return "sora2"
    
    @property
    def provider_name(self) -> str:
        return "Sora2"
    
    @property
    def api_type(self) -> ApiType:
        return ApiType.ASYNC
    
    @property
    def media_type(self) -> MediaType:
        return MediaType.VIDEO
    
    def get_supported_models(self) -> List[Dict[str, Any]]:
        return [
            {
                "model_id": "sora2-portrait",
                "model_name": "Sora2 竖屏",
                "is_default": True,
                "api_type": "async",
                "supported_modes": ["t2v", "i2v"],
                "aspect_ratio": "9:16",
                "supported_durations": ["5", "10"],
                "quality_tier": "high",
                "quality_score": 8.5,
                "avg_time": 90,
                "cost_per_unit": 0.08,
            },
            {
                "model_id": "sora2-landscape",
                "model_name": "Sora2 横屏",
                "is_default": False,
                "api_type": "async",
                "supported_modes": ["t2v", "i2v"],
                "aspect_ratio": "16:9",
                "supported_durations": ["5", "10"],
                "quality_tier": "high",
                "avg_time": 90,
                "cost_per_unit": 0.08,
            },
            {
                "model_id": "sora2-pro-portrait-25s",
                "model_name": "Sora2 Pro 竖屏 25秒",
                "is_default": False,
                "api_type": "async",
                "supported_modes": ["t2v", "i2v"],
                "aspect_ratio": "9:16",
                "supported_durations": ["15", "20", "25"],
                "quality_tier": "ultra",
                "quality_score": 9.5,
                "avg_time": 180,
                "cost_per_unit": 0.25,
            },
            {
                "model_id": "sora2-pro-landscape-25s",
                "model_name": "Sora2 Pro 横屏 25秒",
                "is_default": False,
                "api_type": "async",
                "supported_modes": ["t2v", "i2v"],
                "aspect_ratio": "16:9",
                "supported_durations": ["15", "20", "25"],
                "quality_tier": "ultra",
                "avg_time": 180,
                "cost_per_unit": 0.25,
            },
        ]
    
    def _get_headers(self) -> Dict[str, str]:
        api_key = os.environ.get(self.API_KEY_ENV, "")
        return {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
    
    def _do_async_submit(
        self, 
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """异步提交视频生成任务"""
        import uuid
        
        task_id = str(uuid.uuid4())
        
        api_key = os.environ.get(self.API_KEY_ENV, "")
        if not api_key:
            return self._error_result(f"未设置 {self.API_KEY_ENV} 环境变量")
        
        payload = {
            "prompt": request.prompt,
            "model": request.model,
        }
        
        # 风格参数
        style = request.extra_params.get("style", "")
        if style:
            payload["style"] = style
        
        # 图生视频
        if request.input_image:
            payload["image_url"] = request.input_image
        
        try:
            response = requests.post(
                self.API_URL,
                headers=self._get_headers(),
                json=payload,
                timeout=300,
            )
            response.raise_for_status()
            data = response.json()
            
            # Sora2 返回的任务 ID
            video_id = data.get("data", {}).get("id", "")
            if not video_id:
                return self._error_result("未获取到任务 ID")
            
            return MediaGenerationResult(
                task_id=task_id,
                request_id=video_id,
                status=TaskStatus.RUNNING,
                success=True,
                provider=self._build_provider_info(),
                model=self._build_model_info(request.model),
            )
            
        except requests.exceptions.Timeout:
            return self._error_result("请求超时", "TIMEOUT")
        except requests.exceptions.HTTPError as e:
            return self._error_result(f"HTTP 错误: {e.response.status_code}", "HTTP_ERROR")
        except Exception as e:
            return self._error_result(str(e))
    
    def _do_async_query(self, request_id: str) -> MediaGenerationResult:
        """查询任务状态"""
        import uuid
        
        url = f"{self.API_URL}/{request_id}"
        
        try:
            response = requests.get(url, headers=self._get_headers(), timeout=60)
            response.raise_for_status()
            data = response.json()
            
            status = data.get("status", "").lower()
            
            if status in ("completed", "succeeded", "success"):
                video_url = data.get("data", {}).get("url", "") or data.get("url", "")
                
                assets = [GeneratedAsset(
                    id=str(uuid.uuid4()),
                    url=video_url,
                    media_type=MediaType.VIDEO,
                    file_format="mp4",
                )]
                
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.GENERATED,
                    success=True,
                    assets=assets,
                    provider=self._build_provider_info(),
                )
            
            elif status in ("failed", "error"):
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.FAILED,
                    success=False,
                    error_message=data.get("error", "任务失败"),
                )
            
            else:
                # 仍在处理中
                progress = data.get("progress", 0)
                return MediaGenerationResult(
                    task_id=request_id,
                    request_id=request_id,
                    status=TaskStatus.RUNNING,
                    success=True,
                    progress=progress,
                )
                
        except Exception as e:
            return self._error_result(str(e))
```

### 5.4 Providers 模块入口

```python
# backend/services/media/providers/__init__.py
"""
媒体生成供应商模块

统一导出所有供应商，供 Registry 使用。
"""

from .seedream import SeedreamProvider
from .seedance import SeedanceProvider
from .sora2 import Sora2Provider

# 可选：Replicate 供应商
# from .replicate import ReplicateProvider

# 所有可用供应商
ALL_PROVIDERS = [
    SeedreamProvider,
    SeedanceProvider,
    Sora2Provider,
    # ReplicateProvider,
]

__all__ = [
    "SeedreamProvider",
    "SeedanceProvider",
    "Sora2Provider",
    # "ReplicateProvider",
    "ALL_PROVIDERS",
]
```

---

## 6. Provider Registry

```python
# backend/services/media/registry.py

from typing import Dict, Optional, List, Tuple
from .base_provider import BaseProvider
from .models import GenerationMode, MediaType


class ProviderRegistry:
    """
    供应商注册表
    
    管理所有供应商实例，提供模型查找和路由功能。
    """
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._providers = {}
            cls._instance._model_to_provider = {}  # model_id -> provider_id 映射
            cls._instance._initialized = False
        return cls._instance
    
    def register(self, provider: BaseProvider):
        """注册供应商"""
        provider_id = provider.provider_id
        self._providers[provider_id] = provider
        
        # 建立 model_id -> provider_id 映射
        for model in provider.get_supported_models():
            model_id = model["model_id"]
            self._model_to_provider[model_id] = provider_id
    
    def get_provider(self, provider_id: str) -> Optional[BaseProvider]:
        """获取供应商实例"""
        return self._providers.get(provider_id)
    
    def get_provider_for_model(self, model_id: str) -> Optional[BaseProvider]:
        """根据 model_id 获取对应的供应商"""
        provider_id = self._model_to_provider.get(model_id)
        if provider_id:
            return self._providers.get(provider_id)
        return None
    
    def find_model(self, model_id: str) -> Tuple[Optional[BaseProvider], Optional[Dict]]:
        """查找模型，返回 (provider, model_config)"""
        provider = self.get_provider_for_model(model_id)
        if provider:
            model_config = provider.get_model_config(model_id)
            return provider, model_config
        return None, None
    
    def list_all_models(self, media_type: MediaType = None) -> List[Dict]:
        """列出所有可用模型"""
        result = []
        for provider in self._providers.values():
            if media_type and provider.media_type != media_type:
                continue
            
            for model in provider.get_supported_models():
                result.append({
                    "provider_id": provider.provider_id,
                    "provider_name": provider.provider_name,
                    **model
                })
        return result
    
    def list_providers(self) -> List[Dict]:
        """列出所有供应商"""
        return [
            {
                "provider_id": p.provider_id,
                "provider_name": p.provider_name,
                "api_type": p.api_type.value,
                "media_type": p.media_type.value,
                "models_count": len(p.get_supported_models()),
            }
            for p in self._providers.values()
        ]
    
    def initialize(self):
        """初始化注册表，注册所有供应商"""
        if self._initialized:
            return
        
        # 自动注册所有供应商
        from .providers import ALL_PROVIDERS
        
        for ProviderClass in ALL_PROVIDERS:
            self.register(ProviderClass())
        
        self._initialized = True


# 全局单例
_registry: Optional[ProviderRegistry] = None


def get_registry() -> ProviderRegistry:
    """获取全局注册表实例"""
    global _registry
    if _registry is None:
        _registry = ProviderRegistry()
        _registry.initialize()
    return _registry
```

---

## 7. MediaGenerationService

```python
# backend/services/media/service.py

from typing import Optional, Dict, Any
from .models import (
    MediaGenerationRequest, MediaGenerationResult,
    TaskStatus, ExecutionMode
)
from .registry import get_registry


class MediaGenerationService:
    """
    统一媒体生成服务
    
    主要职责：
    1. 根据 model_id 路由到对应 Provider
    2. 处理 SYNC/QUEUE 执行模式
    3. 管理下载和素材存储
    """
    
    def __init__(self):
        self.registry = get_registry()
    
    def generate(
        self,
        request: MediaGenerationRequest,
    ) -> MediaGenerationResult:
        """
        统一生成入口
        
        Args:
            request: 生成请求（必须包含 model 参数）
        
        Returns:
            MediaGenerationResult
        """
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
            # 队列执行：TODO - 创建 TaskQueue 入队
            # 暂时直接调用 provider
            return provider.generate(
                request=request,
                wait_for_result=request.wait_for_result,
            )
    
    def query_task(self, task_id: str, model: str) -> MediaGenerationResult:
        """
        查询任务状态
        
        Args:
            task_id: 任务 ID（对于异步 API 是 request_id）
            model: 模型 ID（用于确定 Provider）
        
        Returns:
            MediaGenerationResult
        """
        provider, _ = self.registry.find_model(model)
        
        if not provider:
            return MediaGenerationResult(
                task_id=task_id,
                status=TaskStatus.FAILED,
                success=False,
                error_message=f"未找到模型: {model}",
            )
        
        return provider._do_async_query(task_id)
    
    def list_models(self, media_type: str = None) -> Dict[str, Any]:
        """列出所有可用模型"""
        from .models import MediaType
        
        mt = MediaType(media_type) if media_type else None
        models = self.registry.list_all_models(media_type=mt)
        
        return {
            "success": True,
            "models": models,
            "total": len(models),
        }
    
    def list_providers(self) -> Dict[str, Any]:
        """列出所有供应商"""
        providers = self.registry.list_providers()
        return {
            "success": True,
            "providers": providers,
        }


# 全局单例
_service_instance: Optional[MediaGenerationService] = None


def get_media_service() -> MediaGenerationService:
    """获取媒体生成服务单例"""
    global _service_instance
    if _service_instance is None:
        _service_instance = MediaGenerationService()
    return _service_instance
```

---

## 8. 实现检查清单

### Phase 1: 数据模型 ✓
- [ ] 创建 `backend/services/media/__init__.py`
- [ ] 创建 `backend/services/media/models.py`

### Phase 2: Provider 基类 ✓
- [ ] 创建 `backend/services/media/base_provider.py`

### Phase 3: 具体供应商
- [ ] 创建 `backend/services/media/providers/__init__.py`
- [ ] 创建 Seedream 供应商目录:
  - [ ] `backend/services/media/providers/seedream/__init__.py`
  - [ ] `backend/services/media/providers/seedream/provider.py`
  - [ ] `backend/services/media/providers/seedream/models.py`
  - [ ] `backend/services/media/providers/seedream/config.py`
- [ ] 创建 Seedance 供应商目录:
  - [ ] `backend/services/media/providers/seedance/__init__.py`
  - [ ] `backend/services/media/providers/seedance/provider.py`
  - [ ] `backend/services/media/providers/seedance/models.py`
  - [ ] `backend/services/media/providers/seedance/config.py`
- [ ] 创建 Sora2 供应商目录:
  - [ ] `backend/services/media/providers/sora2/__init__.py`
  - [ ] `backend/services/media/providers/sora2/provider.py`
  - [ ] `backend/services/media/providers/sora2/models.py`
  - [ ] `backend/services/media/providers/sora2/config.py`
- [ ] （可选）创建 Replicate 供应商目录:
  - [ ] `backend/services/media/providers/replicate/__init__.py`
  - [ ] `backend/services/media/providers/replicate/provider.py`
  - [ ] `backend/services/media/providers/replicate/models.py`
  - [ ] `backend/services/media/providers/replicate/config.py`

### Phase 4: Registry
- [ ] 创建 `backend/services/media/registry.py`

### Phase 5: Service
- [ ] 创建 `backend/services/media/service.py`
- [ ] 创建 `backend/services/media/download_manager.py`

### Phase 6: API 集成
- [ ] 创建/更新 `backend/api/media_api.py`

---

## 9. 工具调用示例

### 9.1 同步生成图片

```python
from backend.services.media.service import get_media_service
from backend.services.media.models import MediaGenerationRequest, GenerationMode, ExecutionMode

service = get_media_service()

# 文生图
request = MediaGenerationRequest(
    prompt="A beautiful sunset over the ocean, cinematic lighting",
    model="seedream-4.5",
    mode=GenerationMode.TEXT_TO_IMAGE,
    aspect_ratio="16:9",
    execution_mode=ExecutionMode.SYNC,
)

result = service.generate(request)
print(f"生成结果: {result.status}")
if result.success:
    for asset in result.assets:
        print(f"  图片 URL: {asset.url}")
```

### 9.2 异步生成视频

```python
# 文生视频（立即返回，不等待）
request = MediaGenerationRequest(
    prompt="A cute cat playing with yarn, slow motion",
    model="seedance-1.5-pro",
    mode=GenerationMode.TEXT_TO_VIDEO,
    duration="5",
    resolution="720p",
    execution_mode=ExecutionMode.SYNC,  # 使用 SYNC 但 wait_for_result=False
    wait_for_result=False,
)

result = service.generate(request)
print(f"任务 ID: {result.request_id}")
print(f"状态: {result.status}")

# 稍后查询结果
import time
time.sleep(60)

query_result = service.query_task(result.request_id, model="seedance-1.5-pro")
print(f"当前状态: {query_result.status}")
```

### 9.3 图生视频

```python
request = MediaGenerationRequest(
    prompt="The person starts walking forward",
    model="sora2-portrait",
    mode=GenerationMode.IMAGE_TO_VIDEO,
    input_image="https://example.com/image.jpg",
    execution_mode=ExecutionMode.SYNC,
    wait_for_result=True,  # 等待完成
)

result = service.generate(request)
if result.success:
    print(f"视频 URL: {result.assets[0].url}")
```

---

## 10. 与现有代码的集成

### 10.1 与 ImageGenerationService 的关系

现有的 `ImageGenerationService` (`backend/services/image_service.py`) 专注于：
- 实体绑定（character/scene/shot/prop）
- Asset 记录管理
- 提示词构建

新的 `MediaGenerationService` 专注于：
- 供应商抽象
- 统一的请求/响应格式
- 同步/异步调用处理

**集成方式**：`ImageGenerationService` 内部调用 `MediaGenerationService` 完成实际生成。

### 10.2 与 ImageWorker 的关系

`ImageWorker` 消费队列任务，内部调用：
- 当前：`_generate_image_core()` 等函数
- 迁移后：`MediaGenerationService.generate()` 方法

### 10.3 保持向后兼容

现有的 Agent 工具（如 `seedance_video_agent/tools.py`）保持不变，
新的 `MediaGenerationService` 作为更底层的抽象供内部使用。

---

## 附录：供应商配置参考

```yaml
# backend/services/media/config/providers.yaml

providers:
  seedream:
    provider_name: "即梦"
    api_url: "https://api.sora2.pub/v1/va/sync/predictions"
    api_key_env: "SEEDREAM_API_KEY"
    api_type: "sync"
    media_type: "image"
    models:
      - model_id: "seedream-4.5"
        model_name: "即梦 4.5"
        is_default: true
        quality_tier: "high"
      - model_id: "seedream-4.0"
        model_name: "即梦 4.0"
        quality_tier: "standard"
        is_fast: true

  seedance:
    provider_name: "Seedance"
    api_url: "https://queue.fal.run"
    api_key_env: "FAL_KEY"
    api_type: "async"
    media_type: "video"
    models:
      - model_id: "seedance-1.5-pro"
        model_name: "Seedance 1.5 Pro"
        is_default: true
        quality_tier: "high"
      - model_id: "seedance-1.0-fast"
        model_name: "Seedance 1.0 Fast"
        quality_tier: "standard"
        is_fast: true

  sora2:
    provider_name: "Sora2"
    api_url: "https://api.dyuapi.com/v1/videos"
    api_key_env: "SORA2_API_KEY"
    api_type: "async"
    media_type: "video"
    models:
      - model_id: "sora2-portrait"
        model_name: "Sora2 竖屏"
        is_default: true
        aspect_ratio: "9:16"
      - model_id: "sora2-landscape"
        model_name: "Sora2 横屏"
        aspect_ratio: "16:9"
      - model_id: "sora2-pro-portrait-25s"
        model_name: "Sora2 Pro 竖屏 25秒"
        quality_tier: "ultra"
      - model_id: "sora2-pro-landscape-25s"
        model_name: "Sora2 Pro 横屏 25秒"
        quality_tier: "ultra"
```

---

## 下一步

1. **确认方案**：请审阅本文档，确认设计方向
2. **开始实现**：按照 Phase 1-6 顺序实现
3. **测试验证**：编写测试脚本验证各供应商
4. **集成迁移**：逐步将现有代码迁移到新架构

