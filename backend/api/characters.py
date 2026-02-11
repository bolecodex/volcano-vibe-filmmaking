# -*- coding: utf-8 -*-
"""
🎭 角色管理 API

提供角色的增删改查接口
遵循 API 开发规范：通过 db_tools 操作数据库
"""

import json
import uuid
import shutil
from pathlib import Path as FilePath
from typing import Optional, List, Dict
from fastapi import APIRouter, HTTPException, Query, Path, UploadFile, File, Form
from pydantic import BaseModel, Field

from backend.db_tools.base_tools import (
    set_project_context,
    get_db_session,
    get_current_db_id,
    Character,
    ProjectAsset,
    StyleAnchor,
    now_datetime,
    generate_uuid,
)

# 导入统一路径服务
from backend.services.path_service import path_service

from backend.db_tools.character_tools import (
    create_character as db_create_character,
    get_character as db_get_character,
    update_character as db_update_character,
    delete_character as db_delete_character,
    query_characters as db_query_characters,
    count_characters as db_count_characters,
    add_character_alias as db_add_character_alias,
    set_character_voice as db_set_character_voice,
    import_from_public_character as db_import_from_public_character,
    publish_character_to_public as db_publish_character_to_public,
)
from backend.db_tools.base_tools import PublicCharacter

router = APIRouter()


# ========== 请求/响应模型 ==========

class CreateCharacterRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    gender: str = Field("未知")
    age: str = Field("")
    role_type: str = Field("minor")  # protagonist/supporting/minor/extra
    personality: str = Field("")
    appearance: str = Field("")
    background: str = Field("")
    abilities: str = Field("")
    prompt: str = Field("")


class UpdateCharacterRequest(BaseModel):
    name: Optional[str] = None
    gender: Optional[str] = None
    age: Optional[str] = None
    role_type: Optional[str] = None
    personality: Optional[str] = None
    appearance: Optional[str] = None
    background: Optional[str] = None
    abilities: Optional[str] = None
    prompt: Optional[str] = None


class CharacterResponse(BaseModel):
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
    voice_sample_url: Optional[str] = None
    front_image_path: Optional[str] = None
    front_image_url: Optional[str] = None
    image_status: str = "none"  # none: 从未生成, pending: 队列等待中, generating: 生成中, completed: 已完成, failed: 失败
    image_version_count: int = 0  # 已完成的图片版本总数（用于前端显示"图集"徽章）
    thumbnails: Optional[Dict[str, Optional[str]]] = None  # 多尺寸缩略图 { blur, small, medium, large }
    sort_order: int = 0
    is_visible: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class CharacterListResponse(BaseModel):
    success: bool
    message: str = ""
    total: int = 0
    characters: List[CharacterResponse] = []


class CharacterDetailResponse(BaseModel):
    success: bool
    message: str = ""
    character: Optional[CharacterResponse] = None


class OperationResponse(BaseModel):
    success: bool
    message: str
    character_id: Optional[int] = None


# ========== 工具函数 ==========

