# 🎨 统一媒体生成架构设计

## 1. 架构概述

### 1.1 设计目标

- **统一接口**：图片生成和视频生成使用统一的输入输出格式
- **多供应商**：支持多个 AI 模型供应商，可动态切换
- **自动路由**：根据任务参数和供应商能力自动选择最优供应商
- **异步任务**：统一的任务管理（提交、查询、等待、取消）
- **素材管理**：统一的素材返回格式和存储管理

### 1.2 核心概念

```
┌──────────────────────────────────────────────────────────────────────────┐
│                         MediaGenerationService                           │
│  ┌────────────────────────────────────────────────────────────────────┐  │
│  │                      Unified Request Interface                      │  │
│  │  ┌──────────────┐   ┌──────────────┐   ┌──────────────┐           │  │
│  │  │ ImageRequest │   │ VideoRequest │   │ MediaRequest │           │  │
│  │  └──────────────┘   └──────────────┘   └──────────────┘           │  │
│  └────────────────────────────────────────────────────────────────────┘  │
│                                    │                                      │
│                                    ▼                                      │
│  ┌────────────────────────────────────────────────────────────────────┐  │
│  │                         Provider Router                             │  │
│  │  ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐          │  │
│  │  │  Auto     │ │  Cost     │ │  Speed    │ │  Quality  │          │  │
│  │  │ Selector  │ │ Optimizer │ │ Priority  │ │ Priority  │          │  │
│  │  └───────────┘ └───────────┘ └───────────┘ └───────────┘          │  │
│  └────────────────────────────────────────────────────────────────────┘  │
│                                    │                                      │
│                                    ▼                                      │
│  ┌────────────────────────────────────────────────────────────────────┐  │
│  │                    Provider Abstraction Layer                       │  │
│  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐  │  │
│  │  │  Seedream   │ │  Seedance   │ │   Sora2     │ │  Replicate  │  │  │
│  │  │  Provider   │ │  Provider   │ │  Provider   │ │  Provider   │  │  │
│  │  └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘  │  │
│  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐  │  │
│  │  │   Runway    │ │   Pika      │ │   Kling     │ │    ...      │  │  │
│  │  │  Provider   │ │  Provider   │ │  Provider   │ │  Provider   │  │  │
│  │  └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘  │  │
│  └────────────────────────────────────────────────────────────────────┘  │
│                                    │                                      │
│                                    ▼                                      │
│  ┌────────────────────────────────────────────────────────────────────┐  │
│  │                      Unified Response Format                        │  │
│  │  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐               │  │
│  │  │ MediaResult  │ │  TaskStatus  │ │    Asset     │               │  │
│  │  └──────────────┘ └──────────────┘ └──────────────┘               │  │
│  └────────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────────┘
```

## 2. 数据模型设计

### 2.1 统一请求模型

```python
from enum import Enum
from typing import Optional, List, Dict, Any, Union
from pydantic import BaseModel, Field
from datetime import datetime


# ============================================================================
# 枚举定义
# ============================================================================

class MediaType(str, Enum):
    """媒体类型"""
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"  # 预留


class GenerationMode(str, Enum):
    """生成模式"""
    TEXT_TO_IMAGE = "text_to_image"      # 文生图
    IMAGE_TO_IMAGE = "image_to_image"    # 图生图
    TEXT_TO_VIDEO = "text_to_video"      # 文生视频
    IMAGE_TO_VIDEO = "image_to_video"    # 图生视频
    VIDEO_TO_VIDEO = "video_to_video"    # 视频二创


class AspectRatio(str, Enum):
    """宽高比"""
    SQUARE = "1:1"
    LANDSCAPE_16_9 = "16:9"
    PORTRAIT_9_16 = "9:16"
    LANDSCAPE_4_3 = "4:3"
    PORTRAIT_3_4 = "3:4"
    LANDSCAPE_21_9 = "21:9"
    LANDSCAPE_3_2 = "3:2"
    PORTRAIT_2_3 = "2:3"
    MATCH_INPUT = "match_input"


class Quality(str, Enum):
    """质量等级"""
    DRAFT = "draft"       # 草稿（快速预览）
    STANDARD = "standard" # 标准
    HIGH = "high"         # 高质量
    ULTRA = "ultra"       # 超高质量


class Style(str, Enum):
    """视觉风格"""
    REALISTIC = "realistic"     # 写实
    ANIME = "anime"             # 动漫
    CINEMATIC = "cinematic"     # 电影感
    ARTISTIC = "artistic"       # 艺术
    FANTASY = "fantasy"         # 奇幻
    CYBERPUNK = "cyberpunk"     # 赛博朋克
    WATERCOLOR = "watercolor"   # 水彩
    INK = "ink"                 # 水墨
    CUSTOM = "custom"           # 自定义


class TaskStatus(str, Enum):
    """任务状态"""
    PENDING = "pending"         # 等待中
    QUEUED = "queued"           # 排队中
    PROCESSING = "processing"   # 处理中
    COMPLETED = "completed"     # 已完成
    FAILED = "failed"           # 失败
    CANCELLED = "cancelled"     # 已取消


class ProviderPriority(str, Enum):
    """供应商选择优先级"""
    AUTO = "auto"           # 自动选择（综合评估）
    COST = "cost"           # 成本优先
    SPEED = "speed"         # 速度优先
    QUALITY = "quality"     # 质量优先
    SPECIFIC = "specific"   # 指定供应商


# ============================================================================
# 请求模型
# ============================================================================

class MediaInput(BaseModel):
    """媒体输入（参考图/视频）"""
    url: Optional[str] = None           # 网络 URL
    path: Optional[str] = None          # 本地路径
    base64: Optional[str] = None        # Base64 数据
    weight: float = Field(default=1.0, ge=0.0, le=2.0)  # 影响权重


class MediaGenerationRequest(BaseModel):
    """统一媒体生成请求"""
    
    # === 基础参数 ===
    prompt: str = Field(..., description="生成提示词")
    negative_prompt: Optional[str] = Field(None, description="负面提示词")
    
    # === 生成模式 ===
    mode: GenerationMode = Field(
        default=GenerationMode.TEXT_TO_IMAGE,
        description="生成模式"
    )
    
    # === 输入素材（图生图/图生视频时使用）===
    inputs: List[MediaInput] = Field(
        default_factory=list,
        description="输入素材列表"
    )
    
    # === 输出参数 ===
    aspect_ratio: AspectRatio = Field(
        default=AspectRatio.SQUARE,
        description="宽高比"
    )
    width: Optional[int] = Field(None, ge=256, le=4096, description="自定义宽度")
    height: Optional[int] = Field(None, ge=256, le=4096, description="自定义高度")
    
    # === 视频特定参数 ===
    duration: Optional[float] = Field(None, ge=1, le=60, description="视频时长(秒)")
    fps: Optional[int] = Field(None, ge=15, le=60, description="帧率")
    
    # === 质量与风格 ===
    quality: Quality = Field(default=Quality.STANDARD, description="质量等级")
    style: Optional[Style] = Field(None, description="视觉风格")
    style_prompt: Optional[str] = Field(None, description="自定义风格提示词")
    
    # === 生成控制 ===
    num_outputs: int = Field(default=1, ge=1, le=10, description="生成数量")
    seed: Optional[int] = Field(None, description="随机种子")
    
    # === 供应商选择 ===
    provider_priority: ProviderPriority = Field(
        default=ProviderPriority.AUTO,
        description="供应商选择策略"
    )
    preferred_provider: Optional[str] = Field(
        None,
        description="指定供应商（provider_priority=SPECIFIC 时生效）"
    )
    excluded_providers: List[str] = Field(
        default_factory=list,
        description="排除的供应商列表"
    )
    
    # === 高级参数 ===
    extra_params: Dict[str, Any] = Field(
        default_factory=dict,
        description="供应商特定参数"
    )
    
    # === 回调 ===
    webhook_url: Optional[str] = Field(None, description="完成回调 URL")
    
    # === 元数据 ===
    project_id: Optional[str] = Field(None, description="关联项目 ID")
    tags: List[str] = Field(default_factory=list, description="标签")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="自定义元数据")


# ============================================================================
# 响应模型
# ============================================================================

class Asset(BaseModel):
    """生成的素材"""
    id: str = Field(..., description="素材 ID")
    url: str = Field(..., description="素材 URL")
    local_path: Optional[str] = Field(None, description="本地保存路径")
    
    media_type: MediaType = Field(..., description="媒体类型")
    width: Optional[int] = Field(None, description="宽度")
    height: Optional[int] = Field(None, description="高度")
    duration: Optional[float] = Field(None, description="时长(秒)")
    file_size: Optional[int] = Field(None, description="文件大小(字节)")
    format: Optional[str] = Field(None, description="文件格式")
    
    seed: Optional[int] = Field(None, description="使用的随机种子")
    
    metadata: Dict[str, Any] = Field(default_factory=dict)


class UsedProviderInfo(BaseModel):
    """生成结果中的供应商信息"""
    provider_id: str = Field(..., description="供应商 ID")
    provider_name: str = Field(..., description="供应商名称")


class UsedModelInfo(BaseModel):
    """生成结果中的模型信息"""
    model_id: str = Field(..., description="模型 ID，如 'seedream-4.5'")
    model_name: str = Field(..., description="模型名称，如 '即梦 4.5'")
    model_version: Optional[str] = Field(None, description="模型版本")
    quality_tier: str = Field(default="standard", description="质量等级")


class CostInfo(BaseModel):
    """成本信息"""
    credits_used: Optional[float] = Field(None, description="消耗积分")
    estimated_cost_usd: Optional[float] = Field(None, description="预估成本(美元)")
    billing_type: Optional[str] = Field(None, description="计费类型")


class MediaGenerationResult(BaseModel):
    """媒体生成结果"""
    
    # === 基础信息 ===
    task_id: str = Field(..., description="任务 ID")
    request_id: Optional[str] = Field(None, description="请求 ID（供应商原始 ID）")
    
    # === 状态 ===
    status: TaskStatus = Field(..., description="任务状态")
    progress: Optional[float] = Field(None, ge=0, le=100, description="进度百分比")
    message: Optional[str] = Field(None, description="状态消息")
    
    # === 结果 ===
    success: bool = Field(..., description="是否成功")
    assets: List[Asset] = Field(default_factory=list, description="生成的素材")
    
    # === 供应商和模型信息 ===
    provider: Optional[UsedProviderInfo] = Field(None, description="使用的供应商")
    model: Optional[UsedModelInfo] = Field(None, description="使用的模型")
    
    # === 时间信息 ===
    created_at: datetime = Field(default_factory=datetime.now)
    started_at: Optional[datetime] = Field(None)
    completed_at: Optional[datetime] = Field(None)
    elapsed_seconds: Optional[float] = Field(None, description="耗时(秒)")
    
    # === 成本信息 ===
    cost: Optional[CostInfo] = Field(None)
    
    # === 错误信息 ===
    error_code: Optional[str] = Field(None)
    error_message: Optional[str] = Field(None)
    
    # === 原始响应（调试用）===
    raw_response: Optional[Dict[str, Any]] = Field(None)
```

### 2.2 模型定义

```python
class ApiType(str, Enum):
    """API 调用类型"""
    SYNC = "sync"           # 同步：调用后直接返回结果（如 Seedream 图片）
    ASYNC_QUEUE = "async"   # 异步队列：提交后返回任务ID，需要轮询查询（如 Seedance 视频）


class ModelCapability(BaseModel):
    """单个模型的能力描述"""
    
    # === 基础信息 ===
    model_id: str = Field(..., description="模型唯一标识，如 'seedream-4.5'")
    model_name: str = Field(..., description="模型显示名称，如 '即梦 4.5'")
    model_version: Optional[str] = Field(None, description="版本号")
    
    # === API 类型 (关键：区分同步/异步) ===
    api_type: ApiType = Field(
        default=ApiType.SYNC,
        description="API调用类型: sync(同步直接返回) / async(异步队列轮询)"
    )
    
    # === 支持的模式 ===
    supported_modes: List[GenerationMode] = Field(
        ..., 
        description="支持的生成模式"
    )
    
    # === 图片能力 ===
    supported_aspect_ratios: List[AspectRatio] = Field(
        default_factory=list,
        description="支持的宽高比"
    )
    max_width: int = Field(default=2048, description="最大宽度")
    max_height: int = Field(default=2048, description="最大高度")
    max_outputs: int = Field(default=4, description="单次最大生成数量")
    
    # === 视频能力 ===
    supported_durations: List[float] = Field(
        default_factory=lambda: [5.0],
        description="支持的视频时长(秒)"
    )
    max_duration: Optional[float] = Field(None, description="最大视频时长")
    supported_resolutions: List[str] = Field(
        default_factory=lambda: ["720p"],
        description="支持的分辨率: 480p, 720p, 1080p, 4K"
    )
    supports_audio: bool = Field(default=False, description="是否支持音频生成")
    
    # === 风格与质量 ===
    supported_styles: List[Style] = Field(
        default_factory=list,
        description="支持的视觉风格"
    )
    quality_tier: str = Field(
        default="standard",
        description="质量等级: draft/standard/high/ultra"
    )
    quality_score: float = Field(default=7.0, ge=0, le=10, description="质量评分")
    
    # === 性能指标 ===
    avg_generation_time: float = Field(
        default=30.0, 
        description="平均生成时间(秒)"
    )
    is_fast: bool = Field(default=False, description="是否为快速模型")
    
    # === 成本 ===
    cost_per_generation: float = Field(default=0.01, description="单次生成成本(USD)")
    cost_unit: str = Field(default="per_image", description="计费单位")
    
    # === 可用性 ===
    is_available: bool = Field(default=True, description="是否可用")
    is_default: bool = Field(default=False, description="是否为默认模型")
    rate_limit: Optional[int] = Field(None, description="每分钟请求限制")
    
    # === 额外配置 ===
    extra_features: List[str] = Field(
        default_factory=list,
        description="额外特性: safety_checker, seed_control, negative_prompt 等"
    )
    api_endpoint: Optional[str] = Field(None, description="API 端点覆盖")
    
    @property
    def is_sync(self) -> bool:
        """是否为同步 API"""
        return self.api_type == ApiType.SYNC
    
    @property
    def is_async(self) -> bool:
        """是否为异步队列 API"""
        return self.api_type == ApiType.ASYNC_QUEUE


class ProviderInfo(BaseModel):
    """供应商信息"""
    
    # === 基础信息 ===
    provider_id: str = Field(..., description="供应商唯一标识")
    provider_name: str = Field(..., description="供应商显示名称")
    provider_name_en: Optional[str] = Field(None, description="英文名称")
    description: str = Field(default="", description="供应商描述")
    
    # === 模型列表 ===
    models: List[ModelCapability] = Field(
        default_factory=list,
        description="该供应商提供的所有模型"
    )
    default_model_id: Optional[str] = Field(None, description="默认模型ID")
    
    # === API 配置 ===
    api_url: str = Field(..., description="API 基础 URL")
    api_key_env: str = Field(..., description="API Key 环境变量名")
    api_type: str = Field(
        default="sync",
        description="API 类型: sync(同步)/async(异步队列)"
    )
    
    # === 供应商能力聚合 ===
    @property
    def supported_modes(self) -> List[GenerationMode]:
        """聚合所有模型支持的模式"""
        modes = set()
        for model in self.models:
            modes.update(model.supported_modes)
        return list(modes)
    
    @property
    def is_available(self) -> bool:
        """是否有可用模型"""
        return any(m.is_available for m in self.models)
    
    def get_model(self, model_id: str) -> Optional[ModelCapability]:
        """获取指定模型"""
        for model in self.models:
            if model.model_id == model_id:
                return model
        return None
    
    def get_default_model(self, mode: GenerationMode = None) -> Optional[ModelCapability]:
        """获取默认模型"""
        # 优先返回标记为默认的模型
        for model in self.models:
            if model.is_default and model.is_available:
                if mode is None or mode in model.supported_modes:
                    return model
        
        # 否则返回第一个可用且支持该模式的模型
        for model in self.models:
            if model.is_available:
                if mode is None or mode in model.supported_modes:
                    return model
        return None
    
    def get_models_for_mode(self, mode: GenerationMode) -> List[ModelCapability]:
        """获取支持指定模式的所有模型"""
        return [m for m in self.models if mode in m.supported_modes and m.is_available]


class ProviderRegistry(BaseModel):
    """供应商注册表"""
    providers: Dict[str, ProviderInfo] = Field(default_factory=dict)
    default_image_provider: str = Field(default="seedream")
    default_video_provider: str = Field(default="seedance")
    default_image_model: str = Field(default="seedream-4.5")
    default_video_model: str = Field(default="seedance-1.5-pro")
    
    def get_provider(self, provider_id: str) -> Optional[ProviderInfo]:
        return self.providers.get(provider_id)
    
    def get_model(self, provider_id: str, model_id: str) -> Optional[ModelCapability]:
        provider = self.get_provider(provider_id)
        if provider:
            return provider.get_model(model_id)
        return None
    
    def find_model_by_id(self, model_id: str) -> tuple[Optional[ProviderInfo], Optional[ModelCapability]]:
        """根据模型ID查找供应商和模型"""
        for provider in self.providers.values():
            model = provider.get_model(model_id)
            if model:
                return provider, model
        return None, None
    
    def list_all_models(self, mode: GenerationMode = None) -> List[dict]:
        """列出所有可用模型"""
        result = []
        for provider in self.providers.values():
            models = provider.get_models_for_mode(mode) if mode else provider.models
            for model in models:
                if model.is_available:
                    result.append({
                        "provider_id": provider.provider_id,
                        "provider_name": provider.provider_name,
                        "model_id": model.model_id,
                        "model_name": model.model_name,
                        "is_default": model.is_default,
                        "quality_tier": model.quality_tier,
                        "is_fast": model.is_fast,
                        "cost": model.cost_per_generation,
                    })
        return result
```

