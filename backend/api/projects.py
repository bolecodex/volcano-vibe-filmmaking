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
    SplitChaptersResponse,
    ChapterInfo,
    ChaptersListResponse,
    ChapterDetailResponse,
    ChapterCreate,
    ChapterUpdate,
    ChapterMerge,
    ChapterSplit,
    ChapterReorder,
    ChapterOperationResponse,
    ChapterBatchDeleteRequest
)
from ..services.project_service import get_project_service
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
    参考 splitter_agent_flow_diagram.md 文档中的流程。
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


# ============ 章节管理接口（增删改） ============

def _get_chapters_context():
    """
    获取章节操作的上下文信息
    
    Returns:
        tuple: (project_path, chapters_metadata_path, chapters_dir, metadata)
    """
    import json
    
    service = get_project_service()
    current_project = service.get_current_project()
    
    if current_project is None:
        raise HTTPException(status_code=400, detail="没有打开的项目，请先打开项目")
    
    project_path = Path(current_project["project_path"])
    chapters_metadata_path = project_path / "phase1_analysis" / "chapters_metadata.json"
    chapters_dir = project_path / "phase1_analysis" / "chapters"
    
    if not chapters_metadata_path.exists():
        raise HTTPException(
            status_code=400,
            detail="章节尚未切割，请先执行章节切割"
        )
    
    with open(chapters_metadata_path, 'r', encoding='utf-8') as f:
        metadata = json.load(f)
    
    return project_path, chapters_metadata_path, chapters_dir, metadata


def _save_chapters_metadata(metadata_path: Path, metadata: dict):
    """保存章节元数据"""
    import json
    with open(metadata_path, 'w', encoding='utf-8') as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)


def _rename_chapter_files(chapters_dir: Path, old_indices: list, new_indices: list):
    """
    重命名章节文件
    
    Args:
        chapters_dir: 章节目录
        old_indices: 原索引列表
        new_indices: 新索引列表
    """
    # 先重命名为临时文件避免冲突
    temp_files = []
    for old_idx in old_indices:
        old_file = chapters_dir / f"chapter_{old_idx:03d}.txt"
        if old_file.exists():
            temp_file = chapters_dir / f"chapter_{old_idx:03d}.tmp"
            old_file.rename(temp_file)
            temp_files.append((old_idx, temp_file))
    
    # 再从临时文件重命名为新文件
    for old_idx, temp_file in temp_files:
        if old_idx in old_indices:
            new_idx = new_indices[old_indices.index(old_idx)]
            new_file = chapters_dir / f"chapter_{new_idx:03d}.txt"
            temp_file.rename(new_file)