def character_to_response(char: Character, session=None) -> CharacterResponse:
    """将 ORM 模型转换为响应模型，包含图片资源"""
    front_image_path = None
    front_image_url = None
    image_status = "none"  # 默认为 none（从未生成过）
    thumbnails: Dict[str, Optional[str]] = {}
    
    # 从 ProjectAsset 查找角色的正面图片
    if session:
        # 查找最新的已完成图片（不管 is_current，这样重绘期间也能显示旧图）
        asset = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'character',
            ProjectAsset.owner_id == char.id,
            ProjectAsset.asset_type == 'image',
            ProjectAsset.view_type == 'front',
            ProjectAsset.status == 'completed',
        ).order_by(ProjectAsset.updated_at.desc()).first()
        
        if asset:
            front_image_path = asset.file_path
            front_image_url = asset.file_url
            image_status = "completed"
            
            # 如果没有远程 URL 但有本地路径，生成静态文件 URL
            if not front_image_url and front_image_path:
                front_image_url = path_service.path_to_static_url(front_image_path)
            
            # 多尺寸缩略图
            if hasattr(asset, 'thumbnail_blur') and asset.thumbnail_blur:
                thumbnails['blur'] = asset.thumbnail_blur
            if hasattr(asset, 'thumbnail_small') and asset.thumbnail_small:
                thumbnails['small'] = path_service.path_to_static_url(asset.thumbnail_small)
            if hasattr(asset, 'thumbnail_medium') and asset.thumbnail_medium:
                thumbnails['medium'] = path_service.path_to_static_url(asset.thumbnail_medium)
            if hasattr(asset, 'thumbnail_large') and asset.thumbnail_large:
                thumbnails['large'] = path_service.path_to_static_url(asset.thumbnail_large)
        
        # 检查是否有正在生成或等待中的图片（优先显示生成状态）
        pending_or_generating = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'character',
            ProjectAsset.owner_id == char.id,
            ProjectAsset.asset_type == 'image',
            ProjectAsset.view_type == 'front',
            ProjectAsset.status.in_(['pending', 'generating'])
        ).first()
        
        if pending_or_generating:
            image_status = "generating"
        
        # 统计已完成的图片版本数量
        image_version_count = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'character',
            ProjectAsset.owner_id == char.id,
            ProjectAsset.asset_type == 'image',
            ProjectAsset.view_type == 'front',
            ProjectAsset.status == 'completed',
        ).count()
    else:
        image_version_count = 0
    
    return CharacterResponse(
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
        voice_sample_url=char.voice_sample_url,
        front_image_path=front_image_path,
        front_image_url=front_image_url,
        image_status=image_status,
        image_version_count=image_version_count,
        thumbnails=thumbnails if thumbnails else None,
        sort_order=char.sort_order or 0,
        is_visible=char.is_visible if char.is_visible is not None else True,
        created_at=char.created_at.isoformat() if char.created_at else None,
        updated_at=char.updated_at.isoformat() if char.updated_at else None,
    )


# ========== API 路由 ==========

@router.get("/{project_id}/characters", response_model=CharacterListResponse)
async def get_project_characters(
    project_id: str = Path(..., description="项目 UUID"),
    role_type: Optional[str] = Query(None, description="角色类型筛选"),
    gender: Optional[str] = Query(None, description="性别筛选"),
    name: Optional[str] = Query(None, description="名称模糊匹配"),
    limit: int = Query(100, ge=1, le=500, description="返回数量限制"),
):
    """获取项目角色列表"""
    # 设置项目上下文
    if not set_project_context(project_id):
        return CharacterListResponse(
            success=False,
            message=f"项目 {project_id} 不存在",
            total=0,
            characters=[],
        )
    
    session = get_db_session()
    try:
        db_id = get_current_db_id()
        query = session.query(Character).filter(
            Character.project_id == db_id,
            Character.is_visible == True
        )
        
        if name:
            query = query.filter(Character.name.like(f"%{name}%"))
        if role_type:
            query = query.filter(Character.role_type == role_type)
        if gender:
            query = query.filter(Character.gender == gender)
        
        query = query.order_by(Character.sort_order, Character.id).limit(limit)
        results = query.all()
        
        characters = [character_to_response(c, session) for c in results]
        
        return CharacterListResponse(
            success=True,
            message="查询成功",
            total=len(characters),
            characters=characters,
        )
    except Exception as e:
        return CharacterListResponse(
            success=False,
            message=f"查询失败: {str(e)}",
            total=0,
            characters=[],
        )
    finally:
        session.close()


@router.post("/{project_id}/characters", response_model=OperationResponse)
async def create_character(
    project_id: str = Path(..., description="项目 UUID"),
    request: CreateCharacterRequest = ...,
):
    """创建角色"""
    # 设置项目上下文
    if not set_project_context(project_id):
        return OperationResponse(
            success=False,
            message=f"项目 {project_id} 不存在",
        )
    
    # 调用 db_tools
    result = db_create_character.invoke({
        "name": request.name,
        "gender": request.gender,
        "age": request.age,
        "role_type": request.role_type,
        "personality": request.personality,
        "appearance": request.appearance,
        "background": request.background,
        "abilities": request.abilities,
        "prompt": request.prompt,
    })
    
    success = result.startswith("[OK]")
    
    # 尝试从结果中提取 ID
    character_id = None
    if success:
        import re
        match = re.search(r'ID:\s*(\d+)', result)
        if match:
            character_id = int(match.group(1))
    
    return OperationResponse(
        success=success,
        message=result,
        character_id=character_id,
    )