### 2.3 请求中的模型指定

```python
class MediaGenerationRequest(BaseModel):
    """统一媒体生成请求（更新版 - 支持多模型）"""
    
    # === 基础参数 ===
    prompt: str = Field(..., description="生成提示词")
    negative_prompt: Optional[str] = Field(None, description="负面提示词")
    
    # === 生成模式 ===
    mode: GenerationMode = Field(
        default=GenerationMode.TEXT_TO_IMAGE,
        description="生成模式"
    )
    
    # === 输入素材 ===
    inputs: List[MediaInput] = Field(
        default_factory=list,
        description="输入素材列表"
    )
    
    # === 输出参数 ===
    aspect_ratio: AspectRatio = Field(default=AspectRatio.SQUARE)
    width: Optional[int] = Field(None, ge=256, le=4096)
    height: Optional[int] = Field(None, ge=256, le=4096)
    
    # === 视频参数 ===
    duration: Optional[float] = Field(None, ge=1, le=60)
    resolution: Optional[str] = Field(None, description="分辨率: 480p/720p/1080p")
    fps: Optional[int] = Field(None, ge=15, le=60)
    generate_audio: bool = Field(default=False, description="是否生成音频")
    
    # === 质量与风格 ===
    quality: Quality = Field(default=Quality.STANDARD)
    style: Optional[Style] = Field(None)
    style_prompt: Optional[str] = Field(None)
    
    # === 生成控制 ===
    num_outputs: int = Field(default=1, ge=1, le=10)
    seed: Optional[int] = Field(None)
    
    # === 模型选择 (新增) ===
    model: Optional[str] = Field(
        None,
        description="指定模型ID，如 'seedream-4.5', 'seedance-1.5-pro'。留空则自动选择"
    )
    provider: Optional[str] = Field(
        None,
        description="指定供应商ID，如 'seedream', 'seedance'。留空则自动选择"
    )
    
    # === 供应商选择策略 ===
    provider_priority: ProviderPriority = Field(
        default=ProviderPriority.AUTO,
        description="供应商选择策略（当 model 和 provider 都未指定时生效）"
    )
    excluded_providers: List[str] = Field(
        default_factory=list,
        description="排除的供应商列表"
    )
    excluded_models: List[str] = Field(
        default_factory=list,
        description="排除的模型列表"
    )
    
    # === 高级参数 ===
    extra_params: Dict[str, Any] = Field(
        default_factory=dict,
        description="模型特定的额外参数"
    )
    
    # === 回调与元数据 ===
    webhook_url: Optional[str] = Field(None)
    project_id: Optional[str] = Field(None)
    tags: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
```

## 3. 供应商抽象层

### 3.1 Provider 基类

```python
from abc import ABC, abstractmethod
from typing import AsyncGenerator
import asyncio
import time


class MediaProvider(ABC):
    """
    媒体生成供应商基类
    
    支持两种 API 类型：
    1. 同步 API (SYNC): 调用后直接返回结果，如 Seedream 图片生成
    2. 异步队列 API (ASYNC): 提交后返回任务ID，需要轮询查询，如 Seedance 视频生成
    """
    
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
    
    @abstractmethod
    def get_capabilities(self) -> ProviderInfo:
        """获取供应商能力描述"""
        pass
    
    def get_model_capability(self, model_id: str = None) -> ModelCapability:
        """获取指定模型的能力，默认返回默认模型"""
        info = self.get_capabilities()
        if model_id:
            return info.get_model(model_id)
        return info.get_default_model()
    
    @property
    def is_sync_api(self) -> bool:
        """是否为同步 API（默认模型）"""
        model = self.get_model_capability()
        return model.api_type == ApiType.SYNC if model else True
    
    # =========================================================================
    # 核心方法 - 子类必须实现
    # =========================================================================
    
    @abstractmethod
    async def _do_sync_generate(
        self, 
        request: MediaGenerationRequest,
        model: ModelCapability,
    ) -> MediaGenerationResult:
        """
        同步生成实现 - 直接调用 API 并等待结果
        
        用于同步 API (如 Seedream)，调用后直接返回生成结果。
        子类实现时调用供应商的同步接口。
        """
        pass
    
    @abstractmethod
    async def _do_async_submit(
        self, 
        request: MediaGenerationRequest,
        model: ModelCapability,
    ) -> MediaGenerationResult:
        """
        异步提交实现 - 提交任务到队列，返回任务ID
        
        用于异步队列 API (如 Seedance)，提交后立即返回包含 request_id 的结果。
        子类实现时调用供应商的任务提交接口。
        """
        pass
    
    @abstractmethod
    async def _do_async_query(
        self, 
        request_id: str,
    ) -> MediaGenerationResult:
        """
        异步查询实现 - 查询任务状态
        
        用于查询异步任务的当前状态和进度。
        """
        pass
    
    @abstractmethod
    async def _do_async_get_result(
        self, 
        request_id: str,
    ) -> MediaGenerationResult:
        """
        异步获取结果实现 - 获取完成任务的结果
        
        当任务状态为 COMPLETED 时调用，获取最终生成结果。
        """
        pass
    
    # =========================================================================
    # 统一接口 - 自动处理同步/异步差异
    # =========================================================================
    
    async def generate(
        self, 
        request: MediaGenerationRequest,
        model_id: str = None,
        wait_for_result: bool = True,
        timeout: int = 600,
        poll_interval: int = 5,
    ) -> MediaGenerationResult:
        """
        统一生成接口 - 自动处理同步/异步 API 差异
        
        根据模型的 api_type 自动选择处理方式：
        - SYNC: 直接调用同步接口，阻塞等待结果
        - ASYNC: 提交任务后轮询等待结果（如果 wait_for_result=True）
        
        Args:
            request: 生成请求
            model_id: 指定模型ID（可选，默认使用供应商默认模型）
            wait_for_result: 是否等待结果（仅对异步API有效）
            timeout: 超时时间(秒)，仅对异步API有效
            poll_interval: 轮询间隔(秒)，仅对异步API有效
        
        Returns:
            生成结果
        """
        # 获取模型能力
        model = self.get_model_capability(model_id or request.model)
        if not model:
            return MediaGenerationResult(
                task_id="",
                status=TaskStatus.FAILED,
                success=False,
                error_message=f"模型不存在: {model_id or request.model}",
            )
        
        # 根据 API 类型选择处理方式
        if model.is_sync:
            # 同步 API：直接调用并返回结果
            return await self._do_sync_generate(request, model)
        else:
            # 异步 API：提交任务
            result = await self._do_async_submit(request, model)
            
            if not result.success or not result.request_id:
                return result
            
            # 如果需要等待结果，则轮询
            if wait_for_result:
                return await self.wait(
                    result.request_id, 
                    timeout=timeout, 
                    poll_interval=poll_interval
                )
            
            # 不等待，直接返回包含 request_id 的结果
            return result
    
    async def submit(
        self, 
        request: MediaGenerationRequest,
        model_id: str = None,
    ) -> MediaGenerationResult:
        """
        提交任务（不等待结果）
        
        对于同步 API，会直接执行并返回结果。
        对于异步 API，会提交任务并返回 request_id。
        
        Args:
            request: 生成请求
            model_id: 指定模型ID
        
        Returns:
            提交结果（包含 request_id 或直接结果）
        """
        return await self.generate(
            request, 
            model_id=model_id, 
            wait_for_result=False
        )
    
    async def query(self, request_id: str) -> MediaGenerationResult:
        """
        查询任务状态
        
        仅对异步 API 有意义，同步 API 会返回错误。
        
        Args:
            request_id: 任务ID
        
        Returns:
            当前状态
        """
        if self.is_sync_api:
            return MediaGenerationResult(
                task_id=request_id,
                request_id=request_id,
                status=TaskStatus.FAILED,
                success=False,
                error_message="同步 API 不支持任务查询",
            )
        
        return await self._do_async_query(request_id)
    
    async def wait(
        self, 
        request_id: str, 
        timeout: int = 600,
        poll_interval: int = 5,
    ) -> MediaGenerationResult:
        """
        等待异步任务完成
        
        轮询查询任务状态直到完成、失败或超时。
        
        Args:
            request_id: 任务ID
            timeout: 超时时间(秒)
            poll_interval: 轮询间隔(秒)
        
        Returns:
            最终结果
        """
        if self.is_sync_api:
            return MediaGenerationResult(
                task_id=request_id,
                request_id=request_id,
                status=TaskStatus.FAILED,
                success=False,
                error_message="同步 API 不支持任务等待",
            )
        
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            result = await self._do_async_query(request_id)
            
            if result.status == TaskStatus.COMPLETED:
                # 获取完整结果
                return await self._do_async_get_result(request_id)
            
            elif result.status == TaskStatus.FAILED:
                return result
            
            elif result.status == TaskStatus.CANCELLED:
                return result
            
            # 继续等待
            await asyncio.sleep(poll_interval)
        
        # 超时
        return MediaGenerationResult(
            task_id=request_id,
            request_id=request_id,
            status=TaskStatus.FAILED,
            success=False,
            error_message=f"任务超时 ({timeout}秒)",
            elapsed_seconds=timeout,
        )
    
    async def cancel(self, request_id: str) -> bool:
        """取消任务（可选实现，默认不支持）"""
        return False
    
    async def stream(
        self, 
        request: MediaGenerationRequest
    ) -> AsyncGenerator[MediaGenerationResult, None]:
        """流式生成（可选实现）"""
        raise NotImplementedError("该供应商不支持流式生成")
    
    def supports_mode(self, mode: GenerationMode) -> bool:
        """检查是否支持指定模式"""
        info = self.get_capabilities()
        return mode in info.supported_modes
    
    def _map_request(self, request: MediaGenerationRequest, model: ModelCapability) -> Dict[str, Any]:
        """将统一请求映射为供应商特定格式（子类重写）"""
        raise NotImplementedError
    
    def _map_response(
        self, 
        response: Dict[str, Any], 
        model: ModelCapability,
        request: MediaGenerationRequest = None,
    ) -> MediaGenerationResult:
        """将供应商响应映射为统一格式（子类重写）"""
        raise NotImplementedError
```

### 3.2 供应商实现示例

