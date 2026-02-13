# -*- coding: utf-8 -*-
"""
📚 公共资源库 API

提供公共角色、道具、场景资源的 RESTful API 接口
"""
import json
import os
import uuid
import httpx
import asyncio
from datetime import datetime
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, HTTPException, Query, UploadFile, File
from pydantic import BaseModel, Field

from backend.db_tools.base_tools import (
    get_db_session,
    PublicCharacter,
    PublicProp,
    PublicScene,
    StyleTemplate,
)
router = APIRouter()


# ============ Pydantic 模型 ============

class PublicCharacterItem(BaseModel):
    """公共角色列表项"""
    id: int
    name: str
    gender: Optional[str] = None
    age: Optional[str] = None
    category: Optional[str] = None
    personality: Optional[str] = None
    appearance: Optional[str] = None
    prompt: Optional[str] = None
    preview_image_path: Optional[str] = None
    tags: List[str] = []
    is_builtin: bool = False
    usage_count: int = 0
    created_at: Optional[str] = None


class PublicPropItem(BaseModel):
    """公共道具列表项"""
    id: int
    name: str
    category: Optional[str] = None
    description: Optional[str] = None
    significance: Optional[str] = None
    prompt: Optional[str] = None
    preview_image_path: Optional[str] = None
    tags: List[str] = []
    is_builtin: bool = False
    usage_count: int = 0
    created_at: Optional[str] = None


class PublicSceneItem(BaseModel):
    """公共场景列表项"""
    id: int
    name: str
    category: Optional[str] = None
    location: Optional[str] = None
    time_of_day: Optional[str] = None
    weather: Optional[str] = None
    atmosphere: Optional[str] = None
    description: Optional[str] = None
    prompt: Optional[str] = None
    preview_image_path: Optional[str] = None
    tags: List[str] = []
    is_builtin: bool = False
    usage_count: int = 0
    created_at: Optional[str] = None


class StyleTemplateItem(BaseModel):
    """风格模板列表项"""
    id: int
    name: str
    category: Optional[str] = None
    description: Optional[str] = None
    style_prompt: Optional[str] = None
    preview_image_path: Optional[str] = None
    tags: List[str] = []
    is_builtin: bool = False
    usage_count: int = 0
    created_at: Optional[str] = None


class PublicLibraryStatsResponse(BaseModel):
    """公共资源库统计响应"""
    success: bool
    characters: int
    props: int
    scenes: int
    styles: int
    builtin_characters: int
    builtin_props: int
    builtin_scenes: int
    builtin_styles: int


class CharacterListResponse(BaseModel):
    """角色列表响应"""
    success: bool
    message: str
    total: int
    page: int
    page_size: int
    characters: List[PublicCharacterItem]


class PropListResponse(BaseModel):
    """道具列表响应"""
    success: bool
    message: str
    total: int
    page: int
    page_size: int
    props: List[PublicPropItem]


class SceneListResponse(BaseModel):
    """场景列表响应"""
    success: bool
    message: str
    total: int
    page: int
    page_size: int
    scenes: List[PublicSceneItem]


class StyleListResponse(BaseModel):
    """风格列表响应"""
    success: bool
    message: str
    total: int
    page: int
    page_size: int
    styles: List[StyleTemplateItem]


