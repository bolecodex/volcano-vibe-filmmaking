# -*- coding: utf-8 -*-
"""
[FILE] 项目管理 API

基于 db_tools.project_tools 提供 RESTful API 接口
"""
import json
from typing import Optional, List, Any, Dict
from datetime import datetime
from pathlib import Path as FilePath

from fastapi import APIRouter, HTTPException, Query, Path, UploadFile, File, Form
from pydantic import BaseModel, Field

from backend.db_tools.project_tools import (
    create_project as db_create_project,
    get_project_info as db_get_project_info,
    update_project as db_update_project,
    delete_project as db_delete_project,
    list_projects as db_list_projects,
    get_project_stats as db_get_project_stats,
    update_project_meta as db_update_project_meta,
)
from backend.db_tools.base_tools import (
    set_project_context,
    get_db_session,
    resolve_project_id,
    get_current_db_id,
    Project,
    ProjectMeta,
    StyleAnchor,
    StyleTemplate,
    Character,
    Prop,
    Scene,
    Shot,
    ProjectAsset,
    SceneCameraAngle,
    PublicProp,
    now_datetime,
    generate_uuid,
)
from backend.db_tools.prop_tools import (
    update_prop as db_update_prop,
)

# 导入统一路径服务
from backend.services.path_service import path_service

router = APIRouter()


# 通用响应模型
class OperationResponse(BaseModel):
    success: bool
    message: str


# ============ Pydantic 模型 ============

class CreateProjectRequest(BaseModel):
    """创建项目请求"""
    name: Optional[str] = Field(None, description="项目名称，不填则自动生成", max_length=128)
    description: str = Field("", description="项目描述/概要")
    source_type: str = Field("original", description="来源类型: novel/original/import")
    source_file: str = Field("", description="源文件路径（仅 novel/import 类型需要）")
    source_content: str = Field("", description="原始内容（小说文本等）")
    skip_analysis: bool = Field(False, description="是否跳过自动分析，直接创建项目")


class UpdateProjectRequest(BaseModel):
    """更新项目请求"""
    name: Optional[str] = Field(None, description="新名称", max_length=128)
    description: Optional[str] = Field(None, description="新描述")
    status: Optional[str] = Field(None, description="新状态: draft/active/completed/archived")
    cover_image_url: Optional[str] = Field(None, description="封面图 URL")
    cover_image_path: Optional[str] = Field(None, description="封面图本地路径")


class UpdateProjectMetaRequest(BaseModel):
    """更新项目元数据请求"""
    genre: Optional[str] = Field(None, description="题材类型（如：玄幻/武侠/都市/科幻）")
    target_audience: Optional[str] = Field(None, description="目标受众")
    tone: Optional[str] = Field(None, description="基调（如：热血/轻松/黑暗/治愈）")
    era: Optional[str] = Field(None, description="时代背景")
    world_setting: Optional[str] = Field(None, description="世界观设定")
    synopsis: Optional[str] = Field(None, description="故事概要")
    themes: Optional[str] = Field(None, description="主题标签（逗号分隔）")
    default_aspect_ratio: Optional[str] = Field(None, description="默认画面比例: 16:9/9:16/1:1/4:3/3:4")


class ProjectResponse(BaseModel):
    """项目响应"""
    success: bool
    message: str
    project_id: Optional[str] = None
    db_id: Optional[int] = None
    data: Optional[str] = None
    skip_analysis: bool = False  # 是否跳过了自动分析


class ApiResponse(BaseModel):
    """通用 API 响应"""
    success: bool
    message: str
    data: Optional[str] = None


class StyleTemplateItem(BaseModel):
    """风格模版列表项"""
    id: int
    name: str
    category: Optional[str] = None
    description: Optional[str] = None
    style_prompt: Optional[str] = None
    negative_prompt: Optional[str] = None
    lighting_style: Optional[str] = None
    color_palette: Optional[List[str]] = None
    tags: Optional[List[str]] = None
    reference_images: Optional[List[str]] = None
    preview_image_path: Optional[str] = None  # 预览图路径
    is_builtin: bool = False
    is_public: bool = True
    usage_count: int = 0
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class StyleTemplateListResponse(BaseModel):
    """风格模版列表响应"""
    success: bool
    message: str
    total: int
    data: List[StyleTemplateItem]


class StyleTemplateResponse(BaseModel):
    """风格模版详情响应"""
    success: bool
    message: str
    data: Optional[StyleTemplateItem] = None


class ProjectItem(BaseModel):
    """项目列表项"""
    project_id: str
    name: str
    description: Optional[str] = None
    source_type: str
    source_file: Optional[str] = None
    status: str
    cover_image_url: Optional[str] = None
    cover_image_path: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    # 统计信息
    character_count: int = 0
    scene_count: int = 0
    shot_count: int = 0
    # 元数据
    genre: Optional[str] = None
    synopsis: Optional[str] = None


class ProjectListResponse(BaseModel):
    """项目列表响应"""
    success: bool
    message: str
    total: int
    data: List[ProjectItem]


# ============ API 路由 ============

def _auto_generate_project_name(source_content: str) -> str:
    """从小说内容自动生成项目名称"""
    if not source_content or not source_content.strip():
        return f"未命名项目_{datetime.now().strftime('%m%d_%H%M')}"
    
    # 获取第一行非空内容作为名称
    lines = source_content.strip().split('\n')
    for line in lines:
        line = line.strip()
        if line:
            # 截取前30个字符，避免太长
            name = line[:30]
            if len(line) > 30:
                name += "..."
            return name
    
    return f"未命名项目_{datetime.now().strftime('%m%d_%H%M')}"