```python
# ============================================================================
# Seedream Provider (图片生成) - 同步 API 示例
# ============================================================================

class SeedreamProvider(MediaProvider):
    """
    ByteDance Seedream 图片生成供应商
    
    特点：
    - 同步 API：调用后直接返回结果
    - 支持文生图和图生图
    - 响应快速（约 10-20 秒）
    """
    
    @property
    def provider_id(self) -> str:
        return "seedream"
    
    @property
    def provider_name(self) -> str:
        return "即梦 Seedream"
    
    def get_capabilities(self) -> ProviderInfo:
        return ProviderInfo(
            provider_id=self.provider_id,
            provider_name=self.provider_name,
            api_url="https://api.sora2.pub/v1/va/sync/predictions",
            api_key_env="FAL_API_KEY",
            api_type="sync",  # 同步 API
            models=[
                ModelCapability(
                    model_id="seedream-4.5",
                    model_name="即梦 4.5",
                    model_version="4.5",
                    api_type=ApiType.SYNC,  # 关键：标记为同步
                    is_default=True,
                    supported_modes=[
                        GenerationMode.TEXT_TO_IMAGE,
                        GenerationMode.IMAGE_TO_IMAGE,
                    ],
                    supported_aspect_ratios=[
                        AspectRatio.SQUARE,
                        AspectRatio.LANDSCAPE_16_9,
                        AspectRatio.PORTRAIT_9_16,
                        AspectRatio.LANDSCAPE_4_3,
                        AspectRatio.PORTRAIT_3_4,
                    ],
                    max_width=4096,
                    max_height=4096,
                    max_outputs=6,
                    supported_styles=[Style.REALISTIC, Style.ANIME, Style.ARTISTIC],
                    quality_tier="high",
                    quality_score=8.5,
                    avg_generation_time=15.0,
                    cost_per_generation=0.02,
                ),
                ModelCapability(
                    model_id="seedream-4.0",
                    model_name="即梦 4.0",
                    model_version="4.0",
                    api_type=ApiType.SYNC,  # 同步
                    is_default=False,
                    supported_modes=[GenerationMode.TEXT_TO_IMAGE, GenerationMode.IMAGE_TO_IMAGE],
                    quality_tier="standard",
                    quality_score=7.5,
                    avg_generation_time=8.0,
                    is_fast=True,
                    cost_per_generation=0.01,
                ),
            ],
        )
    
    async def _do_sync_generate(
        self, 
        request: MediaGenerationRequest,
        model: ModelCapability,
    ) -> MediaGenerationResult:
        """
        同步生成实现 - Seedream 直接调用并返回结果
        """
        from agents.image_tools import _generate_image_core
        import time
        
        start_time = time.time()
        
        # 映射请求参数
        params = self._map_request(request, model)
        
        # 直接调用（同步阻塞）
        result = _generate_image_core(**params)
        
        elapsed = time.time() - start_time
        
        # 映射响应
        return self._map_response(result, model, request, elapsed)
    
    async def _do_async_submit(
        self, 
        request: MediaGenerationRequest,
        model: ModelCapability,
    ) -> MediaGenerationResult:
        """Seedream 是同步 API，不实现异步提交"""
        raise NotImplementedError("Seedream 是同步 API，请使用 generate() 方法")
    
    async def _do_async_query(self, request_id: str) -> MediaGenerationResult:
        """Seedream 是同步 API，不支持任务查询"""
        raise NotImplementedError("Seedream 是同步 API，不支持任务查询")
    
    async def _do_async_get_result(self, request_id: str) -> MediaGenerationResult:
        """Seedream 是同步 API，不支持获取异步结果"""
        raise NotImplementedError("Seedream 是同步 API，不支持获取异步结果")
    
    def _map_request(self, request: MediaGenerationRequest, model: ModelCapability) -> Dict[str, Any]:
        """映射为 Seedream API 参数"""
        return {
            "prompt": request.prompt,
            "image_size": "auto_2K" if request.quality != Quality.ULTRA else "auto_4K",
            "aspect_ratio": request.aspect_ratio.value if request.aspect_ratio else None,
            "num_images": request.num_outputs,
            "seed": request.seed,
            "model": model.model_id,
        }
    
    def _map_response(
        self, 
        result: Dict[str, Any], 
        model: ModelCapability,
        request: MediaGenerationRequest = None,
        elapsed: float = None,
    ) -> MediaGenerationResult:
        """映射 Seedream 响应为统一格式"""
        if not result.get("success"):
            return MediaGenerationResult(
                task_id="",
                status=TaskStatus.FAILED,
                success=False,
                error_message=result.get("error", "生成失败"),
            )
        
        assets = [
            Asset(
                id=f"seedream_{i}",
                url=url,
                media_type=MediaType.IMAGE,
                seed=result.get("seed"),
            )
            for i, url in enumerate(result.get("urls", []))
        ]
        
        return MediaGenerationResult(
            task_id=f"sync_{result.get('seed', '')}",
            status=TaskStatus.COMPLETED,
            success=True,
            assets=assets,
            provider=UsedProviderInfo(
                provider_id=self.provider_id,
                provider_name=self.provider_name,
            ),
            model=UsedModelInfo(
                model_id=model.model_id,
                model_name=model.model_name,
                model_version=model.model_version,
                quality_tier=model.quality_tier,
            ),
            elapsed_seconds=elapsed,
        )


# ============================================================================
# Seedance Provider (视频生成) - 异步队列 API 示例
# ============================================================================

class SeedanceProvider(MediaProvider):
    """
    ByteDance Seedance 视频生成供应商
    
    特点：
    - 异步队列 API：提交后返回 request_id，需要轮询查询
    - 支持文生视频和图生视频
    - 生成耗时较长（约 1-3 分钟）
    """
    
    FAL_QUEUE_API_URL = "https://queue.fal.run"
    BYTEDANCE_REQUESTS_BASE = "fal-ai/bytedance/requests"
    
    # 模型端点映射
    ENDPOINTS = {
        "seedance-1.5-pro-t2v": "fal-ai/bytedance/seedance/v1.5/pro/text-to-video",
        "seedance-1.5-pro-i2v": "fal-ai/bytedance/seedance/v1.5/pro/image-to-video",
        "seedance-1.0-fast-t2v": "fal-ai/bytedance/seedance/v1/pro/fast/text-to-video",
        "seedance-1.0-fast-i2v": "fal-ai/bytedance/seedance/v1/pro/fast/image-to-video",
    }
    
    @property
    def provider_id(self) -> str:
        return "seedance"
    
    @property
    def provider_name(self) -> str:
        return "Seedance"
    
    def get_capabilities(self) -> ProviderInfo:
        return ProviderInfo(
            provider_id=self.provider_id,
            provider_name=self.provider_name,
            api_url=self.FAL_QUEUE_API_URL,
            api_key_env="FAL_API_KEY",
            api_type="async",  # 异步队列 API
            models=[
                ModelCapability(
                    model_id="seedance-1.5-pro",
                    model_name="Seedance 1.5 Pro",
                    model_version="1.5",
                    api_type=ApiType.ASYNC_QUEUE,  # 关键：标记为异步
                    is_default=True,
                    supported_modes=[
                        GenerationMode.TEXT_TO_VIDEO,
                        GenerationMode.IMAGE_TO_VIDEO,
                    ],
                    supported_aspect_ratios=[
                        AspectRatio.LANDSCAPE_16_9,
                        AspectRatio.PORTRAIT_9_16,
                        AspectRatio.SQUARE,
                    ],
                    max_width=1920,
                    max_height=1920,
                    supported_durations=[5.0, 10.0],
                    max_duration=10.0,
                    supported_resolutions=["480p", "720p", "1080p"],
                    supports_audio=True,
                    supported_styles=[Style.REALISTIC, Style.CINEMATIC],
                    quality_tier="high",
                    quality_score=9.0,
                    avg_generation_time=120.0,
                    cost_per_generation=0.10,
                ),
                ModelCapability(
                    model_id="seedance-1.0-fast",
                    model_name="Seedance 1.0 Fast",
                    model_version="1.0",
                    api_type=ApiType.ASYNC_QUEUE,  # 异步
                    is_default=False,
                    supported_modes=[GenerationMode.TEXT_TO_VIDEO, GenerationMode.IMAGE_TO_VIDEO],
                    supported_durations=[5.0],
                    max_duration=5.0,
                    quality_tier="standard",
                    quality_score=7.5,
                    avg_generation_time=45.0,
                    is_fast=True,
                    cost_per_generation=0.05,
                ),
            ],
        )
    
    def _get_headers(self) -> Dict[str, str]:
        """获取 API 请求头"""
        import os
        api_key = os.environ.get("FAL_API_KEY", "")
        return {
            "Authorization": f"Key {api_key}",
            "Content-Type": "application/json",
        }
    
    def _get_endpoint(self, model: ModelCapability, mode: GenerationMode) -> str:
        """获取模型端点"""
        suffix = "t2v" if mode == GenerationMode.TEXT_TO_VIDEO else "i2v"
        key = f"{model.model_id}-{suffix}"
        return self.ENDPOINTS.get(key, self.ENDPOINTS["seedance-1.5-pro-t2v"])
    
    async def _do_sync_generate(
        self, 
        request: MediaGenerationRequest,
        model: ModelCapability,
    ) -> MediaGenerationResult:
        """Seedance 是异步 API，不实现同步生成"""
        raise NotImplementedError("Seedance 是异步 API，请使用 submit() 或 generate(wait_for_result=True)")
    
    async def _do_async_submit(
        self, 
        request: MediaGenerationRequest,
        model: ModelCapability,
    ) -> MediaGenerationResult:
        """
        异步提交实现 - 提交任务到 FAL 队列
        """
        import requests as http_requests
        from datetime import datetime
        
        endpoint = self._get_endpoint(model, request.mode)
        params = self._map_request(request, model)
        
        try:
            response = http_requests.post(
                f"{self.FAL_QUEUE_API_URL}/{endpoint}",
                headers=self._get_headers(),
                json=params,
                timeout=60,
            )
            response.raise_for_status()
            result = response.json()
            
            request_id = result.get("request_id", "")
            if not request_id:
                return MediaGenerationResult(
                    task_id="",
                    status=TaskStatus.FAILED,
                    success=False,
                    error_message="未获取到任务ID",
                )
            
            return MediaGenerationResult(
                task_id=request_id,
                request_id=request_id,
                status=TaskStatus.QUEUED,
                success=True,
                message="任务已提交到队列",
                provider=UsedProviderInfo(
                    provider_id=self.provider_id,
                    provider_name=self.provider_name,
                ),
                model=UsedModelInfo(
                    model_id=model.model_id,
                    model_name=model.model_name,
                    model_version=model.model_version,
                ),
                created_at=datetime.now(),
            )
            
        except http_requests.exceptions.HTTPError as e:
            error_msg = f"HTTP 错误: {e.response.status_code}"
            try:
                error_msg += f" - {e.response.json()}"
            except:
                error_msg += f" - {e.response.text[:200]}"
            return MediaGenerationResult(
                task_id="",
                status=TaskStatus.FAILED,
                success=False,
                error_message=error_msg,
            )
        except Exception as e:
            return MediaGenerationResult(
                task_id="",
                status=TaskStatus.FAILED,
                success=False,
                error_message=str(e),
            )
    
    async def _do_async_query(self, request_id: str) -> MediaGenerationResult:
        """
        异步查询实现 - 查询任务状态
        """
        import requests as http_requests
        
        try:
            url = f"{self.FAL_QUEUE_API_URL}/{self.BYTEDANCE_REQUESTS_BASE}/{request_id}/status"
            response = http_requests.get(url, headers=self._get_headers(), timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # 映射状态
            status_map = {
                "IN_QUEUE": TaskStatus.QUEUED,
                "IN_PROGRESS": TaskStatus.PROCESSING,
                "COMPLETED": TaskStatus.COMPLETED,
                "FAILED": TaskStatus.FAILED,
            }
            status = status_map.get(data.get("status", ""), TaskStatus.PENDING)
            
            return MediaGenerationResult(
                task_id=request_id,
                request_id=request_id,
                status=status,
                success=status not in [TaskStatus.FAILED],
                progress=data.get("queue_position"),
                message=f"状态: {data.get('status')}",
            )
            
        except Exception as e:
            return MediaGenerationResult(
                task_id=request_id,
                request_id=request_id,
                status=TaskStatus.FAILED,
                success=False,
                error_message=str(e),
            )
    
    async def _do_async_get_result(self, request_id: str) -> MediaGenerationResult:
        """
        异步获取结果实现 - 获取完成任务的视频URL
        """
        import requests as http_requests
        from datetime import datetime
        
        try:
            url = f"{self.FAL_QUEUE_API_URL}/{self.BYTEDANCE_REQUESTS_BASE}/{request_id}"
            response = http_requests.get(url, headers=self._get_headers(), timeout=60)
            response.raise_for_status()
            data = response.json()
            
            # 提取视频URL
            video = data.get("video", {})
            if not video:
                output = data.get("output", {})
                video = output.get("video", {})
            
            video_url = video.get("url", "") if isinstance(video, dict) else str(video)
            
            assets = []
            if video_url:
                assets.append(Asset(
                    id=f"seedance_{request_id}",
                    url=video_url,
                    media_type=MediaType.VIDEO,
                    duration=video.get("duration") if isinstance(video, dict) else None,
                ))
            
            return MediaGenerationResult(
                task_id=request_id,
                request_id=request_id,
                status=TaskStatus.COMPLETED,
                success=True,
                assets=assets,
                completed_at=datetime.now(),
            )
            
        except Exception as e:
            return MediaGenerationResult(
                task_id=request_id,
                request_id=request_id,
                status=TaskStatus.FAILED,
                success=False,
                error_message=str(e),
            )
    
    def _map_request(self, request: MediaGenerationRequest, model: ModelCapability) -> Dict[str, Any]:
        """映射为 Seedance API 参数"""
        params = {
            "prompt": request.prompt,
            "aspect_ratio": request.aspect_ratio.value if request.aspect_ratio else "16:9",
            "resolution": request.extra_params.get("resolution", "720p"),
            "duration": str(int(request.duration)) if request.duration else "5",
        }
        
        # 图生视频需要 image_url
        if request.mode == GenerationMode.IMAGE_TO_VIDEO and request.inputs:
            params["image_url"] = request.inputs[0].url or request.inputs[0].path
        
        # Pro 模型支持音频
        if model.model_id == "seedance-1.5-pro":
            params["generate_audio"] = request.extra_params.get("generate_audio", True)
            params["enable_safety_checker"] = True
        
        return params
```

## 3.3 同步/异步 API 兼容处理

### 3.3.1 两种 API 类型对比

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                     同步 API vs 异步队列 API                                   │
├───────────────────────────────┬──────────────────────────────────────────────┤
│         同步 API (SYNC)        │           异步队列 API (ASYNC)               │
├───────────────────────────────┼──────────────────────────────────────────────┤
│  调用方式: POST → 等待 → 结果   │  调用方式: POST → request_id → 轮询 → 结果   │
│  响应时间: 10-30秒             │  响应时间: 1-5分钟                            │
│  适用场景: 图片生成、快速任务    │  适用场景: 视频生成、复杂任务                  │
│  代表供应商: Seedream          │  代表供应商: Seedance, Sora2, Replicate       │
├───────────────────────────────┴──────────────────────────────────────────────┤
│                                                                              │
│   同步 API 流程:                                                             │
│   ┌─────────┐    ┌─────────────┐    ┌─────────┐                             │
│   │ Client  │───▶│  API Call   │───▶│ Result  │                             │
│   └─────────┘    │ (等待10-30s) │    └─────────┘                             │
│                  └─────────────┘                                             │
│                                                                              │
│   异步队列 API 流程:                                                          │
│   ┌─────────┐    ┌─────────────┐    ┌────────────┐                          │
│   │ Client  │───▶│  Submit     │───▶│ request_id │                          │
│   └─────────┘    └─────────────┘    └────────────┘                          │
│        │                                   │                                 │
│        │         ┌─────────────┐           │                                 │
│        └────────▶│  Query      │◀──────────┘                                 │
│                  │ (每5s轮询)   │                                            │
│                  └─────────────┘                                             │
│                         │                                                    │
│                         ▼                                                    │
│                  ┌─────────────┐    ┌─────────┐                             │
│                  │ COMPLETED?  │───▶│ Result  │                             │
│                  └─────────────┘    └─────────┘                             │
│                                                                              │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 3.3.2 统一调用接口

