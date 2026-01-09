# -*- coding: utf-8 -*-
"""
📚 角色库 API

提供跨项目的角色库查询功能
聚合所有项目的角色，支持分页、筛选、统计
"""
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, and_

from backend.db_tools.base_tools import (
    get_db_session,
    Character,
    Project,
    ProjectAsset,
)

router = APIRouter()


# ============ Pydantic 模型 ============

class ProjectInfo(BaseModel):
    """项目简要信息"""
    id: int
    uuid: Optional[str] = None
    name: str
    source_file: Optional[str] = None
    character_count: Optional[int] = None
    created_at: Optional[str] = None


class CharacterLibraryItem(BaseModel):
    """角色库列表项"""
    id: int
    name: str
    gender: Optional[str] = None
    age_group: Optional[str] = None
    character_type: Optional[str] = None
    prompt: Optional[str] = None
    image_url: Optional[str] = None
    image_path: Optional[str] = None
    image_status: Optional[str] = None
    project: ProjectInfo


class CharacterLibraryListResponse(BaseModel):
    """角色库列表响应"""
    success: bool
    message: str = ""
    total: int
    page: int
    page_size: int
    characters: List[CharacterLibraryItem]


class CharacterLibraryStatsResponse(BaseModel):
    """角色库统计响应"""
    success: bool
    total_characters: int
    total_projects: int
    with_image_count: int
    gender_distribution: Dict[str, int]
    type_distribution: Dict[str, int]


class CharacterLibraryProjectsResponse(BaseModel):
    """有角色的项目列表响应"""
    success: bool
    projects: List[ProjectInfo]


class BatchImportRequest(BaseModel):
    """批量导入角色请求"""
    analysis_uuid: str = Field(..., description="目标项目 UUID")
    character_ids: List[int] = Field(..., description="要导入的角色 ID 列表")


class ImportedCharacterInfo(BaseModel):
    """导入的角色信息"""
    id: int
    name: str
    source_id: int
    source_project_name: Optional[str] = None


class BatchImportResponse(BaseModel):
    """批量导入响应"""
    success: bool
    message: str
    imported_count: int = 0
    imported_characters: List[ImportedCharacterInfo] = []
    failed_count: int = 0
    failed_ids: List[int] = []


# ============ 辅助函数 ============

def _get_character_image_info(session, character_id: int) -> tuple:
    """
    获取角色的图片信息
    
    返回: (image_url, image_path, image_status)
    """
    # 查找最新的已完成图片
    asset = session.query(ProjectAsset).filter(
        ProjectAsset.owner_type == 'character',
        ProjectAsset.owner_id == character_id,
        ProjectAsset.asset_type == 'image',
        ProjectAsset.view_type == 'front',
        ProjectAsset.status == 'completed',
    ).order_by(ProjectAsset.updated_at.desc()).first()
    
    image_url = None
    image_path = None
    image_status = "none"
    
    if asset:
        image_path = asset.file_path
        image_url = asset.file_url
        image_status = "completed"
        
        # 如果没有 URL 但有本地路径，生成静态文件 URL
        if not image_url and image_path:
            import re
            match = re.match(r'.*output[/\\](.+)$', image_path)
            if match:
                image_url = f"/static/output/{match.group(1).replace(chr(92), '/')}"
    
    # 检查是否有正在生成的图片
    pending = session.query(ProjectAsset).filter(
        ProjectAsset.owner_type == 'character',
        ProjectAsset.owner_id == character_id,
        ProjectAsset.asset_type == 'image',
        ProjectAsset.view_type == 'front',
        ProjectAsset.status.in_(['pending', 'generating'])
    ).first()
    
    if pending:
        image_status = "generating"
    
    return image_url, image_path, image_status


# ============ API 路由 ============