@router.post("", response_model=ProjectResponse, summary="创建项目")
async def create_project(request: CreateProjectRequest):
    """
    创建新项目
    
    - **name**: 项目名称（可选，不填则从内容自动提取）
    - **description**: 项目描述
    - **source_type**: 来源类型 (novel/original/import)
    - **source_file**: 源文件路径
    - **skip_analysis**: 是否跳过自动分析（默认 False）
    
    创建成功后会自动设置为当前项目上下文。
    如果 skip_analysis=True，则跳过 AI 分析流程，直接创建空项目。
    """
    try:
        # 自动生成项目名称（如果未提供）
        project_name = request.name
        if not project_name or not project_name.strip():
            project_name = _auto_generate_project_name(request.source_content)
        
        result = db_create_project.invoke({
            "name": project_name,
            "description": request.description,
            "source_type": request.source_type,
            "source_file": request.source_file,
            "source_content": request.source_content
        })
        
        result_data = json.loads(result)
        
        return ProjectResponse(
            success=result_data.get("success", False),
            message=result_data.get("message", result_data.get("error", "未知错误")),
            project_id=result_data.get("project_id"),
            db_id=result_data.get("db_id"),
            skip_analysis=request.skip_analysis  # 返回是否跳过分析的标记
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("", response_model=ProjectListResponse, summary="列出项目")
async def list_projects(
    status: Optional[str] = Query(None, description="状态筛选: draft/active/completed/archived"),
    limit: int = Query(20, ge=1, le=100, description="返回数量限制")
):
    """
    获取项目列表（返回结构化 JSON 数据）
    
    - **status**: 可选状态筛选
    - **limit**: 返回数量限制（1-100）
    
    返回项目基本信息，包括统计数据（角色数、场景数、分镜数）
    """
    session = get_db_session()
    
    try:
        # 构建查询
        query = session.query(Project)
        
        if status:
            query = query.filter(Project.status == status)
        
        query = query.order_by(Project.updated_at.desc()).limit(limit)
        projects = query.all()
        
        # 构建响应数据
        items = []
        for project in projects:
            # 获取统计信息
            char_count = session.query(Character).filter(
                Character.project_id == project.id
            ).count()
            
            scene_count = session.query(Scene).filter(
                Scene.project_id == project.id
            ).count()
            
            shot_count = session.query(Shot).join(Scene).filter(
                Scene.project_id == project.id
            ).count()
            
            # 获取元数据
            meta = session.query(ProjectMeta).filter(
                ProjectMeta.project_id == project.id
            ).first()
            
            items.append(ProjectItem(
                project_id=project.project_id,
                name=project.name,
                description=project.description,
                source_type=project.source_type,
                source_file=project.source_file,
                status=project.status,
                cover_image_url=project.cover_image_url,
                cover_image_path=project.cover_image_path,
                created_at=project.created_at.isoformat() if project.created_at else None,
                updated_at=project.updated_at.isoformat() if project.updated_at else None,
                character_count=char_count,
                scene_count=scene_count,
                shot_count=shot_count,
                genre=meta.genre if meta else None,
                synopsis=meta.synopsis if meta else None,
            ))
        
        return ProjectListResponse(
            success=True,
            message="获取成功",
            total=len(items),
            data=items
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============ 风格模版 API（必须在 /{project_id} 路由之前定义）============

@router.get("/style-templates", response_model=StyleTemplateListResponse, summary="获取风格模版列表")
async def get_style_templates(
    category: Optional[str] = Query(None, description="分类筛选: anime/realistic/comic/watercolor/3d/pixel/sketch"),
    builtin_only: bool = Query(False, description="是否只显示内置模版"),
    limit: int = Query(50, ge=1, le=200, description="返回数量限制")
):
    """
    获取可用的风格模版列表
    
    - **category**: 分类筛选（可选）
    - **builtin_only**: 是否只显示内置模版
    - **limit**: 返回数量限制（1-200）
    
    返回按使用次数降序排列的模版列表。
    """
    session = get_db_session()
    
    try:
        query = session.query(StyleTemplate).filter(
            StyleTemplate.is_public == True
        )
        
        if category:
            query = query.filter(StyleTemplate.category == category)
        if builtin_only:
            query = query.filter(StyleTemplate.is_builtin == True)
        
        query = query.order_by(StyleTemplate.usage_count.desc()).limit(limit)
        templates = query.all()
        
        # 构建响应数据
        items = []
        for template in templates:
            items.append(StyleTemplateItem(
                id=template.id,
                name=template.name,
                category=template.category,
                description=template.description,
                style_prompt=template.style_prompt,
                negative_prompt=template.negative_prompt,
                lighting_style=template.lighting_style,
                color_palette=template.color_palette,
                tags=template.tags,
                reference_images=template.reference_images,
                preview_image_path=template.preview_image_path,
                is_builtin=template.is_builtin if template.is_builtin is not None else False,
                is_public=template.is_public if template.is_public is not None else True,
                usage_count=template.usage_count or 0,
                created_at=template.created_at.isoformat() if template.created_at else None,
                updated_at=template.updated_at.isoformat() if template.updated_at else None,
            ))
        
        return StyleTemplateListResponse(
            success=True,
            message="获取成功",
            total=len(items),
            data=items
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.get("/style-templates/{template_id}", response_model=StyleTemplateResponse, summary="获取风格模版详情")
async def get_style_template_detail(template_id: int):
    """
    获取指定风格模版的详细信息
    
    - **template_id**: 模版 ID
    """
    session = get_db_session()
    
    try:
        template = session.query(StyleTemplate).filter(
            StyleTemplate.id == template_id
        ).first()
        
        if not template:
            raise HTTPException(status_code=404, detail=f"风格模版不存在: {template_id}")
        
        data = StyleTemplateItem(
            id=template.id,
            name=template.name,
            category=template.category,
            description=template.description,
            style_prompt=template.style_prompt,
            negative_prompt=template.negative_prompt,
            lighting_style=template.lighting_style,
            color_palette=template.color_palette,
            tags=template.tags,
            reference_images=template.reference_images,
            is_builtin=template.is_builtin if template.is_builtin is not None else False,
            is_public=template.is_public if template.is_public is not None else True,
            usage_count=template.usage_count or 0,
            created_at=template.created_at.isoformat() if template.created_at else None,
            updated_at=template.updated_at.isoformat() if template.updated_at else None,
        )
        
        return StyleTemplateResponse(
            success=True,
            message="获取成功",
            data=data
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.get("/{project_id}", response_model=ApiResponse, summary="获取项目信息")
async def get_project_info(project_id: str):
    """
    获取指定项目的详细信息
    
    - **project_id**: 项目 UUID
    """
    try:
        result = db_get_project_info.invoke({"project_id": project_id})
        
        if result.startswith("❌"):
            raise HTTPException(status_code=404, detail=result)
        
        return ApiResponse(
            success=True,
            message="获取成功",
            data=result
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{project_id}/stats", response_model=ApiResponse, summary="获取项目统计")
async def get_project_stats(project_id: str):
    """
    获取项目统计信息（角色数、道具数、场景数、分镜数、素材统计等）
    
    - **project_id**: 项目 UUID
    """
    try:
        # 先设置项目上下文
        set_project_context(project_id)
        
        result = db_get_project_stats.invoke({})
        
        if result.startswith("❌"):
            raise HTTPException(status_code=400, detail=result)
        
        return ApiResponse(
            success=True,
            message="获取成功",
            data=result
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{project_id}", response_model=ApiResponse, summary="更新项目")
async def update_project(project_id: str, request: UpdateProjectRequest):
    """
    更新项目基本信息
    
    - **project_id**: 项目 UUID
    - **name**: 新名称（可选）
    - **description**: 新描述（可选）
    - **status**: 新状态（可选）
    - **cover_image_url**: 封面图 URL（可选）
    - **cover_image_path**: 封面图本地路径（可选）
    """
    try:
        # 先设置项目上下文
        set_project_context(project_id)
        
        # 构建更新参数，只包含非 None 的字段
        params = {}
        if request.name is not None:
            params["name"] = request.name
        if request.description is not None:
            params["description"] = request.description
        if request.status is not None:
            params["status"] = request.status
        if request.cover_image_url is not None:
            params["cover_image_url"] = request.cover_image_url
        if request.cover_image_path is not None:
            params["cover_image_path"] = request.cover_image_path
        
        if not params:
            return ApiResponse(
                success=False,
                message="没有提供要更新的字段"
            )
        
        result = db_update_project.invoke(params)
        
        success = result.startswith("[OK]")
        
        return ApiResponse(
            success=success,
            message=result
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{project_id}/meta", response_model=ApiResponse, summary="更新项目元数据")
async def update_project_meta(project_id: str, request: UpdateProjectMetaRequest):
    """
    更新项目元数据（题材、时代、世界观等）
    
    - **project_id**: 项目 UUID
    - **genre**: 题材类型
    - **target_audience**: 目标受众
    - **tone**: 基调
    - **era**: 时代背景
    - **world_setting**: 世界观设定
    - **synopsis**: 故事概要
    - **themes**: 主题标签（逗号分隔）
    - **default_aspect_ratio**: 默认画面比例
    """
    try:
        # 先设置项目上下文
        set_project_context(project_id)
        
        # 构建更新参数
        params = {}
        if request.genre is not None:
            params["genre"] = request.genre
        if request.target_audience is not None:
            params["target_audience"] = request.target_audience
        if request.tone is not None:
            params["tone"] = request.tone
        if request.era is not None:
            params["era"] = request.era
        if request.world_setting is not None:
            params["world_setting"] = request.world_setting
        if request.synopsis is not None:
            params["synopsis"] = request.synopsis
        if request.themes is not None:
            params["themes"] = request.themes
        if request.default_aspect_ratio is not None:
            params["default_aspect_ratio"] = request.default_aspect_ratio
        
        if not params:
            return ApiResponse(
                success=False,
                message="没有提供要更新的字段"
            )
        
        result = db_update_project_meta.invoke(params)
        
        success = result.startswith("[OK]")
        
        return ApiResponse(
            success=success,
            message=result
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============ 剧本管理 API ============

class UpdateScreenplayRequest(BaseModel):
    """更新剧本请求"""
    screenplay: str = Field(..., description="剧本内容")


class ScreenplayResponse(BaseModel):
    """剧本响应"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


@router.put("/{project_id}/screenplay", response_model=ScreenplayResponse, summary="更新剧本内容")
async def update_screenplay(project_id: str, request: UpdateScreenplayRequest):
    """
    更新项目剧本内容
    
    - **project_id**: 项目 UUID
    - **screenplay**: 剧本内容（Markdown 格式）
    
    适用于手动编辑剧本或空项目创建剧本。
    """
    try:
        # 设置项目上下文
        set_project_context(project_id)
        
        # 验证剧本内容
        if not request.screenplay or not request.screenplay.strip():
            return ScreenplayResponse(
                success=False,
                message="剧本内容不能为空"
            )
        
        session = get_db_session()
        try:
            result = resolve_project_id(project_id)
            if not result:
                raise HTTPException(status_code=404, detail="项目不存在")
            
            db_id = result[0]  # resolve_project_id 返回 (db_id, name) 元组
            project = session.query(Project).filter(Project.id == db_id).first()
            if not project:
                raise HTTPException(status_code=404, detail="项目不存在")
            
            old_length = len(project.screenplay) if project.screenplay else 0
            project.screenplay = request.screenplay
            project.updated_at = now_datetime()
            session.commit()
            
            new_length = len(project.screenplay)
            
            return ScreenplayResponse(
                success=True,
                message=f"剧本更新成功！原字数: {old_length} → 新字数: {new_length}",
                data={
                    "old_length": old_length,
                    "new_length": new_length,
                    "screenplay": project.screenplay
                }
            )
        finally:
            session.close()
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{project_id}", response_model=ApiResponse, summary="删除项目")
async def delete_project(
    project_id: str,
    confirm: bool = Query(False, description="确认删除（必须为 True 才能删除）")
):
    """
    删除项目（会同时删除所有关联数据）
    
    - **project_id**: 项目 UUID
    - **confirm**: 确认删除标志，必须设置为 True 才能执行删除
    
    [WARN]️ 此操作不可逆！
    """
    try:
        result = db_delete_project.invoke({
            "project_id": project_id,
            "confirm": confirm
        })
        
        success = result.startswith("[OK]")
        
        return ApiResponse(
            success=success,
            message=result
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{project_id}/select", response_model=ApiResponse, summary="选择当前项目")
async def select_project(project_id: str):
    """
    设置当前操作的项目上下文
    
    - **project_id**: 项目 UUID
    
    后续的操作（如获取统计、更新信息）都会基于此项目。
    """
    try:
        set_project_context(project_id)
        
        # 验证项目是否存在
        result = db_get_project_info.invoke({"project_id": project_id})
        
        if result.startswith("❌"):
            raise HTTPException(status_code=404, detail=result)
        
        return ApiResponse(
            success=True,
            message=f"已选择项目: {project_id}"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============ 项目详情响应模型 ============

class ProjectMetaDetail(BaseModel):
    """项目元数据详情"""
    genre: Optional[str] = None
    target_audience: Optional[str] = None
    tone: Optional[str] = None
    era: Optional[str] = None
    world_setting: Optional[str] = None
    synopsis: Optional[str] = None
    themes: Optional[List[str]] = None
    default_aspect_ratio: Optional[str] = None


class StyleAnchorDetail(BaseModel):
    """风格锚点详情"""
    base_style: Optional[str] = None
    style_prompt: Optional[str] = None
    negative_prompt: Optional[str] = None
    lighting_style: Optional[str] = None
    color_palette: Optional[Any] = None
    reference_images: Optional[List[str]] = None


class ProjectDetailData(BaseModel):
    """项目完整详情数据"""
    project_id: str
    name: str
    description: Optional[str] = None
    source_type: str
    source_file: Optional[str] = None
    source_content: Optional[str] = None  # 原文内容
    screenplay: Optional[str] = None  # 剧本内容
    status: str
    cover_image_url: Optional[str] = None
    cover_image_path: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    # 统计信息
    character_count: int = 0
    prop_count: int = 0
    scene_count: int = 0
    shot_count: int = 0
    # 元数据
    meta: Optional[ProjectMetaDetail] = None
    # 风格锚点
    style_anchor: Optional[StyleAnchorDetail] = None


class ProjectDetailResponse(BaseModel):
    """项目详情响应"""
    success: bool
    message: str
    data: Optional[ProjectDetailData] = None


# ============ 资源列表响应模型 ============

class CharacterItem(BaseModel):
    """角色列表项"""
    id: int
    name: str
    gender: Optional[str] = None
    age: Optional[str] = None
    role_type: Optional[str] = None
    personality: Optional[str] = None
    appearance: Optional[str] = None
    background: Optional[str] = None
    abilities: Optional[str] = None
    prompt: Optional[str] = None
    name_aliases: Optional[List[str]] = None
    voice_id: Optional[str] = None
    voice_description: Optional[str] = None
    front_image_path: Optional[str] = None
    front_image_url: Optional[str] = None
    image_status: str = "none"  # none: 从未生成, pending: 队列等待中, generating: 生成中, completed: 已完成, failed: 失败
    image_version_count: int = 0  # 已完成的图片版本总数
    sort_order: int = 0
    is_visible: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class CharacterListResponse(BaseModel):
    """角色列表响应"""
    success: bool
    message: str
    total: int
    data: List[CharacterItem]


class PropItem(BaseModel):
    """道具列表项"""
    id: int
    name: str
    category: Optional[str] = None
    description: Optional[str] = None
    significance: Optional[str] = None
    prompt: Optional[str] = None
    owner_character_id: Optional[int] = None
    owner_character_name: Optional[str] = None
    image_path: Optional[str] = None  # 道具图片路径
    image_url: Optional[str] = None   # 道具图片URL
    image_status: str = "none"  # none: 从未生成, pending: 队列等待中, generating: 生成中, completed: 已完成, failed: 失败
    image_version_count: int = 0  # 已完成的图片版本总数
    thumbnails: Optional[Dict[str, Optional[str]]] = None  # 多尺寸缩略图 { blur, small, medium, large }
    sort_order: int = 0
    is_visible: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class PropListResponse(BaseModel):
    """道具列表响应"""
    success: bool
    message: str
    total: int
    data: List[PropItem]


class SceneCameraAngleItem(BaseModel):
    """场景镜头角度项"""
    id: int
    angle_index: int
    angle_name: str
    shot_type: Optional[str] = None
    prompt: Optional[str] = None
    image_path: Optional[str] = None  # 本地文件路径
    image_url: Optional[str] = None   # 可访问的 URL（静态文件或远程）
    status: str = "none"  # none: 从未生成, pending: 队列等待中, generating: 生成中, completed: 已完成, failed: 失败


class SceneItem(BaseModel):
    """场景列表项"""
    id: int
    scene_number: int
    name: str
    location: Optional[str] = None
    time_period: Optional[str] = None
    time_of_day: Optional[str] = None
    weather: Optional[str] = None
    atmosphere: Optional[str] = None
    description: Optional[str] = None
    prompt: Optional[str] = None
    image_path: Optional[str] = None  # 场景图片路径
    image_url: Optional[str] = None   # 场景图片URL
    image_status: str = "none"  # none: 从未生成, pending: 队列等待中, generating: 生成中, completed: 已完成, failed: 失败
    image_version_count: int = 0  # 已完成的图片版本总数
    shot_count: int = 0
    is_visible: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    camera_angles: List[SceneCameraAngleItem] = []  # 多角度镜头列表


class SceneListResponse(BaseModel):
    """场景列表响应"""
    success: bool
    message: str
    total: int
    data: List[SceneItem]


class ShotItem(BaseModel):
    """分镜列表项"""
    id: int
    scene_id: int
    shot_number: int
    shot_type: Optional[str] = None
    camera_angle: Optional[str] = None
    camera_movement: Optional[str] = None
    composition: Optional[str] = None
    action_description: Optional[str] = None
    dialogue: Optional[str] = None
    dialogue_speaker: Optional[str] = None
    dialogue_type: Optional[str] = None
    image_prompt: Optional[str] = None
    video_prompt: Optional[str] = None
    duration_seconds: float = 3.0
    sound_effects: Optional[str] = None
    bgm_hint: Optional[str] = None
    image_path: Optional[str] = None  # 分镜图片路径
    image_url: Optional[str] = None   # 分镜图片URL
    is_visible: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class ShotListResponse(BaseModel):
    """分镜列表响应"""
    success: bool
    message: str
    total: int
    scene_name: Optional[str] = None
    data: List[ShotItem]


# ============ 项目详情 API ============

@router.get("/{project_id}/detail", response_model=ProjectDetailResponse, summary="获取项目完整详情")
async def get_project_detail(project_id: str):
    """
    获取项目完整详情，包括元数据、风格锚点、统计信息
    
    - **project_id**: 项目 UUID
    
    返回项目的所有详细信息，包括：
    - 基本信息（名称、描述、状态等）
    - 元数据（题材、时代、世界观等）
    - 风格锚点（基础风格、色调等）
    - 统计信息（角色数、道具数、场景数、分镜数）
    """
    session = get_db_session()
    
    try:
        # 查找项目
        project = session.query(Project).filter(
            Project.project_id == project_id
        ).first()
        
        if not project:
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        
        # 获取统计信息
        char_count = session.query(Character).filter(
            Character.project_id == project.id
        ).count()
        
        prop_count = session.query(Prop).filter(
            Prop.project_id == project.id
        ).count()
        
        scene_count = session.query(Scene).filter(
            Scene.project_id == project.id
        ).count()
        
        shot_count = session.query(Shot).join(Scene).filter(
            Scene.project_id == project.id
        ).count()
        
        # 获取元数据
        meta = session.query(ProjectMeta).filter(
            ProjectMeta.project_id == project.id
        ).first()
        
        meta_detail = None
        if meta:
            meta_detail = ProjectMetaDetail(
                genre=meta.genre,
                target_audience=meta.target_audience,
                tone=meta.tone,
                era=meta.era,
                world_setting=meta.world_setting,
                synopsis=meta.synopsis,
                themes=meta.themes,
                default_aspect_ratio=meta.default_aspect_ratio,
            )
        
        # 获取风格锚点
        style_anchor = session.query(StyleAnchor).filter(
            StyleAnchor.project_id == project.id
        ).first()
        
        style_detail = None
        if style_anchor:
            style_detail = StyleAnchorDetail(
                base_style=style_anchor.base_style,
                style_prompt=style_anchor.style_prompt,
                negative_prompt=style_anchor.negative_prompt,
                lighting_style=style_anchor.lighting_style,
                color_palette=style_anchor.color_palette,
                reference_images=style_anchor.reference_images,
            )
        
        # 构建响应数据
        data = ProjectDetailData(
            project_id=project.project_id,
            name=project.name,
            description=project.description,
            source_type=project.source_type,
            source_file=project.source_file,
            source_content=project.source_content,  # 原文内容
            screenplay=project.screenplay,  # 剧本内容
            status=project.status,
            cover_image_url=project.cover_image_url,
            cover_image_path=project.cover_image_path,
            created_at=project.created_at.isoformat() if project.created_at else None,
            updated_at=project.updated_at.isoformat() if project.updated_at else None,
            character_count=char_count,
            prop_count=prop_count,
            scene_count=scene_count,
            shot_count=shot_count,
            meta=meta_detail,
            style_anchor=style_detail,
        )
        
        return ProjectDetailResponse(
            success=True,
            message="获取成功",
            data=data
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============ 角色列表 API ============

@router.get("/{project_id}/characters", response_model=CharacterListResponse, summary="获取项目角色列表")
async def get_project_characters(
    project_id: str,
    role_type: Optional[str] = Query(None, description="角色类型筛选: protagonist/supporting/minor/extra"),
    gender: Optional[str] = Query(None, description="性别筛选: 男/女/未知"),
    name: Optional[str] = Query(None, description="角色名模糊搜索"),
    limit: int = Query(100, ge=1, le=500, description="返回数量限制")
):
    """
    获取项目的角色列表
    
    - **project_id**: 项目 UUID
    - **role_type**: 角色类型筛选（可选）
    - **gender**: 性别筛选（可选）
    - **name**: 角色名模糊搜索（可选）
    - **limit**: 返回数量限制（1-500）
    """
    session = get_db_session()
    
    try:
        # 解析 project_id 获取数据库 ID
        result = resolve_project_id(project_id)
        if not result:
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        
        db_id, _ = result
        
        # 构建查询
        query = session.query(Character).filter(
            Character.project_id == db_id,
            Character.is_visible == True
        )
        
        if role_type:
            query = query.filter(Character.role_type == role_type)
        if gender:
            query = query.filter(Character.gender == gender)
        if name:
            query = query.filter(Character.name.like(f"%{name}%"))
        
        query = query.order_by(Character.sort_order, Character.id).limit(limit)
        characters = query.all()
        
        # 获取所有角色的 ID
        char_ids = [c.id for c in characters]
        
        # 批量查询角色的已完成图片（不管 is_current，取最新的）
        # 这样即使在重绘期间，也能显示之前完成的图片
        completed_assets = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'character',
            ProjectAsset.owner_id.in_(char_ids),
            ProjectAsset.asset_type == 'image',
            ProjectAsset.view_type == 'front',
            ProjectAsset.status == 'completed',
        ).order_by(ProjectAsset.updated_at.desc()).all()
        
        # 批量查询角色的进行中图片（pending, generating, generated 都视为进行中）
        in_progress_assets = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'character',
            ProjectAsset.owner_id.in_(char_ids),
            ProjectAsset.asset_type == 'image',
            ProjectAsset.view_type == 'front',
            ProjectAsset.status.in_(['pending', 'generating', 'generated'])
        ).all()
        
        # 构建映射：每个角色取最新的已完成图片 + 统计版本数
        asset_map = {}
        version_count_map: Dict[int, int] = {}
        for a in completed_assets:
            version_count_map[a.owner_id] = version_count_map.get(a.owner_id, 0) + 1
            if a.owner_id not in asset_map:
                asset_map[a.owner_id] = a
        
        # 正在生成的角色集合（pending, generating）
        generating_set = {a.owner_id for a in in_progress_assets if a.status in ['pending', 'generating']}
        # 正在下载的角色集合（generated = 图片已生成，等待下载）
        downloading_set = {a.owner_id for a in in_progress_assets if a.status == 'generated'}
        
        # 构建响应数据
        items = []
        for char in characters:
            asset = asset_map.get(char.id)
            # 确定图片状态：generating > downloading > completed > none
            if char.id in generating_set:
                image_status = 'generating'  # pending 和 generating 都视为正在生成
            elif char.id in downloading_set:
                image_status = 'downloading'  # generated = 下载中
            elif asset:
                image_status = 'completed'
            else:
                image_status = 'none'  # 从未生成过
            
            # 处理图片 URL：优先远程 URL，否则转换本地路径为静态 URL
            char_image_path = asset.file_path if asset else None
            char_image_url = asset.file_url if asset else None
            if not char_image_url and char_image_path:
                char_image_url = path_service.path_to_static_url(char_image_path)
            
            items.append(CharacterItem(
                id=char.id,
                name=char.name,
                gender=char.gender,
                age=char.age,
                role_type=char.role_type,
                personality=char.personality,
                appearance=char.appearance,
                background=char.background,
                abilities=char.abilities,
                prompt=char.prompt,
                name_aliases=char.name_aliases,
                voice_id=char.voice_id,
                voice_description=char.voice_description,
                front_image_path=char_image_path,
                front_image_url=char_image_url,
                image_status=image_status,
                image_version_count=version_count_map.get(char.id, 0),
                sort_order=char.sort_order or 0,
                is_visible=char.is_visible if char.is_visible is not None else True,
                created_at=char.created_at.isoformat() if char.created_at else None,
                updated_at=char.updated_at.isoformat() if char.updated_at else None,
            ))
        
        return CharacterListResponse(
            success=True,
            message="获取成功",
            total=len(items),
            data=items
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============ 道具列表 API ============

@router.get("/{project_id}/props", response_model=PropListResponse, summary="获取项目道具列表")
async def get_project_props(
    project_id: str,
    category: Optional[str] = Query(None, description="类型筛选: weapon/equipment/artifact/tool/consumable/vehicle/other"),
    significance: Optional[str] = Query(None, description="重要程度筛选: key/important/normal"),
    owner_character_id: Optional[int] = Query(None, description="持有者角色ID筛选"),
    name: Optional[str] = Query(None, description="道具名模糊搜索"),
    limit: int = Query(100, ge=1, le=500, description="返回数量限制")
):
    """
    获取项目的道具列表
    
    - **project_id**: 项目 UUID
    - **category**: 类型筛选（可选）
    - **significance**: 重要程度筛选（可选）
    - **owner_character_id**: 持有者角色ID筛选（可选）
    - **name**: 道具名模糊搜索（可选）
    - **limit**: 返回数量限制（1-500）
    """
    session = get_db_session()
    
    try:
        # 解析 project_id 获取数据库 ID
        result = resolve_project_id(project_id)
        if not result:
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        
        db_id, _ = result
        
        # 构建查询
        query = session.query(Prop).filter(
            Prop.project_id == db_id,
            Prop.is_visible == True
        )
        
        if category:
            query = query.filter(Prop.category == category)
        if significance:
            query = query.filter(Prop.significance == significance)
        if owner_character_id:
            query = query.filter(Prop.owner_character_id == owner_character_id)
        if name:
            query = query.filter(Prop.name.like(f"%{name}%"))
        
        query = query.order_by(Prop.sort_order, Prop.id).limit(limit)
        props = query.all()
        
        # 获取所有道具的 ID
        prop_ids = [p.id for p in props]
        
        # 批量查询道具的已完成图片（不管 is_current，取最新的）
        completed_assets = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'prop',
            ProjectAsset.owner_id.in_(prop_ids),
            ProjectAsset.asset_type == 'image',
            ProjectAsset.status == 'completed',
        ).order_by(ProjectAsset.updated_at.desc()).all()
        
        # 批量查询道具的进行中图片（pending, generating, generated）
        in_progress_assets = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'prop',
            ProjectAsset.owner_id.in_(prop_ids),
            ProjectAsset.asset_type == 'image',
            ProjectAsset.status.in_(['pending', 'generating', 'generated'])
        ).all()
        
        # 构建映射：每个道具取最新的已完成图片 + 统计版本数
        asset_map = {}
        version_count_map: Dict[int, int] = {}
        for a in completed_assets:
            version_count_map[a.owner_id] = version_count_map.get(a.owner_id, 0) + 1
            if a.owner_id not in asset_map:
                asset_map[a.owner_id] = a
        
        # 正在生成的道具集合（pending, generating）
        generating_set = {a.owner_id for a in in_progress_assets if a.status in ['pending', 'generating']}
        # 正在下载的道具集合（generated = 图片已生成，等待下载）
        downloading_set = {a.owner_id for a in in_progress_assets if a.status == 'generated'}
        
        # 获取所有持有者的名称
        owner_ids = [p.owner_character_id for p in props if p.owner_character_id]
        owner_names = {}
        if owner_ids:
            owners = session.query(Character.id, Character.name).filter(
                Character.id.in_(owner_ids)
            ).all()
            owner_names = {o.id: o.name for o in owners}
        
        # 构建响应数据
        items = []
        for prop in props:
            asset = asset_map.get(prop.id)
            # 确定图片状态：generating > downloading > completed > none
            if prop.id in generating_set:
                image_status = 'generating'  # pending 和 generating 都视为正在生成
            elif prop.id in downloading_set:
                image_status = 'downloading'  # generated = 下载中
            elif asset:
                image_status = 'completed'
            else:
                image_status = 'none'  # 从未生成过
            
            # 处理图片 URL：优先远程 URL，否则转换本地路径为静态 URL
            prop_image_path = asset.file_path if asset else None
            prop_image_url = asset.file_url if asset else None
            if not prop_image_url and prop_image_path:
                prop_image_url = path_service.path_to_static_url(prop_image_path)
            
            # 多尺寸缩略图
            thumbnails: Dict[str, Optional[str]] = {}
            if asset:
                if hasattr(asset, 'thumbnail_blur') and asset.thumbnail_blur:
                    thumbnails['blur'] = asset.thumbnail_blur
                if hasattr(asset, 'thumbnail_small') and asset.thumbnail_small:
                    thumbnails['small'] = path_service.path_to_static_url(asset.thumbnail_small)
                if hasattr(asset, 'thumbnail_medium') and asset.thumbnail_medium:
                    thumbnails['medium'] = path_service.path_to_static_url(asset.thumbnail_medium)
                if hasattr(asset, 'thumbnail_large') and asset.thumbnail_large:
                    thumbnails['large'] = path_service.path_to_static_url(asset.thumbnail_large)
            
            items.append(PropItem(
                id=prop.id,
                name=prop.name,
                category=prop.category,
                description=prop.description,
                significance=prop.significance,
                prompt=prop.prompt,
                owner_character_id=prop.owner_character_id,
                owner_character_name=owner_names.get(prop.owner_character_id) if prop.owner_character_id else None,
                image_path=prop_image_path,
                image_url=prop_image_url,
                image_status=image_status,
                image_version_count=version_count_map.get(prop.id, 0),
                thumbnails=thumbnails if thumbnails else None,
                sort_order=prop.sort_order or 0,
                is_visible=prop.is_visible if prop.is_visible is not None else True,
                created_at=prop.created_at.isoformat() if prop.created_at else None,
                updated_at=prop.updated_at.isoformat() if prop.updated_at else None,
            ))
        
        return PropListResponse(
            success=True,
            message="获取成功",
            total=len(items),
            data=items
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.delete("/{project_id}/props/{prop_id}", response_model=OperationResponse, summary="删除道具")
async def delete_project_prop(
    project_id: str,
    prop_id: int = Path(..., description="道具 ID"),
):
    """
    删除项目中的道具
    
    - **project_id**: 项目 UUID
    - **prop_id**: 道具 ID
    """
    from backend.db_tools.prop_tools import delete_prop as db_delete_prop
    
    # 验证项目存在
    result = resolve_project_id(project_id)
    if not result:
        raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
    
    # 调用删除工具
    result = db_delete_prop.invoke({
        "prop_id": prop_id,
        "confirm": True,
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
    )


# ============ 场景列表 API ============

@router.get("/{project_id}/scenes", response_model=SceneListResponse, summary="获取项目场景列表")
async def get_project_scenes(
    project_id: str,
    time_of_day: Optional[str] = Query(None, description="时间段筛选: dawn/morning/noon/afternoon/dusk/night"),
    weather: Optional[str] = Query(None, description="天气筛选"),
    name: Optional[str] = Query(None, description="场景名模糊搜索"),
    limit: int = Query(100, ge=1, le=500, description="返回数量限制")
):
    """
    获取项目的场景列表
    
    - **project_id**: 项目 UUID
    - **time_of_day**: 时间段筛选（可选）
    - **weather**: 天气筛选（可选）
    - **name**: 场景名模糊搜索（可选）
    - **limit**: 返回数量限制（1-500）
    
    返回的场景包含 shot_count 字段表示该场景下的分镜数量。
    """
    session = get_db_session()
    
    try:
        # 解析 project_id 获取数据库 ID
        result = resolve_project_id(project_id)
        if not result:
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        
        db_id, _ = result
        
        # 构建查询
        query = session.query(Scene).filter(
            Scene.project_id == db_id,
            Scene.is_visible == True
        )
        
        if time_of_day:
            query = query.filter(Scene.time_of_day == time_of_day)
        if weather:
            query = query.filter(Scene.weather == weather)
        if name:
            query = query.filter(Scene.name.like(f"%{name}%"))
        
        query = query.order_by(Scene.scene_number).limit(limit)
        scenes = query.all()
        
        # 获取所有场景的 ID
        scene_ids = [s.id for s in scenes]
        
        # 批量查询场景的已完成主图（不管 is_current，取最新的）
        # 兼容 'wide'、'default'、'main' 三种 view_type（历史数据可能使用不同的值）
        completed_assets = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'scene',
            ProjectAsset.owner_id.in_(scene_ids),
            ProjectAsset.asset_type == 'image',
            ProjectAsset.view_type.in_(['wide', 'default', 'main']),  # 兼容主图的三种类型
            ProjectAsset.status == 'completed',
        ).order_by(ProjectAsset.updated_at.desc()).all()
        
        # 批量查询场景的进行中主图（pending, generating, generated）
        in_progress_assets = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'scene',
            ProjectAsset.owner_id.in_(scene_ids),
            ProjectAsset.asset_type == 'image',
            ProjectAsset.view_type.in_(['wide', 'default', 'main']),  # 兼容主图的三种类型
            ProjectAsset.status.in_(['pending', 'generating', 'generated'])
        ).all()
        
        # 构建映射：每个场景取最新的已完成图片 + 统计版本数
        asset_map = {}
        version_count_map: Dict[int, int] = {}
        for a in completed_assets:
            version_count_map[a.owner_id] = version_count_map.get(a.owner_id, 0) + 1
            if a.owner_id not in asset_map:
                asset_map[a.owner_id] = a
        
        # 正在生成的场景集合（pending, generating）
        scene_generating_set = {a.owner_id for a in in_progress_assets if a.status in ['pending', 'generating']}
        # 正在下载的场景集合（generated = 图片已生成，等待下载）
        scene_downloading_set = {a.owner_id for a in in_progress_assets if a.status == 'generated'}
        
        # 批量查询所有场景的 camera_angles
        all_camera_angles = session.query(SceneCameraAngle).filter(
            SceneCameraAngle.scene_id.in_(scene_ids)
        ).order_by(SceneCameraAngle.scene_id, SceneCameraAngle.angle_index).all()
        
        # 构建 scene_id -> camera_angles 映射
        camera_angles_map = {}
        for angle in all_camera_angles:
            if angle.scene_id not in camera_angles_map:
                camera_angles_map[angle.scene_id] = []
            
            # 处理角度图的路径
            # angle.image_url 可能存储的是本地路径或远程 URL
            angle_image_path = None
            angle_image_url = None
            
            if angle.image_url:
                # 判断是本地路径还是远程 URL
                if angle.image_url.startswith(('http://', 'https://')):
                    # 远程 URL，直接使用
                    angle_image_url = angle.image_url
                else:
                    # 本地路径，存储原始路径并转换为静态 URL
                    angle_image_path = angle.image_url
                    angle_image_url = path_service.path_to_static_url(angle.image_url)
            
            camera_angles_map[angle.scene_id].append(SceneCameraAngleItem(
                id=angle.id,
                angle_index=angle.angle_index,
                angle_name=angle.angle_name or "",
                shot_type=angle.shot_type,
                prompt=angle.prompt,
                image_path=angle_image_path,
                image_url=angle_image_url,
                status=angle.status or "none",  # 默认为 none（从未生成过）
            ))
        
        # 构建响应数据
        items = []
        for scene in scenes:
            # 计算每个场景的分镜数
            shot_count = session.query(Shot).filter(
                Shot.scene_id == scene.id
            ).count()
            
            asset = asset_map.get(scene.id)
            scene_angles = camera_angles_map.get(scene.id, [])
            
            # 查找主视角图片（angle_index=0 且状态为 completed）
            main_angle = None
            for angle in scene_angles:
                if angle.angle_index == 0 and angle.status == 'completed' and angle.image_url:
                    main_angle = angle
                    break
            
            # 确定主图 URL 和状态
            # 优先级：ProjectAsset 主图 > 主视角角度图 > none
            if asset:
                # 有 ProjectAsset 主图
                image_path = asset.file_path
                image_url = asset.file_url
                image_status = 'completed'
                # 如果没有远程 URL 但有本地路径，生成静态文件 URL
                if not image_url and image_path:
                    image_url = path_service.path_to_static_url(image_path)
            elif main_angle:
                # 没有 ProjectAsset 主图，但有已完成的主视角角度图
                image_path = None
                image_url = main_angle.image_url
                image_status = 'completed'
            elif scene.id in scene_generating_set:
                # 正在生成主图（且没有已完成的图可显示）
                image_path = None
                image_url = None
                image_status = 'generating'
            elif scene.id in scene_downloading_set:
                # 正在下载主图（图片已生成，等待下载）
                image_path = None
                image_url = None
                image_status = 'downloading'
            else:
                # 没有任何图片
                image_path = None
                image_url = None
                image_status = 'none'
            
            items.append(SceneItem(
                id=scene.id,
                scene_number=scene.scene_number,
                name=scene.name,
                location=scene.location,
                time_period=scene.time_period,
                time_of_day=scene.time_of_day,
                weather=scene.weather,
                atmosphere=scene.atmosphere,
                description=scene.description,
                prompt=scene.prompt,
                image_path=image_path,
                image_url=image_url,
                image_status=image_status,
                image_version_count=version_count_map.get(scene.id, 0),
                shot_count=shot_count,
                is_visible=scene.is_visible if scene.is_visible is not None else True,
                created_at=scene.created_at.isoformat() if scene.created_at else None,
                updated_at=scene.updated_at.isoformat() if scene.updated_at else None,
                camera_angles=scene_angles,
            ))
        
        return SceneListResponse(
            success=True,
            message="获取成功",
            total=len(items),
            data=items
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.delete("/{project_id}/scenes/{scene_id}", response_model=OperationResponse, summary="删除场景")
async def delete_project_scene(
    project_id: str,
    scene_id: int = Path(..., description="场景 ID"),
):
    """
    删除项目中的场景（会同时删除所有分镜）
    
    - **project_id**: 项目 UUID
    - **scene_id**: 场景 ID
    """
    from backend.db_tools.scene_tools import delete_scene as db_delete_scene
    
    # 验证项目存在
    result = resolve_project_id(project_id)
    if not result:
        raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
    
    # 调用删除工具
    result = db_delete_scene.invoke({
        "scene_id": scene_id,
        "confirm": True,
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
    )


# ============ 分镜列表 API ============

@router.get("/{project_id}/scenes/{scene_id}/shots", response_model=ShotListResponse, summary="获取场景分镜列表")
async def get_scene_shots(
    project_id: str,
    scene_id: int,
    shot_type: Optional[str] = Query(None, description="镜头类型筛选: extreme_wide/wide/full/medium/medium_close/close_up/extreme_close/insert/pov"),
    has_dialogue: Optional[bool] = Query(None, description="是否有台词"),
    limit: int = Query(200, ge=1, le=1000, description="返回数量限制")
):
    """
    获取指定场景的分镜列表
    
    - **project_id**: 项目 UUID
    - **scene_id**: 场景 ID（数据库主键）
    - **shot_type**: 镜头类型筛选（可选）
    - **has_dialogue**: 是否有台词（可选）
    - **limit**: 返回数量限制（1-1000）
    """
    session = get_db_session()
    
    try:
        # 解析 project_id 获取数据库 ID
        result = resolve_project_id(project_id)
        if not result:
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        
        db_id, _ = result
        
        # 验证场景属于该项目
        scene = session.query(Scene).filter(
            Scene.id == scene_id,
            Scene.project_id == db_id
        ).first()
        
        if not scene:
            raise HTTPException(status_code=404, detail=f"场景不存在或不属于该项目: {scene_id}")
        
        # 构建查询
        query = session.query(Shot).filter(
            Shot.scene_id == scene_id,
            Shot.is_visible == True
        )
        
        if shot_type:
            query = query.filter(Shot.shot_type == shot_type)
        if has_dialogue is not None:
            if has_dialogue:
                query = query.filter(Shot.dialogue != None, Shot.dialogue != "")
            else:
                query = query.filter((Shot.dialogue == None) | (Shot.dialogue == ""))
        
        query = query.order_by(Shot.shot_number).limit(limit)
        shots = query.all()
        
        # 获取所有分镜的 ID
        shot_ids = [s.id for s in shots]
        
        # 批量查询分镜的图片
        assets = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'shot',
            ProjectAsset.owner_id.in_(shot_ids),
            ProjectAsset.asset_type == 'image',
            ProjectAsset.status == 'completed',
            ProjectAsset.is_current == True
        ).all()
        
        # 构建 shot_id -> asset 映射
        asset_map = {a.owner_id: a for a in assets}
        
        # 构建响应数据
        items = []
        for shot in shots:
            asset = asset_map.get(shot.id)
            
            # 处理图片 URL：优先远程 URL，否则转换本地路径为静态 URL
            shot_image_path = asset.file_path if asset else None
            shot_image_url = asset.file_url if asset else None
            if not shot_image_url and shot_image_path:
                shot_image_url = path_service.path_to_static_url(shot_image_path)
            
            items.append(ShotItem(
                id=shot.id,
                scene_id=shot.scene_id,
                shot_number=shot.shot_number,
                shot_type=shot.shot_type,
                camera_angle=shot.camera_angle,
                camera_movement=shot.camera_movement,
                composition=shot.composition,
                action_description=shot.action_description,
                dialogue=shot.dialogue,
                dialogue_speaker=shot.dialogue_speaker,
                dialogue_type=shot.dialogue_type,
                image_prompt=shot.image_prompt,
                video_prompt=shot.video_prompt,
                duration_seconds=shot.duration_seconds or 3.0,
                sound_effects=shot.sound_effects,
                bgm_hint=shot.bgm_hint,
                image_path=shot_image_path,
                image_url=shot_image_url,
                is_visible=shot.is_visible if shot.is_visible is not None else True,
                created_at=shot.created_at.isoformat() if shot.created_at else None,
                updated_at=shot.updated_at.isoformat() if shot.updated_at else None,
            ))
        
        return ShotListResponse(
            success=True,
            message="获取成功",
            total=len(items),
            scene_name=scene.name,
            data=items
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.get("/{project_id}/shots", response_model=ShotListResponse, summary="获取项目所有分镜列表")
async def get_project_all_shots(
    project_id: str,
    shot_type: Optional[str] = Query(None, description="镜头类型筛选"),
    has_dialogue: Optional[bool] = Query(None, description="是否有台词"),
    limit: int = Query(500, ge=1, le=2000, description="返回数量限制")
):
    """
    获取项目的所有分镜列表（跨场景）
    
    - **project_id**: 项目 UUID
    - **shot_type**: 镜头类型筛选（可选）
    - **has_dialogue**: 是否有台词（可选）
    - **limit**: 返回数量限制（1-2000）
    
    分镜按场景序号和分镜序号排序。
    """
    session = get_db_session()
    
    try:
        # 解析 project_id 获取数据库 ID
        result = resolve_project_id(project_id)
        if not result:
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        
        db_id, _ = result
        
        # 构建查询：通过 Scene 关联获取项目的所有分镜
        query = session.query(Shot).join(Scene).filter(
            Scene.project_id == db_id,
            Shot.is_visible == True
        )
        
        if shot_type:
            query = query.filter(Shot.shot_type == shot_type)
        if has_dialogue is not None:
            if has_dialogue:
                query = query.filter(Shot.dialogue != None, Shot.dialogue != "")
            else:
                query = query.filter((Shot.dialogue == None) | (Shot.dialogue == ""))
        
        query = query.order_by(Scene.scene_number, Shot.shot_number).limit(limit)
        shots = query.all()
        
        # 获取所有分镜的 ID
        shot_ids = [s.id for s in shots]
        
        # 批量查询分镜的图片
        assets = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'shot',
            ProjectAsset.owner_id.in_(shot_ids),
            ProjectAsset.asset_type == 'image',
            ProjectAsset.status == 'completed',
            ProjectAsset.is_current == True
        ).all()
        
        # 构建 shot_id -> asset 映射
        asset_map = {a.owner_id: a for a in assets}
        
        # 构建响应数据
        items = []
        for shot in shots:
            asset = asset_map.get(shot.id)
            
            # 处理图片 URL：优先远程 URL，否则转换本地路径为静态 URL
            shot_image_path = asset.file_path if asset else None
            shot_image_url = asset.file_url if asset else None
            if not shot_image_url and shot_image_path:
                shot_image_url = path_service.path_to_static_url(shot_image_path)
            
            items.append(ShotItem(
                id=shot.id,
                scene_id=shot.scene_id,
                shot_number=shot.shot_number,
                shot_type=shot.shot_type,
                camera_angle=shot.camera_angle,
                camera_movement=shot.camera_movement,
                composition=shot.composition,
                action_description=shot.action_description,
                dialogue=shot.dialogue,
                dialogue_speaker=shot.dialogue_speaker,
                dialogue_type=shot.dialogue_type,
                image_prompt=shot.image_prompt,
                video_prompt=shot.video_prompt,
                duration_seconds=shot.duration_seconds or 3.0,
                sound_effects=shot.sound_effects,
                bgm_hint=shot.bgm_hint,
                image_path=shot_image_path,
                image_url=shot_image_url,
                is_visible=shot.is_visible if shot.is_visible is not None else True,
                created_at=shot.created_at.isoformat() if shot.created_at else None,
                updated_at=shot.updated_at.isoformat() if shot.updated_at else None,
            ))
        
        return ShotListResponse(
            success=True,
            message="获取成功",
            total=len(items),
            scene_name=None,
            data=items
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============ 风格详情响应模型 ============

class StyleAnchorData(BaseModel):
    """风格锚点完整数据"""
    id: int
    project_id: int
    template_id: Optional[int] = None
    template_name: Optional[str] = None
    template_preview_image: Optional[str] = None  # 关联模板的预览图
    base_style: Optional[str] = None
    art_style: Optional[str] = None
    style_prompt: Optional[str] = None
    negative_prompt: Optional[str] = None
    lighting_style: Optional[str] = None
    color_palette: Optional[List[str]] = None
    character_style_keywords: Optional[str] = None
    background_style_keywords: Optional[str] = None
    reference_images: Optional[List[str]] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class StyleAnchorResponse(BaseModel):
    """风格锚点响应"""
    success: bool
    message: str
    data: Optional[StyleAnchorData] = None


class UpdateStyleAnchorRequest(BaseModel):
    """更新风格锚点请求"""
    base_style: Optional[str] = Field(None, description="基础画风: anime/realistic/comic/watercolor/3d/pixel/sketch")
    art_style: Optional[str] = Field(None, description="艺术风格描述")
    style_prompt: Optional[str] = Field(None, description="风格提示词")
    negative_prompt: Optional[str] = Field(None, description="负向提示词")
    lighting_style: Optional[str] = Field(None, description="光影风格: dramatic/soft/natural/neon")
    color_palette: Optional[List[str]] = Field(None, description="色彩方案列表")
    character_style_keywords: Optional[str] = Field(None, description="角色风格关键词")
    background_style_keywords: Optional[str] = Field(None, description="背景风格关键词")
    reference_images: Optional[List[str]] = Field(None, description="参考图片URL列表")


# ============ 风格详情 API ============

@router.get("/{project_id}/style", response_model=StyleAnchorResponse, summary="获取项目风格详情")
async def get_project_style(project_id: str):
    """
    获取项目的风格锚点详情
    
    - **project_id**: 项目 UUID
    
    返回项目的完整风格设置，包括：
    - 基础风格、艺术风格
    - 风格提示词、负向提示词
    - 光影风格、色彩方案
    - 角色/背景风格关键词
    - 参考图片列表
    - 关联的风格模版信息
    """
    session = get_db_session()
    
    try:
        # 解析 project_id 获取数据库 ID
        result = resolve_project_id(project_id)
        if not result:
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        
        db_id, _ = result
        
        # 获取风格锚点
        style_anchor = session.query(StyleAnchor).filter(
            StyleAnchor.project_id == db_id
        ).first()
        
        if not style_anchor:
            return StyleAnchorResponse(
                success=True,
                message="项目暂无风格设置",
                data=None
            )
        
        # 获取关联的模版信息（名称和预览图）
        template_name = None
        template_preview_image = None
        if style_anchor.template_id:
            template = session.query(StyleTemplate).filter(
                StyleTemplate.id == style_anchor.template_id
            ).first()
            if template:
                template_name = template.name
                template_preview_image = template.preview_image_path
        
        # 构建响应数据
        data = StyleAnchorData(
            id=style_anchor.id,
            project_id=style_anchor.project_id,
            template_id=style_anchor.template_id,
            template_name=template_name,
            template_preview_image=template_preview_image,
            base_style=style_anchor.base_style,
            art_style=style_anchor.art_style,
            style_prompt=style_anchor.style_prompt,
            negative_prompt=style_anchor.negative_prompt,
            lighting_style=style_anchor.lighting_style,
            color_palette=style_anchor.color_palette,
            character_style_keywords=style_anchor.character_style_keywords,
            background_style_keywords=style_anchor.background_style_keywords,
            reference_images=style_anchor.reference_images,
            created_at=style_anchor.created_at.isoformat() if style_anchor.created_at else None,
            updated_at=style_anchor.updated_at.isoformat() if style_anchor.updated_at else None,
        )
        
        return StyleAnchorResponse(
            success=True,
            message="获取成功",
            data=data
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.put("/{project_id}/style", response_model=StyleAnchorResponse, summary="更新项目风格")
async def update_project_style(project_id: str, request: UpdateStyleAnchorRequest):
    """
    更新项目的风格锚点
    
    - **project_id**: 项目 UUID
    
    可更新的字段：
    - **base_style**: 基础画风（anime/realistic/comic/watercolor/3d/pixel/sketch）
    - **art_style**: 艺术风格描述
    - **style_prompt**: 风格提示词
    - **negative_prompt**: 负向提示词
    - **lighting_style**: 光影风格（dramatic/soft/natural/neon）
    - **color_palette**: 色彩方案列表
    - **character_style_keywords**: 角色风格关键词
    - **background_style_keywords**: 背景风格关键词
    - **reference_images**: 参考图片URL列表
    """
    session = get_db_session()
    
    try:
        # 解析 project_id 获取数据库 ID
        result = resolve_project_id(project_id)
        if not result:
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        
        db_id, _ = result
        
        # 获取或创建风格锚点
        style_anchor = session.query(StyleAnchor).filter(
            StyleAnchor.project_id == db_id
        ).first()
        
        if not style_anchor:
            style_anchor = StyleAnchor(project_id=db_id)
            session.add(style_anchor)
            session.flush()
        
        updated = False
        
        if request.base_style is not None:
            style_anchor.base_style = request.base_style
            updated = True
        if request.art_style is not None:
            style_anchor.art_style = request.art_style
            updated = True
        if request.style_prompt is not None:
            style_anchor.style_prompt = request.style_prompt
            updated = True
        if request.negative_prompt is not None:
            style_anchor.negative_prompt = request.negative_prompt
            updated = True
        if request.lighting_style is not None:
            style_anchor.lighting_style = request.lighting_style
            updated = True
        if request.color_palette is not None:
            style_anchor.color_palette = request.color_palette
            updated = True
        if request.character_style_keywords is not None:
            style_anchor.character_style_keywords = request.character_style_keywords
            updated = True
        if request.background_style_keywords is not None:
            style_anchor.background_style_keywords = request.background_style_keywords
            updated = True
        if request.reference_images is not None:
            style_anchor.reference_images = request.reference_images
            updated = True
        
        if not updated:
            return StyleAnchorResponse(
                success=False,
                message="没有提供要更新的字段",
                data=None
            )
        
        from datetime import datetime
        style_anchor.updated_at = datetime.utcnow()
        session.commit()
        
        # 获取关联的模版信息（名称和预览图）
        template_name = None
        template_preview_image = None
        if style_anchor.template_id:
            template = session.query(StyleTemplate).filter(
                StyleTemplate.id == style_anchor.template_id
            ).first()
            if template:
                template_name = template.name
                template_preview_image = template.preview_image_path
        
        # 构建响应数据
        data = StyleAnchorData(
            id=style_anchor.id,
            project_id=style_anchor.project_id,
            template_id=style_anchor.template_id,
            template_name=template_name,
            template_preview_image=template_preview_image,
            base_style=style_anchor.base_style,
            art_style=style_anchor.art_style,
            style_prompt=style_anchor.style_prompt,
            negative_prompt=style_anchor.negative_prompt,
            lighting_style=style_anchor.lighting_style,
            color_palette=style_anchor.color_palette,
            character_style_keywords=style_anchor.character_style_keywords,
            background_style_keywords=style_anchor.background_style_keywords,
            reference_images=style_anchor.reference_images,
            created_at=style_anchor.created_at.isoformat() if style_anchor.created_at else None,
            updated_at=style_anchor.updated_at.isoformat() if style_anchor.updated_at else None,
        )
        
        return StyleAnchorResponse(
            success=True,
            message="风格更新成功",
            data=data
        )
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.post("/{project_id}/style/apply-template/{template_id}", response_model=StyleAnchorResponse, summary="应用风格模版")
async def apply_style_template(project_id: str, template_id: int):
    """
    将风格模版应用到项目
    
    - **project_id**: 项目 UUID
    - **template_id**: 风格模版 ID
    
    应用模版后，模版的所有风格设置将覆盖项目当前的风格锚点。
    """
    session = get_db_session()
    
    try:
        # 解析 project_id 获取数据库 ID
        result = resolve_project_id(project_id)
        if not result:
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        
        db_id, _ = result
        
        # 获取模版
        template = session.query(StyleTemplate).filter(
            StyleTemplate.id == template_id
        ).first()
        
        if not template:
            raise HTTPException(status_code=404, detail=f"风格模版不存在: {template_id}")
        
        # 获取或创建风格锚点
        style_anchor = session.query(StyleAnchor).filter(
            StyleAnchor.project_id == db_id
        ).first()
        
        if not style_anchor:
            style_anchor = StyleAnchor(project_id=db_id)
            session.add(style_anchor)
        
        # 应用模版内容
        style_anchor.template_id = template_id
        style_anchor.base_style = template.category
        style_anchor.style_prompt = template.style_prompt
        style_anchor.negative_prompt = template.negative_prompt
        style_anchor.lighting_style = template.lighting_style
        style_anchor.color_palette = template.color_palette
        style_anchor.reference_images = template.reference_images
        
        from datetime import datetime
        style_anchor.updated_at = datetime.utcnow()
        
        # 更新模版使用次数
        template.usage_count = (template.usage_count or 0) + 1
        
        session.commit()
        
        # 构建响应数据
        data = StyleAnchorData(
            id=style_anchor.id,
            project_id=style_anchor.project_id,
            template_id=style_anchor.template_id,
            template_name=template.name,
            base_style=style_anchor.base_style,
            art_style=style_anchor.art_style,
            style_prompt=style_anchor.style_prompt,
            negative_prompt=style_anchor.negative_prompt,
            lighting_style=style_anchor.lighting_style,
            color_palette=style_anchor.color_palette,
            character_style_keywords=style_anchor.character_style_keywords,
            background_style_keywords=style_anchor.background_style_keywords,
            reference_images=style_anchor.reference_images,
            created_at=style_anchor.created_at.isoformat() if style_anchor.created_at else None,
            updated_at=style_anchor.updated_at.isoformat() if style_anchor.updated_at else None,
        )
        
        return StyleAnchorResponse(
            success=True,
            message=f"已应用风格模版 '{template.name}'",
            data=data
        )
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============ 道具管理 API ============

class UpdatePropRequest(BaseModel):
    """更新道具请求"""
    name: Optional[str] = Field(None, description="道具名称")
    description: Optional[str] = Field(None, description="道具描述")
    prompt: Optional[str] = Field(None, description="绘画提示词")
    category: Optional[str] = Field(None, description="类型")
    significance: Optional[str] = Field(None, description="重要程度")


class PropOperationResponse(BaseModel):
    """道具操作响应"""
    success: bool
    message: str
    prop_id: Optional[int] = None


class CreatePropWithImageResponse(BaseModel):
    """带图片上传的道具创建响应"""
    success: bool
    message: str
    prop_id: Optional[int] = None
    image_path: Optional[str] = None
    is_redrawing: bool = False


def _get_prop_asset_storage_path(project_id: str, prop_id: int) -> FilePath:
    """获取道具素材存储路径（使用统一路径服务）"""
    return path_service.get_asset_storage_path(
        project_id=project_id,
        owner_type="prop",
        owner_id=prop_id
    )


@router.put("/props/{prop_id}", response_model=PropOperationResponse, summary="更新道具信息")
async def update_prop(
    prop_id: int = Path(..., description="道具 ID"),
    request: UpdatePropRequest = ...,
):
    """
    更新道具信息
    
    - **prop_id**: 道具数据库 ID
    - **name**: 新名称（可选）
    - **description**: 新描述（可选）
    - **prompt**: 新提示词（可选）
    """
    result = db_update_prop.invoke({
        "prop_id": prop_id,
        "name": request.name,
        "description": request.description,
        "prompt": request.prompt,
        "category": request.category,
        "significance": request.significance,
    })
    
    success = result.startswith("[OK]")
    return PropOperationResponse(
        success=success,
        message=result,
        prop_id=prop_id if success else None,
    )


@router.post("/{project_id}/props/with-image", response_model=CreatePropWithImageResponse, summary="创建道具并上传图片")
async def create_prop_with_image(
    project_id: str = Path(..., description="项目 UUID"),
    name: str = Form(..., description="道具名称"),
    use_project_style: bool = Form(False, description="是否使用项目风格重绘"),
    file: UploadFile = File(..., description="道具图片文件"),
):
    """
    创建道具并上传图片
    
    - **name**: 道具名称（必填）
    - **use_project_style**: 是否使用项目风格重绘
      - True: 根据项目风格重绘图片（异步进行）
      - False: 直接使用上传的原图
    - **file**: 道具图片文件
    
    返回：
    - 如果 use_project_style=False，图片立即可用
    - 如果 use_project_style=True，返回 is_redrawing=True，图片将在后台重绘
    """
    # 设置项目上下文
    if not set_project_context(project_id):
        return CreatePropWithImageResponse(
            success=False,
            message=f"项目 {project_id} 不存在",
        )
    
    session = get_db_session()
    
    try:
        db_id = get_current_db_id()
        
        # 检查文件类型
        if file.content_type not in ["image/jpeg", "image/png", "image/webp"]:
            return CreatePropWithImageResponse(
                success=False,
                message="只支持 JPG、PNG、WebP 格式的图片",
            )
        
        # 获取项目风格锚点（用于获取风格提示词）
        style_anchor = session.query(StyleAnchor).filter(
            StyleAnchor.project_id == db_id
        ).first()
        
        # 确定 prompt（按固定格式构建）
        # 保存到数据库的描述词：只保留风格和视图
        db_prompt = ""
        # 提交到任务的 prompt：带引导语
        task_prompt = ""
        
        if use_project_style and style_anchor:
            # 获取项目风格（优先使用 style_prompt）
            project_style = style_anchor.style_prompt or ""
            
            # 保存到数据库的描述词格式（用于展示）：
            # 风格：xxx
            # 视图：白底道具正视图
            db_prompt_parts = []
            if project_style:
                db_prompt_parts.append(f"风格：{project_style}")
            db_prompt_parts.append("视图：白底道具正视图")
            db_prompt = "\n".join(db_prompt_parts)
            
            # 提交任务的 prompt（带引导语）：
            # 帮我参考这张图更改一下图片风格。
            # 风格：xxx
            # 视图：白底道具正视图
            task_prompt_parts = ["帮我参考这张图更改一下图片风格。"]
            if project_style:
                task_prompt_parts.append(f"风格：{project_style}")
            task_prompt_parts.append("视图：白底道具正视图")
            task_prompt = "\n".join(task_prompt_parts)
        
        # 创建道具记录
        now = now_datetime()
        prop = Prop(
            project_id=db_id,
            name=name,
            category="other",
            description="",
            significance="normal",
            prompt=db_prompt,  # 保存到数据库的描述词（只有风格和视图）
            sort_order=0,
            is_visible=True,
            created_at=now,
            updated_at=now,
        )
        session.add(prop)
        session.flush()  # 获取 prop.id
        
        prop_id = prop.id
        
        # 保存上传的图片
        storage_dir = _get_prop_asset_storage_path(project_id, prop_id)
        file_ext = file.filename.split(".")[-1] if file.filename else "png"
        if file_ext.lower() not in ["jpg", "jpeg", "png", "webp"]:
            file_ext = "png"
        
        # 生成文件名
        asset_id = generate_uuid()
        saved_filename = f"{asset_id}.{file_ext}"
        saved_path = storage_dir / saved_filename
        
        # 保存文件
        with open(saved_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        saved_path_str = str(saved_path)
        
        if use_project_style and style_anchor:
            # 需要重绘：创建 pending 状态的 asset，提交图生图任务
            asset = ProjectAsset(
                id=asset_id,
                project_id=db_id,
                owner_type="prop",
                owner_id=prop_id,
                asset_type="image",
                asset_category="item",
                view_type="front",
                file_path=saved_path_str,  # 先存原图路径
                generation_mode="img2img",
                model_id="seedream-5.0",
                prompt_used=task_prompt,  # 保存带引导语的完整 prompt
                version=1,
                is_current=True,
                status="pending",  # 等待重绘
                created_at=now,
                updated_at=now,
            )
            session.add(asset)
            session.commit()
            
            # 提交图生图任务到队列
            from backend.db_tools.queue_tools import create_task
            task_result = create_task.invoke({
                "task_type": "image",  # 必须是 "image"，worker 只处理 task_type="image" 的任务
                "task_subtype": "img2img",
                "entity_type": "prop",
                "entity_id": prop_id,
                "project_id": project_id,
                "priority": 3,  # 高优先级
                "input_params": json.dumps({
                    "prompt": task_prompt,  # 使用带引导语的 prompt 提交任务
                    "image_urls": [saved_path_str],
                    "model": "seedream-5.0",
                    "size": "2K",
                    "aspect_ratio": "1:1",  # 道具使用 1:1 比例
                    "save_path": str(storage_dir),
                    "filename_prefix": f"redraw_{asset_id[:8]}",
                    "asset_id": asset_id,  # 用于回写素材状态
                }),
            })
            
            return CreatePropWithImageResponse(
                success=True,
                message="道具创建成功，图片正在重绘中",
                prop_id=prop_id,
                image_path=saved_path_str,
                is_redrawing=True,
            )
        else:
            # 不需要重绘：直接创建 completed 状态的 asset
            asset = ProjectAsset(
                id=asset_id,
                project_id=db_id,
                owner_type="prop",
                owner_id=prop_id,
                asset_type="image",
                asset_category="item",
                view_type="front",
                file_path=saved_path_str,
                generation_mode="upload",
                version=1,
                is_current=True,
                status="completed",
                created_at=now,
                updated_at=now,
            )
            session.add(asset)
            session.commit()
            
            return CreatePropWithImageResponse(
                success=True,
                message="道具创建成功",
                prop_id=prop_id,
                image_path=saved_path_str,
                is_redrawing=False,
            )
    
    except Exception as e:
        session.rollback()
        return CreatePropWithImageResponse(
            success=False,
            message=f"创建失败: {str(e)}",
        )
    finally:
        session.close()


# ============ 道具公共资源库导入/发布 API ============

class ImportPropFromPublicRequest(BaseModel):
    """从公共库导入道具请求"""
    public_id: int = Field(..., description="公共库道具 ID")


class PublishPropToPublicRequest(BaseModel):
    """发布道具到公共库请求"""
    tags: str = Field("", description="标签（逗号分隔，如：武器,神器,玄幻）")


class PropPublicLibraryOperationResponse(BaseModel):
    """道具公共库操作响应"""
    success: bool
    message: str
    new_id: Optional[int] = None  # 导入后的新ID或发布后的公共ID


@router.post("/{project_id}/props/import-from-public", response_model=PropPublicLibraryOperationResponse, summary="从公共库导入道具")
async def import_prop_from_public(
    project_id: str = Path(..., description="项目 UUID"),
    request: ImportPropFromPublicRequest = ...,
):
    """
    从公共道具库导入道具到项目
    
    - **project_id**: 项目 UUID
    - **public_id**: 公共库道具 ID
    """
    import shutil
    from pathlib import Path as FilePath
    
    session = get_db_session()
    
    try:
        # 验证项目
        result = resolve_project_id(project_id)
        if not result:
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        
        db_id, _ = result
        
        # 获取公共道具信息
        pub = session.query(PublicProp).filter(
            PublicProp.id == request.public_id
        ).first()
        
        if not pub:
            raise HTTPException(status_code=404, detail=f"公共库中未找到ID为 {request.public_id} 的道具")
        
        now = now_datetime()
        
        # 导入到项目
        prop = Prop(
            project_id=db_id,
            source_public_id=request.public_id,
            name=pub.name,
            category=pub.category,
            description=pub.description,
            significance=pub.significance,
            prompt=pub.prompt,
            is_visible=True,
            created_at=now,
            updated_at=now
        )
        session.add(prop)
        session.flush()  # 获取新道具ID
        
        # 如果公共道具有预览图，复制到项目并创建素材记录
        if pub.preview_image_path:
            preview_path = pub.preview_image_path
            file_path = None
            file_url = None
            
            # 判断是远程 URL 还是本地路径
            if preview_path.startswith("http://") or preview_path.startswith("https://"):
                # 远程 URL，直接保存为 file_url
                file_url = preview_path
            else:
                # 本地路径，复制文件
                source_path = FilePath(preview_path)
                if source_path.exists():
                    # 创建目标目录（使用统一路径服务）
                    target_dir = path_service.get_asset_storage_path(
                        project_id=project_id,
                        owner_type="prop",
                        owner_id=prop.id
                    )
                    
                    # 生成新文件名
                    new_filename = f"{generate_uuid()}_{source_path.name}"
                    target_path = target_dir / new_filename
                    
                    # 复制文件
                    shutil.copy2(source_path, target_path)
                    file_path = str(target_path)
            
            # 只要有 file_path 或 file_url，就创建素材记录
            if file_path or file_url:
                asset = ProjectAsset(
                    project_id=db_id,
                    owner_type="prop",
                    owner_id=prop.id,
                    asset_type="image",
                    view_type="front",
                    asset_category="preview",
                    file_path=file_path,
                    file_url=file_url,
                    prompt_used=pub.prompt,
                    status="completed",
                    is_current=True,
                    version=1,
                    created_at=now,
                    updated_at=now
                )
                session.add(asset)
        
        # 更新使用次数
        pub.usage_count = (pub.usage_count or 0) + 1
        
        session.commit()
        
        return PropPublicLibraryOperationResponse(
            success=True,
            message=f"已从公共库导入道具 '{pub.name}'",
            new_id=prop.id
        )
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=f"导入失败: {str(e)}")
    finally:
        session.close()


@router.post("/{project_id}/props/{prop_id}/publish", response_model=PropPublicLibraryOperationResponse, summary="发布道具到公共库")
async def publish_prop_to_public(
    project_id: str = Path(..., description="项目 UUID"),
    prop_id: int = Path(..., description="道具 ID"),
    request: PublishPropToPublicRequest = ...,
):
    """
    将项目道具发布到公共库
    
    - **project_id**: 项目 UUID
    - **prop_id**: 道具 ID
    - **tags**: 标签（逗号分隔）
    """
    session = get_db_session()
    
    try:
        # 验证项目
        result = resolve_project_id(project_id)
        if not result:
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        
        db_id, _ = result
        
        # 获取道具信息
        prop = session.query(Prop).filter(
            Prop.id == prop_id,
            Prop.project_id == db_id
        ).first()
        
        if not prop:
            raise HTTPException(status_code=404, detail=f"未找到ID为 {prop_id} 的道具")
        
        # 获取道具的图片资产
        preview_image_path = None
        asset = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == "prop",
            ProjectAsset.owner_id == prop_id,
            ProjectAsset.asset_type == "image",
            ProjectAsset.status == "completed",
        ).order_by(ProjectAsset.updated_at.desc()).first()
        
        if asset:
            # 优先使用远程 URL，否则使用本地路径
            preview_image_path = asset.file_url or asset.file_path
        
        # 处理标签
        tags_list = [t.strip() for t in request.tags.split(",") if t.strip()] if request.tags else []
        
        now = now_datetime()
        
        # 创建公共道具
        pub_prop = PublicProp(
            name=prop.name,
            category=prop.category,
            description=prop.description,
            significance=prop.significance,
            prompt=prop.prompt,
            preview_image_path=preview_image_path,
            source_project_id=db_id,
            source_prop_id=prop_id,
            is_public=True,
            created_at=now,
            updated_at=now
        )
        pub_prop.tags = tags_list
        
        session.add(pub_prop)
        session.commit()
        
        return PropPublicLibraryOperationResponse(
            success=True,
            message=f"道具 '{prop.name}' 已发布到公共库",
            new_id=pub_prop.id
        )
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=f"发布失败: {str(e)}")
    finally:
        session.close()


# ============ 镜头资源批量接口 ============

class ShotMediaAssetItem(BaseModel):
    """镜头媒体资源项"""
    asset_id: str
    shot_id: int
    scene_id: int
    shot_number: int
    asset_type: str  # image / video
    file_url: Optional[str] = None
    file_path: Optional[str] = None
    thumbnail_url: Optional[str] = None
    duration_seconds: Optional[float] = None  # 视频真实时长（秒）
    is_current: bool = False
    created_at: Optional[str] = None


class ShotMediaAssetsResponse(BaseModel):
    """镜头资源批量响应"""
    success: bool
    message: str = ""
    total: int = 0
    assets: List[ShotMediaAssetItem] = []


@router.get("/{project_id}/shot-assets", response_model=ShotMediaAssetsResponse, summary="获取所有镜头资源")
async def get_all_shot_assets(
    project_id: str = Path(..., description="项目 UUID"),
    asset_type: Optional[str] = Query(None, description="资源类型过滤: image/video，不传返回全部"),
):
    """
    批量获取项目所有镜头的媒体资源（包括历史版本）
    
    - 返回所有已完成的图片和视频资源
    - 包含真实视频时长
    - 按镜头分组，每个镜头可有多个资源
    """
    session = get_db_session()
    
    try:
        # 验证项目
        result = resolve_project_id(project_id)
        if not result:
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        
        db_id, _ = result
        
        # 构建查询 - 获取所有镜头的资源
        query = session.query(ProjectAsset, Shot).join(
            Shot,
            (ProjectAsset.owner_type == 'shot') & (ProjectAsset.owner_id == Shot.id)
        ).filter(
            ProjectAsset.project_id == db_id,
            ProjectAsset.owner_type == 'shot',
            ProjectAsset.status == 'completed',
        )
        
        # 类型过滤
        if asset_type:
            query = query.filter(ProjectAsset.asset_type == asset_type)
        else:
            # 只返回图片和视频
            query = query.filter(ProjectAsset.asset_type.in_(['image', 'video']))
        
        # 按创建时间倒序
        query = query.order_by(Shot.scene_id, Shot.shot_number, ProjectAsset.created_at.desc())
        
        results = query.all()
        
        assets = []
        for asset, shot in results:
            # 获取缩略图 URL
            thumbnail_url = asset.thumbnail_small or asset.thumbnail_path or asset.file_url
            
            # 视频时长（毫秒转秒）
            duration_seconds = None
            if asset.asset_type == 'video' and asset.duration_ms:
                duration_seconds = asset.duration_ms / 1000.0
            
            assets.append(ShotMediaAssetItem(
                asset_id=asset.id,
                shot_id=shot.id,
                scene_id=shot.scene_id,
                shot_number=shot.shot_number,
                asset_type=asset.asset_type,
                file_url=asset.file_url,
                file_path=asset.file_path,
                thumbnail_url=thumbnail_url,
                duration_seconds=duration_seconds,
                is_current=asset.is_current or False,
                created_at=asset.created_at.isoformat() if asset.created_at else None,
            ))
        
        return ShotMediaAssetsResponse(
            success=True,
            message="获取成功",
            total=len(assets),
            assets=assets,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取失败: {str(e)}")
    finally:
        session.close()