无论底层是同步还是异步 API，上层调用方式保持一致：

```python
# 统一调用 - 自动处理同步/异步差异
result = await provider.generate(
    request=MediaGenerationRequest(
        prompt="A cute cat",
        mode=GenerationMode.TEXT_TO_IMAGE,
    ),
    wait_for_result=True,  # 是否等待结果（对异步API有效）
)

# 返回结果格式一致
if result.success:
    for asset in result.assets:
        print(f"生成结果: {asset.url}")
```

### 3.3.3 不同使用场景

```python
# === 场景1: 快速生成（同步API或等待异步结果）===
result = await provider.generate(request, wait_for_result=True)
# → 阻塞等待，直接返回最终结果

# === 场景2: 提交后立即返回（适合长时间任务）===
result = await provider.submit(request)
# → 同步API: 直接返回结果
# → 异步API: 返回 request_id，状态为 QUEUED/PENDING

if result.request_id and result.status != TaskStatus.COMPLETED:
    # 后续查询
    status = await provider.query(result.request_id)
    print(f"当前状态: {status.status}")
    
    # 或者等待完成
    final_result = await provider.wait(result.request_id, timeout=300)

# === 场景3: 批量任务（入队后异步处理）===
# 适用于任务队列系统，任务入队后由 Worker 处理
result = await service.generate(request, mode=ExecutionMode.QUEUE)
# → 无论同步还是异步API，都入队后返回 task_id
```

### 3.3.4 Service 层自动处理

`MediaGenerationService` 会根据模型的 `api_type` 自动选择处理方式：

```python
class MediaGenerationService:
    async def _sync_generate(self, request: MediaGenerationRequest) -> MediaGenerationResult:
        """同步生成 - 根据模型 API 类型自动处理"""
        target = self.router.select(request)
        model = target.model
        provider = target.provider
        
        if model.is_sync:
            # 同步 API：直接调用并返回
            return await provider.generate(request, wait_for_result=True)
        else:
            # 异步 API：提交并等待
            result = await provider.submit(request)
            if result.request_id:
                return await provider.wait(result.request_id)
            return result
    
    async def _queue_generate(self, request: MediaGenerationRequest) -> MediaGenerationResult:
        """队列生成 - 入队后立即返回"""
        target = self.router.select(request)
        
        # 构建任务参数，包含 API 类型信息
        task_params = {
            "request": request.model_dump(),
            "provider_id": target.provider.provider_id,
            "model_id": target.model.model_id,
            "api_type": target.model.api_type.value,  # 记录 API 类型
        }
        
        # 入队
        result = create_task.invoke({...})
        return MediaGenerationResult(
            task_id=result["task_id"],
            status=TaskStatus.PENDING,
            ...
        )
```

### 3.3.5 Worker 处理逻辑

```python
class MediaWorker:
    async def _process_task(self, task: Dict[str, Any]):
        """处理队列任务 - 根据 API 类型选择处理方式"""
        input_params = json.loads(task.get("input_params", "{}"))
        api_type = input_params.get("api_type", "sync")
        provider = self._get_provider(input_params.get("provider_id"))
        request = MediaGenerationRequest(**input_params.get("request", {}))
        model_id = input_params.get("model_id")
        
        if api_type == "sync":
            # 同步 API：直接调用并获取结果
            result = await provider.generate(
                request, 
                model_id=model_id,
                wait_for_result=True
            )
        else:
            # 异步 API：提交并等待
            submit_result = await provider.submit(request, model_id=model_id)
            if submit_result.request_id:
                result = await provider.wait(
                    submit_result.request_id,
                    timeout=600,
                    poll_interval=5,
                )
            else:
                result = submit_result
        
        # 更新任务状态
        if result.success:
            update_task_status.invoke({
                "task_id": task["id"],
                "status": "completed",
                "output_result": json.dumps(result.model_dump(), default=str),
            })
        else:
            update_task_status.invoke({
                "task_id": task["id"],
                "status": "failed",
                "error_message": result.error_message,
            })
```

## 4. 路由器设计

### 4.1 Provider Router (支持多模型)

```python
@dataclass
class SelectedTarget:
    """选择结果"""
    provider: 'MediaProvider'
    provider_info: ProviderInfo
    model: ModelCapability


class ProviderRouter:
    """供应商和模型路由器"""
    
    def __init__(self, registry: ProviderRegistry):
        self.registry = registry
        self._providers: Dict[str, 'MediaProvider'] = {}
    
    def register_provider(self, provider: 'MediaProvider'):
        """注册供应商实例"""
        self._providers[provider.provider_id] = provider
    
    def select(self, request: MediaGenerationRequest) -> SelectedTarget:
        """
        根据请求选择供应商和模型
        
        选择优先级:
        1. 如果指定了 model，直接使用（自动确定 provider）
        2. 如果指定了 provider，使用其默认模型
        3. 根据 provider_priority 策略自动选择
        """
        
        # === 情况1: 指定了具体模型 ===
        if request.model:
            return self._select_by_model(request)
        
        # === 情况2: 指定了供应商（但未指定模型）===
        if request.provider:
            return self._select_by_provider(request)
        
        # === 情况3: 自动选择 ===
        return self._auto_select(request)
    
    def _select_by_model(self, request: MediaGenerationRequest) -> SelectedTarget:
        """根据模型ID选择"""
        model_id = request.model
        
        # 查找模型所属的供应商
        provider_info, model = self.registry.find_model_by_id(model_id)
        
        if not provider_info or not model:
            raise ValueError(f"模型不存在: {model_id}")
        
        if not model.is_available:
            raise ValueError(f"模型不可用: {model_id}")
        
        if request.mode not in model.supported_modes:
            raise ValueError(
                f"模型 {model_id} 不支持 {request.mode}，"
                f"支持: {model.supported_modes}"
            )
        
        # 获取供应商实例
        provider = self._providers.get(provider_info.provider_id)
        if not provider:
            raise ValueError(f"供应商未注册: {provider_info.provider_id}")
        
        return SelectedTarget(
            provider=provider,
            provider_info=provider_info,
            model=model,
        )
    
    def _select_by_provider(self, request: MediaGenerationRequest) -> SelectedTarget:
        """根据供应商选择（使用默认或最优模型）"""
        provider_id = request.provider
        
        provider_info = self.registry.get_provider(provider_id)
        if not provider_info:
            raise ValueError(f"供应商不存在: {provider_id}")
        
        # 获取该供应商支持此模式的模型
        models = provider_info.get_models_for_mode(request.mode)
        
        # 过滤排除的模型
        models = [m for m in models if m.model_id not in request.excluded_models]
        
        if not models:
            raise ValueError(
                f"供应商 {provider_id} 没有支持 {request.mode} 的可用模型"
            )
        
        # 根据策略选择模型
        model = self._select_best_model(models, request)
        
        provider = self._providers.get(provider_id)
        if not provider:
            raise ValueError(f"供应商未注册: {provider_id}")
        
        return SelectedTarget(
            provider=provider,
            provider_info=provider_info,
            model=model,
        )
    
    def _auto_select(self, request: MediaGenerationRequest) -> SelectedTarget:
        """自动选择供应商和模型"""
        
        # 收集所有候选模型
        candidates: List[tuple[ProviderInfo, ModelCapability]] = []
        
        for provider_info in self.registry.providers.values():
            # 过滤排除的供应商
            if provider_info.provider_id in request.excluded_providers:
                continue
            
            # 获取支持此模式的模型
            models = provider_info.get_models_for_mode(request.mode)
            
            # 过滤排除的模型
            models = [m for m in models if m.model_id not in request.excluded_models]
            
            for model in models:
                candidates.append((provider_info, model))
        
        if not candidates:
            raise ValueError(f"没有可用的模型支持 {request.mode}")
        
        # 根据策略排序
        if request.provider_priority == ProviderPriority.COST:
            candidates.sort(key=lambda x: x[1].cost_per_generation)
        
        elif request.provider_priority == ProviderPriority.SPEED:
            candidates.sort(key=lambda x: x[1].avg_generation_time)
        
        elif request.provider_priority == ProviderPriority.QUALITY:
            candidates.sort(key=lambda x: -x[1].quality_score)
        
        else:  # AUTO - 综合评估
            candidates.sort(key=lambda x: self._compute_score(x[1], request))
        
        # 选择最优
        provider_info, model = candidates[0]
        provider = self._providers.get(provider_info.provider_id)
        
        if not provider:
            raise ValueError(f"供应商未注册: {provider_info.provider_id}")
        
        return SelectedTarget(
            provider=provider,
            provider_info=provider_info,
            model=model,
        )
    
    def _select_best_model(
        self, 
        models: List[ModelCapability], 
        request: MediaGenerationRequest
    ) -> ModelCapability:
        """从模型列表中选择最优模型"""
        
        if not models:
            raise ValueError("没有可用模型")
        
        # 根据质量要求筛选
        quality_tier_order = ["draft", "standard", "high", "ultra"]
        requested_tier = request.quality.value
        requested_idx = quality_tier_order.index(requested_tier)
        
        # 优先选择匹配质量等级的模型
        matching = [
            m for m in models 
            if quality_tier_order.index(m.quality_tier) >= requested_idx
        ]
        
        if matching:
            models = matching
        
        # 根据策略排序
        if request.provider_priority == ProviderPriority.COST:
            models.sort(key=lambda m: m.cost_per_generation)
        elif request.provider_priority == ProviderPriority.SPEED:
            models.sort(key=lambda m: m.avg_generation_time)
        elif request.provider_priority == ProviderPriority.QUALITY:
            models.sort(key=lambda m: -m.quality_score)
        else:
            # 默认：优先默认模型，然后按质量排序
            models.sort(key=lambda m: (not m.is_default, -m.quality_score))
        
        return models[0]
    
    def _compute_score(
        self, 
        model: ModelCapability, 
        request: MediaGenerationRequest
    ) -> float:
        """计算模型综合得分（越低越好）"""
        
        # 权重根据请求调整
        if request.quality == Quality.DRAFT:
            w_cost, w_speed, w_quality = 0.3, 0.5, 0.2
        elif request.quality == Quality.ULTRA:
            w_cost, w_speed, w_quality = 0.1, 0.2, 0.7
        else:
            w_cost, w_speed, w_quality = 0.3, 0.3, 0.4
        
        # 归一化得分
        cost_score = model.cost_per_generation / 0.5
        speed_score = model.avg_generation_time / 300
        quality_score = (10 - model.quality_score) / 10
        
        # 快速模型加分
        if model.is_fast and request.quality in [Quality.DRAFT, Quality.STANDARD]:
            speed_score *= 0.5
        
        return w_cost * cost_score + w_speed * speed_score + w_quality * quality_score
    
    def list_models(
        self, 
        mode: GenerationMode = None,
        provider_id: str = None,
    ) -> List[dict]:
        """列出可用模型"""
        if provider_id:
            provider_info = self.registry.get_provider(provider_id)
            if not provider_info:
                return []
            models = provider_info.get_models_for_mode(mode) if mode else provider_info.models
            return [
                {
                    "provider_id": provider_info.provider_id,
                    "provider_name": provider_info.provider_name,
                    **model.model_dump(include={
                        "model_id", "model_name", "quality_tier", 
                        "is_fast", "is_default", "cost_per_generation",
                        "supported_modes", "avg_generation_time"
                    })
                }
                for model in models if model.is_available
            ]
        
        return self.registry.list_all_models(mode)
    
    def get_model_info(self, model_id: str) -> Optional[dict]:
        """获取模型详细信息"""
        provider_info, model = self.registry.find_model_by_id(model_id)
        if not model:
            return None
        return {
            "provider_id": provider_info.provider_id,
            "provider_name": provider_info.provider_name,
            **model.model_dump()
        }
```

## 5. 统一服务层

### 5.1 MediaGenerationService

```python
class MediaGenerationService:
    """统一媒体生成服务"""
    
    def __init__(
        self, 
        router: ProviderRouter,
        asset_storage: Optional[AssetStorage] = None,
    ):
        self.router = router
        self.storage = asset_storage or LocalAssetStorage()
        self._tasks: Dict[str, MediaGenerationResult] = {}
    
    async def generate(
        self, 
        request: MediaGenerationRequest,
        wait: bool = True,
        save_locally: bool = False,
        save_path: Optional[str] = None,
    ) -> MediaGenerationResult:
        """
        生成媒体内容
        
        Args:
            request: 生成请求
            wait: 是否等待完成（异步任务）
            save_locally: 是否保存到本地
            save_path: 本地保存路径
        
        Returns:
            生成结果
        """
        # 1. 选择供应商
        provider = self.router.select_provider(request)
        
        # 2. 提交任务
        result = await provider.submit(request)
        
        # 3. 存储任务信息
        self._tasks[result.task_id] = result
        
        # 4. 等待完成（如果需要）
        if wait and result.status not in [TaskStatus.COMPLETED, TaskStatus.FAILED]:
            result = await provider.wait(result.request_id)
            self._tasks[result.task_id] = result
        
        # 5. 保存到本地（如果需要）
        if save_locally and result.success and result.assets:
            await self._save_assets(result, save_path)
        
        return result
    
    async def submit(
        self, 
        request: MediaGenerationRequest
    ) -> MediaGenerationResult:
        """提交异步任务"""
        return await self.generate(request, wait=False)
    
    async def query(self, task_id: str) -> MediaGenerationResult:
        """查询任务状态"""
        if task_id in self._tasks:
            cached = self._tasks[task_id]
            if cached.status in [TaskStatus.COMPLETED, TaskStatus.FAILED]:
                return cached
        
        # 从供应商查询
        # TODO: 需要知道是哪个供应商的任务
        raise NotImplementedError
    
    async def wait(
        self, 
        task_id: str, 
        timeout: int = 600
    ) -> MediaGenerationResult:
        """等待任务完成"""
        raise NotImplementedError
    
    async def batch_generate(
        self,
        requests: List[MediaGenerationRequest],
        concurrency: int = 3,
    ) -> List[MediaGenerationResult]:
        """批量生成"""
        import asyncio
        semaphore = asyncio.Semaphore(concurrency)
        
        async def _gen(req):
            async with semaphore:
                return await self.generate(req)
        
        return await asyncio.gather(*[_gen(r) for r in requests])
    
    async def _save_assets(
        self, 
        result: MediaGenerationResult, 
        save_path: Optional[str]
    ):
        """保存素材到本地"""
        for asset in result.assets:
            local_path = await self.storage.save(asset.url, save_path)
            asset.local_path = local_path
    
    def get_providers(
        self, 
        mode: Optional[GenerationMode] = None
    ) -> List[ProviderCapability]:
        """获取可用供应商"""
        return self.router.get_available_providers(mode)
```