@router.post("/chapters", response_model=ChapterDetailResponse, summary="创建章节")
async def create_chapter(data: ChapterCreate):
    """
    创建新章节（项目隔离：只能操作当前打开的项目）
    
    - **title**: 章节标题
    - **content**: 章节内容
    - **insert_at**: 插入位置，不指定则添加到末尾
    
    注意：插入操作会导致后续章节的索引向后移动
    """
    import json
    
    project_path, metadata_path, chapters_dir, metadata = _get_chapters_context()
    
    try:
        chapters = metadata.get("chapters", [])
        total_count = len(chapters)
        
        # 确定插入位置
        insert_at = data.insert_at if data.insert_at is not None else total_count
        
        if insert_at < 0 or insert_at > total_count:
            raise HTTPException(
                status_code=400,
                detail=f"插入位置无效：{insert_at}，有效范围是 0-{total_count}"
            )
        
        # 如果不是插入到末尾，需要重命名后续文件
        if insert_at < total_count:
            # 从后向前重命名，避免冲突
            for i in range(total_count - 1, insert_at - 1, -1):
                old_file = chapters_dir / f"chapter_{i:03d}.txt"
                new_file = chapters_dir / f"chapter_{i + 1:03d}.txt"
                if old_file.exists():
                    old_file.rename(new_file)
            
            # 更新后续章节的索引
            for ch in chapters[insert_at:]:
                ch["index"] += 1
        
        # 创建新章节文件
        new_chapter_file = chapters_dir / f"chapter_{insert_at:03d}.txt"
        chapters_dir.mkdir(parents=True, exist_ok=True)
        
        with open(new_chapter_file, 'w', encoding='utf-8') as f:
            f.write(data.content)
        
        # 创建章节元数据
        char_count = len(data.content)
        new_chapter_info = {
            "index": insert_at,
            "title": data.title,
            "char_count": char_count,
            "content_preview": data.content[:100] + "..." if len(data.content) > 100 else data.content,
            "status": "created",
            "issues": []
        }
        
        # 插入到章节列表
        chapters.insert(insert_at, new_chapter_info)
        
        # 更新元数据
        metadata["chapters"] = chapters
        metadata["chapter_count"] = len(chapters)
        metadata["total_chars"] = sum(ch.get("char_count", 0) for ch in chapters)
        
        _save_chapters_metadata(metadata_path, metadata)
        
        return ChapterDetailResponse(
            success=True,
            message=f"章节创建成功，插入到位置 {insert_at}",
            chapter=ChapterInfo(**new_chapter_info),
            content=data.content,
            file_path=str(new_chapter_file)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"创建章节失败: {str(e)}"
        )


@router.put("/chapters/{chapter_index}", response_model=ChapterDetailResponse, summary="更新章节")
async def update_chapter(
    chapter_index: int = PathParam(..., ge=0, description="章节索引"),
    data: ChapterUpdate = None
):
    """
    更新章节内容或标题（项目隔离：只能操作当前打开的项目）
    
    - **chapter_index**: 要更新的章节索引
    - **title**: 新标题（可选）
    - **content**: 新内容（可选）
    """
    import json
    
    if data is None:
        raise HTTPException(status_code=400, detail="请提供更新内容")
    
    project_path, metadata_path, chapters_dir, metadata = _get_chapters_context()
    
    try:
        chapters = metadata.get("chapters", [])
        
        if chapter_index >= len(chapters):
            raise HTTPException(
                status_code=404,
                detail=f"章节不存在：索引 {chapter_index} 超出范围（共 {len(chapters)} 章）"
            )
        
        chapter_info = chapters[chapter_index]
        chapter_file = chapters_dir / f"chapter_{chapter_index:03d}.txt"
        
        # 读取当前内容
        current_content = ""
        if chapter_file.exists():
            with open(chapter_file, 'r', encoding='utf-8') as f:
                current_content = f.read()
        
        # 更新标题
        if data.title is not None:
            chapter_info["title"] = data.title
        
        # 更新内容
        new_content = current_content
        if data.content is not None:
            new_content = data.content
            with open(chapter_file, 'w', encoding='utf-8') as f:
                f.write(new_content)
            
            chapter_info["char_count"] = len(new_content)
            chapter_info["content_preview"] = new_content[:100] + "..." if len(new_content) > 100 else new_content
        
        chapter_info["status"] = "modified"
        
        # 更新元数据
        metadata["chapters"] = chapters
        metadata["total_chars"] = sum(ch.get("char_count", 0) for ch in chapters)
        
        _save_chapters_metadata(metadata_path, metadata)
        
        return ChapterDetailResponse(
            success=True,
            message=f"章节 {chapter_index} 更新成功",
            chapter=ChapterInfo(**chapter_info),
            content=new_content,
            file_path=str(chapter_file)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"更新章节失败: {str(e)}"
        )


