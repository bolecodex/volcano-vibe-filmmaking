# -*- coding: utf-8 -*-
"""
统一素材中心数据模型

基于 docs/asset_hub_architecture.md 设计文档实现

支持图片、视频、音频等多媒体素材的统一管理
"""
from enum import Enum
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


# ============ 枚举定义 ============

class AssetType(str, Enum):
    """素材大类"""
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"


class AssetSubtype(str, Enum):
    """素材子类"""
    CHARACTER = "character"
    SCENE = "scene"
    SHOT = "shot"


class ImageCategory(str, Enum):
    """图片类别"""
    PORTRAIT = "portrait"           # 头像
    FULL_BODY = "full_body"         # 全身图
    SIDE_VIEW = "side_view"         # 侧面图
    BACK_VIEW = "back_view"         # 背面图
    EXPRESSION = "expression"       # 表情
    BACKGROUND = "background"       # 背景
    ENVIRONMENT = "environment"     # 环境
    KEYFRAME = "keyframe"           # 关键帧
    STORYBOARD = "storyboard"       # 分镜草图


class VideoCategory(str, Enum):
    """视频类别"""
    ANIMATION = "animation"         # 动画
    INTRO = "intro"                 # 介绍视频
    LIP_SYNC = "lip_sync"           # 口型同步
    TRANSITION = "transition"       # 转场
    CLIP = "clip"                   # 片段


class AudioCategory(str, Enum):
    """音频类别"""
    DIALOGUE = "dialogue"           # 对白
    NARRATION = "narration"         # 旁白
    SFX = "sfx"                     # 音效
    BGM = "bgm"                     # 背景音乐


class GenerationMode(str, Enum):
    """生成模式枚举"""
    # 图片生成
    TXT2IMG = "txt2img"             # 文生图
    IMG2IMG = "img2img"             # 图生图
    INPAINT = "inpaint"             # 局部重绘
    OUTPAINT = "outpaint"           # 外扩
    UPSCALE = "upscale"             # 超分辨率
    CONTROLNET = "controlnet"       # ControlNet
    STYLE_TRANSFER = "style_transfer"  # 风格迁移
    
    # 视频生成
    TXT2VIDEO = "txt2video"         # 文生视频
    IMG2VIDEO = "img2video"         # 图生视频
    VIDEO2VIDEO = "video2video"     # 视频转视频
    
    # 音频生成
    TXT2SPEECH = "txt2speech"       # 文本转语音
    VOICE_CLONE = "voice_clone"     # 音色克隆
    SPEECH2SPEECH = "speech2speech" # 变声
    MUSIC_GEN = "music_gen"         # 音乐生成
    SFX_GEN = "sfx_gen"             # 音效生成


class AssetStatus(str, Enum):
    """素材状态"""
    PENDING = "pending"             # 待处理
    GENERATING = "generating"       # 生成中
    COMPLETED = "completed"         # 已完成
    FAILED = "failed"               # 失败


class RelationType(str, Enum):
    """关联类型"""
    OWNER = "owner"                 # 所有者
    APPEARS_IN = "appears_in"       # 出现在其中
    REFERENCE = "reference"         # 引用参考
    DERIVED_FROM = "derived_from"   # 衍生自


class OwnerType(str, Enum):
    """所有者类型"""
    CHARACTER = "character"
    SCENE = "scene"
    SHOT = "shot"
    DIALOGUE = "dialogue"


# ============ Pydantic 模型 ============

class AssetBase(BaseModel):
    """素材基础模型"""
    asset_type: AssetType
    asset_subtype: AssetSubtype
    asset_category: str
    
    owner_type: str
    owner_id: int
    
    project_id: Optional[str] = None
    analysis_id: Optional[str] = None