## 6. LangChain 工具集成

### 6.1 统一工具定义

```python
from langchain_core.tools import tool

# 全局服务实例（懒加载）
_service: Optional[MediaGenerationService] = None

def get_service() -> MediaGenerationService:
    global _service
    if _service is None:
        _service = _create_default_service()
    return _service


@tool
def generate_image(
    prompt: str,
    aspect_ratio: str = "1:1",
    style: str = "",
    quality: str = "standard",
    num_images: int = 1,
    provider: str = "",
    save_path: str = "",
) -> str:
    """
    生成图片 - 根据文字描述生成图像
    
    支持多个供应商: Seedream(即梦), DALL-E, Midjourney, Stable Diffusion 等
    系统会自动选择最优供应商，也可以手动指定。
    
    Args:
        prompt: 图像描述提示词，建议使用详细的描述
        aspect_ratio: 宽高比 - "1:1", "16:9", "9:16", "4:3", "3:4"
        style: 视觉风格 - "realistic", "anime", "cinematic", "artistic" 等
        quality: 质量等级 - "draft"(快速), "standard", "high", "ultra"
        num_images: 生成数量 (1-6)
        provider: 指定供应商 (可选) - "seedream", "dalle", "midjourney" 等
        save_path: 本地保存路径 (可选)
        
    Returns:
        JSON格式结果: {"success": true, "assets": [...], "provider": {...}}
    """
    import asyncio
    
    request = MediaGenerationRequest(
        prompt=prompt,
        mode=GenerationMode.TEXT_TO_IMAGE,
        aspect_ratio=AspectRatio(aspect_ratio) if aspect_ratio else AspectRatio.SQUARE,
        style=Style(style) if style else None,
        quality=Quality(quality),
        num_outputs=num_images,
        provider_priority=ProviderPriority.SPECIFIC if provider else ProviderPriority.AUTO,
        preferred_provider=provider if provider else None,
    )
    
    result = asyncio.run(get_service().generate(
        request, 
        save_locally=bool(save_path),
        save_path=save_path,
    ))
    
    return json.dumps(result.model_dump(), ensure_ascii=False, indent=2, default=str)


@tool
def generate_video(
    prompt: str,
    image_url: str = "",
    aspect_ratio: str = "16:9",
    duration: float = 5.0,
    style: str = "",
    quality: str = "standard",
    provider: str = "",
    wait: bool = True,
    save_path: str = "",
) -> str:
    """
    生成视频 - 根据文字或图片生成视频
    
    支持多个供应商: Seedance, Sora2, Runway, Pika, Kling 等
    系统会自动选择最优供应商，也可以手动指定。
    
    Args:
        prompt: 视频描述提示词
        image_url: 参考图片URL (可选，用于图生视频)
        aspect_ratio: 宽高比 - "16:9"(横屏), "9:16"(竖屏), "1:1"
        duration: 视频时长(秒) - 通常支持 5s, 10s, 15s, 25s
        style: 视觉风格 - "realistic", "anime", "cinematic" 等
        quality: 质量等级 - "draft"(快速), "standard", "high"
        provider: 指定供应商 (可选) - "seedance", "sora2", "runway" 等
        wait: 是否等待完成 (视频生成较慢，可设为 False 返回任务ID后续查询)
        save_path: 本地保存路径 (可选)
        
    Returns:
        JSON格式结果: {"success": true, "task_id": "...", "assets": [...]}
    """
    import asyncio
    
    mode = GenerationMode.IMAGE_TO_VIDEO if image_url else GenerationMode.TEXT_TO_VIDEO
    inputs = [MediaInput(url=image_url)] if image_url else []
    
    request = MediaGenerationRequest(
        prompt=prompt,
        mode=mode,
        inputs=inputs,
        aspect_ratio=AspectRatio(aspect_ratio),
        duration=duration,
        style=Style(style) if style else None,
        quality=Quality(quality),
        provider_priority=ProviderPriority.SPECIFIC if provider else ProviderPriority.AUTO,
        preferred_provider=provider if provider else None,
    )
    
    result = asyncio.run(get_service().generate(
        request,
        wait=wait,
        save_locally=bool(save_path),
        save_path=save_path,
    ))
    
    return json.dumps(result.model_dump(), ensure_ascii=False, indent=2, default=str)


@tool
def query_generation_task(task_id: str) -> str:
    """
    查询生成任务状态
    
    用于查询异步提交的任务进度。
    
    Args:
        task_id: 任务ID（从 generate_video 等工具返回）
        
    Returns:
        JSON格式结果: {"status": "processing", "progress": 60, ...}
    """
    import asyncio
    result = asyncio.run(get_service().query(task_id))
    return json.dumps(result.model_dump(), ensure_ascii=False, indent=2, default=str)


@tool
def list_media_providers(media_type: str = "") -> str:
    """
    列出可用的媒体生成供应商
    
    Args:
        media_type: 媒体类型 - "image" 或 "video"，留空返回全部
        
    Returns:
        JSON格式的供应商列表
    """
    mode = None
    if media_type == "image":
        mode = GenerationMode.TEXT_TO_IMAGE
    elif media_type == "video":
        mode = GenerationMode.TEXT_TO_VIDEO
    
    providers = get_service().get_providers(mode)
    return json.dumps(
        [p.model_dump() for p in providers], 
        ensure_ascii=False, 
        indent=2
    )


# 工具列表
UNIFIED_MEDIA_TOOLS = [
    generate_image,
    generate_video,
    query_generation_task,
    list_media_providers,
]
```

## 7. 目录结构

```
agents/
├── media_generation/                    # 统一媒体生成模块
│   ├── __init__.py
│   ├── models.py                        # 数据模型定义
│   ├── service.py                       # MediaGenerationService
│   ├── router.py                        # ProviderRouter
│   ├── tools.py                         # LangChain 工具定义
│   │
│   ├── providers/                       # 供应商实现
│   │   ├── __init__.py
│   │   ├── base.py                      # MediaProvider 基类
│   │   ├── seedream_provider.py         # 即梦图片
│   │   ├── seedance_provider.py         # Seedance 视频
│   │   ├── sora2_provider.py            # Sora2 视频
│   │   ├── replicate_provider.py        # Replicate 通用
│   │   ├── runway_provider.py           # Runway 视频
│   │   ├── pika_provider.py             # Pika 视频
│   │   └── kling_provider.py            # 可灵视频
│   │
│   ├── storage/                         # 素材存储
│   │   ├── __init__.py
│   │   ├── base.py                      # Storage 基类
│   │   ├── local_storage.py             # 本地存储
│   │   └── oss_storage.py               # OSS 存储
│   │
│   └── config/                          # 配置
│       ├── __init__.py
│       ├── providers.yaml               # 供应商配置
│       └── defaults.yaml                # 默认参数
```

## 8. 配置文件示例

### 8.1 providers.yaml (完整多模型配置)

```yaml
# 统一媒体生成供应商配置
# 支持多供应商、多模型

# ============================================================================
# 图片生成供应商
# ============================================================================

providers:
  
  # === 即梦 Seedream (ByteDance) ===
  # 同步 API：调用后直接返回结果，无需轮询
  seedream:
    provider_id: "seedream"
    provider_name: "即梦"
    provider_name_en: "Seedream"
    description: "字节跳动出品的高质量图片生成模型"
    api_url: "https://api.sora2.pub/v1/va/sync/predictions"
    api_key_env: "FAL_API_KEY"
    api_type: "sync"  # 同步 API
    
    models:
      - model_id: "seedream-4.5"
        model_name: "即梦 4.5"
        model_version: "4.5"
        api_type: "sync"  # 关键：同步 API，调用后直接返回结果
        is_default: true
        supported_modes: ["text_to_image", "image_to_image"]
        supported_aspect_ratios: ["1:1", "16:9", "9:16", "4:3", "3:4", "21:9", "3:2", "2:3"]
        max_width: 4096
        max_height: 4096
        max_outputs: 6
        supported_styles: ["realistic", "anime", "artistic", "cinematic"]
        quality_tier: "high"
        quality_score: 8.5
        avg_generation_time: 15.0
        is_fast: false
        cost_per_generation: 0.02
        cost_unit: "per_image"
        extra_features: ["seed_control", "negative_prompt", "safety_checker"]
      
      - model_id: "seedream-4.0"
        model_name: "即梦 4.0"
        model_version: "4.0"
        api_type: "sync"  # 同步 API
        is_default: false
        supported_modes: ["text_to_image", "image_to_image"]
        supported_aspect_ratios: ["1:1", "16:9", "9:16", "4:3", "3:4"]
        max_width: 4096
        max_height: 4096
        max_outputs: 6
        supported_styles: ["realistic", "anime"]
        quality_tier: "standard"
        quality_score: 7.5
        avg_generation_time: 8.0
        is_fast: true
        cost_per_generation: 0.01
        cost_unit: "per_image"
        extra_features: ["seed_control", "safety_checker"]
  
  # === Replicate (多模型平台) ===
  # 异步队列 API：提交后返回任务ID，需要轮询查询
  replicate:
    provider_id: "replicate"
    provider_name: "Replicate"
    description: "云端 AI 模型运行平台，支持多种开源模型"
    api_url: "https://api.replicate.com/v1"
    api_key_env: "REPLICATE_API_TOKEN"
    api_type: "async"  # 异步队列 API
    
    models:
      - model_id: "flux-1.1-pro"
        model_name: "FLUX 1.1 Pro"
        model_version: "1.1"
        api_type: "async"  # 异步：提交后返回 prediction_id，需轮询
        is_default: true
        supported_modes: ["text_to_image"]
        supported_aspect_ratios: ["1:1", "16:9", "9:16", "4:3", "3:4", "21:9"]
        max_width: 1440
        max_height: 1440
        max_outputs: 4
        supported_styles: ["realistic", "artistic", "cinematic"]
        quality_tier: "ultra"
        quality_score: 9.0
        avg_generation_time: 30.0
        is_fast: false
        cost_per_generation: 0.04
        api_endpoint: "black-forest-labs/flux-1.1-pro"
        extra_features: ["seed_control", "aspect_ratio_any"]
      
      - model_id: "flux-schnell"
        model_name: "FLUX Schnell"
        api_type: "async"  # 异步（但速度快）
        is_default: false
        supported_modes: ["text_to_image"]
        supported_aspect_ratios: ["1:1", "16:9", "9:16"]
        max_width: 1024
        max_height: 1024
        max_outputs: 4
        quality_tier: "draft"
        quality_score: 7.0
        avg_generation_time: 5.0
        is_fast: true
        cost_per_generation: 0.003
        api_endpoint: "black-forest-labs/flux-schnell"
      
      - model_id: "sdxl"
        model_name: "Stable Diffusion XL"
        model_version: "1.0"
        api_type: "async"  # 异步
        supported_modes: ["text_to_image", "image_to_image"]
        supported_aspect_ratios: ["1:1", "16:9", "9:16"]
        max_width: 1024
        max_height: 1024
        max_outputs: 4
        supported_styles: ["realistic", "anime", "artistic", "fantasy", "cyberpunk"]
        quality_tier: "standard"
        quality_score: 7.5
        avg_generation_time: 20.0
        is_fast: false
        cost_per_generation: 0.0023
        api_endpoint: "stability-ai/sdxl"
        extra_features: ["seed_control", "negative_prompt", "lora_support"]

  # === Seedance 视频 (ByteDance) ===
  # 异步队列 API：提交后返回 request_id，需要轮询查询状态
  seedance:
    provider_id: "seedance"
    provider_name: "Seedance"
    description: "字节跳动 Seedance 视频生成模型"
    api_url: "https://queue.fal.run"
    api_key_env: "FAL_API_KEY"
    api_type: "async"  # 异步队列 API
    
    models:
      - model_id: "seedance-1.5-pro"
        model_name: "Seedance 1.5 Pro"
        model_version: "1.5"
        api_type: "async"  # 关键：异步队列，提交后返回 request_id
        is_default: true
        supported_modes: ["text_to_video", "image_to_video"]
        supported_aspect_ratios: ["16:9", "9:16", "1:1"]
        max_width: 1920
        max_height: 1920
        supported_durations: [5.0, 10.0]
        max_duration: 10.0
        supported_resolutions: ["480p", "720p", "1080p"]
        supports_audio: true
        supported_styles: ["realistic", "cinematic"]
        quality_tier: "high"
        quality_score: 9.0
        avg_generation_time: 120.0
        is_fast: false
        cost_per_generation: 0.10
        cost_unit: "per_video"
        api_endpoint: "fal-ai/bytedance/seedance/v1.5/pro"
        extra_features: ["audio_generation", "safety_checker"]
      
      - model_id: "seedance-1.0-fast"
        model_name: "Seedance 1.0 Fast"
        model_version: "1.0"
        api_type: "async"  # 异步（但生成速度较快）
        is_default: false
        supported_modes: ["text_to_video", "image_to_video"]
        supported_aspect_ratios: ["16:9", "9:16", "1:1"]
        max_width: 1280
        max_height: 1280
        supported_durations: [5.0]
        max_duration: 5.0
        supported_resolutions: ["480p", "720p"]
        supports_audio: false
        quality_tier: "standard"
        quality_score: 7.5
        avg_generation_time: 45.0
        is_fast: true
        cost_per_generation: 0.05
        cost_unit: "per_video"
        api_endpoint: "fal-ai/bytedance/seedance/v1/pro/fast"

  # === Sora2 视频 ===
  # 异步队列 API：提交后返回任务ID，需要轮询查询
  sora2:
    provider_id: "sora2"
    provider_name: "Sora2"
    description: "Sora2 视频生成平台"
    api_url: "https://api.dyuapi.com/v1/videos"
    api_key_env: "SORA2_API_KEY"
    api_type: "async"  # 异步队列 API
    
    models:
      - model_id: "sora2-portrait"
        model_name: "Sora2 竖屏"
        api_type: "async"  # 异步：提交后返回 task_id
        is_default: true
        supported_modes: ["text_to_video", "image_to_video"]
        supported_aspect_ratios: ["9:16"]
        max_duration: 10.0
        supported_durations: [5.0, 10.0]
        supported_resolutions: ["720p", "1080p"]
        supported_styles: ["realistic", "anime", "cinematic"]
        quality_tier: "high"
        quality_score: 8.5
        avg_generation_time: 90.0
        cost_per_generation: 0.08
      
      - model_id: "sora2-landscape"
        model_name: "Sora2 横屏"
        api_type: "async"  # 异步
        supported_modes: ["text_to_video", "image_to_video"]
        supported_aspect_ratios: ["16:9"]
        max_duration: 10.0
        supported_durations: [5.0, 10.0]
        supported_resolutions: ["720p", "1080p"]
        supported_styles: ["realistic", "anime", "cinematic"]
        quality_tier: "high"
        quality_score: 8.5
        avg_generation_time: 90.0
        cost_per_generation: 0.08
      
      - model_id: "sora2-pro-portrait-25s"
        model_name: "Sora2 Pro 竖屏 25秒"
        api_type: "async"  # 异步
        supported_modes: ["text_to_video", "image_to_video"]
        supported_aspect_ratios: ["9:16"]
        max_duration: 25.0
        supported_durations: [15.0, 20.0, 25.0]
        supported_resolutions: ["1080p"]
        quality_tier: "ultra"
        quality_score: 9.5
        avg_generation_time: 180.0
        cost_per_generation: 0.25
      
      - model_id: "sora2-pro-landscape-25s"
        model_name: "Sora2 Pro 横屏 25秒"
        api_type: "async"  # 异步
        supported_modes: ["text_to_video", "image_to_video"]
        supported_aspect_ratios: ["16:9"]
        max_duration: 25.0
        supported_durations: [15.0, 20.0, 25.0]
        supported_resolutions: ["1080p"]
        quality_tier: "ultra"
        quality_score: 9.5
        avg_generation_time: 180.0
        cost_per_generation: 0.25

  # === 可灵 Kling (快手) ===
  # 异步队列 API
  kling:
    provider_id: "kling"
    provider_name: "可灵"
    provider_name_en: "Kling"
    description: "快手可灵视频生成模型"
    api_url: "https://api.klingai.com/v1"
    api_key_env: "KLING_API_KEY"
    api_type: "async"  # 异步队列 API
    is_available: false  # 待接入
    
    models:
      - model_id: "kling-1.5"
        model_name: "可灵 1.5"
        api_type: "async"  # 异步
        supported_modes: ["text_to_video", "image_to_video"]
        supported_aspect_ratios: ["16:9", "9:16", "1:1"]
        max_duration: 10.0
        quality_tier: "high"
        quality_score: 9.0
        avg_generation_time: 120.0
        cost_per_generation: 0.15
        is_available: false

# ============================================================================
# 路由配置
# ============================================================================

routing:
  # 默认选择策略
  default_strategy: "auto"  # auto | cost | speed | quality
  
  # 默认模型
  default_image_model: "seedream-4.5"
  default_video_model: "seedance-1.5-pro"
  
  # 失败重试
  fallback_enabled: true
  max_retries: 2
  
  # 质量等级与模型映射（自动选择时使用）
  quality_model_mapping:
    image:
      draft: ["flux-schnell", "seedream-4.0"]
      standard: ["seedream-4.0", "sdxl"]
      high: ["seedream-4.5", "flux-1.1-pro"]
      ultra: ["flux-1.1-pro"]
    video:
      draft: ["seedance-1.0-fast"]
      standard: ["seedance-1.0-fast", "sora2-portrait"]
      high: ["seedance-1.5-pro", "sora2-portrait"]
      ultra: ["sora2-pro-portrait-25s", "sora2-pro-landscape-25s"]
```

