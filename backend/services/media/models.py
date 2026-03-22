# -*- coding: utf-8 -*-
"""
媒体生成数据模型

定义统一的请求、响应和状态模型。
"""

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


class MediaGenerationRequest(BaseModel):
    """统一媒体生成请求"""
    
    # === 必填参数 ===
    prompt: str = Field(..., description="生成提示词")
    model: str = Field(..., description="模型 ID，如 'seedream-5.0'")
    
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
    
    # === Seedance 2.0 多模态参考 ===
    reference_videos: List[str] = Field(default_factory=list, description="参考视频 URL 列表")
    reference_audios: List[str] = Field(default_factory=list, description="参考音频 URL 列表")
    reference_images: List[str] = Field(default_factory=list, description="参考图片 URL 列表 (多模态参考模式)")
    web_search: bool = Field(default=False, description="是否启用联网搜索增强 (Seedance 2.0)")
    watermark: bool = Field(default=False, description="是否添加水印")
    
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

    class Config:
        use_enum_values = True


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

    class Config:
        use_enum_values = True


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

    class Config:
        use_enum_values = True
