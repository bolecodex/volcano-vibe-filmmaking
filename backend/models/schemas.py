"""
Pydantic 数据模型定义
用于 API 请求/响应验证
"""
from pydantic import BaseModel, Field
from typing import Optional, Dict, List, Any
from datetime import datetime
from enum import Enum


# ============ 枚举类型 ============

class ProjectPhase(str, Enum):
    """项目阶段"""
    INPUT = "input"
    ANALYSIS = "phase1_analysis"
    SCREENPLAY = "phase2_screenplay"
    VISUAL = "phase3_visual"
    COMPLETE = "complete"


class WorkflowStatus(str, Enum):
    """工作流状态"""
    IDLE = "idle"
    LOADING = "loading"
    RUNNING = "running"
    PAUSED = "paused"
    REVIEW = "review"
    COMPLETED = "completed"
    ERROR = "error"


class ReviewAction(str, Enum):
    """审核动作"""
    APPROVE = "approve"
    REVISE = "revise"
    EDIT = "edit"
    REJECT = "reject"


# ============ 健康检查 ============

class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str = "ok"
    timestamp: str
    version: str = "1.0.0"
    python_backend: bool = True


# ============ 项目相关 ============

class ProjectCreate(BaseModel):
    """创建项目请求"""
    name: str = Field(..., min_length=1, max_length=100, description="项目名称")
    path: Optional[str] = Field(None, description="项目路径，不指定则自动生成")
    settings: Optional[Dict] = Field(default_factory=dict, description="项目设置")


class ProjectOpen(BaseModel):
    """打开项目请求"""
    path: str = Field(..., description="项目文件夹路径")


class ProjectStatus(BaseModel):
    """项目状态"""
    exists: bool = Field(..., description="路径是否存在")
    has_manifest: bool = Field(..., description="是否有 manifest.json")
    has_source: bool = Field(..., description="是否有源小说")
    phase: Optional[str] = Field(None, description="当前阶段")
    progress: int = Field(0, description="进度百分比")


class ProjectInfo(BaseModel):
    """项目信息"""
    name: str
    path: str
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    current_phase: str = "phase1_analysis"
    source_novel: Optional[str] = None
    artifact_count: int = 0


class ProjectResponse(BaseModel):
    """项目操作响应"""
    success: bool
    message: str
    project: Optional[ProjectInfo] = None
    project_path: Optional[str] = None


class RecentProjectsResponse(BaseModel):
    """最近项目列表响应"""
    projects: List[ProjectInfo]
    total: int


# ============ 文件上传 ============

class UploadResponse(BaseModel):
    """文件上传响应"""
    success: bool
    message: str
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    encoding: Optional[str] = None


class SplitChaptersResponse(BaseModel):
    """切割章节响应"""
    success: bool
    message: str
    chapter_count: Optional[int] = None
    output_dir: Optional[str] = None
    review: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


# ============ 章节相关 ============

class ChapterInfo(BaseModel):
    """章节基本信息"""
    index: int = Field(..., description="章节索引（从0开始）")
    title: str = Field(..., description="章节标题")
    char_count: int = Field(..., description="字符数")
    content_preview: Optional[str] = Field(None, description="内容预览")
    status: Optional[str] = Field(None, description="状态")
    issues: Optional[List[str]] = Field(default_factory=list, description="问题列表")


class ChaptersListResponse(BaseModel):
    """章节列表响应"""
    success: bool
    message: str
    total_count: int = Field(0, description="总章节数")
    total_chars: int = Field(0, description="总字符数")
    detected_pattern: Optional[str] = Field(None, description="检测到的章节模式")
    detected_pattern_name: Optional[str] = Field(None, description="章节模式名称")
    chapters: List[ChapterInfo] = Field(default_factory=list, description="章节列表")


class ChapterDetailResponse(BaseModel):
    """章节详情响应"""
    success: bool
    message: str
    chapter: Optional[ChapterInfo] = None
    content: Optional[str] = Field(None, description="章节完整内容")
    file_path: Optional[str] = Field(None, description="文件路径")


# ============ 工作流相关 ============

class WorkflowConfig(BaseModel):
    """工作流配置"""
    llm_provider: str = Field("openrouter", description="LLM 提供商")
    llm_model: str = Field("deepseek/deepseek-chat", description="LLM 模型")
    skip_phases: List[str] = Field(default_factory=list, description="跳过的阶段")
    enable_review: bool = Field(True, description="是否启用人工审核")
    
    # 分析阶段配置
    extract_characters: bool = Field(True, description="是否提取角色")
    extract_worldbuilding: bool = Field(True, description="是否提取世界观")
    extract_narrative: bool = Field(True, description="是否提取叙事结构")
    
    # 剧本阶段配置
    target_episode_count: Optional[int] = Field(12, description="目标集数")
    episode_duration: int = Field(24, description="每集时长（分钟）")
    adaptation_style: str = Field("standard", description="改编风格 (standard/compressed/expanded)")


class WorkflowStartResponse(BaseModel):
    """启动工作流响应"""
    success: bool
    message: str
    workflow_id: Optional[str] = None
    status: WorkflowStatus = WorkflowStatus.IDLE


class WorkflowStatusResponse(BaseModel):
    """工作流状态响应"""
    status: WorkflowStatus
    phase: Optional[str] = None
    progress: int = 0
    message: str = ""
    current_step: Optional[str] = None
    error: Optional[str] = None


# ============ SSE 事件 ============

class ProgressEvent(BaseModel):
    """进度事件"""
    type: str = "progress"
    phase: str
    progress: int
    message: str
    current_item: Optional[int] = None
    total_items: Optional[int] = None
    item_name: Optional[str] = None


class PhaseCompleteEvent(BaseModel):
    """阶段完成事件"""
    type: str = "phase_complete"
    phase: str
    result_summary: Dict[str, Any]
    duration: float  # 秒


class WorkflowCompleteEvent(BaseModel):
    """工作流完成事件"""
    type: str = "complete"
    message: str
    outputs: Dict[str, str]
    total_duration: float  # 秒


class ErrorEvent(BaseModel):
    """错误事件"""
    type: str = "error"
    code: str
    message: str
    recoverable: bool = False
    details: Optional[Dict] = None


# ============ 审核相关 ============

class ReviewRequest(BaseModel):
    """审核请求（服务端发送）"""
    review_id: str
    phase: str
    data: Dict[str, Any]
    message: str
    options: List[str] = ["approve", "revise", "edit", "reject"]


class ReviewSubmit(BaseModel):
    """审核提交（客户端发送）"""
    action: ReviewAction
    feedback: Optional[str] = None
    edited_data: Optional[Dict] = None


class ReviewResponse(BaseModel):
    """审核响应"""
    success: bool
    message: str


# ============ 设置相关 ============

class Settings(BaseModel):
    """全局设置"""
    default_llm_provider: str = "openrouter"
    default_llm_model: str = "deepseek/deepseek-chat"
    projects_root: Optional[str] = None
    theme: str = "dark"
    language: str = "zh-CN"
    auto_save: bool = True
    enable_telemetry: bool = False


class SettingsResponse(BaseModel):
    """设置响应"""
    success: bool
    settings: Settings