## 9. 使用示例

### 9.1 基础使用（自动选择模型 + 自动处理同步/异步）

```python
from agents.media_generation import MediaGenerationService, MediaGenerationRequest
from agents.media_generation.models import GenerationMode, AspectRatio, Quality

# 创建服务
service = MediaGenerationService.create_default()

# === 文生图（同步 API - Seedream）===
# 自动选择 Seedream，调用后直接返回结果（约 15秒）
result = await service.generate(
    MediaGenerationRequest(
        prompt="A cute cat sitting on a windowsill, anime style",
        mode=GenerationMode.TEXT_TO_IMAGE,
        aspect_ratio=AspectRatio.LANDSCAPE_16_9,
        quality=Quality.HIGH,
    ),
    save_locally=True,
    save_path="./output/images/",
)

print(f"生成成功: {result.success}")
print(f"供应商: {result.provider.provider_name}")  # "即梦 Seedream"
print(f"模型: {result.model.model_name}")           # "即梦 4.5"
print(f"API类型: 同步 (直接返回结果)")
for asset in result.assets:
    print(f"  - {asset.url}")


# === 文生视频（异步 API - Seedance）===
# 自动选择 Seedance，提交后轮询等待结果（约 2分钟）
video_result = await service.generate(
    MediaGenerationRequest(
        prompt="A cat walking across a sunlit room, slow motion",
        mode=GenerationMode.TEXT_TO_VIDEO,
        aspect_ratio=AspectRatio.LANDSCAPE_16_9,
        duration=5.0,
    ),
    wait=True,  # 等待异步任务完成
)

print(f"视频生成成功: {video_result.success}")
print(f"API类型: 异步队列 (提交后轮询)")
print(f"耗时: {video_result.elapsed_seconds}秒")
if video_result.assets:
    print(f"视频URL: {video_result.assets[0].url}")
```

### 9.2 同步/异步模式控制

```python
# === 场景1: 快速生成（默认行为）===
# 同步API直接返回，异步API等待完成
result = await service.generate(request, wait=True)

# === 场景2: 提交后不等待（适合长时间任务）===
# 提交任务后立即返回，获取 task_id/request_id
result = await service.generate(request, wait=False)

if result.status != TaskStatus.COMPLETED:
    print(f"任务已提交: {result.request_id}")
    print(f"当前状态: {result.status}")  # QUEUED 或 PENDING
    
    # 后续手动查询
    status = await service.query(result.task_id)
    print(f"进度: {status.progress}%")
    
    # 或者手动等待
    final = await service.wait(result.task_id, timeout=300)


# === 场景3: 直接使用 Provider（底层控制）===
provider = service.router.select(request).provider
model = service.router.select(request).model

if model.is_sync:
    # 同步模型：直接生成
    result = await provider.generate(request)
else:
    # 异步模型：可选择提交后轮询
    submit_result = await provider.submit(request)
    
    # 手动控制轮询
    while True:
        status = await provider.query(submit_result.request_id)
        if status.status == TaskStatus.COMPLETED:
            result = await provider._do_async_get_result(submit_result.request_id)
            break
        elif status.status == TaskStatus.FAILED:
            raise Exception(status.error_message)
        await asyncio.sleep(5)


# === 场景4: 判断模型 API 类型 ===
from agents.media_generation.models import ApiType

model_info = service.get_model_info("seedream-4.5")
if model_info["api_type"] == "sync":
    print("这是同步API模型，调用后直接返回结果")
else:
    print("这是异步API模型，需要提交后轮询查询")
```

### 9.3 指定模型

```python
# === 方式1: 直接指定模型ID ===
# 系统会自动找到对应的供应商

# 使用 FLUX 1.1 Pro（高质量）
result = await service.generate(
    MediaGenerationRequest(
        prompt="A futuristic city at night, photorealistic",
        mode=GenerationMode.TEXT_TO_IMAGE,
        model="flux-1.1-pro",  # 直接指定模型
    )
)

# 使用 FLUX Schnell（快速预览）
result = await service.generate(
    MediaGenerationRequest(
        prompt="Quick concept sketch of a robot",
        mode=GenerationMode.TEXT_TO_IMAGE,
        model="flux-schnell",  # 快速模型
    )
)

# 使用即梦 4.0（速度快）
result = await service.generate(
    MediaGenerationRequest(
        prompt="简约风格的 logo 设计",
        mode=GenerationMode.TEXT_TO_IMAGE,
        model="seedream-4.0",
    )
)

# 使用即梦 4.5（高质量）
result = await service.generate(
    MediaGenerationRequest(
        prompt="精美的动漫角色立绘，细节丰富",
        mode=GenerationMode.TEXT_TO_IMAGE,
        model="seedream-4.5",
    )
)


# === 方式2: 指定供应商，让系统选择最优模型 ===
result = await service.generate(
    MediaGenerationRequest(
        prompt="A beautiful landscape",
        mode=GenerationMode.TEXT_TO_IMAGE,
        provider="replicate",  # 使用 Replicate，自动选择其默认模型
        quality=Quality.HIGH,   # 会选择 replicate 下 high 等级的模型
    )
)


# === 视频模型选择 ===

# 快速视频预览
result = await service.generate(
    MediaGenerationRequest(
        prompt="A cat walking across the room",
        mode=GenerationMode.TEXT_TO_VIDEO,
        model="seedance-1.0-fast",  # 快速模型，5秒
    )
)

# 高质量视频
result = await service.generate(
    MediaGenerationRequest(
        prompt="Cinematic shot of a sunset over mountains",
        mode=GenerationMode.TEXT_TO_VIDEO,
        model="seedance-1.5-pro",  # 高质量，支持10秒
        duration=10.0,
        resolution="1080p",
        generate_audio=True,
    )
)

# 长视频（25秒）
result = await service.generate(
    MediaGenerationRequest(
        prompt="A complete story of a hero's journey",
        mode=GenerationMode.TEXT_TO_VIDEO,
        model="sora2-pro-landscape-25s",  # Pro 模型，25秒
        aspect_ratio=AspectRatio.LANDSCAPE_16_9,
    )
)
```

### 9.4 策略选择

```python
from agents.media_generation.models import ProviderPriority

# === 成本优先（自动选择最便宜的模型）===
result = await service.generate(
    MediaGenerationRequest(
        prompt="A simple icon design",
        mode=GenerationMode.TEXT_TO_IMAGE,
        provider_priority=ProviderPriority.COST,
        # 会选择如 flux-schnell ($0.003) 或 sdxl ($0.0023)
    )
)

# === 速度优先（自动选择最快的模型）===
result = await service.generate(
    MediaGenerationRequest(
        prompt="Quick preview of a scene",
        mode=GenerationMode.TEXT_TO_IMAGE,
        provider_priority=ProviderPriority.SPEED,
        # 会选择 is_fast=true 的模型，如 seedream-4.0, flux-schnell
    )
)

# === 质量优先（自动选择质量最高的模型）===
result = await service.generate(
    MediaGenerationRequest(
        prompt="Museum-quality artwork of a dragon",
        mode=GenerationMode.TEXT_TO_IMAGE,
        provider_priority=ProviderPriority.QUALITY,
        # 会选择 quality_score 最高的模型，如 flux-1.1-pro (9.0)
    )
)

# === 排除特定模型/供应商 ===
result = await service.generate(
    MediaGenerationRequest(
        prompt="Generate an image",
        mode=GenerationMode.TEXT_TO_IMAGE,
        provider_priority=ProviderPriority.AUTO,
        excluded_providers=["replicate"],  # 不使用 Replicate
        excluded_models=["seedream-4.0"],   # 不使用 4.0 版本
    )
)
```

### 9.5 列出可用模型

```python
# 列出所有可用模型
all_models = service.list_models()
for m in all_models:
    print(f"{m['provider_name']} - {m['model_name']} ({m['model_id']})")
    print(f"  质量: {m['quality_tier']}, 速度: {'快' if m['is_fast'] else '标准'}")
    print(f"  成本: ${m['cost_per_generation']}")

# 列出图片生成模型
image_models = service.list_models(mode=GenerationMode.TEXT_TO_IMAGE)

# 列出视频生成模型  
video_models = service.list_models(mode=GenerationMode.TEXT_TO_VIDEO)

# 列出特定供应商的模型
replicate_models = service.list_models(provider_id="replicate")

# 获取模型详情
model_info = service.get_model_info("seedream-4.5")
print(f"模型: {model_info['model_name']}")
print(f"支持模式: {model_info['supported_modes']}")
print(f"最大分辨率: {model_info['max_width']}x{model_info['max_height']}")
print(f"支持风格: {model_info['supported_styles']}")
```

### 9.6 LangChain 工具（支持模型指定）

```python
from langchain_core.tools import tool

@tool
def generate_image(
    prompt: str,
    model: str = "",
    aspect_ratio: str = "1:1",
    style: str = "",
    quality: str = "standard",
    num_images: int = 1,
    save_path: str = "",
) -> str:
    """
    生成图片
    
    Args:
        prompt: 图像描述
        model: 指定模型（可选）:
            图片模型:
            - "seedream-4.5": 即梦4.5（高质量，推荐）
            - "seedream-4.0": 即梦4.0（速度快）
            - "flux-1.1-pro": FLUX Pro（超高质量）
            - "flux-schnell": FLUX 快速版（适合预览）
            - "sdxl": Stable Diffusion XL
            留空则根据 quality 自动选择
        aspect_ratio: 宽高比
        style: 风格
        quality: 质量等级 - "draft"/"standard"/"high"/"ultra"
        num_images: 生成数量
        save_path: 保存路径
    
    Returns:
        生成结果 JSON
    """
    ...


@tool
def generate_video(
    prompt: str,
    model: str = "",
    image_url: str = "",
    aspect_ratio: str = "16:9",
    duration: float = 5.0,
    resolution: str = "720p",
    style: str = "",
    wait: bool = True,
) -> str:
    """
    生成视频
    
    Args:
        prompt: 视频描述
        model: 指定模型（可选）:
            视频模型:
            - "seedance-1.5-pro": Seedance Pro（高质量，10秒）
            - "seedance-1.0-fast": Seedance Fast（快速，5秒）
            - "sora2-portrait": Sora2 竖屏
            - "sora2-landscape": Sora2 横屏
            - "sora2-pro-portrait-25s": Sora2 Pro 竖屏（25秒）
            - "sora2-pro-landscape-25s": Sora2 Pro 横屏（25秒）
            留空则根据 duration 和 quality 自动选择
        image_url: 参考图片（图生视频）
        aspect_ratio: 宽高比
        duration: 时长（秒）
        resolution: 分辨率
        style: 风格
        wait: 是否等待完成
    
    Returns:
        生成结果 JSON
    """
    ...


@tool
def list_available_models(media_type: str = "", provider: str = "") -> str:
    """
    列出可用的生成模型
    
    Args:
        media_type: "image" 或 "video"，留空返回全部
        provider: 指定供应商，留空返回全部
    
    Returns:
        模型列表 JSON
    """
    ...
```

### 9.7 LangChain Agent 集成