class ResourceDetailResponse(BaseModel):
    """资源详情响应"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


# ============ 辅助函数 ============

def _parse_tags(tags_json: Optional[str]) -> List[str]:
    """解析标签 JSON"""
    if not tags_json:
        return []
    try:
        return json.loads(tags_json)
    except:
        return []


# ============ API 路由 ============

@router.get("/stats", response_model=PublicLibraryStatsResponse, summary="获取公共资源库统计")
async def get_public_library_stats():
    """
    获取公共资源库的统计信息
    
    返回各类资源的总数和内置资源数量
    """
    session = get_db_session()
    
    try:
        # 统计各类资源数量
        char_count = session.query(PublicCharacter).filter(
            PublicCharacter.is_public == True
        ).count()
        char_builtin = session.query(PublicCharacter).filter(
            PublicCharacter.is_builtin == True
        ).count()
        
        prop_count = session.query(PublicProp).filter(
            PublicProp.is_public == True
        ).count()
        prop_builtin = session.query(PublicProp).filter(
            PublicProp.is_builtin == True
        ).count()
        
        scene_count = session.query(PublicScene).filter(
            PublicScene.is_public == True
        ).count()
        scene_builtin = session.query(PublicScene).filter(
            PublicScene.is_builtin == True
        ).count()
        
        style_count = session.query(StyleTemplate).filter(
            StyleTemplate.is_public == True
        ).count()
        style_builtin = session.query(StyleTemplate).filter(
            StyleTemplate.is_builtin == True
        ).count()
        
        return PublicLibraryStatsResponse(
            success=True,
            characters=char_count,
            props=prop_count,
            scenes=scene_count,
            styles=style_count,
            builtin_characters=char_builtin,
            builtin_props=prop_builtin,
            builtin_scenes=scene_builtin,
            builtin_styles=style_builtin
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============ 角色库 API ============

@router.get("/characters", response_model=CharacterListResponse, summary="获取公共角色列表")
async def list_public_characters(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    search: Optional[str] = Query(None, description="搜索关键词（名称模糊匹配）"),
    category: Optional[str] = Query(None, description="分类筛选 protagonist/supporting/villain"),
    gender: Optional[str] = Query(None, description="性别筛选"),
    tags: Optional[str] = Query(None, description="标签筛选（逗号分隔）"),
    builtin_only: bool = Query(False, description="只显示内置角色"),
):
    """
    获取公共角色列表（分页）
    
    支持按名称搜索、分类筛选、性别筛选、标签筛选
    """
    session = get_db_session()
    
    try:
        query = session.query(PublicCharacter).filter(
            PublicCharacter.is_public == True
        )
        
        if search:
            query = query.filter(PublicCharacter.name.like(f"%{search}%"))
        if category:
            query = query.filter(PublicCharacter.category == category)
        if gender:
            query = query.filter(PublicCharacter.gender == gender)
        if builtin_only:
            query = query.filter(PublicCharacter.is_builtin == True)
        if tags:
            tag_list = [t.strip() for t in tags.split(",") if t.strip()]
            for tag in tag_list:
                query = query.filter(PublicCharacter.tags_json.like(f'%"{tag}"%'))
        
        # 获取总数
        total = query.count()
        
        # 分页
        offset = (page - 1) * page_size
        results = query.order_by(PublicCharacter.usage_count.desc()).offset(offset).limit(page_size).all()
        
        characters = [
            PublicCharacterItem(
                id=char.id,
                name=char.name,
                gender=char.gender,
                age=char.age,
                category=char.category,
                personality=char.personality[:100] + "..." if char.personality and len(char.personality) > 100 else char.personality,
                appearance=char.appearance[:100] + "..." if char.appearance and len(char.appearance) > 100 else char.appearance,
                prompt=char.prompt[:100] + "..." if char.prompt and len(char.prompt) > 100 else char.prompt,
                preview_image_path=char.preview_image_path,
                tags=_parse_tags(char.tags_json)[:5],
                is_builtin=char.is_builtin or False,
                usage_count=char.usage_count or 0,
                created_at=char.created_at.isoformat() if char.created_at else None
            )
            for char in results
        ]
        
        return CharacterListResponse(
            success=True,
            message="获取成功",
            total=total,
            page=page,
            page_size=page_size,
            characters=characters
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.get("/characters/{character_id}", response_model=ResourceDetailResponse, summary="获取公共角色详情")
async def get_public_character(character_id: int):
    """
    获取指定公共角色的详细信息
    """
    session = get_db_session()
    
    try:
        char = session.query(PublicCharacter).filter(
            PublicCharacter.id == character_id
        ).first()
        
        if not char:
            raise HTTPException(status_code=404, detail=f"未找到ID为 {character_id} 的公共角色")
        
        # 解析图片列表
        images = []
        if char.images_json:
            try:
                images = json.loads(char.images_json)
            except:
                pass
        
        return ResourceDetailResponse(
            success=True,
            message="获取成功",
            data={
                "id": char.id,
                "name": char.name,
                "gender": char.gender,
                "age": char.age,
                "category": char.category,
                "personality": char.personality,
                "appearance": char.appearance,
                "background": char.background,
                "abilities": char.abilities,
                "prompt": char.prompt,
                "voice_description": char.voice_description,
                "images": images,
                "preview_image_path": char.preview_image_path,
                "tags": _parse_tags(char.tags_json),
                "is_builtin": char.is_builtin or False,
                "is_public": char.is_public or False,
                "usage_count": char.usage_count or 0,
                "source_project_id": char.source_project_id,
                "source_character_id": char.source_character_id,
                "created_by": char.created_by,
                "created_at": char.created_at.isoformat() if char.created_at else None,
                "updated_at": char.updated_at.isoformat() if char.updated_at else None,
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


class CreateCharacterRequest(BaseModel):
    """创建公共角色请求"""
    name: str = Field(..., description="角色名称")
    gender: Optional[str] = Field(None, description="性别")
    age: Optional[str] = Field(None, description="年龄")
    personality: Optional[str] = Field(None, description="性格特点")
    appearance: Optional[str] = Field(None, description="外貌描述")
    background: Optional[str] = Field(None, description="背景故事")
    abilities: Optional[str] = Field(None, description="能力/技能")
    prompt: Optional[str] = Field(None, description="绘画提示词")
    voice_description: Optional[str] = Field(None, description="声音描述")
    category: Optional[str] = Field(None, description="分类")
    tags: Optional[List[str]] = Field(None, description="标签")


@router.post("/characters", summary="创建公共角色")
async def create_public_character_api(request: CreateCharacterRequest):
    """
    手动创建公共角色
    """
    session = get_db_session()
    try:
        character = PublicCharacter(
            name=request.name,
            gender=request.gender or "",
            age=request.age or "",
            personality=request.personality or "",
            appearance=request.appearance or "",
            background=request.background or "",
            abilities=request.abilities or "",
            prompt=request.prompt or "",
            voice_description=request.voice_description or "",
            category=request.category or "原创",
            tags_json=json.dumps(request.tags or [], ensure_ascii=False),
            is_builtin=False,
            is_public=True,
            usage_count=0,
            created_by="user",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        session.add(character)
        session.commit()
        session.refresh(character)

        # SSE 通知
        from backend.services.notification_service import broadcast_sync
        broadcast_sync("public_character:created", {
            "id": character.id,
            "name": character.name,
        })

        return {
            "success": True,
            "message": f"角色 '{character.name}' 创建成功",
            "character_id": character.id,
        }
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


class UpdateCharacterRequest(BaseModel):
    """更新角色请求"""
    name: Optional[str] = None
    gender: Optional[str] = None
    age: Optional[str] = None
    personality: Optional[str] = None
    appearance: Optional[str] = None
    background: Optional[str] = None
    abilities: Optional[str] = None
    prompt: Optional[str] = None
    voice_description: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None


@router.put("/characters/{character_id}", summary="更新公共角色信息")
async def update_public_character(character_id: int, request: UpdateCharacterRequest):
    """
    更新公共角色信息
    
    只能更新用户创建的角色（is_builtin=False）
    """
    session = get_db_session()
    try:
        character = session.query(PublicCharacter).filter(
            PublicCharacter.id == character_id
        ).first()
        
        if not character:
            raise HTTPException(status_code=404, detail="角色不存在")
        
        # 检查是否为内置角色
        if character.is_builtin:
            raise HTTPException(status_code=403, detail="内置角色不可编辑")
        
        # 更新非空字段
        update_data = request.model_dump(exclude_unset=True)
        
        for field, value in update_data.items():
            if field == "tags" and value is not None:
                character.tags_json = json.dumps(value, ensure_ascii=False)
            elif hasattr(character, field) and value is not None:
                setattr(character, field, value)
        
        character.updated_at = datetime.utcnow()
        session.commit()
        
        return {
            "success": True,
            "message": "角色信息已更新",
            "character_id": character_id,
        }
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.delete("/characters/{character_id}", summary="删除公共角色")
async def delete_public_character(character_id: int):
    """
    删除公共角色
    
    只能删除用户创建的角色（is_builtin=False）
    """
    from backend.db_tools.base_tools import Character
    
    session = get_db_session()
    try:
        character = session.query(PublicCharacter).filter(
            PublicCharacter.id == character_id
        ).first()
        
        if not character:
            raise HTTPException(status_code=404, detail="角色不存在")
        
        # 检查是否为内置角色
        if character.is_builtin:
            raise HTTPException(status_code=403, detail="内置角色不可删除")
        
        # 【重要】在删除公共角色之前，先将所有引用该公共角色的项目角色的 source_public_id 设置为 NULL
        # 这样可以避免因外键约束问题导致项目角色被误删
        session.query(Character).filter(
            Character.source_public_id == character_id
        ).update({"source_public_id": None}, synchronize_session=False)
        
        # 删除预览图文件（如果是本地路径）
        if character.preview_image_path and not character.preview_image_path.startswith("http"):
            local_path = character.preview_image_path.lstrip("/")
            if os.path.exists(local_path):
                try:
                    os.remove(local_path)
                except Exception:
                    pass
        
        session.delete(character)
        session.commit()
        
        return {"success": True, "message": "删除成功"}
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============ 角色图片管理 API ============

class CharacterImageItem(BaseModel):
    """角色图片项"""
    id: str
    file_path: Optional[str] = None
    thumbnail_path: Optional[str] = None
    prompt_used: Optional[str] = None
    model: Optional[str] = None
    is_primary: bool = False
    created_at: Optional[str] = None


class CharacterImagesResponse(BaseModel):
    """角色图片列表响应"""
    success: bool
    character_id: int
    character_name: str
    images: List[CharacterImageItem]
    total: int


class SetPrimaryImageRequest(BaseModel):
    """设置主图请求"""
    image_id: str


class GenerateCharacterImageRequest(BaseModel):
    """生成角色图片请求"""
    custom_prompt: Optional[str] = None
    model: str = "seedream-4.5"
    size: str = "2K"
    aspect_ratio: str = "3:4"


class EditCharacterImageRequest(BaseModel):
    """改图请求（图生图）"""
    source_image_id: str = Field(..., description="源图片 ID")
    edit_prompt: str = Field(..., description="编辑提示词，描述你想要的修改")
    model: str = Field("seedream-4.5", description="模型")
    size: str = Field("2K", description="尺寸")
    aspect_ratio: str = Field("3:4", description="宽高比")
    strength: float = Field(0.6, ge=0.1, le=1.0, description="修改强度 0.1-1.0，越大变化越大")


@router.get("/characters/{character_id}/images", response_model=CharacterImagesResponse, summary="获取角色图片列表")
async def get_character_images(character_id: int):
    """
    获取角色的所有图片（多版本）
    
    返回该角色的全部图片历史，包括主图标记
    """
    session = get_db_session()
    try:
        character = session.query(PublicCharacter).filter(
            PublicCharacter.id == character_id
        ).first()
        
        if not character:
            raise HTTPException(status_code=404, detail="角色不存在")
        
        images = character.images or []
        
        return CharacterImagesResponse(
            success=True,
            character_id=character_id,
            character_name=character.name,
            images=[CharacterImageItem(**img) for img in images],
            total=len(images),
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.post("/characters/{character_id}/images/set-primary", summary="设置主图")
async def set_primary_image(character_id: int, request: SetPrimaryImageRequest):
    """
    设置某张图片为主图
    
    同时更新 preview_image_path 字段
    """
    session = get_db_session()
    try:
        character = session.query(PublicCharacter).filter(
            PublicCharacter.id == character_id
        ).first()
        
        if not character:
            raise HTTPException(status_code=404, detail="角色不存在")
        
        images = character.images or []
        target_image = None
        
        for img in images:
            if img.get("id") == request.image_id:
                img["is_primary"] = True
                target_image = img
            else:
                img["is_primary"] = False
        
        if not target_image:
            raise HTTPException(status_code=404, detail="图片不存在")
        
        character.images = images
        character.preview_image_path = target_image.get("file_path")
        character.updated_at = datetime.utcnow()
        session.commit()
        
        return {
            "success": True,
            "message": "已设置为主图",
            "image_id": request.image_id,
            "preview_image_path": character.preview_image_path,
        }
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.delete("/characters/{character_id}/images/{image_id}", summary="删除角色图片")
async def delete_character_image(character_id: int, image_id: str):
    """
    删除角色的某张图片
    
    如果删除的是主图，会自动将最新的一张设为主图
    """
    session = get_db_session()
    try:
        character = session.query(PublicCharacter).filter(
            PublicCharacter.id == character_id
        ).first()
        
        if not character:
            raise HTTPException(status_code=404, detail="角色不存在")
        
        images = character.images or []
        target_image = None
        new_images = []
        
        for img in images:
            if img.get("id") == image_id:
                target_image = img
            else:
                new_images.append(img)
        
        if not target_image:
            raise HTTPException(status_code=404, detail="图片不存在")
        
        # 删除本地文件
        file_path = target_image.get("file_path")
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass
        
        # 删除缩略图
        thumbnail_path = target_image.get("thumbnail_path")
        if thumbnail_path and os.path.exists(thumbnail_path):
            try:
                os.remove(thumbnail_path)
            except Exception:
                pass
        
        # 如果删除的是主图，设置新的主图
        was_primary = target_image.get("is_primary", False)
        if was_primary and new_images:
            new_images[0]["is_primary"] = True
            character.preview_image_path = new_images[0].get("file_path")
        elif not new_images:
            character.preview_image_path = None
        
        character.images = new_images
        character.updated_at = datetime.utcnow()
        session.commit()
        
        return {
            "success": True,
            "message": "图片已删除",
            "remaining_images": len(new_images),
            "new_primary_id": new_images[0].get("id") if was_primary and new_images else None,
        }
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.post("/characters/{character_id}/generate-image", summary="生成角色预览图（异步）")
async def generate_character_image(character_id: int, request: GenerateCharacterImageRequest):
    """
    为角色生成预览图（异步队列模式）
    
    立即返回 task_id，任务在后台执行。完成后通过 SSE 事件通知前端。
    """
    from backend.db_tools.queue_tools import create_task
    from backend.services.notification_service import broadcast_sync
    from backend.services.message_registry import SSEEvents
    from backend.services.path_service import get_output_root
    import json
    
    session = get_db_session()
    try:
        character = session.query(PublicCharacter).filter(
            PublicCharacter.id == character_id
        ).first()
        
        if not character:
            raise HTTPException(status_code=404, detail="角色不存在")
        
        # 构建提示词
        if request.custom_prompt:
            prompt = request.custom_prompt
        elif character.prompt:
            prompt = character.prompt
        elif character.appearance:
            prompt = f"character portrait, {character.appearance}, high quality, detailed"
        else:
            raise HTTPException(status_code=400, detail="角色没有 prompt 或外貌描述，无法生成图片")
        
        # 构建存储路径
        output_root = get_output_root()
        storage_path = str(output_root / "public_library" / "characters" / str(character_id))
        
        # 创建任务入队
        input_params = {
            "prompt": prompt,
            "model": request.model,
            "size": request.size,
            "aspect_ratio": request.aspect_ratio,
            "save_path": storage_path,
            "filename_prefix": "preview",
            # 公共角色专用字段
            "character_name": character.name,
        }
        
        result_str = create_task.invoke({
            "task_type": "image",
            "task_subtype": "txt2img",
            "entity_type": "public_character",
            "entity_id": character_id,
            "priority": 3,  # 较高优先级
            "input_params": json.dumps(input_params, ensure_ascii=False),
        })
        
        result = json.loads(result_str)
        
        if not result.get("success"):
            raise HTTPException(status_code=500, detail=result.get("error", "创建任务失败"))
        
        task_id = result["task_id"]
        
        # 发送"生成中"通知
        broadcast_sync(
            SSEEvents.PUBLIC_CHARACTER_IMAGE_GENERATING,
            {
                "id": character_id,
                "task_id": task_id,
                "message": f"正在为「{character.name}」生成预览图...",
            }
        )
        
        return {
            "success": True,
            "message": f"已提交生成任务",
            "character_id": character_id,
            "task_id": task_id,
            "status": "pending",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.post("/characters/{character_id}/edit-image", summary="改图（图生图，异步）")
async def edit_character_image(character_id: int, request: EditCharacterImageRequest):
    """
    基于已有图片进行改图（图生图，异步队列模式）
    
    立即返回 task_id，任务在后台执行。完成后通过 SSE 事件通知前端。
    """
    from backend.db_tools.queue_tools import create_task
    from backend.services.notification_service import broadcast_sync
    from backend.services.message_registry import SSEEvents
    from backend.services.path_service import get_output_root
    import json
    
    session = get_db_session()
    try:
        character = session.query(PublicCharacter).filter(
            PublicCharacter.id == character_id
        ).first()
        
        if not character:
            raise HTTPException(status_code=404, detail="角色不存在")
        
        # 查找源图片
        images = character.images or []
        source_image = None
        for img in images:
            if img.get("id") == request.source_image_id:
                source_image = img
                break
        
        if not source_image:
            raise HTTPException(status_code=404, detail="源图片不存在")
        
        source_path = source_image.get("file_path")
        if not source_path:
            raise HTTPException(status_code=400, detail="源图片路径无效")
        
        # 构建存储路径
        output_root = get_output_root()
        storage_path = str(output_root / "public_library" / "characters" / str(character_id))
        
        # 创建任务入队
        input_params = {
            "prompt": request.edit_prompt,
            "model": request.model,
            "size": request.size,
            "aspect_ratio": request.aspect_ratio,
            "image_urls": [source_path],  # 图生图的输入图片
            "strength": request.strength,
            "save_path": storage_path,
            "filename_prefix": "edited",
            # 公共角色专用字段
            "character_name": character.name,
            "source_image_id": request.source_image_id,
        }
        
        result_str = create_task.invoke({
            "task_type": "image",
            "task_subtype": "img2img",
            "entity_type": "public_character",
            "entity_id": character_id,
            "priority": 3,  # 较高优先级
            "input_params": json.dumps(input_params, ensure_ascii=False),
        })
        
        result = json.loads(result_str)
        
        if not result.get("success"):
            raise HTTPException(status_code=500, detail=result.get("error", "创建任务失败"))
        
        task_id = result["task_id"]
        
        # 发送"生成中"通知
        broadcast_sync(
            SSEEvents.PUBLIC_CHARACTER_IMAGE_GENERATING,
            {
                "id": character_id,
                "task_id": task_id,
                "message": f"正在为「{character.name}」进行改图...",
            }
        )
        
        return {
            "success": True,
            "message": f"已提交改图任务",
            "character_id": character_id,
            "task_id": task_id,
            "source_image_id": request.source_image_id,
            "status": "pending",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============ 道具库 API ============


class CreatePropRequest(BaseModel):
    """创建公共道具请求"""
    name: str = Field(..., description="道具名称")
    category: Optional[str] = Field(None, description="分类 weapon/tool/artifact/vehicle/other")
    description: Optional[str] = Field(None, description="描述")
    significance: Optional[str] = Field(None, description="重要性说明")
    prompt: Optional[str] = Field(None, description="绘画提示词")
    tags: Optional[List[str]] = Field(None, description="标签")


@router.post("/props", summary="创建公共道具")
async def create_public_prop_api(request: CreatePropRequest):
    """
    手动创建公共道具
    """
    session = get_db_session()
    try:
        prop = PublicProp(
            name=request.name,
            category=request.category or "other",
            description=request.description or "",
            significance=request.significance or "",
            prompt=request.prompt or "",
            tags_json=json.dumps(request.tags or [], ensure_ascii=False),
            is_builtin=False,
            is_public=True,
            usage_count=0,
            created_by="user",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        session.add(prop)
        session.commit()
        session.refresh(prop)

        return {
            "success": True,
            "message": f"道具 '{prop.name}' 创建成功",
            "prop_id": prop.id,
        }
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.get("/props", response_model=PropListResponse, summary="获取公共道具列表")
async def list_public_props(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    search: Optional[str] = Query(None, description="搜索关键词（名称模糊匹配）"),
    category: Optional[str] = Query(None, description="分类筛选 weapon/tool/artifact/vehicle"),
    tags: Optional[str] = Query(None, description="标签筛选（逗号分隔）"),
    builtin_only: bool = Query(False, description="只显示内置道具"),
):
    """
    获取公共道具列表（分页）
    
    支持按名称搜索、分类筛选、标签筛选
    """
    session = get_db_session()
    
    try:
        query = session.query(PublicProp).filter(
            PublicProp.is_public == True
        )
        
        if search:
            query = query.filter(PublicProp.name.like(f"%{search}%"))
        if category:
            query = query.filter(PublicProp.category == category)
        if builtin_only:
            query = query.filter(PublicProp.is_builtin == True)
        if tags:
            tag_list = [t.strip() for t in tags.split(",") if t.strip()]
            for tag in tag_list:
                query = query.filter(PublicProp.tags_json.like(f'%"{tag}"%'))
        
        # 获取总数
        total = query.count()
        
        # 分页
        offset = (page - 1) * page_size
        results = query.order_by(PublicProp.usage_count.desc()).offset(offset).limit(page_size).all()
        
        props = [
            PublicPropItem(
                id=prop.id,
                name=prop.name,
                category=prop.category,
                description=prop.description[:100] + "..." if prop.description and len(prop.description) > 100 else prop.description,
                significance=prop.significance,
                prompt=prop.prompt[:100] + "..." if prop.prompt and len(prop.prompt) > 100 else prop.prompt,
                preview_image_path=prop.preview_image_path,
                tags=_parse_tags(prop.tags_json)[:5],
                is_builtin=prop.is_builtin or False,
                usage_count=prop.usage_count or 0,
                created_at=prop.created_at.isoformat() if prop.created_at else None
            )
            for prop in results
        ]
        
        return PropListResponse(
            success=True,
            message="获取成功",
            total=total,
            page=page,
            page_size=page_size,
            props=props
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.get("/props/{prop_id}", response_model=ResourceDetailResponse, summary="获取公共道具详情")
async def get_public_prop(prop_id: int):
    """
    获取指定公共道具的详细信息
    """
    session = get_db_session()
    
    try:
        prop = session.query(PublicProp).filter(
            PublicProp.id == prop_id
        ).first()
        
        if not prop:
            raise HTTPException(status_code=404, detail=f"未找到ID为 {prop_id} 的公共道具")
        
        # 解析图片列表
        images = []
        if prop.images_json:
            try:
                images = json.loads(prop.images_json)
            except:
                pass
        
        return ResourceDetailResponse(
            success=True,
            message="获取成功",
            data={
                "id": prop.id,
                "name": prop.name,
                "category": prop.category,
                "description": prop.description,
                "significance": prop.significance,
                "prompt": prop.prompt,
                "images": images,
                "preview_image_path": prop.preview_image_path,
                "tags": _parse_tags(prop.tags_json),
                "is_builtin": prop.is_builtin or False,
                "is_public": prop.is_public or False,
                "usage_count": prop.usage_count or 0,
                "source_project_id": prop.source_project_id,
                "source_prop_id": prop.source_prop_id,
                "created_by": prop.created_by,
                "created_at": prop.created_at.isoformat() if prop.created_at else None,
                "updated_at": prop.updated_at.isoformat() if prop.updated_at else None,
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.delete("/props/{prop_id}", summary="删除公共道具")
async def delete_public_prop(prop_id: int):
    """
    删除公共道具
    
    只能删除用户创建的道具（is_builtin=False）
    删除公共道具不会影响已导入到项目中的道具
    """
    from backend.db_tools.base_tools import Prop
    
    session = get_db_session()
    try:
        prop = session.query(PublicProp).filter(
            PublicProp.id == prop_id
        ).first()
        
        if not prop:
            raise HTTPException(status_code=404, detail="道具不存在")
        
        # 检查是否为内置道具
        if prop.is_builtin:
            raise HTTPException(status_code=403, detail="内置道具不可删除")
        
        # 【重要】在删除公共道具之前，先将所有引用该公共道具的项目道具的 source_public_id 设置为 NULL
        # 这样可以避免因外键约束问题导致项目道具被误删
        session.query(Prop).filter(
            Prop.source_public_id == prop_id
        ).update({"source_public_id": None}, synchronize_session=False)
        
        # 删除预览图文件（如果是本地路径）
        if prop.preview_image_path and not prop.preview_image_path.startswith("http"):
            local_path = prop.preview_image_path.lstrip("/")
            if os.path.exists(local_path):
                try:
                    os.remove(local_path)
                except Exception:
                    pass
        
        session.delete(prop)
        session.commit()
        
        return {"success": True, "message": "删除成功"}
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


class GeneratePropImageRequest(BaseModel):
    """生成道具图片请求"""
    custom_prompt: Optional[str] = None
    model: str = "seedream-4.5"
    size: str = "2K"
    aspect_ratio: str = "1:1"


@router.post("/props/{prop_id}/generate-image", summary="生成道具预览图（异步）")
async def generate_prop_image(prop_id: int, request: GeneratePropImageRequest):
    """为道具生成预览图（异步队列模式）"""
    from backend.db_tools.queue_tools import create_task
    from backend.services.notification_service import broadcast_sync
    from backend.services.message_registry import SSEEvents
    from backend.services.path_service import get_output_root
    
    session = get_db_session()
    try:
        prop = session.query(PublicProp).filter(PublicProp.id == prop_id).first()
        if not prop:
            raise HTTPException(status_code=404, detail="道具不存在")
        
        if request.custom_prompt:
            prompt = request.custom_prompt
        elif prop.prompt:
            prompt = prop.prompt
        elif prop.description:
            prompt = f"物品道具特写，{prop.description}，纯色背景，高质量，细节精致"
        else:
            raise HTTPException(status_code=400, detail="道具没有 prompt 或描述，无法生成图片")
        
        output_root = get_output_root()
        storage_path = str(output_root / "public_library" / "props" / str(prop_id))
        
        input_params = {
            "prompt": prompt,
            "model": request.model,
            "size": request.size,
            "aspect_ratio": request.aspect_ratio,
            "save_path": storage_path,
            "filename_prefix": "preview",
            "character_name": prop.name,  # 复用字段做实体名
        }
        
        result_str = create_task.invoke({
            "task_type": "image",
            "task_subtype": "txt2img",
            "entity_type": "public_prop",
            "entity_id": prop_id,
            "priority": 3,
            "input_params": json.dumps(input_params, ensure_ascii=False),
        })
        
        result = json.loads(result_str)
        if not result.get("success"):
            raise HTTPException(status_code=500, detail=result.get("error", "创建任务失败"))
        
        task_id = result["task_id"]
        broadcast_sync(SSEEvents.PUBLIC_PROP_IMAGE_GENERATING, {"id": prop_id, "task_id": task_id, "message": f"正在为「{prop.name}」生成预览图..."})
        
        return {"success": True, "message": "已提交生成任务", "prop_id": prop_id, "task_id": task_id, "status": "pending"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============ 道具图片管理 API ============


@router.get("/props/{prop_id}/images", summary="获取道具图片列表")
async def get_prop_images(prop_id: int):
    """获取道具的所有图片（多版本）"""
    session = get_db_session()
    try:
        prop = session.query(PublicProp).filter(PublicProp.id == prop_id).first()
        if not prop:
            raise HTTPException(status_code=404, detail="道具不存在")
        
        images = prop.images or []
        return {
            "success": True,
            "entity_id": prop_id,
            "entity_name": prop.name,
            "images": images,
            "total": len(images),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.post("/props/{prop_id}/images/set-primary", summary="设置道具主图")
async def set_prop_primary_image(prop_id: int, request: SetPrimaryImageRequest):
    """设置某张图片为道具主图，同时更新 preview_image_path"""
    session = get_db_session()
    try:
        prop = session.query(PublicProp).filter(PublicProp.id == prop_id).first()
        if not prop:
            raise HTTPException(status_code=404, detail="道具不存在")
        
        images = prop.images or []
        target_image = None
        
        for img in images:
            if img.get("id") == request.image_id:
                img["is_primary"] = True
                target_image = img
            else:
                img["is_primary"] = False
        
        if not target_image:
            raise HTTPException(status_code=404, detail="图片不存在")
        
        prop.images = images
        prop.preview_image_path = target_image.get("file_path")
        prop.updated_at = datetime.utcnow()
        session.commit()
        
        return {
            "success": True,
            "message": "已设置为主图",
            "image_id": request.image_id,
            "preview_image_path": prop.preview_image_path,
        }
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============ 场景库 API ============


class CreateSceneRequest(BaseModel):
    """创建公共场景请求"""
    name: str = Field(..., description="场景名称")
    category: Optional[str] = Field(None, description="分类 indoor/outdoor/urban/nature/fantasy")
    location: Optional[str] = Field(None, description="地点描述")
    time_of_day: Optional[str] = Field(None, description="时段 day/night/dawn/dusk")
    weather: Optional[str] = Field(None, description="天气 sunny/rainy/snowy/cloudy")
    atmosphere: Optional[str] = Field(None, description="氛围描述")
    description: Optional[str] = Field(None, description="详细描述")
    prompt: Optional[str] = Field(None, description="绘画提示词")
    tags: Optional[List[str]] = Field(None, description="标签")


@router.post("/scenes", summary="创建公共场景")
async def create_public_scene_api(request: CreateSceneRequest):
    """
    手动创建公共场景
    """
    session = get_db_session()
    try:
        scene = PublicScene(
            name=request.name,
            category=request.category or "other",
            location=request.location or "",
            time_of_day=request.time_of_day or "",
            weather=request.weather or "",
            atmosphere=request.atmosphere or "",
            description=request.description or "",
            prompt=request.prompt or "",
            tags_json=json.dumps(request.tags or [], ensure_ascii=False),
            is_builtin=False,
            is_public=True,
            usage_count=0,
            created_by="user",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        session.add(scene)
        session.commit()
        session.refresh(scene)

        return {
            "success": True,
            "message": f"场景 '{scene.name}' 创建成功",
            "scene_id": scene.id,
        }
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.get("/scenes", response_model=SceneListResponse, summary="获取公共场景列表")
async def list_public_scenes(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    search: Optional[str] = Query(None, description="搜索关键词（名称模糊匹配）"),
    category: Optional[str] = Query(None, description="分类筛选 indoor/outdoor/urban/nature/fantasy"),
    time_of_day: Optional[str] = Query(None, description="时段筛选 day/night/dawn/dusk"),
    weather: Optional[str] = Query(None, description="天气筛选 sunny/rainy/snowy"),
    tags: Optional[str] = Query(None, description="标签筛选（逗号分隔）"),
    builtin_only: bool = Query(False, description="只显示内置场景"),
):
    """
    获取公共场景列表（分页）
    
    支持按名称搜索、分类筛选、时段筛选、天气筛选、标签筛选
    """
    session = get_db_session()
    
    try:
        query = session.query(PublicScene).filter(
            PublicScene.is_public == True
        )
        
        if search:
            query = query.filter(PublicScene.name.like(f"%{search}%"))
        if category:
            query = query.filter(PublicScene.category == category)
        if time_of_day:
            query = query.filter(PublicScene.time_of_day == time_of_day)
        if weather:
            query = query.filter(PublicScene.weather == weather)
        if builtin_only:
            query = query.filter(PublicScene.is_builtin == True)
        if tags:
            tag_list = [t.strip() for t in tags.split(",") if t.strip()]
            for tag in tag_list:
                query = query.filter(PublicScene.tags_json.like(f'%"{tag}"%'))
        
        # 获取总数
        total = query.count()
        
        # 分页
        offset = (page - 1) * page_size
        results = query.order_by(PublicScene.usage_count.desc()).offset(offset).limit(page_size).all()
        
        scenes = [
            PublicSceneItem(
                id=scene.id,
                name=scene.name,
                category=scene.category,
                location=scene.location[:50] + "..." if scene.location and len(scene.location) > 50 else scene.location,
                time_of_day=scene.time_of_day,
                weather=scene.weather,
                atmosphere=scene.atmosphere,
                description=scene.description[:100] + "..." if scene.description and len(scene.description) > 100 else scene.description,
                prompt=scene.prompt[:100] + "..." if scene.prompt and len(scene.prompt) > 100 else scene.prompt,
                preview_image_path=scene.preview_image_path,
                tags=_parse_tags(scene.tags_json)[:5],
                is_builtin=scene.is_builtin or False,
                usage_count=scene.usage_count or 0,
                created_at=scene.created_at.isoformat() if scene.created_at else None
            )
            for scene in results
        ]
        
        return SceneListResponse(
            success=True,
            message="获取成功",
            total=total,
            page=page,
            page_size=page_size,
            scenes=scenes
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.get("/scenes/{scene_id}", response_model=ResourceDetailResponse, summary="获取公共场景详情")
async def get_public_scene(scene_id: int):
    """
    获取指定公共场景的详细信息
    """
    session = get_db_session()
    
    try:
        scene = session.query(PublicScene).filter(
            PublicScene.id == scene_id
        ).first()
        
        if not scene:
            raise HTTPException(status_code=404, detail=f"未找到ID为 {scene_id} 的公共场景")
        
        # 解析图片列表
        images = []
        if scene.images_json:
            try:
                images = json.loads(scene.images_json)
            except:
                pass
        
        return ResourceDetailResponse(
            success=True,
            message="获取成功",
            data={
                "id": scene.id,
                "name": scene.name,
                "category": scene.category,
                "location": scene.location,
                "time_of_day": scene.time_of_day,
                "weather": scene.weather,
                "atmosphere": scene.atmosphere,
                "description": scene.description,
                "prompt": scene.prompt,
                "images": images,
                "preview_image_path": scene.preview_image_path,
                "tags": _parse_tags(scene.tags_json),
                "is_builtin": scene.is_builtin or False,
                "is_public": scene.is_public or False,
                "usage_count": scene.usage_count or 0,
                "source_project_id": scene.source_project_id,
                "source_scene_id": scene.source_scene_id,
                "created_by": scene.created_by,
                "created_at": scene.created_at.isoformat() if scene.created_at else None,
                "updated_at": scene.updated_at.isoformat() if scene.updated_at else None,
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.delete("/scenes/{scene_id}", summary="删除公共场景")
async def delete_public_scene(scene_id: int):
    """
    删除公共场景
    
    只能删除用户创建的场景（is_builtin=False）
    删除公共场景不会影响已导入到项目中的场景
    """
    from backend.db_tools.base_tools import Scene
    
    session = get_db_session()
    try:
        scene = session.query(PublicScene).filter(
            PublicScene.id == scene_id
        ).first()
        
        if not scene:
            raise HTTPException(status_code=404, detail="场景不存在")
        
        # 检查是否为内置场景
        if scene.is_builtin:
            raise HTTPException(status_code=403, detail="内置场景不可删除")
        
        # 【重要】在删除公共场景之前，先将所有引用该公共场景的项目场景的 source_public_id 设置为 NULL
        # 这样可以避免因外键约束问题导致项目场景被误删
        session.query(Scene).filter(
            Scene.source_public_id == scene_id
        ).update({"source_public_id": None}, synchronize_session=False)
        
        # 删除预览图文件（如果是本地路径）
        if scene.preview_image_path and not scene.preview_image_path.startswith("http"):
            local_path = scene.preview_image_path.lstrip("/")
            if os.path.exists(local_path):
                try:
                    os.remove(local_path)
                except Exception:
                    pass
        
        session.delete(scene)
        session.commit()
        
        return {"success": True, "message": "删除成功"}
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


class GenerateSceneImageRequest(BaseModel):
    """生成场景图片请求"""
    custom_prompt: Optional[str] = None
    model: str = "seedream-4.5"
    size: str = "2K"
    aspect_ratio: str = "16:9"


@router.post("/scenes/{scene_id}/generate-image", summary="生成场景预览图（异步）")
async def generate_scene_image(scene_id: int, request: GenerateSceneImageRequest):
    """为场景生成预览图（异步队列模式）"""
    from backend.db_tools.queue_tools import create_task
    from backend.services.notification_service import broadcast_sync
    from backend.services.message_registry import SSEEvents
    from backend.services.path_service import get_output_root
    
    session = get_db_session()
    try:
        scene = session.query(PublicScene).filter(PublicScene.id == scene_id).first()
        if not scene:
            raise HTTPException(status_code=404, detail="场景不存在")
        
        if request.custom_prompt:
            prompt = request.custom_prompt
        elif scene.prompt:
            prompt = scene.prompt
        elif scene.description:
            time_desc = f"，{scene.time_of_day}" if scene.time_of_day else ""
            weather_desc = f"，{scene.weather}" if scene.weather else ""
            atm_desc = f"，{scene.atmosphere}" if scene.atmosphere else ""
            prompt = f"场景背景，{scene.description}{time_desc}{weather_desc}{atm_desc}，无人物，高质量，细节精致"
        elif scene.location:
            prompt = f"场景背景，{scene.location}，无人物，高质量，细节精致"
        else:
            raise HTTPException(status_code=400, detail="场景没有 prompt 或描述，无法生成图片")
        
        output_root = get_output_root()
        storage_path = str(output_root / "public_library" / "scenes" / str(scene_id))
        
        input_params = {
            "prompt": prompt,
            "model": request.model,
            "size": request.size,
            "aspect_ratio": request.aspect_ratio,
            "save_path": storage_path,
            "filename_prefix": "preview",
            "character_name": scene.name,
        }
        
        result_str = create_task.invoke({
            "task_type": "image",
            "task_subtype": "txt2img",
            "entity_type": "public_scene",
            "entity_id": scene_id,
            "priority": 3,
            "input_params": json.dumps(input_params, ensure_ascii=False),
        })
        
        result = json.loads(result_str)
        if not result.get("success"):
            raise HTTPException(status_code=500, detail=result.get("error", "创建任务失败"))
        
        task_id = result["task_id"]
        broadcast_sync(SSEEvents.PUBLIC_SCENE_IMAGE_GENERATING, {"id": scene_id, "task_id": task_id, "message": f"正在为「{scene.name}」生成预览图..."})
        
        return {"success": True, "message": "已提交生成任务", "scene_id": scene_id, "task_id": task_id, "status": "pending"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============ 场景图片管理 API ============


@router.get("/scenes/{scene_id}/images", summary="获取场景图片列表")
async def get_scene_images(scene_id: int):
    """获取场景的所有图片（多版本）"""
    session = get_db_session()
    try:
        scene = session.query(PublicScene).filter(PublicScene.id == scene_id).first()
        if not scene:
            raise HTTPException(status_code=404, detail="场景不存在")
        
        images = scene.images or []
        return {
            "success": True,
            "entity_id": scene_id,
            "entity_name": scene.name,
            "images": images,
            "total": len(images),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.post("/scenes/{scene_id}/images/set-primary", summary="设置场景主图")
async def set_scene_primary_image(scene_id: int, request: SetPrimaryImageRequest):
    """设置某张图片为场景主图，同时更新 preview_image_path"""
    session = get_db_session()
    try:
        scene = session.query(PublicScene).filter(PublicScene.id == scene_id).first()
        if not scene:
            raise HTTPException(status_code=404, detail="场景不存在")
        
        images = scene.images or []
        target_image = None
        
        for img in images:
            if img.get("id") == request.image_id:
                img["is_primary"] = True
                target_image = img
            else:
                img["is_primary"] = False
        
        if not target_image:
            raise HTTPException(status_code=404, detail="图片不存在")
        
        scene.images = images
        scene.preview_image_path = target_image.get("file_path")
        scene.updated_at = datetime.utcnow()
        session.commit()
        
        return {
            "success": True,
            "message": "已设置为主图",
            "image_id": request.image_id,
            "preview_image_path": scene.preview_image_path,
        }
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============ 风格模板库 API ============

@router.get("/styles", response_model=StyleListResponse, summary="获取公共风格模板列表")
async def list_public_styles(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    search: Optional[str] = Query(None, description="搜索关键词（名称模糊匹配）"),
    category: Optional[str] = Query(None, description="分类筛选 anime/realistic/comic/watercolor/3d/pixel/sketch"),
    tags: Optional[str] = Query(None, description="标签筛选（逗号分隔）"),
    builtin_only: bool = Query(False, description="只显示内置风格"),
):
    """
    获取公共风格模板列表（分页）
    
    支持按名称搜索、分类筛选、标签筛选
    """
    session = get_db_session()
    
    try:
        query = session.query(StyleTemplate).filter(
            StyleTemplate.is_public == True
        )
        
        if search:
            query = query.filter(StyleTemplate.name.like(f"%{search}%"))
        if category:
            query = query.filter(StyleTemplate.category == category)
        if builtin_only:
            query = query.filter(StyleTemplate.is_builtin == True)
        if tags:
            tag_list = [t.strip() for t in tags.split(",") if t.strip()]
            for tag in tag_list:
                query = query.filter(StyleTemplate.tags_json.like(f'%"{tag}"%'))
        
        # 获取总数
        total = query.count()
        
        # 分页
        offset = (page - 1) * page_size
        results = query.order_by(StyleTemplate.usage_count.desc()).offset(offset).limit(page_size).all()
        
        styles = [
            StyleTemplateItem(
                id=style.id,
                name=style.name,
                category=style.category,
                description=style.description[:100] + "..." if style.description and len(style.description) > 100 else style.description,
                style_prompt=style.style_prompt[:100] + "..." if style.style_prompt and len(style.style_prompt) > 100 else style.style_prompt,
                preview_image_path=style.preview_image_path,
                tags=_parse_tags(style.tags_json)[:5],
                is_builtin=style.is_builtin or False,
                usage_count=style.usage_count or 0,
                created_at=style.created_at.isoformat() if style.created_at else None
            )
            for style in results
        ]
        
        return StyleListResponse(
            success=True,
            message="获取成功",
            total=total,
            page=page,
            page_size=page_size,
            styles=styles
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.get("/styles/{style_id}", response_model=ResourceDetailResponse, summary="获取公共风格模板详情")
async def get_public_style(style_id: int):
    """
    获取指定公共风格模板的详细信息
    """
    session = get_db_session()
    
    try:
        style = session.query(StyleTemplate).filter(
            StyleTemplate.id == style_id
        ).first()
        
        if not style:
            raise HTTPException(status_code=404, detail=f"未找到ID为 {style_id} 的公共风格模板")
        
        # 解析参考图片列表
        reference_images = []
        if style.reference_images_json:
            try:
                reference_images = json.loads(style.reference_images_json)
            except:
                pass
        
        # 解析色彩方案
        color_palette = None
        if style.color_palette_json:
            try:
                color_palette = json.loads(style.color_palette_json)
            except:
                pass
        
        return ResourceDetailResponse(
            success=True,
            message="获取成功",
            data={
                "id": style.id,
                "name": style.name,
                "category": style.category,
                "description": style.description,
                "style_prompt": style.style_prompt,
                "negative_prompt": style.negative_prompt,
                "reference_images": reference_images,
                "preview_image_path": style.preview_image_path,
                "color_palette": color_palette,
                "lighting_style": style.lighting_style,
                "tags": _parse_tags(style.tags_json),
                "is_builtin": style.is_builtin or False,
                "is_public": style.is_public or False,
                "usage_count": style.usage_count or 0,
                "created_by": style.created_by,
                "created_at": style.created_at.isoformat() if style.created_at else None,
                "updated_at": style.updated_at.isoformat() if style.updated_at else None,
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============ 热门资源 API ============

@router.get("/popular/{resource_type}", summary="获取热门资源")
async def get_popular_resources(
    resource_type: str,
    limit: int = Query(10, ge=1, le=50, description="返回数量限制")
):
    """
    获取热门资源（按使用次数排序）
    
    - **resource_type**: 资源类型 (characters/props/scenes/styles)
    - **limit**: 返回数量限制
    """
    session = get_db_session()
    
    try:
        if resource_type == "characters":
            results = session.query(PublicCharacter).filter(
                PublicCharacter.is_public == True
            ).order_by(PublicCharacter.usage_count.desc()).limit(limit).all()
            
            items = [
                {
                    "id": char.id,
                    "name": char.name,
                    "category": char.category,
                    "preview_image_path": char.preview_image_path,
                    "usage_count": char.usage_count or 0,
                    "is_builtin": char.is_builtin or False,
                }
                for char in results
            ]
            
        elif resource_type == "props":
            results = session.query(PublicProp).filter(
                PublicProp.is_public == True
            ).order_by(PublicProp.usage_count.desc()).limit(limit).all()
            
            items = [
                {
                    "id": prop.id,
                    "name": prop.name,
                    "category": prop.category,
                    "preview_image_path": prop.preview_image_path,
                    "usage_count": prop.usage_count or 0,
                    "is_builtin": prop.is_builtin or False,
                }
                for prop in results
            ]
            
        elif resource_type == "scenes":
            results = session.query(PublicScene).filter(
                PublicScene.is_public == True
            ).order_by(PublicScene.usage_count.desc()).limit(limit).all()
            
            items = [
                {
                    "id": scene.id,
                    "name": scene.name,
                    "category": scene.category,
                    "preview_image_path": scene.preview_image_path,
                    "usage_count": scene.usage_count or 0,
                    "is_builtin": scene.is_builtin or False,
                }
                for scene in results
            ]
            
        elif resource_type == "styles":
            results = session.query(StyleTemplate).filter(
                StyleTemplate.is_public == True
            ).order_by(StyleTemplate.usage_count.desc()).limit(limit).all()
            
            items = [
                {
                    "id": style.id,
                    "name": style.name,
                    "category": style.category,
                    "preview_image_path": style.preview_image_path,
                    "usage_count": style.usage_count or 0,
                    "is_builtin": style.is_builtin or False,
                }
                for style in results
            ]
            
        else:
            raise HTTPException(
                status_code=400, 
                detail="resource_type 必须是 characters/props/scenes/styles"
            )
        
        return {
            "success": True,
            "message": "获取成功",
            "resource_type": resource_type,
            "total": len(items),
            "items": items
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


# ============ AI 辅助创建 API ============


class AIAssistRequest(BaseModel):
    """AI 辅助创建请求"""
    resource_type: str = Field(..., description="资源类型: character / prop / scene")
    user_input: str = Field(..., description="用户描述")


@router.post("/ai-assist", summary="AI 辅助生成资源字段")
async def ai_assist_generate(request: AIAssistRequest):
    """
    根据用户的自然语言描述，使用 LLM 生成结构化字段。
    """
    from core.config.api_config import get_api_key, get_api_base_url
    from backend.services.settings_service import get_llm_model

    prompts = {
        "character": """你是一个角色设计助手。根据用户描述，生成角色的结构化信息。