class AssetCreate(AssetBase):
    """创建素材请求"""
    generation_mode: Optional[GenerationMode] = None
    model_id: Optional[str] = None
    model_version: Optional[str] = None
    prompt_cn: Optional[str] = None
    prompt_en: Optional[str] = None
    negative_prompt: Optional[str] = None
    style_anchor: Optional[str] = None
    generation_params: Optional[Dict[str, Any]] = None
    reference_asset_id: Optional[str] = None
    tags: Optional[List[str]] = None
    
    # 文件信息（用于直接上传时）
    file_path: Optional[str] = None
    file_url: Optional[str] = None
    file_format: Optional[str] = None
    
    # 尺寸信息
    width: Optional[int] = None
    height: Optional[int] = None
    aspect_ratio: Optional[str] = None


class AssetUpdate(BaseModel):
    """更新素材请求"""
    file_path: Optional[str] = None
    file_url: Optional[str] = None
    file_format: Optional[str] = None
    file_size: Optional[int] = None
    thumbnail_path: Optional[str] = None
    
    width: Optional[int] = None
    height: Optional[int] = None
    duration_ms: Optional[int] = None
    
    status: Optional[AssetStatus] = None
    error_message: Optional[str] = None
    
    prompt_cn: Optional[str] = None
    prompt_en: Optional[str] = None
    
    tags: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None


class AssetInfo(AssetBase):
    """素材信息"""
    id: str
    
    file_path: Optional[str] = None
    file_url: Optional[str] = None
    file_format: Optional[str] = None
    file_size: Optional[int] = None
    thumbnail_path: Optional[str] = None
    
    width: Optional[int] = None
    height: Optional[int] = None
    aspect_ratio: Optional[str] = None
    duration_ms: Optional[int] = None
    
    generation_mode: Optional[str] = None
    model_id: Optional[str] = None
    model_version: Optional[str] = None
    prompt_cn: Optional[str] = None
    prompt_en: Optional[str] = None
    negative_prompt: Optional[str] = None
    style_anchor: Optional[str] = None
    generation_params: Optional[Dict[str, Any]] = None
    generation_time_ms: Optional[int] = None
    
    version: int = 1
    is_current: bool = True
    parent_id: Optional[str] = None
    
    status: AssetStatus = AssetStatus.PENDING
    error_message: Optional[str] = None
    
    tags: List[str] = Field(default_factory=list)
    metadata: Optional[Dict[str, Any]] = None
    
    created_by: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AssetEntityLinkCreate(BaseModel):
    """创建素材-实体关联请求"""
    asset_id: str
    entity_type: str
    entity_id: int
    relation_type: RelationType
    metadata: Optional[Dict[str, Any]] = None
    confidence: Optional[float] = None
    position_hint: Optional[str] = None


class AssetEntityLinkInfo(BaseModel):
    """素材-实体关联信息"""
    id: int
    asset_id: str
    entity_type: str
    entity_id: int
    relation_type: str
    metadata: Optional[Dict[str, Any]] = None
    confidence: Optional[float] = None
    position_hint: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class CharacterAssetView(BaseModel):
    """角色素材视图"""
    character_id: int
    character_name: str
    
    own_assets: Dict[str, List[AssetInfo]] = Field(
        default_factory=dict,
        description="角色自己的素材，按类别分组"
    )
    
    appearances: List[AssetInfo] = Field(
        default_factory=list,
        description="角色出现在其中的素材"
    )
    
    statistics: Dict[str, int] = Field(
        default_factory=dict,
        description="统计信息"
    )


class ShotAssetView(BaseModel):
    """镜头素材视图"""
    shot_id: int
    
    images: List[AssetInfo] = Field(default_factory=list)
    videos: List[AssetInfo] = Field(default_factory=list)
    audios: List[AssetInfo] = Field(default_factory=list)
    
    character_references: Dict[str, AssetInfo] = Field(
        default_factory=dict,
        description="角色参考图，key 为角色名"
    )
    
    characters_in_shot: List[str] = Field(default_factory=list)


# ============ 提示词模板模型 ============

class PromptTemplateCreate(BaseModel):
    """创建提示词模板请求"""
    name: str
    asset_type: AssetType
    asset_subtype: Optional[AssetSubtype] = None
    asset_category: Optional[str] = None
    
    template_cn: str
    template_en: Optional[str] = None
    negative_template: Optional[str] = None
    
    variables: Optional[List[Dict[str, Any]]] = None
    recommended_model: Optional[str] = None
    recommended_params: Optional[Dict[str, Any]] = None
    
    is_default: bool = False