@router.get("", response_model=CharacterLibraryListResponse, summary="获取角色库列表")
async def get_character_library(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(24, ge=1, le=100, description="每页数量"),
    search: Optional[str] = Query(None, description="按名称搜索"),
    project_id: Optional[int] = Query(None, description="按项目筛选"),
    gender: Optional[str] = Query(None, description="按性别筛选"),
    character_type: Optional[str] = Query(None, description="按角色类型筛选 (main/supporting/minor)"),
    has_image: Optional[bool] = Query(None, description="是否有图片"),
):
    """
    获取角色库列表（跨所有项目）
    
    支持分页、搜索、多维度筛选
    """
    session = get_db_session()
    
    try:
        # 构建查询
        query = session.query(Character, Project).join(
            Project, Character.project_id == Project.id
        ).filter(
            Character.is_visible == True
        )
        
        # 应用筛选条件
        if search:
            query = query.filter(Character.name.like(f"%{search}%"))
        
        if project_id is not None:
            query = query.filter(Character.project_id == project_id)
        
        if gender:
            query = query.filter(Character.gender == gender)
        
        if character_type:
            query = query.filter(Character.role_type == character_type)
        
        # 获取总数（筛选后）
        total = query.count()
        
        # 分页
        offset = (page - 1) * page_size
        results = query.order_by(
            Character.updated_at.desc()
        ).offset(offset).limit(page_size).all()
        
        # 构建响应
        characters = []
        for char, proj in results:
            image_url, image_path, image_status = _get_character_image_info(session, char.id)
            
            # 如果指定了 has_image 筛选，需要过滤
            if has_image is not None:
                has_img = image_status == "completed"
                if has_image != has_img:
                    continue
            
            characters.append(CharacterLibraryItem(
                id=char.id,
                name=char.name,
                gender=char.gender,
                age_group=char.age,
                character_type=char.role_type,
                prompt=char.prompt,
                image_url=image_url,
                image_path=image_path,
                image_status=image_status,
                project=ProjectInfo(
                    id=proj.id,
                    uuid=proj.project_id,
                    name=proj.name or f"项目 {proj.id}",
                    source_file=proj.source_file,
                    created_at=proj.created_at.isoformat() if proj.created_at else None,
                )
            ))
        
        return CharacterLibraryListResponse(
            success=True,
            message="获取成功",
            total=total,
            page=page,
            page_size=page_size,
            characters=characters,
        )
    except Exception as e:
        return CharacterLibraryListResponse(
            success=False,
            message=f"查询失败: {str(e)}",
            total=0,
            page=page,
            page_size=page_size,
            characters=[],
        )
    finally:
        session.close()


@router.get("/stats", response_model=CharacterLibraryStatsResponse, summary="获取角色库统计")
async def get_character_library_stats():
    """
    获取角色库统计信息
    
    包括：总角色数、总项目数、有图片的角色数、性别分布、类型分布
    """
    session = get_db_session()
    
    try:
        # 总角色数
        total_characters = session.query(Character).filter(
            Character.is_visible == True
        ).count()
        
        # 有角色的项目数
        total_projects = session.query(func.count(func.distinct(Character.project_id))).filter(
            Character.is_visible == True
        ).scalar() or 0
        
        # 有图片的角色数
        with_image_count = session.query(func.count(func.distinct(ProjectAsset.owner_id))).filter(
            ProjectAsset.owner_type == 'character',
            ProjectAsset.asset_type == 'image',
            ProjectAsset.status == 'completed',
        ).scalar() or 0
        
        # 性别分布
        gender_results = session.query(
            Character.gender, func.count(Character.id)
        ).filter(
            Character.is_visible == True
        ).group_by(Character.gender).all()
        
        gender_distribution = {}
        for gender, count in gender_results:
            key = gender if gender else "未知"
            gender_distribution[key] = count
        
        # 类型分布
        type_results = session.query(
            Character.role_type, func.count(Character.id)
        ).filter(
            Character.is_visible == True
        ).group_by(Character.role_type).all()
        
        type_distribution = {}
        for role_type, count in type_results:
            key = role_type if role_type else "未知"
            type_distribution[key] = count
        
        return CharacterLibraryStatsResponse(
            success=True,
            total_characters=total_characters,
            total_projects=total_projects,
            with_image_count=with_image_count,
            gender_distribution=gender_distribution,
            type_distribution=type_distribution,
        )
    except Exception as e:
        return CharacterLibraryStatsResponse(
            success=False,
            total_characters=0,
            total_projects=0,
            with_image_count=0,
            gender_distribution={},
            type_distribution={},
        )
    finally:
        session.close()


@router.get("/projects", response_model=CharacterLibraryProjectsResponse, summary="获取有角色的项目列表")
async def get_character_library_projects():
    """
    获取所有有角色的项目列表
    
    用于项目筛选下拉框
    """
    session = get_db_session()
    
    try:
        # 查询所有有角色的项目，并统计角色数
        results = session.query(
            Project,
            func.count(Character.id).label('character_count')
        ).join(
            Character, Character.project_id == Project.id
        ).filter(
            Character.is_visible == True
        ).group_by(Project.id).order_by(
            func.count(Character.id).desc()
        ).all()
        
        projects = []
        for proj, char_count in results:
            projects.append(ProjectInfo(
                id=proj.id,
                uuid=proj.project_id,
                name=proj.name or f"项目 {proj.id}",
                source_file=proj.source_file,
                character_count=char_count,
                created_at=proj.created_at.isoformat() if proj.created_at else None,
            ))
        
        return CharacterLibraryProjectsResponse(
            success=True,
            projects=projects,
        )
    except Exception as e:
        return CharacterLibraryProjectsResponse(
            success=False,
            projects=[],
        )
    finally:
        session.close()