@router.delete("/chapters/{chapter_index}", response_model=ChapterOperationResponse, summary="删除章节")
async def delete_chapter(
    chapter_index: int = PathParam(..., ge=0, description="章节索引")
):
    """
    删除指定章节（项目隔离：只能操作当前打开的项目）
    
    - **chapter_index**: 要删除的章节索引
    
    注意：删除操作会导致后续章节的索引向前移动
    """
    import json
    
    project_path, metadata_path, chapters_dir, metadata = _get_chapters_context()
    
    try:
        chapters = metadata.get("chapters", [])
        
        if chapter_index >= len(chapters):
            raise HTTPException(
                status_code=404,
                detail=f"章节不存在：索引 {chapter_index} 超出范围（共 {len(chapters)} 章）"
            )
        
        # 删除章节文件
        chapter_file = chapters_dir / f"chapter_{chapter_index:03d}.txt"
        if chapter_file.exists():
            chapter_file.unlink()
        
        # 重命名后续文件
        total_count = len(chapters)
        for i in range(chapter_index + 1, total_count):
            old_file = chapters_dir / f"chapter_{i:03d}.txt"
            new_file = chapters_dir / f"chapter_{i - 1:03d}.txt"
            if old_file.exists():
                old_file.rename(new_file)
        
        # 从列表中移除
        deleted_chapter = chapters.pop(chapter_index)
        
        # 更新后续章节的索引
        for i, ch in enumerate(chapters[chapter_index:], start=chapter_index):
            ch["index"] = i
        
        # 更新元数据
        metadata["chapters"] = chapters
        metadata["chapter_count"] = len(chapters)
        metadata["total_chars"] = sum(ch.get("char_count", 0) for ch in chapters)
        
        _save_chapters_metadata(metadata_path, metadata)
        
        return ChapterOperationResponse(
            success=True,
            message=f"章节 {chapter_index}「{deleted_chapter.get('title', '')}」已删除",
            affected_chapters=[chapter_index],
            total_count=len(chapters)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"删除章节失败: {str(e)}"
        )


@router.delete("/chapters", response_model=ChapterOperationResponse, summary="批量删除章节")
async def batch_delete_chapters(data: ChapterBatchDeleteRequest):
    """
    批量删除多个章节（项目隔离：只能操作当前打开的项目）
    
    - **chapter_indices**: 要删除的章节索引列表
    
    注意：删除按从大到小的顺序执行，避免索引偏移问题
    """
    import json
    
    project_path, metadata_path, chapters_dir, metadata = _get_chapters_context()
    
    try:
        chapters = metadata.get("chapters", [])
        total_count = len(chapters)
        
        # 验证索引
        invalid_indices = [i for i in data.chapter_indices if i < 0 or i >= total_count]
        if invalid_indices:
            raise HTTPException(
                status_code=400,
                detail=f"无效的章节索引：{invalid_indices}，有效范围是 0-{total_count - 1}"
            )
        
        # 去重并排序（从大到小删除）
        indices_to_delete = sorted(set(data.chapter_indices), reverse=True)
        deleted_titles = []
        
        for idx in indices_to_delete:
            # 删除文件
            chapter_file = chapters_dir / f"chapter_{idx:03d}.txt"
            if chapter_file.exists():
                chapter_file.unlink()
            
            # 记录标题
            deleted_titles.append(chapters[idx].get("title", f"章节{idx}"))
            
            # 从列表中移除
            chapters.pop(idx)
        
        # 重建文件名和索引
        for i, ch in enumerate(chapters):
            old_idx = ch["index"]
            ch["index"] = i
            
            # 如果需要重命名文件
            if old_idx != i:
                old_file = chapters_dir / f"chapter_{old_idx:03d}.txt"
                new_file = chapters_dir / f"chapter_{i:03d}.txt"
                if old_file.exists() and not new_file.exists():
                    old_file.rename(new_file)
        
        # 更新元数据
        metadata["chapters"] = chapters
        metadata["chapter_count"] = len(chapters)
        metadata["total_chars"] = sum(ch.get("char_count", 0) for ch in chapters)
        
        _save_chapters_metadata(metadata_path, metadata)
        
        return ChapterOperationResponse(
            success=True,
            message=f"已删除 {len(indices_to_delete)} 个章节：{', '.join(deleted_titles)}",
            affected_chapters=sorted(data.chapter_indices),
            total_count=len(chapters)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"批量删除章节失败: {str(e)}"
        )