```python
from langchain_core.messages import HumanMessage
from langgraph.prebuilt import create_react_agent
from agents.media_generation.tools import UNIFIED_MEDIA_TOOLS

# 创建 Agent
agent = create_react_agent(
    llm,
    tools=UNIFIED_MEDIA_TOOLS,
    state_modifier="""你是一个专业的媒体生成助手。

可用的图片模型：
- seedream-4.5: 高质量，适合精美插画
- seedream-4.0: 速度快，适合快速预览
- flux-1.1-pro: 超高质量，适合商业用途
- flux-schnell: 极速生成，适合草图

可用的视频模型：
- seedance-1.5-pro: 高质量10秒视频
- seedance-1.0-fast: 快速5秒预览
- sora2-pro-portrait-25s: 长视频25秒

根据用户需求选择合适的模型。
"""
)

# 使用示例
result = agent.invoke({
    "messages": [HumanMessage(
        content="帮我用 FLUX Pro 生成一张高质量的赛博朋克风格城市图"
    )]
})

result = agent.invoke({
    "messages": [HumanMessage(
        content="快速生成一个 5 秒的猫咪走路视频预览"
    )]
})
```

## 10. 扩展新供应商

### 10.1 实现步骤

1. 创建 Provider 类继承 `MediaProvider`
2. 实现必要的抽象方法
3. 在配置文件中添加供应商配置
4. 注册到 Router

### 10.2 示例：添加 Runway 支持

```python
# agents/media_generation/providers/runway_provider.py

class RunwayProvider(MediaProvider):
    """Runway Gen-3 视频生成供应商"""
    
    @property
    def provider_id(self) -> str:
        return "runway"
    
    @property
    def provider_name(self) -> str:
        return "Runway Gen-3"
    
    def get_capabilities(self) -> ProviderCapability:
        return ProviderCapability(
            provider_id=self.provider_id,
            provider_name=self.provider_name,
            supported_modes=[
                GenerationMode.TEXT_TO_VIDEO,
                GenerationMode.IMAGE_TO_VIDEO,
            ],
            supported_aspect_ratios=[
                AspectRatio.LANDSCAPE_16_9,
                AspectRatio.PORTRAIT_9_16,
            ],
            max_width=1920,
            max_height=1080,
            max_duration=10.0,
            max_outputs=1,
            supported_styles=[Style.CINEMATIC, Style.REALISTIC],
            avg_generation_time=90.0,
            quality_score=9.5,
            cost_per_generation=0.25,
            is_available=True,
            rate_limit=20,
        )
    
    async def submit(self, request: MediaGenerationRequest) -> MediaGenerationResult:
        # 调用 Runway API
        ...
    
    async def query(self, task_id: str) -> MediaGenerationResult:
        # 查询任务状态
        ...
    
    async def wait(self, task_id: str, timeout: int = 600, poll_interval: int = 5) -> MediaGenerationResult:
        # 等待完成
        ...
```

## 11. 与任务队列架构集成

### 11.1 现有队列架构概览

项目已有完整的任务队列系统，统一媒体生成需要与之深度集成：

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          任务队列架构 (已有)                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   ┌─────────────┐     ┌─────────────┐     ┌─────────────┐                  │
│   │ TaskBatch   │ 1:N │ TaskQueue   │     │ 生成结果     │                  │
│   │ (批次管理)   │────▶│ (任务队列)   │────▶│ (素材资产)   │                  │
│   └─────────────┘     └─────────────┘     └─────────────┘                  │
│         │                    │                    │                         │
│         │                    ▼                    │                         │
│         │            ┌─────────────┐              │                         │
│         │            │  Worker     │              │                         │
│         └───────────▶│  (消费者)   │◀─────────────┘                         │
│                      └─────────────┘                                        │
│                            │                                                │
│                      ┌─────┴─────┐                                          │
│                      ▼           ▼                                          │
│               ┌───────────┐ ┌───────────┐                                  │
│               │ImageWorker│ │VideoWorker│                                  │
│               └───────────┘ └───────────┘                                  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 11.2 集成后的完整架构

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    统一媒体生成服务 + 任务队列                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                   API Layer (FastAPI)                                 │   │
│  │  ┌───────────────┐ ┌───────────────┐ ┌───────────────┐               │   │
│  │  │ /api/generate │ │ /api/queue    │ │ /api/batches  │               │   │
│  │  │ (同步生成)     │ │ (任务管理)    │ │ (批量任务)    │               │   │
│  │  └───────────────┘ └───────────────┘ └───────────────┘               │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                              │                                               │
│                              ▼                                               │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                MediaGenerationService (统一服务层)                    │   │
│  │  ┌────────────────────────────────────────────────────────────────┐  │   │
│  │  │                      生成模式                                   │  │   │
│  │  │  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐           │  │   │
│  │  │  │  Sync Mode   │ │  Queue Mode  │ │  Batch Mode  │           │  │   │
│  │  │  │  (同步生成)   │ │  (队列异步)   │ │  (批量异步)   │           │  │   │
│  │  │  └──────────────┘ └──────────────┘ └──────────────┘           │  │   │
│  │  └────────────────────────────────────────────────────────────────┘  │   │
│  │                              │                                        │   │
│  │                              ▼                                        │   │
│  │  ┌────────────────────────────────────────────────────────────────┐  │   │
│  │  │                   Provider Router                               │  │   │
│  │  │  ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐      │  │   │
│  │  │  │ Seedream  │ │ Seedance  │ │   Sora2   │ │ Replicate │      │  │   │
│  │  │  └───────────┘ └───────────┘ └───────────┘ └───────────┘      │  │   │
│  │  └────────────────────────────────────────────────────────────────┘  │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                              │                                               │
│            ┌─────────────────┴─────────────────┐                            │
│            ▼                                   ▼                            │
│  ┌───────────────────────┐        ┌───────────────────────┐                │
│  │     同步执行           │        │   任务队列 (已有)      │                │
│  │  (快速图片生成等)      │        │  ┌─────────────────┐  │                │
│  │                       │        │  │   TaskQueue     │  │                │
│  └───────────────────────┘        │  │   TaskBatch     │  │                │
│                                   │  └─────────────────┘  │                │
│                                   │          │            │                │
│                                   │          ▼            │                │
│                                   │  ┌─────────────────┐  │                │
│                                   │  │ MediaWorker     │  │                │
│                                   │  │ (统一 Worker)   │  │                │
│                                   │  └─────────────────┘  │                │
│                                   └───────────────────────┘                │
│                                              │                              │
│                                              ▼                              │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                      素材存储 & 资产管理                              │   │
│  │  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐                  │   │
│  │  │ LocalStorage │ │  OSSStorage  │ │ AssetManager │                  │   │
│  │  └──────────────┘ └──────────────┘ └──────────────┘                  │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 11.3 任务队列数据模型映射

将 `MediaGenerationRequest` 映射到现有 `TaskQueue` 表：

```python
# 字段映射关系
TASK_QUEUE_MAPPING = {
    # TaskQueue 字段        <- MediaGenerationRequest 字段
    "task_type":           "从 mode 推断 (image/video/audio)",
    "task_subtype":        "mode.value (text_to_image/image_to_video 等)",
    "priority":            "从 quality 映射 (high->2, standard->5, draft->8)",
    "project_id":          "project_id",
    "entity_type":         "从 metadata 获取",
    "entity_id":           "从 metadata 获取",
    "input_params":        "序列化整个 MediaGenerationRequest",
    "batch_id":            "批量任务时设置",
    "batch_index":         "批量任务时设置",
}

# input_params JSON 结构
{
    "prompt": "A cute cat...",
    "negative_prompt": "...",
    "mode": "text_to_image",
    "inputs": [...],
    "aspect_ratio": "16:9",
    "quality": "high",
    "style": "anime",
    "num_outputs": 2,
    "provider_priority": "auto",
    "preferred_provider": null,
    "extra_params": {...}
}

# output_result JSON 结构 (任务完成后)
{
    "success": true,
    "assets": [
        {
            "id": "asset_xxx",
            "url": "https://...",
            "local_path": "/path/to/file.png",
            "media_type": "image",
            "width": 1920,
            "height": 1080
        }
    ],
    "provider": {
        "id": "seedream",
        "name": "即梦",
        "model": "seedream-4.5"
    },
    "elapsed_seconds": 15.2,
    "seed": 42
}
```

### 11.4 三种执行模式

```python
class ExecutionMode(str, Enum):
    """任务执行模式"""
    SYNC = "sync"           # 同步模式：阻塞等待结果
    QUEUE = "queue"         # 队列模式：入队后立即返回任务ID
    BATCH = "batch"         # 批量模式：创建批次，批量入队


class MediaGenerationService:
    """统一媒体生成服务（集成队列）"""
    
    async def generate(
        self,
        request: MediaGenerationRequest,
        mode: ExecutionMode = ExecutionMode.SYNC,
    ) -> MediaGenerationResult:
        """
        统一生成入口
        
        Args:
            request: 生成请求
            mode: 执行模式
                - SYNC: 同步执行，阻塞等待结果
                - QUEUE: 入队异步执行，立即返回任务ID
                - BATCH: 不单独调用，使用 batch_generate
        """
        if mode == ExecutionMode.SYNC:
            return await self._sync_generate(request)
        elif mode == ExecutionMode.QUEUE:
            return await self._queue_generate(request)
        else:
            raise ValueError("单个请求请使用 SYNC 或 QUEUE 模式")
    
    async def batch_generate(
        self,
        requests: List[MediaGenerationRequest],
        batch_name: str = "",
        project_id: str = "",
    ) -> BatchGenerationResult:
        """
        批量生成 - 创建批次任务入队
        
        Args:
            requests: 生成请求列表
            batch_name: 批次名称
            project_id: 关联项目ID
        
        Returns:
            批次创建结果，包含 batch_id 和所有 task_id
        """
        return await self._batch_generate(requests, batch_name, project_id)
    
    async def _sync_generate(self, request: MediaGenerationRequest) -> MediaGenerationResult:
        """同步生成 - 直接调用供应商，阻塞等待"""
        provider = self.router.select_provider(request)
        return await provider.generate(request)
    
    async def _queue_generate(self, request: MediaGenerationRequest) -> MediaGenerationResult:
        """队列生成 - 入队后立即返回"""
        # 1. 选择供应商（记录到任务参数中）
        provider = self.router.select_provider(request)
        
        # 2. 构建队列任务参数
        task_params = self._build_task_params(request, provider)
        
        # 3. 调用队列工具创建任务
        result = create_task.invoke({
            "task_type": self._get_task_type(request.mode),
            "task_subtype": request.mode.value,
            "priority": self._map_priority(request.quality),
            "project_id": request.project_id or "",
            "entity_type": request.metadata.get("entity_type", ""),
            "entity_id": request.metadata.get("entity_id", 0),
            "input_params": json.dumps(task_params, ensure_ascii=False),
        })
        
        result_data = json.loads(result)
        
        return MediaGenerationResult(
            task_id=result_data.get("task_id", ""),
            status=TaskStatus.PENDING,
            success=result_data.get("success", False),
            message=result_data.get("message", ""),
            provider=ProviderInfo(
                id=provider.provider_id,
                name=provider.provider_name,
                model=provider.get_capabilities().provider_name,
            ),
        )
    
    async def _batch_generate(
        self,
        requests: List[MediaGenerationRequest],
        batch_name: str,
        project_id: str,
    ) -> BatchGenerationResult:
        """批量生成 - 创建批次入队"""
        
        # 1. 构建任务列表
        tasks = []
        for idx, request in enumerate(requests):
            provider = self.router.select_provider(request)
            task_params = self._build_task_params(request, provider)
            
            tasks.append({
                "task_subtype": request.mode.value,
                "priority": self._map_priority(request.quality),
                "entity_type": request.metadata.get("entity_type", ""),
                "entity_id": request.metadata.get("entity_id", 0),
                "input_params": task_params,
            })
        
        # 2. 确定批次类型
        batch_type = "image_batch"
        if requests and requests[0].mode in [
            GenerationMode.TEXT_TO_VIDEO,
            GenerationMode.IMAGE_TO_VIDEO,
        ]:
            batch_type = "video_batch"
        
        # 3. 调用队列工具创建批次
        result = create_batch.invoke({
            "name": batch_name or f"批量生成 {len(requests)} 个任务",
            "batch_type": batch_type,
            "project_id": project_id or "",
            "priority": 5,
            "tasks_json": json.dumps(tasks, ensure_ascii=False),
        })
        
        result_data = json.loads(result)
        
        return BatchGenerationResult(
            batch_id=result_data.get("batch_id", ""),
            total_count=result_data.get("total_count", 0),
            task_ids=result_data.get("task_ids", []),
            status="pending",
            success=result_data.get("success", False),
            message=result_data.get("message", ""),
        )
    
    def _get_task_type(self, mode: GenerationMode) -> str:
        """根据生成模式获取任务类型"""
        if mode in [GenerationMode.TEXT_TO_IMAGE, GenerationMode.IMAGE_TO_IMAGE]:
            return "image"
        elif mode in [GenerationMode.TEXT_TO_VIDEO, GenerationMode.IMAGE_TO_VIDEO, GenerationMode.VIDEO_TO_VIDEO]:
            return "video"
        return "image"
    
    def _map_priority(self, quality: Quality) -> int:
        """将质量等级映射为优先级"""
        mapping = {
            Quality.ULTRA: 1,
            Quality.HIGH: 3,
            Quality.STANDARD: 5,
            Quality.DRAFT: 8,
        }
        return mapping.get(quality, 5)
    
    def _build_task_params(self, request: MediaGenerationRequest, provider: MediaProvider) -> dict:
        """构建队列任务参数"""
        return {
            "request": request.model_dump(),
            "provider_id": provider.provider_id,
            "provider_name": provider.provider_name,
        }
```

### 11.5 统一 MediaWorker

替代原有的 `ImageWorker` 和 `VideoWorker`，使用统一的供应商路由：