class PromptTemplateInfo(BaseModel):
    """提示词模板信息"""
    id: str
    name: str
    asset_type: str
    asset_subtype: Optional[str] = None
    asset_category: Optional[str] = None
    
    template_cn: str
    template_en: Optional[str] = None
    negative_template: Optional[str] = None
    
    variables: Optional[List[Dict[str, Any]]] = None
    recommended_model: Optional[str] = None
    recommended_params: Optional[Dict[str, Any]] = None
    
    is_default: bool = False
    is_active: bool = True
    
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ============ 响应模型 ============

class AssetListResponse(BaseModel):
    """素材列表响应"""
    success: bool
    message: str
    total: int
    assets: List[AssetInfo] = Field(default_factory=list)


class AssetDetailResponse(BaseModel):
    """素材详情响应"""
    success: bool
    message: str
    asset: Optional[AssetInfo] = None
    links: List[AssetEntityLinkInfo] = Field(default_factory=list)


class AssetGenerateRequest(BaseModel):
    """素材生成请求"""
    owner_type: str
    owner_id: int
    category: str
    
    mode: GenerationMode = GenerationMode.TXT2IMG
    model_id: Optional[str] = None
    
    prompt_cn: Optional[str] = None
    prompt_en: Optional[str] = None
    negative_prompt: Optional[str] = None
    style_anchor: Optional[str] = None
    
    # 生成参数
    size: Optional[str] = None
    aspect_ratio: Optional[str] = None
    seed: Optional[int] = None
    
    # 图生图参数
    reference_image_url: Optional[str] = None
    reference_asset_id: Optional[str] = None
    
    # 额外参数
    extra_params: Optional[Dict[str, Any]] = None
    
    # 可选的分析ID
    analysis_id: Optional[str] = None


class AssetGenerateResponse(BaseModel):
    """素材生成响应"""
    success: bool
    message: str
    asset_id: Optional[str] = None
    task_id: Optional[str] = None  # 异步任务ID
    status: AssetStatus = AssetStatus.PENDING
    asset: Optional[AssetInfo] = None


class CharacterAssetsResponse(BaseModel):
    """角色素材响应"""
    success: bool
    message: str
    data: Optional[CharacterAssetView] = None


class ShotAssetsResponse(BaseModel):
    """镜头素材响应"""
    success: bool
    message: str
    data: Optional[ShotAssetView] = None


class AssetHistoryResponse(BaseModel):
    """素材历史响应"""
    success: bool
    message: str
    current_version: int
    total_versions: int
    history: List[AssetInfo] = Field(default_factory=list)


class AssetDeleteResponse(BaseModel):
    """素材删除响应"""
    success: bool
    message: str
    deleted_id: Optional[str] = None
    deleted_files: List[str] = Field(default_factory=list)


class PromptTemplateListResponse(BaseModel):
    """提示词模板列表响应"""
    success: bool
    message: str
    total: int
    templates: List[PromptTemplateInfo] = Field(default_factory=list)


class PromptOptimizeRequest(BaseModel):
    """提示词优化请求"""
    prompt: str
    asset_type: AssetType
    asset_category: Optional[str] = None
    target_language: str = "en"  # cn / en


class PromptOptimizeResponse(BaseModel):
    """提示词优化响应"""
    success: bool
    message: str
    original_prompt: str
    optimized_prompt: str
    translation: Optional[str] = None


# ============ 查询参数模型 ============

class AssetQueryParams(BaseModel):
    """素材查询参数"""
    asset_type: Optional[AssetType] = None
    asset_subtype: Optional[AssetSubtype] = None
    asset_category: Optional[str] = None
    owner_type: Optional[str] = None
    owner_id: Optional[int] = None
    analysis_id: Optional[str] = None
    status: Optional[AssetStatus] = None
    is_current: Optional[bool] = None
    
    limit: int = 50
    offset: int = 0

