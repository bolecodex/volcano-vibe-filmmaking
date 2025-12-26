"""
项目管理 API
"""
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Query, BackgroundTasks, Path as PathParam
from fastapi.responses import JSONResponse
from typing import Optional
from pathlib import Path

from ..models.schemas import (
    ProjectOpen,
    ProjectStatus,
    ProjectInfo,
    ProjectResponse,
    RecentProjectsResponse,
    UploadResponse,
    SplitChaptersResponse,
    WorkflowConfig,
    WorkflowStartResponse,
    ReviewSubmit,
    ReviewResponse,
    ChapterInfo,
    ChaptersListResponse,
    ChapterDetailResponse
)
from ..services.project_service import get_project_service
from ..services.workflow_service import get_workflow_service
from ..services.agent_runner import AgentRunner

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
        encoding=result.get("encoding")
    )


async def _run_chapter_splitting(is_resplit: bool = False) -> SplitChaptersResponse:
    """
    执行章节切割的内部方法
    
    Args:
        is_resplit: 是否为重新切割
        
    Returns:
        SplitChaptersResponse
    """
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    project_path = current_project["project_path"]
    
    # 验证项目状态
    status = service.check_project_status(project_path)
    
    if not status["exists"]:
        raise HTTPException(status_code=404, detail="项目不存在")
    
    if not status["has_source"]:
        raise HTTPException(status_code=400, detail="请先上传小说文件")
    
    try:
        # 创建 AgentRunner
        runner = AgentRunner(
            project_path=project_path,
            llm_provider="openrouter",
            llm_model="deepseek/deepseek-chat"
        )
        
        # 运行章节切割
        result = await runner.run_chapter_splitting()
        
        if not result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=result.get("error", "章节切割失败")
            )
        
        action_word = "重新切割" if is_resplit else "切割"
        return SplitChaptersResponse(
            success=True,
            message=f"章节{action_word}完成，共 {result.get('chapter_count', 0)} 章",
            chapter_count=result.get("chapter_count"),
            output_dir=result.get("output_dir"),
            review=result.get("review")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"章节切割失败: {str(e)}"
        )


@router.post("/split-chapters", response_model=SplitChaptersResponse, summary="切割章节")
async def split_chapters():
    """
    切割当前项目的小说章节（项目隔离：只能操作当前打开的项目）
    
    上传小说文件后，调用此接口开始切割章节。
    参考 novel_agent_dataflow.md 文档中的流程。
    """
    return await _run_chapter_splitting(is_resplit=False)


@router.post("/resplit-chapters", response_model=SplitChaptersResponse, summary="重新切割章节")
async def resplit_chapters():
    """
    重新切割当前项目的小说章节（项目隔离：只能操作当前打开的项目）
    
    当之前的切割结果不满意时，可以调用此接口重新执行自动切割。
    会覆盖之前的切割结果。
    """
    return await _run_chapter_splitting(is_resplit=True)


@router.post("/start", response_model=WorkflowStartResponse, summary="启动工作流")
async def start_workflow(
    config: WorkflowConfig,
    background_tasks: BackgroundTasks
):
    """
    启动当前项目的工作流处理（项目隔离：只能操作当前打开的项目）
    
    - **config**: 工作流配置
    
    启动后通过 SSE 接收进度更新
    """
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    project_path = current_project["project_path"]
    
    # 验证项目状态
    status = service.check_project_status(project_path)
    
    if not status["exists"]:
        raise HTTPException(status_code=404, detail="项目不存在")
    
    if not status["has_manifest"]:
        raise HTTPException(status_code=400, detail="无效的项目目录")
    
    if not status["has_source"]:
        raise HTTPException(status_code=400, detail="请先上传小说文件")
    
    # 启动工作流
    workflow_service = get_workflow_service()
    result = await workflow_service.start_workflow(project_path, config.model_dump())
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    
    # 在后台运行工作流
    background_tasks.add_task(
        workflow_service.run_workflow,
        project_path,
        config.model_dump()
    )
    
    return WorkflowStartResponse(
        success=True,
        message=result["message"],
        workflow_id=result.get("workflow_id"),
        status=result.get("status", "idle")
    )


@router.post("/stop", summary="停止工作流")
async def stop_workflow():
    """
    停止当前项目的工作流（项目隔离：只能操作当前打开的项目）
    """
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    project_path = current_project["project_path"]
    
    workflow_service = get_workflow_service()
    result = await workflow_service.stop_workflow(project_path)
    
    return result