@router.post("/batch-import", response_model=BatchImportResponse, summary="批量导入角色")
async def batch_import_characters(request: BatchImportRequest):
    """
    将角色批量导入到指定项目
    
    复制角色信息到目标项目，不包括图片资源
    """
    from backend.db_tools.base_tools import set_project_context, get_current_db_id, now_datetime
    
    # 设置目标项目上下文
    if not set_project_context(request.analysis_uuid):
        return BatchImportResponse(
            success=False,
            message=f"目标项目 {request.analysis_uuid} 不存在",
        )
    
    session = get_db_session()
    
    try:
        target_project_id = get_current_db_id()
        
        imported_characters = []
        failed_ids = []
        
        for char_id in request.character_ids:
            try:
                # 查找源角色
                source_char = session.query(Character).filter(
                    Character.id == char_id
                ).first()
                
                if not source_char:
                    failed_ids.append(char_id)
                    continue
                
                # 获取源项目名称
                source_project = session.query(Project).filter(
                    Project.id == source_char.project_id
                ).first()
                source_project_name = source_project.name if source_project else None
                
                # 检查是否已存在同名角色
                existing = session.query(Character).filter(
                    Character.project_id == target_project_id,
                    Character.name == source_char.name
                ).first()
                
                if existing:
                    # 已存在则更新
                    existing.gender = source_char.gender
                    existing.age = source_char.age
                    existing.role_type = source_char.role_type
                    existing.personality = source_char.personality
                    existing.appearance = source_char.appearance
                    existing.background = source_char.background
                    existing.abilities = source_char.abilities
                    existing.prompt = source_char.prompt
                    existing.updated_at = now_datetime()
                    
                    imported_characters.append(ImportedCharacterInfo(
                        id=existing.id,
                        name=existing.name,
                        source_id=char_id,
                        source_project_name=source_project_name,
                    ))
                else:
                    # 创建新角色
                    now = now_datetime()
                    new_char = Character(
                        project_id=target_project_id,
                        name=source_char.name,
                        gender=source_char.gender,
                        age=source_char.age,
                        role_type=source_char.role_type,
                        personality=source_char.personality,
                        appearance=source_char.appearance,
                        background=source_char.background,
                        abilities=source_char.abilities,
                        prompt=source_char.prompt,
                        name_aliases=source_char.name_aliases,
                        sort_order=source_char.sort_order or 0,
                        is_visible=True,
                        created_at=now,
                        updated_at=now,
                    )
                    session.add(new_char)
                    session.flush()  # 获取 ID
                    
                    imported_characters.append(ImportedCharacterInfo(
                        id=new_char.id,
                        name=new_char.name,
                        source_id=char_id,
                        source_project_name=source_project_name,
                    ))
            except Exception as e:
                print(f"导入角色 {char_id} 失败: {e}")
                failed_ids.append(char_id)
        
        session.commit()
        
        return BatchImportResponse(
            success=True,
            message=f"成功导入 {len(imported_characters)} 个角色",
            imported_count=len(imported_characters),
            imported_characters=imported_characters,
            failed_count=len(failed_ids),
            failed_ids=failed_ids,
        )
    except Exception as e:
        session.rollback()
        return BatchImportResponse(
            success=False,
            message=f"导入失败: {str(e)}",
        )
    finally:
        session.close()


@router.delete("/{character_id}", summary="删除角色")
async def delete_character_from_library(character_id: int):
    """
    从角色库删除角色
    
    实际上是软删除，将 is_visible 设置为 False
    """
    session = get_db_session()
    
    try:
        character = session.query(Character).filter(
            Character.id == character_id
        ).first()
        
        if not character:
            return {"success": False, "message": "角色不存在"}
        
        # 软删除：将 is_visible 设置为 False
        character.is_visible = False
        session.commit()
        
        return {"success": True, "message": "删除成功"}
    except Exception as e:
        session.rollback()
        return {"success": False, "message": f"删除失败: {str(e)}"}
    finally:
        session.close()
