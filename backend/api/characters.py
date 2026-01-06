# -*- coding: utf-8 -*-
"""
🎭 角色管理 API

提供角色的增删改查接口
遵循 API 开发规范：通过 db_tools 操作数据库
"""

import json
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Query, Path
from pydantic import BaseModel, Field

from backend.db_tools.base_tools import (
    set_project_context,
    get_db_session,
    get_current_db_id,
    Character,
    ProjectAsset,
    now_datetime,
)
from backend.db_tools.character_tools import (
    create_character as db_create_character,
    get_character as db_get_character,
    update_character as db_update_character,
    delete_character as db_delete_character,
    query_characters as db_query_characters,
    count_characters as db_count_characters,
    add_character_alias as db_add_character_alias,
    set_character_voice as db_set_character_voice,
)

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
    
    # 从 ProjectAsset 查找角色的正面图片
    if session:
        asset = session.query(ProjectAsset).filter(
            ProjectAsset.owner_type == 'character',
            ProjectAsset.owner_id == char.id,
            ProjectAsset.asset_type == 'image',
            ProjectAsset.view_type == 'front',
            ProjectAsset.status == 'completed',
            ProjectAsset.is_current == True
        ).first()
        
        if asset:
            front_image_path = asset.file_path
            front_image_url = asset.file_url
    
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
    
    success = result.startswith("✅")
    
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
    
    success = result.startswith("✅")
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
    
    success = result.startswith("✅")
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
    
    success = result.startswith("✅")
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
    
    success = result.startswith("✅")
    return OperationResponse(
        success=success,
        message=result,
        character_id=character_id if success else None,
    )

