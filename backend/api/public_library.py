# -*- coding: utf-8 -*-
"""
📚 公共资源库 API

提供公共角色、道具、场景资源的 RESTful API 接口
"""
import json
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, HTTPException, Query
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


# ============ 道具库 API ============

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


# ============ 场景库 API ============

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

