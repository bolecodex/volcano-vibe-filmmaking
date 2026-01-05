"""
项目管理 API
"""
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Query, Path as PathParam
from typing import Optional
from pathlib import Path

from ..models.schemas import (
    ProjectOpen,
    ProjectStatus,
    ProjectInfo,
    ProjectResponse,
    RecentProjectsResponse,
    UploadResponse,
)
from ..services.project_service import get_project_service

router = APIRouter()


def _verify_current_project(project_path: str) -> Path:
    """
    验证项目路径是否是当前打开的项目（项目隔离）
    
    Args:
        project_path: 项目路径
        
    Returns:
        解析后的项目路径
        
    Raises:
        HTTPException: 如果不是当前打开的项目
    """
    from urllib.parse import unquote
    from pathlib import Path
    
    decoded_path = Path(unquote(project_path)).resolve()
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(
            status_code=400,
            detail="没有打开的项目，请先打开项目"
        )
    
    current_path = Path(current_project["project_path"]).resolve()
    if decoded_path != current_path:
        raise HTTPException(
            status_code=403,
            detail=f"项目隔离：只能操作当前打开的项目 ({current_path})，不能操作其他项目 ({decoded_path})"
        )
    
    return decoded_path


@router.get("/check", response_model=ProjectStatus, summary="检查项目状态")
async def check_project_status(
    path: str = Query(..., description="项目文件夹路径")
):
    """
    检查指定路径是否为有效的项目文件夹
    
    - **path**: 要检查的文件夹路径
    
    返回项目状态信息，包括是否存在、是否有配置文件等
    """
    service = get_project_service()
    status = service.check_project_status(path)
    return ProjectStatus(**status)


@router.post("/open", response_model=ProjectResponse, summary="打开项目")
async def open_project(data: ProjectOpen):
    """
    打开项目文件夹（支持自动切换项目）
    
    - **path**: 项目文件夹路径
    
    行为：
    - 如果已有其他项目打开，自动关闭当前项目并打开新项目
    - 检查目录是否存在
    - 如果目录已有 manifest.json → 加载已有项目
    - 如果目录为空或没有 manifest.json → 返回目录状态
    - 将目录设置为当前工作目录
    
    返回项目信息和目录状态
    """
    service = get_project_service()
    result = service.open_project_directory(path=data.path)
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    
    return ProjectResponse(
        success=True,
        message=result["message"],
        project=ProjectInfo(**result["project"]) if result.get("project") else None,
        project_path=result.get("project_path")
    )


@router.post("/close", response_model=ProjectResponse, summary="关闭当前项目")
async def close_project():
    """
    关闭当前打开的项目
    
    关闭后可以打开其他项目
    """
    service = get_project_service()
    result = service.close_project()
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    
    return ProjectResponse(
        success=True,
        message=result["message"],
        project=None,
        project_path=result.get("closed_project_path")
    )


@router.get("/current", response_model=ProjectResponse, summary="获取当前项目")
async def get_current_project():
    """
    获取当前打开的项目信息
    
    如果没有打开的项目，返回空
    """
    service = get_project_service()
    result = service.get_current_project()
    
    if result is None:
        return ProjectResponse(
            success=True,
            message="没有打开的项目",
            project=None,
            project_path=None
        )
    
    return ProjectResponse(
        success=result["success"],
        message=result["message"],
        project=ProjectInfo(**result["project"]) if result.get("project") else None,
        project_path=result.get("project_path")
    )


@router.get("/recent", response_model=RecentProjectsResponse, summary="获取最近项目")
async def get_recent_projects(limit: int = Query(10, ge=1, le=50)):
    """
    获取最近打开的项目列表
    
    - **limit**: 返回数量限制，默认10，最大50
    """
    service = get_project_service()
    projects = service.get_recent_projects(limit=limit)
    
    return RecentProjectsResponse(
        projects=[ProjectInfo(**p) for p in projects],
        total=len(projects)
    )


@router.post("/upload", response_model=UploadResponse, summary="上传小说文件")
async def upload_novel(
    file: UploadFile = File(..., description="小说文件 (.txt, .md)"),
    encoding: str = Form("utf-8", description="文件编码")
):
    """
    上传小说文件到当前打开的项目（项目隔离：只能操作当前打开的项目）
    
    - **file**: 小说文件
    - **encoding**: 文件编码，默认 utf-8
    
    支持的文件格式: .txt, .md
    """
    # 验证文件类型
    filename = file.filename or "novel.txt"
    if not filename.lower().endswith(('.txt', '.md')):
        raise HTTPException(
            status_code=400,
            detail="不支持的文件格式，请上传 .txt 或 .md 文件"
        )
    
    # 读取文件内容
    content = await file.read()
    
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="文件为空")
    
    # 文件大小限制 (50MB)
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="文件太大，最大支持 50MB")
    
    service = get_project_service()
    result = service.upload_novel(
        file_content=content,
        filename=filename,
        encoding=encoding
    )
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    
    return UploadResponse(
        success=True,
        message=result["message"],
        file_path=result.get("file_path"),
        file_size=result.get("file_size"),
        encoding=result.get("encoding"),
        project_path=result.get("project_path")
    )


from pydantic import BaseModel

class UploadByPathRequest(BaseModel):
    file_path: str
    encoding: str = "utf-8"


@router.post("/upload-by-path", response_model=UploadResponse, summary="通过路径上传小说文件")
async def upload_novel_by_path(request: UploadByPathRequest):
    """
    通过文件路径上传小说文件到当前打开的项目
    
    - **file_path**: 小说文件的完整路径
    - **encoding**: 文件编码，默认 utf-8
    
    支持的文件格式: .txt, .md
    """
    file_path = Path(request.file_path)
    
    # 验证文件存在
    if not file_path.exists():
        raise HTTPException(status_code=400, detail=f"文件不存在: {request.file_path}")
    
    # 验证文件类型
    if not file_path.name.lower().endswith(('.txt', '.md')):
        raise HTTPException(
            status_code=400,
            detail="不支持的文件格式，请选择 .txt 或 .md 文件"
        )
    
    # 读取文件内容
    try:
        with open(file_path, 'rb') as f:
            content = f.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"读取文件失败: {str(e)}")
    
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="文件为空")
    
    # 文件大小限制 (50MB)
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="文件太大，最大支持 50MB")
    
    service = get_project_service()
    result = service.upload_novel(
        file_content=content,
        filename=file_path.name,
        encoding=request.encoding
    )
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    
    return UploadResponse(
        success=True,
        message=result["message"],
        file_path=result.get("file_path"),
        file_size=result.get("file_size"),
        encoding=result.get("encoding"),
        project_path=result.get("project_path")
    )


# 注意：这个通配符路由必须放在最后，否则会拦截其他路由
@router.get("/{project_path:path}", response_model=ProjectResponse, summary="获取项目详情")
async def get_project(project_path: str):
    """
    获取项目详细信息（项目隔离：只能查询当前打开的项目）
    
    - **project_path**: 项目路径（必须与当前打开的项目一致）
    """
    # 验证项目路径是否是当前打开的项目
    decoded_path = _verify_current_project(project_path)
    
    service = get_project_service()
    result = service.get_current_project()
    
    if result is None:
        raise HTTPException(status_code=404, detail="没有打开的项目")
    
    return ProjectResponse(
        success=True,
        message="获取成功",
        project=ProjectInfo(**result["project"]) if result.get("project") else None,
        project_path=result.get("project_path")
    )