@router.post("/chapters/merge", response_model=ChapterOperationResponse, summary="合并章节")
async def merge_chapters(data: ChapterMerge):
    """
    合并多个连续章节为一个章节（项目隔离：只能操作当前打开的项目）
    
    - **start_index**: 起始章节索引
    - **end_index**: 结束章节索引（包含）
    - **new_title**: 合并后的新标题，不指定则使用第一个章节标题
    
    示例：合并章节 2, 3, 4 → start_index=2, end_index=4
    """
    import json
    
    if data.start_index > data.end_index:
        raise HTTPException(
            status_code=400,
            detail=f"起始索引 {data.start_index} 不能大于结束索引 {data.end_index}"
        )
    
    project_path, metadata_path, chapters_dir, metadata = _get_chapters_context()
    
    try:
        chapters = metadata.get("chapters", [])
        total_count = len(chapters)
        
        if data.end_index >= total_count:
            raise HTTPException(
                status_code=404,
                detail=f"章节不存在：结束索引 {data.end_index} 超出范围（共 {total_count} 章）"
            )
        
        # 读取并合并内容
        merged_content = ""
        merged_char_count = 0
        original_titles = []
        
        for i in range(data.start_index, data.end_index + 1):
            chapter_file = chapters_dir / f"chapter_{i:03d}.txt"
            if chapter_file.exists():
                with open(chapter_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    if merged_content:
                        merged_content += "\n\n"
                    merged_content += content
                    merged_char_count += len(content)
            original_titles.append(chapters[i].get("title", f"章节{i}"))
        
        # 确定新标题
        new_title = data.new_title or original_titles[0]
        
        # 创建合并后的章节信息
        merged_chapter_info = {
            "index": data.start_index,
            "title": new_title,
            "char_count": merged_char_count,
            "content_preview": merged_content[:100] + "..." if len(merged_content) > 100 else merged_content,
            "status": "merged",
            "issues": [],
            "merged_from": original_titles
        }
        
        # 删除被合并的章节文件（除第一个外）
        for i in range(data.start_index + 1, data.end_index + 1):
            chapter_file = chapters_dir / f"chapter_{i:03d}.txt"
            if chapter_file.exists():
                chapter_file.unlink()
        
        # 写入合并后的内容到第一个文件
        merged_file = chapters_dir / f"chapter_{data.start_index:03d}.txt"
        with open(merged_file, 'w', encoding='utf-8') as f:
            f.write(merged_content)
        
        # 重命名后续文件
        merge_count = data.end_index - data.start_index
        for i in range(data.end_index + 1, total_count):
            old_file = chapters_dir / f"chapter_{i:03d}.txt"
            new_file = chapters_dir / f"chapter_{i - merge_count:03d}.txt"
            if old_file.exists():
                old_file.rename(new_file)
        
        # 更新章节列表
        # 移除被合并的章节（保留第一个）
        for _ in range(merge_count):
            chapters.pop(data.start_index + 1)
        
        # 更新第一个章节的信息
        chapters[data.start_index] = merged_chapter_info
        
        # 更新后续章节的索引
        for i, ch in enumerate(chapters[data.start_index + 1:], start=data.start_index + 1):
            ch["index"] = i
        
        # 更新元数据
        metadata["chapters"] = chapters
        metadata["chapter_count"] = len(chapters)
        metadata["total_chars"] = sum(ch.get("char_count", 0) for ch in chapters)
        
        _save_chapters_metadata(metadata_path, metadata)
        
        return ChapterOperationResponse(
            success=True,
            message=f"已合并 {merge_count + 1} 个章节「{', '.join(original_titles)}」为「{new_title}」",
            affected_chapters=list(range(data.start_index, data.end_index + 1)),
            total_count=len(chapters)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"合并章节失败: {str(e)}"
        )


@router.post("/chapters/split", response_model=ChapterOperationResponse, summary="拆分章节")
async def split_chapter(data: ChapterSplit):
    """
    将一个章节拆分为多个章节（项目隔离：只能操作当前打开的项目）
    
    - **chapter_index**: 要拆分的章节索引
    - **split_positions**: 拆分位置（字符偏移量列表）
    - **new_titles**: 拆分后的新标题列表（可选，长度应为拆分数量+1）
    
    示例：将章节在位置 1000 和 2000 处拆分 → split_positions=[1000, 2000]
    这将产生3个新章节：[0:1000], [1000:2000], [2000:]
    """
    import json
    
    project_path, metadata_path, chapters_dir, metadata = _get_chapters_context()
    
    try:
        chapters = metadata.get("chapters", [])
        
        if data.chapter_index >= len(chapters):
            raise HTTPException(
                status_code=404,
                detail=f"章节不存在：索引 {data.chapter_index} 超出范围（共 {len(chapters)} 章）"
            )
        
        chapter_info = chapters[data.chapter_index]
        chapter_file = chapters_dir / f"chapter_{data.chapter_index:03d}.txt"
        
        if not chapter_file.exists():
            raise HTTPException(
                status_code=404,
                detail=f"章节文件不存在: {chapter_file.name}"
            )
        
        with open(chapter_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        content_length = len(content)
        
        # 验证拆分位置
        sorted_positions = sorted(set(data.split_positions))
        invalid_positions = [p for p in sorted_positions if p <= 0 or p >= content_length]
        if invalid_positions:
            raise HTTPException(
                status_code=400,
                detail=f"无效的拆分位置：{invalid_positions}，有效范围是 1-{content_length - 1}"
            )
        
        # 计算拆分后的片段
        split_count = len(sorted_positions) + 1
        positions = [0] + sorted_positions + [content_length]
        segments = []
        
        for i in range(split_count):
            start = positions[i]
            end = positions[i + 1]
            segment = content[start:end].strip()
            segments.append(segment)
        
        # 确定新标题
        original_title = chapter_info.get("title", f"章节{data.chapter_index}")
        if data.new_titles and len(data.new_titles) >= split_count:
            new_titles = data.new_titles[:split_count]
        else:
            new_titles = [f"{original_title} (第{i+1}部分)" for i in range(split_count)]
        
        # 重命名后续文件为后续文件腾出空间
        total_count = len(chapters)
        extra_chapters = split_count - 1
        
        for i in range(total_count - 1, data.chapter_index, -1):
            old_file = chapters_dir / f"chapter_{i:03d}.txt"
            new_file = chapters_dir / f"chapter_{i + extra_chapters:03d}.txt"
            if old_file.exists():
                old_file.rename(new_file)
        
        # 创建新的章节文件
        new_chapter_infos = []
        for i, (segment, title) in enumerate(zip(segments, new_titles)):
            new_idx = data.chapter_index + i
            new_file = chapters_dir / f"chapter_{new_idx:03d}.txt"
            
            with open(new_file, 'w', encoding='utf-8') as f:
                f.write(segment)
            
            new_info = {
                "index": new_idx,
                "title": title,
                "char_count": len(segment),
                "content_preview": segment[:100] + "..." if len(segment) > 100 else segment,
                "status": "split",
                "issues": [],
                "split_from": original_title
            }
            new_chapter_infos.append(new_info)
        
        # 更新章节列表
        # 移除原章节
        chapters.pop(data.chapter_index)
        
        # 插入新章节
        for i, info in enumerate(new_chapter_infos):
            chapters.insert(data.chapter_index + i, info)
        
        # 更新后续章节的索引
        for i in range(data.chapter_index + split_count, len(chapters)):
            chapters[i]["index"] = i
        
        # 更新元数据
        metadata["chapters"] = chapters
        metadata["chapter_count"] = len(chapters)
        metadata["total_chars"] = sum(ch.get("char_count", 0) for ch in chapters)
        
        _save_chapters_metadata(metadata_path, metadata)
        
        return ChapterOperationResponse(
            success=True,
            message=f"已将「{original_title}」拆分为 {split_count} 个章节",
            affected_chapters=list(range(data.chapter_index, data.chapter_index + split_count)),
            total_count=len(chapters)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"拆分章节失败: {str(e)}"
        )


@router.post("/chapters/reorder", response_model=ChapterOperationResponse, summary="重排章节")
async def reorder_chapter(data: ChapterReorder):
    """
    移动章节到新位置（项目隔离：只能操作当前打开的项目）
    
    - **from_index**: 原始位置索引
    - **to_index**: 目标位置索引
    
    示例：将章节 5 移动到位置 2 → from_index=5, to_index=2
    """
    import json
    
    if data.from_index == data.to_index:
        return ChapterOperationResponse(
            success=True,
            message="章节位置未变化",
            affected_chapters=[data.from_index],
            total_count=None
        )
    
    project_path, metadata_path, chapters_dir, metadata = _get_chapters_context()
    
    try:
        chapters = metadata.get("chapters", [])
        total_count = len(chapters)
        
        if data.from_index >= total_count:
            raise HTTPException(
                status_code=404,
                detail=f"源章节不存在：索引 {data.from_index} 超出范围（共 {total_count} 章）"
            )
        
        if data.to_index >= total_count:
            raise HTTPException(
                status_code=400,
                detail=f"目标位置无效：{data.to_index}，有效范围是 0-{total_count - 1}"
            )
        
        # 获取要移动的章节
        moving_chapter = chapters[data.from_index]
        chapter_title = moving_chapter.get("title", f"章节{data.from_index}")
        
        # 读取移动章节的内容
        from_file = chapters_dir / f"chapter_{data.from_index:03d}.txt"
        moving_content = ""
        if from_file.exists():
            with open(from_file, 'r', encoding='utf-8') as f:
                moving_content = f.read()
        
        # 计算需要移动的范围
        if data.from_index < data.to_index:
            # 向后移动：中间的文件向前移动
            affected_range = range(data.from_index, data.to_index + 1)
            for i in range(data.from_index + 1, data.to_index + 1):
                old_file = chapters_dir / f"chapter_{i:03d}.txt"
                new_file = chapters_dir / f"chapter_{i - 1:03d}.txt"
                if old_file.exists():
                    old_file.rename(new_file)
        else:
            # 向前移动：中间的文件向后移动
            affected_range = range(data.to_index, data.from_index + 1)
            for i in range(data.from_index - 1, data.to_index - 1, -1):
                old_file = chapters_dir / f"chapter_{i:03d}.txt"
                new_file = chapters_dir / f"chapter_{i + 1:03d}.txt"
                if old_file.exists():
                    old_file.rename(new_file)
        
        # 写入移动章节到新位置
        to_file = chapters_dir / f"chapter_{data.to_index:03d}.txt"
        with open(to_file, 'w', encoding='utf-8') as f:
            f.write(moving_content)
        
        # 删除临时文件（如果原位置文件还存在的话）
        if from_file.exists() and data.from_index != data.to_index:
            from_file.unlink()
        
        # 更新章节列表
        chapters.pop(data.from_index)
        chapters.insert(data.to_index, moving_chapter)
        
        # 更新所有章节的索引
        for i, ch in enumerate(chapters):
            ch["index"] = i
        
        # 更新元数据
        metadata["chapters"] = chapters
        
        _save_chapters_metadata(metadata_path, metadata)
        
        return ChapterOperationResponse(
            success=True,
            message=f"已将「{chapter_title}」从位置 {data.from_index} 移动到位置 {data.to_index}",
            affected_chapters=list(affected_range),
            total_count=len(chapters)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"重排章节失败: {str(e)}"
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