@router.post("/review", response_model=ReviewResponse, summary="提交审核")
async def submit_review(data: ReviewSubmit):
    """
    提交当前项目的审核结果（项目隔离：只能操作当前打开的项目）
    
    - **action**: 审核动作 (approve/revise/edit/reject)
    - **feedback**: 反馈内容
    - **edited_data**: 编辑后的数据
    """
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    project_path = current_project["project_path"]
    
    workflow_service = get_workflow_service()
    result = await workflow_service.submit_review(
        project_path,
        action=data.action.value,
        feedback=data.feedback,
        edited_data=data.edited_data
    )
    
    return ReviewResponse(
        success=result["success"],
        message=result["message"]
    )


# ============ 章节相关接口 ============

@router.get("/chapters", response_model=ChaptersListResponse, summary="获取章节列表")
async def get_chapters_list():
    """
    获取当前项目的章节列表（项目隔离：只能操作当前打开的项目）
    
    返回所有切割后的章节基本信息，包括：
    - 章节索引、标题、字符数
    - 内容预览
    - 检测到的章节模式
    """
    import json
    
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    project_path = Path(current_project["project_path"])
    
    # 检查章节元数据文件是否存在
    chapters_metadata_path = project_path / "phase1_analysis" / "chapters_metadata.json"
    
    if not chapters_metadata_path.exists():
        return ChaptersListResponse(
            success=False,
            message="章节尚未切割，请先执行章节切割",
            total_count=0,
            total_chars=0,
            chapters=[]
        )
    
    try:
        with open(chapters_metadata_path, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
        
        # 构建章节列表
        chapters = []
        for ch in metadata.get("chapters", []):
            chapters.append(ChapterInfo(
                index=ch.get("index", 0),
                title=ch.get("title", ""),
                char_count=ch.get("char_count", 0),
                content_preview=ch.get("content_preview"),
                status=ch.get("status"),
                issues=ch.get("issues", [])
            ))
        
        return ChaptersListResponse(
            success=True,
            message="获取章节列表成功",
            total_count=metadata.get("chapter_count", len(chapters)),
            total_chars=metadata.get("total_chars", 0),
            detected_pattern=metadata.get("detected_pattern"),
            detected_pattern_name=metadata.get("detected_pattern_name"),
            chapters=chapters
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"读取章节数据失败: {str(e)}"
        )


@router.get("/chapters/{chapter_index}", response_model=ChapterDetailResponse, summary="获取章节内容")
async def get_chapter_content(
    chapter_index: int = PathParam(..., ge=0, description="章节索引（从0开始）")
):
    """
    获取指定章节的完整内容（项目隔离：只能操作当前打开的项目）
    
    - **chapter_index**: 章节索引，从0开始
    
    返回章节的完整文本内容
    """
    import json
    
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    project_path = Path(current_project["project_path"])
    
    # 检查章节元数据文件是否存在
    chapters_metadata_path = project_path / "phase1_analysis" / "chapters_metadata.json"
    
    if not chapters_metadata_path.exists():
        raise HTTPException(
            status_code=400,
            detail="章节尚未切割，请先执行章节切割"
        )
    
    try:
        # 读取元数据获取章节信息
        with open(chapters_metadata_path, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
        
        chapters = metadata.get("chapters", [])
        
        # 验证章节索引
        if chapter_index >= len(chapters):
            raise HTTPException(
                status_code=404,
                detail=f"章节不存在：索引 {chapter_index} 超出范围（共 {len(chapters)} 章）"
            )
        
        chapter_info = chapters[chapter_index]
        
        # 读取章节内容
        chapter_file = project_path / "phase1_analysis" / "chapters" / f"chapter_{chapter_index:03d}.txt"
        
        if not chapter_file.exists():
            raise HTTPException(
                status_code=404,
                detail=f"章节文件不存在: {chapter_file.name}"
            )
        
        with open(chapter_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        return ChapterDetailResponse(
            success=True,
            message="获取章节内容成功",
            chapter=ChapterInfo(
                index=chapter_info.get("index", chapter_index),
                title=chapter_info.get("title", ""),
                char_count=chapter_info.get("char_count", len(content)),
                content_preview=chapter_info.get("content_preview"),
                status=chapter_info.get("status"),
                issues=chapter_info.get("issues", [])
            ),
            content=content,
            file_path=str(chapter_file)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"读取章节内容失败: {str(e)}"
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

