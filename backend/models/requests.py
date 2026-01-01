"""
API 请求模型定义

用于验证和序列化 API 请求体。
"""
from pydantic import BaseModel, Field
from typing import Optional, Dict, List, Any

from .types import CharacterTypeEnum, RelationTypeEnum


# ============ 项目相关请求 ============

class ProjectCreate(BaseModel):
    """创建项目请求"""
    name: str = Field(..., min_length=1, max_length=100, description="项目名称")
    path: Optional[str] = Field(None, description="项目路径，不指定则自动生成")
    settings: Optional[Dict] = Field(default_factory=dict, description="项目设置")


class ProjectOpen(BaseModel):
    """打开项目请求"""
    path: str = Field(..., description="项目文件夹路径")


# ============ 章节相关请求 ============

class ChapterCreate(BaseModel):
    """创建章节请求"""
    title: str = Field(..., min_length=1, description="章节标题")
    content: str = Field(..., min_length=1, description="章节内容")
    insert_at: Optional[int] = Field(None, description="插入位置（索引），不指定则添加到末尾")


class ChapterUpdate(BaseModel):
    """更新章节请求"""
    title: Optional[str] = Field(None, min_length=1, description="章节标题")
    content: Optional[str] = Field(None, description="章节内容")


class ChapterMerge(BaseModel):
    """合并章节请求"""
    start_index: int = Field(..., ge=0, description="起始章节索引")
    end_index: int = Field(..., ge=0, description="结束章节索引")
    new_title: Optional[str] = Field(None, description="合并后的新标题，不指定则使用第一个章节标题")


class ChapterSplit(BaseModel):
    """拆分章节请求"""
    chapter_index: int = Field(..., ge=0, description="要拆分的章节索引")
    split_positions: List[int] = Field(..., min_length=1, description="拆分位置（字符偏移量列表）")
    new_titles: Optional[List[str]] = Field(None, description="拆分后的新标题列表")


class ChapterReorder(BaseModel):
    """重排章节请求"""
    from_index: int = Field(..., ge=0, description="原始位置索引")
    to_index: int = Field(..., ge=0, description="目标位置索引")


class ChapterBatchDeleteRequest(BaseModel):
    """批量删除章节请求"""
    chapter_indices: List[int] = Field(..., min_length=1, description="要删除的章节索引列表")


# ============ 角色相关请求 ============

class CharacterCreate(BaseModel):
    """创建角色请求"""
    name: str = Field(..., min_length=1, description="角色名称（必需）")
    gender: Optional[str] = Field(None, description="性别")
    species: Optional[str] = Field(None, description="种族")
    appearance: Optional[str] = Field(None, description="外貌描述")
    personality: Optional[List[str]] = Field(None, description="性格特点列表")
    background: Optional[str] = Field(None, description="背景故事")
    character_type: Optional[CharacterTypeEnum] = Field(CharacterTypeEnum.MINOR, description="角色类型")
    aliases: Optional[List[str]] = Field(None, description="别名列表")
    affiliation: Optional[str] = Field(None, description="所属势力")
    title: Optional[str] = Field(None, description="头衔/职位")

    class Config:
        use_enum_values = True


class CharacterUpdate(BaseModel):
    """角色更新请求"""
    name: Optional[str] = Field(None, description="主要名称")
    aliases: Optional[List[str]] = Field(None, description="别名列表")
    type: Optional[CharacterTypeEnum] = Field(None, description="角色类型")
    gender: Optional[str] = Field(None, description="性别")
    species: Optional[str] = Field(None, description="种族")
    affiliation: Optional[str] = Field(None, description="所属势力")
    title: Optional[str] = Field(None, description="头衔/职位")
    appearance: Optional[str] = Field(None, description="外貌描述")
    personality: Optional[List[str]] = Field(None, description="性格特点")
    abilities: Optional[List[str]] = Field(None, description="技能/能力")
    background: Optional[str] = Field(None, description="背景故事")
    character_arc: Optional[str] = Field(None, description="角色发展弧线")
    design_prompt: Optional[str] = Field(None, description="角色设计提示词")
    design_notes: Optional[str] = Field(None, description="设计备注")

    class Config:
        use_enum_values = True


class RelationshipUpdate(BaseModel):
    """关系更新请求"""
    type: Optional[RelationTypeEnum] = Field(None, description="关系类型")
    description: Optional[str] = Field(None, description="关系描述")
    is_mutual: Optional[bool] = Field(None, description="是否双向")
    strength: Optional[int] = Field(None, ge=1, le=5, description="关系强度 (1-5)")

    class Config:
        use_enum_values = True


# ============ 设置相关请求 ============

class Settings(BaseModel):
    """全局设置"""
    default_llm_provider: str = "openrouter"
    default_llm_model: str = "deepseek/deepseek-chat"
    projects_root: Optional[str] = None
    theme: str = "dark"
    language: str = "zh-CN"
    auto_save: bool = True
    enable_telemetry: bool = False


# ============ 图像生成对话相关请求 ============

class ImageGenStartSessionRequest(BaseModel):
    """启动图像生成会话请求"""
    analysis_id: str = Field(..., description="分析记录UUID")
    scene_id: int = Field(..., ge=1, description="场景ID")
    shot_id: int = Field(..., ge=1, description="镜头ID")


class ImageGenChatRequest(BaseModel):
    """图像生成对话请求"""
    message: str = Field(..., min_length=1, description="用户消息内容")
    session_id: str = Field(..., description="会话ID")