@router.get("/{project_id}/characters/count")
async def count_project_characters(
    project_id: str = Path(..., description="项目 UUID"),
    role_type: Optional[str] = Query(None, description="角色类型筛选"),
    gender: Optional[str] = Query(None, description="性别筛选"),
):
    """统计项目角色数量"""
    # 设置项目上下文
    if not set_project_context(project_id):
        return {"success": False, "message": f"项目 {project_id} 不存在", "count": 0}
    
    result = db_count_characters.invoke({
        "role_type": role_type,
        "gender": gender,
    })
    
    return {"success": True, "message": result}


@router.get("/characters/{character_id}", response_model=CharacterDetailResponse)
async def get_character_detail(
    character_id: int = Path(..., description="角色 ID"),
):
    """获取角色详情"""
    session = get_db_session()
    try:
        character = session.query(Character).filter(
            Character.id == character_id
        ).first()
        
        if not character:
            return CharacterDetailResponse(
                success=False,
                message=f"未找到 ID 为 {character_id} 的角色",
            )
        
        return CharacterDetailResponse(
            success=True,
            message="查询成功",
            character=character_to_response(character, session),
        )
    finally:
        session.close()


@router.put("/characters/{character_id}", response_model=OperationResponse)
async def update_character(
    character_id: int = Path(..., description="角色 ID"),
    request: UpdateCharacterRequest = ...,
):
    """更新角色信息"""
    result = db_update_character.invoke({
        "character_id": character_id,
        "name": request.name,
        "gender": request.gender,
        "age": request.age,
        "role_type": request.role_type,
        "personality": request.personality,
        "appearance": request.appearance,
        "background": request.background,
        "abilities": request.abilities,
        "prompt": request.prompt,
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
        character_id=character_id if success else None,
    )


@router.delete("/characters/{character_id}", response_model=OperationResponse)
async def delete_character(
    character_id: int = Path(..., description="角色 ID"),
    confirm: bool = Query(True, description="确认删除"),
):
    """删除角色"""
    result = db_delete_character.invoke({
        "character_id": character_id,
        "confirm": confirm,
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
    )


@router.post("/characters/{character_id}/alias", response_model=OperationResponse)
async def add_character_alias(
    character_id: int = Path(..., description="角色 ID"),
    alias: str = Query(..., description="别名"),
):
    """添加角色别名"""
    result = db_add_character_alias.invoke({
        "character_id": character_id,
        "alias": alias,
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
        character_id=character_id if success else None,
    )


@router.put("/characters/{character_id}/voice", response_model=OperationResponse)
async def set_character_voice(
    character_id: int = Path(..., description="角色 ID"),
    voice_id: str = Query("", description="语音 ID"),
    voice_description: str = Query("", description="声音描述"),
    voice_sample_url: str = Query("", description="语音样本 URL"),
):
    """设置角色语音"""
    result = db_set_character_voice.invoke({
        "character_id": character_id,
        "voice_id": voice_id,
        "voice_description": voice_description,
        "voice_sample_url": voice_sample_url,
    })
    
    success = result.startswith("[OK]")
    return OperationResponse(
        success=success,
        message=result,
        character_id=character_id if success else None,
    )


# ========== 带图片上传的角色创建 ==========

class CreateCharacterWithImageResponse(BaseModel):
    """带图片上传的角色创建响应"""
    success: bool
    message: str
    character_id: Optional[int] = None
    image_path: Optional[str] = None
    is_redrawing: bool = False  # 是否正在重绘中


def _get_asset_storage_path(project_id: str, character_id: int) -> FilePath:
    """获取素材存储路径（使用统一路径服务）"""
    return path_service.get_asset_storage_path(
        project_id=project_id,
        owner_type="character",
        owner_id=character_id
    )


@router.post("/{project_id}/characters/with-image", response_model=CreateCharacterWithImageResponse)
async def create_character_with_image(
    project_id: str = Path(..., description="项目 UUID"),
    name: str = Form(..., description="角色名称"),
    use_project_style: bool = Form(False, description="是否使用项目风格重绘"),
    file: UploadFile = File(..., description="角色图片文件"),
):
    """
    创建角色并上传图片
    
    - **name**: 角色名称（必填）
    - **use_project_style**: 是否使用项目风格重绘
      - True: 根据项目风格重绘图片（异步进行）
      - False: 直接使用上传的原图
    - **file**: 角色图片文件
    
    返回：
    - 如果 use_project_style=False，图片立即可用
    - 如果 use_project_style=True，返回 is_redrawing=True，图片将在后台重绘
    """
    # 设置项目上下文
    if not set_project_context(project_id):
        return CreateCharacterWithImageResponse(
            success=False,
            message=f"项目 {project_id} 不存在",
        )
    
    session = get_db_session()
    
    try:
        db_id = get_current_db_id()
        
        # 检查文件类型
        if file.content_type not in ["image/jpeg", "image/png", "image/webp"]:
            return CreateCharacterWithImageResponse(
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
            # 获取项目风格（优先使用 character_style_keywords，其次 style_prompt）
            project_style = style_anchor.character_style_keywords or style_anchor.style_prompt or ""
            
            # 保存到数据库的描述词格式（用于展示）：
            # 风格：xxx
            # 视图：白底人形全身正视设定图
            db_prompt_parts = []
            if project_style:
                db_prompt_parts.append(f"风格：{project_style}")
            db_prompt_parts.append("视图：白底人形全身正视设定图")
            db_prompt = "\n".join(db_prompt_parts)
            
            # 提交任务的 prompt（带引导语）：
            # 帮我参考这张图更改一下图片风格。
            # 风格：xxx
            # 视图：白底人形全身正视设定图
            task_prompt_parts = ["帮我参考这张图更改一下图片风格。"]
            if project_style:
                task_prompt_parts.append(f"风格：{project_style}")
            task_prompt_parts.append("视图：白底人形全身正视设定图")
            task_prompt = "\n".join(task_prompt_parts)
        
        # 创建角色记录
        now = now_datetime()
        character = Character(
            project_id=db_id,
            name=name,
            gender="未知",
            role_type="minor",
            prompt=db_prompt,  # 保存到数据库的描述词（只有风格和视图）
            sort_order=0,
            is_visible=True,
            created_at=now,
            updated_at=now,
        )
        session.add(character)
        session.flush()  # 获取 character.id
        
        character_id = character.id
        
        # 保存上传的图片
        storage_dir = _get_asset_storage_path(project_id, character_id)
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
                owner_type="character",
                owner_id=character_id,
                asset_type="image",
                asset_category="portrait",
                view_type="front",
                file_path=saved_path_str,  # 先存原图路径
                generation_mode="img2img",
                model_id="seedream-4.5",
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
                "entity_type": "character",
                "entity_id": character_id,
                "project_id": project_id,
                "priority": 3,  # 高优先级
                "input_params": json.dumps({
                    "prompt": task_prompt,  # 使用带引导语的 prompt 提交任务
                    "image_urls": [saved_path_str],
                    "model": "seedream-4.5",
                    "size": "2K",
                    "aspect_ratio": "3:4",
                    "save_path": str(storage_dir),
                    "filename_prefix": f"redraw_{asset_id[:8]}",
                    "asset_id": asset_id,  # 用于回写素材状态
                }),
            })
            
            return CreateCharacterWithImageResponse(
                success=True,
                message="角色创建成功，图片正在重绘中",
                character_id=character_id,
                image_path=saved_path_str,
                is_redrawing=True,
            )
        else:
            # 不需要重绘：直接创建 completed 状态的 asset
            asset = ProjectAsset(
                id=asset_id,
                project_id=db_id,
                owner_type="character",
                owner_id=character_id,
                asset_type="image",
                asset_category="portrait",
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
            
            return CreateCharacterWithImageResponse(
                success=True,
                message="角色创建成功",
                character_id=character_id,
                image_path=saved_path_str,
                is_redrawing=False,
            )
    
    except Exception as e:
        session.rollback()
        return CreateCharacterWithImageResponse(
            success=False,
            message=f"创建失败: {str(e)}",
        )
    finally:
        session.close()


# ============ 公共资源库导入/发布 API ============

class ImportFromPublicRequest(BaseModel):
    """从公共库导入请求"""
    public_id: int = Field(..., description="公共库资源 ID")


class PublishToPublicRequest(BaseModel):
    """发布到公共库请求"""
    tags: str = Field("", description="标签（逗号分隔，如：男主,热血,玄幻）")


class PublicLibraryOperationResponse(BaseModel):
    """公共库操作响应"""
    success: bool
    message: str
    new_id: Optional[int] = None  # 导入后的新ID或发布后的公共ID


@router.post("/{project_id}/characters/import-from-public", response_model=PublicLibraryOperationResponse, summary="从公共库导入角色")
async def import_character_from_public(
    project_id: str = Path(..., description="项目 UUID"),
    request: ImportFromPublicRequest = ...,
):
    """
    从公共角色库导入角色到项目
    
    - **project_id**: 项目 UUID
    - **public_id**: 公共库角色 ID
    """
    session = get_db_session()
    
    try:
        # 验证项目
        if not set_project_context(project_id):
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        db_id = get_current_db_id()
        
        # 获取公共角色信息
        pub = session.query(PublicCharacter).filter(
            PublicCharacter.id == request.public_id
        ).first()
        
        if not pub:
            raise HTTPException(status_code=404, detail=f"公共库中未找到ID为 {request.public_id} 的角色")
        
        now = now_datetime()
        
        # 导入到项目
        character = Character(
            project_id=db_id,
            source_public_id=request.public_id,
            name=pub.name,
            gender=pub.gender,
            age=pub.age,
            personality=pub.personality,
            appearance=pub.appearance,
            background=pub.background,
            abilities=pub.abilities,
            prompt=pub.prompt,
            voice_description=pub.voice_description,
            is_visible=True,
            created_at=now,
            updated_at=now
        )
        session.add(character)
        session.flush()  # 获取新角色ID
        
        # 如果公共角色有预览图，复制到项目并创建素材记录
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
                        owner_type="character",
                        owner_id=character.id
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
                    owner_type="character",
                    owner_id=character.id,
                    asset_type="image",
                    view_type="front",
                    asset_category="portrait",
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
        
        return PublicLibraryOperationResponse(
            success=True,
            message=f"已从公共库导入角色 '{pub.name}'",
            new_id=character.id
        )
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=f"导入失败: {str(e)}")
    finally:
        session.close()


@router.post("/{project_id}/characters/{character_id}/publish", response_model=PublicLibraryOperationResponse, summary="发布角色到公共库")
async def publish_character_to_public(
    project_id: str = Path(..., description="项目 UUID"),
    character_id: int = Path(..., description="角色 ID"),
    request: PublishToPublicRequest = ...,
):
    """
    将项目角色发布到公共库
    
    - **project_id**: 项目 UUID
    - **character_id**: 角色 ID
    - **tags**: 标签（逗号分隔）
    """
    session = get_db_session()
    
    try:
        # 验证项目
        if not set_project_context(project_id):
            raise HTTPException(status_code=404, detail=f"项目不存在: {project_id}")
        db_id = get_current_db_id()
        
        # 获取角色信息
        character = session.query(Character).filter(
            Character.id == character_id,
            Character.project_id == db_id
        ).first()
        
        if not character:
            raise HTTPException(status_code=404, detail=f"未找到ID为 {character_id} 的角色")
        
        # 获取角色图片路径（从 ProjectAsset 查找）
        preview_image_path = None
        asset = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'character',
            ProjectAsset.owner_id == character_id,
            ProjectAsset.asset_type == 'image',
            ProjectAsset.view_type == 'front',
            ProjectAsset.status == 'completed',
        ).order_by(ProjectAsset.updated_at.desc()).first()
        
        if asset:
            # 优先使用远程 URL，否则使用本地路径
            preview_image_path = asset.file_url or asset.file_path
        
        # 处理标签
        tags_list = [t.strip() for t in request.tags.split(",") if t.strip()] if request.tags else []
        
        now = now_datetime()
        
        # 创建公共角色
        pub_char = PublicCharacter(
            name=character.name,
            gender=character.gender,
            age=character.age,
            personality=character.personality,
            appearance=character.appearance,
            background=character.background,
            abilities=character.abilities,
            prompt=character.prompt,
            preview_image_path=preview_image_path,  # 复制预览图路径
            voice_description=character.voice_description,
            source_project_id=db_id,
            source_character_id=character_id,
            is_public=True,
            created_at=now,
            updated_at=now
        )
        pub_char.tags = tags_list
        
        session.add(pub_char)
        session.commit()
        
        return PublicLibraryOperationResponse(
            success=True,
            message=f"角色 '{character.name}' 已发布到公共库",
            new_id=pub_char.id
        )
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=f"发布失败: {str(e)}")
    finally:
        session.close()