```python
class MediaWorker:
    """
    统一媒体生成 Worker
    
    消费队列任务，通过 Provider 执行生成，支持图片和视频。
    """
    
    def __init__(
        self,
        service: MediaGenerationService,
        max_workers: int = 3,
        poll_interval: float = 2.0,
        batch_size: int = 3,
    ):
        self.service = service
        self.max_workers = max_workers
        self.poll_interval = poll_interval
        self.batch_size = batch_size
        
        self._running = False
        self._executor: Optional[ThreadPoolExecutor] = None
        self._subscribers: Dict[str, Queue] = {}
    
    def start(self):
        """启动 Worker"""
        if self._running:
            return
        
        # 恢复中断的任务
        recover_stale_tasks.invoke({"stale_minutes": 5})
        
        self._running = True
        self._executor = ThreadPoolExecutor(max_workers=self.max_workers)
        self._poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._poll_thread.start()
        
        logger.info(f"🚀 MediaWorker 已启动 (并发数: {self.max_workers})")
    
    def _poll_loop(self):
        """轮询任务队列"""
        while self._running:
            try:
                # 获取待处理任务（图片和视频都获取）
                result = fetch_next_task.invoke({
                    "task_type": "",  # 不限类型
                    "limit": self.batch_size
                })
                result_data = json.loads(result)
                
                if result_data.get("success") and result_data.get("tasks"):
                    for task in result_data["tasks"]:
                        self._executor.submit(self._process_task, task)
            
            except Exception as e:
                logger.error(f"轮询失败: {e}")
            
            time.sleep(self.poll_interval)
    
    async def _process_task(self, task: Dict[str, Any]):
        """处理单个任务"""
        task_id = task["id"]
        
        try:
            # 1. 更新状态为 running
            update_task_status.invoke({
                "task_id": task_id,
                "status": "running"
            })
            self._broadcast_event({
                "type": "task_started",
                "task_id": task_id,
            })
            
            # 2. 解析任务参数
            input_params = json.loads(task.get("input_params", "{}"))
            request_data = input_params.get("request", {})
            provider_id = input_params.get("provider_id")
            
            # 3. 重建请求对象
            request = MediaGenerationRequest(**request_data)
            
            # 4. 获取供应商并执行
            if provider_id:
                provider = self.service.router._providers.get(provider_id)
            else:
                provider = self.service.router.select_provider(request)
            
            if not provider:
                raise ValueError(f"供应商不可用: {provider_id}")
            
            # 5. 执行生成
            result = await provider.generate(request)
            
            # 6. 更新任务状态
            if result.success:
                update_task_status.invoke({
                    "task_id": task_id,
                    "status": "completed",
                    "output_result": json.dumps(result.model_dump(), ensure_ascii=False, default=str),
                })
                self._broadcast_event({
                    "type": "task_completed",
                    "task_id": task_id,
                    "result": result.model_dump(),
                })
            else:
                raise Exception(result.error_message or "生成失败")
        
        except Exception as e:
            logger.error(f"任务 {task_id} 执行失败: {e}")
            update_task_status.invoke({
                "task_id": task_id,
                "status": "failed",
                "error_message": str(e),
            })
            self._broadcast_event({
                "type": "task_failed",
                "task_id": task_id,
                "error": str(e),
            })
    
    def _broadcast_event(self, event: Dict[str, Any]):
        """广播 SSE 事件"""
        for sub_id, event_queue in self._subscribers.items():
            try:
                event_queue.put_nowait(event)
            except:
                pass
```

### 11.6 批量任务使用示例

```python
from agents.media_generation import MediaGenerationService, MediaGenerationRequest
from agents.media_generation.models import GenerationMode, Quality

service = MediaGenerationService.create_default()

# === 示例1: 批量生成角色立绘 ===
characters = [
    {"id": 1, "name": "小明", "prompt": "A young boy with spiky hair..."},
    {"id": 2, "name": "小红", "prompt": "A girl with long black hair..."},
    {"id": 3, "name": "老王", "prompt": "An elderly man with gray beard..."},
]

requests = [
    MediaGenerationRequest(
        prompt=char["prompt"],
        mode=GenerationMode.TEXT_TO_IMAGE,
        quality=Quality.HIGH,
        aspect_ratio=AspectRatio.PORTRAIT_3_4,
        metadata={"entity_type": "character", "entity_id": char["id"]},
    )
    for char in characters
]

# 批量提交
batch_result = await service.batch_generate(
    requests=requests,
    batch_name="角色立绘生成",
    project_id="project_xxx",
)

print(f"批次已创建: {batch_result.batch_id}")
print(f"共 {batch_result.total_count} 个任务")


# === 示例2: 查询批次进度 ===
from backend.db_tools.queue_tools import get_batch_progress

progress = json.loads(get_batch_progress.invoke({"batch_id": batch_result.batch_id}))
print(f"进度: {progress['progress']['percentage']}%")
print(f"已完成: {progress['progress']['completed']}/{progress['progress']['total']}")


# === 示例3: 批量生成分镜视频 ===
shots = [
    {"id": 1, "prompt": "Wide shot of the city...", "image_url": "https://..."},
    {"id": 2, "prompt": "Close-up of the hero...", "image_url": "https://..."},
]

video_requests = [
    MediaGenerationRequest(
        prompt=shot["prompt"],
        mode=GenerationMode.IMAGE_TO_VIDEO,
        inputs=[MediaInput(url=shot["image_url"])],
        duration=5.0,
        aspect_ratio=AspectRatio.LANDSCAPE_16_9,
        metadata={"entity_type": "shot", "entity_id": shot["id"]},
    )
    for shot in shots
]

video_batch = await service.batch_generate(
    requests=video_requests,
    batch_name="分镜视频生成",
    project_id="project_xxx",
)
```

### 11.7 API 接口设计

```python
# backend/api/media_generation.py

from fastapi import APIRouter, BackgroundTasks
from typing import List, Optional
from pydantic import BaseModel

router = APIRouter(prefix="/api/media", tags=["媒体生成"])


class GenerateRequest(BaseModel):
    """生成请求"""
    prompt: str
    mode: str = "text_to_image"
    
    # 模型选择（三选一或都不指定让系统自动选择）
    model: Optional[str] = None      # 指定模型ID，如 "seedream-4.5"
    provider: Optional[str] = None   # 指定供应商，如 "seedream"
    quality: str = "standard"        # 质量等级，影响自动模型选择
    
    # 输出参数
    aspect_ratio: str = "1:1"
    width: Optional[int] = None
    height: Optional[int] = None
    
    # 视频参数
    duration: Optional[float] = None
    resolution: Optional[str] = None  # "480p", "720p", "1080p"
    generate_audio: bool = False
    
    # 风格
    style: Optional[str] = None
    negative_prompt: Optional[str] = None
    
    # 输入素材（图生图/图生视频）
    inputs: List[dict] = []
    
    # 控制参数
    num_outputs: int = 1
    seed: Optional[int] = None
    
    # 执行模式
    sync: bool = False  # 是否同步执行
    
    # 额外参数（模型特定）
    extra_params: Dict[str, Any] = {}


class BatchGenerateRequest(BaseModel):
    """批量生成请求"""
    name: str = ""
    project_id: str = ""
    requests: List[GenerateRequest]


@router.post("/generate", summary="生成媒体")
async def generate(request: GenerateRequest):
    """
    生成图片或视频
    
    - sync=True: 同步执行，阻塞等待结果（适合快速图片生成）
    - sync=False: 入队异步执行，立即返回任务ID
    """
    service = get_media_service()
    
    gen_request = MediaGenerationRequest(
        prompt=request.prompt,
        mode=GenerationMode(request.mode),
        aspect_ratio=AspectRatio(request.aspect_ratio) if request.aspect_ratio else None,
        quality=Quality(request.quality),
        style=Style(request.style) if request.style else None,
        duration=request.duration,
        inputs=[MediaInput(**inp) for inp in request.inputs],
        provider_priority=ProviderPriority.SPECIFIC if request.provider else ProviderPriority.AUTO,
        preferred_provider=request.provider,
    )
    
    mode = ExecutionMode.SYNC if request.sync else ExecutionMode.QUEUE
    result = await service.generate(gen_request, mode=mode)
    
    return result.model_dump()


@router.post("/batch", summary="批量生成")
async def batch_generate(request: BatchGenerateRequest):
    """
    批量生成媒体
    
    创建批次任务，入队异步执行。
    """
    service = get_media_service()
    
    requests = [
        MediaGenerationRequest(
            prompt=r.prompt,
            mode=GenerationMode(r.mode),
            aspect_ratio=AspectRatio(r.aspect_ratio) if r.aspect_ratio else None,
            quality=Quality(r.quality),
            style=Style(r.style) if r.style else None,
            duration=r.duration,
            inputs=[MediaInput(**inp) for inp in r.inputs],
        )
        for r in request.requests
    ]
    
    result = await service.batch_generate(
        requests=requests,
        batch_name=request.name,
        project_id=request.project_id,
    )
    
    return result.model_dump()


@router.get("/providers", summary="获取可用供应商")
async def list_providers(media_type: str = ""):
    """获取可用的媒体生成供应商列表"""
    service = get_media_service()
    mode = None
    if media_type == "image":
        mode = GenerationMode.TEXT_TO_IMAGE
    elif media_type == "video":
        mode = GenerationMode.TEXT_TO_VIDEO
    
    providers = service.get_providers(mode)
    return {"providers": [p.model_dump() for p in providers]}


@router.get("/models", summary="获取可用模型列表")
async def list_models(
    media_type: str = "",
    provider: str = "",
):
    """
    获取可用的生成模型列表
    
    Args:
        media_type: 筛选媒体类型 - "image" 或 "video"
        provider: 筛选供应商 - "seedream", "replicate", "seedance", "sora2"
    
    Returns:
        模型列表，包含供应商、质量、成本等信息
    """
    service = get_media_service()
    mode = None
    if media_type == "image":
        mode = GenerationMode.TEXT_TO_IMAGE
    elif media_type == "video":
        mode = GenerationMode.TEXT_TO_VIDEO
    
    models = service.list_models(mode=mode, provider_id=provider if provider else None)
    return {"models": models}


@router.get("/models/{model_id}", summary="获取模型详情")
async def get_model_info(model_id: str):
    """
    获取指定模型的详细信息
    
    Args:
        model_id: 模型ID，如 "seedream-4.5", "flux-1.1-pro"
    
    Returns:
        模型详细信息，包含能力、限制、成本等
    """
    service = get_media_service()
    info = service.get_model_info(model_id)
    
    if not info:
        raise HTTPException(status_code=404, detail=f"模型不存在: {model_id}")
    
    return info


@router.get("/models/recommend", summary="推荐模型")
async def recommend_model(
    media_type: str,
    quality: str = "standard",
    max_cost: float = 0.1,
    prefer_fast: bool = False,
):
    """
    根据需求推荐最适合的模型
    
    Args:
        media_type: "image" 或 "video"
        quality: 质量要求 - "draft"/"standard"/"high"/"ultra"
        max_cost: 最大成本预算（美元）
        prefer_fast: 是否偏好快速生成
    
    Returns:
        推荐的模型及理由
    """
    service = get_media_service()
    mode = GenerationMode.TEXT_TO_IMAGE if media_type == "image" else GenerationMode.TEXT_TO_VIDEO
    
    all_models = service.list_models(mode=mode)
    
    # 过滤成本
    candidates = [m for m in all_models if m["cost_per_generation"] <= max_cost]
    
    if not candidates:
        return {"recommended": None, "reason": "没有符合成本要求的模型"}
    
    # 排序
    if prefer_fast:
        candidates.sort(key=lambda m: (not m["is_fast"], -m["quality_score"]))
    else:
        quality_order = {"draft": 0, "standard": 1, "high": 2, "ultra": 3}
        target_tier = quality_order.get(quality, 1)
        candidates.sort(key=lambda m: (
            abs(quality_order.get(m["quality_tier"], 1) - target_tier),
            -m["quality_score"]
        ))
    
    best = candidates[0]
    return {
        "recommended": best,
        "reason": f"推荐 {best['model_name']}：质量评分 {best['quality_score']}，"
                  f"成本 ${best['cost_per_generation']}"
                  f"{', 快速生成' if best['is_fast'] else ''}"
    }
```

### 11.8 SSE 实时进度推送

```python
# backend/api/media_generation.py (续)

from fastapi.responses import StreamingResponse
import asyncio

@router.get("/stream/{batch_id}", summary="订阅批次进度")
async def stream_batch_progress(batch_id: str):
    """
    SSE 实时推送批次进度
    
    事件类型:
    - task_started: 任务开始执行
    - task_completed: 任务完成
    - task_failed: 任务失败
    - batch_completed: 批次全部完成
    """
    async def event_generator():
        worker = get_media_worker()
        queue = worker.subscribe(f"batch_{batch_id}")
        
        try:
            while True:
                try:
                    event = await asyncio.wait_for(
                        asyncio.to_thread(queue.get, timeout=30),
                        timeout=35
                    )
                    
                    # 只推送相关批次的事件
                    task_id = event.get("task_id", "")
                    task_info = json.loads(get_task.invoke({"task_id": task_id}))
                    if task_info.get("task", {}).get("batch_id") == batch_id:
                        yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                    
                    # 检查批次是否完成
                    progress = json.loads(get_batch_progress.invoke({"batch_id": batch_id}))
                    if progress.get("status") in ["completed", "partial", "failed"]:
                        yield f"data: {json.dumps({'type': 'batch_completed', 'progress': progress})}\n\n"
                        break
                        
                except asyncio.TimeoutError:
                    yield f": keepalive\n\n"
        finally:
            worker.unsubscribe(f"batch_{batch_id}")
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )
```

## 12. 更新后的目录结构

```
agents/
├── media_generation/                    # 统一媒体生成模块
│   ├── __init__.py
│   ├── models.py                        # 数据模型定义
│   ├── service.py                       # MediaGenerationService (集成队列)
│   ├── router.py                        # ProviderRouter
│   ├── worker.py                        # MediaWorker (统一 Worker)
│   ├── tools.py                         # LangChain 工具定义
│   │
│   ├── providers/                       # 供应商实现
│   │   ├── __init__.py
│   │   ├── base.py                      # MediaProvider 基类
│   │   ├── seedream_provider.py         # 即梦图片
│   │   ├── seedance_provider.py         # Seedance 视频
│   │   ├── sora2_provider.py            # Sora2 视频
│   │   └── replicate_provider.py        # Replicate 通用
│   │
│   ├── storage/                         # 素材存储
│   │   ├── __init__.py
│   │   ├── base.py
│   │   └── local_storage.py
│   │
│   └── config/
│       └── providers.yaml

backend/
├── api/
│   ├── media_generation.py              # 统一媒体生成 API (新增)
│   └── queue.py                         # 任务队列 API (已有)
│
├── db_tools/
│   └── queue_tools.py                   # 队列工具 (已有，复用)
│
├── services/
│   ├── media_worker.py                  # 统一 Worker (替代 image_worker)
│   └── image_worker.py                  # (已有，可保留或废弃)
│
└── models/
    └── project_db.py                    # TaskQueue, TaskBatch (已有)
```

## 13. 后续扩展

- [ ] 支持 Webhook 回调通知
- [ ] 成本统计和预算控制
- [ ] 请求缓存（相同参数复用结果）
- [ ] A/B 测试不同供应商质量
- [ ] 质量评估自动评分
- [ ] 素材版本管理
- [ ] 批量导出 ZIP
- [ ] 供应商健康检查和自动降级
- [ ] 任务优先级动态调整
- [ ] 并发限制和限流

