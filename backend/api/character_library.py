"""
角色库 API

提供跨项目的角色聚合查询接口
"""
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Query, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, or_
from pydantic import BaseModel

from ..models.analysis_db import (
    get_db_session,
    Character,
    NovelAnalysis,
    Synopsis,
)

router = APIRouter()


# ============ 响应模型 ============

class ProjectBriefInfo(BaseModel):
    """项目简要信息"""
    id: int
    uuid: Optional[str] = None  # 项目UUID，用于前端识别当前项目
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
    project: ProjectBriefInfo


class CharacterLibraryListResponse(BaseModel):
    """角色库列表响应"""
    success: bool
    message: str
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
    gender_distribution: dict
    type_distribution: dict


class CharacterLibraryProjectsResponse(BaseModel):
    """有角色的项目列表响应"""
    success: bool
    projects: List[ProjectBriefInfo]


# ============ 工具函数 ============

def _convert_to_static_path(path: Optional[str]) -> Optional[str]:
    """将本地路径转换为静态文件服务路径"""
    if not path:
        return None
    if path.startswith('http://') or path.startswith('https://'):
        return path
    
    # 提取 output 之后的路径
    import re
    match = re.search(r'output[/\\](.+)$', path)
    if match:
        return f"/static/output/{match.group(1).replace(chr(92), '/')}"
    return None


def _get_project_name(synopsis_title: Optional[str], source_file: Optional[str]) -> str:
    """获取项目名称，优先使用 Synopsis 标题"""
    # 优先使用 synopsis 标题
    if synopsis_title:
        return synopsis_title
    
    # 其次从源文件路径提取
    if source_file:
        import os
        filename = os.path.basename(source_file)
        name, _ = os.path.splitext(filename)
        if name:
            return name
    
    return "未知项目"


def _normalize_gender(gender: Optional[str]) -> Optional[str]:
    """标准化性别值用于过滤"""
    if not gender:
        return None
    gender = gender.strip()
    # 支持多种输入格式
    if gender in ['男', '男性', 'male', 'Male', 'M', 'm']:
        return '男性'
    elif gender in ['女', '女性', 'female', 'Female', 'F', 'f']:
        return '女性'
    return gender


# ============ API 接口 ============

@router.get("", response_model=CharacterLibraryListResponse, summary="获取角色库列表")
async def get_character_library(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    search: Optional[str] = Query(None, description="搜索关键词"),
    project_id: Optional[int] = Query(None, description="按项目ID筛选"),
    gender: Optional[str] = Query(None, description="按性别筛选"),
    character_type: Optional[str] = Query(None, description="按类型筛选"),
    has_image: Optional[bool] = Query(None, description="是否有图片"),
    db: Session = Depends(get_db_session)
):
    """
    获取角色库列表，支持分页、搜索和筛选
    
    - **page**: 页码，从1开始
    - **page_size**: 每页数量，默认20
    - **search**: 按角色名搜索
    - **project_id**: 按项目ID筛选（novel_analyses.id）
    - **gender**: 按性别筛选（男/女）
    - **character_type**: 按类型筛选（main/supporting/minor）
    - **has_image**: 是否有图片
    """
    try:
        # 构建查询 - 使用 outerjoin 以支持没有 analysis_id 的角色
        query = db.query(Character, NovelAnalysis, Synopsis).outerjoin(
            NovelAnalysis, Character.analysis_id == NovelAnalysis.id
        ).outerjoin(
            Synopsis, NovelAnalysis.id == Synopsis.analysis_id
        )
        
        # 搜索条件
        if search:
            search_pattern = f"%{search}%"
            query = query.filter(Character.name.like(search_pattern))
        
        # 项目筛选
        if project_id is not None:
            query = query.filter(Character.analysis_id == project_id)
        
        # 性别筛选 - 标准化输入
        if gender:
            normalized_gender = _normalize_gender(gender)
            if normalized_gender:
                query = query.filter(Character.gender == normalized_gender)
        
        # 类型筛选
        if character_type:
            query = query.filter(Character.character_type == character_type)
        
        # 图片状态筛选
        if has_image is not None:
            if has_image:
                query = query.filter(
                    Character.image_status == 'completed',
                    or_(
                        Character.front_image_url.isnot(None),
                        Character.front_image_path.isnot(None)
                    )
                )
            else:
                query = query.filter(
                    or_(
                        Character.image_status != 'completed',
                        Character.image_status.is_(None)
                    )
                )
        
        # 统计总数
        total = query.count()
        
        # 分页 - 使用 nullslast 将无项目的角色排在最后
        offset = (page - 1) * page_size
        results = query.order_by(
            NovelAnalysis.created_at.desc().nullslast(),
            Character.id.asc()
        ).offset(offset).limit(page_size).all()
        
        # 构建响应
        characters = []
        for char, analysis, synopsis in results:
            # 转换图片路径
            image_url = _convert_to_static_path(char.front_image_path) or char.front_image_url
            
            # 获取项目名称 - 优先使用 Synopsis 标题，处理 analysis 为 None 的情况
            project_name = _get_project_name(
                synopsis.title if synopsis else None,
                analysis.source_file if analysis else None
            )
            
            # 构建项目信息，处理 analysis 为 None 的情况
            project_info = ProjectBriefInfo(
                id=analysis.id if analysis else 0,
                uuid=analysis.analysis_id if analysis else None,
                name=project_name,
                source_file=analysis.source_file if analysis else None,
                created_at=analysis.created_at.isoformat() if analysis and analysis.created_at else None
            )
            
            characters.append(CharacterLibraryItem(
                id=char.id,
                name=char.name,
                gender=char.gender,
                age_group=char.age_group,
                character_type=char.character_type,
                prompt=char.prompt,
                image_url=image_url,
                image_path=char.front_image_path,
                image_status=char.image_status,
                project=project_info
            ))
        
        return CharacterLibraryListResponse(
            success=True,
            message=f"获取成功，共 {total} 个角色",
            total=total,
            page=page,
            page_size=page_size,
            characters=characters
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取角色库失败: {str(e)}"
        )