返回严格的 JSON 格式（不含 markdown 标记），字段如下：
{
  "name": "角色名称",
  "gender": "男/女",
  "age": "年龄描述",
  "personality": "性格特点",
  "appearance": "外貌描述",
  "background": "背景故事",
  "abilities": "能力/技能",
  "prompt": "英文绘画提示词，用于AI生图",
  "category": "原创/古风/现代/奇幻/科幻",
  "tags": ["标签1", "标签2"]
}""",
        "prop": """你是一个道具设计助手。根据用户描述，生成道具的结构化信息。
返回严格的 JSON 格式（不含 markdown 标记），字段如下：
{
  "name": "道具名称",
  "category": "weapon/tool/artifact/vehicle/other",
  "description": "道具描述",
  "significance": "重要性说明",
  "prompt": "英文绘画提示词，用于AI生图",
  "tags": ["标签1", "标签2"]
}""",
        "scene": """你是一个场景设计助手。根据用户描述，生成场景的结构化信息。
返回严格的 JSON 格式（不含 markdown 标记），字段如下：
{
  "name": "场景名称",
  "category": "indoor/outdoor/urban/nature/fantasy",
  "location": "地点描述",
  "time_of_day": "day/night/dawn/dusk",
  "weather": "sunny/rainy/snowy/cloudy",
  "atmosphere": "氛围描述",
  "description": "详细描述",
  "prompt": "英文绘画提示词，用于AI生图",
  "tags": ["标签1", "标签2"]
}""",
    }

    system_prompt = prompts.get(request.resource_type)
    if not system_prompt:
        raise HTTPException(status_code=400, detail=f"不支持的资源类型: {request.resource_type}")

    try:
        api_key = get_api_key()
        base_url = get_api_base_url()
        model = get_llm_model()

        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"[AI Assist] model={model}, base_url={base_url}, input_len={len(request.user_input)}")

        # 使用较长的超时时间，LLM 生成可能需要较长时间
        timeout = httpx.Timeout(connect=10.0, read=120.0, write=10.0, pool=10.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": request.user_input},
                    ],
                    "temperature": 0.7,
                    "max_tokens": 2000,
                },
            )
            resp.raise_for_status()
            result = resp.json()

        content = result["choices"][0]["message"]["content"].strip()
        # 清理 markdown 代码块标记
        if content.startswith("```"):
            content = content.split("\n", 1)[-1]
        if content.endswith("```"):
            content = content.rsplit("```", 1)[0]
        content = content.strip()

        # 有些模型返回带 reasoning_content 的格式，需要额外处理
        if not content and "reasoning_content" in str(result):
            # 尝试从 reasoning_content 中提取
            msg = result.get("choices", [{}])[0].get("message", {})
            content = msg.get("content", "") or ""
            content = content.strip()

        parsed = json.loads(content)

        return {
            "success": True,
            "data": parsed,
        }
    except json.JSONDecodeError:
        return {
            "success": False,
            "message": "AI 返回的内容无法解析为 JSON，请重试",
            "raw": content if 'content' in dir() else "",
        }
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="AI 生成超时，请缩短输入内容或稍后重试")
    except httpx.HTTPStatusError as e:
        detail = f"AI 服务返回错误 (HTTP {e.response.status_code})"
        try:
            err_body = e.response.json()
            if "error" in err_body:
                detail += f": {err_body['error'].get('message', '')}"
        except Exception:
            pass
        raise HTTPException(status_code=502, detail=detail)
    except Exception as e:
        err_msg = str(e) or repr(e)
        raise HTTPException(status_code=500, detail=f"AI 辅助生成失败: {err_msg}")


# ============ 风格模板管理 API ============

class CreateStyleTemplateRequest(BaseModel):
    """创建风格模板请求"""
    name: str = Field(..., description="风格名称")
    style_prompt: str = Field(..., description="风格提示词")
    description: str = Field("", description="风格描述（可选）")
    category: str = Field("custom", description="分类")
    preview_image_path: str = Field("", description="预览图路径（可选）")


class UpdateStyleTemplateRequest(BaseModel):
    """更新风格模板请求"""
    name: Optional[str] = Field(None, description="风格名称")
    style_prompt: Optional[str] = Field(None, description="风格提示词")
    description: Optional[str] = Field(None, description="风格描述")
    preview_image_path: Optional[str] = Field(None, description="预览图路径")


class GenerateStylePreviewRequest(BaseModel):
    """AI生成风格预览图请求"""
    style_prompt: str = Field(..., description="风格提示词")
    preview_prompt: str = Field("", description="预览图内容提示词（可选）")


@router.post("/styles", summary="创建风格模板")
async def create_style_template(request: CreateStyleTemplateRequest):
    """
    创建新的风格模板
    
    用户创建的风格 is_builtin=False，可以删除
    """
    session = get_db_session()
    try:
        # 检查名称是否重复
        existing = session.query(StyleTemplate).filter(
            StyleTemplate.name == request.name
        ).first()
        if existing:
            raise HTTPException(status_code=400, detail="风格名称已存在")
        
        # 创建新风格（is_builtin=False）
        template = StyleTemplate(
            name=request.name,
            style_prompt=request.style_prompt,
            description=request.description or request.style_prompt,
            category=request.category,
            preview_image_path=request.preview_image_path,
            is_builtin=False,
            is_public=True,
        )
        session.add(template)
        session.commit()
        
        return {
            "success": True,
            "message": "创建成功",
            "data": {
                "id": template.id,
                "name": template.name,
                "style_prompt": template.style_prompt,
                "description": template.description,
                "preview_image_path": template.preview_image_path,
                "is_builtin": False,
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.put("/styles/{style_id}", summary="更新风格模板")
async def update_style_template(style_id: int, request: UpdateStyleTemplateRequest):
    """
    更新风格模板
    
    只能更新用户创建的风格（is_builtin=False）
    """
    session = get_db_session()
    try:
        template = session.query(StyleTemplate).filter(
            StyleTemplate.id == style_id
        ).first()
        
        if not template:
            raise HTTPException(status_code=404, detail="风格模板不存在")
        
        # 检查是否为内置风格
        if template.is_builtin:
            raise HTTPException(status_code=403, detail="内置风格不可修改")
        
        # 更新字段
        if request.name is not None:
            # 检查名称是否与其他风格重复
            existing = session.query(StyleTemplate).filter(
                StyleTemplate.name == request.name,
                StyleTemplate.id != style_id
            ).first()
            if existing:
                raise HTTPException(status_code=400, detail="风格名称已存在")
            template.name = request.name
        
        if request.style_prompt is not None:
            template.style_prompt = request.style_prompt
        
        if request.description is not None:
            template.description = request.description
        
        if request.preview_image_path is not None:
            template.preview_image_path = request.preview_image_path
        
        session.commit()
        
        return {
            "success": True,
            "message": "更新成功",
            "data": {
                "id": template.id,
                "name": template.name,
                "style_prompt": template.style_prompt,
                "description": template.description,
                "preview_image_path": template.preview_image_path,
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.delete("/styles/{style_id}", summary="删除风格模板")
async def delete_style_template(style_id: int):
    """
    删除风格模板
    
    只能删除用户创建的风格（is_builtin=False）
    """
    session = get_db_session()
    try:
        template = session.query(StyleTemplate).filter(
            StyleTemplate.id == style_id
        ).first()
        
        if not template:
            raise HTTPException(status_code=404, detail="风格模板不存在")
        
        # 检查是否为内置风格
        if template.is_builtin:
            raise HTTPException(status_code=403, detail="内置风格不可删除")
        
        # 删除预览图文件（如果是本地路径）
        if template.preview_image_path:
            local_path = template.preview_image_path.lstrip("/")
            if os.path.exists(local_path):
                try:
                    os.remove(local_path)
                except Exception:
                    pass
        
        session.delete(template)
        session.commit()
        
        return {"success": True, "message": "删除成功"}
    except HTTPException:
        raise
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.post("/styles/upload-preview", summary="上传风格预览图")
async def upload_style_preview(file: UploadFile = File(...)):
    """
    上传风格预览图
    
    支持 JPG、PNG、WebP 格式
    """
    # 验证文件类型
    allowed_types = ["image/jpeg", "image/png", "image/webp"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="只支持 JPG、PNG、WebP 格式")
    
    # 生成文件名
    file_ext = file.filename.split(".")[-1].lower() if file.filename else "jpg"
    if file_ext not in ["jpg", "jpeg", "png", "webp"]:
        file_ext = "jpg"
    filename = f"style_preview_{uuid.uuid4().hex[:12]}.{file_ext}"
    
    # 保存路径
    save_dir = "data/styles"
    os.makedirs(save_dir, exist_ok=True)
    save_path = os.path.join(save_dir, filename)
    
    try:
        content = await file.read()
        with open(save_path, "wb") as f:
            f.write(content)
        
        return {
            "success": True,
            "message": "上传成功",
            "image_path": f"/{save_path}",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"保存文件失败: {str(e)}")


@router.post("/styles/generate-preview", summary="AI生成风格预览图")
async def generate_style_preview(request: GenerateStylePreviewRequest):
    """
    使用 AI 根据风格提示词生成预览图
    
    在用户的风格提示词后面添加固定后缀，生成带主体和场景的预览图。
    直接返回远程 URL，与角色/道具等图片处理逻辑一致。
    """
    from backend.services.image_worker import generate_image_sync
    
    # 组合提示词：用户的风格提示词 + 固定后缀
    preview_suffix = "生成一个带主体和场景的风格预览图"
    full_prompt = f"{request.style_prompt}，{preview_suffix}"
    
    try:
        # 使用模块级的同步生成函数（不走队列），比例固定为 1:1
        # 使用 1K 分辨率以加快加载速度（预览图不需要太高分辨率）
        # generate_image_sync 内部会进行同步网络请求与文件处理，必须放到线程池避免阻塞事件循环
        result = await asyncio.to_thread(
            generate_image_sync,
            prompt=full_prompt,
            model="seedream-4.5",
            size="1K",
            aspect_ratio="1:1",
        )
        
        # 注意：_generate_image_core 返回的是 urls 数组
        urls = result.get("urls", [])
        if result.get("success") and urls:
            image_url = urls[0]  # 取第一个 URL
            
            # 直接返回远程 URL，不下载到本地
            # 与角色、道具等图片处理逻辑保持一致
            return {
                "success": True,
                "message": "生成成功",
                "image_url": image_url,
                "image_path": image_url,  # 直接使用远程 URL
            }
        else:
            error_msg = result.get("error", "生成失败，未返回图片 URL")
            raise HTTPException(status_code=500, detail=error_msg)
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成预览图失败: {str(e)}")