@router.get("/stats", response_model=CharacterLibraryStatsResponse, summary="获取角色库统计")
async def get_character_library_stats(
    db: Session = Depends(get_db_session)
):
    """
    获取角色库统计信息
    
    返回：
    - 总角色数
    - 总项目数
    - 有图片的角色数
    - 性别分布
    - 类型分布
    """
    try:
        # 总角色数
        total_characters = db.query(func.count(Character.id)).scalar() or 0
        
        # 总项目数（有角色的项目）
        total_projects = db.query(func.count(func.distinct(Character.analysis_id))).scalar() or 0
        
        # 有图片的角色数
        with_image_count = db.query(func.count(Character.id)).filter(
            Character.image_status == 'completed',
            or_(
                Character.front_image_url.isnot(None),
                Character.front_image_path.isnot(None)
            )
        ).scalar() or 0
        
        # 性别分布
        gender_results = db.query(
            Character.gender,
            func.count(Character.id)
        ).group_by(Character.gender).all()
        
        gender_distribution = {}
        for gender, count in gender_results:
            key = gender if gender else "未知"
            gender_distribution[key] = count
        
        # 类型分布
        type_results = db.query(
            Character.character_type,
            func.count(Character.id)
        ).group_by(Character.character_type).all()
        
        type_distribution = {}
        for char_type, count in type_results:
            key = char_type if char_type else "未知"
            type_distribution[key] = count
        
        return CharacterLibraryStatsResponse(
            success=True,
            total_characters=total_characters,
            total_projects=total_projects,
            with_image_count=with_image_count,
            gender_distribution=gender_distribution,
            type_distribution=type_distribution
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取统计信息失败: {str(e)}"
        )


class BatchImportRequest(BaseModel):
    """批量导入角色请求"""
    analysis_id: Optional[int] = None  # 目标项目数据库ID（已废弃，建议使用 analysis_uuid）
    analysis_uuid: Optional[str] = None  # 目标项目UUID（推荐使用）
    character_ids: List[int]  # 要导入的角色ID列表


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
    imported_count: int
    imported_characters: List[ImportedCharacterInfo]


@router.post("/batch-import", response_model=BatchImportResponse, summary="批量导入角色")
async def batch_import_characters(
    request: BatchImportRequest,
    db: Session = Depends(get_db_session)
):
    """
    批量导入角色到指定项目
    
    将选中的角色从角色库复制到目标项目中。
    
    - **analysis_uuid**: 目标项目的UUID（推荐使用）
    - **analysis_id**: 目标项目的数据库ID（已废弃）
    - **character_ids**: 要导入的角色ID列表
    
    注意：
    - 导入的角色名称会添加 "(导入)" 后缀
    - 图片路径会被共享（不复制图片文件）
    """
    try:
        # 验证必须提供 analysis_uuid 或 analysis_id
        if not request.analysis_uuid and not request.analysis_id:
            raise HTTPException(
                status_code=400,
                detail="必须提供 analysis_uuid 或 analysis_id"
            )
        
        # 优先使用 analysis_uuid 查询目标项目
        if request.analysis_uuid:
            target_analysis = db.query(NovelAnalysis).filter(
                NovelAnalysis.analysis_id == request.analysis_uuid
            ).first()
            if not target_analysis:
                raise HTTPException(
                    status_code=404,
                    detail=f"目标项目不存在: analysis_uuid={request.analysis_uuid}"
                )
            target_db_id = target_analysis.id
        else:
            # 兼容旧的 analysis_id 参数
            target_analysis = db.query(NovelAnalysis).filter(
                NovelAnalysis.id == request.analysis_id
            ).first()
            if not target_analysis:
                raise HTTPException(
                    status_code=404,
                    detail=f"目标项目不存在: analysis_id={request.analysis_id}"
                )
            target_db_id = request.analysis_id
        
        imported_characters = []
        
        for char_id in request.character_ids:
            # 查询源角色及其所属项目信息
            source_result = db.query(Character, NovelAnalysis, Synopsis).filter(
                Character.id == char_id
            ).join(
                NovelAnalysis, Character.analysis_id == NovelAnalysis.id
            ).outerjoin(
                Synopsis, NovelAnalysis.id == Synopsis.analysis_id
            ).first()
            
            if not source_result:
                continue  # 跳过不存在的角色
            
            source_char, source_analysis, source_synopsis = source_result
            
            # 跳过已在目标项目中的角色（避免重复导入自己）
            if source_char.analysis_id == target_db_id:
                continue
            
            # 获取源项目名称
            source_project_name = _get_project_name(
                source_synopsis.title if source_synopsis else None,
                source_analysis.source_file
            )
            
            # 创建新角色，复制所有属性
            new_char = Character(
                analysis_id=target_db_id,
                element_id=None,  # 新的角色不需要 element_id
                trans_id=None,
                name=f"{source_char.name} (导入)",
                tone=source_char.tone,
                style=source_char.style,
                gender=source_char.gender,
                age_group=source_char.age_group,
                character_type=source_char.character_type,
                prompt=source_char.prompt,
                # 共享图片路径（不复制文件）
                image_status=source_char.image_status if source_char.front_image_path else 'pending',
                front_image_url=source_char.front_image_url,
                front_image_path=source_char.front_image_path,
                generation_params=source_char.generation_params,
            )
            
            db.add(new_char)
            db.flush()  # 获取新ID
            
            imported_characters.append(ImportedCharacterInfo(
                id=new_char.id,
                name=new_char.name,
                source_id=char_id,
                source_project_name=source_project_name
            ))
        
        db.commit()
        
        return BatchImportResponse(
            success=True,
            message=f"成功导入 {len(imported_characters)} 个角色",
            imported_count=len(imported_characters),
            imported_characters=imported_characters
        )
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"批量导入角色失败: {str(e)}"
        )


@router.get("/projects", response_model=CharacterLibraryProjectsResponse, summary="获取有角色的项目列表")
async def get_projects_with_characters(
    db: Session = Depends(get_db_session)
):
    """
    获取有角色的项目列表（用于筛选下拉框）
    """
    try:
        # 查询有角色的项目，并统计每个项目的角色数，同时获取 Synopsis 标题
        results = db.query(
            NovelAnalysis.id,
            NovelAnalysis.analysis_id,  # UUID
            NovelAnalysis.source_file,
            NovelAnalysis.created_at,
            Synopsis.title,
            func.count(Character.id).label('character_count')
        ).join(
            Character, NovelAnalysis.id == Character.analysis_id
        ).outerjoin(
            Synopsis, NovelAnalysis.id == Synopsis.analysis_id
        ).group_by(
            NovelAnalysis.id,
            NovelAnalysis.analysis_id,
            Synopsis.title
        ).order_by(
            NovelAnalysis.created_at.desc()
        ).all()
        
        projects = []
        for row in results:
            project_name = _get_project_name(row.title, row.source_file)
            projects.append(ProjectBriefInfo(
                id=row.id,
                uuid=row.analysis_id,  # 项目UUID
                name=project_name,
                source_file=row.source_file,
                character_count=row.character_count,
                created_at=row.created_at.isoformat() if row.created_at else None
            ))
        
        return CharacterLibraryProjectsResponse(
            success=True,
            projects=projects
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"获取项目列表失败: {str(e)}"
        )

